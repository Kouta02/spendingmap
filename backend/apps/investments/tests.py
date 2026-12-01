from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.dashboard.views import _get_real_balance
from apps.financial_calendar.management.commands.criar_saldo_anterior import (
    _calcular_saldo_mes,
)
from apps.financial_calendar.services import get_financial_month_for_date
from apps.incomes.models import Income

from .models import Investment
from .services import get_net_invested

JAN = date(2026, 1, 1)
FEV = date(2026, 2, 1)
MAR = date(2026, 3, 1)


def _investment(amount, fm, kind=Investment.Kind.APORTE):
    return Investment.objects.create(
        description='Tesouro', amount=Decimal(amount), kind=kind,
        date=fm, financial_month=fm,
    )


class NetInvestedTests(TestCase):
    def setUp(self):
        _investment('1000.00', JAN)
        _investment('200.00', JAN, Investment.Kind.RESGATE)
        _investment('500.00', FEV)
        _investment('50.00', MAR, Investment.Kind.RESGATE)

    def test_mes_soma_aportes_e_desconta_resgates(self):
        self.assertEqual(get_net_invested(month=JAN), Decimal('800.00'))

    def test_mes_so_com_resgate_fica_negativo(self):
        self.assertEqual(get_net_invested(month=MAR), Decimal('-50.00'))

    def test_acumulado_vai_ate_o_mes_informado(self):
        self.assertEqual(get_net_invested(until=JAN), Decimal('800.00'))
        self.assertEqual(get_net_invested(until=FEV), Decimal('1300.00'))
        self.assertEqual(get_net_invested(until=MAR), Decimal('1250.00'))

    def test_mes_sem_investimento_e_zero(self):
        self.assertEqual(get_net_invested(month=date(2025, 1, 1)), Decimal('0'))


class SaldoLivreTests(TestCase):
    """O investimento sai do Saldo Livre sem virar despesa."""

    def setUp(self):
        user = get_user_model().objects.create_user('douglas', password='x')
        self.client = APIClient()
        self.client.force_authenticate(user)

        Income.objects.create(
            description='Extra', amount=Decimal('1000.00'), date=JAN, financial_month=JAN,
        )
        _investment('300.00', JAN)
        _investment('50.00', JAN, Investment.Kind.RESGATE)

    def test_resumo_do_dashboard_desconta_o_investido(self):
        data = self.client.get('/api/dashboard/summary/', {'month': '2026-01'}).json()

        self.assertEqual(Decimal(data['saldo_livre']), Decimal('750.00'))
        self.assertEqual(Decimal(data['total_investimentos']), Decimal('250.00'))
        self.assertEqual(data['quantidade_investimentos'], 2)
        self.assertEqual(Decimal(data['total_despesas']), Decimal('0'))

    def test_resumo_traz_o_total_guardado_ate_o_mes(self):
        _investment('400.00', FEV)

        jan = self.client.get('/api/dashboard/summary/', {'month': '2026-01'}).json()
        fev = self.client.get('/api/dashboard/summary/', {'month': '2026-02'}).json()

        self.assertEqual(Decimal(jan['total_investido_acumulado']), Decimal('250.00'))
        self.assertEqual(Decimal(fev['total_investido_acumulado']), Decimal('650.00'))

    def test_saldo_encadeado_e_saldo_anterior_descontam_o_investido(self):
        self.assertEqual(_get_real_balance(JAN), Decimal('750.00'))
        self.assertEqual(_calcular_saldo_mes(JAN), Decimal('750.00'))


class InvestmentApiTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user('douglas', password='x')
        self.client = APIClient()
        self.client.force_authenticate(user)

    def _post(self, **overrides):
        payload = {
            'description': 'CDB', 'amount': '150.00', 'date': '2026-01-15', **overrides,
        }
        return self.client.post('/api/investments/', payload, format='json')

    def test_cria_aporte_por_padrao_com_mes_financeiro(self):
        response = self._post()

        self.assertEqual(response.status_code, 201)
        investment = Investment.objects.get()
        self.assertEqual(investment.kind, Investment.Kind.APORTE)
        self.assertEqual(
            investment.financial_month, get_financial_month_for_date(date(2026, 1, 15)),
        )

    def test_editar_a_data_recalcula_o_mes_financeiro(self):
        investment_id = self._post().json()['id']

        response = self.client.patch(
            f'/api/investments/{investment_id}/', {'date': '2026-06-15'}, format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Investment.objects.get().financial_month,
            get_financial_month_for_date(date(2026, 6, 15)),
        )

    def test_valor_precisa_ser_positivo(self):
        self.assertEqual(self._post(amount='0').status_code, 400)
        self.assertEqual(self._post(amount='-10').status_code, 400)
        self.assertEqual(self._post(amount='0.01').status_code, 201)

    def test_tipo_invalido_e_rejeitado(self):
        self.assertEqual(self._post(kind='outro').status_code, 400)

    def test_totais_do_mes_e_acumulado(self):
        _investment('1000.00', JAN)
        _investment('400.00', FEV)
        _investment('100.00', FEV, Investment.Kind.RESGATE)

        data = self.client.get('/api/investments/totals/', {'month': '2026-02'}).json()

        self.assertEqual(Decimal(data['month_total']), Decimal('300.00'))
        self.assertEqual(Decimal(data['accumulated_total']), Decimal('1300.00'))

    def test_filtra_por_mes_e_tipo(self):
        _investment('1000.00', JAN)
        _investment('100.00', FEV, Investment.Kind.RESGATE)

        data = self.client.get(
            '/api/investments/', {'month': '2026-02', 'kind': 'resgate'},
        ).json()

        self.assertEqual(len(data), 1)
        self.assertEqual(Decimal(data[0]['amount']), Decimal('100.00'))

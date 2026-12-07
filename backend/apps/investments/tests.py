from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.dashboard.views import _get_real_balance
from apps.financial_calendar.management.commands.criar_saldo_anterior import (
    _calcular_saldo_mes,
)
from apps.financial_calendar.services import get_financial_month_for_date
from apps.incomes.models import Income

from .models import CryptoCode, CryptoQuote, Investment, InvestmentCategory
from .quotes import COINMARKETCAP_IDS, _fetch_prices, _parse_prices, get_crypto_quotes
from .services import get_net_invested, get_total_saved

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


PRICES = {
    'BTC': Decimal('300000'), 'ETH': Decimal('10000'),
    'SOL': Decimal('400'), 'XRP': Decimal('5'),
}
FETCH = 'apps.investments.quotes._fetch_prices'


def _crypto(code, quantity, amount, fm, kind=Investment.Kind.APORTE):
    return Investment.objects.create(
        description=code, amount=Decimal(amount), quantity=Decimal(quantity), kind=kind,
        date=fm, financial_month=fm,
        category=InvestmentCategory.objects.get(crypto_code=code),
    )


class CryptoTestCase(TestCase):
    def setUp(self):
        cache.clear()
        user = get_user_model().objects.create_user('douglas', password='x')
        self.client = APIClient()
        self.client.force_authenticate(user)


class CryptoSubcategoryTests(CryptoTestCase):
    def test_migracao_cria_as_quatro_subcategorias(self):
        parent = InvestmentCategory.objects.get(name='Criptomoedas')

        self.assertEqual(
            list(parent.children.order_by('crypto_code').values_list('crypto_code', 'name')),
            [('BTC', 'Bitcoin'), ('ETH', 'Ethereum'), ('SOL', 'Solana'), ('XRP', 'XRP')],
        )

    def test_lista_traz_cada_pai_seguido_das_subcategorias(self):
        InvestmentCategory.objects.create(name='Caixinha')
        InvestmentCategory.objects.create(name='Tesouro')

        names = [c['name'] for c in self.client.get('/api/investments/categories/').json()]

        self.assertEqual(
            names,
            ['Caixinha', 'Criptomoedas', 'Bitcoin', 'Ethereum', 'Solana', 'XRP', 'Tesouro'],
        )

    def test_editar_a_subcategoria_preserva_pai_e_moeda(self):
        sol = InvestmentCategory.objects.get(crypto_code='SOL')

        response = self.client.put(
            f'/api/investments/categories/{sol.id}/',
            {'name': 'Solana (SOL)', 'icon': 'bolt', 'color': '#fff', 'parent': None, 'crypto_code': ''},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        sol.refresh_from_db()
        self.assertEqual(sol.crypto_code, 'SOL')
        self.assertEqual(sol.parent.name, 'Criptomoedas')


class CryptoQuoteTests(CryptoTestCase):
    def test_toda_criptomoeda_tem_id_no_coinmarketcap(self):
        self.assertEqual(set(COINMARKETCAP_IDS), set(CryptoCode))

    def test_le_o_preco_em_reais_da_resposta_do_coinmarketcap(self):
        payload = {
            'status': {'error_code': '0'},
            'data': [
                {'id': 5426, 'symbol': 'SOL', 'quote': [
                    {'id': 2781, 'symbol': 'USD', 'price': 61.5},
                    {'id': 2783, 'symbol': 'BRL', 'price': 338.63018458494116},
                ]},
                {'id': 1, 'symbol': 'BTC', 'quote': [
                    {'id': 2783, 'symbol': 'BRL', 'price': 270678.44657662424},
                ]},
                # Sem preço em reais e moeda fora da lista: ignorados.
                {'id': 52, 'symbol': 'XRP', 'quote': [
                    {'id': 2783, 'symbol': 'BRL', 'price': None},
                ]},
                {'id': 74, 'symbol': 'DOGE', 'quote': [
                    {'id': 2783, 'symbol': 'BRL', 'price': 1.2},
                ]},
            ],
        }

        self.assertEqual(_parse_prices(payload), {
            'SOL': Decimal('338.63018458'), 'BTC': Decimal('270678.44657662'),
        })

    def _fetched_request(self):
        """Roda a consulta com o `requests.get` simulado e devolve a chamada feita."""
        with patch('apps.investments.quotes.requests.get') as get:
            get.return_value.json.return_value = {'data': []}
            _fetch_prices()
        return get.call_args

    @override_settings(COINMARKETCAP_API_KEY='chave-de-teste')
    def test_com_chave_consulta_a_api_autenticada(self):
        call = self._fetched_request()

        self.assertEqual(
            call.args[0], 'https://pro-api.coinmarketcap.com/v3/cryptocurrency/quotes/latest',
        )
        self.assertEqual(call.kwargs['headers'], {'X-CMC_PRO_API_KEY': 'chave-de-teste'})
        self.assertEqual(call.kwargs['params']['convert'], 'BRL')

    @override_settings(COINMARKETCAP_API_KEY='')
    def test_sem_chave_consulta_o_acesso_anonimo(self):
        call = self._fetched_request()

        self.assertEqual(
            call.args[0],
            'https://pro-api.coinmarketcap.com/public-api/v3/cryptocurrency/quotes/latest',
        )
        self.assertEqual(call.kwargs['headers'], {})

    def test_consulta_grava_e_reaproveita_a_cotacao_recente(self):
        with patch(FETCH, return_value=PRICES) as fetch:
            first = get_crypto_quotes()
            second = get_crypto_quotes()

        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(first['SOL'].price, Decimal('400'))
        self.assertEqual(second['SOL'].price, Decimal('400'))

    def test_cotacao_vencida_e_consultada_de_novo(self):
        with patch(FETCH, return_value=PRICES):
            get_crypto_quotes()
        CryptoQuote.objects.update(fetched_at=timezone.now() - timedelta(minutes=5))

        with patch(FETCH, return_value={**PRICES, 'SOL': Decimal('450')}):
            quotes = get_crypto_quotes()

        self.assertEqual(quotes['SOL'].price, Decimal('450'))

    def test_falha_na_consulta_devolve_a_ultima_cotacao_e_espera_para_tentar(self):
        with patch(FETCH, return_value=PRICES):
            get_crypto_quotes()
        CryptoQuote.objects.update(fetched_at=timezone.now() - timedelta(minutes=5))

        with patch(FETCH, side_effect=requests.ConnectionError('fora do ar')) as fetch:
            quotes = get_crypto_quotes()
            get_crypto_quotes()

        self.assertEqual(quotes['SOL'].price, Decimal('400'))
        self.assertEqual(fetch.call_count, 1)

    def test_endpoint_de_cotacoes(self):
        with patch(FETCH, return_value=PRICES):
            data = self.client.get('/api/investments/crypto-quotes/').json()

        self.assertEqual(
            {q['code']: Decimal(q['price']) for q in data}, PRICES,
        )


class TotalSavedTests(CryptoTestCase):
    def setUp(self):
        super().setUp()
        _investment('1000.00', JAN)
        _crypto('SOL', '0.50000000', '150.00', JAN)
        _crypto('SOL', '0.25000000', '120.00', FEV)
        _crypto('SOL', '0.10000000', '45.00', FEV, Investment.Kind.RESGATE)
        _crypto('BTC', '0.00100000', '280.00', FEV)

    def test_cripto_conta_pela_cotacao_atual(self):
        with patch(FETCH, return_value=PRICES):
            # 1000 + 0,5 SOL × 400
            self.assertEqual(get_total_saved(until=JAN), Decimal('1200.00'))
            # 1000 + 0,65 SOL × 400 + 0,001 BTC × 300000
            self.assertEqual(get_total_saved(until=FEV), Decimal('1560.00'))

    def test_saldo_livre_usa_o_valor_lancado_e_nao_a_cotacao(self):
        with patch(FETCH, return_value=PRICES):
            self.assertEqual(get_net_invested(month=JAN), Decimal('1150.00'))
            self.assertEqual(get_net_invested(month=FEV), Decimal('355.00'))
            self.assertEqual(_get_real_balance(JAN), Decimal('-1150.00'))

    def test_sem_cotacao_a_cripto_conta_pelo_valor_lancado(self):
        with patch(FETCH, side_effect=requests.ConnectionError('fora do ar')):
            self.assertEqual(get_total_saved(until=FEV), Decimal('1505.00'))

    def test_sem_cripto_nao_consulta_cotacao(self):
        Investment.objects.filter(quantity__isnull=False).delete()

        with patch(FETCH) as fetch:
            self.assertEqual(get_total_saved(until=FEV), Decimal('1000.00'))

        fetch.assert_not_called()

    def test_dashboard_e_totais_mostram_o_total_guardado_atualizado(self):
        with patch(FETCH, return_value=PRICES):
            summary = self.client.get('/api/dashboard/summary/', {'month': '2026-02'}).json()
            totals = self.client.get('/api/investments/totals/', {'month': '2026-02'}).json()

        self.assertEqual(Decimal(summary['total_investido_acumulado']), Decimal('1560.00'))
        self.assertEqual(Decimal(summary['total_investimentos']), Decimal('355.00'))
        self.assertEqual(Decimal(totals['accumulated_total']), Decimal('1560.00'))
        self.assertEqual(Decimal(totals['month_total']), Decimal('355.00'))


class CryptoInvestmentApiTests(CryptoTestCase):
    def setUp(self):
        super().setUp()
        self.parent = InvestmentCategory.objects.get(name='Criptomoedas')
        self.sol = InvestmentCategory.objects.get(crypto_code='SOL')

    def _post(self, **overrides):
        payload = {
            'description': 'Compra', 'amount': '150.00', 'date': '2026-01-15',
            'category': str(self.sol.id), 'quantity': '0.43291500', **overrides,
        }
        return self.client.post('/api/investments/', payload, format='json')

    def test_cria_aporte_com_quantidade_e_devolve_o_valor_atual(self):
        with patch(FETCH, return_value=PRICES):
            response = self._post()

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['quantity'], '0.43291500')
        self.assertEqual(data['crypto_code'], 'SOL')
        self.assertEqual(data['category_name'], 'Criptomoedas › Solana')
        self.assertEqual(data['amount'], '150.00')
        self.assertEqual(data['current_value'], '173.17')

    def test_cripto_exige_quantidade_positiva(self):
        self.assertEqual(self._post(quantity=None).status_code, 400)
        self.assertEqual(self._post(quantity='0').status_code, 400)

    def test_categoria_com_subcategorias_exige_a_subcategoria(self):
        response = self._post(category=str(self.parent.id))

        self.assertEqual(response.status_code, 400)
        self.assertIn('category', response.json())

    def test_fora_de_cripto_a_quantidade_e_descartada(self):
        with patch(FETCH) as fetch:
            data = self._post(category=None).json()

        self.assertIsNone(data['quantity'])
        self.assertIsNone(data['current_value'])
        self.assertEqual(data['crypto_code'], '')
        fetch.assert_not_called()

    def test_filtro_pela_categoria_pai_inclui_as_subcategorias(self):
        _investment('1000.00', JAN)
        _crypto('SOL', '0.5', '150.00', JAN)
        _crypto('BTC', '0.001', '280.00', JAN)

        with patch(FETCH, return_value=PRICES):
            by_parent = self.client.get(
                '/api/investments/', {'category': str(self.parent.id)},
            ).json()
            by_child = self.client.get(
                '/api/investments/', {'category': str(self.sol.id)},
            ).json()

        self.assertEqual(len(by_parent), 2)
        self.assertEqual([i['crypto_code'] for i in by_child], ['SOL'])

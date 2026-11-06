from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.financial_calendar.services import (
    get_boleto_due_date,
    get_recurring_next_date,
)

# Períodos reais do mês financeiro: 21/10 a 22/11, 23/11 a 20/12 e 21/12 a 31/01.
RANGES = {
    (2026, 11): (date(2026, 10, 21), date(2026, 11, 22)),
    (2026, 12): (date(2026, 11, 23), date(2026, 12, 20)),
    (2027, 1): (date(2026, 12, 21), date(2027, 1, 31)),
    (2027, 2): (date(2027, 2, 1), date(2027, 2, 28)),
}


def _expense(day_date, fm, due_day=None, credit_card_id=None):
    return SimpleNamespace(
        date=day_date,
        financial_month=fm,
        due_day=due_day,
        credit_card_id=credit_card_id,
    )


@patch(
    'apps.financial_calendar.services.get_financial_month_range',
    side_effect=lambda year, month: RANGES[(year, month)],
)
class RecurringNextDateTests(SimpleTestCase):
    def test_dia_antes_do_inicio_usa_o_mes_final_do_periodo(self, _):
        latest = _expense(date(2026, 10, 13), date(2026, 10, 1))
        self.assertEqual(
            get_recurring_next_date(latest, date(2026, 11, 1)), date(2026, 11, 13),
        )

    def test_dia_se_mantem_nos_periodos_seguintes(self, _):
        latest = _expense(date(2026, 11, 13), date(2026, 11, 1))
        self.assertEqual(
            get_recurring_next_date(latest, date(2026, 12, 1)), date(2026, 12, 13),
        )
        latest = _expense(date(2026, 12, 13), date(2026, 12, 1))
        self.assertEqual(
            get_recurring_next_date(latest, date(2027, 1, 1)), date(2027, 1, 13),
        )

    def test_due_day_tem_prioridade_sobre_a_data(self, _):
        latest = _expense(date(2026, 10, 21), date(2026, 11, 1), due_day=1)
        self.assertEqual(
            get_recurring_next_date(latest, date(2026, 12, 1)), date(2026, 12, 1),
        )

    def test_dia_que_cabe_no_inicio_continua_no_mes_inicial(self, _):
        latest = _expense(date(2026, 10, 28), date(2026, 11, 1), due_day=28)
        self.assertEqual(
            get_recurring_next_date(latest, date(2026, 12, 1)), date(2026, 11, 28),
        )

    def test_dia_que_nao_cabe_no_periodo_usa_o_inicio(self, _):
        latest = _expense(date(2026, 10, 22), date(2026, 11, 1))
        self.assertEqual(
            get_recurring_next_date(latest, date(2026, 12, 1)), date(2026, 11, 23),
        )

    def test_dia_e_limitado_ao_fim_do_mes_curto(self, _):
        latest = _expense(date(2027, 1, 31), date(2027, 1, 1))
        self.assertEqual(
            get_recurring_next_date(latest, date(2027, 2, 1)), date(2027, 2, 28),
        )

    def test_cartao_de_credito_nao_usa_o_periodo(self, range_mock):
        latest = _expense(date(2026, 10, 13), date(2026, 11, 1), credit_card_id='cartao')
        self.assertEqual(
            get_recurring_next_date(latest, date(2026, 12, 1)), date(2026, 11, 13),
        )
        range_mock.assert_not_called()


@patch(
    'apps.financial_calendar.services.get_financial_month_range',
    side_effect=lambda year, month: RANGES[(year, month)],
)
class BoletoDueDateTests(SimpleTestCase):
    def test_sem_due_day_retorna_none(self, _):
        self.assertIsNone(get_boleto_due_date(_expense(date(2026, 10, 21), date(2026, 11, 1))))

    def test_vencimento_no_mes_inicial(self, _):
        expense = _expense(date(2026, 10, 28), date(2026, 11, 1), due_day=28)
        self.assertEqual(get_boleto_due_date(expense), date(2026, 10, 28))

    def test_vencimento_no_mes_final(self, _):
        expense = _expense(date(2026, 10, 21), date(2026, 11, 1), due_day=1)
        self.assertEqual(get_boleto_due_date(expense), date(2026, 11, 1))

    def test_dia_fora_do_periodo_retorna_o_dia_no_mes_inicial(self, _):
        expense = _expense(date(2026, 11, 23), date(2026, 12, 1), due_day=22)
        self.assertEqual(get_boleto_due_date(expense), date(2026, 11, 22))

from dataclasses import replace
from decimal import Decimal

from django.test import SimpleTestCase

from .engine import SalaryEngine, SalaryInput

GR_2026 = Decimal('5597.73')


class GratificacaoRepresentacaoTests(SimpleTestCase):
    """A GR acompanha a tabela efetiva, não o ano calendário."""

    def setUp(self):
        self.engine = SalaryEngine()
        self.inp = SalaryInput(
            padrao=38, has_aeq=True, aeq_perc=Decimal('0.005'), has_funpresp=True,
        )

    def _calcular(self, year, *aprovados):
        approved = {y: y in (2026, *aprovados) for y in range(2026, 2030)}
        return self.engine.calculate(
            replace(self.inp, year=year, approved_years=approved)
        )

    def test_gr_em_2026(self):
        result = self._calcular(2026)
        self.assertEqual(result.gr, GR_2026)
        self.assertEqual(result.bruto_total, Decimal('39633.03'))

    def test_sem_tabela_aprovada_remuneracao_nao_muda(self):
        base = self._calcular(2026)
        for year in (2027, 2028, 2029):
            with self.subTest(year=year):
                result = self._calcular(year)
                self.assertEqual(result.effective_year, 2026)
                self.assertEqual(result.gr, GR_2026)
                self.assertEqual(result.bruto_total, base.bruto_total)
                self.assertEqual(result.liquido, base.liquido)

    def test_gr_zerada_com_tabela_2027_aprovada(self):
        for year in (2027, 2028):
            with self.subTest(year=year):
                result = self._calcular(year, 2027)
                self.assertEqual(result.effective_year, 2027)
                self.assertEqual(result.gr, Decimal('0'))

    def test_aprovacao_futura_nao_zera_gr_antes(self):
        self.assertEqual(self._calcular(2027, 2028).gr, GR_2026)
        self.assertEqual(self._calcular(2028, 2028).gr, Decimal('0'))

"""
Totais de investimentos: aportes menos resgates.

Ponto único usado pelo dashboard, pelo saldo encadeado e pela receita
"Saldo anterior" para descontar do Saldo Livre o dinheiro que foi separado.
"""
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Sum, When

from .models import Investment


def get_net_invested(month=None, until=None):
    """
    Valor líquido investido (aportes − resgates).

    - `month`: considera apenas esse mês financeiro.
    - `until`: considera todos os meses financeiros até esse (inclusive) —
      é o total guardado acumulado.
    Sem argumentos, soma todos os investimentos.
    """
    qs = Investment.objects.all()
    if month is not None:
        qs = qs.filter(financial_month=month)
    if until is not None:
        qs = qs.filter(financial_month__lte=until)

    signed_amount = Case(
        When(kind=Investment.Kind.RESGATE, then=-F('amount')),
        default=F('amount'),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )
    return qs.aggregate(total=Sum(signed_amount))['total'] or Decimal('0')

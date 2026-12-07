"""
Totais de investimentos: aportes menos resgates.

Ponto único usado pelo dashboard, pelo saldo encadeado e pela receita
"Saldo anterior" para descontar do Saldo Livre o dinheiro que foi separado.
"""
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Sum, When

from .models import CryptoCode, Investment
from .quotes import get_crypto_quotes

CENTS = Decimal('0.01')


def _signed(field):
    """Campo com o sinal do lançamento: aporte soma, resgate subtrai."""
    return Case(
        When(kind=Investment.Kind.RESGATE, then=-F(field)),
        default=F(field),
        output_field=DecimalField(max_digits=28, decimal_places=8),
    )


def _investments(month=None, until=None):
    qs = Investment.objects.all()
    if month is not None:
        qs = qs.filter(financial_month=month)
    if until is not None:
        qs = qs.filter(financial_month__lte=until)
    return qs


def get_net_invested(month=None, until=None):
    """
    Valor líquido investido (aportes − resgates), pelo valor em R$ lançado.

    É o que sai do Saldo Livre — não varia com a cotação das criptomoedas.

    - `month`: considera apenas esse mês financeiro.
    - `until`: considera todos os meses financeiros até esse (inclusive).
    Sem argumentos, soma todos os investimentos.
    """
    total = _investments(month, until).aggregate(total=Sum(_signed('amount')))['total']
    return (total or Decimal('0')).quantize(CENTS)


def crypto_value(quantity, quote):
    """Valor em R$ de `quantity` unidades pela cotação; None sem cotação."""
    if quantity is None or quote is None:
        return None
    return (quantity * quote.price).quantize(CENTS)


def get_total_saved(until=None):
    """
    Total guardado até o mês financeiro `until` (inclusive).

    Investimentos comuns contam pelo valor lançado; criptomoedas contam pela
    quantidade líquida × cotação atual. Sem cotação disponível para uma moeda,
    ela conta pelo valor lançado.
    """
    total = get_net_invested(until=until)

    positions = list(
        _investments(until=until)
        .filter(quantity__isnull=False, category__crypto_code__in=CryptoCode.values)
        .values(code=F('category__crypto_code'))
        .annotate(quantity=Sum(_signed('quantity')), cost=Sum(_signed('amount')))
        .order_by('code')
    )
    if not positions:
        return total

    quotes = get_crypto_quotes()
    for position in positions:
        current = crypto_value(position['quantity'], quotes.get(position['code']))
        if current is not None:
            total += current - position['cost'].quantize(CENTS)
    return total

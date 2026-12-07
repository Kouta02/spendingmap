from datetime import date as date_type

from django.db.models import F, Q
from django.db.models.functions import Coalesce
from django_filters import rest_framework as filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.financial_calendar.services import get_financial_month_for_date

from .models import Investment, InvestmentCategory
from .serializers import InvestmentCategorySerializer, InvestmentSerializer
from .quotes import get_crypto_quotes
from .services import get_net_invested, get_total_saved


def _parse_month(value):
    """Converte 'YYYY-MM' no 1º dia do mês; None se o valor for inválido."""
    try:
        year, month = value.split('-')
        return date_type(int(year), int(month), 1)
    except (ValueError, AttributeError):
        return None


class InvestmentCategoryViewSet(ModelViewSet):
    # Cada categoria pai seguida das suas subcategorias.
    queryset = InvestmentCategory.objects.annotate(
        group_name=Coalesce('parent__name', 'name'),
    ).order_by('group_name', F('parent').asc(nulls_first=True), 'name')
    serializer_class = InvestmentCategorySerializer
    search_fields = ['name']


class InvestmentFilter(filters.FilterSet):
    month = filters.CharFilter(method='filter_by_month', label='Mês (YYYY-MM)')
    category = filters.UUIDFilter(method='filter_by_category', label='Categoria')

    class Meta:
        model = Investment
        fields = ['kind']

    def filter_by_category(self, queryset, name, value):
        """A categoria pai traz também os lançamentos das subcategorias."""
        return queryset.filter(Q(category=value) | Q(category__parent=value))

    def filter_by_month(self, queryset, name, value):
        month = _parse_month(value)
        return queryset.filter(financial_month=month) if month else queryset


class InvestmentViewSet(ModelViewSet):
    queryset = Investment.objects.select_related('category__parent').all()
    serializer_class = InvestmentSerializer
    filterset_class = InvestmentFilter
    ordering_fields = ['date', 'amount', 'created_at']
    ordering = ['-date', '-created_at']
    search_fields = ['description', 'notes']

    def _save_with_financial_month(self, serializer):
        investment_date = serializer.validated_data.get('date')
        if investment_date:
            serializer.save(financial_month=get_financial_month_for_date(investment_date))
        else:
            serializer.save()

    def perform_create(self, serializer):
        self._save_with_financial_month(serializer)

    def perform_update(self, serializer):
        self._save_with_financial_month(serializer)

    @action(detail=False, methods=['get'])
    def totals(self, request):
        """
        Investido no mês financeiro (aportes − resgates, pelo valor lançado) e
        total guardado até ele (criptomoedas pela cotação atual).
        Query param: ?month=2026-12 (padrão: mês financeiro atual)
        """
        month = _parse_month(request.query_params.get('month'))
        if month is None:
            month = get_financial_month_for_date(date_type.today())

        return Response({
            'month': month.isoformat(),
            'month_total': str(get_net_invested(month=month)),
            'accumulated_total': str(get_total_saved(until=month)),
        })

    @action(detail=False, methods=['get'], url_path='crypto-quotes')
    def crypto_quotes(self, request):
        """Cotação atual, em R$, de cada criptomoeda suportada."""
        return Response([
            {'code': quote.code, 'price': str(quote.price), 'fetched_at': quote.fetched_at}
            for quote in get_crypto_quotes().values()
        ])

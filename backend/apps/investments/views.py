from datetime import date as date_type

from django_filters import rest_framework as filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.financial_calendar.services import get_financial_month_for_date

from .models import Investment, InvestmentCategory
from .serializers import InvestmentCategorySerializer, InvestmentSerializer
from .services import get_net_invested


def _parse_month(value):
    """Converte 'YYYY-MM' no 1º dia do mês; None se o valor for inválido."""
    try:
        year, month = value.split('-')
        return date_type(int(year), int(month), 1)
    except (ValueError, AttributeError):
        return None


class InvestmentCategoryViewSet(ModelViewSet):
    queryset = InvestmentCategory.objects.all()
    serializer_class = InvestmentCategorySerializer
    search_fields = ['name']


class InvestmentFilter(filters.FilterSet):
    month = filters.CharFilter(method='filter_by_month', label='Mês (YYYY-MM)')

    class Meta:
        model = Investment
        fields = ['category', 'kind']

    def filter_by_month(self, queryset, name, value):
        month = _parse_month(value)
        return queryset.filter(financial_month=month) if month else queryset


class InvestmentViewSet(ModelViewSet):
    queryset = Investment.objects.select_related('category').all()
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
        Totais líquidos (aportes − resgates) do mês financeiro e acumulado até ele.
        Query param: ?month=2026-12 (padrão: mês financeiro atual)
        """
        month = _parse_month(request.query_params.get('month'))
        if month is None:
            month = get_financial_month_for_date(date_type.today())

        return Response({
            'month': month.isoformat(),
            'month_total': str(get_net_invested(month=month)),
            'accumulated_total': str(get_net_invested(until=month)),
        })

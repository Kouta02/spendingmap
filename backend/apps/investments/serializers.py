from rest_framework import serializers

from .models import Investment, InvestmentCategory


class InvestmentCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestmentCategory
        fields = ['id', 'name', 'icon', 'color', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class InvestmentSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default=None)

    class Meta:
        model = Investment
        fields = [
            'id', 'description', 'amount', 'kind', 'date',
            'category', 'category_name',
            'notes',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

from rest_framework import serializers

from .models import Investment, InvestmentCategory
from .quotes import get_crypto_quotes
from .services import crypto_value


class InvestmentCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestmentCategory
        fields = [
            'id', 'name', 'icon', 'color', 'parent', 'crypto_code',
            'created_at', 'updated_at',
        ]
        # As subcategorias (e a moeda de cada uma) são criadas por migração.
        read_only_fields = ['id', 'parent', 'crypto_code', 'created_at', 'updated_at']


class InvestmentSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source='category.full_name', read_only=True, default=None,
    )
    crypto_code = serializers.CharField(
        source='category.crypto_code', read_only=True, default='',
    )
    current_value = serializers.SerializerMethodField()

    class Meta:
        model = Investment
        fields = [
            'id', 'description', 'amount', 'kind', 'date',
            'category', 'category_name',
            'quantity', 'crypto_code', 'current_value',
            'notes',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def _quotes(self):
        """Cotações consultadas uma única vez por resposta."""
        root = self.root
        if not hasattr(root, '_crypto_quotes'):
            root._crypto_quotes = get_crypto_quotes()
        return root._crypto_quotes

    def get_current_value(self, obj):
        """Valor da quantidade pela cotação atual; None se não for criptomoeda."""
        code = obj.category.crypto_code if obj.category else ''
        if not code or obj.quantity is None:
            return None
        value = crypto_value(obj.quantity, self._quotes().get(code))
        return None if value is None else str(value)

    def validate(self, attrs):
        instance = self.instance
        category = attrs.get('category', instance.category if instance else None)
        quantity = attrs.get('quantity', instance.quantity if instance else None)

        if category and category.children.exists():
            raise serializers.ValidationError(
                {'category': f'Selecione a subcategoria de {category.name}.'},
            )
        if category and category.crypto_code:
            if quantity is None:
                raise serializers.ValidationError(
                    {'quantity': f'Informe a quantidade de {category.name}.'},
                )
        else:
            attrs['quantity'] = None
        return attrs

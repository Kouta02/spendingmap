import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class CryptoCode(models.TextChoices):
    """Criptomoedas com cotação automática em R$."""

    BTC = 'BTC', 'Bitcoin'
    ETH = 'ETH', 'Ethereum'
    SOL = 'SOL', 'Solana'
    XRP = 'XRP', 'XRP'


class InvestmentCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('nome', max_length=100)
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
        verbose_name='categoria pai',
    )
    crypto_code = models.CharField(
        'criptomoeda',
        max_length=10,
        blank=True,
        default='',
        choices=CryptoCode.choices,
        help_text='Preenchido nas subcategorias cujo valor acompanha a cotação',
    )
    icon = models.CharField('ícone', max_length=50, blank=True, default='')
    color = models.CharField('cor', max_length=20, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'categoria de investimento'
        verbose_name_plural = 'categorias de investimento'
        ordering = ['name']

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        """Nome com a categoria pai na frente (ex.: "Criptomoedas › Bitcoin")."""
        return f'{self.parent.name} › {self.name}' if self.parent_id else self.name


class CryptoQuote(models.Model):
    """Última cotação conhecida de uma criptomoeda, em R$ (ver `quotes.py`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(
        'criptomoeda', max_length=10, unique=True, choices=CryptoCode.choices,
    )
    price = models.DecimalField('preço (R$)', max_digits=20, decimal_places=8)
    fetched_at = models.DateTimeField('consultada em')

    class Meta:
        verbose_name = 'cotação de criptomoeda'
        verbose_name_plural = 'cotações de criptomoedas'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} — R$ {self.price}'


class Investment(models.Model):
    """
    Dinheiro separado do Saldo Livre, sem ser despesa.

    O valor é sempre positivo; o sentido vem de `kind`: um aporte tira o valor
    do Saldo Livre do mês financeiro e um resgate o devolve.

    Em categoria de criptomoeda, `quantity` guarda quantas unidades foram
    compradas (ou vendidas, no resgate). `amount` continua sendo o valor em R$
    que saiu do Saldo Livre; a cotação atual só entra no "Total guardado".
    """

    class Kind(models.TextChoices):
        APORTE = 'aporte', 'Aporte'
        RESGATE = 'resgate', 'Resgate'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    description = models.CharField('descrição', max_length=255)
    amount = models.DecimalField(
        'valor',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    quantity = models.DecimalField(
        'quantidade',
        max_digits=20,
        decimal_places=8,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00000001'))],
        help_text='Unidades da criptomoeda (só em categoria de criptomoeda)',
    )
    kind = models.CharField(
        'tipo', max_length=10, choices=Kind.choices, default=Kind.APORTE,
    )
    date = models.DateField('data')
    category = models.ForeignKey(
        InvestmentCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='investments',
        verbose_name='categoria',
    )
    financial_month = models.DateField(
        'mês financeiro',
        null=True,
        blank=True,
        db_index=True,
        help_text='Primeiro dia do mês financeiro (calculado automaticamente)',
    )
    notes = models.TextField('observações', blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'investimento'
        verbose_name_plural = 'investimentos'
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f'{self.description} ({self.get_kind_display()}) — R$ {self.amount}'

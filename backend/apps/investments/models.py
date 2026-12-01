import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class InvestmentCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('nome', max_length=100)
    icon = models.CharField('ícone', max_length=50, blank=True, default='')
    color = models.CharField('cor', max_length=20, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'categoria de investimento'
        verbose_name_plural = 'categorias de investimento'
        ordering = ['name']

    def __str__(self):
        return self.name


class Investment(models.Model):
    """
    Dinheiro separado do Saldo Livre, sem ser despesa.

    O valor é sempre positivo; o sentido vem de `kind`: um aporte tira o valor
    do Saldo Livre do mês financeiro e um resgate o devolve.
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

from django.db import migrations

PARENT_NAME = 'Criptomoedas'
SUBCATEGORIES = [
    ('BTC', 'Bitcoin'),
    ('ETH', 'Ethereum'),
    ('SOL', 'Solana'),
    ('XRP', 'XRP'),
]


def create_crypto_subcategories(apps, schema_editor):
    """Cria as subcategorias de "Criptomoedas" (e a própria, se não existir)."""
    InvestmentCategory = apps.get_model('investments', 'InvestmentCategory')

    parent = InvestmentCategory.objects.filter(
        name__iexact=PARENT_NAME, parent__isnull=True,
    ).first()
    if parent is None:
        parent = InvestmentCategory.objects.create(
            name=PARENT_NAME, icon='currency_exchange',
        )

    for code, name in SUBCATEGORIES:
        InvestmentCategory.objects.get_or_create(
            parent=parent,
            crypto_code=code,
            defaults={'name': name, 'icon': 'currency_bitcoin', 'color': parent.color},
        )


def delete_crypto_subcategories(apps, schema_editor):
    InvestmentCategory = apps.get_model('investments', 'InvestmentCategory')
    InvestmentCategory.objects.exclude(crypto_code='').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('investments', '0002_criptomoedas'),
    ]

    operations = [
        migrations.RunPython(create_crypto_subcategories, delete_crypto_subcategories),
    ]

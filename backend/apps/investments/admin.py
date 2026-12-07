from django.contrib import admin

from .models import CryptoQuote, Investment, InvestmentCategory

admin.site.register(InvestmentCategory)
admin.site.register(Investment)
admin.site.register(CryptoQuote)

from django.contrib import admin

from .models import Investment, InvestmentCategory

admin.site.register(InvestmentCategory)
admin.site.register(Investment)

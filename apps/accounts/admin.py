from django.contrib import admin

from .models import Account, AccountTransaction


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('name', 'account_type', 'initial_balance', 'currency')
    list_filter = ('account_type', 'currency')


@admin.register(AccountTransaction)
class AccountTransactionAdmin(admin.ModelAdmin):
    list_display = ('date', 'account', 'kind', 'name', 'amount')
    list_filter = ('account', 'kind', 'date')
    search_fields = ('name',)
    date_hierarchy = 'date'

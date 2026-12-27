import datetime
from decimal import Decimal

from django.db import models
from django.utils.translation import gettext_lazy as _lazy


class Account(models.Model):
    TYPE_CHECKING = 'checking'
    TYPE_SAVINGS = 'savings'
    TYPE_INVESTMENT = 'investment'
    TYPE_CHOICES = [
        (TYPE_CHECKING, _lazy('Checking')),
        (TYPE_SAVINGS, _lazy('Savings')),
        (TYPE_INVESTMENT, _lazy('Investment')),
    ]

    class Meta:
        ordering = ('account_type', 'name')

    name = models.CharField(max_length=80, unique=True)
    account_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_CHECKING)
    initial_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    currency = models.CharField(max_length=10, default='PLN')

    def __str__(self):
        return f'{self.name} ({self.currency})'


class AccountTransaction(models.Model):
    KIND_INCOME = 'income'
    KIND_TRANSFER_IN = 'transfer_in'
    KIND_TRANSFER_OUT = 'transfer_out'
    KIND_CHOICES = [
        (KIND_INCOME, _lazy('Income')),
        (KIND_TRANSFER_IN, _lazy('Savings Transfer In')),
        (KIND_TRANSFER_OUT, _lazy('Transfer Out')),
    ]

    class Meta:
        ordering = ('-date', '-pk')

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='transactions')
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_INCOME)
    name = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField(default=datetime.date.today, db_index=True)

    def __str__(self):
        return f'{self.date} {self.account.name} {self.kind} {self.amount:.2f}'

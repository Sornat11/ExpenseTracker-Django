from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Account, AccountTransaction
from apps.accounts.reports import cashflow_kpis, get_accounts_with_balances, savings_growth_chart_data
from apps.expenses.models import Expense


class AccountsModuleTests(TestCase):
    def test_account_balances_and_savings_growth_chart(self):
        acc = Account.objects.create(
            name='Savings Plus',
            account_type=Account.TYPE_SAVINGS,
            initial_balance=Decimal('1000.00'),
        )
        AccountTransaction.objects.create(
            account=acc,
            kind=AccountTransaction.KIND_TRANSFER_IN,
            name='Transfer Jan',
            amount=Decimal('500.00'),
            date='2026-01-15',
        )
        AccountTransaction.objects.create(
            account=acc,
            kind=AccountTransaction.KIND_TRANSFER_IN,
            name='Transfer Feb',
            amount=Decimal('750.00'),
            date='2026-02-15',
        )

        balances = get_accounts_with_balances()
        self.assertEqual(balances[0]['current_balance'], Decimal('2250.00'))

        chart = savings_growth_chart_data()
        self.assertEqual(chart['labels'], ['2026-01', '2026-02'])
        self.assertEqual(chart['balances'], [1500.0, 2250.0])

        resp = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Savings Plus')

    def test_csv_import_records_income_and_savings_transfers(self):
        csv_content = (
            "Data operacji;Opis;Kwota\n"
            "2026-12-01;Wynagrodzenie;5000,00\n"
            "2026-12-02;AUTOOSZCZĘDZANIE-PRZELEW;-200,00\n"
            "2026-12-03;Biedronka;-100,00\n"
        ).encode('utf-8')

        upload = SimpleUploadedFile('statement.csv', csv_content, content_type='text/csv')
        self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        resp = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'commit', 'col_date': '0', 'col_name': '1', 'col_amount': '2', 'sign_mode': 'negative_only', 'skip_transfers': 'on'},
            follow=True
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Expense.objects.count(), 1)
        self.assertEqual(AccountTransaction.objects.filter(kind=AccountTransaction.KIND_INCOME).count(), 1)
        self.assertEqual(AccountTransaction.objects.filter(kind=AccountTransaction.KIND_TRANSFER_IN).count(), 1)

        kpis = cashflow_kpis()
        self.assertEqual(kpis['total_income'], Decimal('5000.00'))
        self.assertEqual(kpis['total_expenses'], Decimal('100.00'))
        self.assertEqual(kpis['total_savings_balance'], Decimal('200.00'))
        self.assertEqual(kpis['auto_savings_total'], Decimal('200.00'))
        self.assertEqual(kpis['auto_savings_pct'], 100.0)
        self.assertEqual(kpis['savings_rate_pct'], 98.0)

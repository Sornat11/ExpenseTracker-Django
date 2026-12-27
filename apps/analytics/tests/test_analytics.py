from django.test import TestCase
from django.urls import reverse

from apps.expenses.models import Category, Expense


class AnalyticsAndTrendTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Food')
        Expense.objects.create(name='A', amount=100, date='2025-01-10', category=self.cat)
        Expense.objects.create(name='B', amount=150, date='2025-02-10', category=self.cat)
        Expense.objects.create(name='C', amount=200, date='2025-03-10', category=self.cat)

    def test_analytics_view_renders_charts_and_kpis(self):
        response = self.client.get(reverse('expenses:analytics'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['kpis']['count'], 3)
        self.assertEqual(response.context['monthly_chart']['labels'], ['2025-01', '2025-02', '2025-03'])
        self.assertEqual(response.context['monthly_chart']['trend'], [100.0, 150.0, 200.0])
        self.assertEqual(response.context['kpis']['mom_change_pct'], 33.3)
        self.assertFalse(response.context['use_weekly_chart'])

    def test_single_month_analytics_switches_to_weekly_chart(self):
        response = self.client.get(
            reverse('expenses:analytics'),
            {'date_from': '2025-02-01', 'date_to': '2025-02-28'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['use_weekly_chart'])
        self.assertEqual(len(response.context['period_chart']['labels']), 1)

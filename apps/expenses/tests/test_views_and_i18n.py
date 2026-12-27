from django.test import Client, TestCase
from django.urls import reverse

from apps.expenses.models import Category, Expense


class ExpenseListViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.cat_food = Category.objects.create(name='Food')
        cls.cat_travel = Category.objects.create(name='Travel')
        Expense.objects.create(name='Pizza', amount=50, date='2024-01-10', category=cls.cat_food)
        Expense.objects.create(name='Burger', amount=30, date='2024-01-12', category=cls.cat_food)
        Expense.objects.create(name='Flight', amount=300, date='2024-02-01', category=cls.cat_travel)

    def test_expense_list_view_status_code(self):
        response = self.client.get(reverse('expenses:expense-list'))
        self.assertEqual(response.status_code, 200)

    def test_expense_list_view_context(self):
        response = self.client.get(reverse('expenses:expense-list'))
        self.assertIn('form', response.context)
        self.assertIn('object_list', response.context)
        self.assertIn('total_spent', response.context)
        self.assertIn('summary_per_category', response.context)
        self.assertIn('summary_per_year_month', response.context)

    def test_expense_list_filter_by_name(self):
        response = self.client.get(reverse('expenses:expense-list'), {'name': 'Pizza'})
        expenses = response.context['object_list']
        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0].name, 'Pizza')

    def test_expense_list_filter_by_date_range(self):
        response = self.client.get(
            reverse('expenses:expense-list'), {'date_from': '2024-01-01', 'date_to': '2024-01-31'}
        )
        expenses = response.context['object_list']
        self.assertEqual(len(expenses), 2)

    def test_expense_list_filter_by_category(self):
        response = self.client.get(reverse('expenses:expense-list'), {'category': [self.cat_travel.id]})
        expenses = response.context['object_list']
        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0].name, 'Flight')

    def test_expense_list_sort_by_date_desc(self):
        response = self.client.get(reverse('expenses:expense-list'), {'sort_by': 'date', 'order': 'desc'})
        expenses = response.context['object_list']
        self.assertEqual(expenses[0].name, 'Flight')

    def test_expense_list_sort_by_category_asc(self):
        response = self.client.get(reverse('expenses:expense-list'), {'sort_by': 'category', 'order': 'asc'})
        expenses = response.context['object_list']
        self.assertEqual(expenses[0].category.name, 'Food')

    def test_invalid_date_range_in_list_view_does_not_crash(self):
        response = self.client.get(
            reverse('expenses:expense-list'),
            {'date_from': '2025-03-01', 'date_to': '2025-01-01'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'cannot be later than')


class CategoryListViewTest(TestCase):
    def setUp(self):
        food = Category.objects.create(name='Food')
        travel = Category.objects.create(name='Travel')
        Expense.objects.create(name='Lunch', amount=100, category=food)
        Expense.objects.create(name='Trip', amount=500, category=travel)

    def test_category_list_with_expense_count(self):
        response = self.client.get(reverse('expenses:category-list'))
        categories = response.context['object_list']
        self.assertEqual(len(categories), 2)
        food_category = next(cat for cat in categories if cat.name == 'Food')
        travel_category = next(cat for cat in categories if cat.name == 'Travel')
        self.assertEqual(food_category.expenses_count, 1)
        self.assertEqual(travel_category.expenses_count, 1)


class GenericViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = Category.objects.create(name="Food")
        self.expense = Expense.objects.create(
            name="Dinner",
            amount=50,
            category=self.category,
            date="2024-01-01"
        )

    def test_category_create_view_get(self):
        response = self.client.get(reverse('expenses:category-create'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'categories/category_create.html')

    def test_category_create_view_post(self):
        response = self.client.post(reverse('expenses:category-create'), {'name': 'Travel'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Category.objects.filter(name='Travel').exists())
        self.assertRedirects(response, reverse('expenses:category-list'))

    def test_category_update_view_post(self):
        response = self.client.post(
            reverse('expenses:category-edit', kwargs={'pk': self.category.pk}),
            {'name': 'Updated Food'}
        )
        self.assertEqual(response.status_code, 302)
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, 'Updated Food')
        self.assertRedirects(response, reverse('expenses:category-list'))

    def test_expense_delete_view_post(self):
        response = self.client.post(reverse('expenses:expense-delete', kwargs={'pk': self.expense.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Expense.objects.filter(pk=self.expense.pk).exists())
        self.assertRedirects(response, reverse('expenses:expense-list'))


class ExpenseListPaginationTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Food")
        for i in range(7):
            Expense.objects.create(
                name=f"Expense {i}",
                amount=10,
                category=self.category,
                date="2024-01-01"
            )

    def test_pagination_first_page(self):
        response = self.client.get(reverse('expenses:expense-list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['object_list']), 5)
        self.assertTrue(response.context['page_obj'].has_next())

    def test_pagination_second_page(self):
        response = self.client.get(reverse('expenses:expense-list'), {'page': 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['object_list']), 2)


class LocalizationTests(TestCase):
    def test_language_switching_pl_and_en(self):
        list_url = reverse('expenses:expense-list')

        resp_en = self.client.get(list_url)
        self.assertContains(resp_en, 'Total Amount Spent')

        self.client.post(reverse('set_language'), {'language': 'pl', 'next': list_url})
        resp_pl = self.client.get(list_url)
        self.assertContains(resp_pl, 'Łączna kwota wydatków')

        self.client.post(reverse('set_language'), {'language': 'en', 'next': list_url})
        resp_en_again = self.client.get(list_url)
        self.assertContains(resp_en_again, 'Total Amount Spent')

    def test_builtin_category_names_are_translated_in_polish(self):
        cat = Category.objects.create(name='Food & Groceries')
        Expense.objects.create(name='Biedronka', amount=50, date='2026-12-01', category=cat)
        list_url = reverse('expenses:expense-list')

        self.client.post(reverse('set_language'), {'language': 'pl', 'next': list_url})
        resp_pl = self.client.get(list_url)
        self.assertContains(resp_pl, 'Jedzenie i zakupy')


class SettingsAndExportTests(TestCase):
    def test_settings_view_and_csv_export(self):
        cat = Category.objects.create(name='Food')
        Expense.objects.create(name='Lunch', amount=25.50, date='2026-12-01', category=cat)

        resp_settings = self.client.get(reverse('expenses:settings'))
        self.assertEqual(resp_settings.status_code, 200)
        self.assertEqual(resp_settings.context['expenses_count'], 1)
        self.assertContains(resp_settings, 'Fintech Navy')

        resp_export = self.client.get(reverse('expenses:export-csv'))
        self.assertEqual(resp_export.status_code, 200)
        self.assertIn('2026-12-01;Lunch;25.50;Food', resp_export.content.decode('utf-8-sig'))

    def test_bulk_manage_view_updates_creates_category_and_saves_rule(self):
        from apps.expenses.models import CategoryRule

        exp1 = Expense.objects.create(name='LOCAL BAKERY', amount=12.00, date='2026-12-02')
        exp2 = Expense.objects.create(name='OLD ITEM', amount=5.00, date='2026-12-03')

        manage_url = reverse('expenses:expense-manage')
        resp_get = self.client.get(manage_url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(len(resp_get.context['object_list']), 2)

        resp_post = self.client.post(
            manage_url,
            {
                'row_id': [str(exp1.id), str(exp2.id)],
                f'name_{exp1.id}': 'LOCAL BAKERY',
                f'date_{exp1.id}': '2026-12-02',
                f'amount_{exp1.id}': '14.50',
                f'category_{exp1.id}': 'Bakery',
                f'save_rule_{exp1.id}': 'on',
                f'delete_{exp2.id}': 'on',
            },
            follow=True
        )
        self.assertEqual(resp_post.status_code, 200)
        exp1.refresh_from_db()
        self.assertEqual(float(exp1.amount), 14.50)
        self.assertEqual(exp1.category.name, 'Bakery')
        self.assertFalse(Expense.objects.filter(pk=exp2.id).exists())
        self.assertTrue(CategoryRule.objects.filter(keyword='LOCAL BAKERY', category__name='Bakery').exists())

    def test_auto_categorize_proposal_modal_and_apply(self):
        cat_food = Category.objects.create(name='Food & Groceries')
        Expense.objects.create(name='GREEN MARKET KRAKOW', amount=30.00, date='2026-12-01', category=cat_food)
        unassigned = Expense.objects.create(name='GREEN MARKET WARSZAWA', amount=45.00, date='2026-12-05')

        manage_url = reverse('expenses:expense-manage')
        resp_propose = self.client.post(manage_url, {'action': 'auto_categorize'}, follow=True)
        self.assertEqual(resp_propose.status_code, 200)
        proposals = resp_propose.context['autocat_proposals']
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]['category'], 'Food & Groceries')
        self.assertEqual(proposals[0]['source'], 'ml')

        resp_apply = self.client.post(
            manage_url,
            {
                'action': 'apply_autocat',
                'autocat_id': [str(unassigned.id)],
                f'autocat_apply_{unassigned.id}': 'on',
                f'autocat_cat_{unassigned.id}': 'Food & Groceries',
            },
            follow=True
        )
        self.assertEqual(resp_apply.status_code, 200)
        unassigned.refresh_from_db()
        self.assertEqual(unassigned.category.name, 'Food & Groceries')

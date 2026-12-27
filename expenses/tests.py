import datetime
from django.test import TestCase, Client
from expenses.models import Category, Expense
from .forms import ExpenseSearchForm
from django.urls import reverse


class CategoryModelTest(TestCase):

    def test_string_representation(self):
        category = Category.objects.create(name="Groceries")
        self.assertEqual(str(category), "Groceries")

    def test_category_ordering(self):
        Category.objects.create(name="Zebra")
        Category.objects.create(name="Apple")
        categories = Category.objects.all()
        self.assertEqual(categories[0].name, "Apple")


class ExpenseModelTest(TestCase):

    def setUp(self):
        self.category = Category.objects.create(name="Transport")

    def test_string_representation(self):
        expense = Expense.objects.create(
            name="Bus ticket",
            amount=3.50,
            category=self.category,
            date=datetime.date(2024, 1, 1)
        )
        expected_str = "2024-01-01 Bus ticket 3.50"
        self.assertEqual(str(expense), expected_str)

    def test_expense_ordering(self):
        expense1 = Expense.objects.create(
            name="Bus ticket",
            amount=3.50,
            category=self.category,
            date=datetime.date(2024, 1, 2)
        )
        expense2 = Expense.objects.create(
            name="Tram ticket",
            amount=4.00,
            category=self.category,
            date=datetime.date(2024, 1, 1)
        )
        expenses = Expense.objects.all()
        # Najnowszy powinien być pierwszy (po dacie malejąco)
        self.assertEqual(expenses[0], expense1)
        self.assertEqual(expenses[1], expense2)

    def test_create_expense_without_category(self):
        expense = Expense.objects.create(
            name="No category expense",
            amount=10.00,
            date=datetime.date.today()
        )
        self.assertIsNone(expense.category)
        self.assertEqual(expense.name, "No category expense")


class ExpenseSearchFormTest(TestCase):

    def setUp(self):
        self.category1 = Category.objects.create(name="Groceries")
        self.category2 = Category.objects.create(name="Transport")

    def test_form_valid_data(self):
        form_data = {
            'name': 'Lunch',
            'date_from': '2024-01-01',
            'date_to': '2024-02-01',
            'category': [self.category1.id, self.category2.id],
            'sort_by': 'date',
            'order': 'asc'
        }
        form = ExpenseSearchForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['name'], 'Lunch')

    def test_form_without_dates(self):
        form_data = {
            'name': 'Lunch',
            'category': [self.category1.id],
            'sort_by': 'category',
            'order': 'desc'
        }
        form = ExpenseSearchForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_invalid_date_range(self):
        form_data = {
            'date_from': '2024-03-01',
            'date_to': '2024-02-01'
        }
        form = ExpenseSearchForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn(
            "The start date (date_from) cannot be later than the end date (date_to).",
            form.non_field_errors()
        )

    def test_empty_form_is_valid(self):
        form = ExpenseSearchForm(data={})
        self.assertTrue(form.is_valid())

    def test_default_sort_and_order(self):
        form_data = {
            'name': 'Coffee'
        }
        form = ExpenseSearchForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.fields['sort_by'].initial, 'date')
        self.assertEqual(form.fields['order'].initial, 'asc')


class ExpenseListViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.cat_food = Category.objects.create(name='Food')
        cls.cat_travel = Category.objects.create(name='Travel')
        Expense.objects.create(name='Pizza', amount=50,
                               date='2024-01-10', category=cls.cat_food)
        Expense.objects.create(name='Burger', amount=30,
                               date='2024-01-12', category=cls.cat_food)
        Expense.objects.create(name='Flight', amount=300,
                               date='2024-02-01', category=cls.cat_travel)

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
        response = self.client.get(
            reverse('expenses:expense-list'), {'name': 'Pizza'})
        expenses = response.context['object_list']
        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0].name, 'Pizza')

    def test_expense_list_filter_by_date_range(self):
        response = self.client.get(reverse(
            'expenses:expense-list'), {'date_from': '2024-01-01', 'date_to': '2024-01-31'})
        expenses = response.context['object_list']
        self.assertEqual(len(expenses), 2)

    def test_expense_list_filter_by_category(self):
        response = self.client.get(
            reverse('expenses:expense-list'), {'category': [self.cat_travel.id]})
        expenses = response.context['object_list']
        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0].name, 'Flight')

    def test_expense_list_sort_by_date_desc(self):
        response = self.client.get(
            reverse('expenses:expense-list'), {'sort_by': 'date', 'order': 'desc'})
        expenses = response.context['object_list']
        self.assertEqual(expenses[0].name, 'Flight')

    def test_expense_list_sort_by_category_asc(self):
        response = self.client.get(
            reverse('expenses:expense-list'), {'sort_by': 'category', 'order': 'asc'})
        expenses = response.context['object_list']
        self.assertEqual(expenses[0].category.name, 'Food')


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
        travel_category = next(
            cat for cat in categories if cat.name == 'Travel')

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
        response = self.client.post(
            reverse('expenses:category-create'), {'name': 'Travel'})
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
        response = self.client.post(
            reverse('expenses:expense-delete', kwargs={'pk': self.expense.pk}))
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

        response = self.client.get(
            reverse('expenses:expense-list'), {'page': 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['object_list']), 2)


class AnalyticsAndTrendTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Food')
        Expense.objects.create(name='A', amount=100, date='2025-01-10', category=self.cat)
        Expense.objects.create(name='B', amount=150, date='2025-02-10', category=self.cat)
        Expense.objects.create(name='C', amount=200, date='2025-03-10', category=self.cat)

    def test_invalid_date_range_in_list_view_does_not_crash(self):
        response = self.client.get(
            reverse('expenses:expense-list'),
            {'date_from': '2025-03-01', 'date_to': '2025-01-01'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'cannot be later than')

    def test_analytics_view_renders_charts_and_kpis(self):
        response = self.client.get(reverse('expenses:analytics'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['kpis']['count'], 3)
        self.assertEqual(response.context['monthly_chart']['labels'], ['2025-01', '2025-02', '2025-03'])
        self.assertEqual(response.context['monthly_chart']['trend'], [100.0, 150.0, 200.0])
        self.assertEqual(response.context['kpis']['mom_change_pct'], 33.3)


class CsvImportTests(TestCase):
    def test_csv_upload_preview_commit_and_duplicate_detection(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        csv_content = (
            "Data operacji;Opis;Kwota;Kategoria\n"
            "2025-02-01;Biedronka;-45,50 PLN;Groceries\n"
            "2025-02-02;Salary;5000,00 PLN;Income\n"
        ).encode('utf-8')

        upload = SimpleUploadedFile('bank.csv', csv_content, content_type='text/csv')
        resp_upload = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp_upload.status_code, 200)
        self.assertEqual(resp_upload.context['counts']['ready'], 1)
        self.assertEqual(resp_upload.context['counts']['skipped'], 1)

        resp_commit = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'commit', 'col_date': '0', 'col_name': '1', 'col_amount': '2', 'col_category': '3', 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp_commit.status_code, 200)
        self.assertEqual(Expense.objects.count(), 1)
        exp = Expense.objects.first()
        self.assertEqual(exp.name, 'Biedronka')
        self.assertEqual(float(exp.amount), 45.50)
        self.assertEqual(exp.category.name, 'Groceries')

        # Re-uploading the same file should detect the duplicate
        upload2 = SimpleUploadedFile('bank.csv', csv_content, content_type='text/csv')
        resp_dup = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload2, 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp_dup.context['counts']['ready'], 0)
        self.assertEqual(resp_dup.context['counts']['duplicate'], 1)

    def test_pko_bp_csv_format_with_blokada_and_multi_column_description(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        pko_csv = (
            '"Data operacji","Data waluty","Typ transakcji","Kwota","Waluta","Saldo po transakcji","Opis transakcji","","","","",""\n'
            '"","2026-12-26","Blokada","-3.61","PLN","W rozliczeniu","Tytuł: BLIK INTERNET: ALLEGRO.PL  ","Lokalizacja: Adres: allegro.pl","","","",""\n'
            '"2026-12-24","2026-12-23","Zakup w terminalu - kod mobilny","-34.50","PLN","+3946.77","Tytuł: 00000095744409316  ","Numer telefonu: 48695140724","Lokalizacja: Adres: ZABKA ZH005 K.1 Miasto: KRASOCIN Kraj: POLSKA","\'Operacja: 00000095744409316","",""\n'
            '"2026-12-23","2026-12-23","Przelew na telefon przychodz. zew.","-379.21","PLN","+6559.06","Rachunek odbiorcy: 79 1140 2004 0000 3102 7915 6647","Nazwa odbiorcy: BASIA MATCZAK","Tytuł: GAZ  OD: 48695140724 DO: 485*****140","","",""\n'
            '"2026-12-23","2026-12-23","Przelew na konto","+5896.49","PLN","+6938.27","Rachunek nadawcy: 46 1600","Nazwa nadawcy: COMARCH","Tytuł: Wynagrodzenie","","",""\n'
        ).encode('cp1250')

        upload = SimpleUploadedFile('pko.csv', pko_csv, content_type='text/csv')
        resp = self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['counts']['ready'], 3)
        self.assertEqual(resp.context['counts']['skipped'], 1)
        self.assertEqual(resp.context['counts']['invalid'], 0)

        preview = resp.context['preview_rows']
        self.assertEqual(preview[0]['date'], '2026-12-26')
        self.assertEqual(preview[0]['name'], 'allegro.pl')
        self.assertEqual(preview[0]['category'], 'Shopping')
        self.assertEqual(preview[1]['name'], 'ZABKA ZH005 K.1')
        self.assertEqual(preview[1]['category'], 'Food & Groceries')
        self.assertEqual(preview[2]['name'], 'BASIA MATCZAK - GAZ')
        self.assertEqual(preview[2]['category'], 'Bills & Utilities')

    def test_inline_edit_and_save_category_rule_applies_to_matching_rows(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from expenses.models import CategoryRule

        csv_content = (
            "Data;Opis;Kwota\n"
            "2026-12-01;MY CUSTOM SHOP;-25.00\n"
            "2026-12-05;MY CUSTOM SHOP;-40.00\n"
        ).encode('utf-8')

        upload = SimpleUploadedFile('custom.csv', csv_content, content_type='text/csv')
        self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )

        resp_preview = self.client.post(
            reverse('expenses:csv-import'),
            {
                'action': 'preview',
                'col_date': '0',
                'col_name': '1',
                'col_amount': '2',
                'sign_mode': 'negative_only',
                'auto_categorize': 'on',
                'row_name_1': 'MY CUSTOM SHOP',
                'row_category_1': 'Hobbies',
                'save_rule_1': 'on',
            },
            follow=True
        )
        self.assertEqual(resp_preview.status_code, 200)
        self.assertTrue(CategoryRule.objects.filter(keyword='MY CUSTOM SHOP', category__name='Hobbies').exists())
        preview = resp_preview.context['preview_rows']
        self.assertEqual(preview[0]['category'], 'Hobbies')
        self.assertEqual(preview[1]['category'], 'Hobbies')

    def test_csv_preview_pagination_and_uncategorized_counts(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        rows = ["Data;Opis;Kwota"]
        for i in range(105):
            rows.append(f"2026-12-01;UNKNOWN STORE {i};-10.00")
        csv_content = "\n".join(rows).encode('utf-8')

        upload = SimpleUploadedFile('many.csv', csv_content, content_type='text/csv')
        self.client.post(
            reverse('expenses:csv-import'),
            {'action': 'upload', 'csv_file': upload, 'sign_mode': 'negative_only'},
            follow=True
        )
        resp_p1 = self.client.get(reverse('expenses:csv-import'))
        self.assertEqual(len(resp_p1.context['preview_rows']), 100)
        self.assertEqual(resp_p1.context['counts']['uncategorized'], 105)

        resp_p2 = self.client.get(reverse('expenses:csv-import'), {'preview_page': 2, 'preview_filter': 'uncategorized'})
        self.assertEqual(len(resp_p2.context['preview_rows']), 5)

        Expense.objects.create(name='No Cat', amount=12.34, date='2026-12-01')
        resp_list = self.client.get(reverse('expenses:expense-list'))
        self.assertEqual(resp_list.context['uncategorized_count'], 1)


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

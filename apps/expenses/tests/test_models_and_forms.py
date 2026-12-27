import datetime
from django.test import TestCase

from apps.expenses.forms import ExpenseSearchForm
from apps.expenses.models import Category, Expense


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

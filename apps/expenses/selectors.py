from django.db.models import Count

from .forms import ExpenseSearchForm
from .models import Category, CategoryRule, Expense


def filter_expenses(request_get, queryset=None):
    """Apply ExpenseSearchForm filters and return (form, filtered_queryset, sort_by, order)."""
    if queryset is None:
        queryset = Expense.objects.select_related('category').all()

    form = ExpenseSearchForm(request_get)
    sort_by = 'date'
    order = 'asc'

    if form.is_valid():
        name = (form.cleaned_data.get('name') or '').strip()
        date_from = form.cleaned_data.get('date_from')
        date_to = form.cleaned_data.get('date_to')
        categories = form.cleaned_data.get('category')
        sort_by = form.cleaned_data.get('sort_by') or 'date'
        order = form.cleaned_data.get('order') or 'asc'

        if name:
            queryset = queryset.filter(name__icontains=name)
        if date_from:
            queryset = queryset.filter(date__gte=date_from)
        if date_to:
            queryset = queryset.filter(date__lte=date_to)
        if categories:
            queryset = queryset.filter(category__in=categories)

    return form, queryset, sort_by, order


def get_categories_with_expense_count():
    return Category.objects.annotate(expenses_count=Count('expense'))


def get_uncategorized_expenses_count(queryset=None):
    qs = queryset if queryset is not None else Expense.objects.all()
    return qs.filter(category__isnull=True).count()


def get_all_category_rules():
    return CategoryRule.objects.select_related('category').all()

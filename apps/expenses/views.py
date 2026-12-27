from django.db.models import F
from django.views.generic.list import ListView

from apps.analytics.reports import (
    build_category_breakdown,
    build_monthly_breakdown,
    summary_per_category,
    summary_per_year_month,
    total_spent,
)
from .models import Category, Expense
from .selectors import (
    filter_expenses,
    get_all_category_rules,
    get_categories_with_expense_count,
    get_uncategorized_expenses_count,
)


class ExpenseListView(ListView):
    model = Expense
    paginate_by = 5

    def get_context_data(self, *, object_list=None, **kwargs):
        queryset = object_list if object_list is not None else self.object_list
        form, queryset, sort_by, order = filter_expenses(self.request.GET, queryset)

        if sort_by == 'category':
            queryset = queryset.order_by(
                F('category').desc() if order == 'desc' else F('category').asc())
        elif sort_by == 'date':
            queryset = queryset.order_by(
                F('date').desc() if order == 'desc' else F('date').asc())

        total = total_spent(queryset)
        category_summary = summary_per_category(queryset)
        year_month_summary = summary_per_year_month(queryset)

        return super().get_context_data(
            form=form,
            object_list=queryset,
            total_spent=total,
            summary_per_category=category_summary,
            summary_per_year_month=year_month_summary,
            category_breakdown=build_category_breakdown(category_summary, total),
            monthly_breakdown=build_monthly_breakdown(year_month_summary),
            uncategorized_count=get_uncategorized_expenses_count(queryset),
            sort_by=sort_by,
            order=order,
            **kwargs
        )


class CategoryListView(ListView):
    model = Category
    template_name = 'categories/category_list.html'

    def get_queryset(self):
        return get_categories_with_expense_count()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['rules'] = get_all_category_rules()
        context['uncategorized_count'] = get_uncategorized_expenses_count()
        return context

from django.urls import path, reverse_lazy
from django.views.generic import CreateView, DeleteView, UpdateView

from apps.analytics.views import AnalyticsView
from apps.imports.views import CsvImportView
from .models import Category, CategoryRule, Expense
from .views import (
    CategoryListView,
    ExpenseBulkManageView,
    ExpenseListView,
    ExportCsvView,
    SettingsView,
)


urlpatterns = [
    path('expense/list/',
         ExpenseListView.as_view(),
         name='expense-list'),
    path('manage/',
         ExpenseBulkManageView.as_view(),
         name='expense-manage'),
    path('analytics/',
         AnalyticsView.as_view(),
         name='analytics'),
    path('import-csv/',
         CsvImportView.as_view(),
         name='csv-import'),
    path('expense/create/',
         CreateView.as_view(
             model=Expense,
             fields='__all__',
             success_url=reverse_lazy('expenses:expense-list'),
             template_name='expenses/expense_create.html'
         ),
         name='expense-create'),
    path('expense/<int:pk>/edit/',
         UpdateView.as_view(
             model=Expense,
             fields='__all__',
             success_url=reverse_lazy('expenses:expense-list'),
             template_name='expenses/expense_update.html'
         ),
         name='expense-edit'),
    path('expense/<int:pk>/delete/',
         DeleteView.as_view(
             model=Expense,
             success_url=reverse_lazy('expenses:expense-list'),
             template_name='expenses/expense_delete.html'
         ),
         name='expense-delete'),

    path('category/list/',
         CategoryListView.as_view(),
         name='category-list'),
    path('category/create/',
         CreateView.as_view(
             model=Category,
             fields='__all__',
             success_url=reverse_lazy('expenses:category-list'),
             template_name='categories/category_create.html'
         ),
         name='category-create'),
    path('category/<int:pk>/edit/',
         UpdateView.as_view(
             model=Category,
             fields=['name'],
             success_url=reverse_lazy('expenses:category-list'),
             template_name='categories/category_update.html'
         ),
         name='category-edit'),
    path('category/<int:pk>/delete/',
         DeleteView.as_view(
             model=Category,
             success_url=reverse_lazy('expenses:category-list'),
             template_name='categories/category_delete.html'
         ),
         name='category-delete'),
    path('category-rule/<int:pk>/delete/',
         DeleteView.as_view(
             model=CategoryRule,
             success_url=reverse_lazy('expenses:category-list'),
             template_name='categories/category_delete.html'
         ),
         name='category-rule-delete'),
    path('settings/',
         SettingsView.as_view(),
         name='settings'),
    path('export-csv/',
         ExportCsvView.as_view(),
         name='export-csv'),
]

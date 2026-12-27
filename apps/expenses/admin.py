from django.contrib import admin

from .models import Category, CategoryRule, Expense


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('date', 'name', 'amount', 'category')
    list_filter = ('category', 'date')
    search_fields = ('name',)
    date_hierarchy = 'date'


@admin.register(CategoryRule)
class CategoryRuleAdmin(admin.ModelAdmin):
    list_display = ('keyword', 'category')
    list_filter = ('category',)
    search_fields = ('keyword',)

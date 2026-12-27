import datetime
from decimal import Decimal

from django.db import transaction

from apps.expenses.models import Category, CategoryRule, Expense
from apps.expenses.services import save_category_rule


class DjangoExpenseImportStore:
    """Django ORM adapter implementing ExpenseImportStore."""

    def get_rule_pairs(self) -> list[tuple[str, str]]:
        return sorted(
            [(r.keyword.lower(), r.category.name) for r in CategoryRule.objects.select_related('category').all()],
            key=lambda item: len(item[0]),
            reverse=True,
        )

    def get_labeled_samples(self) -> list[tuple[str, str]]:
        return list(
            Expense.objects
            .filter(category__isnull=False)
            .exclude(category__name__iexact='Savings')
            .exclude(category__name__iexact='Oszczędności')
            .values_list('name', 'category__name')
        )

    def get_category_name_by_id(self, category_id: str) -> str:
        if not category_id:
            return ''
        cat = Category.objects.filter(pk=category_id).first()
        return cat.name if cat else ''

    def get_existing_keys(self, dates: set[datetime.date]) -> set[tuple[datetime.date, str, Decimal]]:
        if not dates:
            return set()
        return {
            (exp['date'], exp['name'], exp['amount'])
            for exp in Expense.objects.filter(date__in=dates).values('date', 'name', 'amount')
        }

    def save_rule(self, keyword: str, category_name: str) -> bool:
        return save_category_rule(keyword, category_name) is not None

    def bulk_create_expenses(self, items: list[dict]) -> int:
        with transaction.atomic():
            cat_cache = {c.name.lower(): c for c in Category.objects.all()}
            expenses_to_create = []
            for item in items:
                cat_obj = None
                cat_name = (item.get('category') or '').strip()
                if cat_name:
                    cat_obj = cat_cache.get(cat_name.lower())
                    if cat_obj is None:
                        cat_obj = Category.objects.create(name=cat_name[:50])
                        cat_cache[cat_name.lower()] = cat_obj
                expenses_to_create.append(Expense(
                    date=datetime.date.fromisoformat(item['date']),
                    name=item['name'],
                    amount=Decimal(item['amount']),
                    category=cat_obj,
                ))
            Expense.objects.bulk_create(expenses_to_create)
            return len(expenses_to_create)

import csv
import datetime
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView
from django.views.generic.list import ListView

from apps.analytics.reports import (
    build_category_breakdown,
    build_monthly_breakdown,
    summary_per_category,
    summary_per_year_month,
    total_spent,
)
from apps.imports.services.adapters import DjangoExpenseImportStore
from apps.imports.services.categorization import AUTO_CATEGORY_RULES, auto_categorize_text
from apps.imports.services.ml_categorizer import LocalExpenseClassifier
from .models import Category, CategoryRule, Expense
from .selectors import (
    filter_expenses,
    get_all_category_rules,
    get_categories_with_expense_count,
    get_uncategorized_expenses_count,
)
from .services import normalize_category_name, save_category_rule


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


class SettingsView(TemplateView):
    template_name = 'expenses/settings.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'expenses_count': Expense.objects.count(),
            'categories_count': Category.objects.count(),
            'rules_count': CategoryRule.objects.count(),
            'uncategorized_count': get_uncategorized_expenses_count(),
        })
        return context


class ExportCsvView(View):
    def get(self, request):
        response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        response['Content-Disposition'] = 'attachment; filename="expenses_export.csv"'
        writer = csv.writer(response, delimiter=';')
        writer.writerow(['Date', 'Name', 'Amount', 'Category'])
        for exp in Expense.objects.select_related('category').order_by('-date', '-pk'):
            writer.writerow([
                exp.date.isoformat(),
                exp.name,
                f'{exp.amount:.2f}',
                exp.category.name if exp.category else '',
            ])
        return response


class ExpenseBulkManageView(View):
    template_name = 'expenses/expense_manage.html'
    paginate_by = 50

    def get(self, request):
        form, queryset, sort_by, order = filter_expenses(request.GET)
        only_uncategorized = request.GET.get('only_uncategorized') == '1'
        if only_uncategorized:
            queryset = queryset.filter(category__isnull=True)

        if sort_by == 'category':
            queryset = queryset.order_by(
                F('category').desc() if order == 'desc' else F('category').asc(), '-date'
            )
        else:
            queryset = queryset.order_by(
                F('date').desc() if order == 'desc' else F('date').asc(), '-pk'
            )

        page_obj = Paginator(queryset, self.paginate_by).get_page(request.GET.get('page', 1))
        categories = list(Category.objects.order_by('name'))
        autocat_proposals = request.session.pop('autocat_proposals', None)
        builtin_cats = {name for name, _ in AUTO_CATEGORY_RULES}
        all_category_names = sorted(builtin_cats | {c.name for c in categories})

        return render(request, self.template_name, {
            'form': form,
            'page_obj': page_obj,
            'object_list': page_obj.object_list,
            'categories': categories,
            'all_category_names': all_category_names,
            'autocat_proposals': autocat_proposals,
            'only_uncategorized': only_uncategorized,
            'uncategorized_total': get_uncategorized_expenses_count(),
            'sort_by': sort_by,
            'order': order,
        })

    def post(self, request):
        action = request.POST.get('action', 'save')
        next_qs = request.POST.get('next_qs', '')
        target = reverse('expenses:expense-manage')

        if action == 'auto_categorize':
            store = DjangoExpenseImportStore()
            db_rules = store.get_rule_pairs()
            classifier = LocalExpenseClassifier(store.get_labeled_samples())
            proposals = []

            for exp in Expense.objects.filter(category__isnull=True).order_by('-date', '-pk'):
                matched_rule = auto_categorize_text(exp.name, db_rules=db_rules)
                if matched_rule:
                    is_db_rule = bool(auto_categorize_text(exp.name, db_rules=db_rules) and not auto_categorize_text(exp.name))
                    proposals.append({
                        'id': exp.id,
                        'date': exp.date.isoformat(),
                        'name': exp.name,
                        'amount': f'{exp.amount:.2f}',
                        'category': matched_rule,
                        'source': 'rule' if is_db_rule else 'keyword',
                        'confidence': 100,
                    })
                else:
                    ml_cat, ml_pct = classifier.predict_with_details(exp.name)
                    if ml_cat:
                        proposals.append({
                            'id': exp.id,
                            'date': exp.date.isoformat(),
                            'name': exp.name,
                            'amount': f'{exp.amount:.2f}',
                            'category': ml_cat,
                            'source': 'ml',
                            'confidence': ml_pct,
                        })

            if not proposals:
                messages.info(request, _("No automatic category matches found for remaining expenses."))
            else:
                request.session['autocat_proposals'] = proposals
            return redirect(f'{target}?{next_qs}' if next_qs else target)

        if action == 'apply_autocat':
            proposal_ids = request.POST.getlist('autocat_id')
            applied = 0
            with transaction.atomic():
                expenses_by_id = {
                    str(e.pk): e
                    for e in Expense.objects.filter(pk__in=proposal_ids, category__isnull=True)
                }
                cat_cache = {c.name.lower(): c for c in Category.objects.all()}
                for pid in proposal_ids:
                    if request.POST.get(f'autocat_apply_{pid}') != 'on':
                        continue
                    exp = expenses_by_id.get(pid)
                    cat_name = normalize_category_name(request.POST.get(f'autocat_cat_{pid}', ''))
                    if not exp or not cat_name:
                        continue
                    cat_obj = cat_cache.get(cat_name.lower())
                    if cat_obj is None:
                        cat_obj = Category.objects.create(name=cat_name)
                        cat_cache[cat_name.lower()] = cat_obj
                    exp.category = cat_obj
                    exp.save(update_fields=['category'])
                    applied += 1

            messages.success(
                request,
                _("Auto-categorized %(count)s uncategorized expense(s).") % {'count': applied}
            )
            return redirect(f'{target}?{next_qs}' if next_qs else target)

        row_ids = request.POST.getlist('row_id')
        if not row_ids:
            return redirect(f'{target}?{next_qs}' if next_qs else target)

        updated_count = 0
        deleted_count = 0
        rules_count = 0

        with transaction.atomic():
            expenses_by_id = {
                str(e.pk): e
                for e in Expense.objects.select_related('category').filter(pk__in=row_ids)
            }
            cat_cache = {c.name.lower(): c for c in Category.objects.all()}

            for rid in row_ids:
                exp = expenses_by_id.get(rid)
                if exp is None:
                    continue

                if request.POST.get(f'delete_{rid}') == 'on':
                    exp.delete()
                    deleted_count += 1
                    continue

                new_name = ' '.join((request.POST.get(f'name_{rid}') or '').split())[:50]
                raw_cat = normalize_category_name(request.POST.get(f'category_{rid}', ''))
                raw_date = (request.POST.get(f'date_{rid}') or '').strip()
                raw_amount = (request.POST.get(f'amount_{rid}') or '').strip()

                changed = False
                if new_name and new_name != exp.name:
                    exp.name = new_name
                    changed = True

                if raw_date:
                    try:
                        parsed_date = datetime.date.fromisoformat(raw_date)
                        if parsed_date != exp.date:
                            exp.date = parsed_date
                            changed = True
                    except ValueError:
                        pass

                if raw_amount:
                    try:
                        parsed_amount = Decimal(raw_amount.replace(',', '.')).quantize(Decimal('0.01'))
                        if parsed_amount != exp.amount:
                            exp.amount = parsed_amount
                            changed = True
                    except (InvalidOperation, ValueError):
                        pass

                new_cat_obj = None
                if raw_cat:
                    new_cat_obj = cat_cache.get(raw_cat.lower())
                    if new_cat_obj is None:
                        new_cat_obj = Category.objects.create(name=raw_cat)
                        cat_cache[raw_cat.lower()] = new_cat_obj

                if new_cat_obj != exp.category:
                    exp.category = new_cat_obj
                    changed = True

                if changed:
                    exp.save()
                    updated_count += 1

                if request.POST.get(f'save_rule_{rid}') == 'on' and exp.name and exp.category:
                    rule = save_category_rule(exp.name, exp.category.name)
                    if rule:
                        rules_count += 1
                        Expense.objects.filter(
                            category__isnull=True,
                            name__icontains=rule.keyword,
                        ).update(category=exp.category)

        messages.success(
            request,
            _("Saved %(updated)s change(s), deleted %(deleted)s row(s), saved %(rules)s rule(s).") % {
                'updated': updated_count,
                'deleted': deleted_count,
                'rules': rules_count,
            }
        )
        return redirect(f'{target}?{next_qs}' if next_qs else target)

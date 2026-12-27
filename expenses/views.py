import datetime
from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView
from django.views.generic.list import ListView

from .csv_import import (
    AUTO_CATEGORY_RULES,
    build_import_preview,
    decode_csv_bytes,
    guess_column_mapping,
    normalize_category_name,
    parse_csv_text,
    save_category_rule,
)
from .forms import ExpenseSearchForm
from .models import Category, CategoryRule, Expense
from .reports import (
    analytics_kpis,
    category_chart_data,
    daily_spending_with_trend,
    get_categories_with_expense_count,
    monthly_spending_with_trend,
    summary_per_category,
    summary_per_year_month,
    total_spent,
    weekly_spending_with_trend,
)


def _apply_expense_filters(request_get, queryset):
    """Apply ExpenseSearchForm filters and return (form, filtered_queryset, sort_by, order)."""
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


def _preset_date_range(preset):
    """Return (date_from, date_to) for quick analytics period presets."""
    today = datetime.date.today()
    if preset == 'prev_month':
        first_this_month = today.replace(day=1)
        last_prev_month = first_this_month - datetime.timedelta(days=1)
        return last_prev_month.replace(day=1), last_prev_month
    if preset == '3m':
        return today - datetime.timedelta(days=90), today
    if preset == '6m':
        return today - datetime.timedelta(days=180), today
    if preset == 'year':
        return today.replace(month=1, day=1), today
    return None, None


class ExpenseListView(ListView):
    model = Expense
    paginate_by = 5

    def get_context_data(self, *, object_list=None, **kwargs):
        queryset = object_list if object_list is not None else self.object_list
        form, queryset, sort_by, order = _apply_expense_filters(self.request.GET, queryset)

        if sort_by == 'category':
            queryset = queryset.order_by(
                F('category').desc() if order == 'desc' else F('category').asc())
        elif sort_by == 'date':
            queryset = queryset.order_by(
                F('date').desc() if order == 'desc' else F('date').asc())

        total = total_spent(queryset)
        category_summary = summary_per_category(queryset)
        year_month_summary = summary_per_year_month(queryset)

        total_float = float(total) if total else 0.0
        category_breakdown = sorted(
            [
                {
                    'name': _('Uncategorized') if name == '-' else name,
                    'raw_name': name,
                    'amount': amount,
                    'pct': round((float(amount) / total_float) * 100, 1) if total_float > 0 else 0.0,
                }
                for name, amount in category_summary.items()
            ],
            key=lambda item: item['amount'],
            reverse=True,
        )

        ym_list = list(year_month_summary)
        max_month = max((float(r['total_amount']) for r in ym_list), default=0.0)
        monthly_breakdown = [
            {
                'label': f"{r['year']}-{r['month']:02d}",
                'amount': r['total_amount'],
                'pct': round((float(r['total_amount']) / max_month) * 100, 1) if max_month > 0 else 0.0,
            }
            for r in ym_list
        ]

        return super().get_context_data(
            form=form,
            object_list=queryset,
            total_spent=total,
            summary_per_category=category_summary,
            summary_per_year_month=year_month_summary,
            category_breakdown=category_breakdown,
            monthly_breakdown=monthly_breakdown,
            uncategorized_count=queryset.filter(category__isnull=True).count(),
            sort_by=sort_by,
            order=order,
            **kwargs
        )


class AnalyticsView(TemplateView):
    template_name = 'expenses/analytics.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        preset = self.request.GET.get('preset', '')
        queryset = Expense.objects.select_related('category').all()

        get_params = self.request.GET.copy()
        preset_from, preset_to = _preset_date_range(preset)
        if preset_from and preset_to and not get_params.get('date_from') and not get_params.get('date_to'):
            get_params['date_from'] = preset_from.isoformat()
            get_params['date_to'] = preset_to.isoformat()

        form, queryset, _, _ = _apply_expense_filters(get_params, queryset)

        exclude_savings = self.request.GET.get('exclude_savings') == '1'
        if exclude_savings:
            queryset = queryset.exclude(category__name__iexact='Savings').exclude(category__name__iexact='Oszczędności')

        monthly_chart = monthly_spending_with_trend(queryset)
        use_weekly = len(monthly_chart['labels']) <= 1
        period_chart = weekly_spending_with_trend(queryset) if use_weekly else monthly_chart

        context.update({
            'form': form,
            'active_preset': preset,
            'exclude_savings': exclude_savings,
            'date_from_val': get_params.get('date_from', ''),
            'date_to_val': get_params.get('date_to', ''),
            'selected_categories': get_params.getlist('category'),
            'kpis': analytics_kpis(queryset),
            'use_weekly_chart': use_weekly,
            'period_chart': period_chart,
            'monthly_chart': monthly_chart,
            'daily_chart': daily_spending_with_trend(queryset),
            'category_chart': category_chart_data(queryset),
        })
        return context


class CsvImportView(View):
    template_name = 'expenses/csv_import.html'
    session_key = 'csv_import_payload'

    def get(self, request):
        payload = request.session.get(self.session_key)
        context = {'categories': Category.objects.all()}
        if payload:
            auto_categorize = payload.get('auto_categorize', True)
            skip_transfers = payload.get('skip_transfers', True)
            row_overrides = payload.get('row_overrides', {})
            preview_rows, counts = build_import_preview(
                payload['headers'],
                payload['rows'],
                payload['mapping'],
                sign_mode=payload.get('sign_mode', 'negative_only'),
                default_category_id=payload.get('default_category_id', ''),
                auto_categorize=auto_categorize,
                row_overrides=row_overrides,
                skip_transfers=skip_transfers,
            )
            builtin_cats = {name for name, _ in AUTO_CATEGORY_RULES}
            db_cats = set(Category.objects.values_list('name', flat=True))
            override_cats = {v.get('category', '') for v in row_overrides.values() if v.get('category')}
            all_category_names = sorted(builtin_cats | db_cats | override_cats)

            preview_filter = request.GET.get('preview_filter', 'all')
            if preview_filter == 'uncategorized':
                filtered_rows = [r for r in preview_rows if r['status'] == 'ready' and not r['category']]
            elif preview_filter in ('ready', 'duplicate', 'skipped', 'invalid'):
                filtered_rows = [r for r in preview_rows if r['status'] == preview_filter]
            else:
                preview_filter = 'all'
                filtered_rows = preview_rows

            paginator = Paginator(filtered_rows, 100)
            page_obj = paginator.get_page(request.GET.get('preview_page', 1))

            context.update({
                'has_file': True,
                'filename': payload['filename'],
                'headers': payload['headers'],
                'mapping': payload['mapping'],
                'sign_mode': payload.get('sign_mode', 'negative_only'),
                'default_category_id': payload.get('default_category_id', ''),
                'auto_categorize': auto_categorize,
                'skip_transfers': skip_transfers,
                'all_category_names': all_category_names,
                'preview_rows': page_obj.object_list,
                'preview_page_obj': page_obj,
                'preview_filter': preview_filter,
                'total_rows': len(preview_rows),
                'filtered_total': len(filtered_rows),
                'counts': counts,
            })
        return render(request, self.template_name, context)

    def post(self, request):
        action = request.POST.get('action', 'upload')

        if action == 'clear':
            request.session.pop(self.session_key, None)
            return redirect('expenses:csv-import')

        if action == 'upload':
            uploaded = request.FILES.get('csv_file')
            if not uploaded:
                messages.error(request, _('Please select a CSV file to upload.'))
                return redirect('expenses:csv-import')

            text = decode_csv_bytes(uploaded.read())
            headers, rows = parse_csv_text(text)
            if not headers or not rows:
                messages.error(request, _('Could not find any data rows in the uploaded CSV.'))
                return redirect('expenses:csv-import')

            mapping = guess_column_mapping(headers)
            request.session[self.session_key] = {
                'filename': uploaded.name,
                'headers': headers,
                'rows': rows,
                'mapping': mapping,
                'sign_mode': request.POST.get('sign_mode', 'negative_only'),
                'default_category_id': request.POST.get('default_category_id', ''),
                'auto_categorize': True,
                'skip_transfers': True,
                'row_overrides': {},
            }
            return redirect('expenses:csv-import')

        payload = request.session.get(self.session_key)
        if not payload:
            messages.error(request, _('Upload session expired. Please upload the CSV file again.'))
            return redirect('expenses:csv-import')

        mapping = {
            'date': request.POST.get('col_date', payload['mapping']['date']),
            'name': request.POST.get('col_name', payload['mapping']['name']),
            'amount': request.POST.get('col_amount', payload['mapping']['amount']),
            'category': request.POST.get('col_category', ''),
        }
        sign_mode = request.POST.get('sign_mode', 'negative_only')
        default_category_id = request.POST.get('default_category_id', '')
        auto_categorize = request.POST.get('auto_categorize') == 'on'
        skip_transfers = request.POST.get('skip_transfers') == 'on'

        row_overrides = payload.get('row_overrides', {})
        saved_rules_count = 0
        for key, val in request.POST.items():
            if key.startswith('row_name_'):
                row_id = key[len('row_name_'):]
                entry = row_overrides.get(row_id, {})
                entry['name'] = val.strip()
                entry['category'] = normalize_category_name(request.POST.get(f'row_category_{row_id}', ''))
                entry['skip'] = request.POST.get(f'row_skip_{row_id}') == 'on'
                row_overrides[row_id] = entry

                if request.POST.get(f'save_rule_{row_id}') == 'on' and entry['name'] and entry['category']:
                    if save_category_rule(entry['name'], entry['category']):
                        saved_rules_count += 1

        payload['mapping'] = mapping
        payload['sign_mode'] = sign_mode
        payload['default_category_id'] = default_category_id
        payload['auto_categorize'] = auto_categorize
        payload['skip_transfers'] = skip_transfers
        payload['row_overrides'] = row_overrides
        request.session[self.session_key] = payload

        if saved_rules_count:
            messages.success(
                request,
                _("Saved %(count)s category pattern(s).") % {'count': saved_rules_count}
            )

        if action == 'preview':
            pf = request.POST.get('preview_filter', 'all')
            pp = request.POST.get('preview_page', '1')
            return redirect(f"{reverse('expenses:csv-import')}?preview_filter={pf}&preview_page={pp}")

        if action == 'commit':
            preview_rows, counts = build_import_preview(
                payload['headers'],
                payload['rows'],
                mapping,
                sign_mode=sign_mode,
                default_category_id=default_category_id,
                auto_categorize=auto_categorize,
                row_overrides=row_overrides,
                skip_transfers=skip_transfers,
            )
            ready_items = [item for item in preview_rows if item['status'] == 'ready']
            if not ready_items:
                messages.warning(request, _('No new expenses to import.'))
                return redirect('expenses:csv-import')

            with transaction.atomic():
                cat_cache = {c.name.lower(): c for c in Category.objects.all()}
                expenses_to_create = []
                for item in ready_items:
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

            request.session.pop(self.session_key, None)
            messages.success(
                request,
                _("Imported %(imported)s expenses (skipped %(dups)s duplicates, %(skipped)s non-expenses).") % {
                    'imported': len(expenses_to_create),
                    'dups': counts['duplicate'],
                    'skipped': counts['skipped'],
                }
            )
            return redirect('expenses:expense-list')

        return redirect('expenses:csv-import')


class CategoryListView(ListView):
    model = Category
    template_name = 'categories/category_list.html'

    def get_queryset(self):
        return get_categories_with_expense_count()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['rules'] = CategoryRule.objects.select_related('category').all()
        context['uncategorized_count'] = Expense.objects.filter(category__isnull=True).count()
        return context

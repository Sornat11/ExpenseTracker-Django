from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View

from apps.expenses.models import Category
from .services.categorization import AUTO_CATEGORY_RULES
from .services.csv_parser import decode_csv_bytes, guess_column_mapping, parse_csv_text
from .services.importer import apply_post_overrides, build_import_preview, commit_csv_import


class CsvImportView(View):
    template_name = 'imports/csv_import.html'
    session_key = 'csv_import_payload'

    def get(self, request):
        payload = request.session.get(self.session_key)
        context = {'categories': Category.objects.all()}
        if not payload:
            return render(request, self.template_name, context)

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

        page_obj = Paginator(filtered_rows, 100).get_page(request.GET.get('preview_page', 1))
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

            headers, rows = parse_csv_text(decode_csv_bytes(uploaded.read()))
            if not headers or not rows:
                messages.error(request, _('Could not find any data rows in the uploaded CSV.'))
                return redirect('expenses:csv-import')

            request.session[self.session_key] = {
                'filename': uploaded.name,
                'headers': headers,
                'rows': rows,
                'mapping': guess_column_mapping(headers),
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

        overrides, saved_rules_count = apply_post_overrides(
            request.POST, payload.get('row_overrides', {})
        )
        payload.update({
            'mapping': {
                'date': request.POST.get('col_date', payload['mapping']['date']),
                'name': request.POST.get('col_name', payload['mapping']['name']),
                'amount': request.POST.get('col_amount', payload['mapping']['amount']),
                'category': request.POST.get('col_category', ''),
            },
            'sign_mode': request.POST.get('sign_mode', 'negative_only'),
            'default_category_id': request.POST.get('default_category_id', ''),
            'auto_categorize': request.POST.get('auto_categorize') == 'on',
            'skip_transfers': request.POST.get('skip_transfers') == 'on',
            'row_overrides': overrides,
        })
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
            imported, imported_flows, counts = commit_csv_import(payload)
            if imported == 0 and imported_flows == 0:
                messages.warning(request, _('No new expenses to import.'))
                return redirect('expenses:csv-import')

            request.session.pop(self.session_key, None)
            messages.success(
                request,
                _("Imported %(imported)s expenses and %(flows)s account transactions (skipped %(dups)s duplicates).") % {
                    'imported': imported,
                    'flows': imported_flows,
                    'dups': counts['duplicate'],
                }
            )
            return redirect('expenses:expense-list')

        return redirect('expenses:csv-import')

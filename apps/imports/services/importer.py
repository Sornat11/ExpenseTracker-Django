from decimal import Decimal

from apps.accounts.models import AccountTransaction
from apps.accounts.services import record_account_flows
from apps.expenses.services import normalize_category_name
from .adapters import DjangoExpenseImportStore
from .bank_extractors import extract_description
from .categorization import auto_categorize_text, is_internal_transfer
from .csv_parser import parse_amount, parse_date
from .ml_categorizer import LocalExpenseClassifier
from .ports import ExpenseImportStore


def _resolve_row_date(row, date_idx, fallback_date_indices):
    raw_date = row[date_idx] if date_idx < len(row) else ''
    parsed_date = parse_date(raw_date)
    if parsed_date is None:
        for fb_idx in fallback_date_indices:
            if fb_idx < len(row):
                parsed_date = parse_date(row[fb_idx])
                if parsed_date is not None:
                    raw_date = row[fb_idx]
                    break
    return raw_date, parsed_date


def _resolve_row_category(
    row, name_idx, cat_idx, clean_name, override, auto_categorize, db_rules, default_cat_name, classifier=None
):
    raw_cat = row[cat_idx].strip() if (cat_idx is not None and cat_idx < len(row)) else ''
    resolved_cat = raw_cat[:50] if raw_cat else ''
    match_note = ''
    if override.get('category'):
        resolved_cat = ' '.join(override['category'].split())[:50]
    elif not resolved_cat and auto_categorize:
        full_text = ' '.join(c for c in row[name_idx:] if c) + ' ' + clean_name
        resolved_cat = auto_categorize_text(full_text, db_rules=db_rules)
        if resolved_cat:
            has_keyword = bool(auto_categorize_text(full_text))
            match_note = 'Keyword' if has_keyword else 'Rule'
        elif classifier is not None:
            ml_cat, ml_pct = classifier.predict_with_details(clean_name)
            if ml_cat:
                resolved_cat = ml_cat
                match_note = f'ML {ml_pct}%'
    return (resolved_cat or default_cat_name), match_note


def build_import_preview(
    headers,
    rows,
    mapping,
    sign_mode='negative_only',
    default_category_id='',
    auto_categorize=True,
    row_overrides=None,
    skip_transfers=True,
    store: ExpenseImportStore | None = None,
):
    """Validate rows, detect duplicates via store, and return preview items + counts."""
    store = store or DjangoExpenseImportStore()
    date_idx = int(mapping['date'])
    name_idx = int(mapping['name'])
    amount_idx = int(mapping['amount'])
    cat_idx = int(mapping['category']) if str(mapping.get('category', '')).isdigit() else None
    row_overrides = row_overrides or {}

    db_rules = store.get_rule_pairs()
    classifier = LocalExpenseClassifier(store.get_labeled_samples()) if auto_categorize else None
    default_cat_name = store.get_category_name_by_id(default_category_id)
    fallback_date_indices = [
        i for i, h in enumerate(headers)
        if i != date_idx and ('data' in h.lower() or 'date' in h.lower())
    ]

    parsed_candidates = []
    candidate_dates = set()

    for row_num, row in enumerate(rows, start=1):
        override = row_overrides.get(str(row_num), {})
        raw_date, parsed_date = _resolve_row_date(row, date_idx, fallback_date_indices)
        raw_amount = row[amount_idx] if amount_idx < len(row) else ''
        parsed_amount = parse_amount(raw_amount)

        raw_cat = row[cat_idx].strip() if (cat_idx is not None and cat_idx < len(row)) else ''
        clean_name = extract_description(row, name_idx) or (raw_cat[:50] if raw_cat else 'Imported expense')
        if override.get('name'):
            clean_name = ' '.join(override['name'].split())[:50]

        resolved_cat, match_note = _resolve_row_category(
            row, name_idx, cat_idx, clean_name, override, auto_categorize, db_rules, default_cat_name, classifier
        )

        if override.get('skip'):
            parsed_candidates.append({
                'row_num': row_num,
                'date': parsed_date.isoformat() if parsed_date else raw_date,
                'name': clean_name,
                'amount': str(abs(parsed_amount)) if parsed_amount is not None else raw_amount,
                'category': resolved_cat,
                'status': 'skipped',
                'reason': 'Skipped manually',
            })
            continue

        if skip_transfers and is_internal_transfer(' '.join(c for c in row[name_idx:] if c) + ' ' + clean_name):
            parsed_candidates.append({
                'row_num': row_num,
                'date': parsed_date.isoformat() if parsed_date else raw_date,
                'name': clean_name,
                'amount': str(abs(parsed_amount)) if parsed_amount is not None else raw_amount,
                'category': resolved_cat,
                'status': 'skipped',
                'reason': 'Internal / savings transfer',
                'flow_kind': AccountTransaction.KIND_TRANSFER_IN if (parsed_date and parsed_amount is not None and parsed_amount < 0) else '',
            })
            continue

        if parsed_date is None or parsed_amount is None:
            parsed_candidates.append({
                'row_num': row_num,
                'date': raw_date,
                'name': clean_name,
                'amount': raw_amount,
                'category': resolved_cat,
                'status': 'invalid',
                'reason': 'Invalid date or amount',
            })
            continue

        if parsed_amount == Decimal('0.00'):
            parsed_candidates.append({
                'row_num': row_num,
                'date': parsed_date.isoformat(),
                'name': clean_name,
                'amount': '0.00',
                'category': resolved_cat,
                'status': 'skipped',
                'reason': 'Zero amount',
            })
            continue

        if sign_mode == 'negative_only' and parsed_amount > 0:
            parsed_candidates.append({
                'row_num': row_num,
                'date': parsed_date.isoformat(),
                'name': clean_name,
                'amount': str(parsed_amount),
                'category': resolved_cat,
                'status': 'skipped',
                'reason': 'Income / positive amount',
                'flow_kind': AccountTransaction.KIND_INCOME,
            })
            continue

        final_amount = abs(parsed_amount)
        candidate_dates.add(parsed_date)
        parsed_candidates.append({
            'row_num': row_num,
            'date': parsed_date.isoformat(),
            'date_obj': parsed_date,
            'name': clean_name,
            'amount': str(final_amount),
            'amount_dec': final_amount,
            'category': resolved_cat,
            'status': 'ready',
            'reason': match_note,
        })

    existing_keys = store.get_existing_keys(candidate_dates)
    seen_in_file = set()
    counts = {'ready': 0, 'duplicate': 0, 'skipped': 0, 'invalid': 0, 'uncategorized': 0, 'flows': 0}

    for item in parsed_candidates:
        if item.get('flow_kind'):
            counts['flows'] += 1
        if item['status'] == 'ready':
            key = (item['date_obj'], item['name'], item['amount_dec'])
            if key in existing_keys or key in seen_in_file:
                item['status'] = 'duplicate'
                item['reason'] = 'Already in database' if key in existing_keys else 'Duplicate in CSV'
            else:
                seen_in_file.add(key)
                if not item['category']:
                    counts['uncategorized'] += 1
        counts[item['status']] += 1

    return parsed_candidates, counts


def apply_post_overrides(post_data, existing_overrides, store: ExpenseImportStore | None = None):
    """Extract inline row edits from POST data and persist any checked category rules."""
    store = store or DjangoExpenseImportStore()
    overrides = dict(existing_overrides)
    saved_rules_count = 0

    for key, val in post_data.items():
        if key.startswith('row_name_'):
            row_id = key[len('row_name_'):]
            entry = overrides.get(row_id, {})
            entry['name'] = val.strip()
            entry['category'] = normalize_category_name(post_data.get(f'row_category_{row_id}', ''))
            entry['skip'] = post_data.get(f'row_skip_{row_id}') == 'on'
            overrides[row_id] = entry

            if post_data.get(f'save_rule_{row_id}') == 'on' and entry['name'] and entry['category']:
                if store.save_rule(entry['name'], entry['category']):
                    saved_rules_count += 1

    return overrides, saved_rules_count


def commit_csv_import(payload, store: ExpenseImportStore | None = None):
    """Validate ready rows and bulk-create expenses + account flows. Returns (imported_expenses, imported_flows, counts)."""
    store = store or DjangoExpenseImportStore()
    preview_rows, counts = build_import_preview(
        payload['headers'],
        payload['rows'],
        payload['mapping'],
        sign_mode=payload.get('sign_mode', 'negative_only'),
        default_category_id=payload.get('default_category_id', ''),
        auto_categorize=payload.get('auto_categorize', True),
        row_overrides=payload.get('row_overrides', {}),
        skip_transfers=payload.get('skip_transfers', True),
        store=store,
    )
    ready_items = [item for item in preview_rows if item['status'] == 'ready']
    imported_expenses = store.bulk_create_expenses(ready_items) if ready_items else 0

    flow_items = [item for item in preview_rows if item.get('flow_kind')]
    imported_flows = record_account_flows(flow_items) if flow_items else 0
    return imported_expenses, imported_flows, counts

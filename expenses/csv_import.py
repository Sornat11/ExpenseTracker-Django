import csv
import datetime
import io
import re
from decimal import Decimal, InvalidOperation

from django.utils.translation import gettext as _
from .models import Category, CategoryRule, Expense

ENCODINGS = ('utf-8-sig', 'utf-8', 'cp1250', 'iso-8859-2', 'latin-1')
DATE_FORMATS = ('%Y-%m-%d', '%d.%m.%Y', '%d-%m-%Y', '%Y/%m/%d', '%d/%m/%Y')

AUTO_CATEGORY_RULES = [
    ('Savings', (
        'autooszcz', 'oszczednosci', 'oszczędności', 'lokata', 'ike', 'ikze',
    )),
    ('Food & Groceries', (
        'zabka', 'żabka', 'biedronka', 'lidl', 'auchan', 'carrefour', 'kaufland',
        'dino', 'lewiatan', 'netto', 'aldi', 'stokrotka', 'piekarnia', 'cukiernia',
        'restauracja', 'pizzeria', 'pizza', 'kebab', 'mcdonald', 'kfc', 'burger',
        'starbucks', 'costa', 'cafe', 'kawa', 'bar ', 'bistro', 'uber eats', 'glovo', 'pyszne',
    )),
    ('Transport', (
        'orlen', 'bp ', 'shell', 'circle k', 'lotos', 'moya', 'amic',
        'mpk', 'ztm', 'jakdojade', 'pkp', 'intercity', 'koleje', 'uber', 'bolt',
        'freenow', 'parking', 'autostrada', 'etoll', 'krakow.pl', 'bilet',
    )),
    ('Bills & Utilities', (
        'gaz', 'tauron', 'pge', 'enea', 'energa', 'pgnig', 'wodociagi', 'czynsz',
        'orange', 'play', 'plus gsm', 'polkomtel', 't-mobile', 'vectra', 'upc', 'netia', 'inetia',
        'ubezpieczenie', 'pzu', 'warta', 'allianz',
    )),
    ('Entertainment', (
        'kino', 'cinema', 'multikino', 'helios', 'netflix', 'spotify', 'playstation',
        'xbox', 'steam', 'nintendo', 'hbo', 'disney', 'youtube', 'tidal', 'empik',
        'teatr', 'koncert', 'biletomat', 'ebilet',
    )),
    ('Shopping', (
        'allegro', 'amazon', 'zalando', 'vinted', 'olx', 'media expert', 'rtv euro',
        'x-kom', 'morele', 'ikea', 'leroy', 'castorama', 'obi', 'pepco', 'action',
        'tedi', 'rossmann', 'hebe', 'douglas', 'sephora', 'zara', 'hm', 'reserved',
    )),
    ('Health', (
        'apteka', 'gemini', 'doz', 'medica', 'luxmed', 'medicover', 'enel-med',
        'stomatolog', 'dentysta', 'lekarz', 'przychodnia', 'szpital',
    )),
]


def normalize_category_name(name):
    """Map a localized built-in category name back to its canonical English name."""
    cleaned = ' '.join((name or '').split())[:50]
    if not cleaned:
        return ''
    for canonical, _keywords in AUTO_CATEGORY_RULES:
        if cleaned.lower() == _(canonical).lower():
            return canonical
    return cleaned


def auto_categorize_text(text, db_rules=None):
    """Return a matching category name based on saved DB rules first, then built-in keywords."""
    haystack = (text or '').lower()
    if not haystack:
        return ''
    if db_rules:
        for keyword_lower, cat_name in db_rules:
            if keyword_lower and keyword_lower in haystack:
                return cat_name
    for category_name, keywords in AUTO_CATEGORY_RULES:
        if any(kw in haystack for kw in keywords):
            return category_name
    return ''


def save_category_rule(keyword, category_name):
    """Create category if missing and save/update a CategoryRule for keyword."""
    clean_kw = ' '.join((keyword or '').split())[:100]
    clean_cat = ' '.join((category_name or '').split())[:50]
    if not clean_kw or not clean_cat:
        return None
    cat_obj = Category.objects.filter(name__iexact=clean_cat).first()
    if cat_obj is None:
        cat_obj = Category.objects.create(name=clean_cat)
    existing_rule = CategoryRule.objects.filter(keyword__iexact=clean_kw).first()
    if existing_rule:
        existing_rule.category = cat_obj
        existing_rule.save(update_fields=['category'])
        return existing_rule
    return CategoryRule.objects.create(keyword=clean_kw, category=cat_obj)


def decode_csv_bytes(raw_bytes):
    """Decode uploaded CSV bytes using common UTF-8 and Central European encodings."""
    for enc in ENCODINGS:
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode('utf-8', errors='replace')


def parse_csv_text(text):
    """Parse CSV text into (headers, rows), skipping leading metadata lines if needed."""
    sample = '\n'.join(text.splitlines()[:10])
    delimiter = ';'
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=';,\t')
        delimiter = dialect.delimiter
    except csv.Error:
        if sample.count(';') >= sample.count(','):
            delimiter = ';'
        else:
            delimiter = ','

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not all_rows:
        return [], []

    header_idx = 0
    for idx, row in enumerate(all_rows):
        non_empty = sum(1 for c in row if c.strip())
        if non_empty >= 3:
            header_idx = idx
            break

    headers = [h.strip() or f'Column {i + 1}' for i, h in enumerate(all_rows[header_idx])]
    data_rows = []
    for row in all_rows[header_idx + 1:]:
        if len(row) < len(headers):
            row = row + [''] * (len(headers) - len(row))
        data_rows.append(row[:len(headers)])

    return headers, data_rows


def guess_column_mapping(headers):
    """Guess date, name, amount, and category column indices from header names."""
    mapping = {'date': 0, 'name': 1 if len(headers) > 1 else 0, 'amount': 2 if len(headers) > 2 else 0, 'category': ''}
    lowered = [h.lower() for h in headers]

    def find_first(keywords):
        for idx, h in enumerate(lowered):
            if any(kw in h for kw in keywords):
                return idx
        return None

    date_idx = find_first(('data operacji', 'data transakcji', 'data', 'date', 'booking'))
    name_idx = find_first(('opis', 'tytuł', 'tytul', 'odbiorca', 'kontrahent', 'nazwa', 'description', 'merchant', 'name', 'title'))
    amount_idx = find_first(('kwota', 'wartość', 'wartosc', 'amount', 'value'))
    cat_idx = find_first(('kategoria', 'category'))

    if date_idx is not None:
        mapping['date'] = date_idx
    if name_idx is not None:
        mapping['name'] = name_idx
    if amount_idx is not None:
        mapping['amount'] = amount_idx
    if cat_idx is not None:
        mapping['category'] = str(cat_idx)

    return mapping


def parse_date(value):
    """Parse common date strings (including ISO datetime prefixes) into datetime.date."""
    cleaned = (value or '').strip()
    if not cleaned:
        return None
    date_part = cleaned.split(' ')[0].split('T')[0]
    for fmt in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(date_part, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value):
    """Parse localized bank amount strings like '-1 234,56 PLN' into Decimal."""
    cleaned = (value or '').strip()
    if not cleaned:
        return None
    cleaned = cleaned.replace('\xa0', '').replace(' ', '')
    cleaned = re.sub(r'[^\d,.\-+]', '', cleaned)
    if not cleaned:
        return None

    if ',' in cleaned and '.' in cleaned:
        if cleaned.rfind(',') > cleaned.rfind('.'):
            cleaned = cleaned.replace('.', '').replace(',', '.')
        else:
            cleaned = cleaned.replace(',', '')
    elif ',' in cleaned:
        cleaned = cleaned.replace(',', '.')

    try:
        return Decimal(cleaned).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return None


def _extract_smart_description(row, name_idx):
    """Extract a clean merchant/recipient description from single or multi-column bank descriptions."""
    raw_primary = row[name_idx] if name_idx < len(row) else ''
    tail_cells = [c.strip() for c in row[name_idx:] if c and c.strip()]
    if not tail_cells:
        return ''

    location = ''
    recipient = ''
    title = ''

    for cell in tail_cells:
        lower = cell.lower()
        if lower.startswith('lokalizacja:'):
            loc = cell.split(':', 1)[1].strip()
            loc = re.sub(r'^Adres:\s*', '', loc, flags=re.IGNORECASE)
            loc = re.sub(r'\s+Miasto:.*$', '', loc, flags=re.IGNORECASE)
            location = loc.strip()
        elif lower.startswith('nazwa odbiorcy:') or lower.startswith('nazwa nadawcy:'):
            recipient = cell.split(':', 1)[1].strip()
        elif lower.startswith('tytuł:') or lower.startswith('tytul:'):
            t = cell.split(':', 1)[1].strip()
            t = re.sub(r'\s+OD:\s*\d.*$', '', t, flags=re.IGNORECASE).strip()
            t = re.sub(r'^BLIK INTERNET:\s*', '', t, flags=re.IGNORECASE).strip()
            title = t

    if location:
        is_numeric_ref = title.replace(' ', '').isdigit()
        if title and not is_numeric_ref and title.lower() not in location.lower():
            return f"{location} ({title})"[:50]
        return location[:50]

    if recipient:
        if title and title.upper() != 'PRZELEW' and not title.startswith('PRZELEW NA TELEFON'):
            return f"{recipient} - {title}"[:50]
        return recipient[:50]

    if title and not title.isdigit():
        return title[:50]

    return ' '.join(raw_primary.split())[:50]


INTERNAL_TRANSFER_KEYWORDS = (
    'autooszcz', 'rachunek oszczednosciowy', 'rachunek oszczędnościowy',
    'przelew wlasny', 'przelew własny', 'lokata',
)


def is_internal_transfer(text):
    """Return True if the transaction description looks like an internal/savings transfer."""
    haystack = (text or '').lower()
    return any(kw in haystack for kw in INTERNAL_TRANSFER_KEYWORDS)


def build_import_preview(
    headers,
    rows,
    mapping,
    sign_mode='negative_only',
    default_category_id='',
    auto_categorize=True,
    row_overrides=None,
    skip_transfers=True,
):
    """Validate rows, detect duplicates against DB, and return preview items + counts."""
    date_idx = int(mapping['date'])
    name_idx = int(mapping['name'])
    amount_idx = int(mapping['amount'])
    cat_idx = int(mapping['category']) if str(mapping.get('category', '')).isdigit() else None
    row_overrides = row_overrides or {}

    db_rules = sorted(
        [(r.keyword.lower(), r.category.name) for r in CategoryRule.objects.select_related('category').all()],
        key=lambda item: len(item[0]),
        reverse=True,
    )

    fallback_date_indices = [
        i for i, h in enumerate(headers)
        if i != date_idx and ('data' in h.lower() or 'date' in h.lower())
    ]

    default_cat_name = ''
    if default_category_id:
        cat_obj = Category.objects.filter(pk=default_category_id).first()
        if cat_obj:
            default_cat_name = cat_obj.name

    parsed_candidates = []
    candidate_dates = set()

    for row_num, row in enumerate(rows, start=1):
        override = row_overrides.get(str(row_num), {})

        raw_date = row[date_idx] if date_idx < len(row) else ''
        parsed_date = parse_date(raw_date)
        if parsed_date is None:
            for fb_idx in fallback_date_indices:
                if fb_idx < len(row):
                    parsed_date = parse_date(row[fb_idx])
                    if parsed_date is not None:
                        raw_date = row[fb_idx]
                        break

        raw_amount = row[amount_idx] if amount_idx < len(row) else ''
        raw_cat = row[cat_idx].strip() if (cat_idx is not None and cat_idx < len(row)) else ''

        parsed_amount = parse_amount(raw_amount)
        clean_name = _extract_smart_description(row, name_idx) or (raw_cat[:50] if raw_cat else 'Imported expense')
        if override.get('name'):
            clean_name = ' '.join(override['name'].split())[:50]

        resolved_cat = raw_cat[:50] if raw_cat else ''
        if override.get('category') is not None and override.get('category') != '':
            resolved_cat = ' '.join(override['category'].split())[:50]
        elif not resolved_cat and auto_categorize:
            full_text = ' '.join(c for c in row[name_idx:] if c) + ' ' + clean_name
            resolved_cat = auto_categorize_text(full_text, db_rules=db_rules)
        if not resolved_cat:
            resolved_cat = default_cat_name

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

        if sign_mode == 'negative_only':
            if parsed_amount > 0:
                parsed_candidates.append({
                    'row_num': row_num,
                    'date': parsed_date.isoformat(),
                    'name': clean_name,
                    'amount': str(parsed_amount),
                    'category': resolved_cat,
                    'status': 'skipped',
                    'reason': 'Income / positive amount',
                })
                continue
            final_amount = abs(parsed_amount)
        else:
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
            'reason': '',
        })

    existing_keys = set()
    if candidate_dates:
        for exp in Expense.objects.filter(date__in=candidate_dates).values('date', 'name', 'amount'):
            existing_keys.add((exp['date'], exp['name'], exp['amount']))

    seen_in_file = set()
    counts = {'ready': 0, 'duplicate': 0, 'skipped': 0, 'invalid': 0, 'uncategorized': 0}

    for item in parsed_candidates:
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

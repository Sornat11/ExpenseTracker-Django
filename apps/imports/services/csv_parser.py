import csv
import datetime
import io
import re
from decimal import Decimal, InvalidOperation

ENCODINGS = ('utf-8-sig', 'utf-8', 'cp1250', 'iso-8859-2', 'latin-1')
DATE_FORMATS = ('%Y-%m-%d', '%d.%m.%Y', '%d-%m-%Y', '%Y/%m/%d', '%d/%m/%Y')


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
        delimiter = ';' if sample.count(';') >= sample.count(',') else ','

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not all_rows:
        return [], []

    header_idx = 0
    for idx, row in enumerate(all_rows):
        if sum(1 for c in row if c.strip()) >= 3:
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
    mapping = {
        'date': 0,
        'name': 1 if len(headers) > 1 else 0,
        'amount': 2 if len(headers) > 2 else 0,
        'category': '',
    }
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

import re
from typing import Protocol


class DescriptionExtractor(Protocol):
    def matches(self, tail_cells: list[str]) -> bool: ...
    def extract(self, row: list[str], name_idx: int) -> str: ...


class PkoBpDescriptionExtractor:
    """Extracts merchant/recipient names from PKO BP multi-column key-value descriptions."""

    KEY_PREFIXES = ('lokalizacja:', 'nazwa odbiorcy:', 'nazwa nadawcy:', 'tytuł:', 'tytul:')

    def matches(self, tail_cells: list[str]) -> bool:
        return any(cell.lower().startswith(self.KEY_PREFIXES) for cell in tail_cells)

    def extract(self, row: list[str], name_idx: int) -> str:
        tail_cells = [c.strip() for c in row[name_idx:] if c and c.strip()]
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

        if title and not title.replace(' ', '').isdigit():
            return title[:50]

        return ''


class GenericDescriptionExtractor:
    """Default single-column description cleaner."""

    def matches(self, tail_cells: list[str]) -> bool:
        return True

    def extract(self, row: list[str], name_idx: int) -> str:
        raw_primary = row[name_idx] if name_idx < len(row) else ''
        return ' '.join(raw_primary.split())[:50]


EXTRACTORS: tuple[DescriptionExtractor, ...] = (
    PkoBpDescriptionExtractor(),
    GenericDescriptionExtractor(),
)


def extract_description(row: list[str], name_idx: int) -> str:
    """Select the matching bank extractor strategy and return a cleaned description."""
    tail_cells = [c.strip() for c in row[name_idx:] if c and c.strip()]
    if not tail_cells:
        return ''
    for extractor in EXTRACTORS:
        if extractor.matches(tail_cells):
            result = extractor.extract(row, name_idx)
            if result:
                return result
    return GenericDescriptionExtractor().extract(row, name_idx)

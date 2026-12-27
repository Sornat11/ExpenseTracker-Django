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

INTERNAL_TRANSFER_KEYWORDS = (
    'autooszcz', 'rachunek oszczednosciowy', 'rachunek oszczędnościowy',
    'przelew wlasny', 'przelew własny', 'lokata',
)


def is_internal_transfer(text: str) -> bool:
    """Return True if the transaction description looks like an internal/savings transfer."""
    haystack = (text or '').lower()
    return any(kw in haystack for kw in INTERNAL_TRANSFER_KEYWORDS)


def auto_categorize_text(text: str, db_rules=None) -> str:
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

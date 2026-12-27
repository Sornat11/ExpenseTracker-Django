import re

from django.utils.translation import gettext as _

from apps.imports.services.categorization import AUTO_CATEGORY_RULES
from .models import Category, CategoryRule


def normalize_category_name(name):
    """Map a localized built-in category name back to its canonical English name."""
    cleaned = ' '.join((name or '').split())[:50]
    if not cleaned:
        return ''
    for canonical, _keywords in AUTO_CATEGORY_RULES:
        if cleaned.lower() == _(canonical).lower():
            return canonical
    return cleaned


def extract_rule_keyword(raw_name):
    """Strip branch numbers, card refs, and corporate suffixes to get a reusable merchant keyword."""
    text = ' '.join((raw_name or '').split())
    if not text:
        return ''
    text = re.sub(r'\([^)]*\)', '', text)
    text = re.sub(r'\b(sp\.?\s*z\.?\s*o\.?\s*o\.?|s\.?\s*a\.?)\b', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\b[a-zA-Z]{0,3}\d{2,}\b', '', text)
    text = re.sub(r'\b[kK]\.\d+\b', '', text)
    text = re.sub(r'\b\d+\b', '', text)
    text = re.sub(r'\s+', ' ', text).strip(' -.,/')
    return (text or ' '.join((raw_name or '').split()))[:100]


def save_category_rule(keyword, category_name):
    """Create category if missing and save/update a normalized CategoryRule for keyword."""
    clean_kw = extract_rule_keyword(keyword)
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

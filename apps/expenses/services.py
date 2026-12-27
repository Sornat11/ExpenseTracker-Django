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

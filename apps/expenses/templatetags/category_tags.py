from django import template
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def translate_category(value):
    """Translate known category names via Django gettext, keeping custom names as-is."""
    if not value:
        return value
    return _(str(value))

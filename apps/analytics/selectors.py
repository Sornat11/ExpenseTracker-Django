import datetime

from apps.expenses.models import Expense
from apps.expenses.selectors import filter_expenses


def preset_date_range(preset):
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


def get_analytics_queryset(request_get):
    """Return (form, queryset, get_params, preset, exclude_savings) for analytics."""
    preset = request_get.get('preset', '')
    queryset = Expense.objects.select_related('category').all()

    get_params = request_get.copy()
    preset_from, preset_to = preset_date_range(preset)
    if preset_from and preset_to and not get_params.get('date_from') and not get_params.get('date_to'):
        get_params['date_from'] = preset_from.isoformat()
        get_params['date_to'] = preset_to.isoformat()

    form, queryset, _, _ = filter_expenses(get_params, queryset)

    exclude_savings = request_get.get('exclude_savings') == '1'
    if exclude_savings:
        queryset = (
            queryset
            .exclude(category__name__iexact='Savings')
            .exclude(category__name__iexact='Oszczędności')
        )

    return form, queryset, get_params, preset, exclude_savings

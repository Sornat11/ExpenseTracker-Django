from collections import OrderedDict
import calendar
import datetime
from decimal import Decimal
import math
import statistics

from django.db.models import Count, F, Sum, Value
from django.db.models.functions import Coalesce
from django.utils.translation import gettext as _


def summary_per_category(queryset):
    return OrderedDict(sorted(
        queryset
        .annotate(category_name=Coalesce('category__name', Value('-')))
        .order_by()
        .values('category_name')
        .annotate(s=Sum('amount'))
        .values_list('category_name', 's')
    ))


def summary_per_year_month(queryset):
    return (
        queryset
        .annotate(year=F('date__year'), month=F('date__month'))
        .values('year', 'month')
        .annotate(total_amount=Sum('amount'))
        .order_by('-year', '-month')
    )


def total_spent(queryset):
    total = queryset.aggregate(total_amount=Sum('amount'))['total_amount']
    return total or 0


def build_category_breakdown(category_summary, total):
    """Build descending category breakdown rows with percentage share."""
    total_float = float(total) if total else 0.0
    return sorted(
        [
            {
                'name': _('Uncategorized') if name == '-' else name,
                'raw_name': name,
                'amount': amount,
                'pct': round((float(amount) / total_float) * 100, 1) if total_float > 0 else 0.0,
            }
            for name, amount in category_summary.items()
        ],
        key=lambda item: item['amount'],
        reverse=True,
    )


def build_monthly_breakdown(year_month_summary):
    """Build monthly breakdown rows with bar percentage relative to max month."""
    ym_list = list(year_month_summary)
    max_month = max((float(r['total_amount']) for r in ym_list), default=0.0)
    return [
        {
            'label': f"{r['year']}-{r['month']:02d}",
            'amount': r['total_amount'],
            'pct': round((float(r['total_amount']) / max_month) * 100, 1) if max_month > 0 else 0.0,
        }
        for r in ym_list
    ]


def compute_linear_trend(values):
    """Return ordinary least-squares linear regression values for a numeric series."""
    n = len(values)
    if n == 0:
        return []
    if n == 1:
        return [round(float(values[0]), 2)]

    ys = [float(v) for v in values]
    xs = list(range(n))
    mean_x = (n - 1) / 2.0
    mean_y = sum(ys) / n

    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    denominator = sum((x - mean_x) ** 2 for x in xs)
    slope = numerator / denominator if denominator else 0.0
    intercept = mean_y - slope * mean_x
    return [round(max(0.0, intercept + slope * x), 2) for x in xs]


def daily_spending_with_trend(queryset, window=7):
    """Aggregate daily totals with a moving average and linear trend line."""
    rows = list(
        queryset
        .values('date')
        .annotate(total=Sum('amount'))
        .order_by('date')
    )
    labels = [row['date'].strftime('%Y-%m-%d') for row in rows]
    amounts = [round(float(row['total']), 2) for row in rows]
    trend = compute_linear_trend(amounts)

    moving_avg = []
    for i in range(len(amounts)):
        start = max(0, i - window + 1)
        slice_vals = amounts[start:i + 1]
        moving_avg.append(round(sum(slice_vals) / len(slice_vals), 2))

    return {
        'labels': labels,
        'amounts': amounts,
        'moving_avg': moving_avg,
        'trend': trend,
    }


def monthly_spending_with_trend(queryset):
    """Aggregate monthly totals chronologically with a linear trend line."""
    rows = list(
        queryset
        .annotate(year=F('date__year'), month=F('date__month'))
        .values('year', 'month')
        .annotate(total=Sum('amount'))
        .order_by('year', 'month')
    )
    labels = [f"{row['year']}-{row['month']:02d}" for row in rows]
    amounts = [round(float(row['total']), 2) for row in rows]
    trend = compute_linear_trend(amounts)

    return {
        'labels': labels,
        'amounts': amounts,
        'trend': trend,
    }


def weekly_spending_with_trend(queryset, window=4):
    """Aggregate weekly totals chronologically (Monday-start) with moving avg and linear trend."""
    buckets = OrderedDict()
    for exp_date, amount in queryset.order_by('date').values_list('date', 'amount'):
        week_start = exp_date - datetime.timedelta(days=exp_date.weekday())
        label = week_start.strftime('%Y-%m-%d')
        buckets[label] = buckets.get(label, Decimal('0.00')) + amount

    labels = list(buckets.keys())
    amounts = [round(float(v), 2) for v in buckets.values()]
    trend = compute_linear_trend(amounts)

    moving_avg = []
    for i in range(len(amounts)):
        start = max(0, i - window + 1)
        slice_vals = amounts[start:i + 1]
        moving_avg.append(round(sum(slice_vals) / len(slice_vals), 2))

    return {
        'labels': labels,
        'amounts': amounts,
        'moving_avg': moving_avg,
        'trend': trend,
    }


def category_chart_data(queryset):
    """Return labels and totals sorted descending by spend for doughnut/bar charts."""
    rows = list(
        queryset
        .annotate(category_name=Coalesce('category__name', Value('Uncategorized')))
        .order_by()
        .values('category_name')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )
    return {
        'labels': [_(row['category_name']) for row in rows],
        'amounts': [round(float(row['total']), 2) for row in rows],
    }


def analytics_kpis(queryset):
    """Compute summary KPIs for the analytics dashboard."""
    count = queryset.count()
    total = Decimal(total_spent(queryset))
    avg_transaction = round(total / count, 2) if count else Decimal('0.00')

    dates = list(queryset.order_by('date').values_list('date', flat=True))
    if dates:
        span_days = max(1, (dates[-1] - dates[0]).days + 1)
        avg_daily = round(total / span_days, 2)
    else:
        span_days = 0
        avg_daily = Decimal('0.00')

    cat_summary = summary_per_category(queryset)
    if cat_summary:
        top_cat_name, top_cat_amount = max(cat_summary.items(), key=lambda item: item[1])
    else:
        top_cat_name, top_cat_amount = None, Decimal('0.00')

    monthly = monthly_spending_with_trend(queryset)['amounts']
    if len(monthly) >= 2 and monthly[-2] > 0:
        mom_change_pct = round(((monthly[-1] - monthly[-2]) / monthly[-2]) * 100, 1)
    else:
        mom_change_pct = None

    top_expenses = list(queryset.select_related('category').order_by('-amount')[:5])

    amounts_list = [float(a) for a in queryset.values_list('amount', flat=True)]
    median_transaction = round(statistics.median(amounts_list), 2) if amounts_list else 0.0

    today = datetime.date.today()
    month_start = today.replace(day=1)
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    this_month_spent = float(
        queryset.filter(date__gte=month_start, date__lte=today).aggregate(s=Sum('amount'))['s'] or 0
    )
    month_forecast = round((this_month_spent / today.day) * days_in_month, 2) if this_month_spent > 0 else None

    return {
        'total': total,
        'count': count,
        'avg_transaction': avg_transaction,
        'median_transaction': median_transaction,
        'avg_daily': avg_daily,
        'span_days': span_days,
        'top_category_name': top_cat_name,
        'top_category_amount': top_cat_amount,
        'mom_change_pct': mom_change_pct,
        'month_forecast': month_forecast,
        'top_expenses': top_expenses,
    }


def weekday_spending_data(queryset):
    """Return total spend per weekday (Mon..Sun) localized via gettext."""
    day_names = [_('Mon'), _('Tue'), _('Wed'), _('Thu'), _('Fri'), _('Sat'), _('Sun')]
    totals = [0.0] * 7
    for exp_date, amount in queryset.values_list('date', 'amount'):
        totals[exp_date.weekday()] += float(amount)
    rounded = [round(v, 2) for v in totals]
    max_val = max(rounded, default=0.0)
    return {
        'labels': day_names,
        'amounts': rounded,
        'max_index': rounded.index(max_val) if max_val > 0 else -1,
    }


def top_merchants(queryset, limit=5):
    """Return top merchants/descriptions by total spend with transaction count."""
    return list(
        queryset
        .values('name')
        .annotate(total=Sum('amount'), tx_count=Count('id'))
        .order_by('-total')[:limit]
    )


def spending_anomalies(queryset, limit=5):
    """Return expenses exceeding mean + 2*stddev (requires >= 5 transactions)."""
    rows = list(queryset.select_related('category').order_by('-amount'))
    if len(rows) < 5:
        return []
    vals = [float(r.amount) for r in rows]
    mean = sum(vals) / len(vals)
    variance = sum((v - mean) ** 2 for v in vals) / len(vals)
    stddev = math.sqrt(variance)
    threshold = mean + 2.0 * stddev
    if threshold <= 0:
        return []
    return [r for r in rows if float(r.amount) > threshold][:limit]

from django.views.generic import TemplateView

from .reports import (
    analytics_kpis,
    category_chart_data,
    daily_spending_with_trend,
    monthly_spending_with_trend,
    spending_anomalies,
    top_merchants,
    weekday_spending_data,
    weekly_spending_with_trend,
)
from .selectors import get_analytics_queryset


class AnalyticsView(TemplateView):
    template_name = 'analytics/analytics.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form, queryset, get_params, preset, exclude_savings = get_analytics_queryset(self.request.GET)

        monthly_chart = monthly_spending_with_trend(queryset)
        use_weekly = len(monthly_chart['labels']) <= 1
        weekly_chart = weekly_spending_with_trend(queryset)
        daily_chart = daily_spending_with_trend(queryset)
        period_chart = weekly_chart if use_weekly else monthly_chart

        use_weekly_trend = len(daily_chart['labels']) > 45
        trend_chart = weekly_chart if use_weekly_trend else daily_chart

        context.update({
            'form': form,
            'active_preset': preset,
            'exclude_savings': exclude_savings,
            'date_from_val': get_params.get('date_from', ''),
            'date_to_val': get_params.get('date_to', ''),
            'selected_categories': get_params.getlist('category'),
            'kpis': analytics_kpis(queryset),
            'use_weekly_chart': use_weekly,
            'use_weekly_trend': use_weekly_trend,
            'period_chart': period_chart,
            'monthly_chart': monthly_chart,
            'daily_chart': trend_chart,
            'category_chart': category_chart_data(queryset),
            'weekday_chart': weekday_spending_data(queryset),
            'top_merchants': top_merchants(queryset),
            'anomalies': spending_anomalies(queryset),
        })
        return context

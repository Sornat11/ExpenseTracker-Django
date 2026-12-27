from django.views.generic import TemplateView

from .reports import (
    analytics_kpis,
    category_chart_data,
    daily_spending_with_trend,
    monthly_spending_with_trend,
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
        period_chart = weekly_spending_with_trend(queryset) if use_weekly else monthly_chart

        context.update({
            'form': form,
            'active_preset': preset,
            'exclude_savings': exclude_savings,
            'date_from_val': get_params.get('date_from', ''),
            'date_to_val': get_params.get('date_to', ''),
            'selected_categories': get_params.getlist('category'),
            'kpis': analytics_kpis(queryset),
            'use_weekly_chart': use_weekly,
            'period_chart': period_chart,
            'monthly_chart': monthly_chart,
            'daily_chart': daily_spending_with_trend(queryset),
            'category_chart': category_chart_data(queryset),
        })
        return context

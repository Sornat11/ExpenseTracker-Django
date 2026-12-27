from django.core.paginator import Paginator
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from .models import Account, AccountTransaction
from .reports import (
    cashflow_kpis,
    get_accounts_with_balances,
    income_vs_expenses_monthly,
    savings_growth_chart_data,
)


class AccountsDashboardView(TemplateView):
    template_name = 'accounts/accounts_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tx_qs = AccountTransaction.objects.select_related('account').all()
        account_filter = self.request.GET.get('account')
        if account_filter and account_filter.isdigit():
            tx_qs = tx_qs.filter(account_id=int(account_filter))

        page_obj = Paginator(tx_qs, 20).get_page(self.request.GET.get('page', 1))
        context.update({
            'accounts_info': get_accounts_with_balances(),
            'kpis': cashflow_kpis(),
            'savings_chart': savings_growth_chart_data(),
            'cashflow_chart': income_vs_expenses_monthly(),
            'transactions': page_obj.object_list,
            'page_obj': page_obj,
            'selected_account': account_filter or '',
        })
        return context


class AccountCreateView(CreateView):
    model = Account
    fields = ['name', 'account_type', 'initial_balance', 'currency']
    template_name = 'accounts/account_form.html'
    success_url = reverse_lazy('accounts:dashboard')


class AccountUpdateView(UpdateView):
    model = Account
    fields = ['name', 'account_type', 'initial_balance', 'currency']
    template_name = 'accounts/account_form.html'
    success_url = reverse_lazy('accounts:dashboard')


class AccountDeleteView(DeleteView):
    model = Account
    template_name = 'accounts/confirm_delete.html'
    success_url = reverse_lazy('accounts:dashboard')


class AccountTransactionCreateView(CreateView):
    model = AccountTransaction
    fields = ['account', 'kind', 'name', 'amount', 'date']
    template_name = 'accounts/transaction_form.html'
    success_url = reverse_lazy('accounts:dashboard')


class AccountTransactionDeleteView(DeleteView):
    model = AccountTransaction
    template_name = 'accounts/confirm_delete.html'
    success_url = reverse_lazy('accounts:dashboard')

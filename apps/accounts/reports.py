from collections import OrderedDict
from decimal import Decimal

from django.db.models import F, Sum

from apps.expenses.models import Expense
from .models import Account, AccountTransaction


def get_accounts_with_balances():
    """Return list of dicts with Account instance, inflows, outflows, and current_balance."""
    accounts = list(Account.objects.all())
    tx_rows = (
        AccountTransaction.objects
        .values('account_id', 'kind')
        .annotate(total=Sum('amount'))
    )
    sums = {}
    for row in tx_rows:
        sums[(row['account_id'], row['kind'])] = row['total'] or Decimal('0.00')

    result = []
    for acc in accounts:
        inflows = (
            sums.get((acc.id, AccountTransaction.KIND_INCOME), Decimal('0.00'))
            + sums.get((acc.id, AccountTransaction.KIND_TRANSFER_IN), Decimal('0.00'))
        )
        outflows = sums.get((acc.id, AccountTransaction.KIND_TRANSFER_OUT), Decimal('0.00'))
        current_balance = acc.initial_balance + inflows - outflows
        result.append({
            'account': acc,
            'inflows': inflows,
            'outflows': outflows,
            'current_balance': current_balance,
        })
    return result


def cashflow_kpis():
    """Compute overall income, expenses, net savings, and savings rate %."""
    total_income = (
        AccountTransaction.objects
        .filter(kind=AccountTransaction.KIND_INCOME)
        .aggregate(s=Sum('amount'))['s']
        or Decimal('0.00')
    )
    total_saved_transfers = (
        AccountTransaction.objects
        .filter(kind=AccountTransaction.KIND_TRANSFER_IN)
        .aggregate(s=Sum('amount'))['s']
        or Decimal('0.00')
    )
    total_expenses = Expense.objects.aggregate(s=Sum('amount'))['s'] or Decimal('0.00')

    savings_initial = (
        Account.objects
        .filter(account_type__in=[Account.TYPE_SAVINGS, Account.TYPE_INVESTMENT])
        .aggregate(s=Sum('initial_balance'))['s']
        or Decimal('0.00')
    )
    total_savings_balance = savings_initial + total_saved_transfers - (
        AccountTransaction.objects
        .filter(
            account__account_type__in=[Account.TYPE_SAVINGS, Account.TYPE_INVESTMENT],
            kind=AccountTransaction.KIND_TRANSFER_OUT,
        )
        .aggregate(s=Sum('amount'))['s']
        or Decimal('0.00')
    )

    savings_rate = (
        round((float(total_income - total_expenses) / float(total_income)) * 100, 1)
        if total_income > 0
        else None
    )

    auto_savings_total = (
        AccountTransaction.objects
        .filter(kind=AccountTransaction.KIND_TRANSFER_IN, name__icontains='autooszcz')
        .aggregate(s=Sum('amount'))['s']
        or Decimal('0.00')
    )
    auto_savings_pct = (
        round((float(auto_savings_total) / float(total_savings_balance)) * 100, 1)
        if total_savings_balance > 0
        else 0.0
    )

    return {
        'total_income': total_income,
        'total_expenses': total_expenses,
        'total_savings_balance': total_savings_balance,
        'auto_savings_total': auto_savings_total,
        'auto_savings_pct': auto_savings_pct,
        'savings_rate_pct': savings_rate,
    }


def savings_growth_chart_data():
    """Return cumulative balance series for savings/investment accounts by month."""
    savings_accounts = Account.objects.filter(
        account_type__in=[Account.TYPE_SAVINGS, Account.TYPE_INVESTMENT]
    )
    running = float(savings_accounts.aggregate(s=Sum('initial_balance'))['s'] or 0)

    monthly_rows = list(
        AccountTransaction.objects
        .filter(account__in=savings_accounts)
        .annotate(year=F('date__year'), month=F('date__month'))
        .values('year', 'month', 'kind')
        .annotate(total=Sum('amount'))
        .order_by('year', 'month')
    )

    monthly_net = OrderedDict()
    for row in monthly_rows:
        key = f"{row['year']}-{row['month']:02d}"
        delta = float(row['total'])
        if row['kind'] == AccountTransaction.KIND_TRANSFER_OUT:
            delta = -delta
        monthly_net[key] = monthly_net.get(key, 0.0) + delta

    labels = []
    balances = []
    monthly_deltas = []
    for label, delta in monthly_net.items():
        running += delta
        labels.append(label)
        balances.append(round(running, 2))
        monthly_deltas.append(round(delta, 2))

    return {
        'labels': labels,
        'balances': balances,
        'deltas': monthly_deltas,
    }


def income_vs_expenses_monthly():
    """Return monthly income vs expenses comparison series."""
    income_rows = (
        AccountTransaction.objects
        .filter(kind=AccountTransaction.KIND_INCOME)
        .annotate(year=F('date__year'), month=F('date__month'))
        .values('year', 'month')
        .annotate(total=Sum('amount'))
        .order_by('year', 'month')
    )
    expense_rows = (
        Expense.objects
        .annotate(year=F('date__year'), month=F('date__month'))
        .values('year', 'month')
        .annotate(total=Sum('amount'))
        .order_by('year', 'month')
    )

    income_map = {f"{r['year']}-{r['month']:02d}": float(r['total']) for r in income_rows}
    expense_map = {f"{r['year']}-{r['month']:02d}": float(r['total']) for r in expense_rows}
    all_labels = sorted(set(income_map.keys()) | set(expense_map.keys()))

    return {
        'labels': all_labels,
        'income': [round(income_map.get(lbl, 0.0), 2) for lbl in all_labels],
        'expenses': [round(expense_map.get(lbl, 0.0), 2) for lbl in all_labels],
    }

import datetime
from decimal import Decimal

from django.db import transaction

from .models import Account, AccountTransaction


def get_or_create_default_accounts() -> tuple[Account, Account]:
    """Ensure default Checking and Savings accounts exist for CSV cashflow import."""
    checking = Account.objects.filter(account_type=Account.TYPE_CHECKING).first()
    if checking is None:
        checking = Account.objects.create(
            name='Main Checking',
            account_type=Account.TYPE_CHECKING,
        )

    savings = Account.objects.filter(account_type=Account.TYPE_SAVINGS).first()
    if savings is None:
        savings = Account.objects.create(
            name='Savings Account',
            account_type=Account.TYPE_SAVINGS,
        )

    return checking, savings


def record_account_flows(flow_items: list[dict]) -> int:
    """Persist deduplicated income and savings transfer rows from CSV import."""
    if not flow_items:
        return 0

    checking, savings = get_or_create_default_accounts()
    candidate_dates = {datetime.date.fromisoformat(item['date']) for item in flow_items}

    existing_keys = {
        (tx['account_id'], tx['kind'], tx['date'], tx['name'], tx['amount'])
        for tx in AccountTransaction.objects.filter(date__in=candidate_dates).values(
            'account_id', 'kind', 'date', 'name', 'amount'
        )
    }

    seen = set()
    to_create = []
    for item in flow_items:
        kind = item['flow_kind']
        account = savings if kind == AccountTransaction.KIND_TRANSFER_IN else checking
        tx_date = datetime.date.fromisoformat(item['date'])
        tx_amount = Decimal(item['amount']).quantize(Decimal('0.01'))
        tx_name = item['name'][:80]

        key = (account.id, kind, tx_date, tx_name, tx_amount)
        if key in existing_keys or key in seen:
            continue
        seen.add(key)
        to_create.append(AccountTransaction(
            account=account,
            kind=kind,
            date=tx_date,
            name=tx_name,
            amount=tx_amount,
        ))

    if to_create:
        with transaction.atomic():
            AccountTransaction.objects.bulk_create(to_create)
    return len(to_create)

import datetime as dt
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased

from meyno.database.models import Transaction, TransactionSplit

if TYPE_CHECKING:
    from meyno.database.models import Account


def _with_filters(
    statement: Select,
    start_date: dt.date | None,
    end_date: dt.date | None,
    account: Account | None,
) -> Select:
    if account is not None:
        statement = statement.where(Transaction.account_id == account.account_id)
    if start_date is not None:
        statement = statement.where(Transaction.date >= start_date)
    if end_date is not None:
        statement = statement.where(Transaction.date <= end_date)

    return statement


def get_total_balance_from_database(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    account: Account | None = None,
) -> int:
    """
    Sum of transaction amounts, optionally for one account and/or range.

    Transfer legs are included: they move money between accounts, so they
    belong in each account's balance, and cancel out when summed across
    accounts.
    """
    statement = _with_filters(
        select(func.coalesce(func.sum(Transaction.amount), 0)),
        start_date,
        end_date,
        account,
    )

    total = session.scalar(statement)

    return int(total) if total is not None else 0


def get_category_totals_from_database(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    account: Account | None = None,
) -> dict[uuid.UUID | None, int]:
    """
    Sum of split amounts per category, transfers excluded.

    Transfers never have splits, so they cannot appear here. Splits without
    a category are grouped under a None key.
    """
    statement = _with_filters(
        select(TransactionSplit.category_id, func.sum(TransactionSplit.amount))
        .join(
            Transaction,
            TransactionSplit.transaction_id == Transaction.transaction_id,
        )
        .group_by(TransactionSplit.category_id),
        start_date,
        end_date,
        account,
    )

    return {
        category_id: int(total)
        for category_id, total in session.execute(statement).all()
    }


def get_payee_totals_from_database(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    account: Account | None = None,
) -> dict[uuid.UUID, int]:
    """
    Sum of transaction amounts per payee, excluding transfer legs.

    A leg is a transfer if it points at its other side
    (transfer_transaction_id is set) or another leg points at it. Transfer
    legs can carry a payee, so the exclusion is explicit rather than
    implied by missing splits.
    """
    other_leg = aliased(Transaction)
    is_right_leg = (
        select(other_leg.transaction_id)
        .where(other_leg.transfer_transaction_id == Transaction.transaction_id)
        .correlate(Transaction)
        .exists()
    )

    statement = _with_filters(
        select(Transaction.payee_id, func.sum(Transaction.amount))
        .where(Transaction.payee_id.is_not(None))
        .where(Transaction.transfer_transaction_id.is_(None))
        .where(~is_right_leg)
        .group_by(Transaction.payee_id),
        start_date,
        end_date,
        account,
    )

    return {
        payee_id: int(total) for payee_id, total in session.execute(statement).all()
    }

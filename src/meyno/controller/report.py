import datetime as dt
import uuid
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from meyno.application.report import (
    get_category_totals_from_database,
    get_payee_totals_from_database,
    get_total_balance_from_database,
)

if TYPE_CHECKING:
    from meyno.database.models import Account


def get_account_balance(
    session: Session,
    account: Account,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
) -> int:
    """Balance of a single account: the sum of its transaction amounts."""
    return get_total_balance_from_database(
        session,
        start_date,
        end_date,
        account=account,
    )


def get_net_worth(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
) -> int:
    """Total balance across all accounts; transfer legs cancel out."""
    return get_total_balance_from_database(session, start_date, end_date)


def get_category_totals(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    account: Account | None = None,
) -> dict[uuid.UUID | None, int]:
    """
    Income and expense totals per category, transfers excluded.

    Splits without a category appear under a None key.
    """
    return get_category_totals_from_database(session, start_date, end_date, account)


def get_payee_totals(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    account: Account | None = None,
) -> dict[uuid.UUID, int]:
    """Income and expense totals per payee, transfers excluded."""
    return get_payee_totals_from_database(session, start_date, end_date, account)

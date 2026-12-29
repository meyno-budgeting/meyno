"""
Seed the local meyno.db with plausible demo data for manual GUI testing.

Targets the on-disk database (<repo root>/meyno.db) through the controller
layer, so everything is domain-correct (single-split transactions, mirrored
transfers, ...). Run with:

    uv run python scripts/seed_demo_data.py

The run is deterministic (fixed RNG seed). Accounts, categories, and payees
are reused when they already exist, but transactions are appended on every
run — run it once on a fresh database.
"""

from __future__ import annotations

import datetime as dt
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from meyno.controller.account import add_account, get_account_by_name
from meyno.controller.category import add_category, get_category_by_name
from meyno.controller.payee import add_payee, get_payee_by_name
from meyno.controller.report import get_net_worth
from meyno.controller.transaction import (
    add_transaction,
    add_transfer,
    get_all_transactions,
)
from meyno.database.connection import SessionLocal
from meyno.exceptions.account import AccountNotFoundError
from meyno.exceptions.category import CategoryNotFoundError
from meyno.exceptions.payee import PayeeNotFoundError
from meyno.schemas.transaction import (
    TransactionCreate,
    TransactionSplitCreate,
    TransferCreate,
)
from meyno.utils import get_local_todays_date

if TYPE_CHECKING:
    from meyno.database.models import Account, Category, Payee

logger = logging.getLogger(__name__)
random.seed(20261228)

HISTORY_DAYS = 120
TODAY = get_local_todays_date()

# Calendar rules for the daily pattern.
PAYROLL_CYCLE_DAYS = 14
AUTOSAVE_DAY = 5
UTILITIES_DAY = 15
GROCERY_WEEKDAY = 2
WEEKEND_START = 5
COFFEE_CHANCE = 0.8
DINING_WEEKDAY = 5
DINING_CHANCE = 0.5
MOVIE_WEEKDAY = 6
MOVIE_CHANCE = 0.4

# Amounts (signed cents) for the fixed recurring entries.
PAYROLL_CENTS = 420000
RENT_CENTS = -120000
AUTOSAVE_CENTS = -20000


@dataclass(frozen=True)
class Expense:
    """A single-split expense for add_expense."""

    date: dt.date
    category: Category
    payee: Payee
    cents: int
    notes: str | None = None


@dataclass(frozen=True)
class SplitExpense:
    """A multi-split expense (parts must sum to the transaction total)."""

    date: dt.date
    payee: Payee
    parts: tuple[tuple[Category, int], ...]
    notes: str | None = None


@dataclass(frozen=True)
class MasterData:
    """All accounts, categories, and payees used by the seeding."""

    checking: Account
    savings: Account
    salary: Category
    rent: Category
    groceries: Category
    coffee: Category
    dining: Category
    utilities: Category
    fun: Category
    employer: Payee
    landlord: Payee
    coop: Payee
    cafe: Payee
    restaurant: Payee
    power: Payee
    cinema: Payee


def get_or_add(
    session: Session,
    getter: Callable[[Session, str], Account | Category | Payee],
    adder: Callable[[Session, str], Account | Category | Payee],
    name: str,
    not_found: type[Exception],
) -> Account | Category | Payee:
    """Get by name, creating it if the getter raises not-found."""
    try:
        return getter(session, name)
    except not_found:
        return adder(session, name)


def ensure_master_data(session: Session) -> MasterData:
    """Get-or-add every account, category, and payee the seeding needs."""
    return MasterData(
        checking=get_or_add(
            session, get_account_by_name, add_account, "Checking", AccountNotFoundError
        ),
        savings=get_or_add(
            session, get_account_by_name, add_account, "Savings", AccountNotFoundError
        ),
        salary=get_or_add(
            session, get_category_by_name, add_category, "Salary", CategoryNotFoundError
        ),
        rent=get_or_add(
            session, get_category_by_name, add_category, "Rent", CategoryNotFoundError
        ),
        groceries=get_or_add(
            session,
            get_category_by_name,
            add_category,
            "Groceries",
            CategoryNotFoundError,
        ),
        coffee=get_or_add(
            session, get_category_by_name, add_category, "Coffee", CategoryNotFoundError
        ),
        dining=get_or_add(
            session,
            get_category_by_name,
            add_category,
            "Dining Out",
            CategoryNotFoundError,
        ),
        utilities=get_or_add(
            session,
            get_category_by_name,
            add_category,
            "Utilities",
            CategoryNotFoundError,
        ),
        fun=get_or_add(
            session,
            get_category_by_name,
            add_category,
            "Entertainment",
            CategoryNotFoundError,
        ),
        employer=get_or_add(
            session, get_payee_by_name, add_payee, "Acme Corp", PayeeNotFoundError
        ),
        landlord=get_or_add(
            session, get_payee_by_name, add_payee, "Landlord LLC", PayeeNotFoundError
        ),
        coop=get_or_add(
            session, get_payee_by_name, add_payee, "Food Co-op", PayeeNotFoundError
        ),
        cafe=get_or_add(
            session, get_payee_by_name, add_payee, "Daily Grind", PayeeNotFoundError
        ),
        restaurant=get_or_add(
            session, get_payee_by_name, add_payee, "Blue Plate", PayeeNotFoundError
        ),
        power=get_or_add(
            session, get_payee_by_name, add_payee, "City Power", PayeeNotFoundError
        ),
        cinema=get_or_add(
            session, get_payee_by_name, add_payee, "City Cinema", PayeeNotFoundError
        ),
    )


def add_expense(session: Session, account: Account, expense: Expense) -> None:
    """Add a single-split expense transaction."""
    add_transaction(
        session,
        TransactionCreate(
            date=expense.date,
            account_id=account.account_id,
            amount=expense.cents,
            payee_id=expense.payee_id,
            notes=expense.notes,
            splits=[
                TransactionSplitCreate(
                    amount=expense.cents, category_id=expense.category.category_id
                )
            ],
        ),
    )


def add_split_expense(
    session: Session, account: Account, expense: SplitExpense
) -> None:
    """Add a multi-split transaction (parts must sum to the total)."""
    splits = [
        TransactionSplitCreate(amount=amount, category_id=category.category_id)
        for category, amount in expense.parts
    ]
    add_transaction(
        session,
        TransactionCreate(
            date=expense.date,
            account_id=account.account_id,
            amount=sum(amount for _, amount in expense.parts),
            payee_id=expense.payee_id,
            notes=expense.notes,
            splits=splits,
        ),
    )


def seed_days(session: Session, data: MasterData) -> int:
    """Add the daily pattern across the history window; return count created."""
    created = 0
    for days_ago in range(HISTORY_DAYS, -1, -1):
        day = TODAY - dt.timedelta(days=days_ago)
        weekday = day.weekday()

        # Biweekly paycheck.
        if days_ago % PAYROLL_CYCLE_DAYS == 0:
            add_expense(
                session,
                data.checking,
                Expense(day, data.salary, data.employer, PAYROLL_CENTS, "Payroll"),
            )
            created += 1

        # Rent on the 1st.
        if day.day == 1:
            add_expense(
                session,
                data.checking,
                Expense(day, data.rent, data.landlord, RENT_CENTS),
            )
            created += 1

        # Monthly auto-save transfer on the 5th.
        if day.day == AUTOSAVE_DAY:
            add_transfer(
                session,
                TransferCreate(
                    date=day,
                    left_side_account_id=data.checking.account_id,
                    right_side_account_id=data.savings.account_id,
                    amount=AUTOSAVE_CENTS,
                    notes="Auto-save",
                ),
            )
            created += 2  # mirrored pair

        # Groceries roughly weekly.
        if weekday == GROCERY_WEEKDAY:
            cents = -random.randrange(4000, 12000, 50)
            add_expense(
                session, data.checking, Expense(day, data.groceries, data.coop, cents)
            )
            created += 1

        # Coffee most weekdays.
        if weekday < WEEKEND_START and random.random() < COFFEE_CHANCE:
            cents = -random.randrange(400, 800, 25)
            add_expense(
                session, data.checking, Expense(day, data.coffee, data.cafe, cents)
            )
            created += 1

        # Occasional splurges.
        if weekday == DINING_WEEKDAY and random.random() < DINING_CHANCE:
            cents = -random.randrange(2500, 9000, 50)
            add_expense(
                session,
                data.checking,
                Expense(day, data.dining, data.restaurant, cents),
            )
            created += 1
        if weekday == MOVIE_WEEKDAY and random.random() < MOVIE_CHANCE:
            cents = -random.randrange(1500, 4000, 50)
            add_expense(
                session, data.checking, Expense(day, data.fun, data.cinema, cents)
            )
            created += 1

        # Utilities mid-month.
        if day.day == UTILITIES_DAY:
            cents = -random.randrange(8000, 14000, 250)
            add_expense(
                session, data.checking, Expense(day, data.utilities, data.power, cents)
            )
            created += 1
    return created


def main() -> None:
    with SessionLocal() as session:
        data = ensure_master_data(session)
        created = seed_days(session, data)

        # One guaranteed multi-split row so the expandable UI is visible.
        add_split_expense(
            session,
            data.checking,
            SplitExpense(
                TODAY - dt.timedelta(days=3),
                data.coop,
                ((data.groceries, -4500), (data.fun, -1250)),
                "Groceries + movie snacks",
            ),
        )
        created += 1

        total = len(get_all_transactions(session))
        net_worth = get_net_worth(session)

    logger.info(
        "Seeded %d new transactions (%d total in the database).", created, total
    )
    logger.info("Net worth: %s", f"{net_worth / 100:,.2f}")
    logger.info("Launch with: uv run meyno")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()

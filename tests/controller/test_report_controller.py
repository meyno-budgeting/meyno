import datetime as dt

from sqlalchemy.orm import Session

from meyno.controller.account import add_account
from meyno.controller.category import add_category
from meyno.controller.payee import add_payee
from meyno.controller.report import (
    get_account_balance,
    get_category_totals,
    get_net_worth,
    get_payee_totals,
)
from meyno.controller.transaction import (
    add_transaction,
    add_transfer,
    convert_transaction_to_transfer,
)
from meyno.schemas.transaction import (
    TransactionCreate,
    TransactionSplitCreate,
    TransferCreate,
)


def test_get_account_balance(session: Session):
    account = add_account(session, "Checking")

    add_transaction(
        session, TransactionCreate(account_id=account.account_id, amount=1000)
    )
    add_transaction(
        session, TransactionCreate(account_id=account.account_id, amount=-400)
    )

    assert get_account_balance(session, account) == 600


def test_get_account_balance_date_range(session: Session):
    account = add_account(session, "Checking")

    for transaction_date, amount in (
        (dt.date(2026, 1, 10), 100),
        (dt.date(2026, 2, 10), 200),
    ):
        add_transaction(
            session,
            TransactionCreate(
                date=transaction_date,
                account_id=account.account_id,
                amount=amount,
            ),
        )

    assert (
        get_account_balance(session, account, dt.date(2026, 1, 1), dt.date(2026, 1, 31))
        == 100
    )
    assert get_account_balance(session, account, dt.date(2026, 2, 1), None) == 200


def test_get_net_worth(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    add_transaction(
        session, TransactionCreate(account_id=checking.account_id, amount=1000)
    )
    add_transaction(
        session, TransactionCreate(account_id=checking.account_id, amount=-400)
    )
    add_transaction(
        session, TransactionCreate(account_id=savings.account_id, amount=2000)
    )

    add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=500,
        ),
    )

    assert get_account_balance(session, checking) == 1100
    assert get_account_balance(session, savings) == 1500

    # Transfer legs cancel out in the net worth.
    assert get_net_worth(session) == 2600


def test_get_category_totals(session: Session):
    checking = add_account(session, "Checking")
    credit = add_account(session, "Credit")
    groceries = add_category(session, "Groceries")
    dining = add_category(session, "Dining")

    add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-700,
            splits=[
                TransactionSplitCreate(amount=-500, category_id=groceries.category_id),
                TransactionSplitCreate(amount=-200, category_id=dining.category_id),
            ],
        ),
    )
    add_transaction(
        session,
        TransactionCreate(
            account_id=credit.account_id,
            amount=-250,
            splits=[
                TransactionSplitCreate(amount=-250, category_id=groceries.category_id),
            ],
        ),
    )

    totals = get_category_totals(session)

    assert totals == {
        groceries.category_id: -750,
        dining.category_id: -200,
    }

    checking_totals = get_category_totals(session, account=checking)

    assert checking_totals == {
        groceries.category_id: -500,
        dining.category_id: -200,
    }


def test_get_category_totals_uncategorized(session: Session):
    account = add_account(session, "Checking")

    add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=100,
            splits=[TransactionSplitCreate(amount=100, category_id=None)],
        ),
    )

    totals = get_category_totals(session)

    assert totals == {None: 100}


def test_get_category_totals_date_range(session: Session):
    account = add_account(session, "Checking")
    groceries = add_category(session, "Groceries")

    for transaction_date, amount in (
        (dt.date(2026, 1, 10), -300),
        (dt.date(2026, 3, 20), -100),
    ):
        add_transaction(
            session,
            TransactionCreate(
                date=transaction_date,
                account_id=account.account_id,
                amount=amount,
                splits=[
                    TransactionSplitCreate(
                        amount=amount, category_id=groceries.category_id
                    ),
                ],
            ),
        )

    totals = get_category_totals(session, dt.date(2026, 2, 1), dt.date(2026, 3, 31))

    assert totals == {groceries.category_id: -100}


def test_get_payee_totals(session: Session):
    checking = add_account(session, "Checking")
    walmart = add_payee(session, "Walmart")

    add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
            payee_id=walmart.payee_id,
        ),
    )
    add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=2000,
            payee_id=walmart.payee_id,
        ),
    )

    totals = get_payee_totals(session)

    assert totals == {walmart.payee_id: 1500}


def test_get_payee_totals_excludes_transfer_legs(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")
    walmart = add_payee(session, "Walmart")

    add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
            payee_id=walmart.payee_id,
        ),
    )

    # Conversion copies the payee to the new leg, so both legs of this
    # transfer carry the payee; neither may count toward the totals.
    converted = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=300,
            payee_id=walmart.payee_id,
        ),
    )
    convert_transaction_to_transfer(session, converted, savings)

    totals = get_payee_totals(session)

    assert totals == {walmart.payee_id: -500}

    # The transfer still moved money between the accounts.
    assert get_account_balance(session, checking) == -200
    assert get_account_balance(session, savings) == -300


def test_get_payee_totals_account_filter(session: Session):
    checking = add_account(session, "Checking")
    credit = add_account(session, "Credit")
    employer = add_payee(session, "Employer")

    for account in (checking, credit):
        add_transaction(
            session,
            TransactionCreate(
                account_id=account.account_id,
                amount=1000,
                payee_id=employer.payee_id,
            ),
        )

    totals = get_payee_totals(session, account=credit)

    assert totals == {employer.payee_id: 1000}

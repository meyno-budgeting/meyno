import datetime as dt

from sqlalchemy.orm import Session

from meyno.application.account import add_account_to_database
from meyno.application.category import add_category_to_database
from meyno.application.payee import add_payee_to_database
from meyno.application.report import (
    get_category_totals_from_database,
    get_payee_totals_from_database,
    get_total_balance_from_database,
)
from meyno.application.transaction import (
    add_split_to_transaction_in_database,
    add_transaction_to_database,
)
from meyno.schemas.transaction import TransactionCreate, TransactionSplitCreate


def _add_transfer_legs(session, left_account, right_account, amount, payee=None):
    left = add_transaction_to_database(
        session,
        TransactionCreate(
            date=dt.date(2026, 1, 15),
            account_id=left_account.account_id,
            amount=amount,
            payee_id=payee.payee_id if payee is not None else None,
        ),
    )

    right = add_transaction_to_database(
        session,
        TransactionCreate(
            date=dt.date(2026, 1, 15),
            account_id=right_account.account_id,
            amount=-amount,
            payee_id=payee.payee_id if payee is not None else None,
        ),
    )

    left.transfer_right_side = right


def test_total_balance_empty(session: Session):
    assert get_total_balance_from_database(session) == 0

    account = add_account_to_database(session, "Checking")
    session.commit()

    assert get_total_balance_from_database(session, None, None, account) == 0


def test_total_balance_for_account(session: Session):
    checking = add_account_to_database(session, "Checking")
    savings = add_account_to_database(session, "Savings")

    session.commit()

    add_transaction_to_database(
        session, TransactionCreate(account_id=checking.account_id, amount=1000)
    )
    add_transaction_to_database(
        session, TransactionCreate(account_id=checking.account_id, amount=-400)
    )
    add_transaction_to_database(
        session, TransactionCreate(account_id=savings.account_id, amount=2000)
    )

    session.commit()

    assert get_total_balance_from_database(session, None, None, checking) == 600
    assert get_total_balance_from_database(session, None, None, savings) == 2000


def test_total_balance_date_range(session: Session):
    account = add_account_to_database(session, "Checking")

    session.commit()

    add_transaction_to_database(
        session,
        TransactionCreate(
            date=dt.date(2026, 1, 10),
            account_id=account.account_id,
            amount=100,
        ),
    )
    add_transaction_to_database(
        session,
        TransactionCreate(
            date=dt.date(2026, 2, 10),
            account_id=account.account_id,
            amount=200,
        ),
    )
    add_transaction_to_database(
        session,
        TransactionCreate(
            date=dt.date(2026, 3, 10),
            account_id=account.account_id,
            amount=300,
        ),
    )

    session.commit()

    # Both bounds are inclusive.
    assert (
        get_total_balance_from_database(
            session, dt.date(2026, 1, 10), dt.date(2026, 2, 10), account
        )
        == 300
    )

    assert (
        get_total_balance_from_database(session, None, dt.date(2026, 1, 10), account)
        == 100
    )

    assert (
        get_total_balance_from_database(session, dt.date(2026, 2, 11), None, account)
        == 300
    )


def test_total_balance_includes_transfer_legs(session: Session):
    checking = add_account_to_database(session, "Checking")
    savings = add_account_to_database(session, "Savings")

    session.commit()

    add_transaction_to_database(
        session, TransactionCreate(account_id=checking.account_id, amount=1000)
    )

    _add_transfer_legs(session, checking, savings, 400)

    session.commit()

    # Each account's balance includes its transfer leg.
    assert get_total_balance_from_database(session, None, None, checking) == 1400
    assert get_total_balance_from_database(session, None, None, savings) == -400

    # Across all accounts, the two legs cancel out.
    assert get_total_balance_from_database(session) == 1000


def test_category_totals_by_category(session: Session):
    account = add_account_to_database(session, "Checking")
    groceries = add_category_to_database(session, "Groceries")
    dining = add_category_to_database(session, "Dining")

    session.commit()

    transaction = add_transaction_to_database(
        session,
        TransactionCreate(account_id=account.account_id, amount=-700),
    )

    add_split_to_transaction_in_database(
        session,
        transaction,
        TransactionSplitCreate(amount=-500, category_id=groceries.category_id),
    )
    add_split_to_transaction_in_database(
        session,
        transaction,
        TransactionSplitCreate(amount=-200, category_id=dining.category_id),
    )

    # Splits without a category land in the None bucket.
    income = add_transaction_to_database(
        session,
        TransactionCreate(account_id=account.account_id, amount=100),
    )
    add_split_to_transaction_in_database(
        session, income, TransactionSplitCreate(amount=100, category_id=None)
    )

    session.commit()

    totals = get_category_totals_from_database(session, None, None, None)

    assert totals == {
        groceries.category_id: -500,
        dining.category_id: -200,
        None: 100,
    }


def test_category_totals_account_filter(session: Session):
    checking = add_account_to_database(session, "Checking")
    credit = add_account_to_database(session, "Credit")
    groceries = add_category_to_database(session, "Groceries")

    session.commit()

    for account, amount in ((checking, -500), (credit, -250)):
        transaction = add_transaction_to_database(
            session,
            TransactionCreate(account_id=account.account_id, amount=amount),
        )
        add_split_to_transaction_in_database(
            session,
            transaction,
            TransactionSplitCreate(amount=amount, category_id=groceries.category_id),
        )

    session.commit()

    totals = get_category_totals_from_database(session, None, None, checking)

    assert totals == {groceries.category_id: -500}


def test_category_totals_date_range(session: Session):
    account = add_account_to_database(session, "Checking")
    groceries = add_category_to_database(session, "Groceries")

    session.commit()

    for transaction_date, amount in (
        (dt.date(2026, 1, 10), -300),
        (dt.date(2026, 3, 20), -100),
    ):
        transaction = add_transaction_to_database(
            session,
            TransactionCreate(
                date=transaction_date,
                account_id=account.account_id,
                amount=amount,
            ),
        )
        add_split_to_transaction_in_database(
            session,
            transaction,
            TransactionSplitCreate(amount=amount, category_id=groceries.category_id),
        )

    session.commit()

    totals = get_category_totals_from_database(
        session, dt.date(2026, 2, 1), dt.date(2026, 3, 31), None
    )

    assert totals == {groceries.category_id: -100}


def test_payee_totals_by_payee(session: Session):
    account = add_account_to_database(session, "Checking")
    walmart = add_payee_to_database(session, "Walmart")

    session.commit()

    add_transaction_to_database(
        session,
        TransactionCreate(
            account_id=account.account_id, amount=-500, payee_id=walmart.payee_id
        ),
    )
    add_transaction_to_database(
        session,
        TransactionCreate(
            account_id=account.account_id, amount=2000, payee_id=walmart.payee_id
        ),
    )

    # Transactions without a payee are not bucketed.
    add_transaction_to_database(
        session,
        TransactionCreate(account_id=account.account_id, amount=100),
    )

    session.commit()

    totals = get_payee_totals_from_database(session, None, None, None)

    assert totals == {walmart.payee_id: 1500}


def test_payee_totals_excludes_transfer_legs(session: Session):
    checking = add_account_to_database(session, "Checking")
    savings = add_account_to_database(session, "Savings")
    walmart = add_payee_to_database(session, "Walmart")

    session.commit()

    add_transaction_to_database(
        session,
        TransactionCreate(
            account_id=checking.account_id, amount=-500, payee_id=walmart.payee_id
        ),
    )

    # Transfer legs can carry a payee (conversion and mirrored updates both
    # set it); they must still be excluded from payee totals.
    _add_transfer_legs(session, checking, savings, 300, payee=walmart)

    session.commit()

    totals = get_payee_totals_from_database(session, None, None, None)

    assert totals == {walmart.payee_id: -500}

    # The same legs count toward each account's balance.
    assert get_total_balance_from_database(session, None, None, checking) == -200
    assert get_total_balance_from_database(session, None, None, savings) == -300


def test_payee_totals_date_range_and_account_filter(session: Session):
    checking = add_account_to_database(session, "Checking")
    credit = add_account_to_database(session, "Credit")
    employer = add_payee_to_database(session, "Employer")

    session.commit()

    for account, transaction_date in (
        (checking, dt.date(2026, 1, 5)),
        (credit, dt.date(2026, 1, 5)),
    ):
        add_transaction_to_database(
            session,
            TransactionCreate(
                date=transaction_date,
                account_id=account.account_id,
                amount=1000,
                payee_id=employer.payee_id,
            ),
        )

    add_transaction_to_database(
        session,
        TransactionCreate(
            date=dt.date(2026, 2, 5),
            account_id=checking.account_id,
            amount=1000,
            payee_id=employer.payee_id,
        ),
    )

    session.commit()

    totals = get_payee_totals_from_database(
        session, dt.date(2026, 1, 1), dt.date(2026, 1, 31), None
    )
    assert totals == {employer.payee_id: 2000}

    totals = get_payee_totals_from_database(session, None, None, credit)
    assert totals == {employer.payee_id: 1000}

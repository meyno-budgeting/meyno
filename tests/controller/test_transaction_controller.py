import datetime as dt

import pytest
from sqlalchemy.orm import Session

from meyno.controller.account import add_account
from meyno.controller.category import add_category
from meyno.controller.payee import add_payee
from meyno.controller.transaction import (
    add_split_to_transaction,
    add_transaction,
    add_transfer,
    convert_transaction_to_transfer,
    convert_transfer_to_transaction,
    delete_split,
    delete_transaction,
    get_all_transactions,
    get_all_transactions_for_account,
    get_transaction_by_id,
    get_transactions_in_range,
    update_split,
    update_transaction,
)
from meyno.exceptions.transaction import (
    InvalidTransactionError,
    InvalidTransferCreateError,
    TransactionConversionError,
    TransactionNotFoundError,
    TransferConversionError,
)
from meyno.schemas.transaction import (
    TransactionCreate,
    TransactionSplitCreate,
    TransactionSplitUpdate,
    TransactionUpdate,
    TransferCreate,
)
from meyno.utils import get_local_todays_date


def test_add_transaction(session: Session):
    account = add_account(session, "Checking")
    payee = add_payee(session, "Walmart")

    transaction_data = TransactionCreate(
        date=dt.date(2026, 8, 25),
        account_id=account.account_id,
        amount=-5000,
        payee_id=payee.payee_id,
        notes="Groceries",
    )

    transaction = add_transaction(session, transaction_data)

    session.expire_all()

    stored_transaction = get_transaction_by_id(
        session,
        transaction.transaction_id,
    )

    assert stored_transaction is not None
    assert stored_transaction.transaction_id is not None
    assert stored_transaction.date == transaction_data.date
    assert stored_transaction.account_id == transaction_data.account_id
    assert stored_transaction.amount == transaction_data.amount
    assert stored_transaction.payee_id == transaction_data.payee_id
    assert stored_transaction.notes == transaction_data.notes


def test_add_transaction_defaults(session: Session):
    account = add_account(session, "Checking")
    today = get_local_todays_date()

    default_transaction_data = TransactionCreate(
        account_id=account.account_id,
    )

    transaction = add_transaction(session, default_transaction_data)

    session.expire_all()

    assert transaction.date == default_transaction_data.date
    assert transaction.date == today
    assert transaction.amount == 0
    assert transaction.payee_id is None
    assert transaction.notes is None


def test_add_transaction_with_valid_splits(session: Session):
    account = add_account(session, "Checking")
    splits = [TransactionSplitCreate(amount=3000), TransactionSplitCreate(amount=5000)]

    transaction_data = TransactionCreate(
        account_id=account.account_id,
        amount=8000,
        splits=splits,
    )

    transaction = add_transaction(session, transaction_data)

    session.expire_all()

    stored_transaction = get_transaction_by_id(
        session,
        transaction.transaction_id,
    )

    assert len(stored_transaction.splits) == 2
    assert stored_transaction.splits[0].amount == 3000
    assert stored_transaction.splits[1].amount == 5000
    assert (
        sum(split.amount for split in stored_transaction.splits)
        == stored_transaction.amount
    )


def test_add_transaction_invalid_empty_splits(session: Session):
    account = add_account(session, "Checking")
    splits = []

    transaction_data = TransactionCreate(
        account_id=account.account_id,
        amount=8000,
        splits=splits,
    )

    with pytest.raises(
        InvalidTransactionError,
        match="Transaction is not part of a valid transfer!",
    ):
        add_transaction(session, transaction_data)

    transactions = get_all_transactions(session)

    assert len(transactions) == 0


def test_add_transaction_invalid_splits_amount(session: Session):
    account = add_account(session, "Checking")
    splits = [TransactionSplitCreate(amount=1000), TransactionSplitCreate(amount=500)]

    transaction_data = TransactionCreate(
        account_id=account.account_id,
        amount=8000,
        splits=splits,
    )

    with pytest.raises(
        InvalidTransactionError,
        match="Splits total does not match Transaction amount!",
    ):
        add_transaction(session, transaction_data)

    transactions = get_all_transactions(session)

    assert len(transactions) == 0


def test_add_transfer(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    transfer_data = TransferCreate(
        left_side_account_id=checking.account_id,
        right_side_account_id=savings.account_id,
        amount=500,
    )

    transfer = add_transfer(session, transfer_data)

    session.expire_all()

    stored_transaction = get_transaction_by_id(
        session,
        transfer.transaction_id,
    )

    assert stored_transaction is transfer
    assert len(stored_transaction.splits) == 0
    assert stored_transaction.account is checking
    assert stored_transaction.amount == 500

    assert stored_transaction.transfer_right_side is not None
    assert len(stored_transaction.transfer_right_side.splits) == 0
    assert stored_transaction.transfer_right_side.account is savings
    assert stored_transaction.transfer_right_side.amount == -500


def test_add_transfer_same_account(session: Session):
    checking = add_account(session, "Checking")

    with pytest.raises(
        InvalidTransferCreateError,
        match="Outgoing and incoming accounts must be different",
    ):
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=checking.account_id,
            amount=500,
        )


def test_get_transaction_by_id(session: Session):
    account = add_account(session, "Checking")

    transaction = add_transaction(
        session, TransactionCreate(account_id=account.account_id)
    )

    session.expire_all()

    stored_transaction = get_transaction_by_id(
        session,
        transaction.transaction_id,
    )

    assert stored_transaction is not None
    assert stored_transaction.transaction_id == transaction.transaction_id


def test_get_all_transactions(session: Session):
    result = get_all_transactions(session)

    assert len(result) == 0

    account = add_account(session, "Checking")

    transaction_1 = add_transaction(
        session, TransactionCreate(account_id=account.account_id)
    )

    transaction_2 = add_transaction(
        session, TransactionCreate(account_id=account.account_id)
    )

    result = get_all_transactions(session)

    assert len(result) == 2
    assert result[0] is transaction_1
    assert result[1] is transaction_2


def test_get_all_transactions_for_account(session: Session):
    account = add_account(session, "Checking")

    result = get_all_transactions_for_account(session, account)

    assert len(result) == 0

    transaction_1 = add_transaction(
        session, TransactionCreate(account_id=account.account_id)
    )

    transaction_2 = add_transaction(
        session, TransactionCreate(account_id=account.account_id)
    )

    result = get_all_transactions_for_account(session, account)

    assert len(result) == 2
    assert result[0] is transaction_1
    assert result[1] is transaction_2


def test_get_transactions_in_range(session: Session):
    account = add_account(session, "Checking")

    assert get_transactions_in_range(session, None, None, None) == []

    for transaction_date in (
        dt.date(2026, 1, 10),
        dt.date(2026, 2, 10),
        dt.date(2026, 3, 10),
    ):
        add_transaction(
            session,
            TransactionCreate(
                date=transaction_date,
                account_id=account.account_id,
            ),
        )

    result = get_transactions_in_range(
        session, dt.date(2026, 2, 1), dt.date(2026, 2, 28), account
    )

    assert len(result) == 1
    assert result[0].date == dt.date(2026, 2, 10)


def test_updating_transfer_with_splits(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    transfer_data = TransferCreate(
        left_side_account_id=checking.account_id,
        right_side_account_id=savings.account_id,
        amount=500,
    )

    transfer = add_transfer(session, transfer_data)

    with pytest.raises(
        InvalidTransactionError,
        match="A transfer cannot have splits!",
    ):
        update_transaction(
            session,
            transfer,
            TransactionUpdate(
                splits=[TransactionSplitCreate(amount=-500)],
            ),
        )


def test_update_transaction(session: Session):
    account = add_account(session, "Checking")
    new_payee = add_payee(session, "Walmart")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=1000,
            notes="Original",
        ),
    )

    update = TransactionUpdate(
        notes="Updated", date=dt.date(2026, 1, 15), payee_id=new_payee.payee_id
    )

    result = update_transaction(session, transaction, update)

    assert result is transaction
    assert transaction.notes == "Updated"
    assert transaction.date == dt.date(2026, 1, 15)
    assert transaction.amount == 1000
    assert transaction.payee is new_payee


def test_update_transaction_amount_single_split(session: Session):
    account = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=1000,
        ),
    )

    update_transaction(
        session,
        transaction,
        TransactionUpdate(amount=1500),
    )

    assert transaction.amount == 1500
    assert len(transaction.splits) == 1
    assert transaction.splits[0].amount == 1500


@pytest.mark.parametrize(
    ("new_amount", "expected_new_split_amount"),
    [
        (75, -25),
        (125, 25),
    ],
)
def test_update_transaction_amount_multiple_splits(
    session: Session,
    new_amount: int,
    expected_new_split_amount: int,
):
    account = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=100,
            splits=[
                TransactionSplitCreate(amount=60),
                TransactionSplitCreate(amount=40),
            ],
        ),
    )

    update_transaction(
        session,
        transaction,
        TransactionUpdate(amount=new_amount),
    )

    assert transaction.amount == new_amount
    assert [split.amount for split in transaction.splits] == [
        60,
        40,
        expected_new_split_amount,
    ]


def test_update_transfer_left_side(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")
    old_amount = 1000
    new_amount = 2000
    payee = add_payee(session, "Walmart")
    new_date = dt.date(2026, 9, 7)

    left_side = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=old_amount,
        ),
    )

    update_transaction(
        session,
        left_side,
        TransactionUpdate(
            amount=new_amount,
            payee_id=payee.payee_id,
            notes="This is a note",
            date=new_date,
        ),
    )

    assert left_side.amount == 2000
    assert left_side.transfer_other_side.amount == -2000
    assert left_side.payee is payee
    assert left_side.transfer_other_side.payee is payee
    assert left_side.notes == "This is a note"
    assert left_side.transfer_other_side.notes == "This is a note"
    assert left_side.date == new_date
    assert left_side.transfer_other_side.date == new_date


def test_update_transfer_right_side(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")
    old_amount = 1000
    new_amount = 2000
    payee = add_payee(session, "Walmart")
    new_date = dt.date(2026, 9, 7)

    left_side = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=old_amount,
        ),
    )

    right_side = left_side.transfer_right_side

    update_transaction(
        session,
        right_side,
        TransactionUpdate(
            amount=new_amount,
            payee_id=payee.payee_id,
            notes="This is a note",
            date=new_date,
        ),
    )

    assert left_side.amount == -2000
    assert left_side.transfer_right_side.amount == 2000
    assert left_side.payee is payee
    assert left_side.transfer_other_side.payee is payee
    assert left_side.notes == "This is a note"
    assert left_side.transfer_other_side.notes == "This is a note"
    assert left_side.date == new_date
    assert left_side.transfer_other_side.date == new_date


def test_delete_transaction(session: Session):
    account = add_account(session, "Checking")
    transaction = add_transaction(
        session,
        TransactionCreate(account_id=account.account_id, amount=10000),
    )

    transaction_id = transaction.transaction_id

    delete_transaction(session, transaction)

    assert len(account.transactions) == 0

    session.expire_all()

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, transaction_id)


def test_delete_transfer_left_side(session: Session):
    left_account = add_account(session, "Checking")
    right_account = add_account(session, "Savings")

    left_side = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=left_account.account_id,
            right_side_account_id=right_account.account_id,
            amount=10000,
        ),
    )

    left_transaction_id = left_side.transaction_id
    other_transaction_id = left_side.transfer_other_side.transaction_id

    delete_transaction(session, left_side)

    session.expire_all()

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, left_transaction_id)

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, other_transaction_id)


def test_delete_transfer_right_side(session: Session):
    left_account = add_account(session, "Checking")
    right_account = add_account(session, "Savings")

    left_side = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=left_account.account_id,
            right_side_account_id=right_account.account_id,
            amount=10000,
        ),
    )

    other_side = left_side.transfer_other_side

    left_transaction_id = left_side.transaction_id
    other_transaction_id = other_side.transaction_id

    delete_transaction(session, other_side)

    session.expire_all()

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, left_transaction_id)

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, other_transaction_id)


def test_convert_transaction_to_transfer(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")
    payee = add_payee(session, "Walmart")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
            payee_id=payee.payee_id,
            notes="This is a note",
        ),
    )

    convert_transaction_to_transfer(session, transaction, savings)

    assert len(transaction.splits) == 0
    assert transaction.transfer_other_side is not None
    assert len(transaction.transfer_other_side.splits) == 0
    assert transaction.transfer_other_side.account is savings
    assert transaction.transfer_other_side.payee is payee
    assert transaction.transfer_other_side.notes == "This is a note"
    assert transaction.transfer_other_side.amount == 500
    assert transaction.transfer_other_side.date == transaction.date
    assert transaction.transfer_other_side.transfer_other_side is transaction


def test_convert_transaction_to_transfer_same_account(session: Session):
    checking = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
            notes="This is a note",
        ),
    )

    with pytest.raises(TransactionConversionError, match="Accounts must be different"):
        convert_transaction_to_transfer(session, transaction, checking)


def test_convert_transfer_to_transaction_left_side(session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    transfer_left_side = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=-5000,
        ),
    )

    right_side_transaction_id = transfer_left_side.transfer_other_side.transaction_id

    convert_transfer_to_transaction(session, transfer_left_side)

    assert transfer_left_side.transfer_other_side is None

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, right_side_transaction_id)


def test_convert_transfer_to_transaction_right_side(session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    transfer_left_side = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=-5000,
        ),
    )

    transfer_right_side = transfer_left_side.transfer_other_side
    left_side_transaction_id = transfer_left_side.transaction_id

    convert_transfer_to_transaction(session, transfer_right_side)

    assert transfer_right_side.transfer_other_side is None

    with pytest.raises(TransactionNotFoundError):
        get_transaction_by_id(session, left_side_transaction_id)


def test_convert_already_transfer(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    transfer = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=-5000,
        ),
    )

    with pytest.raises(
        TransactionConversionError, match="Transaction is already a transfer"
    ):
        convert_transaction_to_transfer(session, transfer, checking)

    with pytest.raises(
        TransactionConversionError, match="Transaction is already a transfer"
    ):
        convert_transaction_to_transfer(session, transfer, savings)


def test_convert_already_transaction(session: Session):
    checking = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
        ),
    )

    with pytest.raises(TransferConversionError):
        convert_transfer_to_transaction(session, transaction)


def test_add_split_to_transaction_defaults(session: Session):
    checking = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
        ),
    )

    new_split = add_split_to_transaction(session, transaction, TransactionSplitCreate())

    assert len(transaction.splits) == 2
    assert transaction.splits[1] is new_split
    assert transaction.splits[1].amount == 0
    assert transaction.splits[1].category is None
    assert transaction.amount == -500


def test_add_split_to_transaction(session: Session):
    checking = add_account(session, "Checking")
    category = add_category(session, "Groceries")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
        ),
    )

    new_split = add_split_to_transaction(
        session,
        transaction,
        TransactionSplitCreate(
            category_id=category.category_id,
            amount=-100,
        ),
    )

    assert len(transaction.splits) == 2
    assert transaction.splits[1] is new_split
    assert transaction.splits[1].amount == -100
    assert transaction.splits[1].category is category
    assert transaction.amount == -600


def test_update_split(session: Session):
    checking = add_account(session, "Checking")
    groceries = add_category(session, "Groceries")
    fun = add_category(session, "Fun")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
            splits=[
                TransactionSplitCreate(
                    amount=-300,
                    category_id=groceries.category_id,
                ),
                TransactionSplitCreate(
                    amount=-200,
                ),
            ],
        ),
    )

    split = update_split(
        session,
        transaction.splits[1],
        TransactionSplitUpdate(
            amount=-300,
            category_id=fun.category_id,
        ),
    )

    assert split.amount == -300
    assert split.category is fun
    assert transaction.amount == -600


def test_delete_split(session: Session):
    checking = add_account(session, "Checking")
    groceries = add_category(session, "Groceries")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-500,
            splits=[
                TransactionSplitCreate(
                    amount=-300,
                    category_id=groceries.category_id,
                ),
                TransactionSplitCreate(
                    amount=-200,
                ),
            ],
        ),
    )

    delete_split(session, transaction.splits[0])

    assert len(transaction.splits) == 1
    assert transaction.amount == -200


def test_delete_last_split(session: Session):
    checking = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=checking.account_id,
            amount=-200,
            splits=[
                TransactionSplitCreate(
                    amount=-200,
                ),
            ],
        ),
    )

    with pytest.raises(
        InvalidTransactionError, match="Transaction is not part of a valid transfer!"
    ):
        delete_split(session, transaction.splits[0])

    assert len(transaction.splits) == 1
    assert transaction.amount == -200


def test_update_transfer_rejects_account_change(session: Session):
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")
    cash = add_account(session, "Cash")

    transfer = add_transfer(
        session,
        TransferCreate(
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=1000,
        ),
    )

    with pytest.raises(InvalidTransactionError, match="Cannot change the account"):
        update_transaction(
            session, transfer, TransactionUpdate(account_id=cash.account_id)
        )

    session.expire_all()

    stored = get_transaction_by_id(session, transfer.transaction_id)

    assert stored.account_id == checking.account_id
    assert stored.transfer_other_side.account_id == savings.account_id


def test_update_transaction_clears_payee(session: Session):
    account = add_account(session, "Checking")
    payee = add_payee(session, "Walmart")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=1000,
            payee_id=payee.payee_id,
        ),
    )

    update_transaction(session, transaction, TransactionUpdate(payee_id=None))

    session.expire_all()

    stored = get_transaction_by_id(session, transaction.transaction_id)

    assert stored.payee_id is None


def test_update_transaction_clears_notes(session: Session):
    account = add_account(session, "Checking")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=1000,
            notes="Some note",
        ),
    )

    update_transaction(session, transaction, TransactionUpdate(notes=None))

    session.expire_all()

    stored = get_transaction_by_id(session, transaction.transaction_id)

    assert stored.notes is None


def test_update_split_clears_category(session: Session):
    account = add_account(session, "Checking")
    groceries = add_category(session, "Groceries")

    transaction = add_transaction(
        session,
        TransactionCreate(
            account_id=account.account_id,
            amount=-500,
            splits=[
                TransactionSplitCreate(
                    amount=-500,
                    category_id=groceries.category_id,
                ),
            ],
        ),
    )

    update_split(
        session, transaction.splits[0], TransactionSplitUpdate(category_id=None)
    )

    session.expire_all()

    stored = get_transaction_by_id(session, transaction.transaction_id)

    assert stored.splits[0].category_id is None

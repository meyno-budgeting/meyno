import datetime as dt
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from meyno.database.models import Account, Transaction, TransactionSplit

if TYPE_CHECKING:
    from meyno.schemas.transaction import (
        TransactionCreate,
        TransactionSplitCreate,
        TransactionSplitUpdate,
        TransactionUpdate,
    )


def get_transaction_by_id_from_database(
    session: Session, transaction_id: uuid.UUID
) -> Transaction | None:
    return session.get(Transaction, transaction_id)


def get_all_transactions_from_database(session: Session) -> list[Transaction]:
    return list(
        session.scalars(
            select(Transaction).order_by(Transaction.date, Transaction.transaction_id)
        )
    )


def get_all_transactions_for_account_from_database(
    session: Session, account: Account
) -> list[Transaction]:
    return list(
        session.scalars(
            select(Transaction)
            .where(Transaction.account_id == account.account_id)
            .order_by(Transaction.date, Transaction.transaction_id)
        )
    )


def get_transactions_in_range_from_database(
    session: Session,
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    account: Account | None = None,
) -> list[Transaction]:
    """
    Transactions within an inclusive date range, optionally one account.

    Ordered by date, then transaction id, matching the existing list
    queries.
    """
    statement = select(Transaction)

    if account is not None:
        statement = statement.where(Transaction.account_id == account.account_id)

    if start_date is not None:
        statement = statement.where(Transaction.date >= start_date)

    if end_date is not None:
        statement = statement.where(Transaction.date <= end_date)

    return list(
        session.scalars(
            statement.order_by(Transaction.date, Transaction.transaction_id)
        )
    )


def add_transaction_to_database(
    session: Session,
    transaction_data: TransactionCreate,
) -> Transaction:

    transaction = Transaction(
        date=transaction_data.date,
        account_id=transaction_data.account_id,
        amount=transaction_data.amount,
        payee_id=transaction_data.payee_id,
        notes=transaction_data.notes,
    )

    session.add(transaction)

    return transaction


def update_transaction_in_database(
    transaction: Transaction,
    update: TransactionUpdate,
) -> Transaction:

    if update.date is not None:
        transaction.date = update.date

    if update.account_id is not None:
        transaction.account_id = update.account_id

    if "payee_id" in update.model_fields_set:
        transaction.payee_id = update.payee_id

    if update.amount is not None:
        transaction.amount = update.amount

    if "notes" in update.model_fields_set:
        transaction.notes = update.notes

    if update.splits is not None:
        transaction.splits = [
            TransactionSplit(
                amount=split.amount,
                category_id=split.category_id,
            )
            for split in update.splits
        ]

    return transaction


def delete_transaction_from_database(
    session: Session, transaction: Transaction
) -> None:
    session.delete(transaction)


def add_split_to_transaction_in_database(
    session: Session, transaction: Transaction, split_data: TransactionSplitCreate
) -> TransactionSplit:

    split = TransactionSplit(
        transaction=transaction,
        category_id=split_data.category_id,
        amount=split_data.amount,
    )

    session.add(split)

    return split


def get_split_by_id_from_database(
    session: Session, split_id: uuid.UUID
) -> TransactionSplit | None:
    return session.get(TransactionSplit, split_id)


def update_split_in_database(
    split: TransactionSplit, update_data: TransactionSplitUpdate
) -> TransactionSplit:

    if update_data.amount is not None:
        split.amount = update_data.amount

    if "category_id" in update_data.model_fields_set:
        split.category_id = update_data.category_id

    return split


def delete_split_from_transaction_in_database(
    session: Session, split: TransactionSplit
) -> None:
    session.delete(split)

import datetime as dt

import pytest
import uuid6

from meyno.exceptions.transaction import InvalidTransactionUpdateError
from meyno.schemas.transaction import TransactionUpdate


def test_update_rejects_explicit_none_date():
    with pytest.raises(InvalidTransactionUpdateError, match="date cannot be None"):
        TransactionUpdate(date=None)


def test_update_rejects_explicit_none_account_id():
    with pytest.raises(
        InvalidTransactionUpdateError, match="account_id cannot be None"
    ):
        TransactionUpdate(account_id=None)


def test_update_rejects_explicit_none_amount():
    with pytest.raises(InvalidTransactionUpdateError, match="amount cannot be None"):
        TransactionUpdate(amount=None)


def test_update_rejects_explicit_none_splits():
    with pytest.raises(InvalidTransactionUpdateError, match="splits cannot be None"):
        TransactionUpdate(splits=None)


def test_update_allows_omitted_non_clearable_fields():
    update = TransactionUpdate(payee_id=None)

    assert update.date is None
    assert update.account_id is None
    assert update.amount is None
    assert update.splits is None
    assert "date" not in update.model_fields_set
    assert "account_id" not in update.model_fields_set
    assert "amount" not in update.model_fields_set
    assert "splits" not in update.model_fields_set


def test_update_allows_explicit_none_for_clearable_fields():
    update = TransactionUpdate(payee_id=None, notes=None)

    assert update.payee_id is None
    assert update.notes is None
    assert "payee_id" in update.model_fields_set
    assert "notes" in update.model_fields_set


def test_update_accepts_provided_values():
    update = TransactionUpdate(
        date=dt.date(2026, 12, 23),
        account_id=uuid6.uuid7(),
        amount=-1000,
        notes="test",
    )

    assert update.date == dt.date(2026, 12, 23)
    assert update.amount == -1000
    assert update.notes == "test"

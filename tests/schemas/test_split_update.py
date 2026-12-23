import pytest
import uuid6

from meyno.exceptions.transaction import InvalidTransactionSplitUpdateError
from meyno.schemas.transaction import TransactionSplitUpdate


def test_split_update_rejects_explicit_none_amount():
    with pytest.raises(
        InvalidTransactionSplitUpdateError, match="amount cannot be None"
    ):
        TransactionSplitUpdate(amount=None)


def test_split_update_allows_clearable_and_omitted_fields():
    update = TransactionSplitUpdate(category_id=None)

    assert update.amount is None
    assert "amount" not in update.model_fields_set
    assert "category_id" in update.model_fields_set


def test_split_update_accepts_provided_values():
    update = TransactionSplitUpdate(amount=-1000, category_id=uuid6.uuid7())

    assert update.amount == -1000
    assert update.category_id is not None

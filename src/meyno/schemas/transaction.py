import datetime as dt
import uuid
from typing import Self

from pydantic import BaseModel, Field, model_validator

from meyno.exceptions.transaction import (
    InvalidTransactionSplitUpdateError,
    InvalidTransactionUpdateError,
    InvalidTransferCreateError,
)
from meyno.utils import get_local_todays_date


class TransactionSplitCreate(BaseModel):
    amount: int = 0
    category_id: uuid.UUID | None = None


class TransactionSplitUpdate(BaseModel):
    amount: int | None = None
    category_id: uuid.UUID | None = None

    # amount is not nullable on the model and cannot be cleared, so an
    # explicit None is rejected here instead of being silently ignored by
    # the application layer. category_id remains clearable (None = clear).
    @model_validator(mode="after")
    def validate_non_clearable_fields(self) -> Self:
        if "amount" in self.model_fields_set and self.amount is None:
            message = "amount cannot be None; omit the field to leave it unchanged"
            raise InvalidTransactionSplitUpdateError(message)

        return self


class TransactionCreate(BaseModel):
    date: dt.date = Field(default_factory=get_local_todays_date)
    account_id: uuid.UUID
    amount: int = 0
    payee_id: uuid.UUID | None = None
    notes: str | None = None
    splits: list[TransactionSplitCreate] | None = None


class TransferCreate(BaseModel):
    date: dt.date = Field(default_factory=get_local_todays_date)
    left_side_account_id: uuid.UUID
    right_side_account_id: uuid.UUID
    amount: int = 0
    notes: str | None = None

    @model_validator(mode="after")
    def validate_accounts(self) -> Self:
        if self.left_side_account_id == self.right_side_account_id:
            raise InvalidTransferCreateError(
                "Outgoing and incoming accounts must be different"
            )

        return self


class TransactionUpdate(BaseModel):
    date: dt.date | None = None
    account_id: uuid.UUID | None = None
    payee_id: uuid.UUID | None = None
    amount: int | None = None
    notes: str | None = None
    splits: list[TransactionSplitCreate] | None = None

    # date, account_id, and amount are not nullable on the model, and splits
    # cannot be cleared, so None is not a valid value for them: an explicit
    # None is rejected here instead of being silently ignored by the
    # application layer. payee_id and notes remain clearable (None = clear).
    @model_validator(mode="after")
    def validate_non_clearable_fields(self) -> Self:
        for field in ("date", "account_id", "amount", "splits"):
            if field in self.model_fields_set and getattr(self, field) is None:
                message = (
                    f"{field} cannot be None; omit the field to leave it unchanged"
                )
                raise InvalidTransactionUpdateError(message)

        return self

"""Tests for RegisterModel, exercised without the window.

The model owns the register's display logic — newest-first ordering,
type filter, split expansion, cell formatting — so it can be verified
independently of any widget.
"""

import datetime as dt
import uuid

from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from meyno.gui.register import (
    COL_AMOUNT,
    COL_BALANCE,
    COL_CATEGORY,
    COL_DATE,
    COL_NOTES,
    COL_PAYEE,
    TYPE_ANY,
    TYPE_EXPENSE,
    TYPE_INCOME,
    RegisterModel,
    RowDisplay,
    SplitDisplay,
)


def make_row(amount: int, **overrides) -> RowDisplay:
    """A plain (non-split) row; override fields per test."""
    base: dict = {
        "transaction_id": uuid.uuid7(),
        "date": dt.date(2026, 12, 1),
        "payee": "Employer",
        "category": "Income",
        "is_split": False,
        "splits": (),
        "amount": amount,
        "notes": "",
        "balance": None,
    }

    base.update(overrides)
    return RowDisplay(**base)


def make_split_row() -> RowDisplay:
    return make_row(
        amount=-7000,
        payee="Cafe",
        category="",
        is_split=True,
        splits=(
            SplitDisplay(category="Rent", amount=-4000),
            SplitDisplay(category="Coffee", amount=-3000),
        ),
    )


def data(
    model: RegisterModel, row: int, column: int, role=Qt.ItemDataRole.DisplayRole
) -> object:
    return model.data(model.index(row, column), role)


def test_headers_and_newest_first_ordering(qtbot: QtBot) -> None:
    model = RegisterModel()
    oldest = make_row(amount=10000, date=dt.date(2026, 12, 1))
    newest = make_row(amount=-2550, date=dt.date(2026, 12, 2), notes="Weekly shop")

    model.set_rows([oldest, newest])

    assert model.columnCount() == len(RegisterModel.HEADERS)
    headers = [model.headerData(i, Qt.Orientation.Horizontal) for i in range(6)]
    assert headers == ["Date", "Payee", "Category", "Amount", "Balance", "Notes"]

    # Rows are stored oldest-first (query order) and displayed newest-first.
    assert model.rowCount() == 2
    assert data(model, 0, COL_DATE) == "12/02/26"
    assert data(model, 0, COL_NOTES) == "Weekly shop"
    assert data(model, 1, COL_DATE) == "12/01/26"


def test_cell_formatting_and_blank_balance(qtbot: QtBot) -> None:
    model = RegisterModel()
    row = make_row(amount=-2550, payee="Grocery", balance=7450, notes="Weekly shop")
    model.set_rows([row])

    assert data(model, 0, COL_PAYEE) == "Grocery"
    assert data(model, 0, COL_AMOUNT) == "-25.50"
    assert data(model, 0, COL_BALANCE) == "74.50"

    # A None balance (the All Accounts view) renders blank, not "0".
    model.set_rows([make_row(amount=1000, balance=None)])
    assert data(model, 0, COL_BALANCE) == ""


def test_split_expansion_and_collapse(qtbot: QtBot) -> None:
    model = RegisterModel()
    row = make_split_row()
    model.set_rows([row])

    # Collapsed: one "Split (2)" line, no split rows, count unaffected.
    assert model.rowCount() == 1
    assert data(model, 0, COL_CATEGORY) == "Split (2)"
    assert model.transaction_count() == 1
    assert model.transaction_id_at(0) == row.transaction_id

    model.toggle_expansion(row.transaction_id)

    assert model.rowCount() == 3
    split_categories = {
        data(model, 1, COL_CATEGORY).strip(),
        data(model, 2, COL_CATEGORY).strip(),
    }
    assert split_categories == {"Rent", "Coffee"}
    split_amounts = {data(model, 1, COL_AMOUNT), data(model, 2, COL_AMOUNT)}
    assert split_amounts == {"-40.00", "-30.00"}

    # Split lines carry no date/payee and are inert for selection.
    assert data(model, 1, COL_DATE) == ""
    assert data(model, 1, COL_PAYEE) == ""
    assert model.transaction_id_at(1) is None
    assert model.transaction_count() == 1

    # Split lines are display-only: selectable for transactions, not for
    # split rows.
    assert bool(model.flags(model.index(0, 0)) & Qt.ItemFlag.ItemIsSelectable)
    assert not bool(model.flags(model.index(1, 0)) & Qt.ItemFlag.ItemIsSelectable)

    model.toggle_expansion(row.transaction_id)
    assert model.rowCount() == 1
    assert data(model, 0, COL_CATEGORY) == "Split (2)"


def test_expansion_resets_when_rows_change(qtbot: QtBot) -> None:
    model = RegisterModel()
    row = make_split_row()
    model.set_rows([row])
    model.toggle_expansion(row.transaction_id)
    assert model.rowCount() == 3

    model.set_rows([make_row(amount=1000)])
    assert model.rowCount() == 1


def test_type_filter(qtbot: QtBot) -> None:
    model = RegisterModel()
    income = make_row(amount=1000)
    expense = make_row(amount=-250)
    model.set_rows([income, expense])

    assert model.transaction_count() == 2

    model.set_type_mode(TYPE_INCOME)
    assert model.transaction_count() == 1
    assert data(model, 0, COL_AMOUNT) == "10.00"

    model.set_type_mode(TYPE_EXPENSE)
    assert model.transaction_count() == 1
    assert data(model, 0, COL_AMOUNT) == "-2.50"

    model.set_type_mode(TYPE_ANY)
    assert model.transaction_count() == 2


def test_display_roles(qtbot: QtBot) -> None:
    model = RegisterModel()
    model.set_rows([make_row(amount=1000, balance=1000)])

    # Amount and balance columns right-align their text; others don't.
    assert data(model, 0, COL_AMOUNT, Qt.ItemDataRole.TextAlignmentRole) == int(
        Qt.AlignmentFlag.AlignRight
    )
    assert data(model, 0, COL_BALANCE, Qt.ItemDataRole.TextAlignmentRole) == int(
        Qt.AlignmentFlag.AlignRight
    )
    assert data(model, 0, COL_DATE, Qt.ItemDataRole.TextAlignmentRole) is None

    # Split lines are tinted; transaction rows are not.
    assert data(model, 0, COL_DATE, Qt.ItemDataRole.BackgroundRole) is None
    split_row = make_split_row()
    model.set_rows([split_row])
    model.toggle_expansion(split_row.transaction_id)
    assert data(model, 1, COL_CATEGORY, Qt.ItemDataRole.BackgroundRole) is not None
    assert data(model, 0, COL_DATE, Qt.ItemDataRole.BackgroundRole) is None


def test_invalid_index_is_safe(qtbot: QtBot) -> None:
    model = RegisterModel()
    model.set_rows([make_row(amount=1000)])

    assert model.data(model.index(5, 0)) is None
    assert model.transaction_id_at(5) is None
    assert model.data(model.createIndex(0, 99)) is None


def test_rows_not_mutable_via_model(qtbot: QtBot) -> None:
    """The model is read-only: no editable flag, no setData override."""
    model = RegisterModel()
    model.set_rows([make_row(amount=1000)])

    index = model.index(0, COL_AMOUNT)
    assert not bool(model.flags(index) & Qt.ItemFlag.ItemIsEditable)
    assert model.setData(index, "not-possible", Qt.ItemDataRole.EditRole) is False
    assert data(model, 0, COL_AMOUNT) == "10.00"

import datetime as dt

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QLabel, QListWidgetItem
from pytestqt.qtbot import QtBot

from meyno.controller.account import add_account
from meyno.controller.category import add_category
from meyno.controller.payee import add_payee
from meyno.controller.transaction import add_transaction, add_transfer
from meyno.gui.register import (
    COL_AMOUNT,
    COL_BALANCE,
    COL_CATEGORY,
    COL_DATE,
    COL_PAYEE,
    TYPE_EXPENSE,
    TYPE_INCOME,
    RegisterWindow,
)
from meyno.schemas.transaction import (
    TransactionCreate,
    TransactionSplitCreate,
    TransferCreate,
)


def make_window(session, qtbot: QtBot) -> RegisterWindow:
    window = RegisterWindow(session_factory=lambda: session)
    qtbot.addWidget(window)
    return window


def select_account(window: RegisterWindow, name: str) -> None:
    for index in range(window.account_list.count()):
        item = window.account_list.item(index)
        if item.text() == name:
            item.setSelected(True)
            return

    raise AssertionError(f"account {name!r} not found in sidebar")


def cell(window: RegisterWindow, row: int, column: int) -> str:
    value = window.register_model.data(window.register_model.index(row, column))
    assert isinstance(value, str)
    return value


def row_count(window: RegisterWindow) -> int:
    return window.register_model.rowCount()


def sidebar_balance(item: QListWidgetItem) -> str | None:
    """The account balance shown on a sidebar row, or None if none is shown."""
    widget = item.listWidget().itemWidget(item)
    if widget is None:
        return None

    labels = [
        label.text()
        for label in widget.findChildren(QLabel)
        if label.objectName() == "account_balance"
    ]

    return labels[0] if labels else None


def test_sidebar_lists_accounts_with_balances_and_net_worth(
    session, qtbot: QtBot
) -> None:
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=10000
        ),
    )

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=savings.account_id, amount=5000
        ),
    )

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 2), account_id=savings.account_id, amount=-7000
        ),
    )

    window = make_window(session, qtbot)

    names = [
        window.account_list.item(index).text()
        for index in range(window.account_list.count())
    ]

    assert names == ["All Accounts", "Checking", "Savings"]
    assert window.networth_value.text() == "$80.00"

    # Each account row shows its balance in a right-aligned label.
    balances = {
        window.account_list.item(index).text(): sidebar_balance(
            window.account_list.item(index)
        )
        for index in range(window.account_list.count())
    }

    assert balances == {
        "All Accounts": None,
        "Checking": "$100.00",
        "Savings": "-$20.00",
    }

    # Negative balances get a colored (red) style.
    savings_item = window.account_list.item(2)
    savings_widget = savings_item.listWidget().itemWidget(savings_item)
    assert savings_widget is not None

    negative_labels = [
        label
        for label in savings_widget.findChildren(QLabel)
        if label.objectName() == "account_balance"
    ]

    assert negative_labels
    assert "color" in negative_labels[0].styleSheet()


def test_register_running_balance_newest_first(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    employer = add_payee(session, "Employer")
    grocer = add_payee(session, "Grocery")

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1),
            account_id=checking.account_id,
            amount=10000,
            payee_id=employer.payee_id,
        ),
    )

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 2),
            account_id=checking.account_id,
            amount=-2550,
            payee_id=grocer.payee_id,
            notes="Weekly shop",
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    assert window.account_title.text() == "Checking"
    assert window.balance_caption.text() == "Today's Balance"
    assert window.balance_value.text() == "$74.50"
    assert window.count_label.text() == "2 items"

    # Newest first, balance running from the oldest row.
    assert cell(window, 0, COL_DATE) == "12/02/26"
    assert cell(window, 0, COL_AMOUNT) == "-25.50"
    assert cell(window, 0, COL_BALANCE) == "74.50"
    assert cell(window, 0, 5) == "Weekly shop"

    assert cell(window, 1, COL_DATE) == "12/01/26"
    assert cell(window, 1, COL_AMOUNT) == "100.00"
    assert cell(window, 1, COL_BALANCE) == "100.00"


def test_selection_id_clears_when_row_leaves_view(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    add_account(session, "Savings")

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1),
            account_id=checking.account_id,
            amount=1000,
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    selection = window.register_table.selectionModel()
    window.register_table.selectRow(0)
    assert window._selected_transaction_id is not None

    # Switching to an account that lacks the transaction leaves no visible
    # selection, so the tracked id must clear — and not resurrect the row
    # when the user switches back.
    select_account(window, "Savings")
    assert window._selected_transaction_id is None
    assert selection.selectedRows() == []

    select_account(window, "Checking")
    assert selection.selectedRows() == []
    assert window._selected_transaction_id is None


def test_all_accounts_view_hides_balance_column(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=1000
        ),
    )

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 2), account_id=savings.account_id, amount=2000
        ),
    )

    window = make_window(session, qtbot)

    # "All Accounts" is selected by default.
    assert window.account_title.text() == "All Accounts"
    assert window.balance_caption.text() == "Net Worth"
    assert window.balance_value.text() == "$30.00"
    assert window.register_table.isColumnHidden(COL_BALANCE)
    assert window.count_label.text() == "2 items"


def test_transfer_rows_label_the_other_account(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")

    add_transfer(
        session,
        TransferCreate(
            date=dt.date(2026, 12, 3),
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=-5000,
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")
    assert cell(window, 0, COL_CATEGORY) == "Transfer to Savings"
    assert cell(window, 0, COL_AMOUNT) == "-50.00"

    select_account(window, "Savings")
    assert cell(window, 0, COL_CATEGORY) == "Transfer from Checking"
    assert cell(window, 0, COL_AMOUNT) == "50.00"


def test_split_rows_expand_on_double_click(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    cafe = add_payee(session, "Cafe")
    rent = add_category(session, "Rent")
    coffee = add_category(session, "Coffee")

    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 4),
            account_id=checking.account_id,
            amount=-7000,
            payee_id=cafe.payee_id,
            splits=[
                TransactionSplitCreate(amount=-4000, category_id=rent.category_id),
                TransactionSplitCreate(amount=-3000, category_id=coffee.category_id),
            ],
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    assert row_count(window) == 1
    assert cell(window, 0, COL_CATEGORY) == "Split (2)"

    index = window.register_model.index(0, 0)
    window.register_table.doubleClicked.emit(index)

    assert row_count(window) == 3
    assert cell(window, 1, COL_CATEGORY).strip() in ("Rent", "Coffee")
    assert cell(window, 1, COL_AMOUNT) in ("-40.00", "-30.00")
    assert cell(window, 2, COL_CATEGORY).strip() in ("Rent", "Coffee")
    assert cell(window, 2, COL_AMOUNT) in ("-40.00", "-30.00")
    assert cell(window, 1, COL_DATE) == ""
    assert cell(window, 1, COL_PAYEE) == ""

    # Double-click again to collapse.
    index = window.register_model.index(0, 0)
    window.register_table.doubleClicked.emit(index)
    assert row_count(window) == 1


def test_type_filter(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=1000
        ),
    )
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 2), account_id=checking.account_id, amount=-250
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    window.type_combo.setCurrentIndex(TYPE_INCOME)
    assert row_count(window) == 1
    assert cell(window, 0, COL_AMOUNT) == "10.00"
    assert window.count_label.text() == "1 item"

    window.type_combo.setCurrentIndex(TYPE_EXPENSE)
    assert row_count(window) == 1
    assert cell(window, 0, COL_AMOUNT) == "-2.50"


def test_date_filter_is_inclusive_and_clearable(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=1000
        ),
    )
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 2), account_id=checking.account_id, amount=-250
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    window.date_from.setDate(QDate(2026, 12, 2))
    assert row_count(window) == 1
    assert cell(window, 0, COL_DATE) == "12/02/26"

    window.date_from.setDate(QDate(2026, 12, 1))
    assert row_count(window) == 2

    window.btn_clear_dates.click()
    assert window.date_from.date() == QDate(1900, 1, 1)
    assert row_count(window) == 2


def test_date_filter_anchors_running_balance(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 11, 30), account_id=checking.account_id, amount=5000
        ),
    )
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=-1000
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    # Only December shown: the balance must still account for November.
    window.date_from.setDate(QDate(2026, 12, 1))
    assert row_count(window) == 1
    assert cell(window, 0, COL_BALANCE) == "40.00"


def test_inverted_date_range_shows_nothing(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=1000
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    window.date_from.setDate(QDate(2026, 12, 2))
    window.date_to.setDate(QDate(2026, 12, 1))
    assert row_count(window) == 0
    assert window.count_label.text() == "0 items"


def test_running_balance_with_transfer_in_and_out(session, qtbot: QtBot) -> None:
    checking = add_account(session, "Checking")
    savings = add_account(session, "Savings")
    add_transaction(
        session,
        TransactionCreate(
            date=dt.date(2026, 12, 1), account_id=checking.account_id, amount=10000
        ),
    )
    add_transfer(
        session,
        TransferCreate(
            date=dt.date(2026, 12, 2),
            left_side_account_id=checking.account_id,
            right_side_account_id=savings.account_id,
            amount=-3000,
        ),
    )

    window = make_window(session, qtbot)
    select_account(window, "Checking")

    # Transfers count toward the balance, Quicken-style.
    assert window.balance_value.text() == "$70.00"
    assert cell(window, 0, COL_BALANCE) == "70.00"
    assert cell(window, 1, COL_BALANCE) == "100.00"

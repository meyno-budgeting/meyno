"""
Quicken-style read-only register window.

Built on top of the generated ``ui_register`` module (compiled from
``register.ui``), so the layout stays editable in Qt Designer:
``uv run pyside6-uic src/meyno/gui/register.ui -o src/meyno/gui/ui_register.py``.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMainWindow,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from meyno.controller.account import get_account_by_id, get_all_accounts
from meyno.controller.report import get_account_balance, get_net_worth
from meyno.controller.transaction import get_transactions_in_range
from meyno.gui.formatting import format_amount, format_date, format_money
from meyno.gui.ui_register import Ui_MainWindow

if TYPE_CHECKING:
    from collections.abc import Callable

    from PySide6.QtCore import QModelIndex
    from PySide6.QtWidgets import QDateEdit
    from sqlalchemy.orm import Session

    from meyno.database.models import Transaction

COL_DATE = 0
COL_PAYEE = 1
COL_CATEGORY = 2
COL_AMOUNT = 3
COL_BALANCE = 4
COL_NOTES = 5

# QDate sentinel the date editors use to mean "no bound". Qt dates are only
# valid from 1752-09-14 onward, so the sentinel must live in that range.
_ANY_DATE = QDate(1900, 1, 1)

# type_combo indices, matching the item order in register.ui.
TYPE_ANY = 0
TYPE_INCOME = 1
TYPE_EXPENSE = 2

SPLIT_ROW_COLOR = QColor("#dce8f5")


@dataclass(frozen=True)
class SplitDisplay:
    """A split line rendered beneath its parent transaction."""

    category: str
    amount: int


@dataclass(frozen=True)
class RowDisplay:
    """A transaction flattened into plain data, free of ORM references."""

    transaction_id: uuid.UUID
    date: dt.date
    payee: str
    category: str
    is_split: bool
    splits: tuple[SplitDisplay, ...]
    amount: int
    notes: str
    balance: int | None


class RegisterWindow(Ui_MainWindow, QMainWindow):
    """Quicken-style register: account sidebar plus a read-only transaction table."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        super().__init__()
        self.setupUi(self)

        self.session_factory = session_factory
        self._selected_account_id: uuid.UUID | None = None
        self._rows: list[RowDisplay] = []
        self._expanded: set[uuid.UUID] = set()

        self._init_date_edits()
        self._init_table()
        self._connect_signals()

        self.refresh_accounts()

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def _init_date_edits(self) -> None:
        for edit in (self.date_from, self.date_to):
            # Date at or below the minimum renders as the "Any" special text,
            # which doubles as our unbounded sentinel.
            edit.setMinimumDate(_ANY_DATE)
            edit.setDate(_ANY_DATE)

    def _init_table(self) -> None:
        table = self.register_table
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(
            ["Date", "Payee", "Category", "Amount", "Balance", "Notes"]
        )
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setStretchLastSection(True)
        for column, width in enumerate((90, 200, 200, 110, 110)):
            table.setColumnWidth(column, width)

    def _connect_signals(self) -> None:
        self.account_list.itemSelectionChanged.connect(
            self._on_account_selection_changed
        )
        self.date_from.dateChanged.connect(lambda _date: self._on_date_changed())
        self.date_to.dateChanged.connect(lambda _date: self._on_date_changed())
        self.type_combo.currentIndexChanged.connect(lambda _index: self._render())
        self.btn_clear_dates.clicked.connect(self._on_clear_dates)
        self.register_table.doubleClicked.connect(self._on_row_double_clicked)

        # New/Edit/Delete need the transaction editor, which is not built
        # yet; keep the buttons visible but disabled until then.
        self.btn_new.setEnabled(False)
        self.btn_edit.setEnabled(False)
        self.btn_delete.setEnabled(False)

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    def refresh_accounts(self) -> None:
        """Rebuild the account sidebar and net worth from the database."""
        with self.session_factory() as session:
            accounts = sorted(
                get_all_accounts(session), key=lambda account: account.name.lower()
            )
            account_rows = [
                (
                    account.account_id,
                    account.name,
                    get_account_balance(session, account),
                )
                for account in accounts
            ]
            net_worth = get_net_worth(session)

        self._populate_sidebar(account_rows, net_worth)

    def refresh_register(self) -> None:
        """Re-query the register for the selected account and date range."""
        start_date = self._date_value(self.date_from)
        end_date = self._date_value(self.date_to)

        self._expanded.clear()

        with self.session_factory() as session:
            account = None
            if self._selected_account_id is not None:
                account = get_account_by_id(session, self._selected_account_id)

            header_balance = (
                get_account_balance(session, account)
                if account is not None
                else get_net_worth(session)
            )

            if (
                start_date is not None
                and end_date is not None
                and start_date > end_date
            ):
                transactions: list[Transaction] = []
            else:
                transactions = get_transactions_in_range(
                    session, start_date, end_date, account
                )

            # Balance before the first visible row; 0 when the range starts
            # at the beginning of history, so the list itself is the anchor.
            anchor = 0
            if account is not None and start_date is not None:
                anchor = get_account_balance(
                    session, account, None, start_date - dt.timedelta(days=1)
                )

            row_balance = anchor if account is not None else None
            rows: list[RowDisplay] = []
            for transaction in transactions:
                if row_balance is not None:
                    row_balance += transaction.amount
                rows.append(self._row_display(transaction, row_balance))

        self._rows = rows
        self.register_table.setColumnHidden(COL_BALANCE, account is None)

        if account is not None:
            self.account_title.setText(account.name)
            self._set_caption("Today's Balance")
        else:
            self.account_title.setText("All Accounts")
            self._set_caption("Net Worth")
        self.balance_value.setText(format_money(header_balance))

        self._render()

    def _set_caption(self, text: str) -> None:
        self.balance_caption.setText(text)
        # Without this, a wide balance value squashes the caption and clips
        # its text (a QLabel in a layout shrinks below its size hint).
        self.balance_caption.setMinimumWidth(self.balance_caption.sizeHint().width())

    @staticmethod
    def _row_display(transaction: Transaction, balance: int | None) -> RowDisplay:
        payee = transaction.payee.name if transaction.payee is not None else ""
        notes = transaction.notes or ""

        other = transaction.transfer_other_side
        if other is not None:
            verb = "to" if transaction.amount < 0 else "from"
            category = f"Transfer {verb} {other.account.name}"
            is_split = False
            split_rows: tuple[SplitDisplay, ...] = ()
        else:
            splits = sorted(
                transaction.splits, key=lambda split: split.transaction_split_id
            )
            if len(splits) == 1:
                # add_transaction stores a single split for ordinary
                # transactions; Quicken shows the category inline, not a
                # Split row.
                single = splits[0].category
                category = single.name if single is not None else ""
                is_split = False
                split_rows = ()
            else:
                split_rows = tuple(
                    SplitDisplay(
                        category=split.category.name
                        if split.category is not None
                        else "—",
                        amount=split.amount,
                    )
                    for split in splits
                )
                category = ""
                is_split = bool(split_rows)

        return RowDisplay(
            transaction_id=transaction.transaction_id,
            date=transaction.date,
            payee=payee,
            category=category,
            is_split=is_split,
            splits=split_rows,
            amount=transaction.amount,
            notes=notes,
            balance=balance,
        )

    # ------------------------------------------------------------------
    # Sidebar
    # ------------------------------------------------------------------

    def _populate_sidebar(
        self,
        account_rows: list[tuple[uuid.UUID, str, int]],
        net_worth: int,
    ) -> None:
        self.account_list.blockSignals(True)
        self.account_list.clear()

        all_accounts_item, _ = self._account_item("All Accounts", None)
        self.account_list.addItem(all_accounts_item)

        for account_id, name, balance in account_rows:
            item, widget = self._account_item(name, balance)
            item.setData(Qt.ItemDataRole.UserRole, account_id)
            self.account_list.addItem(item)
            # The widget can only be installed once the item has a model
            # index; setItemWidget before addItem silently does nothing.
            if widget is not None:
                self.account_list.setItemWidget(item, widget)

        self.networth_value.setText(format_money(net_worth))

        target = self.account_list.item(0)
        for index in range(1, self.account_list.count()):
            candidate = self.account_list.item(index)
            if candidate.data(Qt.ItemDataRole.UserRole) == self._selected_account_id:
                target = candidate
                break

        self.account_list.blockSignals(False)
        target.setSelected(True)

    def _account_item(
        self, name: str, balance: int | None
    ) -> tuple[QListWidgetItem, QWidget | None]:
        # The view draws the item text (the account name) itself; the item
        # widget only adds the right-aligned balance.
        item = QListWidgetItem(name)
        if balance is None:
            return item, None

        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.addStretch()

        balance_label = QLabel(format_money(balance))
        balance_label.setObjectName("account_balance")
        if balance < 0:
            balance_label.setStyleSheet("color: #b03030;")
        layout.addWidget(balance_label)

        item.setSizeHint(widget.sizeHint())
        return item, widget

    # ------------------------------------------------------------------
    # Table rendering
    # ------------------------------------------------------------------

    def _render(self) -> None:
        """
        Rebuild the table from the cached rows.

        Applies the type filter and the current split expansion state without
        re-querying the database.
        """
        table = self.register_table
        table.setRowCount(0)

        # Stored oldest-first (query order, balance running forward);
        # displayed newest-first, Quicken-style.
        visible = [row for row in reversed(self._rows) if self._matches_type(row)]
        table_row = 0
        for row in visible:
            self._insert_transaction_row(row, table_row)
            table_row += 1
            if row.is_split and row.transaction_id in self._expanded:
                for split in row.splits:
                    self._insert_split_row(split, table_row)
                    table_row += 1

        count = len(visible)
        self.count_label.setText(f"{count} item{'s' if count != 1 else ''}")

    def _insert_transaction_row(self, row: RowDisplay, table_row: int) -> None:
        table = self.register_table
        table.insertRow(table_row)

        right = Qt.AlignmentFlag.AlignRight
        category = f"Split ({len(row.splits)})" if row.is_split else row.category

        cells = [
            self._item(format_date(row.date), data=row.transaction_id),
            self._item(row.payee),
            self._item(category),
            self._item(format_amount(row.amount), align=right),
            self._item(
                "" if row.balance is None else format_amount(row.balance),
                align=right,
            ),
            self._item(row.notes),
        ]
        for column, item in enumerate(cells):
            table.setItem(table_row, column, item)

    def _insert_split_row(self, split: SplitDisplay, table_row: int) -> None:
        table = self.register_table
        table.insertRow(table_row)

        for column in (COL_DATE, COL_PAYEE, COL_BALANCE, COL_NOTES):
            table.setItem(table_row, column, self._item("", background=SPLIT_ROW_COLOR))
        table.setItem(
            table_row,
            COL_CATEGORY,
            self._item(f"  {split.category}", background=SPLIT_ROW_COLOR),
        )
        table.setItem(
            table_row,
            COL_AMOUNT,
            self._item(
                format_amount(split.amount),
                align=Qt.AlignmentFlag.AlignRight,
                background=SPLIT_ROW_COLOR,
            ),
        )

    @staticmethod
    def _item(
        text: str,
        *,
        align: int | None = None,
        data: object | None = None,
        background: QColor | None = None,
    ) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        if align is not None:
            item.setTextAlignment(align)
        if data is not None:
            item.setData(Qt.ItemDataRole.UserRole, data)
        if background is not None:
            item.setBackground(background)
        return item

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    def _on_account_selection_changed(self) -> None:
        selected = self.account_list.selectedItems()
        self._selected_account_id = (
            selected[0].data(Qt.ItemDataRole.UserRole) if selected else None
        )
        self.refresh_register()

    @staticmethod
    def _date_value(edit: QDateEdit) -> dt.date | None:
        date = edit.date()
        if date == _ANY_DATE:
            return None
        return dt.date(date.year(), date.month(), date.day())

    def _on_date_changed(self) -> None:
        self.refresh_register()

    def _on_clear_dates(self) -> None:
        self.date_from.setDate(_ANY_DATE)
        self.date_to.setDate(_ANY_DATE)

    def _on_row_double_clicked(self, index: QModelIndex) -> None:
        table_item = self.register_table.item(index.row(), COL_DATE)
        transaction_id = (
            table_item.data(Qt.ItemDataRole.UserRole) if table_item else None
        )
        if not isinstance(transaction_id, uuid.UUID):
            return

        if transaction_id in self._expanded:
            self._expanded.discard(transaction_id)
        else:
            self._expanded.add(transaction_id)

        self._render()

    def _matches_type(self, row: RowDisplay) -> bool:
        mode = self.type_combo.currentIndex()
        if mode == TYPE_INCOME:
            return row.amount > 0
        if mode == TYPE_EXPENSE:
            return row.amount < 0
        return True

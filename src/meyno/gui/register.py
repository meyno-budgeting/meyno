"""
Quicken-style register window.

Built on top of the generated ``ui_register`` module (compiled from
``register.ui``), so the layout stays editable in Qt Designer:
``uv run pyside6-uic src/meyno/gui/register.ui -o src/meyno/gui/ui_register.py``.

The register table is model/view: a ``QTableView`` (declared in the .ui)
driven by ``RegisterModel``. The model owns the display state — type filter,
split expansion, cell formatting — while the window owns data access, the
sidebar/header chrome, and selection.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QAbstractTableModel,
    QDate,
    QModelIndex,
    QObject,
    Qt,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMainWindow,
    QTableView,
    QWidget,
)

from meyno.controller.account import get_account_by_id, get_all_accounts
from meyno.controller.report import get_account_balance, get_net_worth
from meyno.controller.transaction import get_transactions_in_range
from meyno.gui.formatting import format_amount, format_date, format_money
from meyno.gui.ui_register import Ui_MainWindow

if TYPE_CHECKING:
    from collections.abc import Callable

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

ROW_TRANSACTION = "transaction"
ROW_SPLIT = "split"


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


@dataclass(frozen=True)
class DisplayRow:
    """
    A single rendered table row.

    ``kind`` distinguishes transaction rows from split lines, which are
    non-selectable; ``transaction_id`` is None on split lines so they are
    inert for selection and expansion; ``cells`` holds pre-formatted text,
    one per column, in column order.
    """

    kind: str
    transaction_id: uuid.UUID | None
    cells: tuple[str, str, str, str, str, str]


class RegisterModel(QAbstractTableModel):
    """
    Display model for the register table.

    Takes raw rows (oldest-first, in balance-accumulation order) and exposes
    them newest-first with the type filter and split expansion applied and
    all cells formatted for display.
    """

    HEADERS = ("Date", "Payee", "Category", "Amount", "Balance", "Notes")

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._rows: list[RowDisplay] = []
        self._display: list[DisplayRow] = []
        self._type_mode = TYPE_ANY
        self._expanded: set[uuid.UUID] = set()

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------

    def set_rows(self, rows: list[RowDisplay]) -> None:
        """Replace the raw rows; expansion state resets with new data."""
        self.beginResetModel()
        self._rows = list(rows)
        self._expanded.clear()
        self._rebuild()
        self.endResetModel()

    def set_type_mode(self, mode: int) -> None:
        """Apply a type filter: TYPE_ANY, TYPE_INCOME, or TYPE_EXPENSE."""
        self._type_mode = mode
        self._rebuild_with_reset()

    def toggle_expansion(self, transaction_id: uuid.UUID) -> None:
        """Expand or collapse the split lines of a transaction."""
        if transaction_id in self._expanded:
            self._expanded.discard(transaction_id)
        else:
            self._expanded.add(transaction_id)
        self._rebuild_with_reset()

    # ------------------------------------------------------------------
    # QAbstractTableModel interface
    # ------------------------------------------------------------------

    def rowCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802
        if parent is not None and parent.isValid():
            return 0

        return len(self._display)

    def columnCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802
        if parent is not None and parent.isValid():
            return 0
        return len(self.HEADERS)

    def headerData(  # noqa: N802
        self,
        section: int,
        orientation: Qt.Orientation,
        role: Qt.ItemDataRole = Qt.ItemDataRole.DisplayRole,
    ) -> str | None:
        # PySide6's C++ dispatch always passes ``role``; honor it so only
        # DisplayRole yields a header string.
        if role != Qt.ItemDataRole.DisplayRole:
            return None

        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(
            self.HEADERS
        ):
            return self.HEADERS[section]

        return None

    def data(
        self,
        index: QModelIndex,
        role: Qt.ItemDataRole = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if not index.isValid() or not (
            0 <= index.row() < len(self._display)
            and 0 <= index.column() < len(self.HEADERS)
        ):
            return None
        row = self._display[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return row.cells[index.column()]
        if (
            role == Qt.ItemDataRole.TextAlignmentRole
            and index.column() in (COL_AMOUNT, COL_BALANCE)
            and row.cells[index.column()]
        ):
            return int(Qt.AlignmentFlag.AlignRight)

        if role == Qt.ItemDataRole.BackgroundRole and row.kind == ROW_SPLIT:
            return SPLIT_ROW_COLOR

        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        # Split lines are display-only: they cannot be selected, so the
        # selection always maps to a real transaction.
        if (
            index.isValid()
            and 0 <= index.row() < len(self._display)
            and self._display[index.row()].kind == ROW_SPLIT
        ):
            return Qt.ItemFlag.ItemIsEnabled

        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------

    def transaction_id_at(self, row: int) -> uuid.UUID | None:
        """The id of the transaction owning this row, None for split lines."""
        if 0 <= row < len(self._display):
            return self._display[row].transaction_id

        return None

    def transaction_count(self) -> int:
        """Number of visible transactions; split lines are not counted."""
        return sum(1 for row in self._display if row.kind == ROW_TRANSACTION)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _rebuild_with_reset(self) -> None:
        self.beginResetModel()
        self._rebuild()
        self.endResetModel()

    def _rebuild(self) -> None:
        # Rows are stored oldest-first (query order, balance running
        # forward); displayed newest-first, Quicken-style.
        display: list[DisplayRow] = []
        for row in reversed(self._rows):
            if not self._matches_type(row):
                continue
            display.append(self._parent_row(row))
            if row.is_split and row.transaction_id in self._expanded:
                for split in row.splits:
                    display.append(self._split_row(split))
        self._display = display

    def _matches_type(self, row: RowDisplay) -> bool:
        if self._type_mode == TYPE_INCOME:
            return row.amount > 0
        if self._type_mode == TYPE_EXPENSE:
            return row.amount < 0
        return True

    @staticmethod
    def _parent_row(row: RowDisplay) -> DisplayRow:
        category = f"Split ({len(row.splits)})" if row.is_split else row.category
        return DisplayRow(
            kind=ROW_TRANSACTION,
            transaction_id=row.transaction_id,
            cells=(
                format_date(row.date),
                row.payee,
                category,
                format_amount(row.amount),
                "" if row.balance is None else format_amount(row.balance),
                row.notes,
            ),
        )

    @staticmethod
    def _split_row(split: SplitDisplay) -> DisplayRow:
        # Indented category plus amount, matching Quicken's split lines.
        return DisplayRow(
            kind=ROW_SPLIT,
            transaction_id=None,
            cells=("", "", f"  {split.category}", format_amount(split.amount), "", ""),
        )


class RegisterWindow(Ui_MainWindow, QMainWindow):
    """Quicken-style register: account sidebar plus a transaction table."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        super().__init__()
        self.setupUi(self)

        self.session_factory = session_factory
        self._selected_account_id: uuid.UUID | None = None
        self._selected_transaction_id: uuid.UUID | None = None
        # True while a refresh drives the view; selection changes that happen
        # as a side effect of the model reset must not be mistaken for user
        # input (a reset fires selectionChanged, which would clobber the id
        # we are about to restore).
        self._refreshing = False

        self.register_model = RegisterModel(self)

        self._init_date_edits()
        self._init_view()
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

    def _init_view(self) -> None:
        view = self.register_table
        view.setModel(self.register_model)
        view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        view.setAlternatingRowColors(True)
        view.verticalHeader().setVisible(False)
        view.horizontalHeader().setStretchLastSection(True)
        for column, width in enumerate((90, 200, 200, 110, 110)):
            view.setColumnWidth(column, width)

    def _connect_signals(self) -> None:
        self.account_list.itemSelectionChanged.connect(
            self._on_account_selection_changed
        )
        self.date_from.dateChanged.connect(lambda _date: self._on_date_changed())
        self.date_to.dateChanged.connect(lambda _date: self._on_date_changed())
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        self.btn_clear_dates.clicked.connect(self._on_clear_dates)
        self.register_table.doubleClicked.connect(self._on_row_double_clicked)
        self.register_table.selectionModel().selectionChanged.connect(
            self._on_selection_changed
        )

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
        selected_id = self._selected_transaction_id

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

        if account is not None:
            self.account_title.setText(account.name)
            self._set_caption("Today's Balance")
        else:
            self.account_title.setText("All Accounts")
            self._set_caption("Net Worth")
        self.balance_value.setText(format_money(header_balance))

        self._refreshing = True
        try:
            self.register_model.set_rows(rows)
            self.register_table.setColumnHidden(COL_BALANCE, account is None)
            self._update_count()
            self._select_transaction(selected_id)
        finally:
            self._refreshing = False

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
    # Selection
    # ------------------------------------------------------------------

    def _on_selection_changed(self) -> None:
        if self._refreshing:
            return
        indexes = self.register_table.selectionModel().selectedRows()
        self._selected_transaction_id = (
            self.register_model.transaction_id_at(indexes[0].row()) if indexes else None
        )

    def _select_transaction(self, transaction_id: uuid.UUID | None) -> None:
        """Restore the selection on the row owning this transaction, if any."""
        selection = self.register_table.selectionModel()
        selection.clearSelection()
        if transaction_id is None:
            self._selected_transaction_id = None
            return
        model = self.register_model
        for row in range(model.rowCount()):
            if model.transaction_id_at(row) == transaction_id:
                # selectRow (not a raw selectionModel().select) applies the
                # view's SelectRows behavior: a single-index select would
                # highlight only the Date cell, and selectedRows() would not
                # see the row as selected.
                self.register_table.selectRow(row)
                self._selected_transaction_id = transaction_id
                return
        # The transaction is not visible (e.g. its account is no longer
        # selected): keep the tracked id in sync with the visible selection.
        self._selected_transaction_id = None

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

    def _on_type_changed(self, _index: int) -> None:
        self.register_model.set_type_mode(self.type_combo.currentIndex())
        self._update_count()

    def _on_row_double_clicked(self, index: QModelIndex) -> None:
        transaction_id = self.register_model.transaction_id_at(index.row())
        if transaction_id is None:
            return
        self.register_model.toggle_expansion(transaction_id)

    def _update_count(self) -> None:
        count = self.register_model.transaction_count()
        self.count_label.setText(f"{count} item{'s' if count != 1 else ''}")

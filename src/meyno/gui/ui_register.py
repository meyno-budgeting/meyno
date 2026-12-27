# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'register.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QComboBox, QDateEdit, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QListWidget,
    QListWidgetItem, QMainWindow, QPushButton, QSizePolicy,
    QSpacerItem, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget)

class Ui_MainWindow(object):
    def setupUi(self, main_window):
        if not main_window.objectName():
            main_window.setObjectName(u"main_window")
        main_window.resize(1100, 720)
        self.centralwidget = QWidget(main_window)
        self.centralwidget.setObjectName(u"centralwidget")
        self.main_layout = QHBoxLayout(self.centralwidget)
        self.main_layout.setObjectName(u"main_layout")
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.sidebar = QWidget(self.centralwidget)
        self.sidebar.setObjectName(u"sidebar")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.sidebar.sizePolicy().hasHeightForWidth())
        self.sidebar.setSizePolicy(sizePolicy)
        self.sidebar.setMinimumSize(QSize(230, 0))
        self.sidebar.setMaximumSize(QSize(230, 16777215))
        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setObjectName(u"sidebar_layout")
        self.sidebar_layout.setContentsMargins(0, 0, 0, 0)
        self.account_list = QListWidget(self.sidebar)
        self.account_list.setObjectName(u"account_list")

        self.sidebar_layout.addWidget(self.account_list)

        self.networth_frame = QFrame(self.sidebar)
        self.networth_frame.setObjectName(u"networth_frame")
        self.networth_frame.setStyleSheet(u"QFrame#networth_frame {\n"
"    border-top: 1px solid #c8c8c8;\n"
"}\n"
"")
        self.networth_layout = QHBoxLayout(self.networth_frame)
        self.networth_layout.setObjectName(u"networth_layout")
        self.networth_caption = QLabel(self.networth_frame)
        self.networth_caption.setObjectName(u"networth_caption")
        self.networth_caption.setStyleSheet(u"color: #555555;\n"
"")

        self.networth_layout.addWidget(self.networth_caption)

        self.networth_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.networth_layout.addItem(self.networth_spacer)

        self.networth_value = QLabel(self.networth_frame)
        self.networth_value.setObjectName(u"networth_value")
        self.networth_value.setStyleSheet(u"font-weight: 600;\n"
"")

        self.networth_layout.addWidget(self.networth_value)


        self.sidebar_layout.addWidget(self.networth_frame)


        self.main_layout.addWidget(self.sidebar)

        self.register_panel = QWidget(self.centralwidget)
        self.register_panel.setObjectName(u"register_panel")
        self.register_layout = QVBoxLayout(self.register_panel)
        self.register_layout.setObjectName(u"register_layout")
        self.register_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout = QHBoxLayout()
        self.header_layout.setObjectName(u"header_layout")
        self.account_title = QLabel(self.register_panel)
        self.account_title.setObjectName(u"account_title")
        self.account_title.setStyleSheet(u"font-size: 20pt;\n"
"font-weight: 600;\n"
"")

        self.header_layout.addWidget(self.account_title)

        self.header_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.header_layout.addItem(self.header_spacer)

        self.balance_caption = QLabel(self.register_panel)
        self.balance_caption.setObjectName(u"balance_caption")
        self.balance_caption.setStyleSheet(u"color: #555555;\n"
"")

        self.header_layout.addWidget(self.balance_caption)

        self.balance_value = QLabel(self.register_panel)
        self.balance_value.setObjectName(u"balance_value")
        self.balance_value.setStyleSheet(u"font-size: 18pt;\n"
"font-weight: 600;\n"
"")

        self.header_layout.addWidget(self.balance_value)


        self.register_layout.addLayout(self.header_layout)

        self.filter_layout = QHBoxLayout()
        self.filter_layout.setObjectName(u"filter_layout")
        self.from_caption = QLabel(self.register_panel)
        self.from_caption.setObjectName(u"from_caption")

        self.filter_layout.addWidget(self.from_caption)

        self.date_from = QDateEdit(self.register_panel)
        self.date_from.setObjectName(u"date_from")
        self.date_from.setMinimumDate(QDate(1900, 1, 1))
        self.date_from.setCalendarPopup(True)

        self.filter_layout.addWidget(self.date_from)

        self.to_caption = QLabel(self.register_panel)
        self.to_caption.setObjectName(u"to_caption")

        self.filter_layout.addWidget(self.to_caption)

        self.date_to = QDateEdit(self.register_panel)
        self.date_to.setObjectName(u"date_to")
        self.date_to.setMinimumDate(QDate(1900, 1, 1))
        self.date_to.setCalendarPopup(True)

        self.filter_layout.addWidget(self.date_to)

        self.btn_clear_dates = QPushButton(self.register_panel)
        self.btn_clear_dates.setObjectName(u"btn_clear_dates")

        self.filter_layout.addWidget(self.btn_clear_dates)

        self.type_combo = QComboBox(self.register_panel)
        self.type_combo.addItem("")
        self.type_combo.addItem("")
        self.type_combo.addItem("")
        self.type_combo.setObjectName(u"type_combo")

        self.filter_layout.addWidget(self.type_combo)

        self.filter_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.filter_layout.addItem(self.filter_spacer)

        self.count_label = QLabel(self.register_panel)
        self.count_label.setObjectName(u"count_label")
        self.count_label.setStyleSheet(u"color: #555555;\n"
"")

        self.filter_layout.addWidget(self.count_label)


        self.register_layout.addLayout(self.filter_layout)

        self.register_table = QTableWidget(self.register_panel)
        self.register_table.setObjectName(u"register_table")

        self.register_layout.addWidget(self.register_table)

        self.button_layout = QHBoxLayout()
        self.button_layout.setObjectName(u"button_layout")
        self.btn_new = QPushButton(self.register_panel)
        self.btn_new.setObjectName(u"btn_new")

        self.button_layout.addWidget(self.btn_new)

        self.btn_edit = QPushButton(self.register_panel)
        self.btn_edit.setObjectName(u"btn_edit")

        self.button_layout.addWidget(self.btn_edit)

        self.btn_delete = QPushButton(self.register_panel)
        self.btn_delete.setObjectName(u"btn_delete")

        self.button_layout.addWidget(self.btn_delete)

        self.button_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.button_layout.addItem(self.button_spacer)


        self.register_layout.addLayout(self.button_layout)


        self.main_layout.addWidget(self.register_panel)

        main_window.setCentralWidget(self.centralwidget)

        self.retranslateUi(main_window)

        QMetaObject.connectSlotsByName(main_window)
    # setupUi

    def retranslateUi(self, main_window):
        main_window.setWindowTitle(QCoreApplication.translate("MainWindow", u"Register", None))
        self.networth_caption.setText(QCoreApplication.translate("MainWindow", u"Net Worth", None))
        self.networth_value.setText("")
        self.account_title.setText(QCoreApplication.translate("MainWindow", u"All Accounts", None))
        self.balance_caption.setText(QCoreApplication.translate("MainWindow", u"Net Worth", None))
        self.balance_value.setText("")
        self.from_caption.setText(QCoreApplication.translate("MainWindow", u"From", None))
        self.date_from.setSpecialValueText(QCoreApplication.translate("MainWindow", u"Any", None))
        self.to_caption.setText(QCoreApplication.translate("MainWindow", u"To", None))
        self.date_to.setSpecialValueText(QCoreApplication.translate("MainWindow", u"Any", None))
        self.btn_clear_dates.setText(QCoreApplication.translate("MainWindow", u"Clear", None))
        self.type_combo.setItemText(0, QCoreApplication.translate("MainWindow", u"Any Type", None))
        self.type_combo.setItemText(1, QCoreApplication.translate("MainWindow", u"Income", None))
        self.type_combo.setItemText(2, QCoreApplication.translate("MainWindow", u"Expense", None))

        self.count_label.setText(QCoreApplication.translate("MainWindow", u"0 items", None))
        self.btn_new.setText(QCoreApplication.translate("MainWindow", u"New", None))
        self.btn_edit.setText(QCoreApplication.translate("MainWindow", u"Edit", None))
        self.btn_delete.setText(QCoreApplication.translate("MainWindow", u"Delete", None))
    # retranslateUi


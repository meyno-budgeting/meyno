"""
Entry point for the meyno GUI.

Run with ``uv run meyno`` (console script) or ``uv run python -m meyno.gui.app``.
"""

from PySide6.QtWidgets import QApplication

from meyno.database.connection import SessionLocal
from meyno.gui.register import RegisterWindow


def main() -> None:
    app = QApplication([])
    window = RegisterWindow(session_factory=SessionLocal)
    window.show()
    app.exec()


if __name__ == "__main__":
    main()

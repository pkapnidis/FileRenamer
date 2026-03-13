"""Entry point for FileRenamer."""

import sys

from PyQt6.QtWidgets import QApplication

from src.ui.main_window import MainWindow


def main() -> None:
    """Launch the FileRenamer application."""
    app = QApplication(sys.argv)
    app.setApplicationName("FileRenamer")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

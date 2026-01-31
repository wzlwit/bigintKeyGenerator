"""Application initialization and configuration."""

import sys

from PyQt6.QtWidgets import QApplication

from .ui.main_window import MainWindow


def create_app() -> tuple[QApplication, MainWindow]:
    """Create and configure the application."""
    app = QApplication(sys.argv)
    app.setApplicationName("Surrogate Key Generator")
    app.setApplicationVersion("1.0.0")

    window = MainWindow()
    return app, window


def run():
    """Run the application."""
    app, window = create_app()
    window.show()
    sys.exit(app.exec())

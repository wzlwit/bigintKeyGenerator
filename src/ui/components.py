"""Shared UI components for the application."""

import os
import time
import subprocess

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QLineEdit, QFileDialog, QComboBox, QCompleter
)
from PyQt6.QtCore import pyqtSignal, Qt, QTimer


class StatusProgressWidget(QWidget):
    """Combined status label and progress bar widget with time tracking."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._start_time = None
        self._current_message = "Ready"
        self._setup_ui()

        # Timer for updating elapsed time
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_time_display)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(14)
        layout.addWidget(self.progress_bar, stretch=1)

        # Status label with time
        self.status_label = QLabel("Ready")
        self.status_label.setMinimumWidth(150)
        layout.addWidget(self.status_label)

        # Make the whole widget compact
        self.setFixedHeight(20)

    def _format_time(self, seconds: float) -> str:
        """Format seconds into a readable string."""
        if seconds < 60:
            return f"{seconds:.1f}s"
        else:
            mins = int(seconds // 60)
            secs = seconds % 60
            return f"{mins}m {secs:.1f}s"

    def _update_time_display(self):
        """Update the status label with elapsed time."""
        if self._start_time:
            elapsed = time.time() - self._start_time
            self.status_label.setText(f"{self._current_message} [{self._format_time(elapsed)}]")

    def set_status(self, message: str):
        """Update the status message."""
        self._current_message = message
        if self._start_time:
            elapsed = time.time() - self._start_time
            self.status_label.setText(f"{message} [{self._format_time(elapsed)}]")
        else:
            self.status_label.setText(message)

    def set_progress(self, value: int):
        """Update the progress bar value (0-100)."""
        self.progress_bar.setValue(value)

    def update(self, percent: int, message: str):
        """Update both progress and status."""
        self.set_progress(percent)
        self.set_status(message)
        # Stop timer when complete
        if percent >= 100:
            self._timer.stop()

    def reset(self):
        """Reset and start timing."""
        self._start_time = time.time()
        self._current_message = "Starting..."
        self.status_label.setText("Starting... [0.0s]")
        self.progress_bar.setValue(0)
        self._timer.start(100)  # Update every 100ms

    def stop(self):
        """Stop timing and show final time."""
        self._timer.stop()
        if self._start_time:
            elapsed = time.time() - self._start_time
            self.status_label.setText(f"Done [{self._format_time(elapsed)}]")
        self._start_time = None


class FolderSelector(QWidget):
    """Widget for selecting a folder with browse button."""

    folder_changed = pyqtSignal(str)  # Emitted when folder path changes

    def __init__(self, label_text: str = "", parent=None):
        super().__init__(parent)
        self.label_text = label_text
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Label (only if text provided)
        if self.label_text:
            self.label = QLabel(self.label_text)
            self.label.setFixedWidth(100)
            layout.addWidget(self.label)

        # Path text field
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Select a folder...")
        self.path_edit.textChanged.connect(self._on_text_changed)
        # Select all text on focus
        self.path_edit.installEventFilter(self)
        layout.addWidget(self.path_edit)

        # Browse button
        self.browse_btn = QPushButton("...")
        self.browse_btn.setFixedWidth(30)
        self.browse_btn.clicked.connect(self._browse)
        layout.addWidget(self.browse_btn)

        # Open folder button
        self.open_btn = QPushButton("Open")
        self.open_btn.setFixedWidth(50)
        self.open_btn.clicked.connect(self._open_folder)
        layout.addWidget(self.open_btn)

    def _browse(self):
        """Open folder selection dialog."""
        folder = QFileDialog.getExistingDirectory(
            self,
            f"Select {self.label_text}",
            self.path_edit.text()
        )
        if folder:
            self.path_edit.setText(folder)

    def _open_folder(self):
        """Open the folder in file explorer."""
        path = self.path_edit.text()
        if path and os.path.isdir(path):
            subprocess.Popen(['explorer', path])

    def _on_text_changed(self, text: str):
        """Handle text changes."""
        self.folder_changed.emit(text)

    def get_path(self) -> str:
        """Get the current folder path."""
        return self.path_edit.text()

    def set_path(self, path: str):
        """Set the folder path."""
        self.path_edit.setText(path)

    def eventFilter(self, obj, event):
        """Select all text when path edit receives focus."""
        if obj == self.path_edit:
            if event.type() == event.Type.FocusIn:
                self._select_on_focus = True
            elif event.type() == event.Type.MouseButtonRelease and getattr(self, '_select_on_focus', False):
                self._select_on_focus = False
                QTimer.singleShot(0, self.path_edit.selectAll)
        return super().eventFilter(obj, event)


class SearchableComboBox(QComboBox):
    """ComboBox with search/filter support."""

    popupAboutToShow = pyqtSignal()  # Emitted when dropdown is about to open

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)

        # Setup completer for filtering
        self.completer_obj = QCompleter(self)
        self.completer_obj.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer_obj.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer_obj.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.setCompleter(self.completer_obj)

        # Track focus state to select all on first click/focus
        self._had_focus = False

    def showPopup(self):
        """Emit signal before showing popup to allow refresh."""
        self.popupAboutToShow.emit()
        super().showPopup()

    def focusInEvent(self, event):
        """Mark that we just received focus."""
        # Don't reset if focus is returning from popup (completer)
        if event.reason() != Qt.FocusReason.PopupFocusReason:
            self._had_focus = False
            super().focusInEvent(event)
            # For Tab key navigation, select all after short delay
            QTimer.singleShot(10, self._select_all_if_focused)
        else:
            super().focusInEvent(event)

    def mouseReleaseEvent(self, event):
        """Select all text after mouse click."""
        super().mouseReleaseEvent(event)
        if not self._had_focus:
            self._had_focus = True
            self.lineEdit().selectAll()

    def _select_all_if_focused(self):
        """Select all if we have focus (for Tab navigation)."""
        if self.hasFocus() and not self._had_focus:
            self._had_focus = True
            self.lineEdit().selectAll()

    def addItems(self, items):
        """Override to update completer model."""
        super().addItems(items)
        self.completer_obj.setModel(self.model())

    def clear(self):
        """Override to clear completer."""
        super().clear()
        self.completer_obj.setModel(self.model())

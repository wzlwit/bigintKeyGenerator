"""Generate Tab UI for creating surrogate key files."""

import os

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox, QGroupBox, QFormLayout
)
from PyQt6.QtCore import pyqtSignal, QSettings

from ..core.file_scanner import scan_csv_files, get_csv_columns
from ..core.key_generator import get_key_file_path
from ..workers.task_workers import GenerateKeyWorker
from .components import SearchableComboBox


class GenerateTab(QWidget):
    """Tab for generating surrogate key files."""

    running_changed = pyqtSignal(bool)  # Emitted when operation starts/stops
    key_file_changed = pyqtSignal(str)  # Emitted when target key file path changes

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = QSettings("SurrogateKeyGenerator", "v1")
        self.source_folder = ""
        self.output_folder = ""
        self.worker = None
        self.status_widget = None
        self._pending_file = None
        self._pending_column = None
        self._setup_ui()

    def set_status_widget(self, widget):
        """Set the shared status widget."""
        self.status_widget = widget

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        # Data file selection
        file_group = QGroupBox("Data File")
        file_layout = QFormLayout(file_group)
        file_layout.setContentsMargins(5, 2, 5, 2)
        file_layout.setVerticalSpacing(2)

        self.file_combo = SearchableComboBox()
        self.file_combo.setPlaceholderText("Select a data file...")
        self.file_combo.currentTextChanged.connect(self._on_file_changed)
        self.file_combo.popupAboutToShow.connect(self._refresh_file_list)
        file_layout.addRow("File:", self.file_combo)

        self.column_combo = SearchableComboBox()
        self.column_combo.setPlaceholderText("Select ID column...")
        self.column_combo.currentTextChanged.connect(self._on_column_changed)
        file_layout.addRow("ID Column:", self.column_combo)

        layout.addWidget(file_group)

        # Target preview
        target_group = QGroupBox("Target Key File")
        target_layout = QFormLayout(target_group)
        target_layout.setContentsMargins(5, 2, 5, 2)
        target_layout.setVerticalSpacing(2)

        self.target_preview = QLineEdit()
        self.target_preview.setReadOnly(True)
        self.target_preview.setPlaceholderText("Target path will appear here...")
        target_layout.addRow("Path:", self.target_preview)

        self.exists_label = QLabel("")
        target_layout.addRow("Status:", self.exists_label)

        layout.addWidget(target_group)

        # Generate button
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.generate_btn = QPushButton("Generate Key File")
        self.generate_btn.clicked.connect(self._generate)
        self.generate_btn.setEnabled(False)
        btn_layout.addWidget(self.generate_btn)
        layout.addLayout(btn_layout)

    def set_source_folder(self, folder: str):
        """Set the source folder and refresh file list."""
        self.source_folder = folder
        # Load saved selections for restoration after refresh
        self._pending_file = self.settings.value("generate_file", "")
        self._pending_column = self.settings.value("generate_column", "")
        self._refresh_files()

    def set_output_folder(self, folder: str):
        """Set the output folder and update preview."""
        self.output_folder = folder
        self._update_preview()

    def _refresh_files(self):
        """Refresh the list of CSV files from source folder."""
        # Block signals while refreshing to prevent unwanted updates
        self.file_combo.blockSignals(True)
        self.column_combo.blockSignals(True)

        self.file_combo.clear()
        self.column_combo.clear()
        self.target_preview.clear()
        self.exists_label.clear()

        if not self.source_folder or not os.path.isdir(self.source_folder):
            self.file_combo.blockSignals(False)
            self.column_combo.blockSignals(False)
            self._update_preview()
            return

        files = scan_csv_files(self.source_folder)
        self.file_combo.addItems(files)

        # Restore saved file selection
        if self._pending_file and self._pending_file in files:
            self.file_combo.setCurrentText(self._pending_file)
            # Load columns for the restored file
            full_path = os.path.join(self.source_folder, self._pending_file)
            columns = get_csv_columns(full_path)
            self.column_combo.addItems(columns)
            # Restore column selection
            if self._pending_column and self._pending_column in columns:
                self.column_combo.setCurrentText(self._pending_column)
                self._pending_column = None

        self.file_combo.blockSignals(False)
        self.column_combo.blockSignals(False)
        self._update_preview()

    def _refresh_file_list(self):
        """Refresh only the file list, preserving current selection."""
        if not self.source_folder or not os.path.isdir(self.source_folder):
            return

        current_file = self.file_combo.currentText()
        files = scan_csv_files(self.source_folder)

        self.file_combo.blockSignals(True)
        self.file_combo.clear()
        self.file_combo.addItems(files)

        # Restore selection if still exists
        if current_file and current_file in files:
            self.file_combo.setCurrentText(current_file)

        self.file_combo.blockSignals(False)

    def _on_file_changed(self, filename: str):
        """Handle source file selection change."""
        # Block column_combo signals while updating to prevent recursive calls
        self.column_combo.blockSignals(True)
        self.column_combo.clear()

        if not filename or not self.source_folder:
            self.column_combo.blockSignals(False)
            self._update_preview()
            return

        # Save selection
        self.settings.setValue("generate_file", filename)

        full_path = os.path.join(self.source_folder, filename)
        columns = get_csv_columns(full_path)
        self.column_combo.addItems(columns)

        # Restore saved column selection
        if self._pending_column and self._pending_column in columns:
            self.column_combo.setCurrentText(self._pending_column)
            self._pending_column = None  # Only restore once

        self.column_combo.blockSignals(False)
        self._update_preview()

    def _on_column_changed(self, column: str):
        """Handle column selection change."""
        if column:
            self.settings.setValue("generate_column", column)
        self._update_preview()

    def _update_preview(self):
        """Update the target file path preview."""
        source_file = self.file_combo.currentText()
        column = self.column_combo.currentText()

        # Clear if no file, no column, or no output folder
        if not source_file or not column or not self.output_folder:
            self.target_preview.clear()
            self.exists_label.clear()
            self.generate_btn.setEnabled(False)
            self.key_file_changed.emit("")
            return

        target_path = get_key_file_path(source_file, self.source_folder, self.output_folder)
        self.target_preview.setText(target_path)

        # Check if file exists
        if os.path.exists(target_path):
            self.exists_label.setText("Key file EXISTS")
            self.exists_label.setStyleSheet("color: orange;")
        else:
            self.exists_label.setText("Key file does not exist")
            self.exists_label.setStyleSheet("color: green;")

        # Enable generate button
        self.generate_btn.setEnabled(True)

        # Notify Apply tab about the key file path
        self.key_file_changed.emit(target_path)

    def _generate(self):
        """Start key file generation."""
        source_file = self.file_combo.currentText()
        column = self.column_combo.currentText()
        target_path = self.target_preview.text()

        if not all([source_file, column, target_path]):
            return

        # Check if file exists and confirm overwrite
        if os.path.exists(target_path):
            reply = QMessageBox.question(
                self,
                "File Exists",
                f"Key file already exists:\n{target_path}\n\nOverwrite?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Disable button during operation
        self.generate_btn.setEnabled(False)
        if self.status_widget:
            self.status_widget.reset()
        self.running_changed.emit(True)

        # Start worker
        source_path = os.path.join(self.source_folder, source_file)
        self.worker = GenerateKeyWorker(source_path, column, target_path)
        if self.status_widget:
            self.worker.progress.connect(self.status_widget.update)
        self.worker.finished.connect(self._on_generate_finished)
        self.worker.error.connect(self._on_generate_error)
        self.worker.start()

    def _on_generate_finished(self, result: dict):
        """Handle generation completion."""
        self.generate_btn.setEnabled(True)
        self.running_changed.emit(False)

        if result.get('success'):
            QMessageBox.information(
                self,
                "Success",
                f"Key file generated successfully!\n\n"
                f"Total IDs: {result['total_ids']}\n"
                f"ID Column: {result['id_column']}\n"
                f"BigInt Column: {result['bigint_column']}\n"
                f"File: {result['key_file']}"
            )
            self._update_preview()  # Update exists status
        else:
            QMessageBox.critical(
                self,
                "Error",
                f"Failed to generate key file:\n{result.get('error', 'Unknown error')}"
            )

    def _on_generate_error(self, error: str):
        """Handle generation error."""
        self.generate_btn.setEnabled(True)
        self.running_changed.emit(False)
        if self.status_widget:
            self.status_widget.set_status(f"Error: {error}")
        QMessageBox.critical(self, "Error", f"An error occurred:\n{error}")

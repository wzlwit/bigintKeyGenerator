"""Apply Tab UI for verifying, replacing, and merging surrogate keys."""

import os

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QMessageBox, QGroupBox, QFormLayout, QLineEdit
)
from PyQt6.QtCore import pyqtSignal, QSettings, Qt

from ..core.file_scanner import scan_csv_files, get_csv_columns
from ..core.key_applier import get_replaced_file_path, get_trimmed_file_path
from ..workers.task_workers import VerifyWorker, ReplaceWorker, MergeWorker, TrimWorker
from .components import SearchableComboBox


class ApplyTab(QWidget):
    """Tab for applying/merging surrogate keys."""

    running_changed = pyqtSignal(bool)  # Emitted when operation starts/stops

    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings = QSettings("SurrogateKeyGenerator", "v1")
        self.source_folder = ""
        self.output_folder = ""
        self.worker = None
        self.verified = False
        self.verify_result = None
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
        file_group = QGroupBox("Data File to Process")
        file_layout = QFormLayout(file_group)
        file_layout.setContentsMargins(5, 2, 5, 2)
        file_layout.setVerticalSpacing(2)

        self.file_combo = SearchableComboBox()
        self.file_combo.setPlaceholderText("Select a data file...")
        self.file_combo.currentTextChanged.connect(self._on_selection_changed)
        self.file_combo.popupAboutToShow.connect(self._refresh_file_list)
        file_layout.addRow("File:", self.file_combo)

        self.column_combo = SearchableComboBox()
        self.column_combo.setPlaceholderText("Select column...")
        self.column_combo.currentTextChanged.connect(self._on_selection_changed)
        file_layout.addRow("Column:", self.column_combo)

        # Target path preview for replaced file
        self.target_path_edit = QLineEdit()
        self.target_path_edit.setReadOnly(True)
        self.target_path_edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # No keyboard/mouse interaction
        self.target_path_edit.setPlaceholderText("Target path will appear here...")
        file_layout.addRow("Target:", self.target_path_edit)

        # Target file status
        self.target_status_label = QLabel("")
        file_layout.addRow("", self.target_status_label)

        # Trim path preview
        self.trim_path_edit = QLineEdit()
        self.trim_path_edit.setReadOnly(True)
        self.trim_path_edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.trim_path_edit.setPlaceholderText("Trim path will appear here...")
        self.trim_path_edit.setEnabled(False)
        file_layout.addRow("Trim:", self.trim_path_edit)

        layout.addWidget(file_group)

        # Internal storage for key file path
        self._key_file_path = ""

        # Action buttons - all in one row
        action_group = QGroupBox("Actions")
        action_layout = QVBoxLayout(action_group)
        action_layout.setContentsMargins(5, 2, 5, 2)
        action_layout.setSpacing(2)

        buttons_layout = QHBoxLayout()

        self.verify_btn = QPushButton("Verify")
        self.verify_btn.clicked.connect(self._verify)
        self.verify_btn.setEnabled(False)
        buttons_layout.addWidget(self.verify_btn)

        self.merge_btn = QPushButton("Merge")
        self.merge_btn.clicked.connect(self._merge)
        self.merge_btn.setEnabled(False)
        buttons_layout.addWidget(self.merge_btn)

        self.trim_btn = QPushButton("Trim")
        self.trim_btn.clicked.connect(self._trim)
        self.trim_btn.setEnabled(False)
        buttons_layout.addWidget(self.trim_btn)

        self.replace_btn = QPushButton("Replace")
        self.replace_btn.clicked.connect(self._replace)
        self.replace_btn.setEnabled(False)
        buttons_layout.addWidget(self.replace_btn)

        buttons_layout.addStretch()
        action_layout.addLayout(buttons_layout)

        # Match results display
        self.match_label = QLabel("")
        action_layout.addWidget(self.match_label)

        layout.addWidget(action_group)

    def set_source_folder(self, folder: str):
        """Set the source folder and refresh file list."""
        self.source_folder = folder
        # Load saved selections for restoration after refresh
        self._pending_file = self.settings.value("apply_file", "")
        self._pending_column = self.settings.value("apply_column", "")
        self._refresh_files()
        self._invalidate_verification()

    def set_output_folder(self, folder: str):
        """Set the output folder and update preview."""
        self.output_folder = folder
        self._update_target_path()
        self._update_key_file_preview()
        self._invalidate_verification()

    def _update_target_path(self):
        """Update the target path display based on current selections."""
        filename = self.file_combo.currentText()
        column = self.column_combo.currentText()
        if filename and column and self.source_folder and self.output_folder:
            target_path = get_replaced_file_path(filename, self.source_folder, self.output_folder)
            self.target_path_edit.setText(target_path)
            self.target_path_edit.setToolTip(target_path)
            self.target_path_edit.end(False)
        else:
            self.target_path_edit.clear()
            self.target_path_edit.setToolTip("")

    def set_key_file_path(self, path: str):
        """Set the key file path (received from Generate tab)."""
        self._key_file_path = path
        self._update_key_file_preview()
        self._invalidate_verification()

    def _refresh_files(self):
        """Refresh the list of CSV files from source folder."""
        # Block signals while refreshing to prevent unwanted updates
        self.file_combo.blockSignals(True)
        self.column_combo.blockSignals(True)

        self.file_combo.clear()
        self.column_combo.clear()
        self.target_path_edit.clear()
        self.target_path_edit.setToolTip("")
        self.target_status_label.clear()

        if not self.source_folder or not os.path.isdir(self.source_folder):
            self.file_combo.blockSignals(False)
            self.column_combo.blockSignals(False)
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
        self._update_target_path()
        self._update_key_file_preview()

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

    def _on_selection_changed(self):
        """Handle source file or column selection change."""
        sender = self.sender()

        if sender == self.file_combo:
            # File changed - reload columns
            # Block column_combo signals while updating to prevent recursive calls
            self.column_combo.blockSignals(True)
            self.column_combo.clear()
            filename = self.file_combo.currentText()

            if filename and self.source_folder:
                # Save file selection
                self.settings.setValue("apply_file", filename)

                full_path = os.path.join(self.source_folder, filename)
                columns = get_csv_columns(full_path)
                self.column_combo.addItems(columns)

                # Restore saved column selection
                if self._pending_column and self._pending_column in columns:
                    self.column_combo.setCurrentText(self._pending_column)
                    self._pending_column = None  # Only restore once

            self.column_combo.blockSignals(False)
            self._update_target_path()

        elif sender == self.column_combo:
            # Save column selection
            column = self.column_combo.currentText()
            if column:
                self.settings.setValue("apply_column", column)
            self._update_target_path()

        self._update_key_file_preview()
        self._invalidate_verification()

    def _update_key_file_preview(self):
        """Update the target file status and verify button state."""
        column = self.column_combo.currentText()
        target_path = self.target_path_edit.text()

        # Update target file status
        if target_path and os.path.exists(target_path):
            self.target_status_label.setText("Target: EXISTS (will overwrite)")
            self.target_status_label.setStyleSheet("color: orange;")
        elif target_path:
            self.target_status_label.setText("Target: does not exist")
            self.target_status_label.setStyleSheet("color: green;")
        else:
            self.target_status_label.clear()

        # Enable verify button if key file exists and column selected
        can_verify = column and self._key_file_path and os.path.exists(self._key_file_path)
        self.verify_btn.setEnabled(bool(can_verify))

    def _invalidate_verification(self):
        """Invalidate the current verification state."""
        self.verified = False
        self.verify_result = None
        self.replace_btn.setEnabled(False)
        self.merge_btn.setEnabled(False)
        self.trim_btn.setEnabled(False)
        self.trim_path_edit.setEnabled(False)
        self.trim_path_edit.clear()
        self.trim_path_edit.setToolTip("")
        self.match_label.clear()

    def _update_action_buttons(self):
        """Update Replace/Merge/Trim button states based on verification result."""
        if self.verified and self.verify_result:
            match_count = self.verify_result['match_count']
            unmatched_count = self.verify_result['unmatched_count']
            self.replace_btn.setEnabled(match_count > 0 and unmatched_count == 0)
            self.merge_btn.setEnabled(unmatched_count > 0 or match_count == 0)
            # Enable Trim if there are unmatched records
            has_unmatched = unmatched_count > 0
            self.trim_btn.setEnabled(has_unmatched)
            self.trim_path_edit.setEnabled(has_unmatched)
            if has_unmatched:
                self._update_trim_path()
            else:
                self.trim_path_edit.clear()
                self.trim_path_edit.setToolTip("")

    def _verify(self):
        """Start verification."""
        source_file = self.file_combo.currentText()
        column = self.column_combo.currentText()
        key_file = self._key_file_path

        if not all([source_file, column, key_file]):
            return

        # Disable buttons during operation
        self.verify_btn.setEnabled(False)
        if self.status_widget:
            self.status_widget.reset()
        self.running_changed.emit(True)

        # Start worker
        source_path = os.path.join(self.source_folder, source_file)
        self.worker = VerifyWorker(source_path, column, key_file)
        if self.status_widget:
            self.worker.progress.connect(self.status_widget.update)
        self.worker.finished.connect(self._on_verify_finished)
        self.worker.error.connect(self._on_verify_error)
        self.worker.start()

    def _on_verify_finished(self, result: dict):
        """Handle verification completion."""
        self.verify_btn.setEnabled(True)
        self.running_changed.emit(False)

        if result.get('success'):
            self.verified = True
            self.verify_result = result

            match_count = result['match_count']
            unmatched_count = result['unmatched_count']
            total = result['total_values']

            # Update match display
            self.match_label.setText(
                f"Matches: {match_count} / {total}  |  Unmatched: {unmatched_count}"
            )

            # Update button states based on results
            self._update_action_buttons()

            # Show summary dialog
            summary = (
                f"Verification Results:\n\n"
                f"Total unique values: {total}\n"
                f"Matched: {match_count}\n"
                f"Unmatched: {unmatched_count}"
            )

            if unmatched_count > 0 and result.get('unmatched_samples'):
                summary += f"\n\nUnmatched samples:\n" + "\n".join(
                    f"  - {s}" for s in result['unmatched_samples']
                )

            QMessageBox.information(self, "Verification Results", summary)
        else:
            self._invalidate_verification()
            QMessageBox.critical(
                self,
                "Error",
                f"Verification failed:\n{result.get('error', 'Unknown error')}"
            )

    def _on_verify_error(self, error: str):
        """Handle verification error."""
        self.verify_btn.setEnabled(True)
        self.running_changed.emit(False)
        self._invalidate_verification()
        if self.status_widget:
            self.status_widget.set_status(f"Error: {error}")
        QMessageBox.critical(self, "Error", f"An error occurred:\n{error}")

    def _replace(self):
        """Start replace operation."""
        if not self.verified or not self.verify_result:
            return

        source_file = self.file_combo.currentText()
        column = self.column_combo.currentText()
        key_file = self._key_file_path

        # Compute target path
        target_path = get_replaced_file_path(source_file, self.source_folder, self.output_folder)

        # Check if output file exists
        if os.path.exists(target_path):
            reply = QMessageBox.question(
                self,
                "File Exists",
                f"Output file already exists:\n{target_path}\n\nOverwrite?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Disable buttons during operation
        self.replace_btn.setEnabled(False)
        self.merge_btn.setEnabled(False)
        if self.status_widget:
            self.status_widget.reset()
        self.running_changed.emit(True)

        # Start worker
        source_path = os.path.join(self.source_folder, source_file)
        self.worker = ReplaceWorker(source_path, column, key_file, target_path)
        if self.status_widget:
            self.worker.progress.connect(self.status_widget.update)
        self.worker.finished.connect(self._on_replace_finished)
        self.worker.error.connect(self._on_replace_error)
        self.worker.start()

    def _on_replace_finished(self, result: dict):
        """Handle replace completion."""
        self.running_changed.emit(False)
        self._update_action_buttons()

        if result.get('success'):
            QMessageBox.information(
                self,
                "Success",
                f"Column replaced successfully!\n\n"
                f"Rows processed: {result['rows_replaced']}\n"
                f"Output file: {result['output_file']}"
            )
        else:
            error_msg = result.get('error', 'Unknown error')
            if result.get('unmatched_samples'):
                error_msg += f"\n\nUnmatched samples:\n" + "\n".join(
                    f"  - {s}" for s in result['unmatched_samples']
                )
            QMessageBox.warning(self, "Replace Aborted", error_msg)

    def _on_replace_error(self, error: str):
        """Handle replace error."""
        self.running_changed.emit(False)
        self._update_action_buttons()

        if self.status_widget:
            self.status_widget.set_status(f"Error: {error}")
        QMessageBox.critical(self, "Error", f"An error occurred:\n{error}")

    def _merge(self):
        """Start merge operation."""
        if not self.verified or not self.verify_result:
            return

        # Warn if match_count is 0
        if self.verify_result['match_count'] == 0:
            reply = QMessageBox.warning(
                self,
                "Zero Matches Warning",
                "No current values match the key file.\n\n"
                "Merging will add all new IDs to the key file and regenerate all BigInt values.\n\n"
                "Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        source_file = self.file_combo.currentText()
        column = self.column_combo.currentText()
        key_file = self._key_file_path

        # Disable buttons during operation
        self.replace_btn.setEnabled(False)
        self.merge_btn.setEnabled(False)
        if self.status_widget:
            self.status_widget.reset()
        self.running_changed.emit(True)

        # Start worker
        source_path = os.path.join(self.source_folder, source_file)
        self.worker = MergeWorker(source_path, column, key_file)
        if self.status_widget:
            self.worker.progress.connect(self.status_widget.update)
        self.worker.finished.connect(self._on_merge_finished)
        self.worker.error.connect(self._on_merge_error)
        self.worker.start()

    def _on_merge_finished(self, result: dict):
        """Handle merge completion."""
        self.running_changed.emit(False)
        # Invalidate verification after merge (key file changed)
        self._invalidate_verification()
        self.verify_btn.setEnabled(True)

        if result.get('success'):
            summary = (
                f"Key file merged successfully!\n\n"
                f"Total IDs: {result['total_ids']}\n"
                f"New IDs added: {result['new_ids_added']}\n\n"
                f"Note: All BigInt values were regenerated."
            )

            if result.get('sample_values'):
                summary += f"\n\nSample IDs:\n" + "\n".join(
                    f"  - {s}" for s in result['sample_values']
                )

            QMessageBox.information(self, "Merge Complete", summary)
        else:
            QMessageBox.critical(
                self,
                "Error",
                f"Merge failed:\n{result.get('error', 'Unknown error')}"
            )

    def _on_merge_error(self, error: str):
        """Handle merge error."""
        self.running_changed.emit(False)
        self._invalidate_verification()
        self.verify_btn.setEnabled(True)
        if self.status_widget:
            self.status_widget.set_status(f"Error: {error}")
        QMessageBox.critical(self, "Error", f"An error occurred:\n{error}")

    def _update_trim_path(self):
        """Update the trim path display."""
        filename = self.file_combo.currentText()
        if filename and self.source_folder and self.output_folder:
            trim_path = get_trimmed_file_path(filename, self.source_folder, self.output_folder)
            self.trim_path_edit.setText(trim_path)
            self.trim_path_edit.setToolTip(trim_path)
            self.trim_path_edit.end(False)

    def _trim(self):
        """Start trim operation - remove unmatched records."""
        if not self.verified or not self.verify_result:
            return

        source_file = self.file_combo.currentText()
        column = self.column_combo.currentText()
        key_file = self._key_file_path

        # Compute trim path
        trim_path = get_trimmed_file_path(source_file, self.source_folder, self.output_folder)

        # Check if output file exists
        if os.path.exists(trim_path):
            reply = QMessageBox.question(
                self,
                "File Exists",
                f"Trim file already exists:\n{trim_path}\n\nOverwrite?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Disable buttons during operation
        self.trim_btn.setEnabled(False)
        self.replace_btn.setEnabled(False)
        self.merge_btn.setEnabled(False)
        if self.status_widget:
            self.status_widget.reset()
        self.running_changed.emit(True)

        # Start worker
        source_path = os.path.join(self.source_folder, source_file)
        self.worker = TrimWorker(source_path, column, key_file, trim_path)
        if self.status_widget:
            self.worker.progress.connect(self.status_widget.update)
        self.worker.finished.connect(self._on_trim_finished)
        self.worker.error.connect(self._on_trim_error)
        self.worker.start()

    def _on_trim_finished(self, result: dict):
        """Handle trim completion."""
        self.running_changed.emit(False)
        self._update_action_buttons()

        if result.get('success'):
            QMessageBox.information(
                self,
                "Success",
                f"Data trimmed successfully!\n\n"
                f"Original rows: {result['original_rows']}\n"
                f"Trimmed rows: {result['trimmed_rows']}\n"
                f"Removed: {result['removed_rows']}\n"
                f"Output file: {result['output_file']}"
            )
        else:
            QMessageBox.critical(
                self,
                "Error",
                f"Trim failed:\n{result.get('error', 'Unknown error')}"
            )

    def _on_trim_error(self, error: str):
        """Handle trim error."""
        self.running_changed.emit(False)
        self._update_action_buttons()

        if self.status_widget:
            self.status_widget.set_status(f"Error: {error}")
        QMessageBox.critical(self, "Error", f"An error occurred:\n{error}")

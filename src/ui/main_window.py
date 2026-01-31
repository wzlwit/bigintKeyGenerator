"""Main window with frames layout."""

import os

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QGroupBox, QScrollArea, QFormLayout
)
from PyQt6.QtCore import QSettings, Qt

from .components import FolderSelector, StatusProgressWidget
from .generate_tab import GenerateTab
from .apply_tab import ApplyTab

class MainWindow(QMainWindow):
    """Main application window with folder selectors and frames."""

    def __init__(self):
        super().__init__()
        self.settings = QSettings("SurrogateKeyGenerator", "v1")
        self.setWindowTitle("Surrogate Key Generator v1")
        self.setMinimumWidth(700)
        self._setup_ui()
        self._connect_signals()  # Connect signals before loading settings
        self._load_settings()
        self._initial_resize_done = False

    def showEvent(self, event):
        """Resize window to fit all content on first show."""
        super().showEvent(event)
        if not self._initial_resize_done:
            self._initial_resize_done = True
            # Get the size hint from the scroll area's widget
            content_size = self.centralWidget().widget().sizeHint()
            # Add margin for scroll area frame and window decorations (width only)
            self.resize(content_size.width() + 40, content_size.height())

    def _setup_ui(self):
        # Central widget with scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setCentralWidget(scroll)

        central = QWidget()
        scroll.setWidget(central)
        layout = QVBoxLayout(central)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinAndMaxSize)
        layout.setSpacing(5)
        layout.setContentsMargins(5, 5, 5, 5)

        # Folder selectors - compact layout without QGroupBox
        folder_layout = QFormLayout()
        folder_layout.setContentsMargins(0, 0, 0, 0)
        folder_layout.setVerticalSpacing(2)

        self.source_selector = FolderSelector("")
        self.source_selector.folder_changed.connect(self._on_source_changed)
        folder_layout.addRow("Source:", self.source_selector)

        self.output_selector = FolderSelector("")
        self.output_selector.folder_changed.connect(self._on_output_changed)
        folder_layout.addRow("Output:", self.output_selector)

        layout.addLayout(folder_layout)

        # Generate frame
        generate_group = QGroupBox("Generate Key File")
        generate_layout = QVBoxLayout(generate_group)
        generate_layout.setContentsMargins(5, 2, 5, 2)
        self.generate_tab = GenerateTab()
        generate_layout.addWidget(self.generate_tab)
        layout.addWidget(generate_group)

        # Apply frame
        self.apply_group = QGroupBox("Apply / Merge Keys (uses generated key file above)")
        apply_layout = QVBoxLayout(self.apply_group)
        apply_layout.setContentsMargins(5, 2, 5, 2)
        self.apply_tab = ApplyTab()
        apply_layout.addWidget(self.apply_tab)
        layout.addWidget(self.apply_group)
        # Disabled until key file exists
        self.apply_group.setEnabled(False)
        self.apply_tab.setEnabled(False)

        # Shared status/progress bar
        self.status_widget = StatusProgressWidget()
        layout.addWidget(self.status_widget)

    def _connect_signals(self):
        """Connect signals between tabs for mutual exclusion."""
        # Share the status widget
        self.generate_tab.set_status_widget(self.status_widget)
        self.apply_tab.set_status_widget(self.status_widget)

        # Connect running state signals
        self.generate_tab.running_changed.connect(self._on_generate_running_changed)
        self.apply_tab.running_changed.connect(self._on_apply_running_changed)

        # Connect key file path from Generate to Apply
        self.generate_tab.key_file_changed.connect(self.apply_tab.set_key_file_path)
        self.generate_tab.key_file_changed.connect(self._on_key_file_changed)

    def _on_key_file_changed(self, path: str):
        """Enable/disable apply group based on key file existence."""
        self._key_file_path = path
        key_exists = bool(path) and os.path.exists(path)
        self.apply_group.setEnabled(key_exists)
        self.apply_tab.setEnabled(key_exists)

    def _on_generate_running_changed(self, running: bool):
        """Disable apply group when generate is running."""
        if running:
            self.apply_group.setEnabled(False)
            self.apply_tab.setEnabled(False)
        else:
            # Re-enable only if key file exists
            key_exists = bool(getattr(self, '_key_file_path', '')) and os.path.exists(getattr(self, '_key_file_path', ''))
            self.apply_group.setEnabled(key_exists)
            self.apply_tab.setEnabled(key_exists)

    def _on_apply_running_changed(self, running: bool):
        """Disable generate tab when apply is running."""
        self.generate_tab.setEnabled(not running)

    def _load_settings(self):
        """Load saved folder paths from settings."""
        source = self.settings.value("source_folder", "")
        output = self.settings.value("output_folder", "")
        self.source_selector.set_path(source)
        self.output_selector.set_path(output)

    def _save_settings(self):
        """Save current folder paths to settings."""
        self.settings.setValue("source_folder", self.source_selector.get_path())
        self.settings.setValue("output_folder", self.output_selector.get_path())

    def _on_source_changed(self, folder: str):
        """Handle source folder change."""
        self.generate_tab.set_source_folder(folder)
        self.apply_tab.set_source_folder(folder)
        self._save_settings()

    def _on_output_changed(self, folder: str):
        """Handle output folder change."""
        self.generate_tab.set_output_folder(folder)
        self.apply_tab.set_output_folder(folder)
        self._save_settings()

"""QThread workers for background operations."""

from PyQt6.QtCore import QThread, pyqtSignal

from ..core.key_generator import generate_key_file
from ..core.key_applier import verify_matches, replace_column, merge_key_file, trim_data


class BaseWorker(QThread):
    """Base class for worker threads with common signals."""

    progress = pyqtSignal(int, str)  # percent, message
    finished = pyqtSignal(dict)  # result dict
    error = pyqtSignal(str)  # error message

    def _progress_callback(self, percent: int, message: str):
        """Callback to emit progress signals."""
        self.progress.emit(percent, message)


class GenerateKeyWorker(BaseWorker):
    """Worker for generating key files."""

    def __init__(self, source_path: str, id_column: str, target_path: str):
        super().__init__()
        self.source_path = source_path
        self.id_column = id_column
        self.target_path = target_path

    def run(self):
        try:
            result = generate_key_file(
                self.source_path,
                self.id_column,
                self.target_path,
                self._progress_callback
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class VerifyWorker(BaseWorker):
    """Worker for verifying matches between data and key file."""

    def __init__(self, data_file: str, column: str, key_file: str):
        super().__init__()
        self.data_file = data_file
        self.column = column
        self.key_file = key_file

    def run(self):
        try:
            result = verify_matches(
                self.data_file,
                self.column,
                self.key_file,
                self._progress_callback
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class ReplaceWorker(BaseWorker):
    """Worker for replacing column values with BigInt keys."""

    def __init__(self, data_file: str, column: str, key_file: str, target_path: str):
        super().__init__()
        self.data_file = data_file
        self.column = column
        self.key_file = key_file
        self.target_path = target_path

    def run(self):
        try:
            result = replace_column(
                self.data_file,
                self.column,
                self.key_file,
                self.target_path,
                self._progress_callback
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MergeWorker(BaseWorker):
    """Worker for merging IDs into key file."""

    def __init__(self, data_file: str, column: str, key_file: str):
        super().__init__()
        self.data_file = data_file
        self.column = column
        self.key_file = key_file

    def run(self):
        try:
            result = merge_key_file(
                self.data_file,
                self.column,
                self.key_file,
                self._progress_callback
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class TrimWorker(BaseWorker):
    """Worker for trimming data by removing unmatched rows."""

    def __init__(self, data_file: str, column: str, key_file: str, target_path: str):
        super().__init__()
        self.data_file = data_file
        self.column = column
        self.key_file = key_file
        self.target_path = target_path

    def run(self):
        try:
            result = trim_data(
                self.data_file,
                self.column,
                self.key_file,
                self.target_path,
                self._progress_callback
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

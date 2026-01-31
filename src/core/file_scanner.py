"""File scanning utilities for discovering CSV files."""

from pathlib import Path
from typing import List

import pandas as pd


def scan_csv_files(folder_path: str) -> List[str]:
    """
    Recursively scan a folder for all CSV files.

    Args:
        folder_path: Root folder to scan

    Returns:
        List of relative paths to CSV files
    """
    folder = Path(folder_path)
    csv_files = []

    if not folder.exists():
        return csv_files

    for csv_file in folder.rglob("*.csv"):
        relative_path = csv_file.relative_to(folder)
        csv_files.append(str(relative_path))

    # Sort for consistent ordering
    csv_files.sort()
    return csv_files


def get_csv_columns(file_path: str) -> List[str]:
    """
    Read the column headers from a CSV file.

    Args:
        file_path: Path to the CSV file

    Returns:
        List of column names
    """
    try:
        # Only read the header row for efficiency
        df = pd.read_csv(file_path, nrows=0)
        columns = df.columns.tolist()
        columns.sort()
        return columns
    except Exception:
        return []

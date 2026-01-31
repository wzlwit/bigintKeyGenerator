"""CSV processing utilities using pandas."""

from pathlib import Path

import pandas as pd


def read_column(file_path: str, column: str) -> pd.Series:
    """
    Read a single column from a CSV file.

    Args:
        file_path: Path to the CSV file
        column: Name of the column to read

    Returns:
        pandas Series containing the column data
    """
    df = pd.read_csv(file_path, usecols=[column])
    return df[column]


def read_csv(file_path: str) -> pd.DataFrame:
    """
    Read a full CSV file into a DataFrame.

    Args:
        file_path: Path to the CSV file

    Returns:
        pandas DataFrame
    """
    return pd.read_csv(file_path)


def write_csv(df: pd.DataFrame, file_path: str, index: bool = False) -> None:
    """
    Write a DataFrame to a CSV file, creating parent directories if needed.

    Args:
        df: DataFrame to write
        file_path: Path to write the CSV file
        index: Whether to write the DataFrame index (default False)
    """
    # Ensure parent directories exist
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(file_path, index=index)

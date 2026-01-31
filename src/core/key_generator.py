"""Key generation logic for creating surrogate key files."""

from pathlib import Path
from typing import Callable, Optional

import pandas as pd

from ..utils.naming import rename_column_to_bigint, rename_file_to_key
from .csv_processor import read_column, write_csv


def get_key_file_path(source_file: str, source_folder: str, target_folder: str) -> str:
    """
    Compute the target key file path preserving folder structure.

    Args:
        source_file: Relative path to source file
        source_folder: Source folder root
        target_folder: Target folder root

    Returns:
        Full path to the key file
    """
    # Get the relative path and rename the file
    source_path = Path(source_file)
    key_filename = rename_file_to_key(source_path.name)

    # Preserve folder structure
    if source_path.parent != Path('.'):
        target_path = Path(target_folder) / source_path.parent / key_filename
    else:
        target_path = Path(target_folder) / key_filename

    return str(target_path)


def generate_key_file(
    source_path: str,
    id_column: str,
    target_path: str,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """
    Generate a surrogate key file from a source CSV.

    Args:
        source_path: Full path to the source CSV file
        id_column: Name of the ID column to use
        target_path: Full path to write the key file
        progress_callback: Optional callback for progress updates (percent, message)

    Returns:
        dict with results: {
            'success': bool,
            'total_ids': int,
            'key_file': str,
            'error': str (if failed)
        }
    """
    try:
        if progress_callback:
            progress_callback(10, "Reading source file...")

        # Read the ID column
        ids = read_column(source_path, id_column)

        if progress_callback:
            progress_callback(30, "Cleaning data...")

        # Clean and transform
        # Remove nulls
        ids = ids.dropna()

        # Drop duplicates
        ids = ids.drop_duplicates()

        # Sort ascending (try numeric sort first, fall back to string sort)
        try:
            ids = ids.sort_values(key=lambda x: pd.to_numeric(x, errors='raise'))
        except (ValueError, TypeError):
            ids = ids.sort_values()

        if progress_callback:
            progress_callback(60, "Generating BigInt keys...")

        # Reset index after operations
        ids = ids.reset_index(drop=True)

        # Generate BigInt keys 1..N
        bigint_keys = pd.Series(range(1, len(ids) + 1))

        # Create the key DataFrame
        bigint_column = rename_column_to_bigint(id_column)
        key_df = pd.DataFrame({
            id_column: ids.values,
            bigint_column: bigint_keys.values
        })

        if progress_callback:
            progress_callback(80, "Writing key file...")

        # Write the key file
        write_csv(key_df, target_path)

        if progress_callback:
            progress_callback(100, "Complete!")

        return {
            'success': True,
            'total_ids': len(ids),
            'key_file': target_path,
            'id_column': id_column,
            'bigint_column': bigint_column
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

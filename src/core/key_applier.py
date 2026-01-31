"""Key application logic for verify, replace, and merge operations."""

import os
from pathlib import Path
from typing import Callable, Optional, Tuple

import pandas as pd

from .csv_processor import read_csv, write_csv


def identify_key_columns(key_df: pd.DataFrame) -> Tuple[str, str]:
    """
    Identify the ID and BigInt columns in a key file.

    The key file has exactly 2 columns:
    - First column is the original ID
    - Second column is the BigInt key

    Args:
        key_df: DataFrame from key file

    Returns:
        Tuple of (id_column, bigint_column)
    """
    columns = key_df.columns.tolist()
    if len(columns) != 2:
        raise ValueError(f"Key file must have exactly 2 columns, found {len(columns)}")
    return columns[0], columns[1]


def verify_matches(
    data_file: str,
    column: str,
    key_file: str,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """
    Verify how many values in the data column match the key file.

    Args:
        data_file: Path to the data CSV file
        column: Name of the column to verify
        key_file: Path to the key file
        progress_callback: Optional callback for progress updates

    Returns:
        dict with results: {
            'success': bool,
            'match_count': int,
            'unmatched_count': int,
            'unmatched_samples': list (up to 5 samples),
            'total_values': int,
            'id_column': str,
            'bigint_column': str,
            'error': str (if failed)
        }
    """
    try:
        if progress_callback:
            progress_callback(10, "Reading data file...")

        data_df = read_csv(data_file)
        data_values = data_df[column].dropna().unique()

        if progress_callback:
            progress_callback(40, "Reading key file...")

        key_df = read_csv(key_file)
        id_column, bigint_column = identify_key_columns(key_df)
        key_ids = set(key_df[id_column].dropna().values)

        if progress_callback:
            progress_callback(70, "Computing matches...")

        # Find matches and unmatched
        matched = [v for v in data_values if v in key_ids]
        unmatched = [v for v in data_values if v not in key_ids]

        if progress_callback:
            progress_callback(100, "Complete!")

        return {
            'success': True,
            'match_count': len(matched),
            'unmatched_count': len(unmatched),
            'unmatched_samples': unmatched[:5],  # Up to 5 samples
            'total_values': len(data_values),
            'id_column': id_column,
            'bigint_column': bigint_column
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def replace_column(
    data_file: str,
    column: str,
    key_file: str,
    target_path: str,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """
    Replace column values with BigInt keys from the key file.

    Args:
        data_file: Path to the data CSV file
        column: Name of the column to replace
        key_file: Path to the key file
        target_path: Path to write the output file
        progress_callback: Optional callback for progress updates

    Returns:
        dict with results: {
            'success': bool,
            'rows_replaced': int,
            'output_file': str,
            'error': str (if failed),
            'unmatched_samples': list (if aborted due to unmatched)
        }
    """
    try:
        if progress_callback:
            progress_callback(10, "Reading files...")

        data_df = read_csv(data_file)
        key_df = read_csv(key_file)
        id_column, bigint_column = identify_key_columns(key_df)

        if progress_callback:
            progress_callback(30, "Building ID mapping...")

        # Build ID -> BigInt mapping
        id_to_bigint = dict(zip(key_df[id_column], key_df[bigint_column]))

        if progress_callback:
            progress_callback(50, "Checking for unmatched values...")

        # Check for unmatched IDs (excluding nulls)
        data_values = data_df[column].dropna().unique()
        unmatched = [v for v in data_values if v not in id_to_bigint]

        if unmatched:
            return {
                'success': False,
                'error': 'Unmatched IDs found - operation aborted',
                'unmatched_count': len(unmatched),
                'unmatched_samples': unmatched[:5]
            }

        if progress_callback:
            progress_callback(70, "Replacing values...")

        # Replace the column values (preserve nulls)
        data_df[column] = data_df[column].map(
            lambda x: id_to_bigint.get(x, x) if pd.notna(x) else x
        )

        if progress_callback:
            progress_callback(90, "Writing output file...")

        write_csv(data_df, target_path)

        if progress_callback:
            progress_callback(100, "Complete!")

        return {
            'success': True,
            'rows_replaced': len(data_df),
            'output_file': target_path
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def get_replaced_file_path(source_file: str, source_folder: str, target_folder: str) -> str:
    """
    Compute the target path for a replaced data file.

    Args:
        source_file: Relative path to source file
        source_folder: Source folder root
        target_folder: Target folder root

    Returns:
        Full path to the output file (OriginalName_BigInt.csv)
    """
    source_path = Path(source_file)
    name, ext = os.path.splitext(source_path.name)
    output_filename = f"{name}_BigInt{ext}"

    # Preserve folder structure
    if source_path.parent != Path('.'):
        target_path = Path(target_folder) / source_path.parent / output_filename
    else:
        target_path = Path(target_folder) / output_filename

    return str(target_path)


def get_trimmed_file_path(source_file: str, source_folder: str, target_folder: str) -> str:
    """
    Compute the target path for a trimmed data file.

    Args:
        source_file: Relative path to source file
        source_folder: Source folder root
        target_folder: Target folder root

    Returns:
        Full path to the output file (OriginalName_trim.csv)
    """
    source_path = Path(source_file)
    name, ext = os.path.splitext(source_path.name)
    output_filename = f"{name}_trim{ext}"

    # Preserve folder structure
    if source_path.parent != Path('.'):
        target_path = Path(target_folder) / source_path.parent / output_filename
    else:
        target_path = Path(target_folder) / output_filename

    return str(target_path)


def merge_key_file(
    data_file: str,
    column: str,
    key_file: str,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """
    Merge IDs from data file into existing key file and regenerate BigInt keys.

    Args:
        data_file: Path to the data CSV file
        column: Name of the column with IDs to merge
        key_file: Path to the key file (will be overwritten)
        progress_callback: Optional callback for progress updates

    Returns:
        dict with results: {
            'success': bool,
            'total_ids': int,
            'new_ids_added': int,
            'sample_values': list,
            'error': str (if failed)
        }
    """
    try:
        if progress_callback:
            progress_callback(10, "Reading data file...")

        data_df = read_csv(data_file)
        data_ids = set(data_df[column].dropna().unique())

        if progress_callback:
            progress_callback(30, "Reading key file...")

        key_df = read_csv(key_file)
        id_column, bigint_column = identify_key_columns(key_df)
        existing_ids = set(key_df[id_column].dropna().values)

        if progress_callback:
            progress_callback(50, "Merging IDs...")

        # Merge IDs
        all_ids = existing_ids.union(data_ids)
        new_ids_count = len(all_ids) - len(existing_ids)

        # Convert to list for sorting
        all_ids_list = list(all_ids)

        if progress_callback:
            progress_callback(60, "Sorting IDs...")

        # Sort: numeric if all numeric, else lexicographic
        try:
            # Try numeric sort
            all_ids_list.sort(key=lambda x: float(x))
        except (ValueError, TypeError):
            # Fall back to string sort
            all_ids_list.sort(key=str)

        if progress_callback:
            progress_callback(80, "Regenerating BigInt keys...")

        # Generate new BigInt keys 1..N
        bigint_keys = list(range(1, len(all_ids_list) + 1))

        # Create new key DataFrame
        new_key_df = pd.DataFrame({
            id_column: all_ids_list,
            bigint_column: bigint_keys
        })

        if progress_callback:
            progress_callback(90, "Writing key file...")

        write_csv(new_key_df, key_file)

        if progress_callback:
            progress_callback(100, "Complete!")

        return {
            'success': True,
            'total_ids': len(all_ids_list),
            'new_ids_added': new_ids_count,
            'sample_values': all_ids_list[:5]
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def trim_data(
    data_file: str,
    column: str,
    key_file: str,
    target_path: str,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """
    Trim data file by removing rows with unmatched IDs.

    Args:
        data_file: Path to the data CSV file
        column: Name of the column to check
        key_file: Path to the key file
        target_path: Path to write the trimmed output file
        progress_callback: Optional callback for progress updates

    Returns:
        dict with results: {
            'success': bool,
            'original_rows': int,
            'trimmed_rows': int,
            'removed_rows': int,
            'output_file': str,
            'error': str (if failed)
        }
    """
    try:
        if progress_callback:
            progress_callback(10, "Reading files...")

        data_df = read_csv(data_file)
        original_rows = len(data_df)

        key_df = read_csv(key_file)
        id_column, bigint_column = identify_key_columns(key_df)

        if progress_callback:
            progress_callback(40, "Building ID set...")

        # Get set of valid IDs from key file
        key_ids = set(key_df[id_column].dropna().values)

        if progress_callback:
            progress_callback(60, "Filtering rows...")

        # Keep only rows where column value is in key_ids (remove nulls and unmatched)
        trimmed_df = data_df[data_df[column].isin(key_ids)]

        trimmed_rows = len(trimmed_df)
        removed_rows = original_rows - trimmed_rows

        if progress_callback:
            progress_callback(80, "Writing output file...")

        write_csv(trimmed_df, target_path)

        if progress_callback:
            progress_callback(100, "Complete!")

        return {
            'success': True,
            'original_rows': original_rows,
            'trimmed_rows': trimmed_rows,
            'removed_rows': removed_rows,
            'output_file': target_path
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

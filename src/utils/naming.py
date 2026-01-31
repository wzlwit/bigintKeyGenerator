"""Naming utilities for column and file renaming."""

import os
import re


def rename_column_to_bigint(col_name: str) -> str:
    """
    Rename a column by replacing 'id/ID' with 'BigInt', or appending '_BigInt'.

    Args:
        col_name: Original column name

    Returns:
        Renamed column name with BigInt suffix/replacement
    """
    # Replace id/ID (as whole word) with BigInt
    if re.search(r'\bid\b', col_name, re.IGNORECASE):
        return re.sub(r'\bid\b', 'BigInt', col_name, flags=re.IGNORECASE)
    return f"{col_name}_BigInt"


def rename_file_to_key(filename: str) -> str:
    """
    Rename a file by replacing Fact/Proxy/Dim/Helper with Key, or appending _Key.

    Args:
        filename: Original filename (with extension)

    Returns:
        Renamed filename with Key suffix/replacement
    """
    name, ext = os.path.splitext(filename)
    patterns = ['Fact', 'Proxy', 'Dim', 'Helper']

    for pattern in patterns:
        if re.search(pattern, name, re.IGNORECASE):
            # Replace the pattern with 'Key' (preserving case of first letter)
            return re.sub(pattern, 'Key', name, count=1, flags=re.IGNORECASE) + ext

    return f"{name}_Key{ext}"

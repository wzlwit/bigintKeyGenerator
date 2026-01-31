# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Surrogate Key Generator v1 - A PyQt6 desktop application for generating and managing surrogate keys (BigInt) from CSV data files.

## Commands

```bash
# Activate environment
conda activate bigIntKey

# Run the application
python main.py

# Install dependencies
pip install -r requirements.txt
```

## Architecture

### Data Flow
1. **Generate Tab**: Source CSV → extract ID column → clean/sort/dedupe → generate BigInt 1..N → write Key file
2. **Apply Tab**: Data file + Key file → Verify matches → Replace (substitute IDs) / Merge (add new IDs) / Trim (remove unmatched rows)

### Core Modules (`src/core/`)
- **file_scanner.py**: Recursive CSV file discovery, returns relative paths
- **csv_processor.py**: Pandas-based CSV read/write operations
- **key_generator.py**: Creates key files mapping original IDs to BigInt (1..N)
- **key_applier.py**: Verify matches, replace column values, merge IDs, trim unmatched rows

### Threading (`src/workers/`)
All long-running operations run in QThread workers (`BaseWorker` subclasses) that emit:
- `progress(int, str)` - percent complete, status message
- `finished(dict)` - result dictionary with success/error info
- `error(str)` - error message

Workers: `GenerateKeyWorker`, `VerifyWorker`, `ReplaceWorker`, `MergeWorker`, `TrimWorker`

### UI (`src/ui/`)
- **main_window.py**: Main window with folder selectors and tab widget
- **generate_tab.py**: Tab for creating new key files from source CSV
- **apply_tab.py**: Tab for verify/replace/merge/trim operations
- **components.py**: Shared widgets (StatusProgressWidget, FolderSelector, SearchableComboBox)

### Utilities (`src/utils/`)
- **naming.py**: Column renaming (id→BigInt) and file renaming (Fact/Proxy/Dim/Helper→Key)

## Key Patterns

### Naming Conventions
- Column renaming: Replace `id/ID` (word boundary) with `BigInt`, otherwise append `_BigInt`
- File renaming: Replace `Fact`, `Proxy`, `Dim`, `Helper` with `Key` (case-insensitive), otherwise append `_Key`

### Button State Management (Apply Tab)
Verification must complete before Replace/Merge/Trim are enabled. Any selection change (file, column, folder) invalidates verification via `_invalidate_verification()` and disables action buttons.

Button enable logic after verify:
- **Replace**: enabled only if `match_count > 0` AND `unmatched_count == 0`
- **Merge**: enabled if `unmatched_count > 0` OR `match_count == 0`
- **Trim**: enabled if `unmatched_count > 0`

### Folder Structure Preservation
All output files maintain the same relative path structure from source to target folder.

### QSettings Persistence
User selections (folders, files, columns) are persisted via `QSettings("SurrogateKeyGenerator", "v1")` and restored on app restart.

## Final Task / Requirements Bulletin – Surrogate Key Generator v1

### Shared Requirements
- Build a PyQt6 desktop application named **“Surrogate Key Generator”**, version 1.
- Support **CSV files** (extensible later).
- Allow user to select:
  - **Source folder** (data files)
  - **Target folder** (key files + outputs)
- Source folder:
  - Recursively discover **all `.csv` files** in all subfolders.
  - Populate file dropdowns using **relative paths**.
- Target folder:
  - All generated outputs (**key files**, replaced files) must **preserve the same folder structure** as the source.
- Provide shared UI components:
  - **Status label**
  - **Progress bar**
  - Used for all operations (Generate, Verify, Replace, Merge).
- lib
  - choose most efficient data processing tool, maybe Pandas

---

### Function 1 – Generate Surrogate Key File (ID → BigInt)

#### UI
- Dropdown: **source file** (relative path).
- Dropdown: **ID column**.
- Read-only textbox: **target key file path preview**.
- Label: key file **exists / does not exist**.

#### Behavior
- Read the selected ID column.
- Clean and transform:
  - Remove nulls.
  - Drop duplicates.
  - Sort IDs ascending.
- Generate BigInt keys **1..N**.
- Write key file to target folder (preserving folder structure):
  - Columns:
    - `[ID column]`
    - `[ID column renamed]`: replace `id/ID` with `BigInt`; otherwise append `_BigInt`.
  - Filename rules:
    - Replace `Fact`, `Proxy`, `Dim`, `Helper` with **`Key`** (case-insensitive), **or**
    - Append `_Key` if none matched.
    - Keep `.csv` extension.
- Use shared status + progress bar.

---

### Function 2 – Apply / Merge Surrogate Keys

#### A. Selection & Verify

##### UI
- Dropdown: source file.
- Dropdown: column.
- Button: **Verify (analyze matches)**.
- Buttons: **Replace** and **Merge**, initially disabled.

##### Behavior
- Any change of:
  - Source file  
  - Column  
  - Target folder  
  → must disable **Replace** and **Merge**.
- On **Verify**:
  - Read data column & key file.
  - Identify key file’s ID and BigInt columns.
  - Compute:
    - `match_count`
    - `unmatched_count`
  - Button logic:
    1. If **match_count > 0** → enable **Replace**.
    2. If **unmatched_count > 0** → enable **Merge**.
    3. **If match_count = 0** →  
       - Do **not** disable buttons based solely on this  
       - Instead:  
         - Replace remains disabled (cannot replace with zero matches)  
         - Merge is enabled
         - And if the user attempts Merge, show a **warning dialog first** explaining zero matches.
  - Show a summary dialog of match results.
  - Use shared status + progress bar.

---

### B. Replace Mode (update data file)

##### Trigger  
- **Replace (update data file)**

##### Behavior
- Read full data file and key file.
- Build ID → BigInt mapping.
- If **any unmatched IDs**:
  - Show warning with examples.
  - **Abort** (no output written).
- If **all matched**:
  - Replace selected column with BigInt values.
  - Save to target folder (preserving structure):
    - `OriginalRoot_BigInt.csv`
- Use shared status + progress bar.

---

### C. Merge Mode (rebuild key file only)

##### Trigger  
- **Merge (rebuild key file)**

##### Behavior
- Before merging:  
  - If **match_count = 0**, show a **warning** telling user that no current values match the key file.
  - User may still continue.
- Read IDs from:
  - Selected column in source data file
  - Existing key file
- Clean/merge IDs:
  - Remove nulls
  - Ensure uniqueness
- Sorting:
  - If all IDs are numeric → numeric sort  
  - Else → lexicographic sort
- Generate BigInt keys **1..N**.
- Overwrite existing key file.
- Show dialog with:
  - Total IDs
  - Sample values
  - Notice: **all BigInt values were regenerated**.
- Use shared status + progress bar.
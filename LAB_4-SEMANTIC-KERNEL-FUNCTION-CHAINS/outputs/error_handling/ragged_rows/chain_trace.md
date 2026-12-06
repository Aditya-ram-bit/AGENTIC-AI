# Chain `full_eda` on `data/test_inputs/ragged_rows.csv`: failed

Total time: 0.00 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | failed | 0.001 | 'ragged_rows.csv' could not be read as a table (Error tokenizing data. C error: Expected 3 fields in line 3, saw 5). Check that every row has the same number of values. |

**Error:** Step 1 (DataLoader.load_dataset): 'ragged_rows.csv' could not be read as a table (Error tokenizing data. C error: Expected 3 fields in line 3, saw 5). Check that every row has the same number of values.

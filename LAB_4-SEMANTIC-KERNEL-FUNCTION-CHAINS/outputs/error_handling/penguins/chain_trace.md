# Chain `full_eda` on `penguins`: failed

Total time: 0.01 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.001 | DataFrame 344 rows x 7 columns [species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, ...] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.007 | 344 rows x 7 columns (4 numeric, 3 categorical); 19 missing cells, 0 duplicates, 0 problems; quality 98/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | failed | 0.0 | outlier_action must be one of flag, cap, remove, not 'delete'. |

**Error:** Step 3 (DataCleaner.clean_dataset): outlier_action must be one of flag, cap, remove, not 'delete'.

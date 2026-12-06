# Chain `clean_data` on `students_messy`: completed

Total time: 0.03 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.002 | DataFrame 154 rows x 10 columns [student_id, department, semester, batch, attendance_pct, study_hours_week, ...] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.008 | 154 rows x 10 columns (4 numeric, 2 categorical, 1 identifier, 1 constant, 1 numeric_as_text, 1 boolean); 13 missing cells, 4 duplicates, 6 problems; quality 80/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | completed | 0.016 | 154 -> 150 rows, 10 -> 9 columns, missing 13 -> 0; 14 cleaning actions |

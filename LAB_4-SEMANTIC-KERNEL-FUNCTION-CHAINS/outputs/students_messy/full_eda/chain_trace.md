# Chain `full_eda` on `students_messy`: completed

Total time: 0.75 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.002 | DataFrame 154 rows x 10 columns [student_id, department, semester, batch, attendance_pct, study_hours_week, ...] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.007 | 154 rows x 10 columns (4 numeric, 2 categorical, 1 identifier, 1 constant, 1 numeric_as_text, 1 boolean); 13 missing cells, 4 duplicates, 6 problems; quality 80/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | completed | 0.015 | 154 -> 150 rows, 10 -> 9 columns, missing 13 -> 0; 14 cleaning actions |
| 4 | `StatisticsAnalyzer.compute_statistics` | data <- cleaned.data, column_types <- cleaned.column_types | `statistics` | completed | 0.027 | 5 numeric and 3 categorical columns analysed; 5 strong correlations; 0 large group differences; strongest: statistics_marks ~ ml_marks (r = 0.77) |
| 5 | `InsightGenerator.generate_insights` | profile <- profile, cleaning <- cleaned, statistics <- statistics | `insights` | completed | 0.0 | 25 insights (9 high importance), 3 recommendations |
| 6 | `ReportBuilder.build_report` | profile <- profile, cleaning <- cleaned, statistics <- statistics, insights <- insights, output_dir <- output_dir, chain_name <- chain_name, ai_summary <- ?ai_summary | `report` | completed | 0.695 | report.md + report.html with 5 charts in outputs/students_messy/full_eda |

# Chain `full_eda` on `data/test_inputs/numbers_as_text.csv`: completed

Total time: 0.20 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.001 | DataFrame 8 rows x 2 columns [month, sales] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.003 | 8 rows x 2 columns (1 categorical, 1 numeric_as_text); 1 missing cells, 0 duplicates, 1 problems; quality 82/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | completed | 0.006 | 8 -> 8 rows, 2 -> 2 columns, missing 1 -> 0; 3 cleaning actions |
| 4 | `StatisticsAnalyzer.compute_statistics` | data <- cleaned.data, column_types <- cleaned.column_types | `statistics` | completed | 0.002 | 1 numeric and 1 categorical columns analysed; 0 strong correlations; 0 large group differences |
| 5 | `InsightGenerator.generate_insights` | profile <- profile, cleaning <- cleaned, statistics <- statistics | `insights` | completed | 0.0 | 7 insights (2 high importance), 2 recommendations |
| 6 | `ReportBuilder.build_report` | profile <- profile, cleaning <- cleaned, statistics <- statistics, insights <- insights, output_dir <- output_dir, chain_name <- chain_name, ai_summary <- ?ai_summary | `report` | completed | 0.182 | report.md + report.html with 3 charts in outputs/error_handling/numbers_as_text |

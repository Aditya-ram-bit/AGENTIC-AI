# Chain `full_eda` on `data/test_inputs/text_only.csv`: completed

Total time: 0.01 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.001 | DataFrame 4 rows x 1 columns [comment] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.002 | 4 rows x 1 columns (1 text); 0 missing cells, 0 duplicates, 0 problems; quality 100/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | completed | 0.001 | 4 -> 4 rows, 1 -> 1 columns, missing 0 -> 0; 0 cleaning actions |
| 4 | `StatisticsAnalyzer.compute_statistics` | data <- cleaned.data, column_types <- cleaned.column_types | `statistics` | completed | 0.0 | 0 numeric and 0 categorical columns analysed; 0 strong correlations; 0 large group differences |
| 5 | `InsightGenerator.generate_insights` | profile <- profile, cleaning <- cleaned, statistics <- statistics | `insights` | completed | 0.0 | 2 insights (1 high importance), 1 recommendation |
| 6 | `ReportBuilder.build_report` | profile <- profile, cleaning <- cleaned, statistics <- statistics, insights <- insights, output_dir <- output_dir, chain_name <- chain_name, ai_summary <- ?ai_summary | `report` | completed | 0.001 | report.md + report.html with 0 charts in outputs/error_handling/text_only |

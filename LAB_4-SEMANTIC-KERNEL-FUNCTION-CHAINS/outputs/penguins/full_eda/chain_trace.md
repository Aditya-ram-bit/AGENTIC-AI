# Chain `full_eda` on `penguins`: completed

Total time: 0.71 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.004 | DataFrame 344 rows x 7 columns [species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, ...] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.009 | 344 rows x 7 columns (4 numeric, 3 categorical); 19 missing cells, 0 duplicates, 0 problems; quality 98/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | completed | 0.013 | 344 -> 344 rows, 7 -> 7 columns, missing 19 -> 0; 5 cleaning actions |
| 4 | `StatisticsAnalyzer.compute_statistics` | data <- cleaned.data, column_types <- cleaned.column_types | `statistics` | completed | 0.023 | 4 numeric and 3 categorical columns analysed; 2 strong correlations; 9 large group differences; strongest: flipper_length_mm ~ body_mass_g (r = 0.87) |
| 5 | `InsightGenerator.generate_insights` | profile <- profile, cleaning <- cleaned, statistics <- statistics | `insights` | completed | 0.0 | 14 insights (6 high importance), 1 recommendation |
| 6 | `ReportBuilder.build_report` | profile <- profile, cleaning <- cleaned, statistics <- statistics, insights <- insights, output_dir <- output_dir, chain_name <- chain_name, ai_summary <- ?ai_summary | `report` | completed | 0.657 | report.md + report.html with 5 charts in outputs/penguins/full_eda |

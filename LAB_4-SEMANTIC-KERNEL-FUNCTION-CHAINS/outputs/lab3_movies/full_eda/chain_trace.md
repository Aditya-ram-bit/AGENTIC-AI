# Chain `full_eda` on `lab3_movies`: completed

Total time: 0.78 s

| # | Function | Inputs (from) | Output | Status | Time (s) | Result |
|---|---|---|---|---|---|---|
| 1 | `DataLoader.load_dataset` | source <- source | `raw_data` | completed | 0.044 | DataFrame 9,742 rows x 7 columns [movie_id, title, year, main_genre, n_genres, num_ratings, ...] |
| 2 | `DataProfiler.profile_dataset` | data <- raw_data | `profile` | completed | 0.034 | 9,742 rows x 7 columns (4 numeric, 1 identifier, 1 text, 1 categorical); 65 missing cells, 0 duplicates, 0 problems; quality 100/100 |
| 3 | `DataCleaner.clean_dataset` | data <- raw_data, profile <- profile, missing_strategy <- missing_strategy, outlier_action <- outlier_action, valid_ranges <- valid_ranges | `cleaned` | completed | 0.023 | 9,742 -> 9,742 rows, 7 -> 7 columns, missing 65 -> 0; 4 cleaning actions |
| 4 | `StatisticsAnalyzer.compute_statistics` | data <- cleaned.data, column_types <- cleaned.column_types | `statistics` | completed | 0.024 | 4 numeric and 1 categorical columns analysed; 0 strong correlations; 1 large group differences |
| 5 | `InsightGenerator.generate_insights` | profile <- profile, cleaning <- cleaned, statistics <- statistics | `insights` | completed | 0.0 | 14 insights (2 high importance), 2 recommendations |
| 6 | `ReportBuilder.build_report` | profile <- profile, cleaning <- cleaned, statistics <- statistics, insights <- insights, output_dir <- output_dir, chain_name <- chain_name, ai_summary <- ?ai_summary | `report` | completed | 0.632 | report.md + report.html with 5 charts in outputs/lab3_movies/full_eda |

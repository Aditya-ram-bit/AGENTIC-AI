# Automated EDA report: students_messy

*Generated 06 Dec 2026 09:36 by the Semantic Kernel function chain `step_by_step` (Lab 4).*

**students_messy: 154 rows x 10 columns, quality 80/100. Data quality was fair: 80/100 before cleaning (0.84% of cells missing, 4 duplicate rows). Impossible values: 'attendance_pct': 1 impossible value (112) outside [0, 100] set to missing.**

## Key insights

- **[data quality]** Data quality was fair: 80/100 before cleaning (0.84% of cells missing, 4 duplicate rows).
- **[data quality]** Impossible values: 'attendance_pct': 1 impossible value (112) outside [0, 100] set to missing.
- **[data quality]** Impossible values: 'python_marks': 1 impossible value (120) outside [0, 100] set to missing.
- **[data quality]** Impossible values: 'statistics_marks': 1 impossible value (-5) outside [0, 100] set to missing.
- **[relationships]** Strong positive correlation between 'statistics_marks' and 'ml_marks' (r = 0.77).
- **[relationships]** Strong positive correlation between 'python_marks' and 'statistics_marks' (r = 0.73).
- **[relationships]** Strong positive correlation between 'python_marks' and 'ml_marks' (r = 0.71).
- **[relationships]** Strong positive correlation between 'attendance_pct' and 'ml_marks' (r = 0.66).
- **[relationships]** Strong positive correlation between 'attendance_pct' and 'statistics_marks' (r = 0.64).
- **[data quality]** Problem found: 4 duplicate rows.
- **[data quality]** Problem found: 'student_id' is an identifier but 4 values are repeated.
- **[data quality]** Problem found: 'department' has inconsistent labels: 'CS' / 'CS ' / 'Cs' / 'cs'; 'Data Science' / 'Data Science ' / 'data science'; 'Mathematics' / 'mathematics'.
- **[data quality]** Problem found: 'batch' has only one value (2024), so it carries no information.
- **[data quality]** Problem found: 'ml_marks' holds numbers stored as text; non-numeric values: 'absent'.
- **[data quality]** Problem found: 'assignment_submitted' has inconsistent labels: 'No' / 'no'; 'YES' / 'Yes' / 'Yes ' / 'yes'.
- **[cleaning]** 13 cleaning actions applied; the dataset now has 150 rows, 9 columns and 0 missing values.
- **[distribution]** 'study_hours_week' is right-skewed (skewness 5.05): the mean 9.65 is pulled away from the median 8.30.
- **[outliers]** 'study_hours_week' has 4 outliers (2.7%) outside [-2.42, 19.77], e.g. 20.50, 27.50, 27.70.
- **[outliers]** 'ml_marks' has 1 outlier (0.7%) outside [22.50, 98.50], e.g. 100.
- **[categories]** 'assignment_submitted' is imbalanced: 'Yes' makes up 82.0% of rows.
- **[group differences]** 'statistics_marks' differs by 'department' (small effect, eta² = 0.054, p = 0.017); means: CS 64.03, Data Science 60.09, Mathematics 54.42.
- **[group differences]** 'ml_marks' differs by 'department' (small effect, eta² = 0.043, p = 0.038); means: CS 63.03, Data Science 59.33, Mathematics 55.27.
- **[data quality]** student_id identified as an ID column and left out of the statistics.
- **[categories]** 'department' has 3 levels; the most common is 'CS' (44.0%).
- **[categories]** 'semester' has 3 levels; the most common is '6' (36.0%).

## Recommendations

- Use the median for 'study_hours_week' or a log transform before modelling.
- Account for the imbalance in 'assignment_submitted' (stratified sampling, class weights).
- 'statistics_marks' and 'ml_marks' are closely related (r = 0.77): one could predict the other with regression, but avoid using both as features in the same linear model.

## Column profile (raw data)

| column | type | dtype | missing | missing % | unique |
|---|---|---|---|---|---|
| student_id | identifier | str | 0 | 0.0% | 150 |
| department | categorical | str | 0 | 0.0% | 9 |
| semester | categorical | int64 | 0 | 0.0% | 3 |
| batch | constant | int64 | 0 | 0.0% | 1 |
| attendance_pct | numeric | float64 | 5 | 3.2% | 112 |
| study_hours_week | numeric | float64 | 3 | 1.9% | 97 |
| python_marks | numeric | float64 | 5 | 3.2% | 51 |
| statistics_marks | numeric | float64 | 0 | 0.0% | 57 |
| ml_marks | numeric_as_text | str | 0 | 0.0% | 56 |
| assignment_submitted | boolean | str | 0 | 0.0% | 6 |

## Cleaning log

| step | action |
|---|---|
| duplicates | removed 4 duplicate rows |
| useless columns | dropped 'batch' (constant) |
| types | 'ml_marks': text converted to numbers; 5 non-numeric values became missing |
| labels | 'department': unified 6 labels to CS, Data Science, Mathematics |
| labels | 'assignment_submitted': unified 5 labels to No, Yes |
| valid ranges | 'attendance_pct': 1 impossible value (112) outside [0, 100] set to missing |
| valid ranges | 'python_marks': 1 impossible value (120) outside [0, 100] set to missing |
| valid ranges | 'statistics_marks': 1 impossible value (-5) outside [0, 100] set to missing |
| outliers | flagged 4 rows with outliers in 2 columns (kept) |
| missing values | 'attendance_pct': filled 6 missing values with the median (81.85) |
| missing values | 'study_hours_week': filled 3 missing values with the median (8.30) |
| missing values | 'python_marks': filled 5 missing values with the median (67) |
| missing values | 'statistics_marks': filled 1 missing value with the median (60) |
| missing values | 'ml_marks': filled 5 missing values with the median (60) |

## Numeric summary (cleaned data)

| column | n | mean | std | min | median | max | skew | shape |
|---|---|---|---|---|---|---|---|---|
| attendance_pct | 150 | 81.16 | 9.03 | 59.90 | 81.85 | 100 | -0.02 | roughly symmetric |
| study_hours_week | 150 | 9.65 | 6.81 | 2.90 | 8.30 | 70 | 5.05 | right-skewed |
| python_marks | 150 | 67 | 12.97 | 34 | 67 | 100 | 0.02 | roughly symmetric |
| statistics_marks | 150 | 60.84 | 14.86 | 31 | 60 | 100 | 0.33 | roughly symmetric |
| ml_marks | 150 | 60.25 | 13.65 | 29 | 60 | 100 | 0.20 | roughly symmetric |

## Strongest correlations

| column A | column B | r | strength |
|---|---|---|---|
| statistics_marks | ml_marks | 0.77 | strong |
| python_marks | statistics_marks | 0.73 | strong |
| python_marks | ml_marks | 0.71 | strong |
| attendance_pct | ml_marks | 0.66 | strong |
| attendance_pct | statistics_marks | 0.64 | strong |
| attendance_pct | python_marks | 0.59 | moderate |
| study_hours_week | python_marks | 0.42 | moderate |
| study_hours_week | ml_marks | 0.42 | moderate |

## Group comparisons (one-way ANOVA)

| value | grouped by | eta² | p | highest means |
|---|---|---|---|---|
| statistics_marks | department | 0.054 | 0.017 | CS 64.03, Data Science 60.09, Mathematics 54.42 |
| ml_marks | department | 0.043 | 0.038 | CS 63.03, Data Science 59.33, Mathematics 55.27 |
| attendance_pct | department | 0.040 | 0.052 | CS 82.80, Data Science 80.81, Mathematics 77.78 |
| attendance_pct | semester | 0.020 | 0.221 | 6 82.49, 2 81.50, 4 79.48 |
| ml_marks | semester | 0.018 | 0.257 | 6 62.63, 4 59.44, 2 58.30 |
| python_marks | semester | 0.017 | 0.290 | 6 69.22, 2 65.91, 4 65.61 |

## Charts

![Missing values per column (raw data)](charts/01_missing_values.png)
![Distributions of the numeric columns (cleaned)](charts/02_distributions.png)
![Correlation matrix (Pearson r)](charts/03_correlations.png)
![Most frequent categories](charts/04_categories.png)
![Largest group difference: statistics_marks by department](charts/05_group_difference.png)

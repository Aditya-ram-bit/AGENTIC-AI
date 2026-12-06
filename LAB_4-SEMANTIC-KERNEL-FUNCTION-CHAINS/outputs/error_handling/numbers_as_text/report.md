# Automated EDA report: numbers_as_text

*Generated 06 Dec 2026 09:36 by the Semantic Kernel function chain `full_eda` (Lab 4).*

**numbers_as_text: 8 rows x 2 columns, quality 82/100. Data quality was fair: 82/100 before cleaning (6.25% of cells missing, 0 duplicate rows). 'sales' has 1 outlier (12.5%) outside [117.38, 166.38], e.g. 9999.**

## Key insights

- **[data quality]** Data quality was fair: 82/100 before cleaning (6.25% of cells missing, 0 duplicate rows).
- **[outliers]** 'sales' has 1 outlier (12.5%) outside [117.38, 166.38], e.g. 9999.
- **[data quality]** Problem found: 'sales' holds numbers stored as text; non-numeric values: 'unknown'.
- **[cleaning]** 2 cleaning actions applied; the dataset now has 8 rows, 2 columns and 0 missing values.
- **[distribution]** 'sales' is right-skewed (skewness 2.83): the mean 1370.50 is pulled away from the median 140.
- **[categories]** 'month' has 8 levels; the most common is 'Jan' (12.5%).
- **[group differences]** No significant difference between groups for any numeric column.

## Recommendations

- Use the median for 'sales' or a log transform before modelling.
- Many IQR 'outliers' come from skewed distributions, not errors: check them before removing anything.

## Column profile (raw data)

| column | type | dtype | missing | missing % | unique |
|---|---|---|---|---|---|
| month | categorical | str | 0 | 0.0% | 8 |
| sales | numeric_as_text | str | 1 | 12.5% | 7 |

## Cleaning log

| step | action |
|---|---|
| types | 'sales': text converted to numbers; 1 non-numeric value became missing |
| outliers | flagged 1 row with outliers in 1 column (kept) |
| missing values | 'sales': filled 2 missing values with the median (140) |

## Numeric summary (cleaned data)

| column | n | mean | std | min | median | max | skew | shape |
|---|---|---|---|---|---|---|---|---|
| sales | 8 | 1370.50 | 3486.45 | 120 | 140 | 9999 | 2.83 | right-skewed |

## Charts

![Missing values per column (raw data)](charts/01_missing_values.png)
![Distributions of the numeric columns (cleaned)](charts/02_distributions.png)
![Most frequent categories](charts/04_categories.png)

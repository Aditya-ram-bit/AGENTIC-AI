# Automated EDA report: semicolon_separated

*Generated 06 Dec 2026 09:36 by the Semantic Kernel function chain `full_eda` (Lab 4).*

**semicolon_separated: 5 rows x 3 columns, quality 100/100. 'temperature' has 1 outlier (20.0%) outside [25.25, 35.25], e.g. 24.80.**

## Key insights

- **[outliers]** 'temperature' has 1 outlier (20.0%) outside [25.25, 35.25], e.g. 24.80.
- **[distribution]** 'temperature' is left-skewed (skewness -1.01): the mean 29.72 is pulled away from the median 30.20.
- **[distribution]** 'humidity' is left-skewed (skewness -1.30): the mean 64.60 is pulled away from the median 70.
- **[data quality]** Data quality was good: 100/100 before cleaning (0.0% of cells missing, 0 duplicate rows).
- **[categories]** 'city' has 5 levels; the most common is 'Delhi' (20.0%).
- **[relationships]** No strong linear relationship between the numeric columns (strongest r = -0.04).
- **[group differences]** No significant difference between groups for any numeric column.

## Recommendations

- Many IQR 'outliers' come from skewed distributions, not errors: check them before removing anything.

## Column profile (raw data)

| column | type | dtype | missing | missing % | unique |
|---|---|---|---|---|---|
| city | categorical | str | 0 | 0.0% | 5 |
| temperature | numeric | float64 | 0 | 0.0% | 5 |
| humidity | numeric | int64 | 0 | 0.0% | 5 |

## Cleaning log

| step | action |
|---|---|
| outliers | flagged 1 row with outliers in 1 column (kept) |

## Numeric summary (cleaned data)

| column | n | mean | std | min | median | max | skew | shape |
|---|---|---|---|---|---|---|---|---|
| temperature | 5 | 29.72 | 3.14 | 24.80 | 30.20 | 33.10 | -1.01 | left-skewed |
| humidity | 5 | 64.60 | 15.36 | 40 | 70 | 78 | -1.30 | left-skewed |

## Strongest correlations

| column A | column B | r | strength |
|---|---|---|---|
| temperature | humidity | -0.04 | weak |

## Charts

![Distributions of the numeric columns (cleaned)](charts/02_distributions.png)
![Correlation matrix (Pearson r)](charts/03_correlations.png)
![Most frequent categories](charts/04_categories.png)

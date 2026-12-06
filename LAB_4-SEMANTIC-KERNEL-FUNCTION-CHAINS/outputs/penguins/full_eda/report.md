# Automated EDA report: penguins

*Generated 06 Dec 2026 09:36 by the Semantic Kernel function chain `full_eda` (Lab 4).*

**penguins: 344 rows x 7 columns, quality 98/100. Very strong positive correlation between 'flipper_length_mm' and 'body_mass_g' (r = 0.87). Strong positive correlation between 'bill_length_mm' and 'flipper_length_mm' (r = 0.66).**

## Key insights

- **[relationships]** Very strong positive correlation between 'flipper_length_mm' and 'body_mass_g' (r = 0.87).
- **[relationships]** Strong positive correlation between 'bill_length_mm' and 'flipper_length_mm' (r = 0.66).
- **[group differences]** 'flipper_length_mm' differs by 'species' (large effect, eta² = 0.772, p < 0.001); means: Gentoo 217.02, Chinstrap 195.82, Adelie 190.
- **[group differences]** 'bill_length_mm' differs by 'species' (large effect, eta² = 0.704, p < 0.001); means: Chinstrap 48.83, Gentoo 47.48, Adelie 38.83.
- **[group differences]** 'bill_depth_mm' differs by 'species' (large effect, eta² = 0.675, p < 0.001); means: Chinstrap 18.42, Adelie 18.34, Gentoo 15.00.
- **[group differences]** 'body_mass_g' differs by 'species' (large effect, eta² = 0.664, p < 0.001); means: Gentoo 5067.74, Chinstrap 3733.09, Adelie 3702.96.
- **[cleaning]** 5 cleaning actions applied; the dataset now has 344 rows, 7 columns and 0 missing values.
- **[relationships]** Moderate positive correlation between 'bill_length_mm' and 'body_mass_g' (r = 0.59).
- **[relationships]** Moderate negative correlation between 'bill_depth_mm' and 'flipper_length_mm' (r = -0.58).
- **[relationships]** Moderate negative correlation between 'bill_depth_mm' and 'body_mass_g' (r = -0.47).
- **[data quality]** Data quality was good: 98/100 before cleaning (0.79% of cells missing, 0 duplicate rows).
- **[categories]** 'species' has 3 levels; the most common is 'Adelie' (44.2%).
- **[categories]** 'island' has 3 levels; the most common is 'Biscoe' (48.8%).
- **[categories]** 'sex' has 2 levels; the most common is 'MALE' (52.0%).

## Recommendations

- 'flipper_length_mm' and 'body_mass_g' are closely related (r = 0.87): one could predict the other with regression, but avoid using both as features in the same linear model.

## Column profile (raw data)

| column | type | dtype | missing | missing % | unique |
|---|---|---|---|---|---|
| species | categorical | str | 0 | 0.0% | 3 |
| island | categorical | str | 0 | 0.0% | 3 |
| bill_length_mm | numeric | float64 | 2 | 0.6% | 164 |
| bill_depth_mm | numeric | float64 | 2 | 0.6% | 80 |
| flipper_length_mm | numeric | float64 | 2 | 0.6% | 55 |
| body_mass_g | numeric | float64 | 2 | 0.6% | 94 |
| sex | categorical | str | 11 | 3.2% | 2 |

## Cleaning log

| step | action |
|---|---|
| missing values | 'bill_length_mm': filled 2 missing values with the median (44.45) |
| missing values | 'bill_depth_mm': filled 2 missing values with the median (17.30) |
| missing values | 'flipper_length_mm': filled 2 missing values with the median (197) |
| missing values | 'body_mass_g': filled 2 missing values with the median (4050) |
| missing values | 'sex': filled 11 missing values with the most frequent value ('MALE') |

## Numeric summary (cleaned data)

| column | n | mean | std | min | median | max | skew | shape |
|---|---|---|---|---|---|---|---|---|
| bill_length_mm | 344 | 43.93 | 5.44 | 32.10 | 44.45 | 59.60 | 0.05 | roughly symmetric |
| bill_depth_mm | 344 | 17.15 | 1.97 | 13.10 | 17.30 | 21.50 | -0.14 | roughly symmetric |
| flipper_length_mm | 344 | 200.89 | 14.02 | 172 | 197 | 231 | 0.35 | roughly symmetric |
| body_mass_g | 344 | 4200.87 | 799.70 | 2700 | 4050 | 6300 | 0.47 | roughly symmetric |

## Strongest correlations

| column A | column B | r | strength |
|---|---|---|---|
| flipper_length_mm | body_mass_g | 0.87 | very strong |
| bill_length_mm | flipper_length_mm | 0.66 | strong |
| bill_length_mm | body_mass_g | 0.59 | moderate |
| bill_depth_mm | flipper_length_mm | -0.58 | moderate |
| bill_depth_mm | body_mass_g | -0.47 | moderate |
| bill_length_mm | bill_depth_mm | -0.23 | weak |

## Group comparisons (one-way ANOVA)

| value | grouped by | eta² | p | highest means |
|---|---|---|---|---|
| flipper_length_mm | species | 0.772 | < 0.001 | Gentoo 217.02, Chinstrap 195.82, Adelie 190 |
| bill_length_mm | species | 0.704 | < 0.001 | Chinstrap 48.83, Gentoo 47.48, Adelie 38.83 |
| bill_depth_mm | species | 0.675 | < 0.001 | Chinstrap 18.42, Adelie 18.34, Gentoo 15.00 |
| body_mass_g | species | 0.664 | < 0.001 | Gentoo 5067.74, Chinstrap 3733.09, Adelie 3702.96 |
| bill_depth_mm | island | 0.398 | < 0.001 | Torgersen 18.41, Dream 18.34, Biscoe 15.88 |
| body_mass_g | island | 0.391 | < 0.001 | Biscoe 4712.05, Torgersen 3712.98, Dream 3712.90 |

## Charts

![Missing values per column (raw data)](charts/01_missing_values.png)
![Distributions of the numeric columns (cleaned)](charts/02_distributions.png)
![Correlation matrix (Pearson r)](charts/03_correlations.png)
![Most frequent categories](charts/04_categories.png)
![Largest group difference: flipper_length_mm by species](charts/05_group_difference.png)

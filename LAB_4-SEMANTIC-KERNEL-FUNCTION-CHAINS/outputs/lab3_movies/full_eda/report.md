# Automated EDA report: lab3_movies

*Generated 06 Dec 2026 09:36 by the Semantic Kernel function chain `full_eda` (Lab 4).*

**lab3_movies: 9,742 rows x 7 columns, quality 100/100. 'num_ratings' has 1,179 outliers (12.1%) outside [-11, 21], e.g. 22, 23, 24. 'n_genres' differs by 'main_genre' (large effect, eta² = 0.362, p < 0.001); means: Adventure 3.28, Action 3.25, Animation 2.85.**

## Key insights

- **[outliers]** 'num_ratings' has 1,179 outliers (12.1%) outside [-11, 21], e.g. 22, 23, 24.
- **[group differences]** 'n_genres' differs by 'main_genre' (large effect, eta² = 0.362, p < 0.001); means: Adventure 3.28, Action 3.25, Animation 2.85.
- **[cleaning]** 3 cleaning actions applied; the dataset now has 9,742 rows, 7 columns and 0 missing values.
- **[distribution]** 'year' is left-skewed (skewness -1.43): the mean 1994.62 is pulled away from the median 1999.
- **[distribution]** 'num_ratings' is right-skewed (skewness 5.25): the mean 10.35 is pulled away from the median 3.
- **[outliers]** 'year' has 591 outliers (6.1%) outside [1958, 2038], e.g. 1902, 1903, 1908.
- **[outliers]** 'mean_rating' has 263 outliers (2.7%) outside [1.13, 5.58], e.g. 0.50, 0.75, 0.80.
- **[group differences]** 'mean_rating' differs by 'main_genre' (medium effect, eta² = 0.062, p < 0.001); means: Film-Noir 3.86, Documentary 3.79, Animation 3.57.
- **[group differences]** 'year' differs by 'main_genre' (small effect, eta² = 0.036, p < 0.001); means: Documentary 2002.23, Action 1998.29, Thriller 1997.49.
- **[group differences]** 'num_ratings' differs by 'main_genre' (small effect, eta² = 0.034, p < 0.001); means: Mystery 20.33, Action 16.76, Adventure 15.84.
- **[data quality]** Data quality was good: 100/100 before cleaning (0.1% of cells missing, 0 duplicate rows).
- **[data quality]** movie_id identified as an ID column and left out of the statistics.
- **[categories]** 'main_genre' has 18 levels; the most common is 'Comedy' (28.9%).
- **[relationships]** No strong linear relationship between the numeric columns (strongest r = 0.19).

## Recommendations

- Use the median for 'num_ratings' or a log transform before modelling.
- Many IQR 'outliers' come from skewed distributions, not errors: check them before removing anything.

## Column profile (raw data)

| column | type | dtype | missing | missing % | unique |
|---|---|---|---|---|---|
| movie_id | identifier | int64 | 0 | 0.0% | 9742 |
| title | text | str | 0 | 0.0% | 9461 |
| year | numeric | float64 | 13 | 0.1% | 106 |
| main_genre | categorical | str | 34 | 0.3% | 18 |
| n_genres | numeric | int64 | 0 | 0.0% | 10 |
| num_ratings | numeric | int64 | 0 | 0.0% | 178 |
| mean_rating | numeric | float64 | 18 | 0.2% | 1067 |

## Cleaning log

| step | action |
|---|---|
| outliers | flagged 1,992 rows with outliers in 4 columns (kept) |
| missing values | 'year': filled 13 missing values with the median (1999) |
| missing values | 'main_genre': filled 34 missing values with the most frequent value ('Comedy') |
| missing values | 'mean_rating': filled 18 missing values with the median (3.42) |

## Numeric summary (cleaned data)

| column | n | mean | std | min | median | max | skew | shape |
|---|---|---|---|---|---|---|---|---|
| year | 9742 | 1994.62 | 18.52 | 1902 | 1999 | 2018 | -1.43 | left-skewed |
| n_genres | 9742 | 2.26 | 1.13 | 0 | 2 | 10 | 0.77 | roughly symmetric |
| num_ratings | 9742 | 10.35 | 22.38 | 0 | 3 | 329 | 5.25 | right-skewed |
| mean_rating | 9742 | 3.26 | 0.87 | 0.50 | 3.42 | 5 | -0.63 | roughly symmetric |

## Strongest correlations

| column A | column B | r | strength |
|---|---|---|---|
| n_genres | num_ratings | 0.19 | weak |
| num_ratings | mean_rating | 0.13 | weak |
| year | mean_rating | -0.11 | weak |
| year | n_genres | 0.04 | weak |
| year | num_ratings | -0.00 | weak |
| n_genres | mean_rating | 0 | weak |

## Group comparisons (one-way ANOVA)

| value | grouped by | eta² | p | highest means |
|---|---|---|---|---|
| n_genres | main_genre | 0.362 | < 0.001 | Adventure 3.28, Action 3.25, Animation 2.85 |
| mean_rating | main_genre | 0.062 | < 0.001 | Film-Noir 3.86, Documentary 3.79, Animation 3.57 |
| year | main_genre | 0.036 | < 0.001 | Documentary 2002.23, Action 1998.29, Thriller 1997.49 |
| num_ratings | main_genre | 0.034 | < 0.001 | Mystery 20.33, Action 16.76, Adventure 15.84 |

## Charts

![Missing values per column (raw data)](charts/01_missing_values.png)
![Distributions of the numeric columns (cleaned)](charts/02_distributions.png)
![Correlation matrix (Pearson r)](charts/03_correlations.png)
![Most frequent categories](charts/04_categories.png)
![Largest group difference: n_genres by main_genre](charts/05_group_difference.png)

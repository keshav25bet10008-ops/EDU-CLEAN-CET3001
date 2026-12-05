# EDU-CLEAN Methodology

## Aim

To identify, analyse and handle missing values and outliers in an educational dataset using suitable preprocessing methods, then evaluate how these choices affect dataset characteristics.

## Apparatus

- Python 3.13
- Pandas and NumPy for data handling
- SciPy and scikit-learn for statistical and machine-learning utilities
- Matplotlib for generated figures
- pytest for synthetic unit and integration tests
- UCI Open University Learning Analytics Dataset (OULAD)
- Windows, Linux or macOS computer with sufficient disk space and memory for the extracted OULAD tables

## Data preparation

The pipeline validates the seven expected OULAD source tables before processing. `studentVle.csv` is read in chunks (500,000 rows in the verified run). Raw source files are not modified. Their SHA-256 checksums are captured before and after execution.

## Missingness concepts

- **MCAR:** missingness is independent of observed and unobserved values.
- **MAR:** missingness may depend on observed variables.
- **MNAR:** missingness depends on the missing value itself or on unobserved information.

EDU-CLEAN simulates MCAR and MAR masks on originally observed assessment scores. This is a controlled recovery test and does not diagnose the natural missingness mechanism of OULAD.

## Imputation methods

1. Mean: arithmetic average of available donor scores.
2. Median: median of available donor scores.
3. Assessment-wise median: same-assessment median, with fallback to module/presentation/assessment-type median and then the overall benchmark median.
4. KNN: five nearest donors within the same assessment, based on `log1p` pre-deadline click totals. If engagement or donor sufficiency is unavailable, the method records a fallback to the assessment-wise median.

Only initially observed scores within `[0, 100]` are masked. Natural missing scores remain missing. Non-submissions without an assessment row are not converted into estimated marks.

## Controlled masking design

- Benchmarks: TMA+CMA and Exam separately.
- Mechanisms: MCAR and simulated MAR.
- Rates: 5%, 10%, 20%.
- Seeds: 42, 43, 44, 45, 46.
- MAR weighting: lower pre-deadline engagement receives higher masking probability; assessment deadlines that are absent are not fabricated.

The primary benchmark is retrospective post-hoc preprocessing: donors are unmasked observed scores from the same assessment. A submission-order sensitivity analysis uses earlier `date_submitted` records only; this is a proxy, not verified score availability. Metrics are compared only within the same experiment when eligible donor sets differ.

## Imputation evaluation

For true score `y` and imputed score `ŷ`:

\[
MAE = \frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|
\]

\[
RMSE = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}
\]

Bias is the mean signed error. Distribution comparison measures are also recorded. A lower MAE or RMSE indicates better recovery for that metric and experiment; no single metric establishes universal superiority.

## Outlier analysis

VLE activity is aggregated into `TotalClicks` per student, module and presentation. Detectors operate on raw totals and on `log1p(TotalClicks)`:

- Z-score flags: `|Z| > 3`.
- Modified Z-score flags: `|MZ| > 3.5`, using median absolute deviation (MAD).
- IQR comparison: values outside the 1.5-IQR fences.

If MAD is zero, Modified Z-score is marked not computable rather than dividing by zero.

## Injected-anomaly evaluation

Positive TotalClicks values are artificially modified in two directions:

- HIGH: multiply by a factor drawn from 5 to 20.
- LOW: multiply by a factor drawn from 0.05 to 0.20.

Injection rates are 1%, 2% and 5%, with five seeds. Precision, recall and F1 measure recovery of the injected anomalies on the injected side of the group median. These are not verified natural-outlier accuracy metrics.

## Primary handling policy

Natural outliers are flagged with explanations. The primary workflow does not delete or overwrite them. Winsorisation, Tukey capping and removal are reported only as sensitivity scenarios to illustrate their effect on the distribution.

## Ethics and limitations

The data are educational records. Public outputs are data-minimised: row-level derived files containing student identifiers are withheld from this repository. No demographic attributes are used as imputation predictors, and a complete demographic fairness audit was not performed. Preserve the dataset's attribution and do not attempt to identify students.

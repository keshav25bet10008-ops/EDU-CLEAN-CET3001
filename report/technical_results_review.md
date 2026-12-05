# EDU-CLEAN - Verified OULAD Milestone 2 Results Review

**Course:** CET3001 - Educational Data Mining and Learning Analytics  
**Practical:** 2 - Data Preprocessing for Missing Data and Outliers  
**Dataset:** Open University Learning Analytics Dataset (OULAD), UCI dataset 349  
**Run ID:** `20261205T102613Z_08712dca`  
**Execution date:** 5 December 2026  
**Status:** Real-data run completed; technical integrity checks passed. This document is a technical review source for the final academic report.

## 1. Verification status

The full Milestone 2 pipeline completed with status `COMPLETED` in 120.3 seconds. All seven required CSV files passed the schema check. The run recorded SHA-256 hashes for all seven raw files before and after processing; every before/after hash matched. The run manifest contains 13 output hashes, all independently recomputed and verified. No experiments were skipped or failed.

The independent synthetic test suite passed **25/25 tests**. These tests verify code paths; they are not experimental evidence. All numerical results below are from the uploaded original OULAD files.

Additional integrity checks confirmed:

- 8 table CSVs contain the same `run_id`.
- All 1,080 imputation metric rows have exact requested masking counts.
- Every produced imputed value is within the configured 0-100 score range.
- The processed assessment file contains 173 naturally missing scores and 173 corresponding missingness indicators; natural missing scores remain missing.
- 180 injection-metric records were produced (two directions x three injection rates x five seeds x six detectors).

## 2. Dataset and preparation

| Table | Rows / records used |
|---|---:|
| `courses.csv` | 22 |
| `assessments.csv` | 206 |
| `vle.csv` | 6,364 |
| `studentInfo.csv` | 32,593 |
| `studentRegistration.csv` | 32,593 |
| `studentAssessment.csv` | 173,912 |
| `studentVle.csv` | 10,655,280 |

The analysis joined assessments and student information to the score records. There were 0 score values coerced to missing, 0 scores outside [0,100], and 0 score rows without a matching assessment. The analysis contained 168,780 eligible TMA/CMA scores and 4,959 eligible Exam scores. There were 2,865 assessment-score rows with an unknown assessment deadline; no deadline was fabricated for these rows.

`studentVle.csv` was processed in chunks of 500,000 rows. The outlier analysis produced 29,228 observed student-module-presentation TotalClicks records across 22 groups. A separate key check found 3,365 `studentInfo` student-module-presentation records without a matching VLE interaction record. These were not assigned invented zero-click values.

## 3. Natural missingness profile

| File / column | Rows | Missing | Missing % |
|---|---:|---:|---:|
| `assessments.csv` / `date` | 206 | 11 | 5.3398% |
| `vle.csv` / `week_from` | 6,364 | 5,243 | 82.3853% |
| `vle.csv` / `week_to` | 6,364 | 5,243 | 82.3853% |
| `studentInfo.csv` / `imd_band` | 32,593 | 1,111 | 3.4087% |
| `studentRegistration.csv` / `date_registration` | 32,593 | 45 | 0.1381% |
| `studentRegistration.csv` / `date_unregistration` | 32,593 | 22,521 | 69.0977% |
| `studentAssessment.csv` / `score` | 173,912 | 173 | 0.0995% |

### Assessment score missingness

All 173 naturally missing `score` values occur in TMA records: 173 of 98,426 TMA rows (0.1758%). CMA has 0 missing scores among 70,527 rows; Exam has 0 missing scores among 4,959 rows. By `is_banked`, 172 missing values are in non-banked records (172 of 172,003; 0.1000%) and 1 is in a banked record (1 of 1,909; 0.0524%). The naturally missing values were retained as missing in the processed data and were not treated as ground-truth targets for imputation scoring.

### Structural/context fields

- The 11 missing `assessments.date` values are all Exam assessment records (11 of 24 Exam assessments). They were not assigned artificial deadlines. The corresponding 2,865 score rows have unavailable pre-deadline engagement.
- `vle.week_from` and `vle.week_to` are planned-use week metadata for VLE materials. Their missing counts are both 5,243. Missingness varies substantially by `activity_type`; these fields were not used as imputation targets and were not filled.
- The OULAD data dictionary says `date_unregistration` is empty for students who completed a course and gives `Withdrawal` as the expected final-result category for unregistered students. A cross-check against the actual `final_result` values found 22,521 missing dates: 22,428 rows have a result other than `Withdrawn`, but 93 are labelled `Withdrawn` despite the missing date. Conversely, 9 non-missing unregistration dates have `final_result = Fail`. Therefore a missing date alone is not a perfect withdrawal indicator in the supplied data. No dates were imputed; preserve the original field and use `final_result` for any withdrawal classification, while flagging the 102 inconsistent records for review.

## 4. Imputation experiment design

Only originally observed scores within [0,100] were eligible for artificial masking. The main benchmark combines TMA and CMA; Exam was evaluated separately. Methods were mean, median, assessment-wise median (assessment -> module/presentation/type -> overall fallback), and KNN using five neighbours on log1p pre-deadline VLE clicks. Demographic variables were not used as imputation predictors.

The design used MCAR and simulated MAR at 5%, 10%, and 20%, with seeds 42-46. MAR increased masking weights for lower pre-deadline engagement using `exp(-gamma * (r - 0.5))`, where gamma = 2 and r is the within-assessment engagement percentile. Mask counts were exact. This simulated MAR mechanism is a stress-test design; it does not establish the natural missingness mechanism in OULAD.

The primary benchmark is retrospective post-hoc cleaning: donors are all unmasked observed scores from the same assessment, not restricted by submission time. Only engagement strictly before the assessment deadline is used. A separate submission-order sensitivity experiment restricts donors to earlier `date_submitted` records. This is a proxy for submission order, not proof of when scores became available. Metrics are compared only within the same experiment because imputable target subsets can differ.

The run completed 60 imputation configurations: 2 benchmarks x 2 mechanisms x 3 rates x 5 seeds. MAE, RMSE, bias, and distribution-comparison metrics were recorded. Means below are arithmetic averages of the six benchmark/mechanism/rate configuration means, each based on five seeds; they are not pooled across all individual masked scores.

## 5. Imputation results

### Primary retrospective benchmark - all records stratum

| Benchmark | Method | Mean MAE | Mean RMSE | Mean bias |
|---|---|---:|---:|---:|
| TMA + CMA | Assessment-wise median | **13.101** | 19.181 | +5.709 |
| TMA + CMA | KNN | 13.816 | **18.395** | **+0.029** |
| TMA + CMA | Mean | 14.668 | 19.170 | +1.332 |
| TMA + CMA | Median | 14.584 | 19.769 | +5.075 |
| Exam | Assessment-wise median | **16.738** | **20.326** | +1.803 |
| Exam | KNN | 17.008 | 20.714 | +0.699 |
| Exam | Mean | 17.252 | 20.592 | +0.279 |
| Exam | Median | 17.252 | 20.652 | +1.668 |

Assessment-wise median had the lowest average MAE in both benchmarks. KNN had the lowest average RMSE and bias for TMA/CMA, but its MAE was higher than assessment-wise median. For Exam, assessment-wise median had the lowest average MAE and RMSE. These results show that method preference depends on the chosen error criterion and benchmark; no method should be described as universally best.

The KNN primary method used the assessment-wise median fallback when target engagement was unavailable. Across primary runs, 9,865 KNN targets used this fallback because pre-deadline engagement was unavailable.

### Submission-order sensitivity proxy

| Benchmark | Method | Mean MAE | Mean RMSE |
|---|---|---:|---:|
| TMA + CMA | Assessment median, submission-order proxy | 13.667 | 20.093 |
| TMA + CMA | KNN, submission-order proxy | 13.692 | 18.823 |
| Exam | Assessment median, submission-order proxy | 17.345 | 20.922 |
| Exam | KNN, submission-order proxy | 17.472 | 21.133 |

There were 664 targets with no usable earlier donor in the submission-order proxy for each sensitivity method, summed over its runs. KNN also fell back when the earlier donor pool was too small or engagement was unavailable. These metrics are not directly comparable to the primary metrics because the imputable target subsets differ.

## 6. Outlier results

TotalClicks was calculated per student, module and presentation. All 22 module-presentation groups met the minimum group size; 29,228 records were analysed. The observed raw TotalClicks distribution had mean 1,355.04, median 739.50, standard deviation 1,733.55, minimum 1, maximum 24,139, skewness 2.94 and excess kurtosis 14.17.

Natural flags (method-specific counts; counts overlap):

| Detector | Flagged rows |
|---|---:|
| Z-score, raw | 481 |
| Modified Z-score, raw | 1,238 |
| Z-score, log1p | 462 |
| Modified Z-score, log1p | 945 |
| IQR, raw | 1,489 |
| IQR, log1p | 1,332 |

The combined Z/Modified-Z explanation classes were: 27,038 not flagged; 1,245 high, raw-scale-only/skew-driven; 944 low, log1p-scale-only; and 1 high robust extreme. IQR flags are separate and are not included in those class totals.

### Injected-anomaly recovery

Artificial anomalies were injected into positive TotalClicks values at 1%, 2%, and 5%, using HIGH multipliers sampled from 5-20 and LOW multipliers sampled from 0.05-0.20. Five seeds were used. Metrics are injected-anomaly recovery metrics, not verified natural-outlier accuracy. The table gives mean F1 across the three rates and five seeds; the per-rate values are in `outlier_method_comparison.csv`.

| Detector | HIGH mean F1 | LOW mean F1 |
|---|---:|---:|
| Z-score, raw | **0.505** | No low-side flags; recall 0 |
| Modified Z-score, raw | 0.409 | No low-side flags; recall 0 |
| IQR, raw | 0.386 | No low-side flags; recall 0 |
| IQR, log1p | 0.354 | **0.117** |
| Modified Z-score, log1p | 0.101 | 0.100 |
| Z-score, log1p | 0.055 | 0.077 |

The detectors recovered high injected anomalies more effectively than low injected anomalies. Raw-scale detectors produced no low-side flags in the low-injection runs; their precision and F1 are undefined where there were no predicted positives, and recall was zero. Log1p detectors found some low-side injections but with low F1. This is evidence that detector behaviour is sensitive to distribution shape and direction; it is not proof that naturally low-engagement students are erroneous observations.

### Handling sensitivity

No genuine observation was deleted or overwritten. The comparison table evaluated hypothetical handling scenarios:

| Scenario | Values changed/removed | Mean change | SD change |
|---|---:|---:|---:|
| Original | 0 | 0% | 0% |
| Group p1/p99 winsorisation | 556 changed | -1.83% | -7.41% |
| Tukey capping on log1p scale | 24,218 changed | -0.07% | -0.61% |
| Remove flagged (sensitivity only) | 2,190 removed | -9.80% | -18.83% |

These are sensitivity scenarios only. In particular, Tukey capping on the log1p scale changed many lower-tail values, so it should not be proposed as an automatic cleaning rule. The removal scenario demonstrates that deleting flagged rows would materially change the distribution.

## 7. Limitations and ethical considerations

1. The MCAR and MAR masks are artificial and provide known ground truth for method comparison; they do not prove the mechanism behind natural missing data.
2. Only 173 naturally missing scores were present; the 5-20% masking rates were simulated on observed, in-range scores.
3. The submission-order experiment is a proxy and does not verify score publication/availability times.
4. Injected anomaly metrics assess only the specified artificial multipliers and should not be generalized to all natural anomalies.
5. Only students with an observed VLE record were included in TotalClicks analysis; 3,365 student-module-presentation records without a VLE row were not converted to zero clicks.
6. No demographic variables were used as imputation predictors. A full demographic-group fairness audit was not performed in this run; it remains future work.
7. OULAD contains anonymised student identifiers and educational records. Preserve dataset attribution and avoid publishing any non-public student information or joining external identifying data.

## 8. Conclusion points carried into the formal practical report

The following evidence-based points are carried into the formal practical report conclusion:

- The pipeline successfully validated and processed all seven OULAD tables without changing raw source files.
- Assessment-wise median achieved the lowest average MAE for both TMA/CMA and Exam; KNN achieved lower RMSE for TMA/CMA, illustrating a trade-off between absolute and squared error.
- Outlier detectors were more effective for high injected anomalies than low injected anomalies; no single threshold/scale dominated every scenario.
- The raw TotalClicks distribution was strongly right-skewed; automatic deletion/capping is not justified by statistical flags alone.
- Natural missingness semantics matter: absent scores, missing exam dates, missing VLE week metadata and missing unregistration dates should not be treated as interchangeable.

The formal Practical-2 PDF includes a conclusion based on these verified numerical results. The team should still check that the interpretation matches the experiment scope before submission.

## 9. Output locations

The verified run is stored under:

`outputs/real_oulad/run_20261205T102613Z_08712dca/`

The original source data is stored as `data/oulad.zip`; extracted `data/raw/*.csv` files are local-only and excluded from normal Git commits. The run manifest is the integrity record for this execution.

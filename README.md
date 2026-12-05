# EDU-CLEAN

### Student Data Preprocessing and Quality Analysis

**EDU-CLEAN** is an educational data-preprocessing project developed for **CET3001 — Educational Data Mining and Learning Analytics** at **VIT Bhopal University**. It studies missing values and unusual learning-activity observations in the Open University Learning Analytics Dataset (OULAD), with emphasis on context-aware treatment, controlled evaluation and reproducibility.

| Project information | Details |
|---|---|
| Practical | 2 — Data Preprocessing for Missing Data and Outliers |
| Prepared by | Keshav Hardainiya |
| Dataset | [Open University Learning Analytics Dataset (OULAD)](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset) |
| Implementation | Python |
| Source-code licence | MIT |
| Dataset licence | CC BY 4.0 |

> **Scope.** Natural missing values are interpreted in context and preserved where their meaning is structural or unknown. Imputation accuracy is evaluated by masking values that were originally observed. Outlier detectors are also tested against controlled injected anomalies; these tests are not presented as ground truth for naturally unusual student behaviour.

## Aim

To identify, analyse and handle missing values and outliers in educational data using mean, median, assessment-wise and K-nearest-neighbour imputation, together with Z-score and Modified Z-score analysis, and to evaluate how preprocessing affects dataset characteristics.

## Dataset

OULAD contains linked tables describing courses, students, assessments, registrations and interactions with a Virtual Learning Environment (VLE). The validated run used the following seven source tables:

| Source table | Rows | Role in the analysis |
|---|---:|---|
| `courses.csv` | 22 | Module and presentation identifiers |
| `assessments.csv` | 206 | Assessment types, weights and deadlines |
| `vle.csv` | 6,364 | VLE resource metadata |
| `studentInfo.csv` | 32,593 | Student context and final outcomes |
| `studentRegistration.csv` | 32,593 | Registration and unregistration dates |
| `studentAssessment.csv` | 173,912 | Assessment submissions and scores |
| `studentVle.csv` | 10,655,280 | Daily VLE interactions |

The compressed source archive is retained as `data/oulad.zip`. The extracted `studentVle.csv` is over 430 MB and is not stored in the repository as a separate file. Dataset citation and licence details are provided below.

## Analysis

### Missing-data treatment

Missingness is treated according to field meaning rather than filled indiscriminately. For example, a missing unregistration date is not an ordinary missing measurement, and an absent assessment submission is not converted into an estimated score. Categorical fields are not passed to numerical mean/median imputation.

The natural missingness profile from the validated run was:

| Table / column | Missing values | Missing % |
|---|---:|---:|
| `assessments.date` | 11 / 206 | 5.3398% |
| `vle.week_from` | 5,243 / 6,364 | 82.3853% |
| `vle.week_to` | 5,243 / 6,364 | 82.3853% |
| `studentInfo.imd_band` | 1,111 / 32,593 | 3.4087% |
| `studentRegistration.date_registration` | 45 / 32,593 | 0.1381% |
| `studentRegistration.date_unregistration` | 22,521 / 32,593 | 69.0977% |
| `studentAssessment.score` | 173 / 173,912 | 0.0995% |

All 173 naturally missing assessment scores were in TMA records. They remained missing in the processed data and were excluded from known-ground-truth recovery targets. Records with no assessment-submission row were not turned into marks.

### Imputation experiment

Only originally observed scores in the inclusive range `[0, 100]` were eligible for controlled masking. TMA/CMA and Exam were evaluated separately. The compared methods were:

1. Mean imputation.
2. Median imputation.
3. Assessment-wise median, with documented group-level fallbacks.
4. KNN using pre-deadline VLE engagement within the same assessment, with a recorded median fallback when engagement or donor information was insufficient.

MCAR and simulated MAR masking were evaluated at 5%, 10% and 20%, using seeds `42`–`46`. The primary benchmark is retrospective, post-hoc imputation: unmasked scores from the same assessment may act as donors regardless of submission date. A separate submission-order analysis is explicitly treated as a proxy, not proof of score-release timing.

### Outlier experiment

VLE interactions were aggregated as `TotalClicks` per student, module and presentation. Z-score (`|Z| > 3`), Modified Z-score (`|MZ| > 3.5`) and IQR fences (`1.5 × IQR`) were compared on raw and `log1p` scales. High- and low-side anomalies were injected with known labels to evaluate detector recovery. Natural unusual observations were flagged for review rather than automatically removed.

## Verified real-data run

The full pipeline completed on **5 December 2026**.

| Verification | Result |
|---|---:|
| OULAD source schemas validated | 7 / 7 |
| Imputation configurations completed | 60 |
| Outlier-injection configurations completed | 30 |
| Skipped or failed experiments | 0 |
| Original source hashes unchanged | 7 / 7 |
| Synthetic automated tests | 25 / 25 passed |

The tests use synthetic fixtures to check implementation behaviour; the statistics below were calculated from the uploaded OULAD data.

### Imputation results

Mean MAE, RMSE and bias across the primary experiment configuration means (each based on five seeds):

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

Assessment-wise median had the lowest average MAE in both benchmarks. KNN had the lowest average RMSE and near-zero average bias for TMA/CMA. No method was best on every metric.

### Outlier results

The observed VLE analysis contained 29,228 student–module–presentation activity records across 22 groups. Raw `TotalClicks` had mean 1,355.04, median 739.50, standard deviation 1,733.55, maximum 24,139 and skewness 2.94.

| Detector | Natural flags |
|---|---:|
| Z-score, raw | 481 |
| Modified Z-score, raw | 1,238 |
| Z-score, `log1p` | 462 |
| Modified Z-score, `log1p` | 945 |
| IQR, raw | 1,489 |
| IQR, `log1p` | 1,332 |

Counts overlap across methods and must not be summed as unique students. In the controlled injection experiment, raw Z-score produced the highest mean F1 for high-side anomalies (0.505). Low-side recovery was weak; the best reported mean F1 was 0.117 with IQR on the `log1p` scale. These figures describe the specified injection design, not general natural-outlier accuracy.

## Figures and detailed evidence

- [Before/after distributions](outputs/real_oulad/run_20261205T102613Z_08712dca/figures/before_after_distributions.png)
- [Missingness heatmap](outputs/real_oulad/run_20261205T102613Z_08712dca/figures/missingness_heatmap.png)
- [Experiment log](outputs/real_oulad/run_20261205T102613Z_08712dca/milestone2_experiment_log.md)
- [Run manifest](outputs/real_oulad/run_20261205T102613Z_08712dca/run_manifest.json)
- [Technical results review](report/technical_results_review.md)

## Reproducibility

The analysis can be reproduced from the compressed dataset and source code. Environment creation, dataset extraction, test execution and the analysis command are documented in **[Reproducibility Guide](docs/reproducibility.md)**. The published run is retained under `outputs/real_oulad/` for inspection.

## Data protection and limitations

- Source CSVs are treated as read-only and their SHA-256 hashes are checked before and after processing.
- The large VLE table is profiled in chunks.
- Natural missing scores remain missing; controlled masked values are distinguished from natural missingness.
- No zero-click student records are invented for students without a VLE interaction row.
- Banked and non-banked records are reported as metric strata; donor pools were not independently trained by bank status.
- Injected-anomaly metrics apply only to the selected artificial multipliers and rates.
- Public derived outputs are aggregated. Row-level derived exports containing student identifiers are withheld; see [`PUBLICATION_SCOPE.md`](PUBLICATION_SCOPE.md).
- A complete demographic fairness audit was not performed.

## Practical report

The academic report follows the required **Aim → Apparatus → Methodology → Result → Conclusion** structure and includes the dataset description, algorithms, architecture, experiment results, figures and references.

**[Open the Practical 2 report (PDF)](report/EDU_CLEAN_Practical2_Report.pdf)**

## Attribution and licences

**Dataset:** Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2015). *Open University Learning Analytics dataset* [Dataset]. UCI Machine Learning Repository. [https://doi.org/10.24432/C5KK69](https://doi.org/10.24432/C5KK69).

Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open University Learning Analytics dataset. *Scientific Data*, 4, 170171. [https://doi.org/10.1038/sdata.2017.171](https://doi.org/10.1038/sdata.2017.171).

OULAD is distributed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**. The original EDU-CLEAN source code is licensed under the **MIT License**. These licences apply separately; the MIT licence does not replace the dataset's attribution terms.

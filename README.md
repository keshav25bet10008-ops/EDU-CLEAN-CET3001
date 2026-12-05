# EDU-CLEAN — Student Data Preprocessing and Quality Analysis System

[![Python](https://img.shields.io/badge/Python-3.13-blue.svg)](https://www.python.org/)
[![Code License: MIT](https://img.shields.io/badge/Code%20License-MIT-green.svg)](LICENSE)
[![Dataset License: CC BY 4.0](https://img.shields.io/badge/Dataset%20License-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)

**Course:** CET3001 — Educational Data Mining and Learning Analytics  
**Practical:** 2 — Data Preprocessing for Missing Data and Outliers  
**Institution:** VIT Bhopal University  
**Project lead:** Keshav Hardainiya  
**Dataset:** [Open University Learning Analytics Dataset (OULAD), UCI dataset 349](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset)

> EDU-CLEAN investigates missing educational data and unusual learning-activity observations. It compares imputation methods using controlled, known-ground-truth masking experiments and evaluates outlier detectors with explicitly injected high- and low-side anomalies. Natural missing values and valid extreme observations are preserved rather than automatically overwritten or deleted.

## Table of contents

- [Aim](#aim)
- [Main capabilities](#main-capabilities)
- [Dataset](#dataset)
- [Methodology](#methodology)
- [Verified real-data run](#verified-real-data-run)
- [Repository structure](#repository-structure)
- [Setup and execution](#setup-and-execution)
- [Published outputs](#published-outputs)
- [Reproducibility and data safeguards](#reproducibility-and-data-safeguards)
- [Limitations](#limitations)
- [Report](#report)
- [Attribution and licensing](#attribution-and-licensing)
- [GitHub publishing](#github-publishing)

## Aim

To identify, analyse and handle missing values and outliers in an educational dataset using appropriate preprocessing techniques, including mean and median imputation, assessment-wise and K-nearest-neighbour imputation, Z-score and Modified Z-score analysis, and to evaluate how preprocessing affects data characteristics and subsequent analysis.

## Main capabilities

- Validate the expected schemas of all seven OULAD CSV tables.
- Profile missing values, including column-level and selected contextual patterns.
- Preserve natural missing assessment scores and distinguish them from values deliberately hidden for controlled experiments.
- Compare mean, median, assessment-wise median and KNN imputation.
- Simulate MCAR and MAR masking at 5%, 10% and 20%, using five fixed seeds.
- Evaluate imputation with MAE, RMSE, bias and distribution-comparison measures.
- Aggregate VLE interactions into student–module–presentation click totals.
- Detect unusual observations using Z-score, Modified Z-score and IQR on raw and `log1p` scales.
- Evaluate detectors against controlled high- and low-side injected anomalies.
- Produce reproducible CSV tables, charts, an experiment log and a run manifest.
- Preserve raw data and flag unusual records rather than automatically deleting them.

## Dataset

EDU-CLEAN uses OULAD, a public dataset containing linked records about courses, students, assessments, and interactions with a Virtual Learning Environment (VLE).

| Source table | Rows in the validated run | Role in this practical |
|---|---:|---|
| `courses.csv` | 22 | Module and presentation identifiers |
| `assessments.csv` | 206 | Assessment types, weights and dates |
| `vle.csv` | 6,364 | VLE resource metadata and planned-use weeks |
| `studentInfo.csv` | 32,593 | Student context and final results |
| `studentRegistration.csv` | 32,593 | Registration and unregistration dates |
| `studentAssessment.csv` | 173,912 | Assessment submissions and numerical scores |
| `studentVle.csv` | 10,655,280 | Daily student interactions with VLE resources |

The original compressed OULAD archive is included at `data/oulad.zip` under the dataset's stated CC BY 4.0 terms. The archive is approximately 46.7 MB. The extracted `studentVle.csv` is over 430 MB and is intentionally not committed as an extracted file. Extract the seven CSVs locally before running the pipeline.

Official dataset record: <https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset>  
Dataset DOI: <https://doi.org/10.24432/C5KK69>

## Methodology

### Missing-data analysis

Missingness is treated as context-dependent. A missing assessment score, an absent exam deadline, missing VLE scheduling metadata and a missing unregistration date are not assumed to have the same meaning. Categorical values are not passed to numerical mean/median imputation. Structural or context-dependent absences are not automatically filled.

The natural missingness profile in the validated OULAD run included:

| Table / column | Missing values | Missing % |
|---|---:|---:|
| `assessments.date` | 11 / 206 | 5.3398% |
| `vle.week_from` | 5,243 / 6,364 | 82.3853% |
| `vle.week_to` | 5,243 / 6,364 | 82.3853% |
| `studentInfo.imd_band` | 1,111 / 32,593 | 3.4087% |
| `studentRegistration.date_registration` | 45 / 32,593 | 0.1381% |
| `studentRegistration.date_unregistration` | 22,521 / 32,593 | 69.0977% |
| `studentAssessment.score` | 173 / 173,912 | 0.0995% |

All 173 naturally missing `studentAssessment.score` values were in TMA records. These values remained missing in the processed data and were not treated as known ground-truth targets. Non-submissions with no row in `studentAssessment` were not converted into estimated marks.

### Imputation experiments

Only originally observed scores in the inclusive range `[0, 100]` were eligible for controlled masking. The main benchmark combines TMA and CMA; Exam is evaluated separately.

Methods compared:

1. Mean imputation.
2. Median imputation.
3. Assessment-wise median, with fallback from assessment to module/presentation/assessment type and then the overall benchmark median.
4. KNN using five neighbours and `log1p` pre-deadline VLE clicks within the same assessment; the assessment-wise median is used as a recorded fallback when engagement is unavailable or the donor pool is too small.

The experiment uses MCAR and simulated MAR at 5%, 10% and 20%, with seeds `42, 43, 44, 45, 46`. The primary benchmark is retrospective post-hoc preprocessing: donor scores are unmasked observed scores from the same assessment and are not restricted by submission date. Only VLE activity strictly before a known assessment deadline is used as context. A separate submission-order sensitivity analysis is a proxy, not proof of when a score became available.

### Outlier experiments

VLE interactions are aggregated as `TotalClicks` per student, module and presentation. Detection is performed on raw values and `log1p`-transformed values using:

- Z-score: `|Z| > 3`.
- Modified Z-score: `|MZ| > 3.5`.
- IQR: `1.5 × IQR` (comparison method).

Controlled high anomalies multiply positive click totals by factors from 5 to 20. Controlled low anomalies multiply positive totals by factors from 0.05 to 0.20. Precision, recall and F1 are reported as **injected-anomaly recovery metrics**, not as verified accuracy on naturally occurring outliers. Natural flags are review indicators; the primary workflow does not automatically delete or cap observations.

See [`docs/methodology.md`](docs/methodology.md) and [`docs/architecture.md`](docs/architecture.md) for the fuller explanation.

## Verified real-data run

The full pipeline completed on **5 December 2026**.

| Verification item | Result |
|---|---:|
| Run ID | `20261205T102613Z_08712dca` |
| Runtime | 120.3 seconds |
| Required source CSV schemas | 7 / 7 passed |
| Imputation configurations | 60 completed |
| Outlier-injection configurations | 30 completed |
| Skipped or failed experiments | 0 |
| Raw input files unchanged | Yes; 7 / 7 SHA-256 pairs matched |
| Generated outputs independently hash-verified | 13 / 13 in the full execution package |
| Synthetic automated tests | 25 / 25 passed |

The 25 tests validate code paths using synthetic fixtures. They are not the source of the numerical findings below; all reported counts and metrics are from the uploaded original OULAD data.

### Imputation results — primary retrospective benchmark

Mean MAE, RMSE and bias averaged across the benchmark/mechanism/rate configuration means, each based on five seeds:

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

Assessment-wise median produced the lowest average MAE in both benchmarks. KNN produced the lowest average RMSE and near-zero average bias for TMA/CMA, but not the lowest MAE. No method is universally best across all metrics and benchmarks.

### Outlier results

The observed TotalClicks analysis contained 29,228 student–module–presentation rows across 22 groups. The raw distribution had mean 1,355.04, median 739.50, standard deviation 1,733.55, minimum 1, maximum 24,139, skewness 2.94 and excess kurtosis 14.17.

| Detector | Natural flags |
|---|---:|
| Z-score, raw | 481 |
| Modified Z-score, raw | 1,238 |
| Z-score, `log1p` | 462 |
| Modified Z-score, `log1p` | 945 |
| IQR, raw | 1,489 |
| IQR, `log1p` | 1,332 |

Counts overlap across detectors and must not be added as unique students.

| Detector | HIGH injected mean F1 | LOW injected mean F1 |
|---|---:|---:|
| Z-score, raw | **0.505** | Undefined; no direction-matched predicted positives |
| Modified Z-score, raw | 0.409 | Undefined; no direction-matched predicted positives |
| IQR, raw | 0.386 | Undefined; no direction-matched predicted positives |
| IQR, `log1p` | 0.354 | **0.117** |
| Modified Z-score, `log1p` | 0.101 | 0.100 |
| Z-score, `log1p` | 0.055 | 0.077 |

High-side injected anomalies were recovered more effectively than low-side anomalies in this experiment. This is specific to the injection design and observed distribution; it should not be generalized to all naturally unusual student behaviour.

## Repository structure

```text
EDU-CLEAN-CET3001/
├── .github/workflows/tests.yml       # Automated test workflow
├── data/
│   ├── oulad.zip                     # Original compressed OULAD archive
│   └── raw/README.md                 # Local extraction instructions
├── docs/
│   ├── architecture.md
│   └── methodology.md
├── outputs/
│   ├── milestone1/                   # Schema and missingness profile
│   └── real_oulad/<run-id>/          # Aggregate tables, figures and run evidence
├── report/
│   ├── EDU_CLEAN_Practical2_Report.pdf
│   └── technical_results_review.md
├── scripts/extract_oulad.py
├── src/educlean/                     # Reusable Python implementation
├── tests/                            # Synthetic unit/integration tests
├── CITATION.cff
├── LICENSE
├── requirements.txt
└── README.md
```

For data minimisation, this public repository does not include row-level derived exports containing student identifiers. It includes aggregate outlier summaries instead. See [`PUBLICATION_SCOPE.md`](PUBLICATION_SCOPE.md).

## Setup and execution

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/EDU-CLEAN-CET3001.git
cd EDU-CLEAN-CET3001
```

Replace `YOUR_GITHUB_USERNAME` with the GitHub account or organisation that owns the repository.

### 2. Create an environment and install dependencies

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Extract the original OULAD archive

```bash
python scripts/extract_oulad.py --zip data/oulad.zip --out data/raw
```

The extraction utility writes only the seven expected CSV basenames and does not overwrite existing extracted source files unless `--overwrite` is supplied.

### 4. Run tests

```bash
# Windows PowerShell
$env:PYTHONPATH = "src"
python -m pytest -q

# Linux / macOS
export PYTHONPATH=src
python -m pytest -q
```

The tests use synthetic fixtures and do not download or reproduce the full real-data run.

### 5. Profile missingness and run Milestone 2

**Windows PowerShell**

```powershell
$env:PYTHONPATH = "src"
python -m educlean.profile_missing --raw-dir data/raw
python -m educlean.run_milestone2 --raw-dir data/raw --out-dir outputs/real_oulad --fresh-run
```

**Linux / macOS**

```bash
export PYTHONPATH=src
python -m educlean.profile_missing --raw-dir data/raw
python -m educlean.run_milestone2 --raw-dir data/raw --out-dir outputs/real_oulad --fresh-run
```

The runner refuses unexpected existing output-directory contents. Use a new output directory or the documented `--fresh-run` / `--overwrite` option deliberately. Optional parameters include chunk size, seeds, masking rates, minimum group size, KNN neighbours and MAR strength; see the command's `--help` output and `src/educlean/config.py`.

## Published outputs

The verified run directory is:

`outputs/real_oulad/run_20261205T102613Z_08712dca/`

It includes:

- Aggregate tables for missingness, imputation comparisons, imputation recovery metrics, fallback counts, outlier detector comparisons, injection runs and handling sensitivity.
- `outlier_detection_summary.csv`, aggregated by module/presentation and outlier class without student identifiers.
- `before_after_distributions.png` and `missingness_heatmap.png`.
- `milestone2_experiment_log.md` and a public-release `run_manifest.json`.

The `run_manifest.json` in this repository is a publication manifest: it retains the source run ID, configuration and seven input SHA-256 values, and hashes the artifacts included in this public release. The original execution package contained additional row-level files that are deliberately withheld here.

## Reproducibility and data safeguards

- The original seven CSVs are treated as read-only and SHA-256 checked before and after processing.
- The global experiment seed is controlled; the full run records seeds `42` through `46` and the complete configuration.
- Large `studentVle.csv` profiling is chunked (500,000 rows in the verified run).
- Natural missing assessment scores remain missing. Artificially masked scores are drawn only from originally observed scores in `[0, 100]`.
- MCAR and MAR are controlled simulations for recovery evaluation, not claims about the natural missingness mechanism in OULAD.
- A missing assessment deadline is not fabricated; pre-deadline engagement is treated as unavailable.
- No zero-click row is invented for student/module/presentation records without a VLE interaction row.
- No demographic attributes are used as imputation predictors. A full demographic-group fairness audit was not performed and remains future work.
- Outlier flags are review signals. The primary workflow does not delete genuine observations.
- Row-level derived outputs containing student identifiers are not included in this public repository release.

## Limitations

1. Only 173 naturally missing assessment scores were present. Higher masking rates are simulated on known observed values to support controlled comparison.
2. The simulated MAR mechanism does not establish why naturally missing OULAD values are absent.
3. The submission-order sensitivity test is a proxy, not verified score-release timing.
4. Injected-anomaly precision/recall/F1 apply only to the specified artificial multiplier ranges, not to all natural outliers.
5. The TotalClicks analysis includes records with observed VLE interactions; records without a VLE row were not assigned zero activity.
6. Banked and non-banked results are reported as metric strata; the donor pools were not independently trained by bank status.
7. A complete demographic fairness audit and further natural-missingness analysis are outside this practical's completed scope.

## Report

The formal academic practical report follows the required **Aim → Apparatus → Methodology → Result → Conclusion** structure and includes dataset description, algorithms, architecture, results, figures and references. The public-release copy masks the student registration number; retain the full-identifier copy separately for private academic submission.

**[Open the EDU-CLEAN Practical 2 report (PDF)](report/EDU_CLEAN_Practical2_Report.pdf)**

## GitHub publishing

The public repository setup and release-tag instructions are in [`GITHUB_PUBLISHING.md`](GITHUB_PUBLISHING.md). The recommended first release tag is `v1.0.0-real-data`.

## Attribution and licensing

### Dataset

Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2015). *Open University Learning Analytics dataset* [Dataset]. UCI Machine Learning Repository. <https://doi.org/10.24432/C5KK69>

Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open University Learning Analytics dataset. *Scientific Data*, 4, 170171. <https://doi.org/10.1038/sdata.2017.171>

OULAD is distributed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**. Retain the attribution when redistributing the dataset.

### Project source code

The original EDU-CLEAN source code in `src/`, `scripts/` and `tests/` is licensed under the MIT License; see [`LICENSE`](LICENSE). The MIT licence does not replace or override the OULAD dataset's CC BY 4.0 terms.

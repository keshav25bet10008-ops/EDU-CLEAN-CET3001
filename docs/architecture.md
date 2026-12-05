# EDU-CLEAN Architecture

The application is organised as a reproducible pipeline. Each stage writes evidence for the next stage and preserves the original OULAD inputs.

```mermaid
flowchart TD
    A[Official OULAD ZIP] --> B[Safe extraction utility]
    B --> C[Seven raw CSV tables]
    C --> D[Schema validation and SHA-256 checks]
    D --> E[Chunked missingness profiler]
    D --> F[Assessment and VLE preparation]
    E --> G[Missingness analysis]
    F --> H[Controlled MCAR and MAR masking]
    H --> I[Mean, median, assessment median and KNN]
    I --> J[MAE, RMSE, bias and distribution comparison]
    F --> K[Student-module-presentation TotalClicks]
    K --> L[Z-score, Modified Z-score and IQR]
    K --> M[HIGH and LOW anomaly injection]
    L --> N[Outlier flags and handling sensitivity]
    M --> O[Injected-anomaly precision, recall and F1]
    J --> P[Aggregate tables and figures]
    N --> P
    O --> P
    P --> Q[Run log and public manifest]
```

## Python modules

| Module | Responsibility |
|---|---|
| `schema.py` | Expected tables, columns and schema validation |
| `data.py` | Data loading and joins used by the experiments |
| `profile_missing.py` | Chunked missingness profiling |
| `missingness.py` | Missingness simulation and masking utilities |
| `imputation.py` | Imputation methods and fallback logic |
| `outliers.py` | Outlier detectors, anomaly injection and handling sensitivity |
| `simulate.py` | Controlled experimental sampling and reproducible random streams |
| `integrity.py` | SHA-256 integrity checks |
| `reporting.py` | Output tables, figures and run evidence |
| `run_milestone2.py` | Command-line orchestration of the complete experiment |

## Output policy

The pipeline can generate row-level intermediate results for local analysis. The public repository commits aggregate result tables and figures only. Student-level derived exports and detailed row-level outlier records are intentionally withheld; an aggregated outlier summary is published instead.

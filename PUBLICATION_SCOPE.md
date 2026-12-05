# Public repository publication scope

This repository is intended to be public. The release includes the official compressed OULAD archive under its CC BY 4.0 attribution terms, source code, tests, the academic PDF report, execution evidence, aggregate results and figures.

The following row-level derived outputs from the full local run are deliberately **not** included:

- `tables/outlier_detection_results.csv` — contains student-level identifiers and activity records.
- `processed/studentAssessment_with_indicators.csv.gz` — student-level derived assessment records.
- `processed/exemplar_imputation.csv.gz` — student-level example records.

Instead, `tables/outlier_detection_summary.csv` reports counts aggregated by module, presentation, analysis status and outlier class. Aggregate imputation and experiment metrics are included.

The publication `run_manifest.json` retains the original run ID, configuration, input-file hashes and completion status. Its `published_artifacts_sha256` list covers only files present in this public release. The original full execution package verified 13 output hashes; this repository intentionally withholds the three row-level outputs listed above.

Do not attempt to identify students or join OULAD records with external identifying data.

The public PDF report masks the student's registration number in the cover page and repeated page footers. The full academic submission copy should be retained separately for private submission through the institution's learning-management system.

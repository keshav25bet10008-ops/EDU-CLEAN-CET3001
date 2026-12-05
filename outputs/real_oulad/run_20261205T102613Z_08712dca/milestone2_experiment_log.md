# Milestone 2 experiment log

This log records parameters, inputs, counts and skipped experiments produced by the run. It contains no interpretation. Results are UNVERIFIED until reviewed by the Technical Lead.

## 1. Run metadata

- Run ID: `20261205T102613Z_08712dca` (see run_manifest.json; every table has a run_id column)
- Started (UTC): 2026-12-05 10:26:13
- Elapsed: 120.3 s
- Command: `python -m educlean.run_milestone2 --raw-dir data/raw --out-dir outputs/final_real2 --fresh-run`
- Python 3.13.5 on Linux-6.18.64-x86_64-with-glibc2.41; pandas 2.2.3, numpy 2.3.5, scipy 1.17.0
- Random streams: `numpy.random.default_rng(SeedSequence([seed, mechanism_id, mask_pct]))` (MCAR=1, MAR=2); outlier injection uses `SeedSequence([seed, 99, injection_pct, direction_id])` (HIGH=1, LOW=2).

## 2. Parameters

- `seeds` = (42, 43, 44, 45, 46)
- `mask_rates_pct` = (5, 10, 20)
- `mechanisms` = ('MCAR', 'MAR')
- `benchmarks` = (('TMA_CMA', ('TMA', 'CMA')), ('Exam', ('Exam',)))
- `score_min` = 0.0
- `score_max` = 100.0
- `min_group_size` = 5
- `knn_k` = 5
- `mar_gamma` = 2.0
- `min_eligible` = 50
- `z_threshold` = 3.0
- `mz_threshold` = 3.5
- `iqr_k` = 1.5
- `include_iqr` = True
- `min_outlier_group_size` = 10
- `injection_rates_pct` = (1, 2, 5)
- `injection_high_range` = (5.0, 20.0)
- `injection_low_range` = (0.05, 0.2)
- `sensitivity` = True
- `chunk_size` = 500000
- `exemplar` = ('TMA_CMA', 'MCAR', 20, 42)

## 3. Input files (traceability and raw-data preservation)

| file | bytes | SHA-256 before | SHA-256 after | unchanged |
|---|---|---|---|---|
| courses.csv | 526 | `4f16eee7454b15e1…` | `4f16eee7454b15e1…` | True |
| assessments.csv | 8211 | `9ce92381e4a0ac45…` | `9ce92381e4a0ac45…` | True |
| vle.csv | 270612 | `d7a146497edd0e47…` | `d7a146497edd0e47…` | True |
| studentInfo.csv | 3462763 | `815fbc3e2de29f79…` | `815fbc3e2de29f79…` | True |
| studentRegistration.csv | 1132550 | `bbc87a0de1fe2a9e…` | `bbc87a0de1fe2a9e…` | True |
| studentAssessment.csv | 5690483 | `b1839e17618a5de3…` | `b1839e17618a5de3…` | True |
| studentVle.csv | 453836331 | `52668253d876c5be…` | `52668253d876c5be…` | True |

Raw files unchanged after run: **True**

## 4. Schema check (all seven required files; the run stops on any failure)

```
                   file status missing_cols extra_cols
            courses.csv     OK                        
        assessments.csv     OK                        
                vle.csv     OK                        
        studentInfo.csv     OK                        
studentRegistration.csv     OK                        
  studentAssessment.csv     OK                        
         studentVle.csv     OK                        
```

## 5. Data preparation counts

- studentAssessment: 173912
- assessments: 206
- studentInfo: 32593
- studentVle: 10655280
- score_values_coerced_to_nan: 0
- chunk_size: 500000
- score rows: 173912
- score missing (natural): 173
- score out of [0,100] (excluded from benchmarks): 0
- score rows with no matching assessment: 0
- rows with unknown deadline (no pre-deadline engagement): 2865
- assessment_type counts: {'TMA': 98426, 'CMA': 70527, 'Exam': 4959}
- is_banked counts: {0: 172003, 1: 1909}
- eligible scores, TMA_CMA: 168780
- eligible scores, Exam: 4959

## 6. Experiments

- Imputation runs completed: 60
- Outlier-injection runs completed: 30
- Skipped/failed entries: 0


### Imputation fallback levels and reasons (summed over all runs)

```
                        experiment                             method            kind                                label  count
             primary_retrospective                  assessment_median           level                        L1_assessment 608090
             primary_retrospective                                knn fallback_reason        target_engagement_unavailable   9865
             primary_retrospective                                knn           level               FALLBACK_L1_assessment   9865
             primary_retrospective                                knn           level                                  KNN 598225
             primary_retrospective                               mean           level                               global 608090
             primary_retrospective                             median           level                               global 608090
sensitivity_submission_order_proxy assessment_median_submission_order fallback_reason                      no_prior_donors    664
sensitivity_submission_order_proxy assessment_median_submission_order           level                        L1_assessment 539689
sensitivity_submission_order_proxy assessment_median_submission_order           level          L2_module_presentation_type  47782
sensitivity_submission_order_proxy assessment_median_submission_order           level                           L3_overall  19955
sensitivity_submission_order_proxy assessment_median_submission_order           level                        NOT_IMPUTABLE    664
sensitivity_submission_order_proxy               knn_submission_order fallback_reason            donor_pool_below_min_size  64194
sensitivity_submission_order_proxy               knn_submission_order fallback_reason                      no_prior_donors    664
sensitivity_submission_order_proxy               knn_submission_order fallback_reason        target_engagement_unavailable   9865
sensitivity_submission_order_proxy               knn_submission_order           level               FALLBACK_L1_assessment   6322
sensitivity_submission_order_proxy               knn_submission_order           level FALLBACK_L2_module_presentation_type  47782
sensitivity_submission_order_proxy               knn_submission_order           level                  FALLBACK_L3_overall  19955
sensitivity_submission_order_proxy               knn_submission_order           level                                  KNN 533367
sensitivity_submission_order_proxy               knn_submission_order           level                        NOT_IMPUTABLE    664
```

## 7. Outlier analysis facts

- student-module-presentation rows: 29228
- analysis_status counts: {'analysed': 29228}
- groups analysed: 22
- groups skipped (too small): 0
- groups with MAD == 0 (raw): 0
- groups with MAD == 0 (log1p): 0
- groups with SD == 0 (raw): 0
- rows with modified Z not computable (raw): 0
- rows with modified Z not computable (log1p): 0
- natural flags: z_raw: 481
- natural flags: mz_raw: 1238
- natural flags: z_log1p: 462
- natural flags: mz_log1p: 945
- natural flags: iqr_raw: 1489
- natural flags: iqr_log1p: 1332
- outlier_class counts: {'not_flagged': 27038, 'high_raw_scale_only_skew_driven': 1245, 'low_log_scale_only': 944, 'high_robust_extreme': 1}

## 8. Output files

- `figures/before_after_distributions.png`
- `figures/missingness_heatmap.png`
- `processed/exemplar_imputation.csv.gz`
- `processed/studentAssessment_with_indicators.csv.gz`
- `run_manifest.json`
- `tables/imputation_comparison.csv`
- `tables/imputation_fallback_counts.csv`
- `tables/imputation_recovery_metrics.csv`
- `tables/missingness_patterns.csv`
- `tables/outlier_detection_results.csv`
- `tables/outlier_handling_comparison.csv`
- `tables/outlier_injection_runs.csv`
- `tables/outlier_method_comparison.csv`
- `milestone2_experiment_log.md`

## 9. Assumptions needing Technical Lead review

- PRIMARY imputation is retrospective post-hoc data cleaning, NOT real-time prediction: donors are all unmasked observed scores of the same assessment (not restricted by date_submitted). Only strictly pre-deadline VLE activity is used as context.
- SENSITIVITY experiment (submission-order proxy): donors are unmasked scores of records with date_submitted strictly before the target. It is a proxy, NOT verified score availability. Targets without a usable earlier donor are counted as not imputable; MAE is compared only within an experiment because imputable subsets can differ.
- Eligible ground truth = observed scores in [0,100] for the benchmark's assessment types; natural missing scores are left missing (not imputed). Non-submissions have no row in studentAssessment and are never turned into marks.
- Pre-deadline engagement = clicks on days strictly before assessments.date; unknown deadline => engagement unavailable (KNN falls back; MAR uses neutral weight).
- target_n_masked_total / n_masked_total = masked cells over all strata; n_masked_stratum = masked cells in the stratum row; n_imputable_stratum = those with a finite imputed value.
- MAR draw weights exp(-gamma*(r-0.5)), r = within-assessment engagement percentile. Simulated MAR does not establish OULAD's natural missingness mechanism.
- Outlier groups = (code_module, code_presentation). analysis_status = analysed or skipped_group_too_small (class not_analysed) so skipped groups differ from groups with no detected outliers. Students with no VLE record have no TotalClicks row (no zeros invented).
- Injection is bidirectional on positive TotalClicks in analysable groups: HIGH x U(5,20), LOW x U(0.05,0.20), separate seeded streams, values not rounded. Each direction is scored only on flags on the injected side of the group median; natural extremes are unlabelled so precision is conservative. These are INJECTED-ANOMALY RECOVERY metrics, not verified natural-outlier detection accuracy.
- No significance tests across seeds (n=5); paired MAE differences and win counts only.
- Large CSVs are read in chunks (chunk_size logged); results do not depend on chunk size.

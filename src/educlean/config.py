"""Central configuration. All randomness in the project derives from documented seeds."""
from dataclasses import dataclass, field
from pathlib import Path

SEED = 42  # default / first seed (Milestone 1 profiling)

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"          # original OULAD CSVs; NEVER written to
OUT_DIR = ROOT / "outputs"
TABLE_DIR = OUT_DIR / "milestone1"
FIG_DIR = OUT_DIR / "figures"


@dataclass(frozen=True)
class M2Config:
    """Milestone 2 parameters (Technical Lead decisions). Every value is logged per run."""
    seeds: tuple = (42, 43, 44, 45, 46)
    mask_rates_pct: tuple = (5, 10, 20)
    mechanisms: tuple = ("MCAR", "MAR")
    # benchmark name -> assessment_type values. Exams are analysed separately.
    benchmarks: tuple = (("TMA_CMA", ("TMA", "CMA")), ("Exam", ("Exam",)))
    score_min: float = 0.0
    score_max: float = 100.0
    min_group_size: int = 5          # minimum valid donor count for a median group / KNN pool
    knn_k: int = 5
    mar_gamma: float = 2.0           # strength of the MAR engagement dependence
    min_eligible: int = 50           # benchmarks with fewer eligible scores are skipped (recorded)
    # outliers
    z_threshold: float = 3.0
    mz_threshold: float = 3.5
    iqr_k: float = 1.5
    include_iqr: bool = True
    min_outlier_group_size: int = 10
    injection_rates_pct: tuple = (1, 2, 5)
    injection_high_range: tuple = (5.0, 20.0)   # HIGH: multiply by U(5, 20)
    injection_low_range: tuple = (0.05, 0.20)   # LOW: multiply by U(0.05, 0.20)
    sensitivity: bool = True         # submission-order proxy experiment
    chunk_size: int = 500_000        # CSV chunk size (rows) for large files
    # exemplar configuration used for the before/after figure and processed example file
    exemplar: tuple = ("TMA_CMA", "MCAR", 20, 42)

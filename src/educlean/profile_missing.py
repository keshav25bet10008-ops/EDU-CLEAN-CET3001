"""Read-only schema validation and chunked missing-data profiling of OULAD.

Usage:   python -m educlean.profile_missing [--raw-dir data/raw] [--chunk-size N]
Outputs: outputs/milestone1/schema_check.csv, outputs/milestone1/missingness_profile.csv

Memory: CSVs are processed in chunks of CHUNK_SIZE rows (default 500,000; override with
--chunk-size). Missing counts are sums over chunks and dtype/numeric labels are combined across
chunks, so results do not depend on the chunk size (verified by a unit test). Reported dtypes are
normalised to int64 / float64 / bool / text so they do not depend on the pandas version.
Original files are only read, never modified.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAW_DIR, SEED, TABLE_DIR
from .schema import EXPECTED_COLUMNS, MISSINGNESS_SEMANTICS

NA_VALUES = ["", " ", "?", "NA", "NaN"]   # blank/whitespace-only and '?' also count as missing
CHUNK_SIZE = 500_000


def _kind(s):
    if pd.api.types.is_bool_dtype(s):
        return "bool"
    if pd.api.types.is_integer_dtype(s):
        return "int"
    if pd.api.types.is_float_dtype(s):
        return "float"
    return "text"


class ColumnProfiler:
    """Accumulates per-column row/missing counts and dtype kinds over any number of chunks."""

    def __init__(self):
        self.columns = None
        self.n_rows = 0
        self.n_missing = {}
        self.kinds = {}

    def init(self, columns):
        self.columns = list(columns)
        self.n_missing = {c: 0 for c in self.columns}
        self.kinds = {c: set() for c in self.columns}

    def update(self, df):
        if self.columns is None:
            self.init(df.columns)
        elif list(df.columns) != self.columns:
            raise ValueError("column mismatch between chunks")
        self.n_rows += len(df)
        for c in self.columns:
            self.n_missing[c] += int(df[c].isna().sum())
            self.kinds[c].add(_kind(df[c]))

    def dtype(self, c):
        k = self.kinds[c]
        for name, label in (("text", "text"), ("float", "float64"), ("int", "int64"),
                            ("bool", "bool")):
            if name in k:
                return label
        return "empty"

    def is_numeric(self, c):
        k = self.kinds[c]
        return bool(k) and k <= {"int", "float", "bool"}


def profile_file(path, chunk_size=CHUNK_SIZE):
    prof = ColumnProfiler()
    prof.init(pd.read_csv(path, nrows=0).columns)
    for chunk in pd.read_csv(path, na_values=NA_VALUES, chunksize=chunk_size):
        prof.update(chunk)
    return prof


def _rows(name, prof):
    out = []
    n = prof.n_rows
    for col in prof.columns:
        nm = prof.n_missing[col]
        sem = MISSINGNESS_SEMANTICS.get((name, col), {})
        out.append(dict(file=name, column=col, dtype=prof.dtype(col), n_rows=n, n_missing=nm,
                        pct_missing=round(100 * nm / n, 4) if n else np.nan,
                        numeric=prof.is_numeric(col),
                        hypothesised_meaning=sem.get("kind", ""),
                        proposed_treatment=sem.get("proposed", ""),
                        fairness_note=sem.get("fairness", "")))
    return out


def schema_check(raw_dir):
    """Compare each file's header with the documented schema (same names, no duplicates)."""
    rows = []
    for name, expected in EXPECTED_COLUMNS.items():
        path = Path(raw_dir) / name
        if not path.exists():
            rows.append(dict(file=name, status="FILE MISSING", missing_cols="", extra_cols=""))
            continue
        cols = list(pd.read_csv(path, nrows=0).columns)
        ok = set(cols) == set(expected) and len(cols) == len(set(cols))
        rows.append(dict(file=name, status="OK" if ok else "MISMATCH",
                         missing_cols=";".join(c for c in expected if c not in cols),
                         extra_cols=";".join(c for c in cols if c not in expected)))
    return pd.DataFrame(rows)


def profile(raw_dir, chunk_size=CHUNK_SIZE, precomputed=None):
    """Per-column profile of every present OULAD file.

    `precomputed` maps file name -> ColumnProfiler already filled during another pass, so large
    files (studentVle.csv) are not read a second time.
    """
    precomputed = precomputed or {}
    rows = []
    for name in EXPECTED_COLUMNS:
        if name in precomputed:
            rows += _rows(name, precomputed[name])
        elif (Path(raw_dir) / name).exists():
            rows += _rows(name, profile_file(Path(raw_dir) / name, chunk_size))
    return pd.DataFrame(rows)


def main(argv=None):
    from .integrity import RawDataError, validate_raw
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=str(RAW_DIR))
    ap.add_argument("--chunk-size", type=int, default=CHUNK_SIZE)
    args = ap.parse_args(argv)
    raw = Path(args.raw_dir)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(SEED)
    try:
        sc = validate_raw(raw)
    except RawDataError as e:
        raise SystemExit(f"ERROR: {e}")
    sc.to_csv(TABLE_DIR / "schema_check.csv", index=False)
    print(sc.to_string(index=False))
    prof = profile(raw, args.chunk_size)
    prof.to_csv(TABLE_DIR / "missingness_profile.csv", index=False)
    print(f"\n(chunk size {args.chunk_size:,} rows)\nColumns with missing values:")
    print(prof[prof.n_missing > 0][["file", "column", "n_missing", "pct_missing"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()

"""Raw-data validation and integrity checks (all seven OULAD CSVs are required)."""
import hashlib
from pathlib import Path

from .profile_missing import schema_check
from .schema import EXPECTED_COLUMNS

REQUIRED_FILES = list(EXPECTED_COLUMNS)  # all seven OULAD tables


class RawDataError(RuntimeError):
    """Required input missing or schema invalid; execution must stop."""


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def validate_raw(raw_dir):
    """Return the schema-check table, or raise RawDataError (missing file / schema mismatch)."""
    raw_dir = Path(raw_dir)
    sc = schema_check(raw_dir)
    missing = sc.loc[sc["status"] == "FILE MISSING", "file"].tolist()
    if missing:
        raise RawDataError(f"Required OULAD file(s) missing in {raw_dir}: {', '.join(missing)}. "
                           "Download the dataset (see README, 'Obtain the data').")
    bad = sc[sc["status"] != "OK"]
    if len(bad):
        detail = "; ".join(f"{r.file}: missing columns [{r.missing_cols}], "
                           f"unexpected columns [{r.extra_cols}]" for r in bad.itertuples())
        raise RawDataError(f"Schema validation failed: {detail}")
    return sc


def hash_all(raw_dir):
    return {f: sha256_file(Path(raw_dir) / f) for f in REQUIRED_FILES}


def unchanged(before, after):
    return before == after

"""Safely extract the seven original OULAD CSVs from the official ZIP archive.

Usage:
    python scripts/extract_oulad.py --zip data/oulad.zip --out data/raw

Only the seven expected CSV basenames are written. Archive paths are never extracted
verbatim, which avoids path-traversal writes. Existing target files are not overwritten
unless --overwrite is explicitly supplied.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

REQUIRED = (
    "courses.csv",
    "assessments.csv",
    "vle.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "studentAssessment.csv",
    "studentVle.csv",
)


class DatasetArchiveError(RuntimeError):
    """The supplied archive does not contain an unambiguous complete OULAD dataset."""


def extract_oulad(zip_path: Path, out_dir: Path, overwrite: bool = False) -> list[Path]:
    zip_path = Path(zip_path)
    out_dir = Path(out_dir)
    if not zip_path.is_file():
        raise DatasetArchiveError(f"Dataset ZIP not found: {zip_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as archive:
        matches: dict[str, list[zipfile.ZipInfo]] = {name: [] for name in REQUIRED}
        for info in archive.infolist():
            if info.is_dir():
                continue
            # Use only the final POSIX path component; never trust archive paths for writes.
            base = PurePosixPath(info.filename.replace("\\", "/")).name
            if base in matches:
                matches[base].append(info)
        missing = [name for name, items in matches.items() if not items]
        ambiguous = [name for name, items in matches.items() if len(items) > 1]
        if missing or ambiguous:
            parts = []
            if missing:
                parts.append("missing: " + ", ".join(missing))
            if ambiguous:
                parts.append("duplicate archive entries: " + ", ".join(ambiguous))
            raise DatasetArchiveError("Invalid OULAD archive (" + "; ".join(parts) + ")")

        targets = [out_dir / name for name in REQUIRED]
        existing = [p.name for p in targets if p.exists()]
        if existing and not overwrite:
            raise DatasetArchiveError(
                "Target CSV(s) already exist: " + ", ".join(existing) +
                ". Use --overwrite to replace only the seven expected OULAD files.")

        written = []
        for name in REQUIRED:
            target = out_dir / name
            with archive.open(matches[name][0], "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
            written.append(target)
        return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", default="data/oulad.zip", help="official OULAD ZIP archive")
    parser.add_argument("--out", default="data/raw", help="directory for the seven CSV files")
    parser.add_argument("--overwrite", action="store_true", help="replace existing expected CSVs")
    args = parser.parse_args(argv)
    try:
        written = extract_oulad(Path(args.zip), Path(args.out), args.overwrite)
    except (DatasetArchiveError, zipfile.BadZipFile, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print("Extracted the seven OULAD CSV files:")
    for path in written:
        print(f" - {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

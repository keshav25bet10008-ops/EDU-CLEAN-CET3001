import pathlib
import sys
import tempfile
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "scripts"))
from extract_oulad import DatasetArchiveError, REQUIRED, extract_oulad


def _zip(path, names=REQUIRED):
    with zipfile.ZipFile(path, "w") as z:
        for name in names:
            z.writestr(f"anonymisedData/{name}", f"header_{name}\n")


def test_extracts_only_expected_csvs_and_uses_safe_basename():
    root = pathlib.Path(tempfile.mkdtemp())
    archive = root / "oulad.zip"
    out = root / "raw"
    _zip(archive)
    written = extract_oulad(archive, out)
    assert {p.name for p in written} == set(REQUIRED)
    assert all(p.read_text().startswith("header_") for p in written)
    assert not (root / "anonymisedData").exists()


def test_missing_archive_csv_fails_without_partial_extraction():
    root = pathlib.Path(tempfile.mkdtemp())
    archive = root / "oulad.zip"
    out = root / "raw"
    _zip(archive, REQUIRED[:-1])
    with pytest.raises(DatasetArchiveError, match="missing"):
        extract_oulad(archive, out)
    assert list(out.iterdir()) == []


def test_existing_csv_requires_explicit_overwrite():
    root = pathlib.Path(tempfile.mkdtemp())
    archive = root / "oulad.zip"
    out = root / "raw"
    _zip(archive)
    out.mkdir()
    (out / "courses.csv").write_text("user data", encoding="utf-8")
    with pytest.raises(DatasetArchiveError, match="already exist"):
        extract_oulad(archive, out)
    assert (out / "courses.csv").read_text(encoding="utf-8") == "user data"


def test_overwrite_replaces_expected_csv_only():
    root = pathlib.Path(tempfile.mkdtemp())
    archive = root / "oulad.zip"
    out = root / "raw"
    _zip(archive)
    out.mkdir()
    (out / "courses.csv").write_text("old", encoding="utf-8")
    (out / "keep.txt").write_text("untouched", encoding="utf-8")
    extract_oulad(archive, out, overwrite=True)
    assert (out / "courses.csv").read_text(encoding="utf-8").startswith("header_")
    assert (out / "keep.txt").read_text(encoding="utf-8") == "untouched"

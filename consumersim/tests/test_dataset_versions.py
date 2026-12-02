"""No bundled records, durable versioning, clean failures, and privacy invariants."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest

from src.dataset_versions import import_bytes, import_file, list_versions, load_version


def csv_bytes(budget="Limited"):
    # Artificial test rows only; no values copied from the real private survey.
    headings = [
        "Timestamp",
        "How would you describe your discretionary spending budget?",
        "How often do you consume energy drinks?",
        "What activities?", "Why do you consume energy drinks?", "Why skip?",
        "Brands", "Favorite products", "What do you like?", "Sugar preference",
        "When unavailable?", "Where purchased?", "Typical price", "Maximum price",
        "What would you do if your favorite drink increased in price by 25%?",
        "Discount behavior",
    ]
    values = [
        "2026-01-01", budget, "3 per week", "studying", "caffeine", "too busy",
        "Monster", "Monster 16oz", "flavor", "sugar-free", "C4", "store",
        "$3.00", "$3.50", "I would switch brands", "sometimes use discounts",
    ]
    out = io.StringIO(newline="")
    w = csv.writer(out)
    w.writerows([headings, values])
    return out.getvalue().encode("utf-8-sig")


def test_no_survey_data_bundled_in_project():
    root = Path(__file__).resolve().parents[1]
    assert not (root / "data" / "demo").exists()
    assert not (root / "data" / "private").exists()
    assert not (root / "data" / "input").exists()


def test_upload_and_reload_multiple_immutable_versions(tmp_path):
    first = import_bytes(csv_bytes(), "responses.csv", root=tmp_path)
    second = import_bytes(csv_bytes(), "responses.csv", root=tmp_path)
    assert first["version_id"] != second["version_id"]
    assert first["source_sha256"] == second["source_sha256"]
    versions = list_versions(tmp_path)
    assert len(versions) == 2
    assert {x["version_id"] for x in versions} == {first["version_id"], second["version_id"]}
    for x in versions:
        path = tmp_path / "versions" / x["version_id"]
        assert (path / "source.csv").is_file()
        assert (path / "manifest.json").is_file()
        assert (path / "processed" / "personas.jsonl").is_file()
        profile = load_version(x["version_id"], tmp_path).profiles[0]
        assert "price_increase_25" not in profile
        assert "price_shock_label" not in profile
        assert "original_answer" not in profile
        assert load_version(x["version_id"], tmp_path).labels.iloc[0]["price_shock_label"] == "switch"
    # Prior version remains unchanged after another import.
    before = (tmp_path / "versions" / first["version_id"] / "source.csv").read_bytes()
    assert before == csv_bytes()


def test_distinct_snapshot_keeps_previous_version(tmp_path):
    first = import_bytes(csv_bytes(), "a.csv", root=tmp_path)
    second = import_bytes(csv_bytes("Comfortable"), "b.csv", root=tmp_path)
    assert len(list_versions(tmp_path)) == 2
    assert load_version(first["version_id"], tmp_path).profiles[0]["budget"] == "limited"
    assert load_version(second["version_id"], tmp_path).profiles[0]["budget"] == "comfortable"


def test_invalid_import_does_not_publish_partial_data(tmp_path):
    import_bytes(csv_bytes(), "good.csv", root=tmp_path)
    with pytest.raises(ValueError, match="Unexpected Google Form schema"):
        import_bytes(b"bad,headers\n1,2", "bad.csv", root=tmp_path)
    assert len(list_versions(tmp_path)) == 1
    assert not list((tmp_path / "versions").glob(".staging_*"))


def test_security_checks_and_no_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="Upload a Google Forms"):
        import_bytes(b"abc", "test.exe", root=tmp_path)
    with pytest.raises(ValueError, match="empty"):
        import_bytes(b"", "test.csv", root=tmp_path)
    with pytest.raises(ValueError, match="Invalid saved dataset"):
        load_version("../../outside", root=tmp_path)
    entry = import_bytes(csv_bytes(), "../../original.csv", root=tmp_path)
    assert entry["original_filename"] == "original.csv"
    assert len(list_versions(tmp_path)) == 1


def test_cli_file_import(tmp_path):
    file = tmp_path / "form.csv"
    file.write_bytes(csv_bytes())
    entry = import_file(file, root=tmp_path / "local_data")
    assert load_version(entry["version_id"], tmp_path / "local_data").count == 1

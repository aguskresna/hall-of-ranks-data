"""The home-countries check, on the real catalog and data, and on a small made-up layout."""

import json

from statsapp_pipeline import coverage


def test_real_catalog_offers_the_home_countries():
    problems, _ = coverage.report()
    assert problems == []


def _write(tmp_path, countries, gaps=None):
    data, qdir = tmp_path / "data", tmp_path / "questions"
    (data / "world").mkdir(parents=True, exist_ok=True)
    qdir.mkdir(exist_ok=True)
    (data / "contract.json").write_text(json.dumps({"datasets": {"world.x": {"file": "world/x.json"}}}))
    (data / "manifest.json").write_text(json.dumps({"datasets": {"world.x": {}}}))
    (data / "world" / "x.json").write_text(json.dumps({"data": {"countries": countries}}))
    q = {"id": "world-q", "inputs": [{"key": "country", "optionsFrom": {"dataset": "world.x", "path": ["countries"]}}]}
    (qdir / "world.json").write_text(json.dumps([q]))
    if gaps is not None:
        (data / "coverage_gaps.json").write_text(json.dumps(gaps))
    return qdir, data


def test_a_missing_home_country_fails(tmp_path):
    problems, _ = coverage.report(*_write(tmp_path, {"USA": "US", "IDN": "Indonesia"}))
    assert problems == ["world-q (country): Malaysia missing from world.x"]


def test_a_listed_gap_passes_and_a_filled_one_must_be_removed(tmp_path):
    problems, lines = coverage.report(*_write(tmp_path, {"USA": "US", "IDN": "Indonesia"}, {"world-q": {"MYS": "no data"}}))
    assert problems == [] and lines == ["world-q: no Malaysia (no data)"]
    problems, _ = coverage.report(*_write(tmp_path, {"USA": "US", "IDN": "I", "MYS": "M"}, {"world-q": {"MYS": "no data"}}))
    assert problems == ["world-q: Malaysia is now in world.x; remove it from coverage_gaps.json"]

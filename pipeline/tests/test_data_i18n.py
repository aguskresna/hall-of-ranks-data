"""Names from the source data in other languages (data_i18n.py)."""

import json

from statsapp_pipeline import data_i18n
from statsapp_pipeline.common import DATA_DIR, load_contract


def test_strings_at_follows_keys_items_and_stars():
    data = {"countries": {"ABW": {"name": "Aruba", "groups": [["Roman Catholic", 75.3], ["other", 12.0]]}}}
    assert list(data_i18n.strings_at(data, "countries/*/name")) == ["Aruba"]
    assert list(data_i18n.strings_at(data, "countries/*/groups/*/0")) == ["Roman Catholic", "other"]
    assert list(data_i18n.strings_at(data, "countries/*/groups/*/1")) == []  # numbers are never text
    assert list(data_i18n.strings_at(data, "missing/*")) == []


def test_every_text_path_names_a_dataset_in_the_contract():
    contract = load_contract(DATA_DIR)["datasets"]
    assert set(data_i18n.TEXT_PATHS) <= set(contract)


def test_every_built_dataset_with_names_has_them():
    # Each path finds text in its dataset when that dataset is built: a renamed key would
    # silently leave names in English.
    contract = load_contract(DATA_DIR)["datasets"]
    for did, paths in data_i18n.TEXT_PATHS.items():
        f = DATA_DIR / contract[did]["file"]
        if not f.exists():
            continue
        data = json.loads(f.read_text(encoding="utf-8"))["data"]
        for p in paths:
            assert any(True for _ in data_i18n.strings_at(data, p)), f"{did}: nothing at {p}"


def test_write_terms_keeps_translations_and_counts_the_rest(tmp_path):
    sheet = tmp_path / "terms.csv"
    data_i18n.write_terms({"Germany": {"world.wpp.indicators"}}, sheet)
    text = sheet.read_text(encoding="utf-8").replace("Germany,,,", "Germany,Jerman,Jerman,")
    sheet.write_text(text, encoding="utf-8")
    rows, left = data_i18n.write_terms({"Germany": {"world.wpp.indicators"}, "Japan": {"world.wpp.indicators"}}, sheet)
    assert rows == 2 and left == {"ms": 1, "id": 1}
    assert data_i18n.load_terms(sheet)["Germany"] == {"ms": "Jerman", "id": "Jerman"}


def test_the_sheet_covers_every_name_in_the_built_data():
    left = data_i18n.missing(data_i18n.collect(), data_i18n.load_terms())
    assert left == {"ms": 0, "id": 0}


def test_the_period_in_every_source_line_is_translated():
    # "February 2026" or "latest survey" printed under an answer read in Malay and Indonesian too.
    found = data_i18n.collect()
    terms = data_i18n.load_terms()
    assert "February 2026" in found and "latest survey" in found
    for did, spec in load_contract()["datasets"].items():
        f = DATA_DIR / spec["file"]
        if "{shard}" in spec["file"] or not f.exists():
            continue
        year = json.loads(f.read_text(encoding="utf-8")).get("year")
        if isinstance(year, str) and any(c.isalpha() for c in year):
            assert all(terms.get(year, {}).get(lang) for lang in ("ms", "id")), (did, year)
    published = data_i18n.published("id", {"id.bps.wages"})
    assert published["terms"]["February 2026"] == "Februari 2026"


def test_the_owner_sheet_round_trips_and_checks_corrections(tmp_path):
    sheet = tmp_path / "terms.csv"
    data_i18n.write_terms({"Germany": {"world.wpp.indicators"}, "Answer questions.": {"us.aei.tasks"}}, sheet)
    text = sheet.read_text(encoding="utf-8")
    text = text.replace("Germany,,,", "Germany,Jerman,Jerman,").replace("Answer questions.,,,", "Answer questions.,Jawab.,Jawab.,")
    sheet.write_text(text, encoding="utf-8")
    owner = tmp_path / "owner.csv"
    assert data_i18n.export_owner(owner, sheet) == 2
    # The owner corrects one name and drops a full stop on another.
    back = owner.read_text(encoding="utf-8-sig").replace('"Jawab."', '"Menjawab pertanyaan"').replace('"Jerman"', '"Republik Federal Jerman"')
    returned = tmp_path / "back.csv"
    returned.write_text(back, encoding="utf-8-sig")
    changes, problems = data_i18n.import_owner(returned, write=True, sheet=sheet)
    assert len(problems) == 1 and "full stop" in problems[0]
    assert data_i18n.load_terms(sheet)["Germany"]["id"] == "Jerman"  # nothing written while a problem is left
    back = back.replace('"Menjawab pertanyaan"', '"Menjawab pertanyaan."')
    returned.write_text(back, encoding="utf-8-sig")
    changes, problems = data_i18n.import_owner(returned, write=True, sheet=sheet)
    assert problems == [] and len(changes) == 2
    assert data_i18n.load_terms(sheet)["Germany"] == {"ms": "Jerman", "id": "Republik Federal Jerman"}

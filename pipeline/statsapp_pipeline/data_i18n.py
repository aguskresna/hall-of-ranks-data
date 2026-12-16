"""Names that come from the source data (jobs, countries, religions, languages, fields of study,
causes of death, ...) in the app's other languages (owner 2026-12-11: "translate everything").

TEXT_PATHS says where each dataset keeps text a person sees; every other value (codes, numbers,
keys) is never touched. Each distinct English name is translated once in
questions/i18n/data_terms.csv (en, ms, id, the datasets it appears in). `data-terms` rewrites the
sheet from the built data, keeping the translations already there. Publishing puts
{"paths": {...}, "terms": {english: translated}} under "data" in each language's catalog overlay,
and the app swaps the names in as it loads a dataset. A name with no translation yet (new in the
publisher's latest file) stays English until the sheet has it.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from .common import DATA_DIR, QUESTIONS_DIR, load_contract, load_json

LANGUAGES = ["ms", "id"]
TERMS_FILE = QUESTIONS_DIR / "i18n" / "data_terms.csv"

# Dataset id -> paths of text inside its "data": keys separated by "/", "*" for every key or item.
TEXT_PATHS: dict[str, list[str]] = {
    "world.wpp.indicators": ["countries/*"],
    "world.ilo.earnings": ["countries/*"],
    "world.aei.country": ["countries/*/name"],
    "world.oecd.hours": ["countries/*/name"],
    "world.oecd.time_use": ["countries/*/name"],
    "world.oecd.housing": ["countries/*/name"],
    "world.factbook.religion": ["countries/*/name", "countries/*/groups/*/0"],
    "us.acs.diaspora": ["countries/*/label"],
    "us.acs.languages": ["languages/*/label"],
    "us.acs.degree_earnings": ["fields/*/label"],
    "us.acs.occ_pay_gap": ["occupations/*/label"],
    "us.acs.education": ["levels/*"],
    "us.aei.tasks": ["occupations/*/title", "occupations/*/tasks/*/0"],
    "us.bls.oews": ["occupations/*", "areas/*"],
    "us.bls.projections": ["occupations/*/title"],
    "us.bls.cpi": ["groups/*/label"],
    "us.cdc.causes": ["causes/*/label"],
    "us.fed.scf": ["debt/types/*/label"],
    "my.cpi": ["groups/*/label"],
    "my.population": ["ethnicities/*/1"],
    "my.wages": ["occupations/*"],
    "my.formal_wages": ["sectors/*"],
    "my.life_expectancy": ["ethnicities/*"],
    "my.cars": ["colourNames/*"],
    "my.fuel": ["fuels/*"],
    "id.bps.poverty_line": ["bands/*/0", "period"],
    "id.bps.cpi": ["groups/*/label"],
    "id.bps.wages": ["jobs/*"],
}


def strings_at(data, path: str):
    """Every string at [path] in [data]."""
    parts = path.split("/")

    def walk(node, i):
        if i == len(parts):
            if isinstance(node, str) and node.strip():
                yield node
            return
        key = parts[i]
        if isinstance(node, dict):
            children = node.values() if key == "*" else ([node[key]] if key in node else [])
        elif isinstance(node, list):
            if key == "*":
                children = node
            else:
                children = [node[int(key)]] if key.isdigit() and int(key) < len(node) else []
        else:
            children = []
        for c in children:
            yield from walk(c, i + 1)

    yield from walk(data, 0)


def collect(data_dir: Path = DATA_DIR) -> dict[str, set[str]]:
    """Each English name in the built data -> the datasets it appears in."""
    contract = load_contract(data_dir)["datasets"]
    out: dict[str, set[str]] = {}
    for did, spec in contract.items():
        if not spec.get("file") or "{shard}" in spec["file"]:
            continue
        f = data_dir / spec["file"]
        if not f.exists():
            continue
        envelope = load_json(f)
        # The period every answer prints in its source line ("February 2026", "latest survey").
        year = envelope.get("year")
        if isinstance(year, str) and any(c.isalpha() for c in year):
            out.setdefault(year, set()).add(did)
        data = envelope.get("data", {})
        for p in TEXT_PATHS.get(did, []):
            for s in strings_at(data, p):
                out.setdefault(s, set()).add(did)
    return out


def load_terms(path: Path = TERMS_FILE) -> dict[str, dict[str, str]]:
    """English -> {lang: translation} from the sheet (blank cells left out)."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {
            r["en"]: {lang: r[lang] for lang in LANGUAGES if (r.get(lang) or "").strip()}
            for r in csv.DictReader(f)
        }


def write_terms(found: dict[str, set[str]], path: Path = TERMS_FILE) -> tuple[int, dict[str, int]]:
    """Rewrites the sheet with every name in [found], keeping existing translations. Returns the
    number of rows and how many each language still lacks."""
    old = load_terms(path)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["en", *LANGUAGES, "datasets"])
    missing = {lang: 0 for lang in LANGUAGES}
    for en in sorted(found, key=lambda s: (sorted(found[s])[0], s.casefold())):
        tr = old.get(en, {})
        for lang in LANGUAGES:
            if not tr.get(lang):
                missing[lang] += 1
        w.writerow([en, *(tr.get(lang, "") for lang in LANGUAGES), " ".join(sorted(found[en]))])
    path.write_text(buf.getvalue(), encoding="utf-8", newline="")
    return len(found), missing


def missing(found: dict[str, set[str]], terms: dict[str, dict[str, str]]) -> dict[str, int]:
    return {lang: sum(1 for en in found if not terms.get(en, {}).get(lang)) for lang in LANGUAGES}


def published(lang: str, published_ids: set[str], data_dir: Path = DATA_DIR) -> dict:
    """The "data" part of [lang]'s overlay: where the names are, and their translations (only names
    the published datasets have)."""
    found = collect(data_dir)
    terms = load_terms()
    paths = {did: p for did, p in TEXT_PATHS.items() if did in published_ids}
    out = {}
    for en, ids in found.items():
        tr = terms.get(en, {}).get(lang)
        if tr and tr != en and ids & published_ids:
            out[en] = tr
    return {"paths": paths, "terms": dict(sorted(out.items()))}


# APP_RULES §5.2: the extra Indonesian sheet for the owner, in the layout of
# translations_id_owner.csv. Corrections come back through `data-terms-import`.
OWNER_SHEET = QUESTIONS_DIR / "i18n" / "data_terms_id_owner.csv"

WHERE = {
    "world.wpp.indicators": "Country pickers and results (You vs the world)",
    "world.aei.country": "Country picker: AI use by country",
    "world.oecd.hours": "Country names: hours worked",
    "world.oecd.time_use": "Country picker: your life in hours",
    "world.oecd.housing": "Country picker: years to buy a home",
    "world.factbook.religion": "Country picker and religion names: religions by country",
    "us.acs.diaspora": "Country of birth picker: your diaspora in the US",
    "us.acs.languages": "Language picker: your language community",
    "us.acs.degree_earnings": "Field of study picker: what your degree earns",
    "us.acs.occ_pay_gap": "Job picker: pay gap in your job",
    "us.acs.education": "Education levels: your education rank",
    "us.aei.tasks": "Job picker and job tasks: which of your tasks people do with AI",
    "us.bls.oews": "Job and area pickers: pay in your job",
    "us.bls.projections": "Job picker: your job's outlook",
    "us.bls.cpi": "Spending groups: your personal inflation (US)",
    "us.cdc.causes": "Risk pickers: odds of dying from",
    "us.fed.scf": "Debt types: your debt check",
    "my.cpi": "Spending groups: your personal inflation (Malaysia)",
    "my.population": "Ethnic group picker: your age rank in Malaysia",
    "id.bps.poverty_line": "Class names: your class in Indonesia",
    "id.bps.cpi": "Spending groups: your personal inflation (Indonesia)",
    "id.bps.wages": "Job picker: average pay in Indonesia",
}


def export_owner(path: Path = OWNER_SHEET, sheet: Path = TERMS_FILE) -> int:
    """Writes the owner's Indonesian sheet of the names from the data; returns its row count."""
    with sheet.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerow(["#", "English (do not change)", "Where", "Indonesian (id) - current", "Comment"])
    for i, r in enumerate(rows, 1):
        where = "; ".join(WHERE.get(d, d) for d in r["datasets"].split())
        w.writerow([i, r["en"], where, r.get("id", ""), ""])
    Path(path).write_bytes(buf.getvalue().encode("utf-8-sig"))
    return len(rows)


def import_owner(returned: Path, write: bool = False, sheet: Path = TERMS_FILE) -> tuple[list[str], list[str]]:
    """Checks a returned owner sheet: every English name must be one the sheet has, and an
    Indonesian cell may not be emptied. Returns (changes, problems); with [write] and no problems,
    the changes go into the main sheet."""
    with sheet.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    by_en = {r["en"]: r for r in rows}
    changes, problems = [], []
    with returned.open(encoding="utf-8-sig", newline="") as f:
        for n, r in enumerate(csv.DictReader(f), 2):
            en = r.get("English (do not change)", "")
            new = (r.get("Indonesian (id) - current") or "").strip()
            if en not in by_en:
                problems.append(f"line {n}: English changed or unknown: {en[:60]!r}")
                continue
            if not new:
                problems.append(f"line {n}: Indonesian left empty for {en[:60]!r}")
                continue
            if re.search(r"[a-z)]\.$", en) and not new.endswith("."):  # a sentence, not "N.E.C."
                problems.append(f"line {n}: the English ends with a full stop and the Indonesian doesn't: {en[:60]!r}")
                continue
            if new != by_en[en].get("id", ""):
                changes.append(f"{en[:50]!r}: {by_en[en].get('id', '')[:50]!r} -> {new[:50]!r}")
                by_en[en]["id"] = new
    if write and not problems and changes:
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["en", *LANGUAGES, "datasets"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        sheet.write_text(buf.getvalue(), encoding="utf-8", newline="")
    return changes, problems

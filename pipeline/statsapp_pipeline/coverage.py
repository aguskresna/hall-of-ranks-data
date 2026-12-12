"""Every question that asks for a country must offer the app's home countries.

The app is for people in Malaysia, Indonesia and the United States, so a world question without one
of them is a bug nobody sees until a user looks for their own country (Malaysia was missing from
"pay vs your country's average" because ILOSTAT's Malaysian earnings stop in 1987).

A gap that can't be filled from real data is written down in data/coverage_gaps.json with the
reason, so every gap is a decision. The check fails on any other gap, and on a listed gap that has
since been filled (so the list stays true). It runs in the tests and in the daily data job, so a
data update that drops a country fails before it is deployed.
"""

from __future__ import annotations

import json
from pathlib import Path

from .common import DATA_DIR, QUESTIONS_DIR, load_json

HOME = {"MYS": "Malaysia", "IDN": "Indonesia", "USA": "United States"}
GAPS_FILE = DATA_DIR / "coverage_gaps.json"


def _countries(env: dict, spec: dict) -> set[str]:
    node = env.get("data", {})
    for step in spec.get("path", []):
        node = node.get(step, {}) if isinstance(node, dict) else {}
    keys = set(node) if isinstance(node, dict) else {
        (x[0] if isinstance(x, list) else x.get("value") if isinstance(x, dict) else x) for x in node or []
    }
    first = {f[0] for f in spec.get("first", [])}
    return (keys | first) - set(spec.get("exclude", []))


def report(qdir: Path = QUESTIONS_DIR, data_dir: Path = DATA_DIR) -> tuple[list[str], list[str]]:
    """(problems, lines): problems fail the check; lines are the whole picture, gaps included."""
    contract = load_json(data_dir / "contract.json")["datasets"]
    manifest = load_json(data_dir / "manifest.json").get("datasets", {})
    gaps_path = data_dir / GAPS_FILE.name
    gaps = load_json(gaps_path) if gaps_path.exists() else {}
    problems, lines, seen = [], [], set()
    for f in sorted(qdir.glob("*.json")):
        if f.name == "modes.json":
            continue
        for q in json.loads(f.read_text(encoding="utf-8")):
            for inp in q.get("inputs", []):
                spec = inp.get("optionsFrom") or {}
                did = spec.get("dataset", "")
                if not did.startswith("world."):
                    continue
                if did not in manifest:
                    lines.append(f"{q['id']}: {did} not built yet, question hidden")
                    continue
                have = _countries(load_json(data_dir / contract[did]["file"]), spec)
                for iso, name in HOME.items():
                    known = gaps.get(q["id"], {}).get(iso)
                    seen.add((q["id"], iso))
                    if iso in have and known:
                        problems.append(f"{q['id']}: {name} is now in {did}; remove it from {GAPS_FILE.name}")
                    elif iso not in have and known:
                        lines.append(f"{q['id']}: no {name} ({known})")
                    elif iso not in have:
                        problems.append(f"{q['id']} ({inp['key']}): {name} missing from {did}")
    for qid, by in gaps.items():
        for iso in by:
            if (qid, iso) not in seen:
                problems.append(f"{GAPS_FILE.name}: {qid}/{iso} matches no question that asks for a country")
    return problems, lines

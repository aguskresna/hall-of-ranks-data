"""CPS voting table 1: single years to 79, then 80-84 and 85+ spread over their ages."""

import json

import pandas as pd

from statsapp_pipeline.sources import cps_voting


def table():
    head = [[None] * 18 for _ in range(6)]
    head[4][4], head[4][10] = "Reported registered", "Reported voted"
    rows = []
    for sex in ("BOTH SEXES", "MALE", "FEMALE"):
        rows.append([sex, "Total 18 years and over", 1, 1, 1, 73.6, 0, 0, 0, 0, 1, 65.3] + [None] * 6)
        rows.append([sex, "18 to 24 years", 1, 1, 1, 58.3, 0, 0, 0, 0, 1, 47.7] + [None] * 6)
        for a in range(18, 80):
            rows.append([sex, f"{a} years", 1, 1, 1, 70.0, 0, 0, 0, 0, 1, 50 + a / 10] + [None] * 6)
        rows.append([sex, "80-84 years", 1, 1, 1, 80.0, 0, 0, 0, 0, 1, 74.0] + [None] * 6)
        rows.append([sex, "85 years and over", 1, 1, 1, 77.4, 0, 0, 0, 0, 1, 71.4] + [None] * 6)
    return pd.DataFrame(head + rows)


def test_records(make_ctx):
    cps_voting.build_from(make_ctx("cps_voting"), table(), 2024)
    r = json.loads((make_ctx.data / "us" / "cps_voting.json").read_text(encoding="utf-8"))["data"]["records"]
    assert r["T|all"] == {"registered": 0.736, "voted": 0.653}
    assert r["F|30"]["voted"] == 0.53 and r["F|30"]["ages"] == "30"
    assert r["M|82"]["ages"] == "80–84" and r["M|99"] == {"registered": 0.774, "voted": 0.714, "ages": "85+"}
    assert "T|18-24" not in r  # the ten-year bands are left out: single years cover them

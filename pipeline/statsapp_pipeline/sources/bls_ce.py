"""Consumer Expenditure Surveys (U.S. Bureau of Labor Statistics, public domain): average yearly
spending per consumer unit (household) by income decile, latest calendar year.

Read from the BLS Public Data API v1, which needs no key (25 queries a day, 25 series a query; a
build uses six). Series CXU<item>LB15<nn>M: demographic LB15 is "deciles of income before taxes",
01 = all consumer units, 02..11 = lowest to highest tenth.
"""

from __future__ import annotations

import requests

from ..common import USER_AGENT, PipelineError

SOURCE = "bls_ce"
API = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
ITEMS = {"INCBEFTX": "income", "TOTALEXP": "total", "FOODHOME": "foodHome", "FOODAWAY": "foodAway", "HOUSING": "housing",
         "TRANS": "transport", "HEALTH": "health", "ENTRTAIN": "entertainment", "APPAREL": "apparel", "EDUCATN": "education",
         "INSPENSN": "insurancePensions", "CASHCONT": "giving"}
GROUPS = {"01": "all", **{f"{i + 2:02d}": str(i + 1) for i in range(10)}}


def series_id(item: str, group: str) -> str:
    return f"CXU{item}LB15{group}M"


def _query(ids: list[str], year: int | None = None) -> dict:
    body = {"seriesid": ids}
    if year:
        body.update(startyear=str(year), endyear=str(year))
    r = requests.post(API, json=body, headers={"User-Agent": USER_AGENT}, timeout=60)
    r.raise_for_status()
    d = r.json()
    if d.get("status") != "REQUEST_SUCCEEDED":
        raise PipelineError(f"BLS API: {d.get('status')} {d.get('message')}")
    return {s["seriesID"]: s["data"] for s in d["Results"]["series"]}


def version(ctx) -> str:
    """The newest year of total spending: changes once a year, in September."""
    data = _query([series_id("TOTALEXP", "01")])
    return max((p["year"] for p in data.get(series_id("TOTALEXP", "01"), [])), default="none")


def build(ctx) -> None:
    year = int(version(ctx))
    ids = [series_id(i, g) for i in ITEMS for g in GROUPS]
    values = {}
    for k in range(0, len(ids), 25):
        for sid, points in _query(ids[k:k + 25], year).items():
            for p in points:
                if p["year"] == str(year) and p["period"] == "A01":
                    values[sid] = float(p["value"])
    build_from(ctx, values, year)


def build_from(ctx, values: dict, year: int) -> None:
    records = {}
    for g, group in GROUPS.items():
        for item, name in ITEMS.items():
            v = values.get(series_id(item, g))
            if v is None:
                raise PipelineError(f"No BLS figure for {series_id(item, g)} in {year}")
            if name == "income":
                continue
            records[f"{group}|{name}"] = {"mean": v, "income": values[series_id("INCBEFTX", g)]}
    ctx.write("us.ce.deciles", {"year": year, "items": [n for n in ITEMS.values() if n != "income"], "records": records}, year=year,
              note=f"Average yearly spending per consumer unit in {year}, by tenth of income before taxes (BLS Consumer Expenditure Surveys).")

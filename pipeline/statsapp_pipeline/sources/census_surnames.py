"""Surnames in the 2010 Census (U.S. Census Bureau, public domain): every surname shared by 100 or
more people, with its rank, count, frequency per 100,000 people and the shares by race and Hispanic
origin (suppressed "(S)" cells are left blank).

Sharded by the first two letters of the surname, lowercase, like the baby-name shards.
"""

from __future__ import annotations

import io
import re
import zipfile

import pandas as pd

from ..common import PipelineError

SOURCE = "census_surnames"
URL = "https://www2.census.gov/topics/genealogy/2010surnames/names.zip"
WATCH = [URL]
GROUPS = ["pctwhite", "pctblack", "pctapi", "pctaian", "pct2prace", "pcthispanic"]


def shard_of(name: str) -> str:
    s = re.sub("[^a-z]", "", name.lower())
    return s[:2]


def build(ctx) -> None:
    path = ctx.download(URL, "census_surnames_2010.zip")
    with zipfile.ZipFile(path) as z:
        member = next((n for n in z.namelist() if n.lower().endswith(".csv")), None)
        if not member:
            raise PipelineError("The surnames zip has no CSV")
        df = pd.read_csv(io.BytesIO(z.read(member)), dtype=str, keep_default_na=False)
    build_from(ctx, df)


def build_from(ctx, df: pd.DataFrame) -> None:
    for col in ["name", "rank", "count", "prop100k", *GROUPS]:
        if col not in df.columns:
            raise PipelineError(f"The surnames file has no '{col}' column; found {list(df.columns)}")

    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None  # "(S)": suppressed

    total = 0
    shards: dict[str, dict] = {}
    listed = 0
    for _, r in df.iterrows():
        count = int(float(r["count"]))
        total += count
        name = str(r["name"]).strip().upper()
        if not re.fullmatch(r"[A-Z]+", name):  # the "ALL OTHER NAMES" row
            continue
        listed += 1
        shards.setdefault(shard_of(name), {})[name] = [int(float(r["rank"])), count, num(r["prop100k"]), *[num(r[g]) for g in GROUPS]]
    if not shards:
        raise PipelineError("No surnames found")
    for shard, names in shards.items():
        ctx.write("us.census.surnames", {"names": names}, year=2010, shard=shard)
    ctx.finish_shards("us.census.surnames", year=2010)
    ctx.write("us.census.surname_totals", {"people": total, "listed": listed, "fields": ["rank", "count", "per100k", *GROUPS]}, year=2010,
              note="People counted in the 2010 Census surname file, and how many surnames are listed (those shared by 100 or more people).")

"""Reported voting and registration by sex and age, November elections (U.S. Census Bureau, Current
Population Survey Voting and Registration Supplement, public domain): Table 1 of the latest P20
report. Percentages are of U.S. citizens 18 and over.

The table has single years of age to 79, then 80-84 and 85 and over; every age from 80 to 99 gets
the figure of its published group, and says which group in "ages".
"""

from __future__ import annotations

import re

import pandas as pd

from ..common import PipelineError

SOURCE = "cps_voting"
ELECTION = 2024  # update with the next report: the 2026 midterm tables come out in 2027
URL = f"https://www2.census.gov/programs-surveys/cps/tables/p20/587/vote01_{ELECTION}.xlsx"
WATCH = [URL]
SEXES = {"BOTH SEXES": "T", "MALE": "M", "FEMALE": "F"}


def build(ctx) -> None:
    df = pd.read_excel(ctx.download(URL, f"cps_vote01_{ELECTION}.xlsx"), header=None)
    build_from(ctx, df, ELECTION)


def build_from(ctx, df: pd.DataFrame, election: int) -> None:
    # Columns: sex, age, total population, citizens, registered (n, %), not registered (n, %),
    # no response (n, %), voted (n, %), ... ; percents of citizens.
    if not str(df.iloc[4, 4]).startswith("Reported registered") or not str(df.iloc[4, 10]).startswith("Reported voted"):
        raise PipelineError("The CPS voting table has a new layout: expected registered in column E and voted in column K")
    records = {}
    for _, r in df.iterrows():
        sex = SEXES.get(str(r[0]).strip())
        if not sex or pd.isna(r[1]):
            continue
        label = str(r[1]).strip()
        rec = {"registered": round(float(r[5]) / 100, 3), "voted": round(float(r[11]) / 100, 3)}
        if m := re.fullmatch(r"(\d+) years", label):
            records[f"{sex}|{m[1]}"] = {**rec, "ages": m[1]}
        elif m := re.fullmatch(r"(\d+)-(\d+) years", label):
            for a in range(int(m[1]), int(m[2]) + 1):
                records[f"{sex}|{a}"] = {**rec, "ages": f"{m[1]}–{m[2]}"}
        elif label == "85 years and over":
            for a in range(85, 100):
                records[f"{sex}|{a}"] = {**rec, "ages": "85+"}
        elif label == "Total 18 years and over":
            records[f"{sex}|all"] = rec
    for sex in SEXES.values():
        missing = [a for a in range(18, 100) if f"{sex}|{a}" not in records]
        if missing or f"{sex}|all" not in records:
            raise PipelineError(f"CPS voting: ages {missing[:5]} missing for {sex}")
    ctx.write("us.cps.voting", {"election": election, "records": records}, year=election,
              note=f"Share of U.S. citizens who reported registering and voting in November {election}, by sex and age.")

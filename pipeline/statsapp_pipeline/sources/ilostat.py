"""ILOSTAT (International Labour Organization, CC BY 4.0 for data released from 3 May 2023): average
monthly earnings of employees by sex and age, in local currency, each country's latest year.

Downloaded from the ILOSTAT bulk service (rplumber.ilo.org). Country names come from the UN WPP
indicators so they match the other world questions; build un_wpp first.

ILOSTAT has no Malaysian earnings since 1987, so Malaysia comes from DOSM's Salaries & Wages Survey
(my.wages, built by opendosm): the mean monthly salary of Malaysian citizen employees, by sex. DOSM's
age groups are five years wide and come without employee counts, so they can't be put together
into ILO's ten-year groups; Malaysia has all ages only. Its records say so ("note": "dosm").
"""

from __future__ import annotations

import json

import pandas as pd

from ..common import PipelineError

SOURCE = "ilostat"
DEPENDS = ["un_wpp", "opendosm"]
URL = "https://rplumber.ilo.org/data/indicator/?id=EAR_EMTA_SEX_AGE_NB_A&format=.csv.gz"
WATCH = [URL]
FIRST_YEAR = 2015  # older figures are left out: wages in local currency go stale quickly
SEX = {"SEX_T": "T", "SEX_F": "F", "SEX_M": "M"}
AGES = {"AGE_10YRBANDS_YGE15": "all", "AGE_10YRBANDS_Y15-24": "15-24", "AGE_10YRBANDS_Y25-34": "25-34", "AGE_10YRBANDS_Y35-44": "35-44",
        "AGE_10YRBANDS_Y45-54": "45-54", "AGE_10YRBANDS_Y55-64": "55-64", "AGE_10YRBANDS_YGE65": "65+",
        "AGE_YTHADULT_YGE15": "all", "AGE_AGGREGATE_YGE15": "all"}


def build(ctx) -> None:
    df = pd.read_csv(ctx.download(URL, "ilo_ear_sex_age.csv.gz"))
    wpp_path = ctx.data_dir / ctx.contract["datasets"]["world.wpp.indicators"]["file"]
    if not wpp_path.exists():
        raise PipelineError("Build un_wpp first: ILOSTAT uses its country names")
    with open(wpp_path, encoding="utf-8") as f:
        names = json.load(f)["data"]["countries"]
    wages_path = ctx.data_dir / ctx.contract["datasets"]["my.wages"]["file"]
    my_wages = None
    if wages_path.exists():
        with open(wages_path, encoding="utf-8") as f:
            env = json.load(f)
        my_wages = (env["data"], env.get("year"))
    build_from(ctx, df, names, my_wages)


def build_from(ctx, df: pd.DataFrame, names: dict, my_wages: tuple[dict, int] | None = None) -> None:
    for col in ("ref_area", "sex", "classif1", "time", "obs_value"):
        if col not in df.columns:
            raise PipelineError(f"The ILOSTAT file has no '{col}' column; found {list(df.columns)}")
    df = df[df["sex"].isin(SEX) & df["classif1"].isin(AGES) & df["obs_value"].notna() & (df["time"] >= FIRST_YEAR)]
    df = df[df["ref_area"].isin(names)]
    records, countries, years = {}, {}, {}
    for iso, rows in df.groupby("ref_area"):
        year = int(rows["time"].max())
        rows = rows[rows["time"] == year]
        # Prefer the ten-year bands; the "all ages" total may come from any of the age breakdowns.
        rows = rows.assign(_pref=rows["classif1"].str.startswith("AGE_10YRBANDS").astype(int)).sort_values("_pref", ascending=False)
        for _, r in rows.iterrows():
            key = f"{iso}|{SEX[r['sex']]}|{AGES[r['classif1']]}"
            records.setdefault(key, {"value": round(float(r["obs_value"]), 2), "year": year})
        if f"{iso}|T|all" in records:
            countries[iso] = names[iso]
            years[iso] = year
    if not countries:
        raise PipelineError("No ILOSTAT earnings matched the UN country list")
    if my_wages and "MYS" in names and "MYS" not in countries:
        data, year = my_wages
        for sex, key in (("T", "both"), ("F", "female"), ("M", "male")):
            rec = (data.get("byState") or {}).get(f"Malaysia|{key}")
            if rec and rec.get("mean"):
                records[f"MYS|{sex}|all"] = {"value": float(rec["mean"]), "year": int(year), "note": "dosm"}
        if "MYS|T|all" in records:
            countries["MYS"] = names["MYS"]
            years["MYS"] = int(year)
    records = {k: v for k, v in records.items() if k.split("|")[0] in countries}
    ctx.write("world.ilo.earnings", {"countries": dict(sorted(countries.items(), key=lambda kv: kv[1])), "records": records},
              year=max(years.values()), note=f"Average monthly earnings of employees in local currency, each country's latest year from {FIRST_YEAR}.")

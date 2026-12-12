"""Weekly retail fuel prices in Malaysia (Ministry of Finance via data.gov.my, CC BY 4.0), since 2017.

Builds each year's average price per litre and the latest week's prices. Save a CSV as
pipeline/manual/datagovmy_fuel/fuelprice.csv if the download fails.
"""

from __future__ import annotations

import pandas as pd

from ..common import PipelineError

SOURCE = "datagovmy_fuel"
URL = "https://storage.data.gov.my/commodities/fuelprice.parquet"
PAGE = "https://data.gov.my/data-catalogue/fuelprice"
WATCH = [URL]
MANUAL = ["fuelprice.csv"]
FUELS = {"ron95": "RON95", "ron95_budi95": "RON95 (BUDI95 subsidy)", "ron97": "RON97", "diesel": "Diesel (Peninsular)", "diesel_eastmsia": "Diesel (Sabah, Sarawak, Labuan)"}


def frame(ctx) -> pd.DataFrame:
    for folder in (ctx.manual_dir, ctx.raw):
        if (folder / "fuelprice.csv").exists():
            return pd.read_csv(folder / "fuelprice.csv")
    try:
        return pd.read_parquet(ctx.download(URL, "fuelprice.parquet"))
    except Exception as e:
        raise PipelineError(f"Couldn't get the fuel prices ({e}). Download the CSV from {PAGE} and save it as {ctx.manual_dir / 'fuelprice.csv'}")


def build(ctx) -> None:
    build_from(ctx, frame(ctx))


def build_from(ctx, df: pd.DataFrame) -> None:
    if "series_type" in df.columns:
        df = df[df["series_type"] == "level"]
    df = df.assign(_d=pd.to_datetime(df["date"])).sort_values("_d")
    fuels = [f for f in FUELS if f in df.columns]
    if not fuels:
        raise PipelineError(f"No fuel columns found; found {list(df.columns)}")
    years = {}
    for y, rows in df.groupby(df["_d"].dt.year):
        rec = {f: round(float(rows[f].mean()), 2) for f in fuels if rows[f].notna().any()}
        if rec:
            years[str(int(y))] = rec
    last = df.iloc[-1]
    latest = {f: round(float(last[f]), 2) for f in fuels if pd.notna(last[f])}
    ctx.write("my.fuel", {"latestDate": last["_d"].strftime("%Y-%m-%d"), "latest": latest, "years": years,
                          "fuels": {f: FUELS[f] for f in fuels}},
              year=int(last["_d"].year), note="Ringgit per litre. Years hold the average of that year's weekly prices.")

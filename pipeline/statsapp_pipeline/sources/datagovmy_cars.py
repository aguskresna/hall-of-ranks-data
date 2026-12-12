"""New car registrations in Malaysia (Road Transport Department via data.gov.my, CC BY 4.0).

One parquet file per year of registrations (date, type, maker, model, colour, fuel, state). Only
counts are published here: registrations per model of the latest complete year, the colours of
each model, and the model's rank. Save a file as pipeline/manual/datagovmy_cars/cars_<year>.parquet
if the download fails.
"""

from __future__ import annotations

import pandas as pd

from ..common import PipelineError

SOURCE = "datagovmy_cars"
URL = "https://storage.data.gov.my/transportation/cars_{year}.parquet"
PAGE = "https://data.gov.my/data-catalogue/registration_transactions_car"
MIN_COUNT = 50  # models with fewer registrations in the year are left out of the list (still counted in the total)


def watch(ctx) -> list[str]:
    return [URL.format(year=ctx.today.year - 1)]


def frame(ctx, year: int) -> pd.DataFrame:
    name = f"cars_{year}.parquet"
    for folder in (ctx.manual_dir, ctx.raw):
        if (folder / name).exists():
            return pd.read_parquet(folder / name)
    try:
        return pd.read_parquet(ctx.download(URL.format(year=year), name))
    except Exception as e:
        raise PipelineError(f"Couldn't get {name} ({e}). Download it from {PAGE} and save it as {ctx.manual_dir / name}")


def build(ctx) -> None:
    year = ctx.today.year - 1  # the latest complete year
    build_from(ctx, frame(ctx, year), year)


def build_from(ctx, df: pd.DataFrame, year: int) -> None:
    for col in ("maker", "model", "colour"):
        if col not in df.columns:
            raise PipelineError(f"The car file has no '{col}' column; found {list(df.columns)}")
    df = df.assign(maker=df["maker"].astype(str).str.strip(), model=df["model"].astype(str).str.strip(),
                   colour=df["colour"].astype(str).str.strip().str.lower())
    total = int(len(df))
    counts = df.groupby(["maker", "model"]).size().sort_values(ascending=False)
    models = {}
    for rank, ((maker, model), n) in enumerate(counts.items(), start=1):
        if n < MIN_COUNT:
            break
        rows = df[(df["maker"] == maker) & (df["model"] == model)]
        colours = rows["colour"].value_counts(normalize=True)
        models[f"{maker}|{model}"] = {
            "label": f"{maker} {model}", "count": int(n), "rank": rank, "share": round(n / total, 5),
            "colours": {str(c): round(float(s), 4) for c, s in colours.items() if s >= 0.001},
        }
    if not models:
        raise PipelineError("No car models found")
    colours = df["colour"].value_counts(normalize=True)
    ctx.write("my.cars", {"year": year, "total": total, "models": models, "modelCount": int(len(counts)),
                          "colours": {str(c): round(float(s), 4) for c, s in colours.items() if s >= 0.001},
                          "colourNames": {str(c): str(c).replace("_", " ").capitalize() for c, s in colours.items() if s >= 0.001}},
              year=year, note=f"New cars registered in {year}, by make and model; models with fewer than {MIN_COUNT} registrations are left out of the list.")

"""ILOSTAT earnings: the latest year per country, ten-year age bands preferred."""

import pandas as pd

from statsapp_pipeline.sources import ilostat


def row(area, sex, age, year, value):
    return {"ref_area": area, "source": "x", "indicator": "EAR_EMTA_SEX_AGE_NB", "sex": sex, "classif1": age, "time": year, "obs_value": value}


def test_latest_year_and_bands(make_ctx, read):
    df = pd.DataFrame([
        row("IDN", "SEX_T", "AGE_10YRBANDS_YGE15", 2023, 2_700_000), row("IDN", "SEX_T", "AGE_10YRBANDS_YGE15", 2024, 2_861_252.44),
        row("IDN", "SEX_F", "AGE_10YRBANDS_Y25-34", 2024, 2_583_928.14), row("IDN", "SEX_T", "AGE_YTHADULT_YGE15", 2024, 1),
        row("USA", "SEX_T", "AGE_YTHADULT_YGE15", 2025, 6272.93), row("FRA", "SEX_T", "AGE_10YRBANDS_YGE15", 2010, 3000),
        row("ZZZ", "SEX_T", "AGE_10YRBANDS_YGE15", 2024, 5),
    ])
    ilostat.build_from(make_ctx("ilostat"), df, {"IDN": "Indonesia", "USA": "United States of America", "FRA": "France"})
    d = read(make_ctx.data, "world.ilo.earnings")["data"]
    assert d["countries"] == {"IDN": "Indonesia", "USA": "United States of America"}  # France only before 2015; ZZZ not a UN country
    r = d["records"]
    assert r["IDN|T|all"] == {"value": 2861252.44, "year": 2024}  # the ten-year band total wins over the youth/adult one
    assert r["IDN|F|25-34"]["value"] == 2583928.14 and r["USA|T|all"]["year"] == 2025

"""2010 Census surnames: sharded by two letters, suppressed cells blank, the catch-all row counted only."""

import pandas as pd

from statsapp_pipeline.sources import census_surnames


def test_shards_and_totals(make_ctx, read):
    cols = ["name", "rank", "count", "prop100k", "cum_prop100k", "pctwhite", "pctblack", "pctapi", "pctaian", "pct2prace", "pcthispanic"]
    df = pd.DataFrame([
        ["SMITH", "1", "2442977", "828.19", "828.19", "70.9", "23.11", "0.5", "0.89", "2.19", "2.4"],
        ["SMALL", "900", "60000", "20.3", "900", "80", "(S)", "1", "1", "2", "3"],
        ["GARCIA", "6", "1166120", "395.32", "2000", "5.38", "0.45", "1.41", "0.47", "0.26", "92.03"],
        ["ALL OTHER NAMES", "0", "29312001", "9936.97", "100000", "66.65", "8.53", "4.7", "1.03", "1.85", "17.25"],
    ], columns=cols)
    census_surnames.build_from(make_ctx("census_surnames"), df)
    sm = read(make_ctx.data, "us.census.surnames", "sm")["data"]["names"]
    assert sm["SMITH"][:3] == [1, 2442977, 828.19] and sm["SMALL"][4] is None
    assert "GARCIA" in read(make_ctx.data, "us.census.surnames", "ga")["data"]["names"]
    t = read(make_ctx.data, "us.census.surname_totals")["data"]
    assert t["people"] == 2442977 + 60000 + 1166120 + 29312001 and t["listed"] == 3

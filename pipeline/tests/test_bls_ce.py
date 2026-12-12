"""BLS Consumer Expenditure deciles: series LB15 01..11 for each item."""

import pytest

from statsapp_pipeline.common import PipelineError
from statsapp_pipeline.sources import bls_ce


def test_records(make_ctx, read):
    values = {bls_ce.series_id(i, g): 1000.0 * (n + 1) + k for n, i in enumerate(bls_ce.ITEMS) for k, g in enumerate(bls_ce.GROUPS)}
    bls_ce.build_from(make_ctx("bls_ce"), values, 2025)
    d = read(make_ctx.data, "us.ce.deciles")["data"]
    assert d["year"] == 2025 and "income" not in d["items"]
    assert d["records"]["1|housing"] == {"mean": values[bls_ce.series_id("HOUSING", "02")], "income": values[bls_ce.series_id("INCBEFTX", "02")]}
    assert d["records"]["all|total"]["mean"] == values[bls_ce.series_id("TOTALEXP", "01")]


def test_missing_series_fails(make_ctx):
    with pytest.raises(PipelineError):
        bls_ce.build_from(make_ctx("bls_ce"), {}, 2025)

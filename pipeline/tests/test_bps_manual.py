"""The hand-copied BPS tables in pipeline/manual/bps/ build, and a few figures match BPS's pages."""

import json
import shutil
from pathlib import Path

from statsapp_pipeline.sources import bps

MANUAL = Path(__file__).resolve().parents[1] / "manual" / "bps"


def test_real_manual_tables_build(make_ctx):
    ctx = make_ctx("bps")
    ctx.manual_dir.mkdir(parents=True, exist_ok=True)
    for name in bps.MANUAL:
        if (MANUAL / name).exists():
            shutil.copy(MANUAL / name, ctx.manual_dir / name)
    bps.build(ctx)
    assert "id.bps.wages" in ctx.written and "id.bps.cpi" in ctx.written

    def data(id_):
        contract = json.loads((make_ctx.data / "contract.json").read_text(encoding="utf-8"))
        return json.loads((make_ctx.data / contract["datasets"][id_]["file"]).read_text(encoding="utf-8"))

    wages = data("id.bps.wages")
    by = wages["data"]["byProvinceJob"]
    assert by["Indonesia|all"] == 3287675 and by["DKI Jakarta|all"] == 5229472 and by["Bali|Sales workers"] == 3432401
    assert "DKI Jakarta|Administrative and managerial workers" not in by  # BPS shows "-" there
    assert wages["data"]["byAge"]["60+"] == 2695055 and len(wages["data"]["jobs"]) == 8
    assert len(wages["citation"]["tables"]) == 2

    cpi = data("id.bps.cpi")
    assert cpi["data"]["asOf"] == "2026-11" and cpi["data"]["overall"] == 0.0301
    assert cpi["data"]["groups"]["07"]["change"] == 0.0212 and len(cpi["data"]["groups"]) == 11
    assert len(cpi["citation"]["tables"]) == 12

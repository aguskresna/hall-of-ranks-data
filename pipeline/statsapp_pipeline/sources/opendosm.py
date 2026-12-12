"""OpenDOSM (Department of Statistics Malaysia, CC BY 4.0): household income percentiles, wages,
population, life tables and consumer prices.

Each table is fetched from the OpenDOSM file store as parquet (needs pyarrow). If a download fails,
open the catalogue page printed in the error, download the CSV and save it as
pipeline/manual/opendosm/<catalogue id>.csv; the builder prefers a saved file when one exists.

The readers look for columns by name and say what they found when a layout differs, because the
catalogue occasionally renames columns between releases.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from ..common import PipelineError, latest, pick_column

SOURCE = "opendosm"
STORE = "https://storage.dosm.gov.my"
CATALOGUE = "https://open.dosm.gov.my/data-catalogue/{id}"

# Catalogue ids and the file-store paths to try for each.
FILES = {
    "hies_malaysia_percentile": ["hies/hies_malaysia_percentile.parquet"],
    "hies_state_percentile": ["hies/hies_state_percentile.parquet"],
    "hh_profile_state": ["demography/hh_lq_state.parquet"],
    "wages_state": ["labour/wages_state.parquet", "labour/salaries_state.parquet"],
    "wages_age": ["labour/wages_age.parquet", "labour/salaries_age.parquet"],
    "wages_education": ["labour/wages_education.parquet", "labour/salaries_education.parquet"],
    "population_state": ["population/population_state.parquet"],
    "population_malaysia": ["population/population_malaysia.parquet"],
    "lifetables": ["demography/lifetables.parquet", "population/lifetables.parquet"],
    "lifetables_state": ["demography/lifetables_state.parquet", "population/lifetables_state.parquet"],
    "cpi_headline": ["cpi/cpi_2d.parquet", "cpi/cpi_headline.parquet"],
    "formal_wages_percentile": ["labour/formal_wages_percentile.parquet"],
    "formal_wages_state": ["labour/formal_wages_state.parquet"],
    "formal_wages_msic_age": ["labour/formal_wages_msic_age.parquet"],
    "wages_occupation": ["labour/wages_occupation.parquet"],
    "life_expectancy": ["demography/life_expectancy.parquet"],
    "life_expectancy_state_ethnic": ["demography/life_expectancy_state_ethnic.parquet"],
    "hh_income": ["hies/hh_income.parquet"],
    "hies_state": ["hies/hies_state.parquet"],
    "hies_district": ["hies/hies_district.parquet"],
    "marriages_age": ["demography/marriages_age.parquet"],
    "marriages_state_age": ["demography/marriages_state_age.parquet"],
    "lfs_state_sex": ["labour/lfs_state_sex.parquet"],
    "lfs_year_sex": ["labour/lfs_year_sex.parquet"],
}

ETHNICITY = {
    "overall": "Everyone", "bumi": "Bumiputera", "bumi_malay": "Malay", "bumi_other": "Other Bumiputera",
    "chinese": "Chinese", "indian": "Indian", "other_citizen": "Other citizens", "other_noncitizen": "Non-citizens",
}
SEX = {"both": "both", "overall": "both", "all": "both", "total": "both", "male": "male", "female": "female", "lelaki": "male", "perempuan": "female"}
CPI_DIVISIONS = {
    "01": "Food and drinks", "02": "Alcohol and tobacco", "03": "Clothing and footwear", "04": "Housing and utilities",
    "05": "Furnishings and household upkeep", "06": "Health", "07": "Transport", "08": "Information and communication",
    "09": "Recreation, sport and culture", "10": "Education", "11": "Restaurants and accommodation",
    "12": "Insurance and financial services", "13": "Personal care and other",
}
OCCUPATIONS = {
    "managers": "Managers", "professionals": "Professionals", "technicians": "Technicians and associate professionals",
    "clerical": "Clerical support workers", "service_sales": "Service and sales workers",
    "agriculture": "Skilled agricultural, forestry and fishery workers", "craft": "Craft and related trades workers",
    "operators": "Plant and machine operators and assemblers", "elementary": "Elementary occupations",
}
SECTORS = {"agriculture": "Agriculture", "mining": "Mining and quarrying", "manufacturing": "Manufacturing",
           "construction": "Construction", "services": "Services"}
LE_ETHNICITY = {"overall": "Everyone", "citizen": "Citizens", "bumi": "Bumiputera", "bumi_malay": "Malay",
                "bumi_other": "Other Bumiputera", "chinese": "Chinese", "indian": "Indian", "noncitizen": "Non-citizens"}


MANUAL = [f"{cid}.csv" for cid in FILES]


def watch(ctx) -> list[str]:
    return [f"{STORE}/{paths[0]}" for paths in FILES.values()]


def frame(ctx, catalogue_id: str) -> pd.DataFrame:
    """A catalogue table from a saved file, or downloaded from the file store."""
    for folder in (ctx.manual_dir, ctx.raw):
        for ext in ("csv", "parquet"):
            path = folder / f"{catalogue_id}.{ext}"
            if path.exists():
                return pd.read_csv(path) if ext == "csv" else pd.read_parquet(path)
    errors = []
    for rel in FILES[catalogue_id]:
        try:
            path = ctx.download(f"{STORE}/{rel}", f"{catalogue_id}.parquet")
            return pd.read_parquet(path)
        except Exception as e:  # moved file, no pyarrow, network refused
            errors.append(str(e))
    raise PipelineError(
        f"Couldn't get {catalogue_id} ({'; '.join(errors)}). Download the CSV from {CATALOGUE.format(id=catalogue_id)} "
        f"and save it as {ctx.manual_dir / (catalogue_id + '.csv')}"
    )


def norm_sex(v) -> str:
    return SEX.get(str(v).strip().lower(), str(v).strip().lower())


def norm_age(v) -> str:
    """'15 - 19', '15–19', '15_19' -> '15-19'; '60 & above', '60 and over' -> '60+'."""
    s = str(v).strip().lower()
    if s in ("overall", "all", "total"):
        return "overall"
    m = re.match(r"^(\d+)\s*(?:\+|&\s*above|and\s*(?:above|over)|plus)$", s)
    if m:
        return f"{m.group(1)}+"
    m = re.match(r"^(\d+)\s*[-–_ ]+\s*(\d+)$", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    return s


def age_start(label: str) -> int:
    m = re.match(r"^(\d+)", label)
    return int(m.group(1)) if m else -1


def thresholds(rows: pd.DataFrame) -> tuple[list[float], list[int]]:
    """Percentile cut points and their positions (0..100) from a percentile table (1..100).

    DOSM gives each percentile's minimum and maximum. The maximum of percentile k is the cut point at
    position k. DOSM leaves the bottom of the 1st and the top of the 100th percentile blank (open ends),
    so those positions are only published when the table has them; nothing is estimated.
    """
    pct = pick_column(rows, ["percentile"], "percentile")
    value = pick_column(rows, ["income", "value", "amount"], "income")
    var = next((c for c in rows.columns if c.lower() == "variable"), None)
    if var:
        piv = rows.pivot_table(index=pct, columns=var, values=value, aggfunc="first")
        cols = {str(c).lower(): c for c in piv.columns}
        if "maximum" not in cols:
            raise PipelineError(f"The percentile table has no 'maximum' rows; found {list(cols)}")
        piv = piv.reindex(range(1, 101))
        top = piv[cols["maximum"]].astype("Float64")
        known = {int(k): float(v) for k, v in top.items() if not pd.isna(v)}
        if "minimum" in cols and not pd.isna(piv[cols["minimum"]].iloc[0]):
            known[0] = float(piv[cols["minimum"]].iloc[0])
    else:
        vals = rows.sort_values(pct)[value].to_numpy(dtype=float)
        if len(vals) == 101:
            known = {i: float(v) for i, v in enumerate(vals)}
        elif len(vals) == 100:
            known = {i + 1: float(v) for i, v in enumerate(vals)}
        else:
            raise PipelineError(f"Expected 100 percentiles, found {len(vals)}")
    positions = sorted(known)
    if positions != list(range(positions[0], positions[-1] + 1)) or len(positions) < 99:
        raise PipelineError(f"Percentile table has gaps: cut points at {positions}")
    q = np.maximum.accumulate(np.clip([known[k] for k in positions], 0, None))
    return [round(float(x)) for x in q], positions


def year_of(rows: pd.DataFrame):
    if "date" in rows.columns:
        return int(str(rows["date"].max())[:4])
    return None


def hies(ctx) -> None:
    groups, years, positions = {}, {}, {}
    nat = latest(frame(ctx, "hies_malaysia_percentile"))
    groups["Malaysia"], positions["Malaysia"] = thresholds(nat)
    years["Malaysia"] = year_of(nat)
    states = latest(frame(ctx, "hies_state_percentile"))
    state_col = pick_column(states, ["state"], "state")
    for state, rows in states.groupby(state_col):
        groups[str(state)], positions[str(state)] = thresholds(rows)
        years[str(state)] = year_of(rows)
    # One set of positions for every group, so the app reads them once.
    common = sorted(set.intersection(*(set(p) for p in positions.values())))
    for g, p in positions.items():
        groups[g] = [v for k, v in zip(p, groups[g]) if k in common]
    # Households in each state at the latest census: the app turns a percentile into a rank out of this many.
    hh = latest(frame(ctx, "hh_profile_state"))
    hh_state = pick_column(hh, ["state"], "state")
    hh_count = pick_column(hh, ["households"], "households")
    households = {str(st): int(v) for st, v in zip(hh[hh_state], hh[hh_count]) if pd.notna(v)}
    if "Malaysia" not in households:
        households["Malaysia"] = sum(v for k, v in households.items() if k in groups)
    households = {k: v for k, v in households.items() if k in groups}
    ctx.write("my.hies.percentile", {
        "unit": "RM/month", "p": common, "groups": groups, "years": years,
        "households": households, "householdsYear": year_of(hh),
    }, year=years["Malaysia"],
              note="Cut points between percentiles of monthly gross household income. DOSM leaves the open ends blank, so the lowest and highest 1% have no cut point. "
                   "Household counts are from the latest population census.")


def wage_table(df: pd.DataFrame, dim_candidates: list[str], what: str, norm=str) -> tuple[dict, list[str]]:
    df = latest(df)
    wage_table.year = year_of(df)
    dim = pick_column(df, dim_candidates, what)
    sex = pick_column(df, ["sex"], "sex")
    var = next((c for c in df.columns if c.lower() == "variable"), None)
    out = {}
    order = list(dict.fromkeys(norm(v) for v in df[dim]))  # the publisher's order, before any pivot sorts it
    if var:
        value = pick_column(df, ["salary", "wages", "value", "income"], "value")
        df = df.pivot_table(index=[dim, sex], columns=var, values=value, aggfunc="first").reset_index()
    cols = {str(c).lower(): c for c in df.columns}
    median = next((cols[c] for c in cols if "median" in c), None)
    mean = next((cols[c] for c in cols if "mean" in c), None)
    if median is None:
        raise PipelineError(f"No median column for {what}; found {list(df.columns)}")
    for _, row in df.iterrows():
        key = norm(row[dim])
        out[f"{key}|{norm_sex(row[sex])}"] = {"median": round(float(row[median])), "mean": round(float(row[mean])) if mean else None}
    return out, order


def wages(ctx) -> None:
    by_state, _ = wage_table(frame(ctx, "wages_state"), ["state"], "state")
    by_age, _ = wage_table(frame(ctx, "wages_age"), ["age", "age_group"], "age group", norm_age)
    by_edu, levels = wage_table(frame(ctx, "wages_education"), ["education", "edu", "qualification"], "education")
    year = wage_table.year
    by_occ, _ = wage_table(frame(ctx, "wages_occupation"), ["occupation"], "occupation")
    wage_table.year = year
    ctx.write("my.wages", {"byState": by_state, "byAge": by_age, "byEducation": by_edu, "educationLevels": [l for l in levels if l.lower() not in ("overall", "all")],
                           "byOccupation": by_occ, "occupations": OCCUPATIONS},
              year=wage_table.year or ctx.today.year, note="Monthly salaries and wages of Malaysian citizen employees.")


def population(ctx) -> None:
    df = latest(frame(ctx, "population_state"))
    state = pick_column(df, ["state"], "state")
    if not (df[state] == "Malaysia").any():  # the state table has no national rows; DOSM publishes them separately
        nat = latest(frame(ctx, "population_malaysia"))
        df = pd.concat([df, nat.assign(**{state: "Malaysia"})], ignore_index=True)
    sex = pick_column(df, ["sex"], "sex")
    age = pick_column(df, ["age"], "age")
    eth = pick_column(df, ["ethnicity"], "ethnicity")
    value = pick_column(df, ["population", "value"], "population")
    df = df.assign(_age=df[age].map(norm_age), _sex=df[sex].map(norm_sex))
    df = df[df["_age"] != "overall"]
    labels = sorted(df["_age"].unique(), key=age_start)
    groups = {}
    for (st, sx, et), rows in df.groupby([state, "_sex", eth]):
        s = rows.groupby("_age")[value].sum().reindex(labels).fillna(0)
        groups[f"{st}|{sx}|{et}"] = [round(float(v), 2) for v in s]
    codes = sorted(df[eth].unique(), key=lambda c: (c != "overall", list(ETHNICITY).index(c) if c in ETHNICITY else 99, c))
    ctx.write("my.population", {"ageGroups": labels, "ethnicities": [[c, ETHNICITY.get(c, str(c).replace("_", " ").capitalize())] for c in codes], "groups": groups},
              year=year_of(df), note="Thousands of people.")


def lifetables(ctx) -> None:
    tables = {}
    for cid in ("lifetables", "lifetables_state"):
        try:
            df = latest(frame(ctx, cid))
        except PipelineError as e:
            if cid == "lifetables":
                ctx.log(f"  {e}")
                continue
            raise
        eth = next((c for c in df.columns if c.lower() == "ethnicity"), None)
        if eth:  # the national table is also split by ethnicity; the app uses everyone
            df = df[df[eth].astype(str).str.lower() == "overall"]
        sex = pick_column(df, ["sex"], "sex")
        age = pick_column(df, ["age"], "age")
        state = next((c for c in df.columns if c.lower() == "state"), None)
        var = next((c for c in df.columns if c.lower() == "variable"), None)
        if var:
            value = pick_column(df, ["value"], "value")
            df = df.pivot_table(index=[c for c in (state, sex, age) if c], columns=var, values=value, aggfunc="first").reset_index()
        lx = pick_column(df, ["lx", "survivors"], "lx")
        ex = pick_column(df, ["ex", "life_expectancy"], "ex")
        df = df.assign(_age=df[age].map(lambda v: age_start(norm_age(v))))
        for keys, rows in df.groupby([c for c in (state, sex) if c]):
            keys = keys if isinstance(keys, tuple) else (keys,)
            st, sx = (keys if state else ("Malaysia", keys[0]))
            rows = rows.sort_values("_age")
            tables[f"{st}|{norm_sex(sx)}"] = {"ages": rows["_age"].astype(int).tolist(), "lx": [round(float(v)) for v in rows[lx]], "ex": [round(float(v), 2) for v in rows[ex]]}
    if not tables:
        raise PipelineError("No life tables found")
    ctx.write("my.lifetables", {"tables": tables}, year=year_of(df) or ctx.today.year, note="Abridged life tables; the oldest group is open-ended. DOSM marks the latest year as an estimate and the year before as preliminary.")


def cpi(ctx) -> None:
    df = frame(ctx, "cpi_headline")
    date = pick_column(df, ["date"], "date")
    div = pick_column(df, ["division"], "division")
    index = pick_column(df, ["index", "value"], "index")
    df = df.assign(_d=pd.to_datetime(df[date]))
    last = df["_d"].max()
    prior = last - pd.DateOffset(years=1)
    now = df[df["_d"] == last].set_index(div)[index]
    then = df[df["_d"] == prior].set_index(div)[index]
    change = (now / then - 1).dropna()
    if "overall" not in change.index:
        raise PipelineError("The CPI table has no 'overall' division")
    groups = {str(k): {"label": CPI_DIVISIONS.get(str(k), str(k)), "change": round(float(v), 4)} for k, v in change.items() if str(k) != "overall"}
    ctx.write("my.cpi", {"asOf": last.strftime("%Y-%m"), "overall": round(float(change["overall"]), 4), "groups": groups}, year=last.year)


def month_of(rows: pd.DataFrame) -> str:
    return str(pd.to_datetime(rows["date"]).max().strftime("%Y-%m"))


def formal_wages(ctx) -> None:
    """EPF-based monthly wages of formal-sector employees: deciles, state medians, sector x age medians."""
    pct = latest(frame(ctx, "formal_wages_percentile"))
    row = pct.iloc[0]
    positions = [10, 20, 30, 40, 50, 60, 70, 80, 90]
    q = [float(row[f"p{k}"]) for k in positions]
    if any(pd.isna(v) for v in q):
        raise PipelineError("The formal wage percentile table has blank deciles")
    q = [round(float(x)) for x in np.maximum.accumulate(q)]
    st = latest(frame(ctx, "formal_wages_state"))
    by_state = {str(r["state"]): {"median": round(float(r["wages_median"])), "employees": int(r["employees"])}
                for _, r in st.iterrows() if pd.notna(r["wages_median"])}
    sa = latest(frame(ctx, "formal_wages_msic_age"))
    by_sector_age = {}
    for _, r in sa.iterrows():
        if pd.isna(r["wages_median"]) or str(r["sector"]) not in SECTORS:
            continue
        age = {"below_20": "<20", "65_above": "65+"}.get(str(r["age"]), str(r["age"]))
        by_sector_age[f"{r['sector']}|{age}"] = {"median": round(float(r["wages_median"])), "employees": int(r["employees"])}
    ages = ["<20", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64", "65+"]
    ctx.write("my.formal_wages", {
        "asOf": month_of(pct), "p": positions, "groups": {"Malaysia": q}, "byState": by_state,
        "bySectorAge": by_sector_age, "sectors": SECTORS, "ages": ages,
    }, year=year_of(pct), note="Monthly wages of formal-sector employees (EPF contributors), as of the month in asOf. "
                               "DOSM publishes deciles only, so the bottom and top 10% have no cut points.")


def life_expectancy(ctx) -> None:
    st = latest(frame(ctx, "life_expectancy_state_ethnic"))
    nat = latest(frame(ctx, "life_expectancy"))
    out: dict[str, dict] = {}
    for df, state in ((st, None), (nat, "Malaysia")):
        for _, r in df.iterrows():
            if pd.isna(r["life_expectancy"]):
                continue
            place = state or str(r["state"])
            out.setdefault(place, {})[f"{norm_sex(r['sex'])}|{r['ethnicity']}"] = round(float(r["life_expectancy"]), 1)
    ctx.write("my.life_expectancy", {"e0": out, "ethnicities": LE_ETHNICITY, "states": sorted(k for k in out if k != "Malaysia")},
              year=year_of(st), note="Life expectancy at birth by state, sex and ethnic group. DOSM marks the latest year as an estimate.")


def districts(ctx) -> None:
    dist = frame(ctx, "hies_district")
    dist = dist[pd.to_datetime(dist["date"]) == pd.to_datetime(dist["date"]).max()]
    states = latest(frame(ctx, "hies_state"))
    nat = latest(frame(ctx, "hh_income"))

    def rec(r):
        out = {"incomeMedian": round(float(r["income_median"])), "incomeMean": round(float(r["income_mean"]))}
        for k, col in (("spendMean", "expenditure_mean"), ("gini", "gini"), ("poverty", "poverty")):
            if col in r and pd.notna(r[col]):
                out[k] = round(float(r[col]), 3) if k == "gini" else (round(float(r[col]) / 100, 3) if k == "poverty" else round(float(r[col])))
        return out

    districts_ = {f"{r['state']}|{r['district']}": rec(r) for _, r in dist.iterrows() if pd.notna(r["income_median"])}
    names = {k: f"{k.split('|')[1]}, {k.split('|')[0]}" for k in districts_}
    by_state = {str(r["state"]): rec(r) for _, r in states.iterrows() if pd.notna(r["income_median"])}
    by_state["Malaysia"] = rec(nat.iloc[0])
    ctx.write("my.hies.district", {"districts": districts_, "names": dict(sorted(names.items(), key=lambda kv: kv[1])), "states": by_state},
              year=year_of(dist), note="Monthly gross household income (median and mean), mean household spending, Gini and the share in absolute poverty, by district and state.")


def marriages(ctx) -> None:
    st = latest(frame(ctx, "marriages_state_age"))
    nat = latest(frame(ctx, "marriages_age")).assign(state="Malaysia")
    df = pd.concat([st, nat], ignore_index=True)
    df = df.assign(_age=df["age"].astype(str).str.replace(" ", ""))
    df = df[df["_age"].str.lower() != "all"]
    groups = {}
    for (state, sex), rows in df.groupby(["state", "sex"]):
        brackets = []
        if rows["abs"].isna().any():  # a suppressed cell: leave the group out, the app falls back to Malaysia
            continue
        total = float(rows["abs"].sum())
        if total <= 0:
            continue
        for _, r in rows.iterrows():
            a = r["_age"]
            if a.startswith("<"):
                lo, hi = 15, int(a[1:])  # DOSM's youngest group; the legal minimum age is below 18 only with consent
            elif a.endswith("+"):
                lo, hi = int(a[:-1]), None
            else:
                lo, hi = (int(x) for x in a.split("-"))
                hi += 1
            brackets.append((lo, hi, float(r["abs"]) / total))
        brackets.sort(key=lambda b: b[0])
        groups[f"{norm_sex(sex)}|{state}"] = [[lo, hi, round(sh, 4)] for lo, hi, sh in brackets]
    ctx.write("my.marriage_age", {"groups": groups}, year=year_of(st),
              note="Marriages registered in the year by the age of the bride or groom at marriage: [from age, to age (exclusive), share].")


def labour(ctx) -> None:
    st = frame(ctx, "lfs_state_sex")
    nat = frame(ctx, "lfs_year_sex").assign(state="Malaysia")
    df = pd.concat([st, nat], ignore_index=True)
    df = df.assign(_y=pd.to_datetime(df["date"]).dt.year)
    last = int(df["_y"].max())
    then = last - 10

    def shares(year):
        rows = df[df["_y"] == year]
        return {f"{norm_sex(r['sex'])}|{r['state']}": round(float(r["u_rate"]) / 100, 4) for _, r in rows.iterrows() if pd.notna(r["u_rate"])}
    ctx.write("my.labour", {"year": last, "groups": shares(last), "then": {"year": then, "groups": shares(then)}}, year=last,
              note="Unemployment rate: unemployed people as a share of the labour force (those working or looking for work), by state and sex.")


def build(ctx) -> None:
    problems = []
    for step in (hies, wages, population, lifetables, cpi, formal_wages, life_expectancy, districts, marriages, labour):
        try:
            step(ctx)
        except PipelineError as e:
            problems.append(f"{step.__name__}: {e}")
            ctx.log(f"  {step.__name__} not built: {e}")
    if problems and not ctx.written:
        raise PipelineError("Nothing from OpenDOSM was built:\n  " + "\n  ".join(problems))

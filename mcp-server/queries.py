"""Read-only queries over the cleaned Manhattan sales table from nyc-cre-signal."""
import os
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

DEFAULT_DATA = Path(__file__).resolve().parents[2] / "nyc-cre-signal" / "data" / "interim" / "sales.csv"
ASSET_CLASSES = {"office", "retail", "hotel", "industrial", "multifamily", "small_residential", "condo_coop", "other"}
MIN_COMPS = 5
MAX_ROWS = 100

BBL = re.compile(r"^[1-5]\d{9}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SALE_COLS = ["bbl", "sale_date", "neighborhood", "asset_class", "building_class_category", "sale_price",
             "gross_square_feet", "ppsf"]


class QueryError(ValueError):
    pass


@lru_cache(maxsize=1)
def sales() -> pd.DataFrame:
    path = Path(os.environ.get("CRE_SALES_CSV", DEFAULT_DATA))
    if not path.exists():
        raise QueryError("sales table not found; run the nyc-cre-signal pipeline first or set CRE_SALES_CSV")
    df = pd.read_csv(path, dtype={"bbl": str}, low_memory=False)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    df["market"] = ~df["flag_nominal"] & ~df["flag_portfolio"]
    return df


def _bbl(v: str) -> str:
    v = str(v).strip().replace("-", "")
    if not BBL.match(v):
        raise QueryError("bbl must be 10 digits: borough (1-5), block (5), lot (4), e.g. 1012440022")
    return v


def _date(v: str) -> pd.Timestamp:
    if not DATE.match(str(v)):
        raise QueryError("date must be YYYY-MM-DD")
    return pd.Timestamp(v)


def _asset(v: str) -> str:
    v = str(v).strip().lower()
    if v not in ASSET_CLASSES:
        raise QueryError(f"asset_class must be one of {sorted(ASSET_CLASSES)}")
    return v


def _nbhd(v: str) -> str:
    v = str(v).strip().upper()
    if v not in set(sales()["neighborhood"].dropna()):
        raise QueryError("unknown neighborhood, see list_neighborhoods")
    return v


def _issues(r) -> list[str]:
    out = []
    if r["flag_nominal"]:
        out.append("price at or below $10,000: deed transfer, not a market sale")
    if r["flag_portfolio"]:
        out.append("same price and date on several lots: one price for a portfolio")
    if r["flag_no_sqft"]:
        out.append("no gross square feet on record")
    if r.get("flag_condo_unit", False):
        out.append("condo unit, not a whole building")
    if r.get("flag_too_cheap", False) is True or str(r.get("flag_too_cheap")).lower() == "true":
        out.append("under $100/sqft: likely a partial interest or wrong square footage")
    if r.get("flag_outlier", False):
        out.append("$/sqft outside the 1st-99th percentile for its asset class")
    return out


def _record(r) -> dict:
    d = {c: r[c] for c in SALE_COLS if c in r}
    d["sale_date"] = r["sale_date"].strftime("%Y-%m-%d")
    for c in ("sale_price", "gross_square_feet", "ppsf"):
        v = d.get(c)
        d[c] = None if pd.isna(v) else round(float(v), 2)
    d["usable_for_ppsf"] = bool(r["valuation_ok"])
    d["issues"] = _issues(r)
    return d


def list_neighborhoods() -> list[dict]:
    g = sales().groupby("neighborhood").size().sort_index()
    return [{"neighborhood": k, "records": int(v)} for k, v in g.items()]


def get_sale(bbl: str, date: str) -> dict:
    df = sales()
    hit = df[(df["bbl"] == _bbl(bbl)) & (df["sale_date"] == _date(date))]
    if hit.empty:
        return {"found": False}
    out = {"found": True, "records": [_record(r) for _, r in hit.head(MAX_ROWS).iterrows()]}
    if len(hit) > 1:
        out["note"] = f"{len(hit)} records for this lot and date"
    return out


def search_sales(neighborhood: str, asset_class: str, year: int, market_only: bool = True,
                 limit: int = 20) -> dict:
    df = sales()
    m = (df["neighborhood"] == _nbhd(neighborhood)) & (df["asset_class"] == _asset(asset_class)) \
        & (df["sale_date"].dt.year == int(year))
    if market_only:
        m &= df["market"]
    hit = df[m].sort_values("sale_date")
    limit = max(1, min(int(limit), MAX_ROWS))
    return {"total": int(len(hit)), "returned": min(limit, len(hit)),
            "sales": [_record(r) for _, r in hit.head(limit).iterrows()]}


def comps_median(neighborhood: str, asset_class: str, as_of: str, months: int = 12) -> dict:
    df = sales()
    end = _date(as_of)
    months = max(1, min(int(months), 60))
    start = end - pd.DateOffset(months=months)
    ok = df[(df["neighborhood"] == _nbhd(neighborhood)) & (df["asset_class"] == _asset(asset_class))
            & df["valuation_ok"] & (df["sale_date"] >= start) & (df["sale_date"] < end)]
    base = {"window": [start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")], "n_comps": int(len(ok))}
    if len(ok) < MIN_COMPS:
        return {**base, "median_ppsf": None, "reason": f"fewer than {MIN_COMPS} usable sales in the window"}
    return {**base, "median_ppsf": round(float(ok["ppsf"].median()), 2),
            "p25": round(float(ok["ppsf"].quantile(0.25)), 2), "p75": round(float(ok["ppsf"].quantile(0.75)), 2)}


def building(bbl: str) -> dict:
    df = sales()
    hit = df[df["bbl"] == _bbl(bbl)]
    if hit.empty:
        return {"found": False}
    r = hit.sort_values("sale_date").iloc[-1]
    cols = {"bldgclass": "building_class", "numfloors": "floors", "bldgarea": "building_area_sqft",
            "lotarea": "lot_area_sqft", "officearea": "office_sqft", "retailarea": "retail_sqft",
            "resarea": "residential_sqft", "year_built": "year_built", "yearalter1": "year_altered"}
    out = {"found": True, "bbl": r["bbl"]}
    for src, name in cols.items():
        v = r.get(src)
        out[name] = None if v is None or pd.isna(v) else (v if isinstance(v, str) else float(v))
    if out.get("year_altered") == 0:  # PLUTO uses 0 for never altered
        out["year_altered"] = None
    if out.get("floors") is None and out.get("building_area_sqft") is None:
        out["note"] = "no PLUTO match; condo unit lots aren't in PLUTO"
    return out

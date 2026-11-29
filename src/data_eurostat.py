"""
HeatPolicy-EU — Eurostat data access (JSON-stat API), cached to data/raw.

Datasets
    nrg_pc_205_c  Electricity price components, non-household (annual)
    nrg_pc_203_c  Gas price components, non-household (annual)
    nrg_pc_205    Electricity prices, non-household (bi-annual)  — cross-check
    nrg_pc_203    Gas prices, non-household (bi-annual)          — cross-check
    nrg_bal_c     Complete energy balances (industry by sub-sector and fuel) — Layer 3

Consumer bands (mid-size industrial site)
    electricity  ID: 2 000–19 999 MWh/yr
    gas          I4: 100 000–999 999 GJ/yr (≈ 28–278 GWh/yr)
"""
from __future__ import annotations

import json
import urllib.request
from itertools import product
from pathlib import Path

import pandas as pd

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
PROC = Path(__file__).resolve().parents[1] / "data" / "processed"

EU27 = ["AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "EL", "ES", "FI", "FR", "HR", "HU",
        "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"]
COUNTRY_NAMES = {"AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "CY": "Cyprus",
                 "CZ": "Czechia", "DE": "Germany", "DK": "Denmark", "EE": "Estonia",
                 "EL": "Greece", "ES": "Spain", "FI": "Finland", "FR": "France",
                 "HR": "Croatia", "HU": "Hungary", "IE": "Ireland", "IT": "Italy",
                 "LT": "Lithuania", "LU": "Luxembourg", "LV": "Latvia", "MT": "Malta",
                 "NL": "Netherlands", "PL": "Poland", "PT": "Portugal", "RO": "Romania",
                 "SE": "Sweden", "SI": "Slovenia", "SK": "Slovakia", "NO": "Norway"}

ELEC_BAND, GAS_BAND = "MWH2000-19999", "GJ100000-999999"
COMPONENTS = ["NRG_SUP", "NETC", "TAX_FEE_LEV_CHRG", "VAT"]


def fetch(dataset: str, params: dict, refresh: bool = False) -> dict:
    """Download a JSON-stat dataset (cached)."""
    RAW.mkdir(parents=True, exist_ok=True)
    key = dataset + "_" + "_".join(f"{k}-{v}" for k, v in sorted(params.items())
                                   if not isinstance(v, list))
    path = RAW / f"{key}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    q = "&".join(f"{k}={x}" for k, v in params.items() for x in (v if isinstance(v, list) else [v]))
    url = f"{API}/{dataset}?format=JSON&lang=EN&{q}"
    with urllib.request.urlopen(url, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def jsonstat_to_df(j: dict) -> pd.DataFrame:
    """Flatten a JSON-stat 2.0 dataset into a tidy DataFrame."""
    dims = j["id"]
    cats = []
    for d in dims:
        idx = j["dimension"][d]["category"]["index"]
        order = sorted(idx, key=idx.get) if isinstance(idx, dict) else idx
        cats.append(order)
    sizes = j["size"]
    rows = []
    for flat, val in j["value"].items():
        flat = int(flat)
        coords, rem = [], flat
        for s in reversed(sizes):
            coords.append(rem % s)
            rem //= s
        coords = coords[::-1]
        rows.append({d: cats[i][c] for i, (d, c) in enumerate(zip(dims, coords))} | {"value": val})
    return pd.DataFrame(rows)


def price_components(year: str = "2025", refresh: bool = False) -> pd.DataFrame:
    """Electricity and gas price components (EUR/MWh) for the selected bands.
    Returns one row per country with energy, network and taxes for both carriers.
    Taxes = TAX_FEE_LEV_CHRG - VAT. The Eurostat aggregate already nets allowances but
    includes VAT, which is recoverable for industry. Checked: energy + network + (taxes - VAT)
    reproduces the bi-annual price "excluding VAT and other recoverable taxes" (nrg_pc_205/203)."""
    geos = EU27 + ["NO"]
    e = jsonstat_to_df(fetch("nrg_pc_205_c", {"currency": "EUR", "nrg_cons": ELEC_BAND,
                                              "time": year, "geo": geos}, refresh))
    g = jsonstat_to_df(fetch("nrg_pc_203_c", {"currency": "EUR", "nrg_cons": GAS_BAND,
                                              "unit": "KWH", "time": year, "geo": geos}, refresh))
    out = []
    for name, df in (("el", e), ("gas", g)):
        p = (df[df.nrg_prc.isin(COMPONENTS)]
             .pivot_table(index="geo", columns="nrg_prc", values="value", aggfunc="first")
             .reindex(columns=COMPONENTS).fillna(0.0) * 1000.0)        # EUR/kWh -> EUR/MWh
        p = pd.DataFrame({f"{name}_energy": p["NRG_SUP"], f"{name}_network": p["NETC"],
                          f"{name}_taxes": p["TAX_FEE_LEV_CHRG"] - p["VAT"]})
        p[f"{name}_total"] = p.sum(axis=1)
        out.append(p)
    res = pd.concat(out, axis=1).dropna()
    res = res[(res.el_total > 0) & (res.gas_total > 0)]
    res.insert(0, "country", res.index.map(COUNTRY_NAMES))
    res["ratio_el_gas"] = res.el_total / res.gas_total
    res.index.name = "geo"
    return res


def semester_prices(refresh: bool = False, n_periods: int = 4) -> pd.DataFrame:
    """Bi-annual all-in prices excluding VAT and recoverable taxes (cross-check), EUR/MWh."""
    e = jsonstat_to_df(fetch("nrg_pc_205", {"nrg_cons": ELEC_BAND, "tax": "X_VAT", "currency": "EUR",
                                            "unit": "KWH", "lastTimePeriod": n_periods}, refresh))
    g = jsonstat_to_df(fetch("nrg_pc_203", {"nrg_cons": GAS_BAND, "tax": "X_VAT", "currency": "EUR",
                                            "unit": "KWH", "lastTimePeriod": n_periods}, refresh))
    e = e.assign(carrier="electricity", value=e.value * 1000)
    g = g.assign(carrier="gas", value=g.value * 1000)
    return pd.concat([e, g])[["geo", "time", "carrier", "value"]]


if __name__ == "__main__":
    PROC.mkdir(parents=True, exist_ok=True)
    pc = price_components()
    pc.to_csv(PROC / "price_components_2025.csv")
    print(pc.round(1).sort_values("ratio_el_gas").to_string())
    sp = semester_prices()
    sp.to_csv(PROC / "semester_prices.csv", index=False)
    chk = (sp[sp.time.str.startswith("2025")].groupby(["geo", "carrier"]).value.mean()
           .unstack().rename(columns={"electricity": "el_semester", "gas": "gas_semester"}))
    cmp = pc[["el_total", "gas_total"]].join(chk)
    print("\nCross-check (components vs. 2025 semester average, EUR/MWh):")
    cmp["err_el_%"] = 100 * (cmp.el_total / cmp.el_semester - 1)
    cmp["err_gas_%"] = 100 * (cmp.gas_total / cmp.gas_semester - 1)
    print(cmp.round(1).to_string())

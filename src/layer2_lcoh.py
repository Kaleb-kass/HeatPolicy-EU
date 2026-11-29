"""
HeatPolicy-EU — Layer 2: Levelised cost of heat (LCoH) and policy model.

Compares an industrial high-temperature heat pump (HTHP; COP from Layer 1) with a
natural-gas steam boiler in each EU Member State, using Eurostat 2025 price
components for a mid-size industrial site (electricity band ID, gas band I4).

LCoH is decomposed into additive components, so the cost gap between the two
technologies can be attributed to each regulated part of the energy price:

    LCoH = capital + energy & supply + network + taxes/levies + carbon   [EUR/MWh_th]

    HTHP:    capital = (CRF·CAPEX + O&M) / FLH ;  price parts / COP ;  carbon = 0
             (ETS cost of power generation is already inside the electricity price)
    Boiler:  capital = (CRF·CAPEX + O&M) / FLH ;  price parts / η     ;  carbon = P_CO2·EF / η

Policy cases change one regulated component at a time (Objective 3 of DC15).
Author: Kaleb Kassa Lafebo, Nov 2026. Prototype, public data — assumptions below are
illustrative and exposed for sensitivity analysis.
"""
from __future__ import annotations

from dataclasses import dataclass, replace, asdict
from pathlib import Path

import numpy as np
import pandas as pd

from layer1_hthp import cop_lookup

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"


# --------------------------------------------------------------------------
# Techno-economic assumptions (illustrative; varied in sensitivity analysis)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Econ:
    flh: float = 6000.0            # full-load hours [h/yr]
    discount: float = 0.08         # real discount rate [-]
    life_hp: int = 20              # HTHP lifetime [yr]
    life_boiler: int = 25          # boiler lifetime [yr]
    capex_hp_100: float = 600.0    # HTHP specific CAPEX at 100 °C sink [EUR/kW_th]
    capex_hp_slope: float = 5.0    # CAPEX increase per K of sink temperature above 100 °C
    capex_boiler: float = 150.0    # gas steam boiler CAPEX [EUR/kW_th]
    om_frac: float = 0.02          # fixed O&M as share of CAPEX per year [-]
    eta_boiler: float = 0.85       # boiler efficiency on gas GCV basis [-]
    ef_gas: float = 0.182          # CO2 emission factor [t/MWh_GCV] (56.1 t/TJ_NCV)
    co2_price: float = 75.0        # EU ETS allowance price [EUR/t]
    cop_factor: float = 1.0        # multiplier on Layer-1 COP (real-world derating)
    capex_subsidy: float = 0.0     # share of HTHP CAPEX covered by public support [-]


@dataclass(frozen=True)
class UseCase:
    name: str
    sector: str
    T_source: float
    T_sink: float


USE_CASES = [
    UseCase("A", "Food & beverage — pasteurisation / process water", 50, 120),
    UseCase("B", "Pulp & paper — low-pressure drying steam", 60, 150),
    UseCase("C", "Chemicals — medium-pressure process steam", 70, 180),
]

COMPONENTS = ["capital", "energy", "network", "taxes", "carbon"]


def crf(r: float, n: int) -> float:
    return r * (1 + r) ** n / ((1 + r) ** n - 1)


def capex_hp(e: Econ, T_sink: float) -> float:
    return e.capex_hp_100 + e.capex_hp_slope * max(T_sink - 100.0, 0.0)


def lcoh(prices: pd.DataFrame, uc: UseCase, e: Econ, cop_map: pd.DataFrame) -> pd.DataFrame:
    """LCoH components for HTHP and boiler, per country. prices: EUR/MWh (Eurostat)."""
    cop = cop_lookup(cop_map, uc.T_source, uc.T_sink) * e.cop_factor
    cap_hp = (crf(e.discount, e.life_hp) + e.om_frac) * capex_hp(e, uc.T_sink) * 1000 / e.flh
    cap_hp -= crf(e.discount, e.life_hp) * capex_hp(e, uc.T_sink) * e.capex_subsidy * 1000 / e.flh
    cap_b = (crf(e.discount, e.life_boiler) + e.om_frac) * e.capex_boiler * 1000 / e.flh

    hp = pd.DataFrame({"capital": cap_hp,
                       "energy": prices.el_energy / cop,
                       "network": prices.el_network / cop,
                       "taxes": prices.el_taxes / cop,
                       "carbon": 0.0}, index=prices.index)
    bo = pd.DataFrame({"capital": cap_b,
                       "energy": prices.gas_energy / e.eta_boiler,
                       "network": prices.gas_network / e.eta_boiler,
                       "taxes": prices.gas_taxes / e.eta_boiler,
                       "carbon": e.co2_price * e.ef_gas / e.eta_boiler}, index=prices.index)
    res = pd.concat({"hp": hp, "boiler": bo}, axis=1)
    res[("summary", "lcoh_hp")] = hp.sum(axis=1)
    res[("summary", "lcoh_boiler")] = bo.sum(axis=1)
    res[("summary", "gap")] = res[("summary", "lcoh_hp")] - res[("summary", "lcoh_boiler")]
    res[("summary", "cop")] = cop
    res[("summary", "ratio_actual")] = prices.el_total / prices.gas_total
    # Break-even all-in electricity price and electricity-to-gas ratio
    p_el_be = cop * (bo.sum(axis=1) - hp.capital)
    res[("summary", "ratio_breakeven")] = p_el_be / prices.gas_total
    res[("summary", "country")] = prices.country
    return res


def gap_decomposition(res: pd.DataFrame) -> pd.DataFrame:
    """Contribution of each component to (LCoH_HP - LCoH_boiler). Sums to the gap."""
    d = pd.DataFrame({c: res[("hp", c)] - res[("boiler", c)] for c in COMPONENTS})
    d["gap"] = d.sum(axis=1)
    d["country"] = res[("summary", "country")]
    return d


# --------------------------------------------------------------------------
# Policy cases: each modifies prices and/or economic assumptions
# --------------------------------------------------------------------------
ETD_MIN_EL_BUSINESS = 0.5   # EUR/MWh, Energy Taxation Directive 2003/96/EC minimum (business use)


def _cap_ratio(p: pd.DataFrame, cap: float) -> pd.DataFrame:
    p = p.copy()
    target = np.minimum(p.el_total, cap * p.gas_total)
    scale = target / p.el_total
    for c in ["el_energy", "el_network", "el_taxes"]:
        p[c] = p[c] * scale
    p["el_total"] = target
    return p


def _el_tax_min(p: pd.DataFrame) -> pd.DataFrame:
    p = p.copy()
    p["el_taxes"] = np.minimum(p.el_taxes, ETD_MIN_EL_BUSINESS)
    p["el_total"] = p.el_energy + p.el_network + p.el_taxes
    return p


POLICIES = {
    "Baseline 2025":                    (lambda p: p, {}),
    "Electricity taxes at EU minimum":  (_el_tax_min, {}),
    "CO2 price 130 EUR/t":              (lambda p: p, {"co2_price": 130.0}),
    "40 % CAPEX subsidy":               (lambda p: p, {"capex_subsidy": 0.40}),
    "Price ratio capped at 2.0 (EAP)":  (lambda p: _cap_ratio(p, 2.0), {}),
    "Combined: min. el. tax + CO2 130": (_el_tax_min, {"co2_price": 130.0}),
}


def run_policies(prices, cop_map, e: Econ = Econ()) -> pd.DataFrame:
    rows = []
    for uc in USE_CASES:
        for pol, (fp, mod) in POLICIES.items():
            r = lcoh(fp(prices), uc, replace(e, **mod), cop_map)
            s = r["summary"]
            for geo in r.index:
                rows.append({"use_case": uc.name, "sector": uc.sector, "policy": pol, "geo": geo,
                             "country": s.loc[geo, "country"], "cop": s.loc[geo, "cop"],
                             "lcoh_hp": s.loc[geo, "lcoh_hp"], "lcoh_boiler": s.loc[geo, "lcoh_boiler"],
                             "gap": s.loc[geo, "gap"], "ratio_actual": s.loc[geo, "ratio_actual"],
                             "ratio_breakeven": s.loc[geo, "ratio_breakeven"]})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Uncertainty: Monte Carlo and one-at-a-time tornado
# --------------------------------------------------------------------------
MC_RANGES = {                      # (low, high), uniform
    "capex_hp_100": (360.0, 840.0),   # ±40 %
    "cop_factor": (0.85, 1.05),
    "flh": (4000.0, 8000.0),
    "discount": (0.05, 0.12),
    "co2_price": (60.0, 150.0),
    "eta_boiler": (0.80, 0.92),
}


def monte_carlo(prices, cop_map, uc: UseCase, n: int = 3000, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    gaps = []
    for _ in range(n):
        kw = {k: rng.uniform(*v) for k, v in MC_RANGES.items()}
        gaps.append(lcoh(prices, uc, Econ(**kw), cop_map)[("summary", "gap")].values)
    g = np.array(gaps)
    return pd.DataFrame({"country": prices.country,
                         "gap_p10": np.percentile(g, 10, axis=0),
                         "gap_p50": np.percentile(g, 50, axis=0),
                         "gap_p90": np.percentile(g, 90, axis=0),
                         "prob_hp_cheaper": (g < 0).mean(axis=0)}, index=prices.index)


def tornado(prices, cop_map, uc: UseCase, geo: str, e: Econ = Econ()) -> pd.DataFrame:
    base = lcoh(prices.loc[[geo]], uc, e, cop_map)[("summary", "gap")].iloc[0]
    rows = []
    for k, (lo, hi) in MC_RANGES.items():
        g = [lcoh(prices.loc[[geo]], uc, replace(e, **{k: v}), cop_map)[("summary", "gap")].iloc[0]
             for v in (lo, hi)]
        rows.append({"parameter": k, "low_value": lo, "high_value": hi,
                     "gap_at_low": g[0], "gap_at_high": g[1], "swing": abs(g[1] - g[0])})
    for label, fp in (("electricity taxes at EU minimum", _el_tax_min),
                      ("price ratio capped at 2.0", lambda p: _cap_ratio(p, 2.0))):
        g = lcoh(fp(prices.loc[[geo]]), uc, e, cop_map)[("summary", "gap")].iloc[0]
        rows.append({"parameter": label, "low_value": np.nan, "high_value": np.nan,
                     "gap_at_low": base, "gap_at_high": g, "swing": abs(g - base)})
    return pd.DataFrame(rows).sort_values("swing", ascending=False).assign(base_gap=base)


if __name__ == "__main__":
    prices = pd.read_csv(ROOT / "data" / "processed" / "price_components_2025.csv", index_col="geo")
    prices = prices[prices.index != "NO"]                   # EU27 with data
    cop_map = pd.read_csv(OUT / "layer1_best_cop_map.csv")

    pol = run_policies(prices, cop_map)
    pol.to_csv(OUT / "layer2_policy_results.csv", index=False)

    for uc in USE_CASES:
        res = lcoh(prices, uc, Econ(), cop_map)
        gap_decomposition(res).to_csv(OUT / f"layer2_gap_decomposition_{uc.name}.csv")
        monte_carlo(prices, cop_map, uc).to_csv(OUT / f"layer2_montecarlo_{uc.name}.csv")
    tornado(prices, cop_map, USE_CASES[1], "ES").to_csv(OUT / "layer2_tornado_ES_B.csv", index=False)
    pd.Series(asdict(Econ())).to_csv(OUT / "layer2_assumptions.csv", header=["value"])

    # Console summary
    print(f"{len(prices)} countries with complete 2025 price components\n")
    summ = (pol.assign(hp_cheaper=pol.gap < 0)
            .groupby(["use_case", "policy"], sort=False)
            .agg(cop=("cop", "first"), countries_hp_cheaper=("hp_cheaper", "sum"),
                 median_gap=("gap", "median")).round(2))
    print(summ.to_string())
    b = pol[(pol.use_case == "B") & (pol.policy == "Baseline 2025")].sort_values("gap")
    print("\nUse case B baseline (EUR/MWh_th):")
    print(b[["country", "cop", "lcoh_hp", "lcoh_boiler", "gap", "ratio_actual", "ratio_breakeven"]]
          .round(2).to_string(index=False))
    print("\nTornado ES / B:")
    print(pd.read_csv(OUT / "layer2_tornado_ES_B.csv").round(1).to_string(index=False))

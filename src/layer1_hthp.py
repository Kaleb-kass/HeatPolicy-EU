"""
HeatPolicy-EU — Layer 1: High-temperature heat pump (HTHP) performance model.

Single-stage subcritical vapour-compression cycle with an internal heat
exchanger (IHX), evaluated with real-fluid properties (CoolProp) over the
industrial range: waste-heat source 40-80 °C, heat sink 100-200 °C.

Output: COP(T_source, T_sink, refrigerant) and feasibility flags, used by
Layer 2 (levelised cost of heat) and Layer 3 (dashboard).

Cycle states
    1  compressor suction  (after evaporator superheat + IHX superheat)
    2  compressor discharge (isentropic efficiency eta_is)
    3  condenser outlet    (subcooled liquid)
    4  IHX liquid outlet   (further subcooled; balances IHX vapour superheat)
    5  evaporator inlet    (isenthalpic throttling, h5 = h4)
    6  evaporator outlet   (saturated vapour + evaporator superheat)

Heat delivered to the sink = m * (h2 - h3)
Compressor work           = m * (h2 - h1)
COP_heating               = (h2 - h3) / (h2 - h1)

Author: Kaleb Kassa Lafebo, Nov 2026. Prototype, public data.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np
import pandas as pd
import CoolProp.CoolProp as CP
from scipy.optimize import brentq

K = 273.15

# --------------------------------------------------------------------------
# Assumptions (documented, adjustable)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class CycleAssumptions:
    eta_is: float = 0.70          # compressor isentropic efficiency [-]
    dT_source: float = 10.0       # T_source - T_evap (glide + pinch) [K]
    dT_sink: float = 5.0          # T_cond - T_sink_out (pinch) [K]
    superheat_evap: float = 5.0   # superheat in evaporator [K]
    subcool_cond: float = 5.0     # subcooling in condenser [K]
    ihx_margin: float = 2.0       # margin above dry-compression limit [K]
    ihx_approach: float = 5.0     # min. temperature approach in IHX [K]
    crit_margin: float = 10.0     # T_cond <= T_crit - crit_margin [K]
    max_T_dis: float = 250.0      # max discharge temperature [°C] (oil/material limit)
    max_pr: float = 15.0          # max single-stage pressure ratio [-]
    eta_motor: float = 0.95       # motor + drive efficiency [-]
    eta_mvr: float = 0.70         # MVR (steam compressor) isentropic efficiency [-]
    pr_mvr_stage: float = 2.5     # pressure ratio per MVR stage (fan/turbo) [-]


# Refrigerant name in CoolProp -> label, GWP100 (AR5/AR6 order of magnitude), note
REFRIGERANTS = {
    "R1233zd(E)": ("R1233zd(E)", 1, "HFO, low GWP; common in commercial HTHPs"),
    "R1234ze(Z)": ("R1234ze(Z)", 1, "HFO, low GWP"),
    "n-Butane":   ("R600 (butane)", 4, "natural, flammable"),
    "n-Pentane":  ("R601 (pentane)", 5, "natural, flammable; high T_crit"),
    "R245fa":     ("R245fa", 858, "HFC reference fluid (high GWP)"),
    "Water":      ("R718 (water)", 0, "natural; needs high source T / multi-stage"),
}


@dataclass
class CycleResult:
    fluid: str
    T_source: float
    T_sink: float
    lift: float
    feasible: bool
    reason: str
    COP: float = np.nan
    COP_carnot: float = np.nan
    eta_2nd: float = np.nan
    T_evap: float = np.nan
    T_cond: float = np.nan
    p_evap_bar: float = np.nan
    p_cond_bar: float = np.nan
    pressure_ratio: float = np.nan
    T_dis: float = np.nan
    superheat_ihx: float = np.nan
    VHC_kJ_m3: float = np.nan     # volumetric heating capacity (compressor size proxy)
    n_mvr_stages: int = 0         # MVR stages needed (HTHP+MVR route only)


def _prop(out, n1, v1, n2, v2, fluid):
    return CP.PropsSI(out, n1, v1, n2, v2, fluid)


def simulate_cycle(fluid: str, T_source: float, T_sink: float,
                   a: CycleAssumptions = CycleAssumptions()) -> CycleResult:
    """Simulate one operating point. Temperatures in °C."""
    lift = T_sink - T_source
    T_ev = T_source - a.dT_source
    T_co = T_sink + a.dT_sink
    Tc = CP.PropsSI("Tcrit", fluid) - K
    res = CycleResult(fluid, T_source, T_sink, lift, False, "",
                      T_evap=T_ev, T_cond=T_co)

    # Carnot COP on sink/source temperatures (upper bound)
    res.COP_carnot = (T_sink + K) / (T_sink - T_source)

    if T_co > Tc - a.crit_margin:
        res.reason = f"T_cond {T_co:.0f}°C too close to T_crit {Tc:.0f}°C"
        return res

    p_ev = _prop("P", "T", T_ev + K, "Q", 1, fluid)
    p_co = _prop("P", "T", T_co + K, "Q", 1, fluid)
    res.p_evap_bar, res.p_cond_bar = p_ev / 1e5, p_co / 1e5
    res.pressure_ratio = p_co / p_ev

    # State 6: evaporator outlet (superheated by superheat_evap)
    T6 = T_ev + a.superheat_evap
    h6 = _prop("H", "T", T6 + K, "P", p_ev, fluid)

    # Minimum suction temperature to avoid wet compression (dry fluids):
    # isentropic compression must end at or above saturated vapour at p_cond.
    s_g_cond = _prop("S", "P", p_co, "Q", 1, fluid)
    s6 = _prop("S", "T", T6 + K, "P", p_ev, fluid)
    if s6 >= s_g_cond:
        T1 = T6
    else:
        f = lambda T: _prop("S", "T", T + K, "P", p_ev, fluid) - s_g_cond
        try:
            T1 = brentq(f, T6, T_co + 150.0) + a.ihx_margin
        except ValueError:
            res.reason = "no feasible suction superheat"
            return res
    h1 = _prop("H", "T", T1 + K, "P", p_ev, fluid)
    s1 = _prop("S", "T", T1 + K, "P", p_ev, fluid)
    rho1 = _prop("D", "T", T1 + K, "P", p_ev, fluid)
    res.superheat_ihx = T1 - T6

    # State 2: compressor discharge
    h2s = _prop("H", "P", p_co, "S", s1, fluid)
    h2 = h1 + (h2s - h1) / a.eta_is
    T2 = _prop("T", "P", p_co, "H", h2, fluid) - K
    res.T_dis = T2

    # State 3: condenser outlet (subcooled)
    T3 = T_co - a.subcool_cond
    h3 = _prop("H", "T", T3 + K, "P", p_co, fluid)

    # IHX: liquid 3 -> 4 gives (h1 - h6) to the vapour
    h4 = h3 - (h1 - h6)
    if T1 > T3 - a.ihx_approach:
        res.reason = "IHX infeasible (suction hotter than liquid)"
        return res
    try:
        T4 = _prop("T", "P", p_co, "H", h4, fluid) - K
    except ValueError:
        res.reason = "IHX outlet state undefined"
        return res
    if T4 < T6 + a.ihx_approach:
        res.reason = "IHX temperature cross"
        return res

    q_cond = h2 - h3
    w = (h2 - h1) / a.eta_motor   # electrical work
    res.COP = q_cond / w
    res.eta_2nd = res.COP / res.COP_carnot
    res.VHC_kJ_m3 = rho1 * q_cond / 1e3

    if res.pressure_ratio > a.max_pr:
        res.reason = f"pressure ratio {res.pressure_ratio:.1f} > {a.max_pr:.0f}"
        return res
    if T2 > a.max_T_dis:
        res.reason = f"discharge {T2:.0f}°C > {a.max_T_dis:.0f}°C"
        return res

    res.feasible = True
    res.reason = "ok"
    return res


def simulate_hthp_mvr(T_source: float, T_sink: float, bottom_fluids=("R1233zd(E)", "n-Pentane"),
                      T_mids=np.arange(110, 156, 5),
                      a: CycleAssumptions = CycleAssumptions()) -> CycleResult:
    """Steam-generating route for sinks above the single-stage limit:
    a closed-cycle HTHP (bottom) evaporates water into low-pressure steam at
    T_mid; a mechanical vapour recompression (MVR) stage with water-injection
    desuperheating lifts it to T_sink.
    Per kg of steam:  Q_bottom = h_fg(T_mid);  W_mvr = (h2s - h1)/(eta_mvr*eta_motor);
    heat delivered = Q_bottom + W_mvr (injected water evaporates);
    COP = (Q_bottom + W_mvr) / (Q_bottom/COP_bottom + W_mvr).
    The intermediate temperature T_mid is optimised for maximum COP."""
    lift = T_sink - T_source
    best = CycleResult("HTHP+MVR", T_source, T_sink, lift, False, "no feasible T_mid")
    best.COP_carnot = (T_sink + K) / (T_sink - T_source)
    T_co = T_sink + a.dT_sink
    for T_mid in T_mids:
        if T_mid >= T_co - 10:
            continue
        for fl in bottom_fluids:
            b = simulate_cycle(fl, T_source, float(T_mid), a)
            if not b.feasible:
                continue
            p1 = CP.PropsSI("P", "T", T_mid + K, "Q", 1, "Water")
            p2 = CP.PropsSI("P", "T", T_co + K, "Q", 1, "Water")
            h1 = CP.PropsSI("H", "T", T_mid + K, "Q", 1, "Water")
            s1 = CP.PropsSI("S", "T", T_mid + K, "Q", 1, "Water")
            hfg = h1 - CP.PropsSI("H", "T", T_mid + K, "Q", 0, "Water")
            w = (CP.PropsSI("H", "P", p2, "S", s1, "Water") - h1) / a.eta_mvr / a.eta_motor
            cop = (hfg + w) / (hfg / b.COP + w)
            if np.isnan(best.COP) or cop > best.COP:
                best = CycleResult("HTHP+MVR", T_source, T_sink, lift, True,
                                   f"ok: {REFRIGERANTS[fl][0]} to {T_mid:.0f}°C + MVR",
                                   COP=cop, COP_carnot=best.COP_carnot,
                                   eta_2nd=cop / best.COP_carnot, T_evap=b.T_evap,
                                   T_cond=T_co, p_evap_bar=b.p_evap_bar,
                                   p_cond_bar=p2 / 1e5, pressure_ratio=p2 / p1,
                                   T_dis=np.nan, superheat_ihx=b.superheat_ihx,
                                   n_mvr_stages=int(np.ceil(np.log(p2 / p1) / np.log(a.pr_mvr_stage))))
    return best


# Experimental benchmark reported in the review by Arpagaus et al. (Energy 152, 2018):
# COP at a 120 °C heat sink, as (lift K, COP_low, COP_high). Verify before citing.
BENCHMARK_120C = [(30, 5.7, 6.5), (70, 2.2, 2.8)]


def run_grid(T_sources=np.arange(40, 81, 5), T_sinks=np.arange(100, 201, 5),
             a: CycleAssumptions = CycleAssumptions()) -> pd.DataFrame:
    rows = []
    for fluid in REFRIGERANTS:
        for Ts in T_sources:
            for Tk in T_sinks:
                r = simulate_cycle(fluid, float(Ts), float(Tk), a)
                d = asdict(r)
                d["refrigerant"] = REFRIGERANTS[fluid][0]
                d["GWP100"] = REFRIGERANTS[fluid][1]
                rows.append(d)
    # Steam-generating HTHP + MVR route (low-GWP bottom cycle, water top stage)
    for Ts in T_sources:
        for Tk in T_sinks:
            d = asdict(simulate_hthp_mvr(float(Ts), float(Tk), a=a))
            d["refrigerant"], d["GWP100"] = "HTHP + MVR (steam)", 1
            rows.append(d)
    return pd.DataFrame(rows)


def best_cop_table(df: pd.DataFrame, max_gwp: float = 150) -> pd.DataFrame:
    """Best feasible COP per (T_source, T_sink) among low-GWP refrigerants
    (F-gas Regulation direction). This is the COP map passed to Layer 2."""
    ok = df[(df.feasible) & (df.GWP100 <= max_gwp)]
    idx = ok.groupby(["T_source", "T_sink"])["COP"].idxmax()
    return ok.loc[idx, ["T_source", "T_sink", "lift", "COP", "eta_2nd",
                        "refrigerant", "T_dis", "pressure_ratio"]].reset_index(drop=True)


def cop_lookup(best: pd.DataFrame, T_source: float, T_sink: float) -> float:
    """Bilinear interpolation of the best-COP map (for Layer 2)."""
    piv = best.pivot(index="T_source", columns="T_sink", values="COP")
    from scipy.interpolate import RegularGridInterpolator
    f = RegularGridInterpolator((piv.index.values, piv.columns.values), piv.values,
                                bounds_error=False, fill_value=np.nan)
    return float(f([[T_source, T_sink]])[0])


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "outputs"
    out.mkdir(exist_ok=True)
    df = run_grid()
    df.to_csv(out / "layer1_cop_grid.csv", index=False)
    best = best_cop_table(df)
    best.to_csv(out / "layer1_best_cop_map.csv", index=False)
    print(f"{df.feasible.sum()} feasible of {len(df)} operating points")
    print(df[df.feasible].groupby("refrigerant").agg(
        points=("COP", "size"), COP_min=("COP", "min"), COP_max=("COP", "max"),
        eta2_mean=("eta_2nd", "mean"), Tsink_max=("T_sink", "max")).round(2))

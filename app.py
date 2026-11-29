"""
HeatPolicy-EU — Layer 3: interactive dashboard (Streamlit).
Run:  streamlit run app.py
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from layer1_hthp import cop_lookup  # noqa: E402
from layer2_lcoh import (Econ, UseCase, lcoh, gap_decomposition, COMPONENTS,  # noqa: E402
                         _el_tax_min, _cap_ratio)

PROC, OUT = ROOT / "data" / "processed", ROOT / "outputs"
COMP_COLORS = {"capital": "#7f7f7f", "energy": "#1f77b4", "network": "#ff7f0e",
               "taxes": "#d62728", "carbon": "#2ca02c"}
COMP_LABELS = {"capital": "Capital & O&M", "energy": "Energy & supply", "network": "Network charges",
               "taxes": "Taxes, levies & charges", "carbon": "EU ETS carbon cost"}
ISO3 = {"AT": "AUT", "BE": "BEL", "BG": "BGR", "CY": "CYP", "CZ": "CZE", "DE": "DEU", "DK": "DNK",
        "EE": "EST", "EL": "GRC", "ES": "ESP", "FI": "FIN", "FR": "FRA", "HR": "HRV", "HU": "HUN",
        "IE": "IRL", "IT": "ITA", "LT": "LTU", "LU": "LUX", "LV": "LVA", "MT": "MLT", "NL": "NLD",
        "PL": "POL", "PT": "PRT", "RO": "ROU", "SE": "SWE", "SI": "SVN", "SK": "SVK"}

st.set_page_config(page_title="HeatPolicy-EU", page_icon="🔥", layout="wide")


@st.cache_data
def load():
    return (pd.read_csv(PROC / "industry_energy_balance.csv"),
            pd.read_csv(PROC / "industry_heat_by_temperature.csv"),
            pd.read_csv(PROC / "price_components_2025.csv", index_col="geo").drop(index="NO", errors="ignore"),
            pd.read_csv(OUT / "layer1_best_cop_map.csv"),
            pd.read_csv(OUT / "layer1_cop_grid.csv"))


bal, temp, prices, cop_map, cop_grid = load()
year = bal.time.iloc[0]

# ---------------------------------------------------------------- header --
st.title("HeatPolicy-EU")
st.markdown("**Industrial heat in the EU, the cost of high-temperature heat pumps, and the policy levers "
            "that decide their competitiveness.**  \n"
            "<span style='color:grey'>Prototype · public data · Nov 2026 · Kaleb Kassa Lafebo</span>",
            unsafe_allow_html=True)

eu = bal[(bal.geo == "EU27_2020") & (bal.sector == "Industry (total)")].set_index("fuel").TWh
fossil = eu[["Natural gas", "Oil products", "Coal & solid fossil", "Non-renewable waste"]].sum()
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"EU27 industrial final energy {year}", f"{eu['Total']:,.0f} TWh")
c2.metric("…of which fossil fuels", f"{100 * fossil / eu['Total']:.0f} %")
c3.metric("Heat < 200 °C reachable by HTHPs", "≈ 722 TWh/yr", help="EHPA position paper, Mar 2025 (37 % of process heat)")
c4.metric("Industrial heat pumps installed (2022)", "≈ 7 TWh", help="EHPA estimate from Eurostat data, EU27, final energy")

tab1, tab2, tab3, tab4 = st.tabs(["① Heat provision", "② Temperature & HTHP potential",
                                  "③ LCoH & policy explorer", "Method & sources"])

# ------------------------------------------------------- tab 1: provision --
with tab1:
    st.subheader(f"How EU industry gets its energy ({year}, Eurostat nrg_bal_c)")
    fuels = ["Natural gas", "Oil products", "Coal & solid fossil", "Non-renewable waste",
             "Derived heat", "Renewables & biofuels", "Electricity"]
    colA, colB = st.columns([1, 1])
    with colA:
        geo_opts = ["EU27_2020"] + sorted(g for g in bal.geo.unique() if g != "EU27_2020")
        names = bal.drop_duplicates("geo").set_index("geo").country
        g = st.selectbox("Country", geo_opts, format_func=lambda x: names.get(x, x))
        d = bal[(bal.geo == g) & (bal.sector != "Industry (total)") & (bal.fuel.isin(fuels))]
        order = (d.groupby("sector").TWh.sum().sort_values().index.tolist())
        fig = px.bar(d, y="sector", x="TWh", color="fuel", orientation="h",
                     category_orders={"sector": order[::-1], "fuel": fuels},
                     color_discrete_sequence=px.colors.qualitative.Set2,
                     labels={"TWh": "Final energy use [TWh]", "sector": ""})
        fig.update_layout(height=520, legend_title_text="", margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig)
    with colB:
        tot = bal[(bal.sector == "Industry (total)") & (bal.geo != "EU27_2020")].pivot_table(
            index=["geo", "country"], columns="fuel", values="TWh").reset_index()
        metric = st.radio("Map", ["Natural-gas share of industrial energy", "Fossil share of industrial energy",
                                  "Electricity share of industrial energy"], horizontal=False)
        col = {"Natural-gas share of industrial energy": ["Natural gas"],
               "Fossil share of industrial energy": ["Natural gas", "Oil products", "Coal & solid fossil",
                                                     "Non-renewable waste"],
               "Electricity share of industrial energy": ["Electricity"]}[metric]
        tot["share"] = 100 * tot[col].sum(axis=1) / tot["Total"]
        tot["iso3"] = tot.geo.map(ISO3)
        fig = px.choropleth(tot, locations="iso3", color="share", hover_name="country", scope="europe",
                            color_continuous_scale="OrRd" if "lectricity" not in metric else "Blues",
                            labels={"share": "%"})
        fig.update_geos(fitbounds="locations", visible=False)
        fig.update_layout(height=460, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig)

# ------------------------------------------------- tab 2: temperature -----
with tab2:
    st.subheader("Industrial heat by temperature level and the share HTHPs can reach")
    st.caption("IndustryHeat-EU v1.0.0 (Gjorgievski et al., 2025; Zenodo, CC BY 4.0), derived from JRC-IDEES 2021. "
               "Final energy, TWh.")
    s1, s2 = st.columns(2)
    f_steam = s1.slider("Share of boiler steam at ≤ 200 °C (assumption)", 0.0, 1.0, 0.75, 0.05)
    f_mid = s2.slider("Share of 100–400 °C process heat at ≤ 200 °C (assumption)", 0.0, 1.0, 0.5, 0.05)
    t = temp.copy()
    w = {"Process heat < 100 °C": 1.0, "Steam (boilers)": f_steam, "Process heat 100–400 °C": f_mid}
    t["addressable"] = t.TWh * t.band.map(w).fillna(0)
    bands = ["Process heat < 100 °C", "Steam (boilers)", "Process heat 100–400 °C",
             "Process heat 400–1000 °C", "Process heat > 1000 °C", "Electric heat"]
    colA, colB = st.columns(2)
    with colA:
        g2 = st.selectbox("Country ", ["EU27"] + sorted(x for x in t.geo.unique() if x != "EU27"),
                          format_func=lambda x: names.get(x, x) if x != "EU27" else "EU27")
        d = t[(t.geo == g2) & (t.band.isin(bands))]
        fig = px.bar(d, y="sector", x="TWh", color="band", orientation="h",
                     category_orders={"band": bands},
                     color_discrete_sequence=["#9ecae1", "#4292c6", "#fdae6b", "#e6550d", "#a63603", "#bdbdbd"],
                     labels={"TWh": "Final energy [TWh]", "sector": ""})
        fig.update_layout(height=480, legend_title_text="", margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig)
    with colB:
        a = (t[t.geo != "EU27"].groupby(["geo", "country"]).addressable.sum().reset_index()
             .sort_values("addressable"))
        eu_add = t[t.geo == "EU27"].addressable.sum()
        st.metric("HTHP-addressable heat (≤ 200 °C), EU27", f"{eu_add:,.0f} TWh/yr",
                  delta=f"{eu_add - 722:+.0f} TWh vs. EHPA estimate (722)", delta_color="off")
        fig = px.bar(a.tail(15), y="country", x="addressable", orientation="h",
                     labels={"addressable": "HTHP-addressable heat [TWh/yr]", "country": ""},
                     color_discrete_sequence=["#4292c6"])
        fig.update_layout(height=410, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig)
    st.info("**Gap this dashboard cannot yet close:** no public dataset reports how much of this heat is already "
            "supplied by heat pumps per sector and country — only an EU-wide estimate of ≈ 7 TWh (EHPA, 2022). "
            "Mapping installed HTHPs is the task of the HeatMinds DC15 secondment.")

# ------------------------------------------------- tab 3: LCoH explorer --
with tab3:
    st.subheader("Levelised cost of heat: HTHP vs. natural-gas boiler, by Member State")
    st.caption("Eurostat 2025 price components, electricity band ID (2–20 GWh/yr), gas band I4 (28–278 GWh/yr), "
               "excl. VAT. COP from the Layer-1 cycle model (best low-GWP option).")
    with st.expander("Process and technology", expanded=True):
        p1, p2, p3, p4 = st.columns(4)
        T_source = p1.slider("Waste-heat source [°C]", 40, 80, 60, 5)
        T_sink = p2.slider("Heat supply temperature [°C]", 100, 200, 150, 5)
        cop = cop_lookup(cop_map, T_source, T_sink)
        route = cop_grid[(cop_grid.T_source == T_source) & (cop_grid.T_sink == T_sink) & cop_grid.feasible]
        best = route.sort_values("COP").tail(1)
        p3.metric("COP (Layer 1)", f"{cop:.2f}", help=str(best.reason.iloc[0]) if len(best) else "")
        cop_factor = p4.slider("Real-world COP factor", 0.80, 1.10, 1.00, 0.05)
    with st.expander("Economics", expanded=False):
        e1, e2, e3, e4 = st.columns(4)
        flh = e1.slider("Full-load hours [h/yr]", 3000, 8500, 6000, 250)
        disc = e2.slider("Discount rate [%]", 3, 15, 8) / 100
        capex100 = e3.slider("HTHP CAPEX at 100 °C [EUR/kW_th]", 300, 1200, 600, 50)
        eta_b = e4.slider("Gas boiler efficiency (GCV)", 0.75, 0.95, 0.85, 0.01)
    st.markdown("**Policy levers**")
    q1, q2, q3, q4 = st.columns(4)
    co2 = q1.slider("EU ETS price [EUR/t CO₂]", 0, 250, 75, 5)
    subsidy = q2.slider("CAPEX subsidy [%]", 0, 80, 0, 5) / 100
    tax_min = q3.toggle("Electricity taxes at EU minimum (0.5 EUR/MWh)")
    ratio_cap = q4.select_slider("Cap electricity-to-gas ratio at", ["none", 3.0, 2.5, 2.0, 1.5], "none")

    pr = prices.copy()
    if tax_min:
        pr = _el_tax_min(pr)
    if ratio_cap != "none":
        pr = _cap_ratio(pr, float(ratio_cap))
    econ = replace(Econ(), flh=flh, discount=disc, capex_hp_100=capex100, eta_boiler=eta_b,
                   co2_price=co2, capex_subsidy=subsidy, cop_factor=cop_factor)
    res = lcoh(pr, UseCase("custom", "custom", T_source, T_sink), econ, cop_map)
    dec = gap_decomposition(res).sort_values("gap")
    n_ok = int((dec.gap < 0).sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("Countries where HTHP is cheaper", f"{n_ok} / {len(dec)}")
    m2.metric("Median LCoH gap (HTHP − boiler)", f"{dec.gap.median():+.1f} EUR/MWh_th")
    m3.metric("Break-even electricity-to-gas ratio", f"{res[('summary', 'ratio_breakeven')].median():.2f}")

    fig = go.Figure()
    for c in COMPONENTS:
        fig.add_bar(y=dec.country, x=dec[c], name=COMP_LABELS[c], orientation="h", marker_color=COMP_COLORS[c])
    fig.add_scatter(y=dec.country, x=dec.gap, mode="markers", name="Net gap", marker=dict(color="black", size=8))
    fig.update_layout(barmode="relative", height=680, margin=dict(l=0, r=0, t=30, b=0),
                      xaxis_title="Contribution to LCoH gap, HTHP − gas boiler [EUR/MWh_th]  (negative = HTHP cheaper)",
                      legend=dict(orientation="h", y=-0.12),
                      title="Which part of the energy bill decides competitiveness?")
    fig.add_vline(x=0, line_color="black", line_width=1)
    st.plotly_chart(fig)

    with st.expander("Country detail table"):
        tbl = pd.DataFrame({"Country": res[("summary", "country")],
                            "LCoH HTHP": res[("summary", "lcoh_hp")],
                            "LCoH gas boiler": res[("summary", "lcoh_boiler")],
                            "Gap": res[("summary", "gap")],
                            "Price ratio el/gas": res[("summary", "ratio_actual")],
                            "Break-even ratio": res[("summary", "ratio_breakeven")]}).sort_values("Gap")
        st.dataframe(tbl.round(2), width="stretch", hide_index=True)

    mc_file = OUT / "layer2_montecarlo_B.csv"
    if mc_file.exists():
        with st.expander("Uncertainty (Monte Carlo, use case B: 60 → 150 °C, 3000 draws)"):
            mc = pd.read_csv(mc_file, index_col=0).sort_values("prob_hp_cheaper")
            fig = px.bar(mc, y="country", x="prob_hp_cheaper", orientation="h", range_x=[0, 1],
                         labels={"prob_hp_cheaper": "Probability HTHP is cheaper than gas", "country": ""},
                         color="prob_hp_cheaper", color_continuous_scale="RdBu")
            fig.update_layout(height=560, coloraxis_showscale=False, margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig)

# ---------------------------------------------------------- tab 4: about --
with tab4:
    st.markdown((ROOT / "README.md").read_text(encoding="utf-8"))

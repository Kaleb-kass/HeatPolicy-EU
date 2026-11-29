"""
HeatPolicy-EU — Layer 3: guided, interactive dashboard (Streamlit).
Run:  streamlit run app.py
"""
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from layer1_hthp import cop_lookup  # noqa: E402,F401
from layer2_lcoh import Econ, UseCase, lcoh, gap_decomposition, _el_tax_min, _cap_ratio  # noqa: E402

PROC, OUT = ROOT / "data" / "processed", ROOT / "outputs"
ISO3 = {"AT": "AUT", "BE": "BEL", "BG": "BGR", "CY": "CYP", "CZ": "CZE", "DE": "DEU", "DK": "DNK",
        "EE": "EST", "EL": "GRC", "ES": "ESP", "FI": "FIN", "FR": "FRA", "HR": "HRV", "HU": "HUN",
        "IE": "IRL", "IT": "ITA", "LT": "LTU", "LU": "LUX", "LV": "LVA", "MT": "MLT", "NL": "NLD",
        "PL": "POL", "PT": "PRT", "RO": "ROU", "SE": "SWE", "SI": "SVN", "SK": "SVK"}
PARTS = {"capital": ("Equipment & maintenance", "#9e9e9e"),
         "energy": ("Energy itself", "#4e79a7"),
         "network": ("Grid / network charges", "#f28e2b"),
         "taxes": ("Taxes & levies", "#e15759"),
         "carbon": ("CO₂ price (EU ETS)", "#59a14f")}
INDUSTRIES = {
    "🥛 Food & drinks — hot water at 120 °C": (50, 120),
    "📄 Paper — drying steam at 150 °C": (60, 150),
    "⚗️ Chemicals — process steam at 180 °C": (70, 180),
}
HP_BLUE = "#2166ac"

st.set_page_config(page_title="HeatPolicy-EU", page_icon="🔥", layout="wide")
st.markdown("""<style>
.big-verdict {padding: 1rem 1.2rem; border-radius: 0.6rem; font-size: 1.15rem; margin: 0.4rem 0 0.8rem 0;}
.good {background: #e8f1fa; border-left: 6px solid #2166ac; color: #10243a;}
.bad  {background: #fbeaea; border-left: 6px solid #b2182b; color: #3a1010;}
.step {color: #888; font-size: 0.85rem; letter-spacing: .08em; text-transform: uppercase; margin-bottom: -0.6rem;}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load():
    prices = pd.read_csv(PROC / "price_components_2025.csv", index_col="geo").drop(index="NO", errors="ignore")
    return (pd.read_csv(PROC / "industry_energy_balance.csv"),
            pd.read_csv(PROC / "industry_heat_by_temperature.csv"),
            prices, pd.read_csv(OUT / "layer1_best_cop_map.csv"))


bal, temp, prices, cop_map = load()
year = bal.time.iloc[0]
names = prices.country.to_dict()
geo_sorted = sorted(names, key=names.get)

# =========================================================== intro ========
st.title("🔥 Can heat pumps replace gas in European industry?")
st.markdown(
    "Factories burn natural gas to make hot water and steam. **Industrial heat pumps** can make the same heat "
    "from electricity and waste heat, 2–4× more efficiently. This dashboard answers three questions "
    "with public EU data — **pick a country and an industry, then scroll.**")

c1, c2 = st.columns([1, 2])
country = c1.selectbox("🌍 Country", geo_sorted, index=geo_sorted.index("ES"), format_func=names.get,
                       help="24 EU countries with complete 2025 price data (Eurostat).")
industry = c2.radio("🏭 Industry example", list(INDUSTRIES), horizontal=True,
                    help="Typical waste-heat source and required heat temperature for each sector.")
T_source, T_sink = INDUSTRIES[industry]
cname = names[country]

with st.expander("📖 New to the topic? 30-second glossary"):
    st.markdown(
        "- **Heat pump (HTHP)** — a machine that lifts heat from a low temperature (e.g. 60 °C waste heat) to a "
        "higher one (e.g. 150 °C steam) using electricity. *High-temperature* heat pumps reach 100–200 °C.\n"
        "- **COP** — heat delivered per unit of electricity. COP 2.5 means 1 kWh of electricity gives 2.5 kWh of heat.\n"
        "- **Cost of heat (LCoH)** — what one megawatt-hour of heat costs over the equipment's life: "
        "equipment + energy + grid charges + taxes + CO₂.\n"
        "- **Electricity-to-gas price ratio** — how many times more a kWh of electricity costs than a kWh of gas. "
        "The lower it is, the better heat pumps do.")

st.divider()

# =========================================================== step 1 =======
st.markdown('<p class="step">Step 1</p>', unsafe_allow_html=True)
st.header("Where does industrial energy come from today?")
eu = bal[(bal.geo == "EU27_2020") & (bal.sector == "Industry (total)")].set_index("fuel").TWh
loc = bal[(bal.geo == country) & (bal.sector == "Industry (total)")].set_index("fuel").TWh
fossil_cols = ["Natural gas", "Oil products", "Coal & solid fossil", "Non-renewable waste"]
st.markdown(f"In **{year}**, EU industry used **{eu['Total']:,.0f} TWh** of energy — "
            f"**{100 * eu[fossil_cols].sum() / eu['Total']:.0f} % from fossil fuels**. "
            f"In **{cname}**, natural gas alone covers **{100 * loc['Natural gas'] / loc['Total']:.0f} %** "
            "of industrial energy.")

a, b = st.columns([1.1, 1])
with a:
    fuels = ["Natural gas", "Oil products", "Coal & solid fossil", "Non-renewable waste",
             "Derived heat", "Renewables & biofuels", "Electricity"]
    colors = ["#b2182b", "#d6604d", "#4d4d4d", "#878787", "#fdb863", "#5aae61", "#2166ac"]
    d = bal[(bal.geo == country) & (bal.sector != "Industry (total)") & (bal.fuel.isin(fuels))]
    top = d.groupby("sector").TWh.sum().sort_values(ascending=False).head(8).index
    d = d[d.sector.isin(top)]
    fig = px.bar(d, y="sector", x="TWh", color="fuel", orientation="h",
                 category_orders={"sector": list(top), "fuel": fuels}, color_discrete_sequence=colors,
                 labels={"TWh": "Energy used [TWh per year]", "sector": "", "fuel": ""},
                 title=f"{cname}: the 8 biggest industrial sectors, by fuel")
    fig.update_layout(height=380, margin=dict(l=0, r=0, t=40, b=0), legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig)
with b:
    tot = bal[(bal.sector == "Industry (total)") & (bal.geo != "EU27_2020")].pivot_table(
        index=["geo", "country"], columns="fuel", values="TWh").reset_index()
    tot["Gas share (%)"] = (100 * tot["Natural gas"] / tot["Total"]).round(1)
    tot["iso3"] = tot.geo.map(ISO3)
    fig = px.choropleth(tot, locations="iso3", color="Gas share (%)", hover_name="country", scope="europe",
                        color_continuous_scale="Reds", title="Share of industrial energy from natural gas")
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(height=380, margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig)

st.divider()

# =========================================================== step 2 =======
st.markdown('<p class="step">Step 2</p>', unsafe_allow_html=True)
st.header("How much of that heat could heat pumps supply?")
st.markdown("Heat pumps work best below **~200 °C**. Most food, paper and chemical processes need steam or hot "
            "water in that range — but very hot processes (steel, cement, glass) do not.")

F_STEAM, F_MID = 0.75, 0.5
t = temp.copy()
t["reachable"] = t.TWh * t.band.map({"Process heat < 100 °C": 1.0, "Steam (boilers)": F_STEAM,
                                     "Process heat 100–400 °C": F_MID}).fillna(0)
heat_bands = ["Process heat < 100 °C", "Steam (boilers)", "Process heat 100–400 °C",
              "Process heat 400–1000 °C", "Process heat > 1000 °C"]
eu_reach = t[t.geo == "EU27"].reachable.sum()
c_heat = t[(t.geo == country) & t.band.isin(heat_bands)]
c_reach, c_total = c_heat.reachable.sum(), c_heat.TWh.sum()

m1, m2, m3 = st.columns(3)
m1.metric("EU heat reachable by heat pumps", f"≈ {eu_reach:,.0f} TWh/yr",
          help="Below ~200 °C. Estimate from IndustryHeat-EU (JRC-IDEES 2021), assuming 75 % of boiler steam "
               "and 50 % of 100–400 °C heat is below 200 °C. EHPA estimates 722 TWh.")
m2.metric("Supplied by industrial heat pumps today", "≈ 7 TWh/yr",
          help="EU27, 2022 — EHPA estimate based on Eurostat.")
m3.metric(f"{cname}: fuel-based heat reachable", f"{100 * c_reach / c_total:.0f} %",
          help=f"{c_reach:,.1f} of {c_total:,.1f} TWh of non-electric process heat and steam.")

a, b = st.columns([1, 1.2])
with a:
    fig = go.Figure(go.Bar(x=[7, eu_reach], y=["Used today", "Could be supplied"], orientation="h",
                           marker_color=[HP_BLUE, "#9ecae1"],
                           text=["≈ 7 TWh", f"≈ {eu_reach:,.0f} TWh"], textposition="outside"))
    fig.update_layout(title="EU industrial heat from heat pumps: about 1 % of the potential",
                      height=230, margin=dict(l=0, r=40, t=40, b=0), xaxis_title="TWh per year",
                      xaxis_range=[0, eu_reach * 1.2])
    st.plotly_chart(fig)
    st.caption("No public dataset yet says *where* those 7 TWh are — mapping installed heat pumps by country and "
               "sector is exactly the missing piece this research would add.")
with b:
    d = c_heat.copy()
    d["Temperature"] = d.band.map({"Process heat < 100 °C": "Below 100 °C", "Steam (boilers)": "Steam",
                                   "Process heat 100–400 °C": "100–400 °C",
                                   "Process heat 400–1000 °C": "400–1000 °C",
                                   "Process heat > 1000 °C": "Above 1000 °C"})
    top = d.groupby("sector").TWh.sum().sort_values(ascending=False).head(8).index
    d = d[d.sector.isin(top)]
    fig = px.bar(d, y="sector", x="TWh", color="Temperature", orientation="h",
                 category_orders={"sector": list(top),
                                  "Temperature": ["Below 100 °C", "Steam", "100–400 °C", "400–1000 °C",
                                                  "Above 1000 °C"]},
                 color_discrete_sequence=["#6baed6", "#2171b5", "#fdae6b", "#e6550d", "#7f2704"],
                 labels={"TWh": "Fuel-based heat [TWh per year]", "sector": "", "Temperature": ""},
                 title=f"{cname}: blue = heat-pump territory, orange/brown = too hot")
    fig.update_layout(height=360, margin=dict(l=0, r=0, t=40, b=0), legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig)

st.divider()

# =========================================================== sidebar ======
with st.sidebar:
    st.header("🎛️ What if…?")
    st.caption("Try a policy change and watch Step 3 update.")
    co2 = st.slider("CO₂ price on gas [€/t]", 0, 200, 75, 5, key="co2",
                    help="EU Emissions Trading System price. ~75 €/t in 2025. Higher = gas boilers cost more.")
    tax_min = st.toggle("Cut electricity taxes to the EU minimum", key="tax",
                        help="Energy Taxation Directive minimum for business use: 0.5 €/MWh.")
    cap2 = st.toggle("Electricity no more than 2× the gas price", key="cap",
                     help="The EU Electrification Action Plan (2026) targets this ratio for industry by 2030.")
    subsidy = st.slider("Public support for heat-pump investment [%]", 0, 60, 0, 10, key="sub",
                        help="Share of the heat pump's purchase cost paid by a grant.")
    with st.expander("⚙️ Expert settings"):
        flh = st.slider("Operating hours per year", 3000, 8500, 6000, 250, key="flh")
        capex = st.slider("Heat-pump cost at 100 °C [€/kW]", 300, 1200, 600, 50, key="capex")
        disc = st.slider("Interest / discount rate [%]", 3, 15, 8, key="disc") / 100
        copf = st.slider("Real-world COP vs. model", 0.8, 1.1, 1.0, 0.05, key="copf")
    if st.button("↺ Reset to 2025 reality"):
        for k in ["co2", "tax", "cap", "sub", "flh", "capex", "disc", "copf"]:
            st.session_state.pop(k, None)
        st.rerun()
    st.divider()
    st.caption("HeatPolicy-EU · prototype · Nov 2026 · Kaleb Kassa Lafebo  \n"
               "Data: Eurostat, IndustryHeat-EU (JRC-IDEES), EHPA. Model details at the bottom of the page.")

# =========================================================== step 3 =======
st.markdown('<p class="step">Step 3</p>', unsafe_allow_html=True)
st.header(f"Is a heat pump cheaper than a gas boiler in {cname}?")
st.markdown(f"Example: **{industry.split(' ', 1)[1]}**, using waste heat at {T_source} °C. "
            "Prices are what a mid-size factory paid in 2025 (Eurostat, excl. VAT).")


def run(tax, cap, co2_, sub, flh_, capex_, disc_, copf_):
    pr = prices.copy()
    if tax:
        pr = _el_tax_min(pr)
    if cap:
        pr = _cap_ratio(pr, 2.0)
    e = replace(Econ(), co2_price=co2_, capex_subsidy=sub / 100, flh=flh_, capex_hp_100=capex_,
                discount=disc_, cop_factor=copf_)
    r = lcoh(pr, UseCase("x", "x", T_source, T_sink), e, cop_map)
    return r, gap_decomposition(r)


res, dec = run(tax_min, cap2, co2, subsidy, flh, capex, disc, copf)
_, base_dec = run(False, False, 75, 0, flh, capex, disc, copf)     # same economics, no policy change
policy_on = tax_min or cap2 or co2 != 75 or subsidy > 0
cop = res[("summary", "cop")].iloc[0]
gap = dec.loc[country, "gap"]
hp, gas = res.loc[country, ("summary", "lcoh_hp")], res.loc[country, ("summary", "lcoh_boiler")]

drivers = dec.loc[country, ["energy", "network", "taxes"]]
worst = drivers.idxmax()
if gap < 0:
    msg = (f"✅ <b>Yes.</b> In {cname}, the heat pump makes heat for <b>{hp:.0f} €/MWh</b> vs. "
           f"<b>{gas:.0f} €/MWh</b> with gas — <b>{-gap:.0f} €/MWh cheaper</b> ({-100 * gap / gas:.0f} %).")
    css = "good"
else:
    msg = (f"❌ <b>Not yet.</b> In {cname}, the heat pump costs <b>{hp:.0f} €/MWh</b> vs. "
           f"<b>{gas:.0f} €/MWh</b> with gas — <b>{gap:.0f} €/MWh more expensive</b>. "
           f"Its biggest handicap: <b>{PARTS[worst][0].lower()}</b> on electricity "
           f"(+{drivers[worst]:.0f} €/MWh of heat).")
    css = "bad"
st.markdown(f'<div class="big-verdict {css}">{msg}</div>', unsafe_allow_html=True)
st.caption(f"The heat pump delivers {cop:.1f} kWh of heat per kWh of electricity (COP from our thermodynamic "
           f"model). In {cname}, electricity costs {res.loc[country, ('summary', 'ratio_actual')]:.1f}× the gas "
           f"price; the heat pump wins whenever this ratio is below "
           f"{res.loc[country, ('summary', 'ratio_breakeven')]:.1f}.")

a, b = st.columns([1, 1.25])
with a:
    fig = go.Figure()
    for k, (lab, col) in PARTS.items():
        fig.add_bar(x=["Gas boiler", "Heat pump"],
                    y=[res.loc[country, ("boiler", k)], res.loc[country, ("hp", k)]],
                    name=lab, marker_color=col, hovertemplate=lab + ": %{y:.1f} €/MWh<extra></extra>")
    fig.update_layout(barmode="stack", height=420, title="What one MWh of heat costs, piece by piece",
                      yaxis_title="€ per MWh of heat", margin=dict(l=0, r=0, t=40, b=0),
                      legend=dict(orientation="h", y=-0.15))
    st.plotly_chart(fig)
with b:
    m = pd.DataFrame({"geo": dec.index, "country": dec.country, "gap": dec.gap.round(1)})
    m["iso3"] = m.geo.map(ISO3)
    m["Verdict"] = m.gap.apply(lambda g: f"heat pump cheaper by {-g:.0f} €/MWh" if g < 0
                               else f"gas cheaper by {g:.0f} €/MWh")
    fig = px.choropleth(m, locations="iso3", color="gap", hover_name="country",
                        hover_data={"Verdict": True, "gap": False, "iso3": False}, scope="europe",
                        color_continuous_scale="RdBu_r", range_color=[-40, 40], labels={"gap": "€/MWh"},
                        title="Across the EU: blue = heat pump cheaper, red = gas cheaper")
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig)

n_now, n_base = int((dec.gap < 0).sum()), int((base_dec.gap < 0).sum())
k1, k2 = st.columns(2)
k1.metric("Countries where the heat pump is cheaper", f"{n_now} of {len(dec)}",
          delta=f"{n_now - n_base:+d} vs. 2025 policies" if policy_on else None)
k2.metric(f"Heat pump minus gas in {cname}", f"{gap:+.1f} €/MWh",
          delta=f"{gap - base_dec.loc[country, 'gap']:+.1f} vs. 2025 policies" if policy_on else None,
          delta_color="inverse")
if not policy_on:
    st.info("👈 **Try it:** open the *What if…?* panel on the left — e.g. cut electricity taxes or raise the "
            "CO₂ price — and watch countries turn blue.")

with st.expander("🔍 Why does the answer differ between countries?"):
    st.markdown("Each bar shows how much each part of the energy bill **helps (left)** or **hurts (right)** the "
                "heat pump compared with gas. The black dot is the net result.")
    dd = dec.sort_values("gap")
    fig = go.Figure()
    for k, (lab, col) in PARTS.items():
        fig.add_bar(y=dd.country, x=dd[k], name=lab, orientation="h", marker_color=col)
    fig.add_scatter(y=dd.country, x=dd.gap, mode="markers", name="Net difference",
                    marker=dict(color="black", size=8))
    fig.add_vline(x=0, line_color="black", line_width=1)
    fig.update_layout(barmode="relative", height=640, margin=dict(l=0, r=0, t=10, b=0),
                      xaxis_title="← helps heat pump   |   € per MWh of heat   |   helps gas →",
                      legend=dict(orientation="h", y=-0.1))
    st.plotly_chart(fig)
    st.markdown("**Take-away:** where gas still wins, the main obstacle is most often **grid charges** on "
                "electricity (e.g. Germany, Hungary), sometimes **taxes** (Italy, Poland) — so cutting taxes "
                "alone does not close the gap everywhere.")

with st.expander("📊 How sure are these results?"):
    mc = pd.read_csv(OUT / "layer2_montecarlo_B.csv", index_col=0)
    st.markdown(f"We re-ran the paper-industry case (60 → 150 °C) 3 000 times with uncertain equipment costs, "
                f"efficiencies, operating hours, interest rates and CO₂ prices. In **{cname}**, the heat pump "
                f"came out cheaper in **{100 * mc.loc[country, 'prob_hp_cheaper']:.0f} %** of runs.")
    mc = mc.sort_values("prob_hp_cheaper")
    fig = px.bar(mc, y="country", x="prob_hp_cheaper", orientation="h", range_x=[0, 1],
                 color="prob_hp_cheaper", color_continuous_scale="RdBu",
                 labels={"prob_hp_cheaper": "Chance the heat pump is cheaper", "country": ""})
    fig.update_layout(height=560, coloraxis_showscale=False, margin=dict(l=0, r=0, t=10, b=0),
                      xaxis_tickformat=".0%")
    st.plotly_chart(fig)

with st.expander("📚 Method, assumptions and sources"):
    st.markdown((ROOT / "README.md").read_text(encoding="utf-8"))

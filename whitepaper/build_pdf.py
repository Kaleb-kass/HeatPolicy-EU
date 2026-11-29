"""
Build the HeatPolicy-EU white paper as PDF without a LaTeX installation.
Text mirrors main.tex; equations are typeset with matplotlib mathtext (STIX fonts).
Run:  python build_pdf.py   ->  HeatPolicy-EU_WhitePaper.pdf
"""
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Image, Table,
                                TableStyle, KeepTogether, HRFlowable, ListFlowable, ListItem)

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
OUT = HERE / "HeatPolicy-EU_WhitePaper.pdf"

# ------------------------------------------------------------------ fonts --
FD = Path("C:/Windows/Fonts")
pdfmetrics.registerFont(TTFont("TNR", str(FD / "times.ttf")))
pdfmetrics.registerFont(TTFont("TNR-B", str(FD / "timesbd.ttf")))
pdfmetrics.registerFont(TTFont("TNR-I", str(FD / "timesi.ttf")))
pdfmetrics.registerFont(TTFont("TNR-BI", str(FD / "timesbi.ttf")))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")
matplotlib.rcParams.update({"mathtext.fontset": "stix", "font.family": "STIXGeneral"})

BLUE = colors.HexColor("#1f3a68")
body = ParagraphStyle("body", fontName="TNR", fontSize=10.8, leading=14.2, alignment=TA_JUSTIFY, spaceAfter=6)
small = ParagraphStyle("small", parent=body, fontSize=9.3, leading=11.8, spaceAfter=3)
cap = ParagraphStyle("cap", parent=body, fontSize=9.3, leading=11.8, spaceBefore=3, spaceAfter=10)
h1 = ParagraphStyle("h1", fontName="TNR-B", fontSize=13.5, leading=17, spaceBefore=12, spaceAfter=6, textColor=BLUE)
h2 = ParagraphStyle("h2", fontName="TNR-B", fontSize=11.5, leading=14.5, spaceBefore=8, spaceAfter=4, textColor=BLUE)
title = ParagraphStyle("title", fontName="TNR-B", fontSize=17, leading=21.5, alignment=TA_CENTER, spaceAfter=6)
subtitle = ParagraphStyle("subtitle", fontName="TNR", fontSize=12.5, leading=16, alignment=TA_CENTER, spaceAfter=10)
center = ParagraphStyle("center", parent=body, alignment=TA_CENTER, spaceAfter=2)
ref = ParagraphStyle("ref", parent=small, leftIndent=14, firstLineIndent=-14, spaceAfter=4, alignment=0)
cell = ParagraphStyle("cell", fontName="TNR", fontSize=9.2, leading=11.2)
cellb = ParagraphStyle("cellb", parent=cell, fontName="TNR-B")

story = []
fig_n = [0]
tab_n = [0]
eq_n = [0]


def P(t, s=body):
    story.append(Paragraph(t, s))


def H1(t):
    story.append(Paragraph(t, h1))


def H2(t):
    story.append(Paragraph(t, h2))


def bullets(items, numbered=False):
    story.append(ListFlowable([ListItem(Paragraph(i, body), leftIndent=14) for i in items],
                              bulletType="1" if numbered else "bullet", start="1" if numbered else None,
                              bulletFormat="%s." if numbered else None,
                              bulletFontName="TNR", bulletFontSize=10, leftIndent=16))


def equation(tex, numbered=True, size=12.5):
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, f"${tex}$", fontsize=size)
    buf = BytesIO()
    fig.savefig(buf, dpi=300, format="png", bbox_inches="tight", pad_inches=0.04, transparent=True)
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    img.drawWidth, img.drawHeight = img.imageWidth * 72 / 300, img.imageHeight * 72 / 300
    if numbered:
        eq_n[0] += 1
        t = Table([[Spacer(1, 1), img, Paragraph(f"({eq_n[0]})", body)]], colWidths=[1.5 * cm, 13 * cm, 1.5 * cm])
    else:
        t = Table([[img]], colWidths=[16 * cm])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 2)]))
    story.append(t)
    return eq_n[0]


def figure(fname, caption, width_frac=0.8):
    fig_n[0] += 1
    img = Image(str(FIG / fname))
    w = 16.4 * cm * width_frac
    img.drawHeight, img.drawWidth = img.imageHeight * w / img.imageWidth, w
    story.append(KeepTogether([img, Paragraph(f"<b>Figure {fig_n[0]}.</b> {caption}", cap)]))


def table(caption, rows, col_widths, header_rows=1, span=None):
    tab_n[0] += 1
    data = [[Paragraph(str(c), cellb if r < header_rows else cell) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in col_widths], repeatRows=header_rows)
    st = [("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.black),
          ("LINEBELOW", (0, header_rows - 1), (-1, header_rows - 1), 0.6, colors.black),
          ("LINEBELOW", (0, -1), (-1, -1), 1.0, colors.black),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    if span:
        st += span
    t.setStyle(TableStyle(st))
    story.append(KeepTogether([Paragraph(f"<b>Table {tab_n[0]}.</b> {caption}", cap), t, Spacer(1, 10)]))


# ================================================================= title ===
story.append(Spacer(1, 6))
P("HeatPolicy-EU: Linking Industrial Heat Demand, the Levelised Cost of Heat and Policy Instruments to "
  "High-Temperature Heat Pump Deployment in the European Union", title)
P("White Paper — Prototype assessment with public data", subtitle)
P("<b>Kaleb Kassa Lafebo</b>", center)
P("M.Sc. Energy Engineering, University of Padova, Italy · kalebkassa.lafebo@gmail.com", center)
P("November 2026", center)
story.append(Spacer(1, 10))

abstract = (
    "Process heat is the largest end use in EU industry and remains predominantly fossil-fired, yet about 37 % of "
    "it is required below 200 °C, the range served by high-temperature heat pumps (HTHPs). Installed industrial "
    "heat pumps supplied only about 7 TWh in 2022. This white paper presents <i>HeatPolicy-EU</i>, an open, "
    "three-layer prototype that links (i) a thermodynamic HTHP model, (ii) a levelised cost of heat (LCoH) model "
    "that attributes the cost gap between HTHPs and gas boilers to individual regulated components of the energy "
    "price, and (iii) an interactive dashboard. Layer 1 evaluates 1 323 operating points for six working fluids "
    "and a steam-generating HTHP with mechanical vapour recompression (MVR); it reproduces reported experimental "
    "COPs at a 70 K lift (2.2–2.6 vs. 2.2–2.8) and shows that low-GWP single-stage cycles become infeasible above "
    "roughly 150–180 °C. Layer 2 applies Eurostat 2025 price components for a mid-size industrial consumer in 24 "
    "Member States. At 2025 prices, HTHPs are already cheaper than gas boilers in 17, 11 and 7 countries for heat "
    "at 120, 150 and 180 °C, respectively; the break-even electricity-to-gas price ratio is 3.4, 3.0 and 2.7. "
    "Decomposition shows that where gas still wins, electricity <i>network charges</i>—not taxes—are most often "
    "the dominant handicap (8 of 13 countries at 150 °C). Capping the price ratio at 2.0, the target of the 2026 "
    "EU Electrification Action Plan, makes HTHPs cheaper in all 24 countries, whereas reducing electricity taxes "
    "to the EU minimum does so in 17. The results indicate that network-tariff design deserves the same policy "
    "attention as energy taxation, and they define a research agenda for installation-level mapping, regulatory "
    "diagnosis and scenario development.")
abs_tbl = Table([[Paragraph("<b>Abstract</b>", ParagraphStyle("ah", parent=body, fontName="TNR-B"))],
                 [Paragraph(abstract, small)],
                 [Paragraph("<b>Keywords:</b> industrial heat pumps; high-temperature heat pumps; levelised cost of "
                            "heat; energy policy; network tariffs; energy taxation; EU Emissions Trading System; "
                            "industrial decarbonisation", small)]], colWidths=[15.6 * cm])
abs_tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f2f5fa")),
                             ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#9fb3d1")),
                             ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
story.append(abs_tbl)
story.append(Spacer(1, 8))

# ========================================================== 1 introduction ==
H1("1. Introduction")
P("Heat accounts for about 47 % of the energy demand of EU industry and is supplied for more than 80 % by fossil "
  "fuels (EHPA, 2025a, citing Agora Industry). Direct electrification is technically possible for most of it: a "
  "bottom-up assessment of eleven sectors covering 92 % of European industrial CO<sub>2</sub> emissions found "
  "that 78 % of their energy demand could be electrified with established technologies (Madeddu et al., 2020). "
  "Among electrification options, heat pumps stand out because they upgrade low-grade waste heat instead of "
  "converting electricity directly into heat, achieving coefficients of performance (COP) of 2–4 in industrial "
  "conditions (Arpagaus et al., 2018).")
P("The technical potential is large. About 37 % of the final energy demand for process heating in Europe—roughly "
  "722 TWh per year—lies below 200 °C and could be supplied by industrial heat pumps (EHPA, 2025a). A bottom-up "
  "market study estimated 23 GW of capacity in 4 174 units covering 641 PJ/a in only four sectors (Marina et al., "
  "2021). Deployment, however, lags far behind: the installed stock of industrial heat pumps was estimated at "
  "about 7 TWh of final energy in 2022 (EHPA, 2025a), roughly 1 % of the addressable potential.")
P("The literature consistently identifies economics, and in particular the ratio between electricity and gas "
  "prices, as the main barrier (Arpagaus et al., 2018; Jovet et al., 2022; Simon and Guardia Calsina, 2025). "
  "Electricity prices, however, are not a single number. They combine the commodity, network charges, and taxes "
  "and levies, each set by different regulators. Most techno-economic studies treat the price as a fixed input; "
  "few attribute the cost gap between heat pumps and fossil boilers to its regulated components across "
  "countries. Without that attribution, it is difficult to tell which policy lever—energy taxation, "
  "network-tariff reform, carbon pricing or capital subsidies—would be most effective in a given Member State.")
P("This white paper addresses that gap with a transparent, open-data prototype. Its contributions are:")
bullets(["a thermodynamic HTHP model covering 100–200 °C supply temperatures, including a steam-generating "
         "HTHP + MVR route, validated against reported experimental data;",
         "a component-resolved LCoH model for 24 EU Member States that attributes the HTHP–gas cost gap to capital, "
         "energy, network, taxes and carbon costs, and computes the break-even electricity-to-gas price ratio;",
         "a comparison of five policy cases and a Monte Carlo uncertainty analysis;",
         "an interactive dashboard that makes these results accessible to non-specialists."], numbered=True)
P("Section 2 describes the methodology and data, Section 3 presents the results, Section 4 discusses policy "
  "implications and limitations, and Section 5 concludes with a research agenda.")

# ========================================================== 2 methodology ===
H1("2. Methodology")
H2("2.1 Framework")
P("HeatPolicy-EU is organised in three connected layers (Table 1). Layer 1 converts process temperatures into a "
  "COP; Layer 2 converts COP and energy prices into a component-resolved cost of heat; Layer 3 presents both "
  "together with data on industrial heat demand. All code and processed data are openly available (see <i>Data "
  "and code availability</i>).")
table("Structure of the HeatPolicy-EU framework.",
      [["Layer", "Content", "Main data"],
       ["1. Engineering", "Vapour-compression HTHP model with IHX; steam-generating HTHP + MVR; COP map",
        "CoolProp real-fluid properties (Bell et al., 2014)"],
       ["2. Techno-economics &amp; policy", "LCoH of HTHP vs. gas boiler; gap decomposition; break-even price ratio; "
        "policy cases; Monte Carlo", "Eurostat 2025 price components (Eurostat, 2026a)"],
       ["3. Dashboard", "Heat provision by fuel; heat by temperature; interactive LCoH and policy explorer",
        "Eurostat energy balance (Eurostat, 2026b); IndustryHeat-EU (Gjorgievski et al., 2025)"]],
      [3.2, 7.0, 5.8])

H2("2.2 Layer 1: high-temperature heat pump model")
P("<b>Single-stage cycle.</b> A subcritical vapour-compression cycle with an internal heat exchanger (IHX) is "
  "evaluated with CoolProp (Bell et al., 2014). The evaporation and condensation temperatures follow from the "
  "source and sink temperatures with fixed approach temperatures, <i>T</i><sub>evap</sub> = "
  "<i>T</i><sub>source</sub> − 10 K and <i>T</i><sub>cond</sub> = <i>T</i><sub>sink</sub> + 5 K. The vapour "
  "leaves the evaporator with 5 K superheat; the liquid leaves the condenser with 5 K subcooling. For dry fluids, "
  "the IHX provides the additional suction superheat required to avoid wet compression, i.e. to ensure that "
  "isentropic compression ends at or above the saturated-vapour entropy at condensing pressure (plus a 2 K "
  "margin). The compressor discharge enthalpy and the heating COP are")
equation(r"h_2 = h_1 + \frac{h_{2s}-h_1}{\eta_{is}}, \qquad \mathrm{COP} = \frac{h_2 - h_3}{(h_2 - h_1)/\eta_m}")
P("where states 1, 2 and 3 are compressor suction, compressor discharge and condenser outlet, "
  "η<sub>is</sub> = 0.70 is the isentropic efficiency and η<sub>m</sub> = 0.95 the motor and drive efficiency. "
  "Performance is benchmarked against the Carnot COP through the second-law efficiency")
equation(r"\eta_{II} = \frac{\mathrm{COP}}{\mathrm{COP}_{\mathrm{Carnot}}}, \qquad "
         r"\mathrm{COP}_{\mathrm{Carnot}} = \frac{T_{\mathrm{sink}}}{T_{\mathrm{sink}} - T_{\mathrm{source}}}\ \ [\mathrm{K}]")
P("An operating point is infeasible if <i>T</i><sub>cond</sub> &gt; <i>T</i><sub>crit</sub> − 10 K, the discharge "
  "temperature exceeds 250 °C, or the pressure ratio exceeds 15.")
P("<b>Working fluids.</b> Six fluids are evaluated: R1233zd(E), R1234ze(Z), R600 (butane), R601 (pentane), R718 "
  "(water) and R245fa as a high-GWP reference. Only fluids with GWP<sub>100</sub> ≤ 150 are used downstream.")
P("<b>Steam-generating HTHP + MVR.</b> Above the single-stage limit, a closed-cycle HTHP evaporates water into "
  "low-pressure steam at an intermediate temperature <i>T</i><sub>mid</sub>, and a mechanical vapour "
  "recompression (MVR) stage with water-injection desuperheating lifts it to the sink temperature. Per kilogram "
  "of steam,")
equation(r"\mathrm{COP}_{\mathrm{HTHP+MVR}} = \frac{\Delta h_{fg}(T_{\mathrm{mid}}) + w_{\mathrm{MVR}}}"
         r"{\Delta h_{fg}(T_{\mathrm{mid}})/\mathrm{COP}_{\mathrm{bottom}} + w_{\mathrm{MVR}}}, \qquad "
         r"w_{\mathrm{MVR}} = \frac{h_{2s}-h_1}{\eta_{\mathrm{MVR}}\,\eta_m}")
P("with η<sub>MVR</sub> = 0.70 and <i>T</i><sub>mid</sub> chosen between 110 and 155 °C to maximise COP. The "
  "number of MVR stages is estimated assuming a pressure ratio of 2.5 per stage.")
P("<b>Grid and outputs.</b> The model covers source temperatures of 40–80 °C and sink temperatures of "
  "100–200 °C in 5 K steps (1 323 operating points). For each source–sink pair, the best feasible low-GWP option "
  "forms the COP map passed to Layer 2.")

H2("2.3 Layer 2: levelised cost of heat and policy model")
P("<b>Cost model.</b> The LCoH of an HTHP and of a natural-gas steam boiler is computed for each Member State as "
  "the sum of five additive components, LCoH = Σ<sub><i>k</i></sub> <i>L</i><sub><i>k</i></sub>, where <i>k</i> = "
  "capital, energy, network, taxes and carbon:")
e_hp = equation(r"\mathrm{LCoH}_{\mathrm{HP}} = \frac{[\mathrm{CRF}(r,n_{\mathrm{HP}})(1-s)+\phi]\,c_{\mathrm{HP}}}"
                r"{\mathrm{FLH}} + \frac{p^{\mathrm{el}}_{\mathrm{energy}} + p^{\mathrm{el}}_{\mathrm{network}} + "
                r"p^{\mathrm{el}}_{\mathrm{taxes}}}{\mathrm{COP}}")
e_b = equation(r"\mathrm{LCoH}_{\mathrm{B}} = \frac{[\mathrm{CRF}(r,n_{\mathrm{B}})+\phi]\,c_{\mathrm{B}}}"
               r"{\mathrm{FLH}} + \frac{p^{\mathrm{gas}}_{\mathrm{energy}} + p^{\mathrm{gas}}_{\mathrm{network}} + "
               r"p^{\mathrm{gas}}_{\mathrm{taxes}}}{\eta_{\mathrm{B}}} + \frac{P_{\mathrm{CO_2}}\,e_{\mathrm{gas}}}"
               r"{\eta_{\mathrm{B}}}")
P("where CRF(<i>r</i>,<i>n</i>) = <i>r</i>(1+<i>r</i>)<super><i>n</i></super>/[(1+<i>r</i>)<super><i>n</i></super> − 1] "
  "is the capital recovery factor, <i>c</i> the specific investment cost, φ the fixed O&amp;M share, <i>s</i> a "
  "capital subsidy, FLH the annual full-load hours, <i>p</i> the price components, η<sub>B</sub> the boiler "
  "efficiency, <i>P</i><sub>CO2</sub> the EU ETS price and <i>e</i><sub>gas</sub> the emission factor. No direct "
  "carbon cost is attributed to the HTHP, since the ETS cost of power generation is already included in the "
  "electricity price. The HTHP investment cost increases with supply temperature as <i>c</i><sub>HP</sub> = 600 + "
  "5 (<i>T</i><sub>sink</sub> − 100) €/kW<sub>th</sub>. Table 2 lists all assumptions.")
P(f"<b>Gap decomposition and break-even ratio.</b> Because the components are additive, the cost gap Δ = "
  "LCoH<sub>HP</sub> − LCoH<sub>B</sub> = Σ<sub><i>k</i></sub>(<i>L</i><sub><i>k</i></sub><super>HP</super> − "
  "<i>L</i><sub><i>k</i></sub><super>B</super>) can be attributed exactly to each component; a positive "
  f"contribution handicaps the heat pump. Equating Eqs. ({e_hp}) and ({e_b}) gives the break-even all-in "
  "electricity price and the break-even electricity-to-gas price ratio")
equation(r"R^{*} = \frac{\mathrm{COP}\,(\mathrm{LCoH}_{\mathrm{B}} - L^{\mathrm{HP}}_{\mathrm{capital}})}"
         r"{p^{\mathrm{gas}}_{\mathrm{total}}}")
P("The HTHP is cheaper whenever the actual ratio <i>R</i> = <i>p</i><super>el</super><sub>total</sub> / "
  "<i>p</i><super>gas</super><sub>total</sub> is below <i>R</i>*.")
table("Techno-economic assumptions (base case and Monte Carlo ranges). Values are illustrative and intended for "
      "comparison across countries, not for plant-level investment decisions.",
      [["Parameter", "Base value", "Monte Carlo range (uniform)"],
       ["HTHP investment at 100 °C sink, <i>c</i><sub>HP</sub>", "600 €/kW<sub>th</sub> (+5 €/kW per K)",
        "360–840 €/kW<sub>th</sub> (±40 %)"],
       ["Gas boiler investment, <i>c</i><sub>B</sub>", "150 €/kW<sub>th</sub>", "–"],
       ["Fixed O&amp;M, φ", "2 %/yr of investment", "–"],
       ["Lifetime HTHP / boiler", "20 / 25 yr", "–"],
       ["Real discount rate, <i>r</i>", "8 %", "5–12 %"],
       ["Full-load hours, FLH", "6 000 h/yr", "4 000–8 000 h/yr"],
       ["Boiler efficiency (GCV), η<sub>B</sub>", "0.85", "0.80–0.92"],
       ["COP correction factor", "1.00", "0.85–1.05"],
       ["Gas emission factor, <i>e</i><sub>gas</sub>", "0.182 t CO<sub>2</sub>/MWh<sub>GCV</sub>", "–"],
       ["EU ETS price, <i>P</i><sub>CO2</sub>", "75 €/t", "60–150 €/t"]],
      [6.4, 5.0, 4.6])
P("<b>Price data.</b> Electricity and gas price components for 2025 are taken from Eurostat datasets "
  "nrg_pc_205_c and nrg_pc_203_c (Eurostat, 2026a) for a mid-size industrial consumer: electricity band ID "
  "(2–20 GWh/yr) and gas band I4 (100 000–999 999 GJ/yr, about 28–278 GWh/yr). The components are <i>energy and "
  "supply</i>, <i>network costs</i>, and <i>taxes, fees, levies and charges</i>. VAT, which is recoverable for "
  "industry, is removed from the tax component. As a consistency check, the reconstructed totals were compared "
  "with the bi-annual prices “excluding VAT and other recoverable taxes” (nrg_pc_205, nrg_pc_203); they agree "
  "within ±3.5 % for all 24 countries with complete data (Cyprus, Luxembourg and Malta lack complete gas data).")
P("<b>Use cases.</b> Three illustrative industrial applications span the HTHP range (Table 3).")
table("Industrial use cases and the COP from Layer 1 (best low-GWP option).",
      [["", "Application", "Source → sink", "COP", "Route"],
       ["A", "Food &amp; beverages: pasteurisation, process water", "50 → 120 °C", "2.64", "HTHP + MVR"],
       ["B", "Pulp &amp; paper: low-pressure drying steam", "60 → 150 °C", "2.50", "HTHP + MVR"],
       ["C", "Chemicals: medium-pressure process steam", "70 → 180 °C", "2.38", "HTHP + MVR"]],
      [0.8, 7.4, 2.8, 1.4, 2.6])
P("<b>Policy cases.</b> Each case changes one regulated component (or a combination), all other inputs "
  "remaining at their base values:")
bullets(["<i>Electricity taxes at the EU minimum</i>: the electricity tax component is reduced to 0.5 €/MWh, the "
         "minimum level for business use under the Energy Taxation Directive (Council of the EU, 2003);",
         "<i>CO<sub>2</sub> price of 130 €/t</i>;",
         "<i>40 % capital subsidy</i> for the HTHP;",
         "<i>Price ratio capped at 2.0</i>: all electricity price components are scaled proportionally so that "
         "<i>R</i> ≤ 2.0, the 2030 target for industry in the European Commission's Electrification Action Plan "
         "of July 2026 (EHPA, 2026);",
         "<i>Combined</i>: cases 1 and 2."], numbered=True)
P("<b>Uncertainty.</b> A Monte Carlo analysis (3 000 draws, independent uniform distributions, Table 2) yields, "
  "for each country, the 10th/50th/90th percentiles of the cost gap and the probability that the HTHP is "
  "cheaper. A one-at-a-time tornado analysis is reported for Spain, use case B.")

H2("2.4 Layer 3: heat demand characterisation and dashboard")
P("Industrial final energy use by fuel and sub-sector is taken from the Eurostat complete energy balances for "
  "2024 (Eurostat, 2026b). Heat demand by temperature band is taken from IndustryHeat-EU (Gjorgievski et al., "
  "2025), which is derived from JRC-IDEES 2021 (European Commission JRC, 2024) following Madeddu et al. (2020). "
  "Temperature-resolved estimates of this kind follow the bottom-up approach established by Rehfeldt et al. "
  "(2018). The IndustryHeat-EU bands (&lt;100, 100–400, 400–1 000 and &gt;1 000 °C, plus boiler steam) do not "
  "align with the 200 °C HTHP limit; the HTHP-addressable heat is therefore estimated as all heat below 100 °C "
  "plus 75 % of boiler steam and 50 % of the 100–400 °C band. Both shares are exposed as adjustable assumptions "
  "in the dashboard. The dashboard (Streamlit) presents the analysis as three guided questions, with a "
  "plain-language verdict per country and interactive policy levers.")

# ============================================================== 3 results ===
H1("3. Results")
H2("3.1 HTHP performance and validation")
P("Of the 1 323 operating points, 582 are feasible. Figure 1 shows COP as a function of supply temperature for a "
  "60 °C waste-heat source. Single-stage cycles reach COPs of 3.8–4.1 at 100 °C but are limited by the critical "
  "temperature and pressure ratio: low-GWP fluids are feasible up to 135 °C (R1234ze(Z), R600), 150 °C "
  "(R1233zd(E)) and 165–180 °C (R601, depending on source temperature). Above about 120 °C, the "
  "steam-generating HTHP + MVR route gives the highest COP, decreasing from 3.0 at 120 °C to 2.0 at 200 °C for a "
  "60 °C source. Second-law efficiencies are 0.33–0.47 for single-stage cycles and 0.43–0.60 for HTHP + MVR, "
  "within the range commonly reported for industrial heat pumps.")
figure("fig1_cop_vs_sink_T60.png", "Heating COP versus heat-sink supply temperature for a 60 °C waste-heat "
       "source. Shaded band: 40–60 % of the Carnot COP. Source: HeatPolicy-EU, Layer 1.", 0.74)
P("Figure 2 compares the model with the experimental COP ranges reported by Arpagaus et al. (2018) for a 120 °C "
  "sink. At a 70 K lift the model gives 2.22–2.56 against a reported 2.2–2.8. At a 30 K lift the model is "
  "15–20 % below the reported 5.7–6.5, a conservative bias caused by the fixed approach temperatures. Because "
  "lower COPs make HTHPs look more expensive, this bias errs on the side of caution for the economic analysis.")
figure("fig2_cop_vs_lift_benchmark.png", "Model COP versus temperature lift for all feasible points, compared "
       "with experimental ranges reported for a 120 °C sink (Arpagaus et al., 2018).", 0.74)

H2("3.2 Industrial heat demand and HTHP potential")
P("In 2024, EU27 industry used 2 506 TWh of final energy, 48 % of which came from fossil fuels; natural gas alone "
  "provided 796 TWh (Eurostat, 2026b). In the IndustryHeat-EU data (reference year 2021), non-electric heat "
  "below 100 °C amounts to 221 TWh, boiler steam to 678 TWh, heat at 100–400 °C to 42 TWh, heat at 400–1 000 °C "
  "to 198 TWh and heat above 1 000 °C to 464 TWh. With the shares described in Section 2.4, the HTHP-addressable "
  "heat is about 750 TWh/yr. This agrees with the independent estimate of 722 TWh by EHPA (2025a) and is two "
  "orders of magnitude above the estimated 7 TWh supplied by industrial heat pumps today.")

H2("3.3 Cost-competitiveness at 2025 prices")
P("Table 4 (baseline row) and Figure 3 summarise the baseline results. The break-even price ratio <i>R</i>* is "
  "3.4 for use case A, 3.0 for B and 2.7 for C, and varies little between countries because it is driven mainly "
  "by the COP-to-boiler-efficiency ratio. Actual 2025 ratios range from 0.9 in Sweden and Finland to 4.6 in "
  "Ireland, with a median of 3.1. Consequently, HTHPs are already cheaper than gas boilers in 17 of 24 countries "
  "for use case A, 11 for B and 7 for C.")
figure("fig5_price_ratio_vs_breakeven.png", "Actual 2025 electricity-to-gas price ratio (dots; all-in, excluding "
       "VAT) versus the break-even ratio for the three use cases (vertical marks). The HTHP is cheaper where the "
       "dot lies to the left of the corresponding mark. Dashed line: 2030 target of the EU Electrification Action "
       "Plan for industry.", 0.78)

H2("3.4 What drives the cost gap?")
P("Figure 4 decomposes the cost gap for use case B. Two components are common to all countries: the HTHP's higher "
  "capital cost adds +14.4 €/MWh<sub>th</sub>, while the ETS cost avoided by the HTHP contributes "
  "−16.1 €/MWh<sub>th</sub> at 75 €/t. The outcome is therefore decided by the electricity price components, "
  "which differ widely. Among the 13 countries where gas is cheaper, the largest handicap of the HTHP is the "
  "electricity <i>network</i> component in 8 countries—for example Germany (+15.9 €/MWh<sub>th</sub>) and "
  "Hungary (+14.9 €/MWh<sub>th</sub>)—<i>taxes and levies</i> in 3 countries—for example Italy "
  "(+15.8 €/MWh<sub>th</sub>) and Poland (+23.8 €/MWh<sub>th</sub>)—and the <i>energy</i> component in 2 "
  "countries (Ireland and Greece). The pattern holds across use cases: network charges are the dominant handicap "
  "in 4 of 7 countries for use case A and 11 of 17 for use case C. In Sweden and Finland, high taxes on gas, "
  "which include national carbon taxes, make HTHPs cheaper by about 65–80 €/MWh<sub>th</sub>.")
figure("fig4_gap_decomposition_B.png", "Decomposition of the LCoH gap between HTHP and gas boiler by cost "
       "component, use case B (60 → 150 °C, COP 2.5), 2025 prices. Negative contributions favour the HTHP; dots "
       "show the net gap.", 0.86)

H2("3.5 Policy cases")
P("Table 4 and Figure 5 compare the policy cases. Capping the electricity-to-gas ratio at 2.0 makes HTHPs cheaper "
  "in all 24 countries for all three use cases, reducing the median gap to −21 €/MWh<sub>th</sub> for use case B. "
  "Reducing electricity taxes to the EU minimum is effective where taxes dominate (e.g. Italy, Poland) but leaves "
  "7 countries gas-favoured for use case B; in four of them (Belgium, Bulgaria, Hungary and Romania) network "
  "charges are the dominant handicap. A CO<sub>2</sub> price of 130 €/t (18 countries) is slightly more "
  "effective than a 40 % capital subsidy (16 countries) for use case B. The combination of minimum electricity "
  "taxes and 130 €/t brings 23 of 24 countries into the HTHP's favour for use case B; Ireland remains the "
  "exception because of its high electricity commodity price.")
table("Number of countries (of 24) where the HTHP is cheaper than a gas boiler, and median LCoH gap "
      "(€/MWh<sub>th</sub>; negative favours the HTHP).",
      [["", "A: 50 → 120 °C", "", "B: 60 → 150 °C", "", "C: 70 → 180 °C", ""],
       ["Policy case", "<i>n</i>", "median gap", "<i>n</i>", "median gap", "<i>n</i>", "median gap"],
       ["Baseline 2025", "17", "−5.0", "11", "+1.0", "7", "+6.8"],
       ["Electricity taxes at EU minimum", "21", "−13.0", "17", "−6.8", "12", "−0.7"],
       ["CO<sub>2</sub> price 130 €/t", "22", "−16.8", "18", "−10.8", "15", "−5.0"],
       ["40 % capital subsidy", "18", "−9.8", "16", "−4.8", "12", "0.0"],
       ["Price ratio capped at 2.0", "24", "−26.0", "24", "−20.8", "24", "−15.6"],
       ["Combined (min. el. tax + CO<sub>2</sub> 130)", "23", "−24.8", "23", "−18.5", "20", "−12.5"]],
      [5.8, 1.2, 2.0, 1.2, 2.0, 1.2, 2.0], header_rows=2,
      span=[("SPAN", (1, 0), (2, 0)), ("SPAN", (3, 0), (4, 0)), ("SPAN", (5, 0), (6, 0)),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("LINEBELOW", (1, 0), (2, 0), 0.4, colors.black), ("LINEBELOW", (3, 0), (4, 0), 0.4, colors.black),
            ("LINEBELOW", (5, 0), (6, 0), 0.4, colors.black)])
figure("fig6_policy_heatmap_B.png", "LCoH gap (HTHP − gas boiler, €/MWh<sub>th</sub>) by country and policy "
       "case, use case B. Blue cells favour the HTHP.", 0.74)

H2("3.6 Uncertainty")
P("Under the Monte Carlo ranges of Table 2, the probability that the HTHP is cheaper for use case B is 1.00 in "
  "Sweden and Finland, 0.93–0.97 in Denmark, Latvia and Estonia, 0.83–0.85 in France and Lithuania and 0.72 in "
  "Spain, around 0.5 in Bulgaria, Croatia and the Netherlands, 0.18 in Germany and 0.02 or less in Italy, Greece "
  "and Ireland. For Spain (Figure 6), the baseline gap is −3.4 €/MWh<sub>th</sub>; the CO<sub>2</sub> price has "
  "the largest influence (from −0.1 to −19.4 €/MWh<sub>th</sub> over 60–150 €/t), followed by the 2.0 ratio cap "
  "(−17.9 €/MWh<sub>th</sub>), the COP (+5.3 to −5.7 €/MWh<sub>th</sub>) and the full-load hours (+3.9 to "
  "−7.0 €/MWh<sub>th</sub>). Reducing electricity taxes to the EU minimum improves the Spanish case by only "
  "5.2 €/MWh<sub>th</sub>, because taxes are a small share of the industrial electricity price in Spain.")
figure("fig7_tornado_ES_B.png", "Tornado diagram of the LCoH gap for Spain, use case B. Blue: techno-economic "
       "parameters (ranges in Table 2); purple: policy cases.", 0.72)

# ============================================================ 4 discussion ==
H1("4. Discussion")
H2("4.1 Policy implications")
P("Three findings are relevant for policy design.")
P("<i>First, the electricity-to-gas price ratio is a robust summary indicator.</i> The break-even ratios found "
  "here (2.7–3.4) are higher than the ratio of about 2 that industry puts forward as the target for heat pumps "
  "to be the preferred choice (EHPA, 2025b); that target therefore contains a margin for plant-specific costs. "
  "The results are also consistent with the IEA's observation that heat pumps are the most cost-effective "
  "electrification route for low-temperature industrial heat but that no single universal price ratio "
  "guarantees competitiveness (Simon and Guardia Calsina, 2025). The Electrification Action Plan target of 2.0 "
  "(EHPA, 2026) would be sufficient for all three use cases in all 24 countries, leaving a margin for higher "
  "capital costs or lower COPs at real plants.")
P("<i>Second, the regulatory cause of the gap differs by country.</i> The EU debate focuses on energy taxation "
  "(EHPA, 2025a). The decomposition shows, however, that in most countries where gas is still cheaper, network "
  "charges are the larger handicap. Tax reform alone would leave several of these countries gas-favoured, "
  "whereas network-tariff instruments—for example reduced or capacity-based tariffs for flexible electrified "
  "heat—would target the dominant component. This country-specific attribution is precisely the kind of "
  "diagnosis needed to identify ineffective elements of the regulatory framework.")
P("<i>Third, carbon pricing and capital support are complementary but not sufficient alone.</i> The ETS cost "
  "avoided by the HTHP (−16.1 €/MWh<sub>th</sub> at 75 €/t) roughly offsets its additional capital cost "
  "(+14.4 €/MWh<sub>th</sub>), so the outcome hinges on electricity price components. These results agree with "
  "Jovet et al. (2022), who identify economics as the main barrier in 2030, and with Markussen et al. (2025), "
  "who find heat pumps to be the most cost-effective technology for heat up to 150 °C.")
H2("4.2 Limitations")
P("The prototype has several limitations that should be addressed before its results are used for decisions:")
bullets(["<b>Price data.</b> Eurostat band averages do not capture plant-specific exemptions, tax refunds, "
         "capacity-based tariff elements or grid-connection costs, which can be decisive for large new electric "
         "loads.",
         "<b>Carbon costs.</b> National carbon taxes on gas (e.g. Sweden, Finland) are included in the tax "
         "component and may overlap with the ETS cost for installations covered by both; free allocation is not "
         "modelled explicitly.",
         "<b>Investment costs.</b> Investment costs are generic assumptions, not vendor quotations; this is "
         "mitigated by the ±40 % Monte Carlo range.",
         "<b>Thermodynamic model.</b> The model is steady-state and design-point only. The HTHP + MVR route "
         "assumes ideal desuperheating and neglects steam-network losses, so its COP is an upper estimate. "
         "Transcritical and Brayton cycles are not considered.",
         "<b>Heat demand data.</b> The temperature data refer to 2021 and their bands do not align with the "
         "200 °C limit, so the addressable potential depends on two stated assumptions.",
         "<b>System scope.</b> Waste-heat availability, part-load operation, thermal storage and hybrid "
         "operation are not modelled."])

# =========================================================== 5 conclusions ==
H1("5. Conclusions and research agenda")
P("HeatPolicy-EU links a validated thermodynamic HTHP model with a component-resolved cost model and public EU "
  "data. At 2025 prices, HTHPs are already cheaper than gas boilers in 7–17 of 24 Member States, depending on the "
  "supply temperature; the break-even electricity-to-gas price ratio is about 3. Where gas still wins, "
  "electricity network charges are more often the decisive handicap than taxes. A price ratio of 2.0, as "
  "targeted by the EU for 2030, would make HTHPs cheaper in every country studied.")
P("The prototype also exposes the main gaps that a doctoral project could close:")
bullets(["<b>Installation-level mapping.</b> No public dataset reports where the 7 TWh of industrial heat-pump "
         "supply is located, by sector and country, or how performance varies with operating conditions and "
         "scale.",
         "<b>Regulatory diagnosis.</b> The component decomposition should be extended into a logic-numerical "
         "method that identifies ineffective regulatory elements and tests alternative measures, using "
         "plant-level tariffs and compliance costs for selected use cases.",
         "<b>Scenario development.</b> Policy-driven scenarios of HTHP deployment to 2050, potentially supported "
         "by machine-learning surrogates of the models presented here, would link these results to "
         "decarbonisation targets."], numbered=True)
P("These directions build on established thermo-economic assessment practice (e.g. Rodríguez et al., 2016) and "
  "on the technology roadmaps of IEA HPT Annex 58 (Zühlsdorf et al., 2024).")

H2("Data and code availability")
P("All code, processed data and figures are available in the HeatPolicy-EU repository "
  "(https://github.com/Kaleb-kass/HeatPolicy-EU; access on request while private). Raw data are publicly "
  "available from Eurostat (2026a, 2026b) and Zenodo (Gjorgievski et al., 2025). The model can be reproduced by "
  "running the scripts listed in the repository README.")
H2("Declaration of generative AI use")
P("During the preparation of this work, the author used an AI assistant (Claude, Anthropic) to support code "
  "development, data processing and drafting. The author reviewed and edited all content and takes full "
  "responsibility for the methodology, results and text.")
H2("Conflict of interest")
P("The author declares no conflict of interest.")

# ============================================================= references ==
H1("References")
REFS = [
    "Arpagaus, C., Bless, F., Uhlmann, M., Schiffmann, J., Bertsch, S.S. (2018). High temperature heat pumps: "
    "Market overview, state of the art, research status, refrigerants, and application potentials. <i>Energy</i>, "
    "152, 985–1010. https://doi.org/10.1016/j.energy.2018.03.166",
    "Bell, I.H., Wronski, J., Quoilin, S., Lemort, V. (2014). Pure and pseudo-pure fluid thermophysical property "
    "evaluation and the open-source thermophysical property library CoolProp. <i>Industrial &amp; Engineering "
    "Chemistry Research</i>, 53(6), 2498–2508. https://doi.org/10.1021/ie4033999",
    "Council of the European Union (2003). Council Directive 2003/96/EC of 27 October 2003 restructuring the "
    "Community framework for the taxation of energy products and electricity. <i>Official Journal of the European "
    "Union</i>, L 283, 31.10.2003.",
    "EHPA – European Heat Pump Association (2025a). <i>Industrial heat pumps to decarbonise Europe's industry – "
    "Position paper</i>. Brussels, March 2025. https://ehpa.org/wp-content/uploads/2025/03/"
    "20250304-EHPA-Industrial-Heat-pumps-position-paper81.pdf",
    "EHPA – European Heat Pump Association (2025b). Electricity versus gas prices: what's the picture for "
    "industry? News article, 6 February 2025. https://www.ehpa.org/news-and-resources/news/"
    "electricity-versus-gas-prices-whats-the-picture-for-industry/",
    "EHPA – European Heat Pump Association (2026). Electrification Action Plan has heat pumps at its heart. Press "
    "release, 17 July 2026. https://ehpa.org/news-and-resources/press-releases/"
    "electrification-action-plan-has-heat-pumps-at-its-heart/",
    "European Commission, Joint Research Centre (2024). <i>JRC-IDEES-2021: the Integrated Database of the "
    "European Energy System – data update and technical documentation</i>. https://joint-research-centre.ec."
    "europa.eu/scientific-tools-and-databases-0/potencia-policy-oriented-tool-energy-and-climate-change-impact-"
    "assessment/jrc-idees_en",
    "Eurostat (2026a). Electricity and gas price components for non-household consumers – annual data "
    "(nrg_pc_205_c, nrg_pc_203_c) and bi-annual prices (nrg_pc_205, nrg_pc_203). Data updated October 2026, "
    "accessed 29 November 2026. https://ec.europa.eu/eurostat/databrowser/",
    "Eurostat (2026b). Complete energy balances (nrg_bal_c). Data updated August 2026, accessed 29 November 2026. "
    "https://ec.europa.eu/eurostat/databrowser/",
    "Gjorgievski, V.Z., Cundeva, S., Markovska, N., Duić, N. (2025). <i>IndustryHeat-EU: Harmonized dataset of "
    "industrial final and useful energy demand by temperature level for EU27 and Member States</i> (v1.0.0). "
    "Zenodo. https://doi.org/10.5281/zenodo.17414346",
    "Jovet, Y., Lefèvre, F., Laurent, A., Clausse, M. (2022). Combined energetic, economic and climate change "
    "assessment of heat pumps for industrial waste heat recovery. <i>Applied Energy</i>, 313, 118854. "
    "https://doi.org/10.1016/j.apenergy.2022.118854",
    "Madeddu, S., Ueckerdt, F., Pehl, M., Peterseim, J., Lord, M., Kumar, K.A., Krüger, C., Luderer, G. (2020). "
    "The CO<sub>2</sub> reduction potential for the European industry via direct electrification of heat supply "
    "(power-to-heat). <i>Environmental Research Letters</i>, 15(12), 124004. "
    "https://doi.org/10.1088/1748-9326/abbd02",
    "Marina, A., Spoelstra, S., Zondag, H.A., Wemmers, A.K. (2021). An estimation of the European industrial heat "
    "pump market potential. <i>Renewable and Sustainable Energy Reviews</i>, 139, 110545. "
    "https://doi.org/10.1016/j.rser.2020.110545",
    "Markussen, W.B., Rosenow, J., et al. (2025). Techno-economic analysis of technologies for decarbonising low- "
    "and medium-temperature industrial heat. <i>Cell Reports Sustainability</i>.",
    "Rehfeldt, M., Fleiter, T., Toro, F. (2018). A bottom-up estimation of the heating and cooling demand in "
    "European industry. <i>Energy Efficiency</i>. https://doi.org/10.1007/s12053-017-9571-y",
    "Rodríguez, J.M., Sánchez, D., Martínez, G.S., Ikken, B. (2016). Techno-economic assessment of thermal energy "
    "storage solutions for a 1 MWe CSP-ORC power plant. <i>Solar Energy</i>, 140, 206–218.",
    "Simon, R., Guardia Calsina, P. (2025). Can low-temperature heat in factories be electrified competitively? "
    "IEA Commentary, 9 December 2025, International Energy Agency, Paris. https://www.iea.org/commentaries/"
    "can-low-temperature-heat-in-factories-be-electrified-competitively",
    "Zühlsdorf, B., Amato, V., Poulsen, J.L., Andersen, M.P., Arpagaus, C., Schlosser, F., Dusek, S. (2024). "
    "<i>IEA HPT Annex 58: High-Temperature Heat Pumps – Final Report</i> (HPT-AN58-1). IEA Technology "
    "Collaboration Programme on Heat Pumping Technologies. https://heatpumpingtechnologies.org/publications/"
    "annex-58-high-temperature-heat-pumps-final-report/",
]
for r in REFS:
    story.append(Paragraph(r, ref))


# =============================================================== layout ====
def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("TNR", 8.5)
    canvas.setFillColor(colors.grey)
    if doc.page > 1:
        canvas.drawString(2.3 * cm, A4[1] - 1.4 * cm, "HeatPolicy-EU — White Paper")
        canvas.drawRightString(A4[0] - 2.3 * cm, A4[1] - 1.4 * cm, "K. Kassa Lafebo, November 2026")
        canvas.setStrokeColor(colors.lightgrey)
        canvas.line(2.3 * cm, A4[1] - 1.55 * cm, A4[0] - 2.3 * cm, A4[1] - 1.55 * cm)
    canvas.drawCentredString(A4[0] / 2, 1.2 * cm, str(doc.page))
    canvas.restoreState()


doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=2.3 * cm, rightMargin=2.3 * cm, topMargin=2.1 * cm,
                      bottomMargin=2.0 * cm, title="HeatPolicy-EU White Paper", author="Kaleb Kassa Lafebo",
                      subject="Industrial heat pumps, levelised cost of heat and EU energy policy")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])
doc.build(story)
print("written:", OUT)

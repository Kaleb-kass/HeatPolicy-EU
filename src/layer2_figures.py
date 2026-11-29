"""HeatPolicy-EU — Layer 2 figures."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm

ROOT = Path(__file__).resolve().parents[1]
OUT, FIG = ROOT / "outputs", ROOT / "figures"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.bbox": "tight"})
COMP_COLORS = {"capital": "#7f7f7f", "energy": "#1f77b4", "network": "#ff7f0e",
               "taxes": "#d62728", "carbon": "#2ca02c"}
COMP_LABELS = {"capital": "Capital & O&M", "energy": "Energy & supply", "network": "Network charges",
               "taxes": "Taxes, levies & charges", "carbon": "EU ETS carbon cost"}

# ---- Fig 4: decomposition of the LCoH gap, use case B ---------------------
d = pd.read_csv(OUT / "layer2_gap_decomposition_B.csv", index_col=0).sort_values("gap")
fig, ax = plt.subplots(figsize=(7.2, 6.2))
y = np.arange(len(d))
pos = np.zeros(len(d)); neg = np.zeros(len(d))
for c in COMP_COLORS:
    v = d[c].values
    left = np.where(v >= 0, pos, neg)
    ax.barh(y, v, left=left, color=COMP_COLORS[c], height=0.7, label=COMP_LABELS[c])
    pos += np.where(v >= 0, v, 0); neg += np.where(v < 0, v, 0)
ax.scatter(d.gap, y, color="k", zorder=5, s=18, label="Net gap (HTHP − gas boiler)")
ax.axvline(0, color="k", lw=0.8)
ax.set_yticks(y, d.country)
ax.set_xlim(-110, 60)
ax.set_xlabel("Contribution to LCoH gap, HTHP − gas boiler [EUR/MWh_th]\n← HTHP cheaper  |  gas boiler cheaper →")
ax.set_title("Which part of the energy bill decides competitiveness?\n"
             "Use case B: 60 → 150 °C drying steam, COP 2.5, 2025 prices", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.45, -0.13), ncol=3)
fig.savefig(FIG / "fig4_gap_decomposition_B.png")

# ---- Fig 5: actual vs break-even electricity-to-gas price ratio -----------
pol = pd.read_csv(OUT / "layer2_policy_results.csv")
b = pol[(pol.policy == "Baseline 2025")]
fig, ax = plt.subplots(figsize=(7.2, 5.6))
bb = b[b.use_case == "B"].sort_values("ratio_actual")
y = np.arange(len(bb))
ax.scatter(bb.ratio_actual, y, color="k", s=22, zorder=5, label="Actual 2025 ratio (Eurostat)")
for uc, col in (("A", "#2ca02c"), ("B", "#1f77b4"), ("C", "#d62728")):
    r = b[b.use_case == uc].set_index("geo").loc[bb.geo, "ratio_breakeven"]
    ax.scatter(r.values, y, marker="|", s=120, color=col,
               label=f"Break-even ratio, use case {uc} "
                     f"({ {'A': '50→120', 'B': '60→150', 'C': '70→180'}[uc]} °C)")
ax.axvline(2.0, ls="--", color="0.4", lw=1)
ax.text(2.02, len(bb) - 0.6, "EAP 2030 target\nfor industry: 2.0", fontsize=7.5, color="0.3", va="top")
ax.set_yticks(y, bb.country)
ax.set_xlabel("Electricity-to-gas price ratio [–]  (all-in, excl. VAT)")
ax.set_title("HTHP is cheaper where the dot lies left of the break-even mark", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=2)
fig.savefig(FIG / "fig5_price_ratio_vs_breakeven.png")

# ---- Fig 6: policy cases heat map (use case B) ----------------------------
p = pol[pol.use_case == "B"].pivot(index="country", columns="policy", values="gap")
order = list(dict.fromkeys(pol.policy))
p = p[order].sort_values("Baseline 2025")
fig, ax = plt.subplots(figsize=(7.4, 6.6))
lim = 40
im = ax.imshow(p.values.clip(-lim, lim), cmap="RdBu_r", norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
for i in range(p.shape[0]):
    for j in range(p.shape[1]):
        ax.text(j, i, f"{p.values[i, j]:.0f}", ha="center", va="center", fontsize=6.5,
                color="white" if abs(p.values[i, j]) > 25 else "black")
short = {"Baseline 2025": "Baseline\n2025", "Electricity taxes at EU minimum": "El. taxes at\nEU minimum",
         "CO2 price 130 EUR/t": "CO₂ price\n130 EUR/t", "40 % CAPEX subsidy": "40 % CAPEX\nsubsidy",
         "Price ratio capped at 2.0 (EAP)": "Ratio capped\nat 2.0 (EAP)",
         "Combined: min. el. tax + CO2 130": "Min. el. tax\n+ CO₂ 130"}
n_ok = (p < 0).sum()
ax.set_xticks(range(len(order)),
              [f"{short[o]}\n{n_ok[o]}/{len(p)} HTHP\ncheaper" for o in order], fontsize=7)
ax.xaxis.tick_top()
ax.set_yticks(range(len(p)), p.index)
fig.colorbar(im, ax=ax, label="LCoH gap, HTHP − gas boiler [EUR/MWh_th]", shrink=0.6)
ax.set_title("Policy cases, use case B (60 → 150 °C steam)", loc="left", fontsize=10, y=1.14)
for s in ax.spines.values():
    s.set_visible(False)
fig.savefig(FIG / "fig6_policy_heatmap_B.png")

# ---- Fig 7: tornado, Spain, use case B ------------------------------------
t = pd.read_csv(OUT / "layer2_tornado_ES_B.csv").sort_values("swing")
labels = {"co2_price": "CO₂ price 60–150 EUR/t", "cop_factor": "COP −15 % / +5 %",
          "flh": "Full-load hours 4000–8000 h", "capex_hp_100": "HTHP CAPEX ±40 %",
          "eta_boiler": "Boiler efficiency 0.80–0.92", "discount": "Discount rate 5–12 %",
          "price ratio capped at 2.0": "Policy: price ratio capped at 2.0",
          "electricity taxes at EU minimum": "Policy: electricity taxes at EU minimum"}
base = t.base_gap.iloc[0]
fig, ax = plt.subplots(figsize=(6.6, 3.6))
for i, r in enumerate(t.itertuples()):
    lo, hi = sorted([r.gap_at_low, r.gap_at_high])
    col = "#9467bd" if r.parameter.startswith(("price", "electricity")) else "#1f77b4"
    ax.barh(i, hi - lo, left=lo, color=col, height=0.6)
ax.margins(x=0.06)
ax.axvline(base, color="k", lw=1)
ax.axvline(0, color="0.5", lw=0.8, ls=":")
ax.set_yticks(range(len(t)), [labels[p] for p in t.parameter])
ax.set_xlabel("LCoH gap, HTHP − gas boiler [EUR/MWh_th]")
ax.set_title(f"Spain, use case B: baseline gap {base:.1f} EUR/MWh_th", loc="left", fontsize=10)
fig.savefig(FIG / "fig7_tornado_ES_B.png")
print("Layer 2 figures written.")

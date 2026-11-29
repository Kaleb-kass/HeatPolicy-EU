"""HeatPolicy-EU — Layer 1 figures (for README, technical note and written assignment)."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from layer1_hthp import BENCHMARK_120C

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.bbox": "tight"})
COLORS = {"R1233zd(E)": "#1f77b4", "R1234ze(Z)": "#9467bd", "R600 (butane)": "#2ca02c",
          "R601 (pentane)": "#ff7f0e", "R245fa": "#7f7f7f", "HTHP + MVR (steam)": "#d62728"}

df = pd.read_csv(OUT / "layer1_cop_grid.csv")
ok = df[df.feasible]
best = pd.read_csv(OUT / "layer1_best_cop_map.csv")

# ---- Fig 1: COP vs sink temperature at T_source = 60 °C ------------------
fig, ax = plt.subplots(figsize=(6.4, 4))
sub = ok[ok.T_source == 60]
for ref, g in sub.groupby("refrigerant"):
    ls = "--" if ref == "R245fa" else "-"
    ax.plot(g.T_sink, g.COP, ls, marker="o", ms=3, lw=1.6, color=COLORS[ref], label=ref)
Tk = np.arange(100, 201, 5)
carnot = (Tk + 273.15) / (Tk - 60)
ax.fill_between(Tk, 0.4 * carnot, 0.6 * carnot, color="0.85", zorder=0,
                label="40–60 % of Carnot COP")
ax.set_xlabel("Heat sink supply temperature [°C]")
ax.set_ylabel("COP (heating) [–]")
ax.set_title("HTHP performance, waste-heat source at 60 °C", loc="left", fontsize=11)
ax.set_ylim(1, 5)
ax.legend(frameon=False, fontsize=8, ncol=2)
fig.savefig(FIG / "fig1_cop_vs_sink_T60.png")

# ---- Fig 2: COP vs temperature lift, all feasible points + benchmark -----
fig, ax = plt.subplots(figsize=(6.4, 4))
for ref, g in ok.groupby("refrigerant"):
    ax.scatter(g.lift, g.COP, s=8, alpha=0.6, color=COLORS[ref], label=ref)
for i, (lift, lo, hi) in enumerate(BENCHMARK_120C):
    ax.errorbar(lift, (lo + hi) / 2, yerr=(hi - lo) / 2, fmt="D", color="k", ms=6, capsize=5,
                label="Reported experimental range, 120 °C sink (Arpagaus et al., 2018)" if i == 0 else None)
m = ok[(ok.T_sink == 120) & (ok.refrigerant != "HTHP + MVR (steam)")]
ax.scatter(m.lift, m.COP, s=40, facecolors="none", edgecolors="k", lw=0.8,
           label="Model, single-stage, 120 °C sink")
ax.set_xlabel("Temperature lift  T_sink − T_source [K]")
ax.set_ylabel("COP (heating) [–]")
ax.set_title("Model vs. reported HTHP performance", loc="left", fontsize=11)
ax.set_ylim(1, 7)
ax.legend(frameon=False, fontsize=8)
fig.savefig(FIG / "fig2_cop_vs_lift_benchmark.png")

# ---- Fig 3: best low-GWP COP map ----------------------------------------
piv = best.pivot(index="T_source", columns="T_sink", values="COP")
fig, ax = plt.subplots(figsize=(7.2, 3.6))
im = ax.imshow(piv.values, origin="lower", aspect="auto", cmap="viridis",
               extent=[piv.columns.min() - 2.5, piv.columns.max() + 2.5,
                       piv.index.min() - 2.5, piv.index.max() + 2.5])
cs = ax.contour(piv.columns, piv.index, piv.values, levels=[2, 2.5, 3, 4, 5],
                colors="white", linewidths=0.8)
ax.clabel(cs, fmt="COP %.1f", fontsize=7)
single = best[best.refrigerant != "HTHP + MVR (steam)"]
ax.scatter(single.T_sink, single.T_source, marker="s", s=10, c="white", label="single-stage best")
ax.set_xlabel("Heat sink supply temperature [°C]")
ax.set_ylabel("Waste-heat source [°C]")
ax.set_title("Best low-GWP COP (single-stage or HTHP + MVR)", loc="left", fontsize=11)
fig.colorbar(im, ax=ax, label="COP [–]")
ax.legend(frameon=False, fontsize=8, loc="upper right", labelcolor="white")
fig.savefig(FIG / "fig3_best_cop_map.png")

print("figures written to", FIG)

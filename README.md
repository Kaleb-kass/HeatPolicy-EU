# HeatPolicy-EU

**An open dashboard linking industrial heat demand, levelised cost of heat and policy instruments to high-temperature heat pump deployment in the EU.**

*Prototype, public data, Nov 2026. Kaleb Kassa Lafebo (MSc Energy Engineering, University of Padova).*

| Layer | Content | Status |
|---|---|---|
| 1. Engineering | HTHP cycle model: COP(T_source, T_sink, refrigerant) | ✅ done |
| 2. Techno-economics & policy | LCoH of HTHP vs gas boiler per EU country; price split into energy, network, taxes/levies, ETS; policy cases | ✅ done |
| 3. Dashboard | Streamlit app: heat provision, temperature split, LCoH & policy explorer | ✅ done |

## Layer 1 — HTHP performance model

**Method.** The model is a single-stage subcritical vapour-compression cycle with an internal heat exchanger (IHX), using real-fluid properties from CoolProp. Above the single-stage limit it switches to a **steam-generating route**: a closed-cycle HTHP raises low-pressure steam, and mechanical vapour recompression (MVR) lifts it to the sink temperature. The intermediate steam temperature is chosen to maximise COP.

**Grid.** Waste-heat source 40–80 °C × heat sink 100–200 °C, in 5 K steps. Six working fluids are evaluated: R1233zd(E), R1234ze(Z), R600, R601, R245fa (high-GWP reference) and R718 (water).

**Assumptions** (all in `CycleAssumptions`):

| Parameter | Value |
|---|---|
| Compressor isentropic efficiency | 0.70 (MVR stage 0.70) |
| Motor and drive efficiency | 0.95 |
| T_source − T_evap / T_cond − T_sink | 10 K / 5 K |
| Evaporator superheat / condenser subcooling | 5 K / 5 K |
| IHX | adds the superheat needed to avoid wet compression of dry fluids (+2 K margin) |
| Limits | T_cond ≤ T_crit − 10 K; discharge ≤ 250 °C; single-stage pressure ratio ≤ 15; MVR 2.5 per stage |

**Key results** (`outputs/layer1_best_cop_map.csv`, best low-GWP option):

| Source → sink | Best COP | Route |
|---|---|---|
| 60 → 100 °C | 4.1 | R601, single stage |
| 60 → 140 °C | 2.6 | HTHP + MVR |
| 60 → 200 °C | 2.0 | HTHP + MVR (3 MVR stages) |
| 80 → 160 °C | 2.9 | HTHP + MVR |

- Single-stage cycles with low-GWP fluids are limited to about 135–165 °C by the critical temperature and the pressure ratio.
- Above that, steam generation + MVR is needed. This is consistent with the industrial practice described in IEA HPT Annex 58.
- Second-law efficiency is 0.33–0.47 for single-stage cycles and 0.43–0.60 for HTHP + MVR.

**Validation** (`figures/fig2_cop_vs_lift_benchmark.png`):

- **70 K lift, 120 °C sink:** the model gives COP 2.2–2.6; Arpagaus et al. (2018) report 2.2–2.8 experimentally.
- **30 K lift:** the model is 15–20 % below the reported 5.7–6.5. This is a conservative bias from the fixed approach temperatures.

**Limitations.**

- Steady-state design point only; no part load and no transcritical or Brayton cycles.
- The HTHP + MVR route uses ideal water-injection desuperheating and neglects steam-network losses, so its COP is an upper estimate.
- GWP values are indicative.

## Layer 2 — Levelised cost of heat and policy model

**Method.** The model computes the LCoH of an HTHP (COP from Layer 1) and of a natural-gas steam boiler for 24 EU Member States. It uses Eurostat 2025 **price components** for a mid-size industrial site: electricity band ID (2–20 GWh/yr, `nrg_pc_205_c`) and gas band I4 (28–278 GWh/yr, `nrg_pc_203_c`).

**LCoH components.** LCoH = capital & O&M + energy & supply + network + taxes/levies + EU ETS carbon cost. The components are additive, so the cost gap HTHP − boiler is **attributed to each regulated part of the energy bill**.

**Data check.** Energy + network + (taxes − VAT) reproduces Eurostat's bi-annual price "excluding VAT and recoverable taxes" to within ±3.5 % in all 24 countries.

**Use cases** (illustrative):

| | Sector | Source → sink | COP (Layer 1) |
|---|---|---|---|
| A | Food & beverage, pasteurisation / process water | 50 → 120 °C | 2.64 |
| B | Pulp & paper, low-pressure drying steam | 60 → 150 °C | 2.50 |
| C | Chemicals, medium-pressure steam | 70 → 180 °C | 2.38 |

**Economic assumptions** (`Econ`; illustrative, varied in the Monte Carlo):

| Parameter | Base value |
|---|---|
| Full-load hours | 6000 h |
| Real discount rate | 8 % |
| Lifetime | HTHP 20 yr, boiler 25 yr |
| HTHP CAPEX | 600 €/kW_th + 5 €/kW per K above 100 °C (±40 %) |
| Boiler CAPEX | 150 €/kW_th |
| Fixed O&M | 2 %/yr of CAPEX |
| Boiler efficiency | 0.85 (GCV basis) |
| Gas emission factor | 0.182 t CO₂/MWh_GCV |
| EUA price | 75 €/t |

**Policy cases.**
1. Electricity taxes reduced to the Energy Taxation Directive minimum for business use (0.5 €/MWh).
2. CO₂ price 130 €/t.
3. 40 % CAPEX subsidy.
4. Electricity-to-gas ratio capped at 2.0 (Electrification Action Plan 2030 target for industry).
5. Combination of 1 + 2.

**Key findings** (2025 prices; prototype):

- **The break-even electricity-to-gas price ratio is about 3.4 (A), 3.0 (B) and 2.7 (C).** Actual 2025 ratios range from 0.9 (Sweden, Finland) to 4.6 (Ireland).
- **The HTHP is already cheaper than gas in 17, 11 and 7 of 24 countries** for use cases A, B and C respectively.
- **The cause of the gap differs by country.** Among the 13 countries where gas wins in use case B:
  - In **8 countries, the largest disadvantage is electricity network charges** (e.g. Germany +15.9, Hungary +14.9 €/MWh_th).
  - In 3 countries it is taxes and levies (e.g. Italy +15.8, Poland +23.8).
  - In 2 countries it is the energy component itself (Ireland, Greece).
  - So tax reform alone, the main lever in current EU policy, does not close the gap where network tariffs dominate.
- **Policy reach** (use case B): electricity taxes at the EU minimum make the HTHP cheaper in 17/24 countries, CO₂ at 130 €/t in 18/24, a 40 % CAPEX subsidy in 16/24, and a ratio cap of 2.0 in 24/24.
- **Uncertainty** (Monte Carlo, 3000 draws):
  - The probability that the HTHP is cheaper is ≥ 0.93 in the Nordic and Baltic countries (except Lithuania, 0.83), 0.72 in Spain, 0.18 in Germany and ≤ 0.02 in Italy, Greece and Ireland.
  - For Spain, the CO₂ price and the 2.0 ratio cap have the largest effect (tornado chart).

**Limitations.**
- Band-average prices do not capture plant-specific exemptions, refunds, grid-connection costs or capacity-based tariffs.
- National carbon taxes on gas (e.g. Sweden, Finland) appear in "taxes" and may overlap with the ETS cost for ETS installations.
- CAPEX values are generic assumptions, not vendor quotes.
- No waste-heat availability constraint and no hybrid or storage operation.

## Layer 3 — Dashboard (`app.py`, Streamlit)

| Tab | Content | Data |
|---|---|---|
| ① Heat provision | Industrial final energy by sub-sector and fuel; EU map of gas, fossil and electricity shares | Eurostat `nrg_bal_c`, 2024 |
| ② Temperature & HTHP potential | Heat by temperature band and sub-sector; HTHP-addressable heat ≤ 200 °C, with adjustable assumptions for boiler steam and the 100–400 °C band | IndustryHeat-EU v1.0.0 (Gjorgievski et al., 2025, CC BY 4.0; from JRC-IDEES 2021) |
| ③ LCoH & policy explorer | Choose source/sink temperature (COP from Layer 1), economics and policy levers (ETS price, CAPEX subsidy, electricity tax at EU minimum, price-ratio cap); live gap decomposition for 24 countries; Monte Carlo results | Eurostat 2025 price components + Layers 1–2 |

**Results shown on the dashboard.**

- EU27 industry used 2,506 TWh of final energy in 2024, 48 % of it fossil.
- With default assumptions, the HTHP-addressable heat below 200 °C is about 750 TWh/yr, consistent with EHPA's 722 TWh.
- The installed industrial heat-pump stock is about 7 TWh (EHPA, 2022).

**Known gap:** no public dataset reports the heat already supplied by heat pumps per sector and country. Mapping installed HTHPs is the planned task of the HeatMinds DC15 secondment.

**Deploy:** push the repository to GitHub, then create a new app on share.streamlit.io with entry point `app.py`. The processed data in `data/processed/` and `outputs/` is committed, so the app needs no API calls at start-up.

## Run

```bash
pip install -r requirements.txt
cd src
python layer1_hthp.py      # writes outputs/layer1_cop_grid.csv, outputs/layer1_best_cop_map.csv
python layer1_figures.py   # writes figures/fig1-3
python data_eurostat.py    # downloads/caches Eurostat price components -> data/processed
python layer2_lcoh.py      # LCoH, gap decomposition, policy cases, Monte Carlo, tornado -> outputs/
python layer2_figures.py   # writes figures/fig4-7
python layer3_data.py      # energy balance + IndustryHeat-EU -> data/processed
cd .. && streamlit run app.py
```

For Layer 2, `cop_lookup(best, T_source, T_sink)` returns the interpolated best COP.

## Key references

- Arpagaus, C., Bless, F., Uhlmann, M., Schiffmann, J., Bertsch, S.S. (2018). High temperature heat pumps: Market overview, state of the art, research status, refrigerants, and application potentials. *Energy*, 152, 985–1010.
- Zühlsdorf, B., et al. (2024). *IEA HPT Annex 58: High-Temperature Heat Pumps — Final Report.*
- Bell, I.H., Wronski, J., Quoilin, S., Lemort, V. (2014). Pure and pseudo-pure fluid thermophysical property evaluation and the open-source thermophysical property library CoolProp. *Ind. Eng. Chem. Res.*, 53(6), 2498–2508.


## Licence

Code and text: MIT (see `LICENSE`). Third-party data in `data/` remain under the terms of their providers.

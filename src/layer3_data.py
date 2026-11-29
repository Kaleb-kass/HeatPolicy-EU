"""
HeatPolicy-EU — Layer 3 data preparation for the dashboard.

1. Industrial final energy use by fuel and sub-sector (Eurostat nrg_bal_c, latest year).
2. Industrial heat by temperature band and sub-sector (IndustryHeat-EU v1.0.0, Zenodo,
   CC BY 4.0, derived from JRC-IDEES 2021): Gjorgievski, Cundeva, Markovska, Duić (2025),
   doi:10.5281/zenodo.17414346.
"""
from pathlib import Path
import pandas as pd

from data_eurostat import fetch, jsonstat_to_df, EU27, COUNTRY_NAMES, PROC

ROOT = Path(__file__).resolve().parents[1]
IHEU = ROOT / "data" / "raw" / "industryheat_eu" / "industry_heat_eu" / "industry_final_energy_consumption"

FUELS = {"G3000": "Natural gas", "O4000XBIO": "Oil products", "C0000X0350-0370": "Coal & solid fossil",
         "E7000": "Electricity", "H8000": "Derived heat", "RA000": "Renewables & biofuels",
         "W6100_6220": "Non-renewable waste", "TOTAL": "Total"}
SECTORS = {"FC_IND_E": "Industry (total)", "FC_IND_IS_E": "Iron & steel", "FC_IND_CPC_E": "Chemicals",
           "FC_IND_NFM_E": "Non-ferrous metals", "FC_IND_NMM_E": "Non-metallic minerals",
           "FC_IND_TE_E": "Transport equipment", "FC_IND_MAC_E": "Machinery",
           "FC_IND_MQ_E": "Mining & quarrying", "FC_IND_FBT_E": "Food, beverages & tobacco",
           "FC_IND_PPP_E": "Paper, pulp & printing", "FC_IND_WP_E": "Wood & wood products",
           "FC_IND_CON_E": "Construction", "FC_IND_TL_E": "Textiles & leather",
           "FC_IND_NSP_E": "Not elsewhere specified"}
BANDS = {"Non-electric process heat (<100 C)": "Process heat < 100 °C",
         "Steam (non-electric boilers)": "Steam (boilers)",
         "Non-electric process heat (100-400 C)": "Process heat 100–400 °C",
         "Non-electric process heat (400-1000 C)": "Process heat 400–1000 °C",
         "Non-electric process heat (>1000 C)": "Process heat > 1000 °C",
         "Electricity Thermal": "Electric heat",
         "Electricity Other": "Electricity (non-thermal)"}


def energy_balance(year: str | None = None) -> pd.DataFrame:
    params = {"unit": "GWH", "geo": EU27 + ["EU27_2020"], "nrg_bal": list(SECTORS),
              "siec": list(FUELS)}
    params |= {"time": year} if year else {"lastTimePeriod": 1}
    df = jsonstat_to_df(fetch("nrg_bal_c", params))
    df["fuel"] = df.siec.map(FUELS)
    df["sector"] = df.nrg_bal.map(SECTORS)
    df["country"] = df.geo.map(COUNTRY_NAMES).fillna("EU27")
    df["TWh"] = df.value / 1000
    return df[["geo", "country", "time", "sector", "fuel", "TWh"]]


def heat_by_temperature() -> pd.DataFrame:
    rows = []
    for f in sorted(IHEU.glob("industry_final_energy_consumption_*.csv")):
        geo = f.stem.rsplit("_", 1)[-1]
        d = pd.read_csv(f).melt(id_vars="energy_demand_type", var_name="sector", value_name="TWh")
        d["sector"] = d.sector.str.replace(" (TWh)", "", regex=False)
        d["band"] = d.energy_demand_type.map(BANDS)
        d["geo"] = geo
        d["country"] = COUNTRY_NAMES.get(geo, "EU27" if geo == "EU27" else geo)
        rows.append(d[["geo", "country", "sector", "band", "TWh"]])
    return pd.concat(rows, ignore_index=True)


if __name__ == "__main__":
    bal = energy_balance()
    bal.to_csv(PROC / "industry_energy_balance.csv", index=False)
    print("Energy balance year:", bal.time.unique())
    eu = bal[(bal.geo == "EU27_2020") & (bal.sector == "Industry (total)")].set_index("fuel").TWh
    print(eu.round(0).to_string())

    t = heat_by_temperature()
    t.to_csv(PROC / "industry_heat_by_temperature.csv", index=False)
    e = t[t.geo == "EU27"].groupby("band").TWh.sum()
    print("\nIndustryHeat-EU, EU27 final energy by band (TWh):")
    print(e.round(0).to_string(), "\nTotal:", round(e.sum()))

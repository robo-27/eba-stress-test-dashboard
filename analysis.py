"""Data loading and analysis helpers for the EBA 2025 stress-test dashboard (no Streamlit code here,
so everything in this file can be tested on its own)."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

DATA = Path(__file__).parent / "data"

# (metric label, basis label) -> column prefix
PREFIX = {("CET1 ratio", "Transitional"): "cet1_trans", ("CET1 ratio", "Fully loaded"): "cet1_fl",
          ("Leverage ratio", "Transitional"): "lev_trans", ("Leverage ratio", "Fully loaded"): "lev_fl"}
STEPS = ["End-2024 (CRR3)", "End-2025", "End-2026", "End-2027"]

MACRO_VARS = {
    "Real GDP, cumulative change 2024-27 (%)": "gdp_cum_pct",
    "Real GDP, deviation from baseline in 2027 (%)": "gdp_dev_2027_pct",
    "Unemployment, cumulative rise (pp)": "unemp_cum_pp",
    "Residential property prices, cumulative (%)": "rre_cum_pct",
    "Commercial property prices, cumulative (%)": "cre_cum_pct",
}

# EU-aggregate CET1 bridge, adverse scenario, 2024 -> 2027 (% of REA).
# Source: EBA "2025 EU-wide stress test - Results" presentation, 1 August 2025 (slide 'High earnings help offset losses').
BRIDGE = [("Net interest income", 10.47), ("Net fees & commissions", 4.62), ("Other P&L", 0.03),
          ("Administrative expenses", -10.02), ("Credit risk", -4.37), ("Market risk", -1.08), ("OCI", 0.02),
          ("Operational risk", -0.61), ("Distributions", -0.64), ("REA increase", -1.16), ("Other items", -0.95)]
BRIDGE_START, BRIDGE_END = 15.76, 12.06
EU_AGG = {"cet1_start": 15.76, "cet1_end": 12.06, "depletion_bps": 370, "losses_eur_bn": 547, "credit_losses_eur_bn": 394}


def load() -> pd.DataFrame:
    banks = pd.read_csv(DATA / "banks.csv")
    macro = pd.read_csv(DATA / "country_macro.csv")
    df = banks.merge(macro, on="country", how="left")
    df["group"] = np.where(df.foreign_sub, "Foreign-owned subsidiary", "Other banks")
    return df


def path(row: pd.Series, prefix: str):
    """Adverse path (start, 2025, 2026, 2027) and baseline 2027 for one bank."""
    adv = [row[f"{prefix}_crr3_2024"], row[f"{prefix}_adverse_2025"], row[f"{prefix}_adverse_2026"], row[f"{prefix}_adverse_2027"]]
    return adv, row[f"{prefix}_baseline_2027"]


def corr(x, y):
    """Pearson r, p-value and OLS line (slope, intercept) for two series."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    r, p = stats.pearsonr(x, y)
    slope, intercept = np.polyfit(x, y, 1)
    return dict(r=r, p=p, slope=slope, intercept=intercept, n=len(x))


def country_table(df: pd.DataFrame, delta_col: str, exclude_foreign: bool) -> pd.DataFrame:
    d = df[~df.foreign_sub] if exclude_foreign else df
    t = d.groupby(["country", "country_name"]).agg(banks=("bank", "count"), avg_depletion_bps=(delta_col, "mean")).reset_index()
    return t.sort_values("avg_depletion_bps")


def headroom(df: pd.DataFrame, prefix: str, hurdle_pct: float) -> pd.DataFrame:
    d = df[["bank_short", "country", "group", f"{prefix}_adverse_2027", f"{prefix}_crr3_2024"]].copy()
    d.columns = ["bank", "country", "group", "end_2027", "start_2024"]
    d["headroom_bps"] = (d.end_2027 - hurdle_pct) * 100
    return d.sort_values("end_2027")


def key_findings(df: pd.DataFrame) -> list[str]:
    """Plain-language findings, all computed from the data (nothing hard-coded)."""
    out = []
    d = df.sort_values("cet1_trans_delta_bps")
    worst, best = d.iloc[0], d.iloc[-1]
    n_pos = int((df.cet1_trans_delta_bps > 0).sum())
    out.append(f"**Wide dispersion.** CET1 depletion ranges from {worst.cet1_trans_delta_bps:,.0f} bps ({worst.bank_short}) to "
               f"{best.cet1_trans_delta_bps:+,.0f} bps ({best.bank_short}); the median bank loses {abs(df.cet1_trans_delta_bps.median()):,.0f} bps "
               f"and {n_pos} banks end the exercise with a *higher* ratio than they started.")
    c_all = corr(df.cet1_trans_crr3_2024, df.cet1_trans_delta_bps)
    c_ex = corr(df[~df.foreign_sub].cet1_trans_crr3_2024, df[~df.foreign_sub].cet1_trans_delta_bps)
    out.append(f"**A high starting ratio is not protection.** Across all {c_all['n']} banks the starting CET1 ratio and the depletion are "
               f"negatively correlated (r = {c_all['r']:.2f}): better-capitalised banks lose *more* basis points. The link is much weaker without "
               f"foreign-owned subsidiaries (r = {c_ex['r']:.2f}, n = {c_ex['n']}).")
    fs, ot = df[df.foreign_sub], df[~df.foreign_sub]
    out.append(f"**Investment-bank subsidiaries are hit hardest.** The {len(fs)} foreign-owned subsidiaries lose {abs(fs.cet1_trans_delta_bps.mean()):,.0f} bps on average "
               f"versus {abs(ot.cet1_trans_delta_bps.mean()):,.0f} bps for the other {len(ot)} banks, a pattern that fits their trading-heavy business models (my interpretation, not tested here; the grouping is an analyst classification, see Methodology).")
    g = df.sort_values("trans_fl_gap_start_bps", ascending=False).head(3)
    names = ", ".join(f"{r.bank_short} (+{r.trans_fl_gap_start_bps:,.0f} bps)" for r in g.itertuples())
    low = df.sort_values("cet1_fl_adverse_2027").iloc[0]
    out.append(f"**Transitional rules flatter some banks.** At the start, the transitional CET1 ratio exceeds the fully loaded ratio by the most at {names}. "
               f"On a fully loaded basis the lowest end-2027 CET1 ratio is {low.cet1_fl_adverse_2027:.1f}% ({low.bank_short}).")
    lev = df[df.lev_trans_adverse_2027 < 3].sort_values("lev_trans_adverse_2027")
    if len(lev):
        out.append(f"**Leverage ratio is the tighter constraint for some.** {len(lev)} bank(s) end below 3% on the transitional leverage ratio: "
                   + ", ".join(f"{r.bank_short} ({r.lev_trans_adverse_2027:.1f}%)" for r in lev.itertuples()) +
                   ". (The stress test is not pass/fail; 3% is the Basel/CRR minimum, shown for reference only.)")
    return out

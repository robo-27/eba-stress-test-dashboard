"""EBA 2025 EU-wide stress test explorer (Streamlit)."""
import inspect

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import analysis as an

st.set_page_config(page_title="EU Bank Stress Test Explorer", page_icon="🏦", layout="wide")

NAVY, AMBER, RED, GREEN, GREY = "#1f3a5f", "#e0a526", "#c0392b", "#2e8b57", "#8a94a3"
COLORS = {"Other banks": NAVY, "Foreign-owned subsidiary": AMBER}


@st.cache_data
def get_data() -> pd.DataFrame:
    return an.load()


df = get_data()

st.sidebar.title("🏦 EU Bank Stress Test")
st.sidebar.caption("EBA 2025 EU-wide stress test · 64 banks · adverse scenario to end-2027")
page = st.sidebar.radio("Section", ["Overview", "Bank explorer", "Countries & macro shocks", "Stress lab", "Methodology & limits"])
st.sidebar.markdown("---")
st.sidebar.caption("Data: EBA (1 Aug 2025) and ESRB/ECB scenario. Independent student project, not an EBA product.")


_PC_PARAMS = inspect.signature(st.plotly_chart).parameters


def show(fig):
    """Full-width chart that works on both old and new Streamlit versions."""
    if "width" in _PC_PARAMS:
        st.plotly_chart(fig, width="stretch")
    else:
        st.plotly_chart(fig, use_container_width=True)


def style(fig, height=420):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=10, t=50, b=10),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
    return fig


# ------------------------------------------------------------------ Overview
if page == "Overview":
    st.title("How resilient are Europe's banks to a severe recession?")
    st.markdown("The 2025 EU-wide stress test applies one hypothetical shock (EU real GDP **-6.3%**, unemployment **+5.8 pp**, equities **-50%**, "
                "commercial property **-29.5%**) to **64 banks in 17 countries**. This dashboard lets you explore the bank-level results.")
    a = an.EU_AGG
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Banks / countries", f"{len(df)} / {df.country.nunique()}")
    c2.metric("EU aggregate CET1 ratio", f"{a['cet1_start']:.1f}% → {a['cet1_end']:.1f}%", f"-{a['depletion_bps']} bps", delta_color="off")
    c3.metric("3-year credit + market + op. losses", f"€{a['losses_eur_bn']} bn")
    c4.metric("Median bank depletion", f"{abs(df.cet1_trans_delta_bps.median()):,.0f} bps")
    st.caption("EU aggregate figures are the EBA's own published totals (weighted by risk exposure); the median is computed here from the bank-level data.")

    st.subheader("What the data shows")
    for f in an.key_findings(df):
        st.markdown(f"- {f}")

    left, right = st.columns(2)
    with left:
        basis = st.radio("CET1 basis", ["Transitional", "Fully loaded"], horizontal=True, key="ov_basis")
        pre = an.PREFIX[("CET1 ratio", basis)]
        fig = px.histogram(df, x=f"{pre}_delta_bps", nbins=25, color="group", color_discrete_map=COLORS,
                           labels={f"{pre}_delta_bps": "CET1 depletion, end-2024 to end-2027 (bps)", "group": ""})
        fig.update_layout(barmode="stack", yaxis_title="Number of banks", title="Distribution of CET1 depletion across banks")
        show(style(fig))
    with right:
        names = [n for n, _ in an.BRIDGE]
        vals = [v for _, v in an.BRIDGE]
        wf = go.Figure(go.Waterfall(
            x=["CET1 end-2024"] + names + ["CET1 end-2027"], y=[an.BRIDGE_START] + vals + [an.BRIDGE_END],
            measure=["absolute"] + ["relative"] * len(vals) + ["total"],
            increasing=dict(marker=dict(color=GREEN)), decreasing=dict(marker=dict(color=RED)), totals=dict(marker=dict(color=NAVY)),
            connector=dict(line=dict(color=GREY, width=1)), text=[f"{an.BRIDGE_START:.2f}"] + [f"{v:+.2f}" for v in vals] + [f"{an.BRIDGE_END:.2f}"],
            textposition="outside"))
        wf.update_layout(title="EU aggregate CET1 bridge, adverse scenario (% of REA)", yaxis_title="% of risk exposure amount",
                         xaxis_tickangle=-40, showlegend=False)
        show(style(wf))
        st.caption("Source: EBA results presentation, 1 Aug 2025. Earnings (NII + fees) absorb most of the credit losses; sums may differ by 0.01 due to rounding.")

    st.subheader("Bank ranking")
    ranking_basis = st.radio("Rank by CET1 depletion on a", ["Transitional", "Fully loaded"], horizontal=True, key="rk_basis")
    pre = an.PREFIX[("CET1 ratio", ranking_basis)]
    r = df.sort_values(f"{pre}_delta_bps", ascending=False)
    fig = px.bar(r, x=f"{pre}_delta_bps", y="bank_short", orientation="h", color="group", color_discrete_map=COLORS,
                 hover_data={"country": True, f"{pre}_crr3_2024": ":.1f", f"{pre}_adverse_2027": ":.1f"},
                 labels={f"{pre}_delta_bps": "CET1 depletion (bps)", "bank_short": "", "group": ""})
    fig.update_yaxes(autorange="reversed")
    show(style(fig, height=1250))

# ------------------------------------------------------------------ Bank explorer
elif page == "Bank explorer":
    st.title("Bank explorer")
    st.markdown("Pick up to six banks and compare how their capital evolves under the adverse scenario.")
    all_banks = sorted(df.bank_short.tolist())
    default = [b for b in ["BNP Paribas", "Société Générale", "Groupe Crédit Agricole"] if b in all_banks]
    c1, c2, c3 = st.columns([3, 1, 1])
    chosen = c1.multiselect("Banks", all_banks, default=default, max_selections=6)
    metric = c2.radio("Metric", ["CET1 ratio", "Leverage ratio"])
    basis = c3.radio("Basis", ["Transitional", "Fully loaded"])
    pre = an.PREFIX[(metric, basis)]
    if not chosen:
        st.info("Select at least one bank.")
    else:
        fig = go.Figure()
        palette = px.colors.qualitative.Set2
        for i, name in enumerate(chosen):
            row = df[df.bank_short == name].iloc[0]
            adv, base = an.path(row, pre)
            col = palette[i % len(palette)]
            fig.add_trace(go.Scatter(x=an.STEPS, y=adv, mode="lines+markers", name=name, line=dict(color=col, width=3)))
            fig.add_trace(go.Scatter(x=[an.STEPS[-1]], y=[base], mode="markers", name=f"{name} (baseline 2027)",
                                     marker=dict(symbol="diamond", size=12, color=col, line=dict(color="black", width=1)), showlegend=False,
                                     hovertemplate=f"{name} baseline 2027: %{{y:.1f}}%<extra></extra>"))
        fig.update_layout(title=f"{metric} ({basis.lower()}) under the adverse scenario; diamonds = baseline scenario 2027",
                          yaxis_title=f"{metric} (%)")
        show(style(fig, 450))
        t = df[df.bank_short.isin(chosen)][["bank_short", "country", f"{pre}_crr3_2024", f"{pre}_baseline_2027", f"{pre}_adverse_2025",
                                            f"{pre}_adverse_2026", f"{pre}_adverse_2027", f"{pre}_delta_bps", f"{pre}_peak_to_trough_bps"]]
        t.columns = ["Bank", "Country", "Start 2024 (%)", "Baseline 2027 (%)", "Adverse 2025 (%)", "Adverse 2026 (%)", "Adverse 2027 (%)",
                     "Depletion (bps)", "Peak-to-trough (bps)"]
        st.dataframe(t.set_index("Bank"))
        st.caption("Depletion = end-2027 adverse ratio minus end-2024 CRR3-restated ratio. Peak-to-trough = largest fall over the 3 years versus the start.")
    st.download_button("Download the full bank-level dataset (CSV)", df.to_csv(index=False).encode("utf-8"), "eba_2025_stress_test_banks.csv", "text/csv")

# ------------------------------------------------------------------ Countries & macro
elif page == "Countries & macro shocks":
    st.title("Do harsher national shocks mean bigger bank losses?")
    st.markdown("Each bank is matched to the adverse-scenario shock of its **home country**. This is a simple descriptive check, not a causal model "
                "(see the caveats below the chart).")
    c1, c2, c3 = st.columns([3, 1, 2])
    var_label = c1.selectbox("Macro shock", list(an.MACRO_VARS.keys()), index=1)
    basis = c2.radio("CET1 basis", ["Transitional", "Fully loaded"], key="c_basis")
    excl = c3.checkbox("Exclude foreign-owned subsidiaries", value=True,
                       help="These are EU units of non-EU groups whose results depend on trading books, not on the host country economy.")
    xcol, ycol = an.MACRO_VARS[var_label], f"{an.PREFIX[('CET1 ratio', basis)]}_delta_bps"
    d = df[~df.foreign_sub] if excl else df
    res = an.corr(d[xcol], d[ycol])
    fig = px.scatter(d, x=xcol, y=ycol, color="group", color_discrete_map=COLORS, hover_name="bank_short",
                     hover_data={"country_name": True, "group": False},
                     labels={xcol: var_label, ycol: "CET1 depletion (bps)", "group": ""})
    xs = np.linspace(d[xcol].min(), d[xcol].max(), 20)
    fig.add_trace(go.Scatter(x=xs, y=res["slope"] * xs + res["intercept"], mode="lines", name="OLS line", line=dict(color=GREY, dash="dash")))
    fig.update_traces(marker=dict(size=10), selector=dict(mode="markers"))
    show(style(fig, 460))
    st.markdown(f"**Pearson r = {res['r']:.2f}**, p = {res['p']:.3f}, n = {res['n']} banks.")
    st.caption("Caveats: (1) banks in the same country share one shock value, so the observations are not independent and the p-value is optimistic; "
               "(2) large banks operate in many countries, so the home-country shock is only a proxy; (3) a correlation is not a cause.")

    st.subheader("Average depletion by country")
    ct = an.country_table(df, ycol, excl)
    fig = px.bar(ct, x="avg_depletion_bps", y="country_name", orientation="h", text=ct.banks.map(lambda n: f"{n} bank" + ("s" if n > 1 else "")),
                 labels={"avg_depletion_bps": "Average CET1 depletion (bps)", "country_name": ""}, color_discrete_sequence=[NAVY])
    fig.update_yaxes(autorange="reversed")
    show(style(fig, 520))
    st.caption("Simple (unweighted) average of the banks in each country sample. Countries with one or two banks should be read with care.")

# ------------------------------------------------------------------ Stress lab
elif page == "Stress lab":
    st.title("Stress lab")
    st.markdown("The stress test has **no pass/fail mark**. Here you can set your own hurdle and see who would fall below it, "
                "and how much the transitional CRR3 rules flatter the picture.")
    tab1, tab2 = st.tabs(["Set your own hurdle", "Transitional vs fully loaded"])
    with tab1:
        c1, c2 = st.columns([2, 1])
        hurdle = c1.slider("CET1 hurdle at end-2027 (%)", 6.0, 16.0, 10.0, 0.5)
        basis = c2.radio("Basis", ["Transitional", "Fully loaded"], horizontal=True, key="h_basis")
        pre = an.PREFIX[("CET1 ratio", basis)]
        h = an.headroom(df, pre, hurdle)
        below = h[h.headroom_bps < 0]
        m1, m2, m3 = st.columns(3)
        m1.metric("Banks below hurdle", f"{len(below)} of {len(h)}")
        m2.metric("Lowest end-2027 ratio", f"{h.end_2027.min():.1f}%", h.iloc[0].bank, delta_color="off")
        m3.metric("Median headroom", f"{h.headroom_bps.median():,.0f} bps")
        view = st.radio("Show", ["Lowest 20", "All 64"], horizontal=True)
        hh = h.head(20) if view == "Lowest 20" else h
        fig = px.bar(hh, x="end_2027", y="bank", orientation="h", color="group", color_discrete_map=COLORS,
                     labels={"end_2027": f"CET1 ratio end-2027, adverse ({basis.lower()}) (%)", "bank": "", "group": ""},
                     hover_data={"country": True, "start_2024": ":.1f"})
        fig.add_vline(x=hurdle, line_dash="dash", line_color=RED, annotation_text=f"hurdle {hurdle:.1f}%", annotation_position="top")
        fig.update_yaxes(autorange="reversed")
        show(style(fig, 520 if view == "Lowest 20" else 1250))
        st.caption("A hurdle here is illustrative. Actual capital requirements differ by bank (Pillar 1, Pillar 2 and buffers) and are not part of the published stress-test tables.")
    with tab2:
        fig = px.scatter(df, x="cet1_fl_crr3_2024", y="cet1_trans_crr3_2024", color="group", color_discrete_map=COLORS, hover_name="bank_short",
                         labels={"cet1_fl_crr3_2024": "CET1 fully loaded, end-2024 (%)", "cet1_trans_crr3_2024": "CET1 transitional, end-2024 (%)", "group": ""})
        lo, hi = float(df.cet1_fl_crr3_2024.min()), float(df.cet1_trans_crr3_2024.max())
        fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="no difference", line=dict(color=GREY, dash="dash")))
        fig.update_traces(marker=dict(size=10), selector=dict(mode="markers"))
        fig.update_layout(title="Banks above the dashed line benefit from CRR3 transitional relief")
        show(style(fig, 480))
        g = df.sort_values("trans_fl_gap_start_bps", ascending=False).head(10)[["bank_short", "country", "cet1_trans_crr3_2024", "cet1_fl_crr3_2024", "trans_fl_gap_start_bps", "cet1_trans_adverse_2027", "cet1_fl_adverse_2027"]]
        g.columns = ["Bank", "Country", "Transitional 2024 (%)", "Fully loaded 2024 (%)", "Gap (bps)", "Transitional 2027 adv. (%)", "Fully loaded 2027 adv. (%)"]
        st.markdown("**Ten largest transitional-relief gaps at the start**")
        st.dataframe(g.set_index("Bank"))
        st.caption("Fully loaded = CRR3 applied in full (2033 rules); transitional = with the phase-in arrangements. Banks have until 2033 to adjust.")

# ------------------------------------------------------------------ Methodology
else:
    st.title("Methodology & limits")
    st.markdown("""
### Data sources
- **EBA, 2025 EU-wide stress test – Results (1 Aug 2025)**, Annex I, Tables A1–A4: CET1 and leverage ratios for each of the 64 banks, transitional and fully loaded.
  Extracted from the PDF with `scripts/build_data.py` and checked: 64 banks in every table, and the published "delta" matches the recomputed end-2027 minus end-2024 ratio (within rounding).
- **ESRB / ECB macro-financial scenario (Jan 2025)**: adverse-scenario shocks by country (GDP, unemployment, house prices, commercial property prices).
- **EBA results presentation**: the EU-aggregate CET1 bridge and headline totals (entered manually in `analysis.py`).

### Definitions
- **CET1 ratio**: Common Equity Tier 1 capital / risk exposure amount. **Leverage ratio**: Tier 1 capital / total leverage exposure.
- **Depletion**: end-2027 adverse ratio minus end-2024 ratio restated under CRR3 (in basis points; 100 bps = 1 percentage point).
- **Transitional vs fully loaded**: transitional applies the phase-in arrangements of the new EU rules (CRR3); fully loaded applies the 2033 rules.

### Limits you should know about
1. **Static balance sheet, no management actions.** Banks cannot react (cut dividends, shrink, raise capital), so results show vulnerability, not a forecast.
2. **The scenario is hypothetical** and not a prediction; the stress test is not pass/fail and does not set capital requirements.
3. **Country matching is a proxy.** Large banks operate across many countries; I use the home country shock.
4. **Not independent observations.** Banks in one country share the same macro value, so the p-values on the "Countries" page are optimistic.
5. **"Foreign-owned subsidiary" is my own classification**, not an EBA field: EU units of non-EU groups (Citi, Goldman Sachs, J.P. Morgan, Morgan Stanley, Bank of America x2, Barclays Ireland, HSBC Continental Europe). Check `FOREIGN_SUB` in `scripts/build_data.py`.
6. Only CET1 and leverage ratios are used here; credit, market and operational loss detail by bank sits in the full EBA database and is a natural extension.
""")

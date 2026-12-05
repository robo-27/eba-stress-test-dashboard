# EU Bank Stress Test Explorer

Interactive dashboard on the **EBA 2025 EU-wide stress test**: how 64 European banks (17 countries) fare when a severe, hypothetical recession hits (EU real GDP -6.3%, unemployment +5.8 pp, equities -50%, commercial property -29.5%).

**Live app:** https://eu-bank-stress-test.streamlit.app
**Data:** EBA 2025 EU-wide stress test results (1 Aug 2025) and the ESRB/ECB adverse macro-financial scenario.

## What you can do in the app
| Section | Purpose |
|---|---|
| Overview | EU headline numbers, key findings computed from the data, depletion distribution, EU-wide CET1 bridge, full bank ranking |
| Bank explorer | Compare up to six banks: CET1 or leverage path under the adverse scenario vs the baseline, transitional or fully loaded |
| Countries & macro shocks | Does a harsher national shock (GDP, unemployment, house prices, commercial property) go with bigger bank depletion? |
| Stress lab | Set your own CET1 hurdle and see who falls below it; see how much CRR3 transitional rules flatter the starting position |
| Methodology & limits | Sources, definitions, caveats |

## What the data shows
- **Wide dispersion:** CET1 depletion runs from -1,263 bps (BofA Securities Europe) to +106 bps (Bank Pekao); the median bank loses 296 bps; 4 banks end higher than they started.
- **A high starting ratio is not protection:** across all 64 banks, starting CET1 and depletion correlate at r = -0.47 (better-capitalised banks lose more bps). Without the nine foreign-owned subsidiaries the link weakens to r = -0.24 (n = 55).
- **Foreign-owned (mostly investment-bank) subsidiaries lose the most:** 727 bps on average vs 312 bps for the other 55 banks. This fits their trading-heavy business models, though I did not test that explanation.
- **Transitional rules flatter some banks:** at the start, the transitional CET1 ratio exceeds the fully loaded one by 590 bps (Banca Transilvania), 570 bps (BayernLB), 530 bps (NORD/LB). On a fully loaded basis the lowest end-2027 CET1 ratio is 5.5% (LBBW).
- **Leverage can bind before CET1:** LBBW is the only bank ending below 3% on the transitional leverage ratio (2.2%).

These are descriptive results on 64 data points, not causal claims.

## Project structure
```
app.py                  Streamlit interface
analysis.py             data loading + analysis (no UI code, easy to test)
scripts/build_data.py   rebuilds the CSVs from the original EBA PDF and ESRB workbook, with built-in checks
data/banks.csv          64 banks x CET1 / leverage ratios (transitional and fully loaded)
data/country_macro.csv  adverse-scenario shocks by country
```

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Rebuild the data (optional): `pip install -r requirements-build.txt`, put the two source files in `data/raw/`, run `python scripts/build_data.py`.

## Data quality checks
`build_data.py` asserts that every table has 64 banks, no missing values, and that the published "delta" equals end-2027 minus end-2024 recomputed from the ratios (tolerance 15 bps for rounding).

## Limitations
- Static balance sheet, no management actions: results show vulnerability, not a forecast. The stress test is not pass/fail and sets no capital requirement.
- Banks are matched to their **home-country** shock, a proxy for internationally active groups. Banks in one country share the same macro value, so correlation p-values are optimistic.
- "Foreign-owned subsidiary" is my own classification (see `FOREIGN_SUB` in `scripts/build_data.py`), not an EBA field.
- Only capital and leverage ratios are used. Credit/market/operational loss detail per bank is in the full EBA database and is a natural extension.

## Credits
Data: European Banking Authority; ESRB/ECB. Independent project, not affiliated with the EBA. Developed with AI assistance (Claude); methodology and results reviewed by the author.

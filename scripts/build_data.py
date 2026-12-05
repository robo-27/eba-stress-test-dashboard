"""Rebuild data/banks.csv and data/country_macro.csv from the official EBA / ESRB files.

Usage (from the project root):
    python scripts/build_data.py \
        --results-pdf "data/raw/2025_EU-wide_stress_test_-_Results.pdf" \
        --macro-xlsx  "data/raw/2025_EU-wide_stress_test_-_Macro_financial_scenario.xlsx"

Sources
  * EBA, "2025 EU-wide stress test - Results", Annex I (Tables A1-A4): bank-by-bank CET1 and leverage ratios.
  * ESRB/ECB, "Macro-financial scenario for the 2025 EU-wide banking sector stress test" (adverse scenario by country).
"""
import argparse, re
from pathlib import Path
import pandas as pd
import pdfplumber
from openpyxl import load_workbook

# Annex I tables: (metric prefix, 0-based first page, 0-based end page exclusive) in the Results PDF
TABLES = {"A1": ("cet1_trans", 56, 60), "A2": ("cet1_fl", 60, 64),
          "A3": ("lev_trans", 64, 68), "A4": ("lev_fl", 68, 72)}
COLS = ["actual_2024", "crr3_2024", "baseline_2027", "adverse_2025", "adverse_2026",
        "adverse_2027", "delta_bps", "peak_to_trough_bps"]
PCT = re.compile(r"^-?\d+(\.\d+)?%$")
INT = re.compile(r"^-?\d+$")

SHORT = {
    "Citigroup Global Markets Europe AG": "Citigroup Global Markets Europe",
    "COMMERZBANK Aktiengesellschaft": "Commerzbank",
    "DZ Bank AG Deutsche Zentral- Genossenschaftsbank": "DZ Bank",
    "Landesbank Hessen-Thüringen Girozentrale": "Helaba",
    "Norddeutsche Landesbank - Girozentrale-": "NORD/LB",
    "Bank of America Europe Designated Activity Company": "Bank of America Europe DAC",
    "ICCREA Banca S.p.A. – Istituto Centrale del Credito Cooperativo": "ICCREA Banca",
    "BANCA MONTE DEI PASCHI DI SIENA S.p.A.": "Monte dei Paschi",
    "Confédération Nationale du Crédit Mutuel": "Crédit Mutuel",
    "Powszechna Kasa Oszczednosci Bank Polski S.A.": "PKO Bank Polski",
    "Bank Polska Kasa Opieki S.A.": "Bank Pekao",
    "Länsförsäkringar Bank AB (publ)": "Länsförsäkringar Bank",
    "SBAB Bank AB – group": "SBAB", "Skandinaviska Enskilda Banken — group": "SEB",
    "Svenska Handelsbanken — group": "Handelsbanken", "Swedbank — group": "Swedbank",
    "ALPHA SERVICES & HOLDINGS S.A.": "Alpha Services", "PIRAEUS FINANCIAL HOLDINGS S.A.": "Piraeus",
    "DNB BANK ASA": "DNB", "Landesbank Baden-Württemberg": "LBBW", "Bayerische Landesbank": "BayernLB",
    "Morgan Stanley Europe Holding SE": "Morgan Stanley Europe", "Goldman Sachs Bank Europe SE": "Goldman Sachs Europe",
    "BofA Securities Europe SA": "BofA Securities Europe", "Banco Bilbao Vizcaya Argentaria, S.A.": "BBVA",
    "Banco de Sabadell, S.A.": "Banco Sabadell", "Banco Santander, S.A.": "Santander", "Unicaja Banco, S.A.": "Unicaja",
    "Bankinter, S.A.": "Bankinter", "CaixaBank, S.A.": "CaixaBank", "Raiffeisen Bank International AG": "Raiffeisen (RBI)",
    "Erste Group Bank AG": "Erste Group", "Coöperatieve Rabobank U.A.": "Rabobank", "OP Osuuskunta": "OP Financial Group",
    "Nykredit Realkredit A/S": "Nykredit", "Volkswagen Financial Services AG": "VW Financial Services",
    "Caixa Geral de Depósitos, SA": "Caixa Geral de Depósitos", "Banco Comercial Português, SA": "Millennium BCP",
    "Barclays Bank Ireland PLC": "Barclays Bank Ireland", "J.P. Morgan SE": "J.P. Morgan",
}
# Analyst classification (NOT an EBA field): EU subsidiaries of non-EU banking groups, mostly investment-bank type.
FOREIGN_SUB = {
    "Citigroup Global Markets Europe AG", "Goldman Sachs Bank Europe SE", "J.P. Morgan SE",
    "Morgan Stanley Europe Holding SE", "BofA Securities Europe SA",
    "Bank of America Europe Designated Activity Company", "Citibank Europe plc",
    "Barclays Bank Ireland PLC", "HSBC Continental Europe",
}


def short_name(n: str) -> str:
    if n in SHORT:
        return SHORT[n]
    return re.sub(r"\s+(S\.p\.A\.|S\.A\.|SA|AG|N\.V\.|plc|ASA|A/S|Nyrt\.|NV|Abp)$", "", n).strip()


def extract_annex(pdf_path: Path) -> pd.DataFrame:
    """Read Annex I tables by word position (the PDF tables have no ruling lines)."""
    pdf = pdfplumber.open(str(pdf_path))
    frames = []
    for tname, (metric, a, b) in TABLES.items():
        recs = []
        for pi in range(a, b):
            page = pdf.pages[pi]
            words = page.extract_words()
            header_top = [w["top"] for w in words if w["text"] == "country" and w["x0"] < 100][0]
            cutoff, bottom = header_top + 22, page.height - 60
            nums = [w for w in words if w["x0"] > 265 and cutoff < w["top"] < bottom
                    and (PCT.match(w["text"]) or INT.match(w["text"]))]
            rows = []
            for w in sorted(nums, key=lambda w: (w["top"], w["x0"])):
                if rows and abs(rows[-1][0] - w["top"]) < 3:
                    rows[-1][1].append(w)
                else:
                    rows.append([w["top"], [w]])
            rows = [r for r in rows if len(r[1]) == 8]
            left = [w for w in words if w["x0"] < 265 and cutoff < w["top"] < bottom]
            owner = {r[0]: [] for r in rows}
            for w in left:  # names can wrap over several lines: attach each word to the nearest data row
                owner[min(rows, key=lambda r: abs(r[0] - w["top"]))[0]].append(w)
            for ytop, ws in rows:
                vals = [w["text"] for w in sorted(ws, key=lambda w: w["x0"])]
                mine = sorted(owner[ytop], key=lambda w: (round(w["top"] / 3), w["x0"]))
                cc = [w["text"] for w in mine if w["x0"] < 100 and re.fullmatch(r"[A-Z]{2}", w["text"])]
                cc = cc[0] if cc else None
                name = " ".join(w["text"] for w in mine if not (w["x0"] < 100 and w["text"] == cc))
                rec = {"country": cc, "bank": name}
                for c, v in zip(COLS, vals):
                    rec[f"{metric}_{c}"] = float(v.rstrip("%"))
                recs.append(rec)
        frames.append(pd.DataFrame(recs).set_index(["country", "bank"]))
    return pd.concat(frames, axis=1).reset_index()


def validate(banks: pd.DataFrame) -> None:
    assert len(banks) == 64, f"expected 64 banks, got {len(banks)}"
    assert banks.isna().sum().sum() == 0, "missing values after extraction"
    for m in ("cet1_trans", "cet1_fl", "lev_trans", "lev_fl"):
        # the published 'delta' uses unrounded ratios, so allow a small rounding slack
        calc = (banks[f"{m}_adverse_2027"] - banks[f"{m}_crr3_2024"]) * 100
        assert (calc - banks[f"{m}_delta_bps"]).abs().max() <= 15, f"delta check failed for {m}"


def macro_by_country(xlsx_path: Path) -> pd.DataFrame:
    wb = load_workbook(str(xlsx_path), read_only=True, data_only=True)

    def sheet(name, cum_col, dev_col):
        out = {}
        for r in wb[name].iter_rows(values_only=True):
            if r[2] and isinstance(r[2], str) and len(r[2]) == 2 and isinstance(r[cum_col], (int, float)):
                out[r[2]] = (r[1], r[cum_col], r[dev_col])
        return out

    gdp = sheet("GDP", 10, 12)
    unemp = sheet("Unemployment", 10, 12)
    rre = sheet("RRE prices", 10, 12)
    cre = sheet("CRE prices", 9, 11)  # the CRE sheet has no 'historical' column
    rows = [dict(country=cc, country_name=nm, gdp_cum_pct=cum, gdp_dev_2027_pct=dev,
                 unemp_cum_pp=unemp[cc][1], rre_cum_pct=rre[cc][1], cre_cum_pct=cre[cc][1])
            for cc, (nm, cum, dev) in gdp.items()]
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-pdf", default="data/raw/2025_EU-wide_stress_test_-_Results.pdf")
    ap.add_argument("--macro-xlsx", default="data/raw/2025_EU-wide_stress_test_-_Macro_financial_scenario.xlsx")
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    out = Path(a.out)
    banks = extract_annex(Path(a.results_pdf))
    validate(banks)
    banks["bank_short"] = banks["bank"].map(short_name)
    banks["foreign_sub"] = banks["bank"].isin(FOREIGN_SUB)
    banks["trans_fl_gap_start_bps"] = (banks.cet1_trans_crr3_2024 - banks.cet1_fl_crr3_2024) * 100
    banks["trans_fl_gap_end_bps"] = (banks.cet1_trans_adverse_2027 - banks.cet1_fl_adverse_2027) * 100
    banks.to_csv(out / "banks.csv", index=False)
    macro_by_country(Path(a.macro_xlsx)).to_csv(out / "country_macro.csv", index=False)
    print(f"OK: {len(banks)} banks written to {out / 'banks.csv'}")


if __name__ == "__main__":
    main()

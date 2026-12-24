# Excel Financial Model Auditor (Python CLI)

A lightweight Python CLI (`openpyxl`) that unit-tests Excel (`.xlsx`) accounting and financial workbooks before you email them to a founder, CFO, or external auditor.

## What It Checks Automatically
- Broken error tokens (`#REF!`, `#NAME?`, `#DIV/0!`, `#VALUE!`, `#N/A`, `#NUM!`) across every worksheet.
- Unbalanced parentheses inside nested Excel formulas.
- Excel-365-only `_xlfn.` prefixes that break silently in Excel 2016/2019, LibreOffice Calc, or Google Sheets.
- Per-sheet formula counts so you can spot sheets where live formulas were accidentally overwritten with hardcoded numbers.

## Quick Start

```bash
pip install openpyxl
python audit_excel.py path/to/your-model.xlsx
```

Example output on a 4-workbook CFO financial suite (522 live formulas):

```text
[PASS] 01-Bank-And-Merchant-Reconciliation-Engine.xlsx (54 live formulas across 3 sheets)
[PASS] 02-Dynamic-3-Statement-Financial-Model.xlsx (170 live formulas across 3 sheets)
[PASS] 03-AR-AP-Aging-And-13Week-Cash-Runway.xlsx (149 live formulas across 2 sheets)
[PASS] 04-Corporate-Credit-Risk-Scorecard-IFRS.xlsx (149 live formulas across 3 sheets)
```

## Bonus: Pre-Close SQLite Double-Entry Ledger Auditor (`sql_ledger_audit.py`)
Zero-dependency Python + SQLite script (integer cents, no float drift) that flags four pre-close defects before month-end close:
- Unbalanced journal batches (`SUM(debit_cents) != SUM(credit_cents)`)
- Duplicate vendor bills posted within a configurable day window under different invoice references
- Bank-to-ledger cutoff drift (deposits in transit, unbooked bank fees, late-booked wires)
- Orphan journal lines referencing missing headers

```bash
python sql_ledger_audit.py --demo --period-end 2026-12-31
python -m unittest test_audit_excel.py test_sql_ledger_audit.py
```

---

## Pre-Built, Audited Excel Financial Models & CFO Playbook

### 0. Free Starter ($0+ Pay-What-You-Want): Year-End Bank & Stripe Cutoff Recon Starter
2-tab macro-free Excel cutoff proof (`0.00` variance check) + 10-step year-end close checklist:
- Gumroad ($0+ Free / PWYW): https://buisituan.gumroad.com/l/yearend-bank-stripe-recon-starter
- Ko-fi Instant PayPal ($0+ Free / PWYW): https://ko-fi.com/s/203d3e7783

If you want the complete macro-free Excel workbooks already audited with this CLI (zero circularity, universal Excel/Google Sheets formulas):

### 1. Ultimate CFO & Finance Controller Playbook + 4 Excel Models Bundle ($29)
Includes the 12-page illustrated CFO Practical Playbook (PDF) plus all 4 workbooks (**522 live formulas**):
1. `01-Bank-And-Merchant-Reconciliation-Engine.xlsx` (GL vs. Bank/Stripe/PayPal matching + 0.00 Variance Proof).
2. `02-Dynamic-3-Statement-Financial-Model.xlsx` (Base/Upside/Downside selector, linked P&L, Balance Sheet 0.00 check, Indirect Cash Flow, KPI Dashboard).
3. `03-AR-AP-Aging-And-13Week-Cash-Runway.xlsx` (5-bucket AR/AP aging + rolling 13-week direct cash runway and cushion alerts).
4. `04-Corporate-Credit-Risk-Scorecard-IFRS.xlsx` (6-pillar AA-to-CCC credit rating engine, 12 IFRS ratios, Altman Z''-Score diagnostics + native bar chart).

- Gumroad ($29): https://buisituan.gumroad.com/l/cfo-playbook-excel-bundle
- Ko-fi Instant Download ($29, PayPal): https://ko-fi.com/s/122b0a7bef

### 2. Core SME Accounting & Finance 3-Model Excel Pack ($19)
Includes workbooks #1, #2, and #3 (373 live formulas):
- Gumroad ($19): https://buisituan.gumroad.com/l/sme-accounting-finance-excel-pack
- Ko-fi Instant Download ($19, PayPal): https://ko-fi.com/s/51701392c0

## License
MIT License. Free to use and adapt in your own accounting or finance automation pipeline.

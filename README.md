# Excel Financial Model Auditor (Python CLI)

A zero-bloat Python CLI (`openpyxl`) that unit-tests Excel (`.xlsx`) accounting and financial workbooks before you send them to a founder, CFO, or auditor.

## What It Checks Automatically
- **Broken error tokens:** Detects `#REF!`, `#NAME?`, `#DIV/0!`, `#VALUE!`, `#N/A`, and `#NUM!` across every worksheet.
- **Formula syntax integrity:** Catches unbalanced parentheses in complex nested formulas.
- **Cross-platform compatibility:** Flags Excel-365-only `_xlfn.` prefixes that silently break in Excel 2016/2019, LibreOffice Calc, or Google Sheets.
- **Formula inventory:** Prints a per-sheet breakdown of live formulas so you can quickly spot sheets where formulas were accidentally overwritten.

## Quick Start

```bash
pip install openpyxl
python audit_excel.py path/to/your-model.xlsx
```

Example output on a 3-workbook SME financial suite:

```text
[PASS] 01-Bank-And-Merchant-Reconciliation-Engine.xlsx — 54 live formulas across 3 sheets
       - GL_Cash_Ledger: 22 formulas
       - Bank_Statement: 22 formulas
       - Recon_Summary: 10 formulas
[PASS] 02-Dynamic-3-Statement-Financial-Model.xlsx — 170 live formulas across 3 sheets
       - Assumptions: 13 formulas
       - Financial_Statements: 130 formulas
       - KPI_Dashboard: 27 formulas
[PASS] 03-AR-AP-Aging-And-13Week-Cash-Runway.xlsx — 149 live formulas across 2 sheets
       - AR_AP_Aging: 60 formulas
       - 13Week_Cash_Runway: 89 formulas
```

---

## Need Production-Ready Accounting & Financial Modeling Workbooks?

If you want the complete, pre-built, zero-macro Excel pack audited with this tool (**100% universal formulas, zero circularity, commercial & client-work license included — $19**):

1. **`01-Bank-And-Merchant-Reconciliation-Engine.xlsx`** — Two-way GL vs. Bank/Stripe/PayPal matching + Zero-Variance Proof (`$0.00`).
2. **`02-Dynamic-3-Statement-Financial-Model.xlsx`** — Live Base/Best/Worst scenario selector, integrated P&L / Balance Sheet (`Assets - L&E = $0`) / Indirect Cash Flow, and KPI Dashboard.
3. **`03-AR-AP-Aging-And-13Week-Cash-Runway.xlsx`** — Automated 5-bucket AR/AP aging + rolling 13-week cash flow & minimum cushion alerts.

- **Gumroad:** https://buisituan.gumroad.com/l/sme-accounting-finance-excel-pack
- **Ko-fi (PayPal Instant):** https://ko-fi.com/s/51701392c0

## License
MIT License — free to use and adapt in your accounting or finance automation pipeline.

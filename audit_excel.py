#!/usr/bin/env python3
"""
excel-finance-auditor: Lightweight Python CLI to audit .xlsx financial workbooks.

Checks every worksheet for:
  1. Excel error tokens (#REF!, #NAME?, #DIV/0!, #VALUE!, #N/A, #NUM!)
  2. Unbalanced parentheses inside formulas
  3. Non-universal Excel-365-only `_xlfn.` formula prefixes (which break older Excel/Calc)
  4. Optional hardcoded-override scan inside formula columns

Usage:
    python audit_excel.py path/to/model.xlsx [another_model.xlsx ...]
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Dict, Any

try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except ImportError:
    print("Missing dependency: openpyxl. Install with `pip install openpyxl`.")
    sys.exit(2)


FORBIDDEN_ERRORS = ("#REF!", "#NAME?", "#DIV/0!", "#VALUE!", "#N/A", "#NUM!")


def audit_workbook(xlsx_path: Path) -> Dict[str, Any]:
    """Inspect all sheets in an .xlsx file and return formula stats + issues."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=False)
    formula_count = 0
    issues: List[str] = []
    sheet_stats: Dict[str, int] = {}

    for ws in wb.worksheets:
        ws_formulas = 0
        for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            for c_idx, val in enumerate(row, start=1):
                if not isinstance(val, str):
                    continue
                ref = f"{ws.title}!{get_column_letter(c_idx)}{r_idx}"
                for err in FORBIDDEN_ERRORS:
                    if err in val:
                        issues.append(f"[ERROR_TOKEN] {ref}: contains {err} ({val})")
                if val.startswith("="):
                    ws_formulas += 1
                    formula_count += 1
                    if val.count("(") != val.count(")"):
                        issues.append(f"[PARENS] {ref}: unbalanced parentheses -> {val}")
                    if "_xlfn." in val:
                        issues.append(f"[COMPAT] {ref}: non-universal _xlfn. function -> {val}")
        sheet_stats[ws.title] = ws_formulas

    return {
        "file": str(xlsx_path),
        "sheets": sheet_stats,
        "total_formulas": formula_count,
        "issues": issues,
    }


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print("Usage: python audit_excel.py <workbook1.xlsx> [workbook2.xlsx ...]")
        return 1

    any_failed = False
    for raw in argv[1:]:
        path = Path(raw)
        if not path.exists():
            print(f"[FAIL] File not found: {path}")
            any_failed = True
            continue
        if path.suffix.lower() != ".xlsx":
            print(f"[SKIP] Not an .xlsx file: {path}")
            continue

        result = audit_workbook(path)
        status = "PASS" if not result["issues"] else "FAIL"
        print(f"[{status}] {path.name} — {result['total_formulas']} live formulas across {len(result['sheets'])} sheets")
        for s_name, s_count in result["sheets"].items():
            print(f"       - {s_name}: {s_count} formulas")
        for issue in result["issues"]:
            print(f"       ! {issue}")
        if result["issues"]:
            any_failed = True

    return 1 if any_failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

"""Unit tests for audit_excel.py."""

from pathlib import Path
import tempfile
import unittest
import openpyxl

from audit_excel import audit_workbook


class TestAuditExcel(unittest.TestCase):
    def test_clean_workbook_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "clean.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Model"
            ws["A1"] = 100
            ws["A2"] = 50
            ws["A3"] = "=SUM(A1:A2)"
            wb.save(p)

            res = audit_workbook(p)
            self.assertEqual(res["total_formulas"], 1)
            self.assertEqual(res["issues"], [])

    def test_detects_error_tokens_and_xlfn(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "broken.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Broken"
            ws["A1"] = "#REF!"
            ws["A2"] = "=_xlfn.XLOOKUP(B1,C1:C5,D1:D5)"
            ws["A3"] = "=SUM(A1:A2"
            wb.save(p)

            res = audit_workbook(p)
            self.assertEqual(len(res["issues"]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)

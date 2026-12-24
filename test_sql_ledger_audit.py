import sqlite3
import unittest

import sql_ledger_audit as sla


class TestSqlLedgerAudit(unittest.TestCase):
    def test_clean_ledger_passes_with_zero_findings(self) -> None:
        conn = sqlite3.connect(":memory:")
        sla.init_schema(conn)
        conn.execute(
            "INSERT INTO journal_entries VALUES ('JE-1', '2026-12-20', 'Office rent', 'PropCo', 'INV-1');"
        )
        conn.executemany(
            "INSERT INTO journal_lines (journal_id, account_code, debit_cents, credit_cents) VALUES (?, ?, ?, ?);",
            [("JE-1", "6100", 200000, 0), ("JE-1", "2000", 0, 200000)],
        )
        conn.execute(
            "INSERT INTO bank_statements VALUES ('BS-1', '2026-12-20', 'Rent payment', -200000, 'JE-1');"
        )
        summary = sla.run_audit(conn, period_end="2026-12-31")
        self.assertEqual(summary.total_findings, 0)
        conn.close()

    def test_demo_ledger_catches_all_four_defect_classes(self) -> None:
        conn = sqlite3.connect(":memory:")
        sla.seed_demo_database(conn)
        summary = sla.run_audit(conn, period_end="2026-12-31", dup_window_days=7)

        self.assertEqual(len(summary.unbalanced_journals), 1)
        self.assertEqual(summary.unbalanced_journals[0]["journal_id"], "JE-1004")
        self.assertEqual(summary.unbalanced_journals[0]["variance"], "50.00")

        self.assertEqual(len(summary.duplicate_invoices), 1)
        self.assertEqual(summary.duplicate_invoices[0]["vendor_name"], "CloudHost Ltd")
        self.assertEqual(summary.duplicate_invoices[0]["days_apart"], 2)

        drift_types = {item["drift_type"] for item in summary.cutoff_drift}
        self.assertEqual(
            drift_types,
            {
                "UNBOOKED_BANK_ITEM",
                "IN_TRANSIT_POST_CUTOFF",
                "PRE_CUTOFF_SETTLEMENT_LATE_BOOKING",
            },
        )

        self.assertEqual(len(summary.orphan_lines), 2)
        self.assertEqual(summary.total_findings, 7)
        conn.close()

    def test_duplicate_window_respects_day_threshold(self) -> None:
        conn = sqlite3.connect(":memory:")
        sla.seed_demo_database(conn)
        # JE-1001 (Dec 28) and JE-1002 (Dec 30) are 2 days apart
        narrow = sla.check_duplicate_invoices(conn, window_days=1)
        self.assertEqual(len(narrow), 0)
        wide = sla.check_duplicate_invoices(conn, window_days=2)
        self.assertEqual(len(wide), 1)
        conn.close()

    def test_cli_demo_returns_nonzero_when_defects_exist(self) -> None:
        rc = sla.main(["--demo", "--period-end", "2026-12-31"])
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Zero-dependency SQLite double-entry ledger auditor for pre-close checks.

Checks performed against a SQLite ledger database (integer cents, no float drift):
1. Unbalanced journal batches (SUM(debit_cents) != SUM(credit_cents)).
2. Potential duplicate vendor invoices (same vendor + exact amount within N days).
3. Period-end bank-to-ledger cutoff drift (deposits in transit / unbooked fees).
4. Orphan journal lines referencing missing journal headers.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List


@dataclass
class AuditSummary:
    unbalanced_journals: List[Dict[str, Any]]
    duplicate_invoices: List[Dict[str, Any]]
    cutoff_drift: List[Dict[str, Any]]
    orphan_lines: List[Dict[str, Any]]
    elapsed_ms: float

    @property
    def total_findings(self) -> int:
        return (
            len(self.unbalanced_journals)
            + len(self.duplicate_invoices)
            + len(self.cutoff_drift)
            + len(self.orphan_lines)
        )


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS journal_entries (
    journal_id TEXT PRIMARY KEY,
    entry_date TEXT NOT NULL,
    description TEXT NOT NULL,
    vendor_name TEXT,
    invoice_ref TEXT
);

CREATE TABLE IF NOT EXISTS journal_lines (
    line_id INTEGER PRIMARY KEY AUTOINCREMENT,
    journal_id TEXT NOT NULL,
    account_code TEXT NOT NULL,
    debit_cents INTEGER NOT NULL DEFAULT 0,
    credit_cents INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS bank_statements (
    stmt_id TEXT PRIMARY KEY,
    value_date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    matched_journal_id TEXT
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def check_unbalanced_journals(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    query = """
    SELECT
        jl.journal_id,
        COALESCE(je.entry_date, 'MISSING_HEADER') AS entry_date,
        SUM(jl.debit_cents) AS total_debit_cents,
        SUM(jl.credit_cents) AS total_credit_cents,
        SUM(jl.debit_cents) - SUM(jl.credit_cents) AS variance_cents
    FROM journal_lines jl
    LEFT JOIN journal_entries je ON je.journal_id = jl.journal_id
    GROUP BY jl.journal_id
    HAVING SUM(jl.debit_cents) != SUM(jl.credit_cents)
    ORDER BY jl.journal_id;
    """
    rows = conn.execute(query).fetchall()
    return [
        {
            "journal_id": r[0],
            "entry_date": r[1],
            "total_debit": f"{r[2] / 100:.2f}",
            "total_credit": f"{r[3] / 100:.2f}",
            "variance": f"{r[4] / 100:.2f}",
        }
        for r in rows
    ]


def check_duplicate_invoices(
    conn: sqlite3.Connection, window_days: int = 7
) -> List[Dict[str, Any]]:
    query = """
    WITH bill_totals AS (
        SELECT
            je.journal_id,
            je.entry_date,
            je.vendor_name,
            je.invoice_ref,
            SUM(jl.credit_cents) AS bill_cents
        FROM journal_entries je
        JOIN journal_lines jl ON jl.journal_id = je.journal_id
        WHERE je.vendor_name IS NOT NULL
          AND je.vendor_name != ''
          AND jl.account_code LIKE '2%'
          AND jl.credit_cents > 0
        GROUP BY je.journal_id, je.entry_date, je.vendor_name, je.invoice_ref
    )
    SELECT
        a.vendor_name,
        a.journal_id AS first_journal,
        a.invoice_ref AS first_ref,
        a.entry_date AS first_date,
        b.journal_id AS second_journal,
        b.invoice_ref AS second_ref,
        b.entry_date AS second_date,
        a.bill_cents,
        CAST(ABS(julianday(b.entry_date) - julianday(a.entry_date)) AS INTEGER) AS days_apart
    FROM bill_totals a
    JOIN bill_totals b
      ON a.vendor_name = b.vendor_name
     AND a.bill_cents = b.bill_cents
     AND a.journal_id < b.journal_id
     AND ABS(julianday(b.entry_date) - julianday(a.entry_date)) <= ?
    ORDER BY a.vendor_name, a.entry_date;
    """
    rows = conn.execute(query, (window_days,)).fetchall()
    return [
        {
            "vendor_name": r[0],
            "first_journal": r[1],
            "first_ref": r[2],
            "first_date": r[3],
            "second_journal": r[4],
            "second_ref": r[5],
            "second_date": r[6],
            "amount": f"{r[7] / 100:.2f}",
            "days_apart": r[8],
        }
        for r in rows
    ]


def check_cutoff_drift(
    conn: sqlite3.Connection, period_end: str
) -> List[Dict[str, Any]]:
    """Flag bank settlements crossing period_end vs ledger date or missing ledger match."""
    query = """
    SELECT
        bs.stmt_id,
        bs.value_date AS bank_date,
        bs.description,
        bs.amount_cents,
        bs.matched_journal_id,
        je.entry_date AS ledger_date,
        CASE
            WHEN bs.matched_journal_id IS NULL THEN 'UNBOOKED_BANK_ITEM'
            WHEN je.entry_date IS NULL THEN 'BROKEN_JOURNAL_LINK'
            WHEN je.entry_date <= ? AND bs.value_date > ? THEN 'IN_TRANSIT_POST_CUTOFF'
            WHEN je.entry_date > ? AND bs.value_date <= ? THEN 'PRE_CUTOFF_SETTLEMENT_LATE_BOOKING'
            ELSE 'OK'
        END AS drift_type
    FROM bank_statements bs
    LEFT JOIN journal_entries je ON je.journal_id = bs.matched_journal_id
    WHERE bs.matched_journal_id IS NULL
       OR je.entry_date IS NULL
       OR (je.entry_date <= ? AND bs.value_date > ?)
       OR (je.entry_date > ? AND bs.value_date <= ?)
    ORDER BY bs.value_date, bs.stmt_id;
    """
    params = (period_end,) * 8
    rows = conn.execute(query, params).fetchall()
    return [
        {
            "stmt_id": r[0],
            "bank_date": r[1],
            "description": r[2],
            "amount": f"{r[3] / 100:.2f}",
            "matched_journal_id": r[4],
            "ledger_date": r[5],
            "drift_type": r[6],
        }
        for r in rows
    ]


def check_orphan_lines(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    query = """
    SELECT jl.line_id, jl.journal_id, jl.account_code, jl.debit_cents, jl.credit_cents
    FROM journal_lines jl
    LEFT JOIN journal_entries je ON je.journal_id = jl.journal_id
    WHERE je.journal_id IS NULL
    ORDER BY jl.line_id;
    """
    rows = conn.execute(query).fetchall()
    return [
        {
            "line_id": r[0],
            "journal_id": r[1],
            "account_code": r[2],
            "debit": f"{r[3] / 100:.2f}",
            "credit": f"{r[4] / 100:.2f}",
        }
        for r in rows
    ]


def run_audit(
    conn: sqlite3.Connection, period_end: str, dup_window_days: int = 7
) -> AuditSummary:
    start = time.perf_counter()
    unbalanced = check_unbalanced_journals(conn)
    duplicates = check_duplicate_invoices(conn, window_days=dup_window_days)
    cutoff = check_cutoff_drift(conn, period_end=period_end)
    orphans = check_orphan_lines(conn)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    return AuditSummary(
        unbalanced_journals=unbalanced,
        duplicate_invoices=duplicates,
        cutoff_drift=cutoff,
        orphan_lines=orphans,
        elapsed_ms=elapsed_ms,
    )


def seed_demo_database(conn: sqlite3.Connection) -> None:
    init_schema(conn)
    entries = [
        ("JE-1001", "2026-12-28", "Cloud Hosting Dec", "CloudHost Ltd", "INV-8812"),
        ("JE-1002", "2026-12-30", "Cloud Hosting Dec (re-entered)", "CloudHost Ltd", "INV-8812-A"),
        ("JE-1003", "2026-12-31", "Stripe Dec 31 payout batch", None, None),
        ("JE-1004", "2026-12-31", "Manual accrual typo", None, None),
        ("JE-1005", "2027-01-02", "Late booked customer wire", None, None),
    ]
    conn.executemany(
        "INSERT INTO journal_entries VALUES (?, ?, ?, ?, ?);", entries
    )
    lines = [
        # JE-1001 balanced AP bill ($1,450.00)
        ("JE-1001", "6100", 145000, 0),
        ("JE-1001", "2000", 0, 145000),
        # JE-1002 duplicate AP bill 2 days later ($1,450.00)
        ("JE-1002", "6100", 145000, 0),
        ("JE-1002", "2000", 0, 145000),
        # JE-1003 balanced Stripe payout booked Dec 31, settles Jan 2 ($3,200.00)
        ("JE-1003", "1010", 320000, 0),
        ("JE-1003", "1120", 0, 320000),
        # JE-1004 unbalanced accrual ($500.00 debit vs $450.00 credit)
        ("JE-1004", "6200", 50000, 0),
        ("JE-1004", "2100", 0, 45000),
        # JE-1005 balanced wire booked Jan 2, settled Dec 31 ($1,800.00)
        ("JE-1005", "1010", 180000, 0),
        ("JE-1005", "1200", 0, 180000),
        # Orphan line with no journal_entries header
        ("JE-9999", "6999", 2500, 0),
        ("JE-9999", "1010", 0, 2500),
    ]
    conn.executemany(
        "INSERT INTO journal_lines (journal_id, account_code, debit_cents, credit_cents) VALUES (?, ?, ?, ?);",
        lines,
    )
    bank = [
        ("BS-01", "2026-12-31", "Monthly Bank Maintenance Fee", -3500, None),
        ("BS-02", "2027-01-02", "STRIPE PAYOUT DEC31", 320000, "JE-1003"),
        ("BS-03", "2026-12-31", "INCOMING WIRE ACME", 180000, "JE-1005"),
    ]
    conn.executemany("INSERT INTO bank_statements VALUES (?, ?, ?, ?, ?);", bank)
    conn.commit()


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit a SQLite double-entry ledger for pre-close exceptions."
    )
    parser.add_argument("--db", help="Path to SQLite ledger database")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run against a built-in synthetic SME year-end ledger",
    )
    parser.add_argument(
        "--period-end",
        default="2026-12-31",
        help="Period cutoff date in YYYY-MM-DD format (default: 2026-12-31)",
    )
    parser.add_argument(
        "--dup-window",
        type=int,
        default=7,
        help="Day window for duplicate vendor bill detection (default: 7)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output machine-readable JSON",
    )
    args = parser.parse_args(argv)

    if not args.demo and not args.db:
        parser.error("Provide --db <path> or --demo")

    conn = sqlite3.connect(":memory:" if args.demo else args.db)
    try:
        if args.demo:
            seed_demo_database(conn)
        summary = run_audit(
            conn, period_end=args.period_end, dup_window_days=args.dup_window
        )
    finally:
        conn.close()

    if args.as_json:
        print(json.dumps(asdict(summary), indent=2))
    else:
        print(f"Pre-Close SQL Ledger Audit (cutoff={args.period_end}, {summary.elapsed_ms} ms)")
        print(f"- Unbalanced journals : {len(summary.unbalanced_journals)}")
        print(f"- Duplicate AP bills  : {len(summary.duplicate_invoices)}")
        print(f"- Cutoff drift items  : {len(summary.cutoff_drift)}")
        print(f"- Orphan journal lines: {len(summary.orphan_lines)}")
        if summary.total_findings == 0:
            print("[PASS] Zero pre-close ledger exceptions detected.")
        else:
            print(f"[FAIL] {summary.total_findings} exception(s) require review before close.")

    return 0 if summary.total_findings == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

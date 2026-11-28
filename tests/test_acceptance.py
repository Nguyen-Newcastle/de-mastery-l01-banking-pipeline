"""Acceptance tests; failing before implementation is expected."""
import csv
from pathlib import Path
from src.pipeline import build_daily_report

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "2026-11-01": (820000, 0, 820000, 3, 0),
    "2026-11-02": (745000, 0, 745000, 4, 0),
    "2026-11-03": (285000, 350000, -65000, 3, 2),
    "2026-11-04": (265000, 0, 265000, 3, 0),
}
EXPECTED_REJECTS = {
    ("E006", "DUPLICATE_EVENT_ID"),
    ("E012", "DUPLICATE_BUSINESS_EVENT"),
    ("E013", "UNKNOWN_ACCOUNT"),
    ("E014", "INVALID_AMOUNT"),
    ("E015", "ORPHAN_REVERSAL"),
    ("E016", "INVALID_AMOUNT"),
    ("E023", "INVALID_AMOUNT"),
    ("E024", "INVALID_TIMESTAMP"),
    ("E026", "AMOUNT_MISMATCH"),
    ("E027", "DUPLICATE_EVENT_ID"),
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def run(tmp_path):
    build_daily_report(
        ROOT / "data" / "payment_events.csv",
        ROOT / "data" / "accounts.csv",
        tmp_path,
    )
    daily = tmp_path / "daily_net.csv"
    rejects = tmp_path / "rejects.csv"
    assert daily.exists(), "Missing daily_net.csv"
    assert rejects.exists(), "Missing rejects.csv"
    return daily, rejects


def test_daily_reconciliation(tmp_path):
    daily, _ = run(tmp_path)
    rows = read_csv(daily)
    assert len(rows) == 4
    got = {}
    for row in rows:
        day = row["business_date"]
        assert day not in got
        got[day] = tuple(int(row[c]) for c in [
            "settled_amount_vnd", "reversed_amount_vnd", "net_amount_vnd",
            "settled_txn_count", "reversed_txn_count",
        ])
    assert got == EXPECTED


def test_rejected_events_are_traceable(tmp_path):
    _, rejects = run(tmp_path)
    got = {(r["event_id"], r["reason"]) for r in read_csv(rejects)}
    assert got == EXPECTED_REJECTS


def test_repeated_runs_are_byte_identical(tmp_path):
    daily, rejects = run(tmp_path)
    before = (daily.read_bytes(), rejects.read_bytes())
    daily, rejects = run(tmp_path)
    assert (daily.read_bytes(), rejects.read_bytes()) == before

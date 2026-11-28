"""SQL challenge acceptance test after run_sql.py has produced a file."""
import csv
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "output" / "sql_daily_net.csv"


def test_sql_result_matches_business_rules():
    if not FILE.exists():
        pytest.skip("Run python scripts/run_sql.py after writing your SQL")
    with FILE.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    got = {}
    for row in rows:
        day = str(row["business_date"])[:10]
        got[day] = tuple(int(row[c]) for c in [
            "settled_amount_vnd", "reversed_amount_vnd", "net_amount_vnd",
            "settled_txn_count", "reversed_txn_count",
        ])
    assert got == {
        "2026-11-01": (820000, 0, 820000, 3, 0),
        "2026-11-02": (745000, 0, 745000, 4, 0),
        "2026-11-03": (285000, 350000, -65000, 3, 2),
        "2026-11-04": (265000, 0, 265000, 3, 0),
    }

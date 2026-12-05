"""Regression tests for operational behavior of the L01 payments ETL."""

import csv
from pathlib import Path

import duckdb
import pytest

from src.pipeline import build_daily_report


ROOT = Path(__file__).resolve().parents[1]
EVENT_COLUMNS = [
    "event_id", "transaction_id", "account_id", "event_type",
    "event_ts", "ingested_at", "amount_vnd",
]
DAILY_METRICS = [
    "settled_amount_vnd", "reversed_amount_vnd", "net_amount_vnd",
    "settled_txn_count", "reversed_txn_count",
]


@pytest.fixture
def accounts_path(tmp_path):
    """Tạo dim_accounts nhỏ theo schema và dữ liệu mẫu của L01."""
    path = tmp_path / "accounts.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["account_id", "segment", "opened_at"])
        writer.writerow(["A001", "RETAIL", "2022-01-15"])
        writer.writerow(["A002", "RETAIL", "2023-04-12"])
    return path


def make_test_input(tmp_path, events):
    """Ghi riêng các dòng của ca test vào CSV tạm."""
    path = tmp_path / "test_events.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=EVENT_COLUMNS)
        writer.writeheader()
        writer.writerows(events)
    return path


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_daily_report(output_dir):
    rows = read_csv(output_dir / "daily_net.csv")
    return [
        (row["business_date"], *(int(row[column]) for column in DAILY_METRICS))
        for row in rows
    ]


def run_sql_report(events_path, accounts_path):
    query = (ROOT / "sql" / "assessment.sql").read_text(encoding="utf-8")
    with duckdb.connect(":memory:") as con:
        con.execute(
            "CREATE TABLE raw_payment_events AS "
            "SELECT * FROM read_csv(?, header=true, all_varchar=true)",
            [str(events_path)],
        )
        con.execute(
            "CREATE TABLE dim_accounts AS "
            "SELECT * FROM read_csv(?, header=true, all_varchar=true)",
            [str(accounts_path)],
        )
        rows = con.execute(query).fetchall()

    return [(business_date.isoformat(), *metrics) for business_date, *metrics in rows]


def test_late_settlement_reconciles_prior_orphan_on_rerun(tmp_path, accounts_path):
    """Settlement đến muộn gỡ reject cũ và cập nhật đúng ngày lịch sử."""
    reversal = {
        "event_id": "E911",
        "transaction_id": "T911",
        "account_id": "A001",
        "event_type": "REVERSED",
        "event_ts": "2026-11-03T09:00:00",
        "ingested_at": "2026-11-03T09:01:00",
        "amount_vnd": "100",
    }
    settlement = {
        "event_id": "E912",
        "transaction_id": "T911",
        "account_id": "A001",
        "event_type": "SETTLED",
        "event_ts": "2026-11-01T10:00:00",
        "ingested_at": "2026-11-04T08:00:00",
        "amount_vnd": "100",
    }
    output_dir = tmp_path / "output"
    daily_path = output_dir / "daily_net.csv"
    rejects_path = output_dir / "rejects.csv"

    test_input = make_test_input(tmp_path, [reversal])
    build_daily_report(test_input, accounts_path, output_dir)
    assert read_daily_report(output_dir) == []
    assert read_csv(rejects_path) == [
        {"event_id": "E911", "reason": "ORPHAN_REVERSAL"},
    ]

    test_input = make_test_input(tmp_path, [reversal, settlement])
    build_daily_report(test_input, accounts_path, output_dir)
    daily_rows = read_daily_report(output_dir)
    assert read_csv(rejects_path) == []
    before = (daily_path.read_bytes(), rejects_path.read_bytes())

    build_daily_report(test_input, accounts_path, output_dir)
    assert (daily_path.read_bytes(), rejects_path.read_bytes()) == before

    assert daily_rows == [
        ("2026-11-01", 100, 0, 100, 1, 0),
        ("2026-11-02", 0, 0, 0, 0, 0),
        ("2026-11-03", 0, 100, -100, 0, 1),
    ]
    assert sum(net for _, _, _, net, _, _ in daily_rows) == 0


@pytest.mark.parametrize(
    ("winner", "loser", "reason"),
    [
        pytest.param(
            ("E921", "10:01:00", "10:02:00"),
            ("E921", "10:00:00", "10:03:00"),
            "DUPLICATE_EVENT_ID",
            id="replay-earliest-ingested-at",
        ),
        pytest.param(
            ("E922", "10:00:00", "10:04:00"),
            ("E921", "10:01:00", "10:02:00"),
            "DUPLICATE_BUSINESS_EVENT",
            id="business-earliest-event-ts",
        ),
        pytest.param(
            ("E922", "10:00:00", "10:02:00"),
            ("E921", "10:00:00", "10:03:00"),
            "DUPLICATE_BUSINESS_EVENT",
            id="business-earliest-ingested-at",
        ),
        pytest.param(
            ("E921", "10:00:00", "10:02:00"),
            ("E922", "10:00:00", "10:02:00"),
            "DUPLICATE_BUSINESS_EVENT",
            id="business-lexical-event-id",
        ),
    ],
)
def test_settlement_dedup_selects_winner_by_contract(
    tmp_path, accounts_path, winner, loser, reason
):
    """Hai tầng khử trùng giữ đúng dòng khi thứ tự CSV bị đảo."""
    winner_id, winner_event_time, winner_ingested_time = winner
    loser_id, loser_event_time, loser_ingested_time = loser
    day = "2026-11-02"
    events = [
        {
            "event_id": loser_id,
            "transaction_id": "T921",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": f"{day}T{loser_event_time}",
            "ingested_at": f"{day}T{loser_ingested_time}",
            "amount_vnd": "200",
        },
        {
            "event_id": winner_id,
            "transaction_id": "T921",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": f"{day}T{winner_event_time}",
            "ingested_at": f"{day}T{winner_ingested_time}",
            "amount_vnd": "100",
        },
    ]
    test_input = make_test_input(tmp_path, events)
    output_dir = tmp_path / "output"
    build_daily_report(test_input, accounts_path, output_dir)

    expected_daily = [("2026-11-02", 100, 0, 100, 1, 0)]
    assert read_daily_report(output_dir) == expected_daily
    assert run_sql_report(test_input, accounts_path) == expected_daily
    assert read_csv(output_dir / "rejects.csv") == [
        {"event_id": loser_id, "reason": reason},
    ]


def test_reversal_requires_valid_matching_settlement(tmp_path, accounts_path):
    """Reversal phải khớp một settlement đã qua validation."""
    events = [
        {
            "event_id": "E931",
            "transaction_id": "T931",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-04T10:00:00",
            "ingested_at": "2026-11-04T10:01:00",
            "amount_vnd": "abc",
        },
        {
            "event_id": "E932",
            "transaction_id": "T931",
            "account_id": "A001",
            "event_type": "REVERSED",
            "event_ts": "2026-11-04T10:10:00",
            "ingested_at": "2026-11-04T10:11:00",
            "amount_vnd": "100",
        },
        {
            "event_id": "E933",
            "transaction_id": "T932",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-04T11:00:00",
            "ingested_at": "2026-11-04T11:01:00",
            "amount_vnd": "100",
        },
        {
            "event_id": "E934",
            "transaction_id": "T932",
            "account_id": "A002",
            "event_type": "REVERSED",
            "event_ts": "2026-11-04T11:10:00",
            "ingested_at": "2026-11-04T11:11:00",
            "amount_vnd": "100",
        },
        {
            "event_id": "E935",
            "transaction_id": "T933",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-04T12:10:00",
            "ingested_at": "2026-11-04T12:11:00",
            "amount_vnd": "200",
        },
        {
            "event_id": "E936",
            "transaction_id": "T933",
            "account_id": "A001",
            "event_type": "REVERSED",
            "event_ts": "2026-11-04T12:00:00",
            "ingested_at": "2026-11-04T12:12:00",
            "amount_vnd": "200",
        },
    ]

    test_input = make_test_input(tmp_path, events)
    output_dir = tmp_path / "output"
    build_daily_report(test_input, accounts_path, output_dir)

    assert read_daily_report(output_dir) == [
        ("2026-11-04", 300, 0, 300, 2, 0),
    ]
    assert read_csv(output_dir / "rejects.csv") == [
        {"event_id": "E931", "reason": "INVALID_AMOUNT"},
        {"event_id": "E932", "reason": "ORPHAN_REVERSAL"},
        {"event_id": "E934", "reason": "AMOUNT_MISMATCH"},
        {"event_id": "E936", "reason": "INVALID_REVERSAL_ORDER"},
    ]


@pytest.mark.parametrize(
    "malformed_amount",
    [
        pytest.param("1.5", id="decimal"),
        pytest.param("1e3", id="scientific-notation"),
        pytest.param("1,000", id="thousands-separator"),
        pytest.param("", id="empty"),
        pytest.param("9223372036854775808", id="above-bigint-max"),
    ],
)
def test_malformed_amounts_cannot_enter_totals(
    tmp_path, accounts_path, malformed_amount
):
    """Amount không hợp lệ bị reject và không đóng góp vào báo cáo."""
    events = [
        {
            "event_id": "E941",
            "transaction_id": "T941",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-04T10:00:00",
            "ingested_at": "2026-11-04T10:01:00",
            "amount_vnd": malformed_amount,
        },
        {
            "event_id": "E942",
            "transaction_id": "T942",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-04T11:00:00",
            "ingested_at": "2026-11-04T11:01:00",
            "amount_vnd": "100",
        },
    ]

    test_input = make_test_input(tmp_path, events)
    output_dir = tmp_path / "output"
    build_daily_report(test_input, accounts_path, output_dir)

    expected_daily = [("2026-11-04", 100, 0, 100, 1, 0)]
    assert read_daily_report(output_dir) == expected_daily
    assert run_sql_report(test_input, accounts_path) == expected_daily
    assert read_csv(output_dir / "rejects.csv") == [
        {"event_id": "E941", "reason": "INVALID_AMOUNT"},
    ]

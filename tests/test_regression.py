
import csv
from pathlib import Path

import pytest

from src.pipeline import build_daily_report


ROOT = Path(__file__).resolve().parents[1]


def make_test_input(tmp_path, extra_events):
    """Tạo CSV tạm bằng dữ liệu gốc + các event test."""

    with (ROOT / "data/payment_events.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames
        rows = list(reader)

    test_file = tmp_path / "test_events.csv"

    with test_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows + extra_events)

    return test_file


def read_daily_report(output_dir):
    """Đọc daily_net.csv thành danh sách dictionary."""

    with (output_dir / "daily_net.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        return list(csv.DictReader(f))


def read_rejects(output_dir):
    """Đọc rejects.csv thành danh sách dictionary."""

    with (output_dir / "rejects.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        return list(csv.DictReader(f))


def test_reversal_same_timestamp(tmp_path):
    """SETTLED và REVERSED cùng event_ts vẫn hợp lệ."""

    extra_events = [
        {
            "event_id": "E901",
            "transaction_id": "T901",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-05T10:00:00",
            "ingested_at": "2026-11-05T10:01:00",
            "amount_vnd": "100000",
        },
        {
            "event_id": "E902",
            "transaction_id": "T901",
            "account_id": "A001",
            "event_type": "REVERSED",
            "event_ts": "2026-11-05T10:00:00",
            "ingested_at": "2026-11-05T10:02:00",
            "amount_vnd": "100000",
        },
    ]

    test_input = make_test_input(tmp_path, extra_events)
    output_dir = tmp_path / "output"

    build_daily_report(
        test_input,
        ROOT / "data/accounts.csv",
        output_dir,
    )

    daily_rows = read_daily_report(output_dir)
    nov_5 = next(row for row in daily_rows if row["business_date"] == "2026-11-05")

    assert int(nov_5["settled_amount_vnd"]) == 100000
    assert int(nov_5["reversed_amount_vnd"]) == 100000
    assert int(nov_5["net_amount_vnd"]) == 0
    assert int(nov_5["settled_txn_count"]) == 1
    assert int(nov_5["reversed_txn_count"]) == 1


def test_invalid_duplicate(tmp_path):
    """
    Hai dòng cùng event_id:
    dòng có amount không hợp lệ phải bị reject,
    dòng hợp lệ vẫn phải được giữ và tính vào báo cáo.
    """

    extra_events = [
        {
            "event_id": "E903",
            "transaction_id": "T903",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-06T10:00:00",
            "ingested_at": "2026-11-06T10:01:00",
            "amount_vnd": "abc",
        },
        {
            "event_id": "E903",
            "transaction_id": "T903",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-06T10:00:00",
            "ingested_at": "2026-11-06T10:02:00",
            "amount_vnd": "100000",
        },
    ]

    test_input = make_test_input(tmp_path, extra_events)
    output_dir = tmp_path / "output"

    build_daily_report(
        test_input,
        ROOT / "data/accounts.csv",
        output_dir,
    )

    daily_rows = read_daily_report(output_dir)
    nov_6 = next(row for row in daily_rows if row["business_date"] == "2026-11-06")

    # Dòng hợp lệ phải được giữ lại và tính vào daily report.
    assert int(nov_6["settled_amount_vnd"]) == 100000
    assert int(nov_6["reversed_amount_vnd"]) == 0
    assert int(nov_6["net_amount_vnd"]) == 100000
    assert int(nov_6["settled_txn_count"]) == 1

    # Dòng có amount = "abc" phải bị reject với reason INVALID_AMOUNT.
    rejects = read_rejects(output_dir)

    assert {
        "event_id": "E903",
        "reason": "INVALID_AMOUNT",
    } in rejects

    # Không được reject bản ghi hợp lệ chỉ vì trùng event_id.
    assert {
        "event_id": "E903",
        "reason": "DUPLICATE_EVENT_ID",
    } not in rejects


def test_missing_required_identifier(tmp_path):
    """
    Thiếu transaction_id phải raise ValueError,
    không được âm thầm bỏ qua bản ghi.
    """

    extra_events = [
        {
            "event_id": "E904",
            "transaction_id": "",
            "account_id": "A001",
            "event_type": "SETTLED",
            "event_ts": "2026-11-07T10:00:00",
            "ingested_at": "2026-11-07T10:01:00",
            "amount_vnd": "100000",
        },
    ]

    test_input = make_test_input(tmp_path, extra_events)
    output_dir = tmp_path / "output"

    with pytest.raises(
        ValueError,
        match="event_id, transaction_id and event_type cannot be empty",
    ):
        build_daily_report(
            test_input,
            ROOT / "data/accounts.csv",
            output_dir,
        )

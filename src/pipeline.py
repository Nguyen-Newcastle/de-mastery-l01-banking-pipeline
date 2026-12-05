"""Week 0 assessment: implement the banking event ETL yourself.

Do not use an AI coding assistant in the independent section.
"""



from pathlib import Path
import pandas as pd

# =========================================================
# CONSTANTS
# =========================================================

EVENT_COLUMNS = ["event_id", "transaction_id", "account_id", "event_type", "event_ts", "ingested_at", "amount_vnd"]
ACCOUNT_COLUMNS = ["account_id", "segment", "opened_at"]
DAILY_COLUMNS = ["business_date", "settled_amount_vnd", "reversed_amount_vnd", "net_amount_vnd", "settled_txn_count", "reversed_txn_count"]
REJECT_COLUMNS = ["event_id", "reason"]
MAX_BIGINT = 2**63 - 1


# =========================================================
# MAIN PIPELINE
# =========================================================

def build_daily_report(events_path: str | Path, accounts_path: str | Path, output_dir: str | Path) -> None:
    """
    Ghi hai file CSV deterministic vào output_dir.

    daily_net.csv:
      business_date, settled_amount_vnd, reversed_amount_vnd,
      net_amount_vnd, settled_txn_count, reversed_txn_count

    rejects.csv:
      event_id, reason
    """

    # STEP 0: ĐỌC DỮ LIỆU VÀ KIỂM TRA SCHEMA

    events = pd.read_csv(events_path, dtype=str, keep_default_na=False)
    accounts = pd.read_csv(accounts_path, dtype=str, keep_default_na=False)

    missing_events = set(EVENT_COLUMNS) - set(events.columns)
    missing_accounts = set(ACCOUNT_COLUMNS) - set(accounts.columns)

    if missing_events:
        raise ValueError(f"Missing event columns: {sorted(missing_events)}")
    if missing_accounts:
        raise ValueError(f"Missing account columns: {sorted(missing_accounts)}")

    events = events[EVENT_COLUMNS].copy()
    accounts = accounts[ACCOUNT_COLUMNS].copy()

    # Các trường định danh bắt buộc phải có để xác định event.
    if events["event_id"].eq("").any() or events["transaction_id"].eq("").any() or events["event_type"].eq("").any():
        raise ValueError("event_id, transaction_id and event_type cannot be empty.")

    # Khởi tạo danh sách các bản ghi bị reject.
    rejects = []

    def add_rejects(frame: pd.DataFrame, reason: str) -> None:
        if not frame.empty:
            rejects.append(frame[["event_id"]].assign(reason=reason))

    # STEP 1: PARSE PAYMENT EVENTS

    events["_event_ts"] = pd.to_datetime(events["event_ts"], format="%Y-%m-%dT%H:%M:%S", errors="coerce")
    events["_ingested_at"] = pd.to_datetime(events["ingested_at"], format="%Y-%m-%dT%H:%M:%S", errors="coerce")

    # Chỉ chấp nhận chuỗi chữ số nguyên dương.
    # Chuẩn hóa leading zeros trước khi kiểm tra giới hạn BIGINT.
    amount_text = events["amount_vnd"].str.strip()
    valid_format = amount_text.str.fullmatch(r"[0-9]+").fillna(False)
    normalized_amount = amount_text.str.lstrip("0").mask(lambda x: x.eq(""), "0")

    # Kiểm tra giới hạn BIGINT mà không chuyển sang float.
    valid_range = (
        normalized_amount.str.len().lt(len(str(MAX_BIGINT)))
        | (normalized_amount.str.len().eq(len(str(MAX_BIGINT))) & normalized_amount.le(str(MAX_BIGINT)))
    )
    valid_amount = valid_format & valid_range & normalized_amount.ne("0")

    # Chuyển sang nullable integer sau khi đã kiểm tra hợp lệ.
    events["_amount_vnd"] = pd.array(normalized_amount.where(valid_amount), dtype="Int64")

    # STEP 2: PARSE DIM_ACCOUNTS

    accounts["_opened_date"] = pd.to_datetime(accounts["opened_at"], format="%Y-%m-%d", errors="coerce").dt.date

    # Chỉ kiểm tra sự tồn tại của account_id.
    # opened_date được parse nhưng chưa dùng làm điều kiện reject.
    valid_account_ids = set(accounts.loc[accounts["account_id"].ne(""), "account_id"])

    # STEP 3: VALIDATE TIMESTAMPS
    # Validation phải thực hiện trước khi deduplicate event_id.
    # Một bản ghi lỗi timestamp không được phép thắng một bản ghi hợp lệ
    # chỉ vì có ingested_at sớm hơn.

    invalid_timestamp_mask = events["_event_ts"].isna() | events["_ingested_at"].isna()
    add_rejects(events.loc[invalid_timestamp_mask], "INVALID_TIMESTAMP")
    events = events.loc[~invalid_timestamp_mask].copy()

    # STEP 4: VALIDATE AMOUNT
    # Chỉ kiểm tra amount sau khi đã loại các bản ghi lỗi timestamp.

    invalid_amount_mask = events["_amount_vnd"].isna()
    add_rejects(events.loc[invalid_amount_mask], "INVALID_AMOUNT")
    events = events.loc[~invalid_amount_mask].copy()

    # STEP 5: VALIDATE ACCOUNT EXISTENCE
    # Chỉ kiểm tra account sau timestamp và amount.

    unknown_account_mask = ~events["account_id"].isin(valid_account_ids)
    add_rejects(events.loc[unknown_account_mask], "UNKNOWN_ACCOUNT")
    events = events.loc[~unknown_account_mask].copy()

    # STEP 6: DEDUPLICATE BY EVENT_ID
    # Chỉ deduplicate các bản ghi đã vượt qua toàn bộ validation.
    # Giữ bản ghi có ingested_at sớm nhất.
    # Tie-breaker dùng amount đã parse thành số nguyên để đồng bộ với SQL.

    events = events.sort_values(
        ["event_id", "_ingested_at", "_event_ts", "transaction_id", "account_id", "event_type", "_amount_vnd"],
        ascending=True, na_position="last", kind="mergesort",
    )
    duplicate_event_mask = events.duplicated(subset=["event_id"], keep="first")
    add_rejects(events.loc[duplicate_event_mask], "DUPLICATE_EVENT_ID")
    events = events.loc[~duplicate_event_mask].copy()

    # STEP 7: DEDUPLICATE BUSINESS EVENTS
    # Trùng (transaction_id, event_type): giữ event_ts sớm nhất.
    # Tie-breaker: ingested_at ASC, event_id ASC.

    events = events.sort_values(
        ["transaction_id", "event_type", "_event_ts", "_ingested_at", "event_id"],
        ascending=True, kind="mergesort",
    )
    duplicate_business_mask = events.duplicated(subset=["transaction_id", "event_type"], keep="first")
    add_rejects(events.loc[duplicate_business_mask], "DUPLICATE_BUSINESS_EVENT")
    events = events.loc[~duplicate_business_mask].copy()

    # STEP 8: EXTRACT VALID SETTLEMENTS

    settlements = (
        events.loc[events["event_type"].eq("SETTLED"), ["transaction_id", "account_id", "_event_ts", "_amount_vnd"]]
        .rename(columns={
            "account_id": "_settlement_account",
            "_event_ts": "_settlement_ts",
            "_amount_vnd": "_settlement_amount",
        })
        .copy()
    )

    # STEP 9: VALIDATE REVERSALS
    # REVERSED phải có SETTLED tương ứng.
    # Kiểm tra transaction, account, amount và event time.
    # Theo business rule: reversal hợp lệ nếu event_ts >= settlement event_ts.

    reversals = events.loc[events["event_type"].eq("REVERSED")].copy()

    # LEFT JOIN để không làm mất các reversal mồ côi.
    reversals = reversals.merge(
        settlements, on="transaction_id", how="left",
        indicator=True, validate="many_to_one",
    )

    has_settlement = reversals["_merge"].eq("both")
    mismatch_mask = (
        reversals["account_id"].ne(reversals["_settlement_account"])
        | reversals["_amount_vnd"].ne(reversals["_settlement_amount"])
    ).fillna(False)

    # Chỉ reject nếu reversal xảy ra TRƯỚC settlement.
    # Cho phép hai event có cùng event_ts.
    invalid_order_mask = reversals["_event_ts"].lt(reversals["_settlement_ts"]).fillna(False)

    # Ưu tiên reason: ORPHAN -> MISMATCH -> INVALID ORDER.
    orphan_mask = ~has_settlement
    mismatch_reject_mask = has_settlement & mismatch_mask
    order_reject_mask = has_settlement & ~mismatch_mask & invalid_order_mask
    valid_reversal_mask = has_settlement & ~mismatch_mask & ~invalid_order_mask

    add_rejects(reversals.loc[orphan_mask], "ORPHAN_REVERSAL")
    add_rejects(reversals.loc[mismatch_reject_mask], "AMOUNT_MISMATCH")
    add_rejects(reversals.loc[order_reject_mask], "INVALID_REVERSAL_ORDER")

    valid_reversals = reversals.loc[valid_reversal_mask, events.columns].copy()

    # STEP 10: COMBINE VALID FINANCIAL EVENTS
    # AUTHORIZED / FAILED không đóng góp vào totals.
    # SETTLED và REVERSED giữ nguyên ngày event_ts.

    valid_settlements = events.loc[events["event_type"].eq("SETTLED")].copy()
    financial_events = pd.concat([valid_settlements, valid_reversals], ignore_index=True)
    financial_events["business_date"] = financial_events["_event_ts"].dt.strftime("%Y-%m-%d")

    # Chuyển amount sang Python integer object để tránh tràn int64 khi cộng tổng nhiều giao dịch.
    financial_events["_amount_vnd"] = financial_events["_amount_vnd"].astype(object)

    # STEP 11: DAILY AGGREGATION
    # Group theo business_date và event_type.
    # Sum amount và đếm distinct transaction_id.

    grouped = (
        financial_events.groupby(["business_date", "event_type"], as_index=False, sort=True)
        .agg(amount_vnd=("_amount_vnd", "sum"), txn_count=("transaction_id", "nunique"))
    )

    settled_daily = (
        grouped.loc[grouped["event_type"].eq("SETTLED")]
        .drop(columns="event_type")
        .rename(columns={"amount_vnd": "settled_amount_vnd", "txn_count": "settled_txn_count"})
    )
    reversed_daily = (
        grouped.loc[grouped["event_type"].eq("REVERSED")]
        .drop(columns="event_type")
        .rename(columns={"amount_vnd": "reversed_amount_vnd", "txn_count": "reversed_txn_count"})
    )

    daily_df = settled_daily.merge(reversed_daily, on="business_date", how="outer", validate="one_to_one")

    # Ngày chỉ có settlement hoặc chỉ có reversal vẫn phải xuất hiện đầy đủ.
    amount_columns = ["settled_amount_vnd", "reversed_amount_vnd"]
    count_columns = ["settled_txn_count", "reversed_txn_count"]

    daily_df[amount_columns] = daily_df[amount_columns].fillna(0)
    daily_df[count_columns] = daily_df[count_columns].fillna(0).astype("int64")
    daily_df["net_amount_vnd"] = daily_df["settled_amount_vnd"] - daily_df["reversed_amount_vnd"]

    # Bổ sung các ngày trống trong khoảng settlement/reversal hợp lệ.
    if not daily_df.empty:
        business_dates = pd.date_range(
            start=daily_df["business_date"].min(),
            end=daily_df["business_date"].max(),
            freq="D",
        ).strftime("%Y-%m-%d").rename("business_date")

        daily_df = (
            daily_df.set_index("business_date")
            .reindex(business_dates, fill_value=0)
            .reset_index()
        )

    daily_df = daily_df[DAILY_COLUMNS].sort_values("business_date").reset_index(drop=True)

    # STEP 12: BUILD REJECTS REPORT

    rejects_df = (
        pd.concat(rejects, ignore_index=True)
        if rejects else pd.DataFrame(columns=REJECT_COLUMNS)
    )
    rejects_df = (
        rejects_df[REJECT_COLUMNS]
        .sort_values(["event_id", "reason"], kind="mergesort")
        .reset_index(drop=True)
    )

    # STEP 13: EXPORT CSV FILES

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    daily_df.to_csv(output_dir / "daily_net.csv", index=False, lineterminator="\n")
    rejects_df.to_csv(output_dir / "rejects.csv", index=False, lineterminator="\n")


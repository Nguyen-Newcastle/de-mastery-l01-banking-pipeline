-- WEEK 0 SQL ASSESSMENT
-- Bảng nguồn: raw_payment_events và dim_accounts.
-- Các cột đầu ra theo đúng thứ tự:
-- business_date, settled_amount_vnd, reversed_amount_vnd, net_amount_vnd,
-- settled_txn_count, reversed_txn_count

WITH

-- =========================================================
-- BƯỚC 1: PARSE PAYMENT EVENTS
-- Chuyển timestamp và amount_vnd từ VARCHAR sang kiểu dữ liệu phù hợp.
-- Amount phải là số nguyên dương và nằm trong giới hạn BIGINT.
-- =========================================================
parsed_payment_events AS (
    SELECT
        event_id,
        transaction_id,
        account_id,
        event_type,
        TRY_STRPTIME(event_ts, '%Y-%m-%dT%H:%M:%S') AS event_ts,
        TRY_STRPTIME(ingested_at, '%Y-%m-%dT%H:%M:%S') AS ingested_at,

        CASE
            WHEN regexp_full_match(TRIM(amount_vnd), '[0-9]+')
                 AND TRY_CAST(TRIM(amount_vnd) AS BIGINT) > 0
            THEN TRY_CAST(TRIM(amount_vnd) AS BIGINT)
            ELSE NULL
        END AS amount_vnd

    FROM raw_payment_events
),

-- =========================================================
-- BƯỚC 2: PARSE DIM_ACCOUNTS
-- Chuẩn hóa opened_at và lấy danh sách account_id hợp lệ.
-- DISTINCT tránh nhân bản payment events khi JOIN.
-- =========================================================
parsed_dim_accounts AS (
    SELECT DISTINCT
        account_id,
        TRY_STRPTIME(opened_at, '%Y-%m-%d')::DATE AS opened_date
    FROM dim_accounts
),

valid_account_ids AS (
    SELECT DISTINCT account_id
    FROM parsed_dim_accounts
    WHERE account_id IS NOT NULL
      AND account_id <> ''
),

-- =========================================================
-- BƯỚC 3: VALIDATE TIMESTAMPS
-- Ưu tiên validation đầu tiên theo business contract.
-- Loại event có event_ts hoặc ingested_at không hợp lệ.
-- =========================================================
valid_timestamp_events AS (
    SELECT *
    FROM parsed_payment_events
    WHERE event_ts IS NOT NULL
      AND ingested_at IS NOT NULL
),

-- =========================================================
-- BƯỚC 4: VALIDATE AMOUNT
-- Chỉ giữ amount_vnd là số nguyên dương hợp lệ.
-- Bản ghi có amount không hợp lệ bị loại trước khi deduplicate
-- theo event_id, tránh làm mất bản ghi hợp lệ trùng event_id.
-- =========================================================
valid_amount_events AS (
    SELECT *
    FROM valid_timestamp_events
    WHERE amount_vnd IS NOT NULL
),

-- =========================================================
-- BƯỚC 5: CHECK ACCOUNT EXISTENCE
-- Chỉ giữ event có account_id tồn tại trong dim_accounts.
-- =========================================================
account_valid_events AS (
    SELECT p.*
    FROM valid_amount_events p

    INNER JOIN valid_account_ids a
        ON p.account_id = a.account_id
),

-- Loại các trường định danh bắt buộc bị thiếu.
-- Bước này được thực hiện trước deduplication vì các trường này
-- cần thiết để xác định event và business event.
complete_valid_events AS (
    SELECT *
    FROM account_valid_events
    WHERE event_id IS NOT NULL
      AND event_id <> ''
      AND transaction_id IS NOT NULL
      AND transaction_id <> ''
      AND event_type IS NOT NULL
      AND event_type <> ''
),

-- =========================================================
-- BƯỚC 6: DEDUPLICATE BY EVENT_ID
-- Chỉ deduplicate sau khi đã hoàn tất validation:
-- INVALID_TIMESTAMP -> INVALID_AMOUNT -> UNKNOWN_ACCOUNT.
--
-- Giữ bản ghi có ingested_at sớm nhất.
-- Nếu trùng thời điểm, sử dụng các trường còn lại làm tie-breaker.
-- =========================================================
deduplicated_event_ids AS (
    SELECT *
    FROM complete_valid_events

    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY event_id
        ORDER BY
            ingested_at ASC NULLS LAST,
            event_ts ASC NULLS LAST,
            transaction_id ASC,
            account_id ASC,
            event_type ASC,
            amount_vnd ASC
    ) = 1
),

-- =========================================================
-- BƯỚC 7: DEDUPLICATE BUSINESS EVENTS
-- Trùng (transaction_id, event_type):
-- Giữ event_ts sớm nhất.
-- Tie-breaker: ingested_at ASC, event_id ASC.
-- =========================================================
deduplicated_transactions AS (
    SELECT *
    FROM deduplicated_event_ids

    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY transaction_id, event_type
        ORDER BY
            event_ts ASC,
            ingested_at ASC,
            event_id ASC
    ) = 1
),

-- =========================================================
-- BƯỚC 8: EXTRACT VALID SETTLEMENTS
-- Trích xuất các giao dịch SETTLED sau khi đã deduplicate.
-- =========================================================
valid_settlements AS (
    SELECT
        transaction_id,
        account_id,
        event_id,
        event_ts,
        amount_vnd
    FROM deduplicated_transactions
    WHERE event_type = 'SETTLED'
),

-- =========================================================
-- BƯỚC 9: VALIDATE REVERSALS
-- REVERSED phải khớp transaction_id, account_id và amount_vnd.
-- Timestamp của reversal phải KHÔNG SỚM HƠN settlement.
-- Vì vậy, event_ts bằng settlement timestamp vẫn hợp lệ.
-- =========================================================
valid_reversals AS (
    SELECT
        r.transaction_id,
        r.account_id,
        r.event_id,
        r.event_ts,
        r.amount_vnd
    FROM deduplicated_transactions r

    INNER JOIN valid_settlements s
        ON r.transaction_id = s.transaction_id
       AND r.account_id = s.account_id
       AND r.amount_vnd = s.amount_vnd
       AND r.event_ts >= s.event_ts

    WHERE r.event_type = 'REVERSED'
),

-- =========================================================
-- BƯỚC 10: COMBINE VALID FINANCIAL EVENTS
-- Kết hợp SETTLED và REVERSED hợp lệ.
-- Giữ nguyên business_date theo event_ts của từng event.
-- Không chuyển reversal về ngày settlement.
-- =========================================================
valid_financial_events AS (
    SELECT
        transaction_id,
        account_id,
        event_id,
        CAST(event_ts AS DATE) AS business_date,
        'SETTLED' AS event_type,
        amount_vnd
    FROM valid_settlements

    UNION ALL

    SELECT
        transaction_id,
        account_id,
        event_id,
        CAST(event_ts AS DATE) AS business_date,
        'REVERSED' AS event_type,
        amount_vnd
    FROM valid_reversals
),

-- =========================================================
-- BƯỚC 11: DAILY AGGREGATION
-- Tổng hợp amount và đếm transaction_id khác nhau theo ngày.
-- =========================================================
daily_settlement AS (
    SELECT
        business_date,

        -- Tổng tiền SETTLED trong ngày.
        SUM(
            CASE WHEN event_type = 'SETTLED'
                 THEN amount_vnd ELSE 0 END
        ) AS settled_amount_vnd,

        -- Tổng tiền REVERSED trong ngày.
        SUM(
            CASE WHEN event_type = 'REVERSED'
                 THEN amount_vnd ELSE 0 END
        ) AS reversed_amount_vnd,

        -- Net amount = SETTLED trừ REVERSED trong cùng ngày.
        SUM(
            CASE
                WHEN event_type = 'SETTLED' THEN amount_vnd
                WHEN event_type = 'REVERSED' THEN -amount_vnd
                ELSE 0
            END
        ) AS net_amount_vnd,

        -- Số lượng transaction_id SETTLED khác nhau trong ngày.
        COUNT(DISTINCT CASE
            WHEN event_type = 'SETTLED' THEN transaction_id
        END) AS settled_txn_count,

        -- Số lượng transaction_id REVERSED khác nhau trong ngày.
        COUNT(DISTINCT CASE
            WHEN event_type = 'REVERSED' THEN transaction_id
        END) AS reversed_txn_count

    FROM valid_financial_events
    GROUP BY business_date
),

-- =========================================================
-- BƯỚC 12: BỔ SUNG NGÀY TRỐNG
-- Lấy khoảng ngày từ các settlement/reversal hợp lệ đã tổng hợp.
-- =========================================================
report_dates AS (
    SELECT CAST(dates.report_day AS DATE) AS business_date
    FROM (
        SELECT
            MIN(business_date) AS first_date,
            MAX(business_date) AS last_date
        FROM daily_settlement
    ) AS bounds
    CROSS JOIN LATERAL generate_series(
        bounds.first_date,
        bounds.last_date,
        INTERVAL '1 day'
    ) AS dates(report_day)
)

-- =========================================================
-- KẾT QUẢ CUỐI CÙNG
-- Điền 0 cho ngày trống và sắp xếp business_date tăng dần.
-- =========================================================
SELECT
    d.business_date,
    COALESCE(s.settled_amount_vnd, 0) AS settled_amount_vnd,
    COALESCE(s.reversed_amount_vnd, 0) AS reversed_amount_vnd,
    COALESCE(s.net_amount_vnd, 0) AS net_amount_vnd,
    COALESCE(s.settled_txn_count, 0) AS settled_txn_count,
    COALESCE(s.reversed_txn_count, 0) AS reversed_txn_count
FROM report_dates d
LEFT JOIN daily_settlement s
    ON d.business_date = s.business_date
ORDER BY d.business_date;

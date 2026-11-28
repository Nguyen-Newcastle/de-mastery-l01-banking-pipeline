-- WEEK 0 SQL ASSESSMENT
-- Bảng nguồn: raw_payment_events và dim_accounts.
-- Các cột đầu ra theo đúng thứ tự:
-- business_date, settled_amount_vnd, reversed_amount_vnd, net_amount_vnd,
-- settled_txn_count, reversed_txn_count

WITH

-- =========================================================
-- BƯỚC 1: PARSE PAYMENT EVENTS
-- Chuyển đổi timestamp và amount_vnd từ VARCHAR sang kiểu dữ liệu phù hợp.
-- amount_vnd phải là số nguyên dương và nằm trong giới hạn BIGINT.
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
-- Chuyển opened_at sang DATE và lấy danh sách account_id hợp lệ.
-- DISTINCT giúp tránh nhân bản payment events khi JOIN.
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
-- BƯỚC 3: DEDUPLICATE BY EVENT_ID
-- Giữ bản ghi có ingested_at sớm nhất.
-- Nếu trùng thời điểm, sử dụng các trường còn lại làm tie-breaker.
-- QUALIFY lọc trực tiếp bản ghi có ROW_NUMBER() = 1.
-- =========================================================
deduplicated_event_ids AS (
    SELECT *
    FROM parsed_payment_events

    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY event_id
        ORDER BY
            ingested_at ASC NULLS LAST,
            event_ts ASC NULLS LAST,
            transaction_id ASC,
            account_id ASC,
            event_type ASC,
            amount_vnd ASC NULLS LAST
    ) = 1
),

-- =========================================================
-- BƯỚC 4: VALIDATE BASIC PAYMENT DATA
-- Loại bỏ các bản ghi có timestamp không hợp lệ,
-- amount không phải số nguyên dương hoặc thiếu định danh.
-- =========================================================
valid_payment_events AS (
    SELECT *
    FROM deduplicated_event_ids

    WHERE event_id IS NOT NULL
      AND event_id <> ''
      AND transaction_id IS NOT NULL
      AND transaction_id <> ''
      AND account_id IS NOT NULL
      AND account_id <> ''
      AND event_type IS NOT NULL
      AND event_type <> ''
      AND event_ts IS NOT NULL
      AND ingested_at IS NOT NULL
      AND amount_vnd IS NOT NULL
),

-- =========================================================
-- BƯỚC 5: CHECK ACCOUNT EXISTENCE
-- Chỉ giữ payment events có account_id tồn tại trong dim_accounts.
-- =========================================================
account_valid_events AS (
    SELECT p.*
    FROM valid_payment_events p

    INNER JOIN valid_account_ids a
        ON p.account_id = a.account_id
),

-- =========================================================
-- BƯỚC 6: DEDUPLICATE BUSINESS EVENTS
-- Trùng (transaction_id, event_type):
-- Giữ event_ts sớm nhất.
-- Tie-breaker: ingested_at ASC, event_id ASC.
--
-- Đây là bước quan trọng để loại E012 của T007,
-- vì E011 có event_ts sớm hơn E012.
-- Mỗi transaction_id chỉ được giữ tối đa một event
-- cho mỗi event_type.
-- =========================================================
deduplicated_transactions AS (
    SELECT *
    FROM account_valid_events

    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY transaction_id, event_type
        ORDER BY
            event_ts ASC,
            ingested_at ASC,
            event_id ASC
    ) = 1
),

-- =========================================================
-- BƯỚC 7: EXTRACT VALID SETTLEMENTS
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
-- BƯỚC 8: VALIDATE REVERSALS
-- REVERSED phải khớp transaction_id, account_id, amount_vnd
-- và phải xảy ra sau thời điểm SETTLED.
-- Các reversal không có settlement tương ứng hoặc không khớp
-- điều kiện sẽ không được đưa vào báo cáo.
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
       AND r.event_ts > s.event_ts

    WHERE r.event_type = 'REVERSED'
),

-- =========================================================
-- BƯỚC 9: COMBINE VALID FINANCIAL EVENTS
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
-- BƯỚC 10: DAILY AGGREGATION
-- Tổng hợp amount và đếm transaction_id khác nhau theo ngày.
-- SUM sử dụng toàn bộ event hợp lệ sau khi đã deduplicate.
-- =========================================================
daily_settlement AS (
    SELECT
        business_date,

        SUM(
            CASE WHEN event_type = 'SETTLED'
                 THEN amount_vnd ELSE 0 END
        ) AS settled_amount_vnd,

        SUM(
            CASE WHEN event_type = 'REVERSED'
                 THEN amount_vnd ELSE 0 END
        ) AS reversed_amount_vnd,

        SUM(
            CASE
                WHEN event_type = 'SETTLED' THEN amount_vnd
                WHEN event_type = 'REVERSED' THEN -amount_vnd
                ELSE 0
            END
        ) AS net_amount_vnd,

        COUNT(DISTINCT CASE
            WHEN event_type = 'SETTLED' THEN transaction_id
        END) AS settled_txn_count,

        COUNT(DISTINCT CASE
            WHEN event_type = 'REVERSED' THEN transaction_id
        END) AS reversed_txn_count

    FROM valid_financial_events
    GROUP BY business_date
)

-- =========================================================
-- KẾT QUẢ CUỐI CÙNG
-- Trả về báo cáo theo ngày, sắp xếp business_date tăng dần.
-- =========================================================
SELECT
    business_date,
    settled_amount_vnd,
    reversed_amount_vnd,
    net_amount_vnd,
    settled_txn_count,
    reversed_txn_count
FROM daily_settlement
ORDER BY business_date;

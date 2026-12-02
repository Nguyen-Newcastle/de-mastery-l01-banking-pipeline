
# System Design Mini-Case: Banking Payment Data Platform

## 1. Architecture Choice and Data Path

Đề xuất kiến trúc cloud trên GCP sử dụng Pub/Sub, Cloud Storage, Dataflow, BigQuery và Cloud Composer. Kiến trúc này tách biệt ingestion, processing và analytics, đồng thời giảm chi phí vận hành hạ tầng. Với quy mô 2 triệu events/ngày (trung bình khoảng 23 events/giây), cần sizing và load-test theo peak traffic thực tế, không chỉ dựa trên lưu lượng trung bình.

```mermaid
flowchart TD
    A[Core Banking] --> D[CDC / File / API Ingestion]
    B[Mobile Payment] --> D
    C[Card Systems] --> D

    D --> E[Pub/Sub]
    D --> F[Cloud Storage - Immutable Raw Zone]
    E --> G[Dataflow - Streaming Validation]
    F --> H[Dataflow - Batch / Replay]

    G --> I{Validation}
    H --> I
    I -->|Valid| J[Curated Events]
    I -->|Invalid| K[Quarantine / Rejects]

    J --> L[BigQuery - Payment Fact Tables]
    L --> M[Daily Aggregation and Reconciliation]
    M --> N[BigQuery - Reporting Tables]

    N --> O[BI Dashboards / Finance Reports]
    N --> P[Internal APIs / Downstream Consumers]

    Q[Cloud Composer / Airflow] -. orchestration .-> D
    Q -. orchestration .-> H
    Q -. orchestration .-> M
```

Nguồn dữ liệu gồm Core Banking, Mobile Payment và Card Systems, được tiếp nhận qua CDC, file hoặc authenticated API. Tất cả events được lưu vào immutable raw zone trên Cloud Storage, kèm source metadata, ingestion timestamp, schema version và checksum/source offset. Pub/Sub phân phối dữ liệu đến Dataflow để validation, normalization và deduplication. Valid events được lưu vào curated tables trong BigQuery; invalid events chuyển đến quarantine kèm rejection reasons. BigQuery cung cấp dữ liệu cho BI dashboards, finance reports và downstream applications.

## 2. Orchestration, Incremental Loads, Retry, and Replay

Dataflow xử lý streaming liên tục; Cloud Composer (Airflow) điều phối file ingestion, batch processing, reconciliation và backfill. CDC sử dụng source offsets để tiếp tục từ vị trí đã xử lý, còn file ingestion quản lý manifest gồm source, file ID, checksum và processing status.

Transient failures được retry bằng exponential backoff. Messages tiếp tục thất bại sẽ chuyển vào dead-letter/quarantine path và phát alert. Khi cần phục hồi, hệ thống replay dữ liệu từ immutable raw zone theo time range hoặc source partition. Mỗi lần replay có run ID và audit metadata riêng; downstream writes phải bảo đảm idempotency để tránh tạo duplicate records hoặc làm sai aggregates.

## 3. Event Key, Business Key, and Idempotency

- **Event key:** `event_id`, định danh duy nhất một source event.
- **Business key:** `(transaction_id, event_type)`, theo business rules của bài thực hành.
- Nếu `event_id` không unique giữa các nguồn, production key cần bổ sung `source_system`, ví dụ `(source_system, event_id)`. Trường hợp hỗ trợ multiple hoặc partial reversals có thể cần thêm reversal ID hoặc sequence number.

Idempotency được áp dụng tại ingestion và curated layers. Ingestion quản lý source offsets/file manifests; curated layer dùng deterministic deduplication và `MERGE` theo keys đã thống nhất. Duplicate `event_id` được xử lý bằng quy tắc chọn bản ghi xác định, ưu tiên `ingested_at` sớm nhất và các tie-breakers ổn định. Daily aggregates được cập nhật bằng partition-aware recomputation hoặc upsert, không append mù. Hệ thống sử dụng at-least-once delivery và đạt effectively-once business results nhờ idempotent processing, không phụ thuộc vào end-to-end exactly-once guarantee.

## 4. Late Data, Corrections, Reversals, and Backfill

`event_ts` xác định business date, còn `ingested_at` ghi nhận thời điểm dữ liệu đến platform. Late events đến trong vòng 7 ngày sẽ kích hoạt reprocessing các business-date partitions bị ảnh hưởng. Raw events luôn immutable; corrections được lưu thành records hoặc versions mới để giữ nguyên lịch sử và audit trail.

Settlement được tính vào ngày theo `event_ts` của nó. Reversal là một event riêng, được tính vào ngày reversal xảy ra và phải đối chiếu với settlement ban đầu. Theo business rules của bài thực hành, reversal phải khớp `transaction_id`, `account_id`, `amount` và có `event_ts >= settlement.event_ts`. Reversal không ghi đè settlement trong lịch sử.

Khi dữ liệu muộn hoặc correction ảnh hưởng đến ngày đã báo cáo, hệ thống tính lại partition tương ứng và lưu revision. Events đến sau 7 ngày được đưa vào exception workflow để điều tra và thực hiện approved backfill khi cần. Backfill sử dụng cùng validation/transformation rules và có run metadata để bảo đảm khả năng tái tạo kết quả.

## 5. Reconciliation: Raw Events, Ledger, and Daily Aggregates

Reconciliation được thực hiện ở ba cấp độ:

1. **Ingestion completeness:** đối chiếu source manifests, file control totals, CDC offsets hoặc source record counts với dữ liệu đã nhận trong raw zone.
2. **Event validation:** phân loại accepted, rejected và duplicate events, bảo đảm không có records bị loại bỏ âm thầm.
3. **Financial reconciliation:** đối chiếu curated events và daily aggregates với authoritative ledger theo business date, transaction status, currency và accounting cut-off thống nhất.

Mỗi reconciliation run lưu record counts, monetary totals, comparison scope, timestamp và variance. Daily aggregates cũng được kiểm tra lại với curated events. Report chỉ được đánh dấu final khi các reconciliation checks đạt yêu cầu; nếu không, report ở trạng thái provisional hoặc bị giữ lại. Variance chưa giải thích phải tạo alert và investigation record, sau đó xử lý bằng source correction, replay, backfill hoặc approved adjustment. Raw totals chỉ được so sánh trực tiếp với ledger totals khi hai bên có cùng population và accounting rules.

## 6. SLOs, Alerts, and Data-Quality Checks

Các SLO dưới đây là operational targets đề xuất. Freshness được đo từ lúc event đến platform ingestion boundary đến khi xuất hiện trong reporting layer; late events sẽ cập nhật lại business dates tương ứng sau khi được tiếp nhận.

| SLO | Target |
|---|---|
| Reporting freshness | 99% eligible events xuất hiện trong serving tables trong vòng 15 phút kể từ platform ingestion. |
| Pipeline availability | Tối thiểu 99.9% monthly availability, không tính maintenance windows đã thống nhất. |
| Data completeness and reconciliation | 100% expected source batches/CDC ranges được ghi nhận; không còn unexplained financial variance khi report được đánh dấu final. |

Các alerts và data-quality checks chính:

1. **Freshness breach:** latency vượt 10 phút (warning) hoặc 15 phút (SLO breach).
2. **Source delay:** thiếu file, CDC offset không tiến triển hoặc source heartbeat quá hạn.
3. **Processing failure:** job thất bại, retry exhausted hoặc dead-letter backlog vượt ngưỡng.
4. **Unexpected volume:** event counts sai lệch đáng kể so với historical patterns hoặc source control totals.
5. **Validation anomaly:** tỷ lệ invalid timestamp, invalid amount, unknown account hoặc schema drift tăng bất thường.
6. **Duplicate anomaly:** duplicate event/business key rate tăng bất thường.
7. **Reconciliation variance:** record counts hoặc monetary totals không khớp ledger control totals.
8. **Late-data backlog:** lượng events chờ cập nhật historical partitions vượt ngưỡng hoặc đến ngoài thời hạn 7 ngày.

Thresholds được hiệu chỉnh theo production traffic và thống nhất với data owners. Alerts cần có source, business date, pipeline run và failure category để hỗ trợ điều tra mà không tiết lộ customer data không cần thiết.

## 7. Security, Audit, and Retention

Account identifiers được xem là sensitive data. Khi không cần định danh trực tiếp, hệ thống sử dụng tokenized/pseudonymized identifiers và lưu mapping riêng với access controls nghiêm ngặt. Dữ liệu được mã hóa bằng TLS khi truyền và Cloud KMS hoặc cloud-managed keys khi lưu trữ. BigQuery áp dụng least-privilege IAM, row-level/column-level security và masking khi phù hợp; dashboard users chủ yếu chỉ truy cập aggregated data.

Secrets và service credentials được lưu trong Secret Manager, không hardcode hoặc commit vào source control. Workloads sử dụng service identities với quyền tối thiểu cần thiết và secrets được rotation theo policy. Truy cập sensitive tables, administrative operations, permission changes và data exports được ghi vào centralized audit logs, có giám sát và bảo vệ khỏi sửa đổi trái phép.

Retention periods tuân theo data classification, legal requirements và policy của ngân hàng. Raw event evidence và processing metadata được giữ trong thời hạn phục vụ audit; các bản sao sensitive identifiers không cần thiết được hạn chế. Deletion, legal hold và archival đều phải được kiểm soát và audit. Immutable raw storage, versioned corrections, processing lineage, reconciliation evidence và access logs bảo đảm traceability từ source events đến financial metrics.



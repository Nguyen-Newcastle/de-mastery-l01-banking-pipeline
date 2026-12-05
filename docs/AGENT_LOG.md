# Agent engineering log

## Objective

Tôi giao Codex vai trò Junior Data Engineer để tăng độ bao phủ kiểm thử và độ tin cậy vận hành của ETL thanh toán L01 theo các quy tắc nghiệp vụ đã có.

Tôi chia công việc thành các bước có phê duyệt riêng. Codex phân tích ở chế độ chỉ đọc, gửi code nháp trong chat và chỉ áp dụng từng thay đổi sau khi tôi duyệt. Phạm vi được duyệt gồm các test regression mới, phần bổ sung ngày trống theo quy tắc 10 trong Python và SQL, cùng log chạy test. CSV nguồn và acceptance tests được giữ nguyên. Codex chưa commit hay push.

## Prompt history

### Prompt 1 — Test Plan

> Bạn là một Junior Data Engineer đang làm việc trên repository ETL thanh toán ngân hàng L01 của tôi.
>
> Nhiệm vụ của bạn là cải thiện độ bao phủ kiểm thử (test coverage) và độ tin cậy trong vận hành (operational reliability) dưới sự giám sát của một Senior Data Engineer.
>
> **GIAI ĐOẠN 1: CHỈ PHÂN TÍCH. CHƯA ĐƯỢC CHỈNH SỬA BẤT KỲ FILE NÀO.**
>
> Đọc các file sau:
>
> - README.md
> - docs/AGENT_EXERCISE.md
> - src/pipeline.py
> - sql/assessment.sql
> - tests/test_acceptance.py
> - tests/test_regression.py
> - tests/test_sql_acceptance.py
>
> **Các nhiệm vụ:**
>
> 1. Tóm tắt các quy tắc nghiệp vụ (business rules) hiện có.
> 2. Xác định những tình huống nào đã được các bài kiểm thử (tests) bao phủ.
> 3. Đề xuất từ 3 đến 5 tình huống kiểm thử còn thiếu nhưng có giá trị cao.
>
> Cần xem xét các trường hợp:
>
> - Dữ liệu đến muộn (Late arrivals).
> - `event_id` bị trùng lặp (Duplicate event_id).
> - Các giao dịch thanh toán có trùng lặp về mặt logic (Logical duplicate settlements).
> - Các giao dịch hoàn tiền không có giao dịch thanh toán tương ứng (Orphan reversals).
> - Số tiền không khớp (Amount mismatch).
> - Số tiền sai định dạng (Malformed amounts).
> - Chạy lại quy trình một cách an toàn, không tạo ra kết quả trùng lặp (Idempotent reruns).
> - Đối soát tài chính (Financial reconciliation).
>
> 4. Đối với mỗi bài kiểm thử được đề xuất, hãy cung cấp:
>    - Tên bài kiểm thử (Test name).
>    - Tình huống đầu vào (Input scenario).
>    - Kết quả mong đợi (Expected result).
>    - Rủi ro nghiệp vụ được ngăn ngừa (Business risk it prevents).
>    - Mức độ ưu tiên (Priority: High/Medium/Low).
> 5. Đề xuất không quá hai cải tiến nhỏ nhằm nâng cao khả năng bảo trì (maintainability), đồng thời nêu rõ rủi ro và sự đánh đổi (trade-offs) của từng cải tiến.
>
> **Các ràng buộc:**
>
> - Không chỉnh sửa các file CSV nguồn.
> - Không chỉnh sửa các bài kiểm thử acceptance hiện có.
> - Không thay đổi các định nghĩa nghiệp vụ.
> - Không commit hoặc push bất cứ thứ gì.
> - Dừng lại sau khi trình bày kế hoạch kiểm thử (test plan).
>
> Hãy chờ sự phê duyệt của tôi trước khi triển khai bất kỳ thay đổi nào.

### Agent Response Summary

Codex đối chiếu README, hai đường xử lý Python và SQL, cùng các assertion hiện có. Agent đề xuất năm test. Tôi chọn bốn test sau:

| Test | Hành vi được kiểm tra | Số ca pytest |
|---|---|---:|
| `test_late_settlement_reconciles_prior_orphan_on_rerun` | Settlement đến muộn cập nhật đúng ngày lịch sử, gỡ reject orphan cũ, điền ngày trống và cho hai CSV giống từng byte khi chạy lại cùng đầu vào. | 1 |
| `test_settlement_dedup_selects_winner_by_contract` | Replay giữ bản ingest sớm nhất. Settlement trùng nghiệp vụ chọn bản giữ lại theo `event_ts`, `ingested_at`, rồi `event_id`. Python và SQL đều được đối chiếu với số kỳ vọng. | 4 |
| `test_reversal_requires_valid_matching_settlement` | Loại reversal khi settlement gốc đã bị loại, khi lệch tài khoản, hoặc khi reversal xảy ra trước settlement. Hai settlement hợp lệ vẫn đóng góp đủ 300 VND. | 1 |
| `test_malformed_amounts_cannot_enter_totals` | Loại `1.5`, `1e3`, `1,000`, chuỗi rỗng và `9223372036854775808`. Python ghi đúng một `INVALID_AMOUNT` mỗi ca. Python và SQL đều chỉ ghi nhận settlement đối chứng 100 VND. | 5 |

### My Review

Tôi duyệt ba test đầu để kiểm tra các tình huống đến muộn, replay và reversal. Sau khi review bản nháp và các bản sửa ngày trống, tôi chọn test malformed amount làm test cuối. Bốn hàm test tạo 11 ca pytest mới, đưa toàn bộ suite từ 7 lên 18 ca.

Test thứ năm, `test_reconciliation_preserves_exact_integer_totals_above_bigint`, được hoãn khỏi đợt này. Phạm vi đã duyệt ưu tiên chặn số tiền đầu vào sai định dạng hoặc vượt giới hạn của một sự kiện. Test được hoãn kiểm tra một rủi ro khác: nhiều sự kiện có số tiền hợp lệ tạo ra tổng vượt `BIGINT`, và tổng đó vẫn phải được giữ chính xác. Rủi ro này chưa có regression test riêng trong suite.

### Prompt 2 — Implementation

**Thêm ba test đầu**

> Ok tôi duyệt bản nháp. Bạn thêm đúng file `tests/test_operational_regression.py`, chạy toàn bộ suite trong Conda `de-project` rồi báo kết quả nhé. Chưa sửa pipeline để xử lý ngày 02/11, không sửa CSV hay acceptance test, không commit/push.

**Áp dụng bản sửa Python**

> Ok tôi duyệt bản nháp. Bạn patch theo đúng code nháp như vậy nhé rồi chạy lại toàn bộ suite trong Conda `de-project` và báo kết quả nhé. Không sửa SQL, CSV hay test, không commit/push.

**Áp dụng bản sửa SQL**

> Ok tôi duyệt bản nháp. Bạn patch đúng đoạn đã duyệt trong `sql/assessment.sql`, kiểm tra lại ca ngày trống bằng DuckDB và chạy toàn bộ suite trong Conda `de-project` rồi báo kết quả nhé. Không sửa file khác, không commit/push.

**Thêm test malformed amount**

> Ok tôi duyệt bản nháp. Bạn thêm đúng test này vào `tests/test_operational_regression.py`, chạy toàn bộ suite trong Conda `de-project` rồi báo kết quả nhé. Không sửa file khác, không commit/push.

## Files changed by agent

| File | Change | Reason |
|---|---|---|
| `tests/test_operational_regression.py` | Thêm bốn hàm test regression và các helper dùng chung cho fixture tạm. | Kiểm tra dữ liệu đến muộn, chạy lại, khử trùng, reversal và số tiền không hợp lệ. |
| `src/pipeline.py` | Bổ sung các ngày còn thiếu giữa ngày tài chính hợp lệ đầu tiên và cuối cùng, với số tiền và số đếm bằng 0. | Thực thi quy tắc 10 cho báo cáo Python. |
| `sql/assessment.sql` | Sinh khoảng ngày từ daily totals, `LEFT JOIN` vào kết quả tổng hợp và dùng `COALESCE` để điền 0. | Thực thi cùng quy tắc 10 cho báo cáo DuckDB. |
| `docs/agent-test-results.txt` | Lưu stdout và stderr của lần chạy pytest cuối bằng `tee`. | Giữ kết quả thực tế để đối chiếu khi review. |
| `docs/AGENT_LOG.md` | Ghi lại prompt, quyết định review, thay đổi và bằng chứng kiểm thử. | Bàn giao hồ sơ AI Agent Challenge. |

## Tests run and actual results

Các lượt chạy dưới đây do Codex thực hiện trong Conda `de-project`.

**Sau khi thêm ba test đầu, trước khi sửa Python**

```bash
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider --tb=short
```

Trích output thực tế:

```text
FAILED tests/test_operational_regression.py::test_late_settlement_reconciles_prior_orphan_on_rerun
1 failed, 12 passed in 2.52s
```

Ca này fail vì báo cáo có ngày 01/11 và 03/11, còn thiếu dòng toàn số 0 cho ngày 02/11 trong khoảng hợp lệ.

**Kiểm tra trực tiếp SQL sau khi sửa**

Codex chạy `sql/assessment.sql` trên DuckDB trong bộ nhớ với fixture settlement đến muộn. Các cột lần lượt là ngày, tổng settlement, tổng reversal, net, số settlement và số reversal.

```text
2026-11-01 100 0 100 1 0
2026-11-02 0 0 0 0 0
2026-11-03 0 100 -100 0 1
```

**Chạy toàn bộ suite sau khi hoàn thành thay đổi**

```bash
conda activate de-project
python -m pytest -q
```

```text
..................                                                       [100%]
18 passed in 3.27s
```

**Chạy lại và lưu log**

```bash
mkdir -p docs
set -o pipefail
python -m pytest -q 2>&1 | tee docs/agent-test-results.txt
```

Output lưu trong [`agent-test-results.txt`](agent-test-results.txt):

```text
..................                                                       [100%]
18 passed in 3.05s
```

## One correct decision / one rejected decision

### Correct Agent Decision

Tôi chấp nhận cách Codex dùng hai settlement có số tiền khác nhau trong test khử trùng và đặt bản phải loại lên trước trong CSV. Nếu ETL giữ nhầm dòng 200 VND, số đếm vẫn có thể là một settlement. Assertion cho cả số tiền 100 VND lẫn số đếm giúp phát hiện lỗi này. Hai đường xử lý Python và SQL cùng được kiểm tra với kết quả kỳ vọng viết trực tiếp trong test.

### Rejected or Modified Agent Decision

Tôi điều chỉnh phạm vi từ năm đề xuất xuống bốn test. Test đối soát tổng vượt `BIGINT` được hoãn. Test cuối đã duyệt kiểm tra giá trị vượt giới hạn ngay trên từng sự kiện. Ca tổng vượt giới hạn cần một fixture riêng với nhiều sự kiện hợp lệ để kiểm tra phép cộng và độ chính xác của kết quả.

## Problems I found during human review

Tôi hỏi vì sao test late settlement đòi có dòng ngày 02/11 khi ngày đó không có sự kiện đầu vào. Khi đối chiếu quy tắc 10 trong README, tôi xác nhận khoảng báo cáo được xác định từ ngày tài chính hợp lệ đầu tiên đến ngày hợp lệ cuối cùng. Trong fixture, settlement thuộc ngày 01/11 và reversal hợp lệ thuộc ngày 03/11. Vì vậy, ngày 02/11 nằm trong khoảng và cần một dòng toàn số 0.

Lần chạy trước khi sửa cho thấy Python thiếu dòng đó. Rà soát truy vấn SQL cũng cho thấy phần tổng hợp chỉ sinh nhóm cho ngày có sự kiện. Tôi duyệt giữ nguyên assertion và duyệt riêng hai bản sửa. Lần chạy cuối cho thấy ca regression đã pass. Lần chạy trực tiếp trong DuckDB xác nhận SQL cũng trả về dòng ngày 02/11.

## Risk and human sign-off

### Remaining risks

- Suite chưa có regression test riêng cho tổng tiền vượt `BIGINT` khi từng sự kiện vẫn hợp lệ.
- Test chạy lại xác nhận đầu ra giống từng byte khi các lần chạy hoàn tất. Ca tiến trình bị gián đoạn giữa lúc ghi `daily_net.csv` và `rejects.csv` chưa được mô phỏng.
- SQL acceptance hiện đọc CSV kết quả có sẵn. Các ca regression SQL mới và ca ngày trống chạy trực tiếp trên DuckDB bổ sung bằng chứng cho truy vấn hiện tại.

### Security checks

- Fixture regression dùng dữ liệu tổng hợp theo schema của repo và ghi CSV tạm qua `tmp_path`.
- Các lần kiểm tra trực tiếp dùng bảng `VARCHAR` trong DuckDB trong bộ nhớ, tách khỏi `warehouse.duckdb`.
- CSV nguồn và acceptance tests được giữ nguyên. Chưa commit hay push.

### Final decision

- ACCEPT: đã có thêm những trường hợp edge case và regression test để đảm bảo tính toàn vẹn của dữ liệu: ví dụ như nếu cùng 1 giao dịch có SETTLED đã bị huỷ bỏ vì REVERSAL sau đó dù hợp lệ nhưng vẫn thành ORPHAN; hay là nếu cùng 1 giao dịch có 2 lần SETTLED thì lần sau sẽ bị REJECTED; REJECTED không được đến trước SETTLED; v.v...

### Reviewer

- Nguyen-Newcastle

### Reviewed commit

`[Điền SHA sau khi có commit được review]`

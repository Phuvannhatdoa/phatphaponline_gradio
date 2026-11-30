# T531 — Thiết kế hợp đồng, UI và provenance cho Codex vòng 2/3 (bản v5, sửa K18–K22, giữ K1–K17)

**Trạng thái: ĐỀ XUẤT (PROPOSAL). Codex QA logic: vòng 1–3 NOT READY; vòng 4 NOT READY (K18–K22). Bản v5 này sửa K18–K22 và giữ các sửa trước. CHƯA QA-approved. Không triển khai. Chưa có hành vi runtime nào: mọi cơ chế dưới đây chỉ là đặc tả chờ Admin chọn (D5, D9) và chờ QA.**

Phạm vi: chỉ tài liệu thiết kế. Không mã nguồn, DB, test, lệnh gọi Codex/model/OpenRouter, shell từ GUI/backend nào bị thay đổi hay chạy bởi tài liệu này. Không dispatch OpenCode. Không thay đổi GĐ1/GĐ2.

Liên quan: `T531-openrouter-draft-flagged-terms.md` (v8, mục 9, 15b, 17); `T531-qa-checklist.md` (C14–C21).

---

## 0. Phân loại và ranh giới

| Khái niệm | Vị trí | Ghi chú |
|---|---|---|
| `pilot_free` tự động | Runtime, chỉ OpenRouter Free | Không gọi Codex. |
| Codex vòng 2/3 | Người vận hành kích hoạt theo từng ID, ngoài GUI | Gói subscription, không phải API. |
| `production_paid` | Profile riêng, sau này | Không nhầm với Codex vòng 2/3. |

---

## 1. Eligibility, lineage và máy trạng thái

### 1.1 Ba khái niệm tách biệt (K1)

| Khái niệm | Ai quyết | Vai trò |
|---|---|---|
| Eligibility của đầu vào D | Hệ thống | Cho phép tạo gói. Không phải B7. |
| Quyết định B7 trên bản nháp | Admin (server, H2) | Chấp nhận hoặc từ chối bản nháp làm kết quả. |
| Quyết định B9 trên thuật ngữ | Admin (server, H2) | Hai loại theo mục 1.4. |

### 1.2 Điều kiện `eligible_for_refinement` của D

Tất cả phải đúng:
1. Hồ sơ nguồn đạt (mục 6).
2. Chính sách xuất đạt (mục 9).
3. `coverage_state` = `partial` và quét hoàn tất (mục 5). `unverified` → không đủ điều kiện.
4. Mọi lần xuất hiện được phát hiện có quyết định B9 bao phủ (mục 1.4), hoặc được xử lý theo `keep_flag` (mục 1.4).
5. Mọi cờ kế thừa của D cha có trạng thái rõ ràng theo mục 10. **Không** yêu cầu B7 chấp nhận D.

### 1.3 Chuỗi chính

```
[D cha] bản nháp bất biến (round r)
   │ eligible_for_refinement
   ▼
[P] prepared — gói bất biến; outbound đã tuần tự hóa (mục 8), hash ghi ở manifest nội bộ (mục 2.2)
   │ người vận hành đưa outbound ra ngoài, chạy Codex NGOÀI hệ thống
   ▼
[S] submitted — kết quả theo codex_return.v1 (mục 4)
   │ bước 1: định dạng và toàn vẹn (mục 2.5, 4)
   │ bước 2: quét xác định và kiểm disposition của cờ (mục 5, 10)
   ▼
[C] candidate D (round r+1, parent = D cha) — bất biến, mang cờ hiện có
   ▼
[A] awaiting_admin — chờ B7. Không PASS tự động. Không duyệt được nếu còn cờ chưa giải quyết.
```

Nhánh dừng:

| Trạng thái | Khi nào |
|---|---|
| `blocked_ineligible` | Không đạt mục 1.2 (kể cả `unverified`, `keep_flag` chưa được phép) |
| `blocked_policy_export` | Thiếu bản ghi chính sách xuất (mục 9) |
| `blocked_identity` | Thiếu H2 cho artifact thật |
| `error` | Lỗi kỹ thuật |
| `cancelled` | Hủy sau `prepared` |
| `rejected_format` | Vi phạm schema, profile, kích thước, mã hóa, chuẩn hóa, trường lạ, thuộc tính attestation |
| `rejected_integrity` | Gói, sub-hash, phạm vi disposition, hoặc tập cờ không khớp |
| `rejected_policy_withdrawn` | Quyết định B9 đã dùng trong gói bị rút trước khi nộp |

Bất biến: không ghi đè bản cha. Mọi ứng viên là dòng mới.

### 1.4 Hai loại quyết định B9 (K13)

| Loại | Ý nghĩa | Trường | Hành vi |
|---|---|---|---|
| `approved_rendering` | Admin duyệt một cách dịch cho một Hán trong phạm vi | `han`, `approved_rendering`, `entity_ref`, `context_scope`, `coverage[]` | Cho phép tinh chỉnh; kiểm rendering. |
| `keep_flag` | Admin quyết định giữ cờ chưa giải quyết. Không phải nghĩa đã duyệt. | `han`, `entity_ref`, `context_scope`, `coverage[]`, `keep_flag_reason` (nội bộ) | Mặc định chặn gói (`KEEP_FLAG_UNRESOLVED`). Chỉ mang theo ở chế độ carry nếu D7 cho phép. |

`keep_flag` không có `approved_rendering`. Không được diễn giải là nghĩa đã duyệt.

### 1.5 Lineage và vòng (K3)

- `base_draft_id` là cha trực tiếp. `lineage_root_id` là gốc. `round = parent.round + 1`.
- Không khớp → `rejected_integrity`.

### 1.6 B9 sinh ra sau khi gói được chuẩn bị (K18)

- Quyết định B9 tạo sau `prepared` **không** nằm trong gói đó. Không có backfill.
- Để dùng quyết định mới, phải tạo **gói mới** (mới `package_id`, mới snapshot). Gói cũ không được cập nhật.
- Mục đích: không cho phép một lựa chọn của Codex trông như đã được duyệt khi lựa chọn đó được đưa ra trước quyết định.

---

## 2. Gói: sub-artifact, profile và hash (K8, K12, K19, K22)

### 2.1 Hai loại blob

| Loại | Nội dung | Gửi ra ngoài? |
|---|---|---|
| Audit blob (nội bộ) | Snapshot đầy đủ, `approver_ref`, `decided_at`, `keep_flag_reason`, `operator_ref`, lý do, ID nội bộ | **Không bao giờ** |
| Outbound blob | Chỉ các trường theo allowlist mục 8.1 | Có, qua người vận hành |

Mọi blob đều lưu dưới dạng **byte chuẩn tắc** theo profile `t531-jcs-v1` (mục 2.3) và được hash theo byte.

### 2.2 Sub-artifact nội bộ và manifest

| Sub-artifact | Nội dung | Hash |
|---|---|---|
| `source_snapshot` | `source_version`, `segments[]` | `source_hash` |
| `base_draft_snapshot` | `draft_id`, `round`, `segments[]` | `base_draft_hash` |
| `term_decision_snapshot` | Mỗi quyết định theo mục 1.4 cùng `decision_id`, `decision_hash`, `status_at_creation`, `approver_ref`, `approved_at` | `term_decision_set_hash` |
| `flag_snapshot` | Cờ kế thừa đông lạnh (mục 10) | `flag_snapshot_hash` |
| `scan_snapshot` | Thông tin quét (mục 5.1) | `scan_snapshot_hash` |
| `rules_snapshot` | Quy tắc `active` đầy đủ | `rules_snapshot_hash` |
| `glossary_used_snapshot` | Mục glossary đã dùng | `glossary_used_hash` |
| `export_policy_record` | Mục 9 | `export_policy_hash` |
| `prompt_template` | Văn bản đầy đủ, id, version | `prompt_template_hash` |
| `outbound_payload` | Đối tượng theo allowlist 8.1 | `outbound_payload_hash` (lưu trong manifest, **không** trong payload) |
| `package_manifest` (nội bộ) | Tham chiếu mọi sub-hash ở trên, `package_id`, `canonical_profile`, thời điểm, identity nội bộ | `package_hash` |

Quy tắc không tự tham chiếu (K19):
- `outbound_payload` **không chứa** `outbound_payload_hash`, `package_hash`, hay bất kỳ hash nào tính từ chính nó hoặc từ manifest.
- `outbound_payload_hash` = SHA-256 trên đúng các byte của `outbound_payload`. Giá trị này được ghi trong `package_manifest` (nội bộ).
- `package_hash` = SHA-256 trên byte của `package_manifest`. Manifest chứa `outbound_payload_hash`, nên không có vòng tròn: payload không tham chiếu manifest.
- Người vận hành nhận `package_id` trong outbound. `package_hash` hiện cho người vận hành ở giao diện nội bộ (U2), **không** nằm trong outbound, và phải được echo trong kết quả trả về.

### 2.3 Profile chuẩn hóa `t531-jcs-v1` (K22)

Tên profile cố định: **`t531-jcs-v1`**. Đây là profile tùy chỉnh, **không phải** RFC 8785 thuần. Khác biệt có chủ đích: chỉ số nguyên, bắt buộc NFC, từ chối CR/BOM và khóa trùng.

Thuật toán theo byte (mô tả đủ để cài đặt không mơ hồ):

1. **Đầu vào:** chuỗi byte.
   - Phải là UTF-8 hợp lệ, không BOM (EF BB BF ở đầu là lỗi).
   - Không được chứa byte 0x0D (CR) ở bất kỳ đâu.
   - Mọi chuỗi (kể cả khóa) phải NFC; NFD → lỗi.
   - Không có ký tự thay thế đơn lẻ (lone surrogate).
2. **Mô hình dữ liệu** (chỉ các loại sau):
   - object (khóa là chuỗi),
   - array,
   - string,
   - boolean `true` / `false`,
   - integer thập phân: không dấu `+`, không số 0 đứng đầu (trừ số 0 đơn), không `-0`, |n| ≤ 2^53 − 1.
   - **Không** có `null`, không có số thực (có dấu chấm, mũ, hoặc ngoài khoảng integer). Vi phạm → lỗi.
3. **Khóa trùng** trong bất kỳ object nào (ở mọi cấp) → lỗi.
4. **Tuần tự hóa:**
   - Object: các thành viên sắp theo khóa, so sánh theo **đơn vị mã UTF-16** của khóa.
   - Không có khoảng trắng giữa các token.
   - String: viết trong dấu nháy kép; chỉ escape `"` thành `\"`, `\` thành `\\`, và mọi ký tự U+0000–U+001F. Các ký tự U+0008, U+0009, U+000A, U+000C, U+000D được viết dạng ngắn tương ứng (`\b`, `\t`, `\n`, `\f`, `\r`), **nhưng** U+000D không bao giờ xuất hiện vì đã bị từ chối ở bước 1. Các ký tự control khác dạng `\u00xx` chữ thường. Mọi ký tự khác viết nguyên dạng UTF-8.
   - Array: giữ thứ tự.
   - Boolean: `true` / `false`. Integer: thập phân.
5. **Đầu ra:** byte UTF-8 của chuỗi đã tuần tự hóa. Không có byte kết thúc thêm (không newline).
6. **Hash:** SHA-256 trên đầu ra của bước 5, viết hex chữ thường.
7. **Nhận dạng:** mỗi payload và manifest có trường `canonical_profile` = `"t531-jcs-v1"`. Trường này nằm trong byte được hash. Kết quả trả về có `canonical_profile` phải khớp, nếu không → `FORMAT_PROFILE`.

Quy tắc an toàn: hash chỉ tính trên **byte chuẩn tắc đã tuần tự hóa và lưu**. Không hash đối tượng đã parse. Tuần tự hóa lại đối tượng đã parse từ chính byte đó phải cho byte giống hệt, nếu không là lỗi.

Quyết định D5 của Admin: chấp nhận `t531-jcs-v1` như profile duy nhất (hoặc chọn profile khác, có định nghĩa tương đương). **Code không được bắt đầu khi chưa chọn profile.**

### 2.4 Golden vector (bắt buộc, theo `t531-jcs-v1`)

| Mã | Đầu vào (mô tả) | Kết quả |
|---|---|---|
| G1 | Object `{"b":2,"a":1}` | Byte: `{"a":1,"b":2}` |
| G2 | Chuỗi tiếng Việt NFC: "Mã" với `ã` là U+00E3 | Byte: UTF-8 của U+00E3 nguyên dạng; hash cố định (ghi trong fixture) |
| G3 | Hán + ký tự kết hợp: U+99AC (馬) theo sau U+0301 | Byte: UTF-8 của cả hai, nguyên dạng; chấp nhận; hash cố định |
| G4 | Tiếng Việt NFD: `a` + U+0303 thay cho U+00E3 | Lỗi `FORMAT_CANONICAL` |
| G5 | Số thực `1.5` | Lỗi `FORMAT_NUMBER` |
| G6 | Khóa trùng `{"a":1,"a":2}` | Lỗi `FORMAT_DUPLICATE_KEY` |
| G7 | Chứa byte CR | Lỗi `FORMAT_CANONICAL` |
| G8 | Payload không tự tham chiếu: `outbound_payload` không có trường nào chứa `outbound_payload_hash`, `package_hash` hay manifest | Kiểm bằng test: không tồn tại khóa cấm; hash trong manifest khớp hash tính lại trên đúng byte payload |

Hash cụ thể của G2 và G3 được ghi trong fixture khi triển khai. Tài liệu không ghi giá trị hash để tránh sai sót.

### 2.5 Danh tính người vận hành (K4)

- Artifact thật cần H2. Không có H2 → `blocked_identity`.
- Trước H2: chỉ bản xem trước không lưu, nhãn `unverified`, không có `package_id` hiệu lực.

### 2.6 Kiểm toàn vẹn khi nộp (K2)

Kiểm `package_id`; `package_hash` (echo từ người vận hành) khớp manifest; mọi sub-hash khớp blob; render lại outbound từ blob và so `outbound_payload_hash`; mọi `decision_id` được dùng còn `active` (nếu không: `rejected_policy_withdrawn`); tập cờ khớp (mục 10).

---

## 3. Provenance phiên đăng ký (K5, K20)

| Trường | Quy tắc |
|---|---|
| `client_kind` | Cố định `codex_subscription_session` |
| `package_id`, `package_hash` | Bắt buộc, khớp |
| `operator_session_reference` | Chuỗi người vận hành nhập; server chỉ kiểm định dạng và trùng lặp |
| `operator_attestation` | **Phải là JSON boolean `true` đúng nghĩa** (K20). Thiếu, `false`, chuỗi `"true"`, số `1`, hay kiểu khác → `rejected_format` với `FORMAT_ATTESTATION`, **trước khi tạo D**. |
| `result_hash` | SHA-256 trên byte chuẩn tắc của payload nộp (`t531-jcs-v1`) |
| `verification_status` | Cố định `unverified_operator_attestation` |

Ghi chú: đây là xác nhận vận hành do người dùng khai, không phải bằng chứng máy chủ.

---

## 4. Schema nhập `codex_return.v1` (K6, K10, K20, K21, K22)

### 4.1 Cấu trúc

- Đối tượng gốc, `canonical_profile` = `"t531-jcs-v1"`, UTF-8, không BOM, theo mục 2.3.
- Bắt buộc: `schema_version` = `codex_return.v1`, `canonical_profile`, `package_id`, `package_hash`, `base_draft_hash`, `source_hash`, `segments[]`, `operator_attestation` (boolean `true`), `operator_session_reference`, `flag_dispositions[]`.
- `segments[]`: đủ mọi segment của nguồn; không thừa; không trùng; mỗi phần tử `{segment_id, text}`.
- Trường lạ ở bất kỳ mức nào → `FORMAT_UNKNOWN_FIELD`. `schema_version` hoặc `canonical_profile` không biết → `FORMAT_VERSION` / `FORMAT_PROFILE`.
- `result_hash` do server tính.
- Không đính kèm tệp. HTML escape. Kích thước tối đa: đề xuất 256 KiB (D2, chưa chốt).

### 4.2 Mã lỗi

`INTEGRITY_PACKAGE_ID`, `INTEGRITY_PACKAGE_HASH`, `INTEGRITY_SUBHASH`, `FORMAT_VERSION`, `FORMAT_PROFILE`, `FORMAT_UNKNOWN_FIELD`, `FORMAT_OVERSIZE`, `FORMAT_ENCODING`, `FORMAT_CANONICAL`, `FORMAT_DUPLICATE_KEY`, `FORMAT_NUMBER`, `FORMAT_ATTESTATION`, `FORMAT_SEGMENT_SET`, `FLAG_DISPOSITION_UNKNOWN`, `FLAG_DISPOSITION_DUPLICATE`, `FLAG_DISPOSITION_FIELDS`, `FLAG_DISPOSITION_TYPE`, `FLAG_DROPPED`, `FLAG_RESOLUTION_INVALID`, `POLICY_WITHDRAWN`, `POLICY_EXPORT`.

---

## 5. Quét xác định và trạng thái phạm vi (K10, K14)

### 5.1 `scan_snapshot`

| Trường | Ý nghĩa |
|---|---|
| `coverage_state` | `partial` hoặc `unverified`. Không có `full`. |
| `scanner_id`, `scanner_version`, `scanner_rule_hash` | Định danh bộ quét |
| `sources_scanned[]` | `source_hash` và các `segment_id` |
| `known_detection_limits[]` | Giới hạn đã biết (gaiji bị loại, ký tự hiếm, tên ngoài glossary, Hán ngoài bảng) |
| `scan_outcome` | `{status: completed \| error \| not_run, flagged_spans_count, unresolved_count, error_code?}` |

### 5.2 Phân loại

- `error` hoặc `not_run` → `unverified`.
- `completed` có giới hạn đã biết → `partial`.
- Không bao giờ `full`. `unverified` không được mô tả là sẵn sàng.

### 5.3 Quét sau nộp

Sau định dạng và toàn vẹn, server quét lại xác định (không model, không tin cờ khai): Hán trong nguồn; phạm vi B9; rendering đã duyệt có trong đúng segment (`MISSING_APPROVED_RENDERING`); Hán lạ (`INTRODUCED_UNAPPROVED_HAN`); vị trí không thấy (`UNLOCATED_TERM`); quy tắc tự động được.

Cờ nội dung lưu bền thành `unresolved_flag`. Không duyệt B7 khi còn cờ chưa giải quyết.

---

## 6. Hồ sơ nguồn (K7)

`person_dila_round23`: bắt buộc `person_id`, `name_zh`, văn bản Hán chia được segment, không gaiji/PUA/lỗi giải mã. Tùy chọn (cảnh báo): `alt_names`, `listbibl`, `works`, `relations`, `dynasty`, `place`, `bio_extensive`.

---

## 7. Withdrawal sau khi D tồn tại (K11)

- D giữ nguyên.
- Trạng thái hiện hành (view): `TERM_DECISION_WITHDRAWN_AFTER_CREATION`.
- B7 vô hiệu đến khi Admin ghi `revalidation_decision` (server).
- Gói mới dùng B9 hiện hành.

---

## 8. Output minimization và allowlist (K15, K19)

### 8.1 Allowlist của `outbound_payload`

| Khóa | Nội dung |
|---|---|
| `schema` | `codex_outbound.v1` |
| `canonical_profile` | `t531-jcs-v1` |
| `package_id` | Định danh gói. **Không** có `package_hash`, `outbound_payload_hash`, hay hash nào khác. |
| `source` | `segments[]` (`segment_id`, `text`) |
| `base_draft` | `round`, `segments[]` (`segment_id`, `text`). **Không** có `draft_hash` (hash không được đưa ra ngoài trong payload). |
| `approved_renderings[]` | `han`, `rendering`, `segment_id`, `span` (chỉ `approved_rendering` trong gói) |
| `preserve_flags[]` | `flag_id`, `han`, `segment_id`, `span`, `instruction` (văn bản cố định) |
| `rules[]` | `rule_code`, `rule_text` (đã đóng băng, liên quan) |
| `prompt_template` | `id`, `version`, `text` |
| `labels` | `client_kind` = `codex_subscription_session` |

### 8.2 Cấm gửi ra ngoài

Không bao giờ: `operator_ref`, `approver_ref`, mọi định danh Admin, `keep_flag_reason`, lý do quyết định, thời điểm duyệt nội bộ, token/cookie/khóa/header, trường nguồn ngoài hồ sơ, transcript, và mọi hash.

### 8.3 Ca kiểm allowlist

Bộ kiểm chỉ cho phép khóa thuộc allowlist. Khóa lạ hoặc hash trong payload → từ chối, không tạo outbound.

---

## 9. Chính sách xuất (K16)

- Đây là kiểm soát tiền xuất có ghi nhận, không phải tuyên bố về quyền của DILA.
- `export_policy_record`: `source_profile_id`, `policy_decision` ∈ {`allowed_external_processing`, `blocked_pending_policy`}, `scope` = `external_codex_subscription`, `decided_by` (server), `decided_at`, `reason`.
- Thiếu bản ghi `allowed_external_processing` cho đúng hồ sơ và phạm vi → `blocked_policy_export` trước khi tạo outbound.
- Ai được ghi bản ghi này: D8.

---

## 10. Cờ kế thừa và vòng 3 (K17, K18, K21)

### 10.1 Trạng thái thiết kế và D9

- **Mặc định đề xuất của tài liệu:** vòng 3 là remediation có điều kiện (mục 10.2).
- **Không có hành vi runtime nào** cho vòng 3 cho đến khi Admin chọn D9. Trong khi D9 chưa chốt, hệ thống không tạo gói vòng 3.
- D9 có hai lựa chọn: (a) remediation có điều kiện (mặc định đề xuất); (b) chặn vòng 3 cho đến khi mọi cờ được giải quyết.

### 10.2 Remediation (đề xuất, chờ D9)

- `flag_snapshot` đông lạnh toàn bộ cờ chưa giải quyết của D cha, đưa vào `preserve_flags[]` của outbound.
- Kết quả phải có `flag_dispositions[]`.

### 10.3 Schema `flag_dispositions[]` (K21, đóng)

Mỗi phần tử là một trong ba dạng, **không có trường nào khác**:

| `disposition` | Trường được phép | Ghi chú |
|---|---|---|
| `resolved` | `flag_id`, `disposition`, `decision_id`, `decision_hash` | Phải thỏa mục 10.4 |
| `preserved` | `flag_id`, `disposition` | Giữ nguyên cờ |
| `reflagged` | `flag_id`, `disposition`, `new_code`, `segment_id`, `span` | Cờ mới liên kết cờ cũ |

Quy tắc đóng:
- `disposition` ngoài ba giá trị → `FLAG_DISPOSITION_TYPE`.
- Trường thừa hoặc thiếu trong một mục → `FLAG_DISPOSITION_FIELDS`.
- `flag_id` trùng trong danh sách → `FLAG_DISPOSITION_DUPLICATE`.
- `flag_id` không có trong `flag_snapshot` → `FLAG_DISPOSITION_UNKNOWN`.
- **Đẳng thức tập hợp:** tập `flag_id` của kết quả phải bằng đúng tập `flag_id` của `flag_snapshot`. Thiếu bất kỳ cờ nào → `FLAG_DROPPED`. Dư → `FLAG_DISPOSITION_UNKNOWN`.

### 10.4 `resolved` phải tham chiếu quyết định hợp lệ trong gói (K18)

Một `resolved` chỉ hợp lệ khi **tất cả** đúng:
1. `decision_id` có trong `term_decision_snapshot` của **chính gói đó**.
2. Quyết định đó là `approved_rendering` (không bao giờ là `keep_flag`).
3. `decision_hash` khớp bản snapshot.
4. Phạm vi (`entity_ref`, `context_scope`, `coverage[]`) bao phủ đúng vị trí của cờ.
5. Quyết định còn `active` tại thời điểm nộp.

Vi phạm 1, 2, 3, 4 → `FLAG_RESOLUTION_INVALID`. Vi phạm 5 → `POLICY_WITHDRAWN`. Trong cả hai trường hợp **không** coi cờ là đã giải quyết; nộp bị từ chối, không tạo D.

Quyết định B9 tạo sau khi gói được chuẩn bị không được chấp nhận trong gói đó (mục 1.6). Không có backfill.

---

## 11. Giao diện (UI)

| # | Màn hình | Hành động | Thông báo |
|---|---|---|---|
| U1 | Kiểm tra đủ điều kiện | Kiểm mục 1.2 | Lý do từng điều kiện. `unverified`: "Chưa xác minh phạm vi thuật ngữ: không thể coi là sẵn sàng." `partial`: "Đã quét có giới hạn: [danh sách]. Không đảm bảo đã phát hiện mọi thuật ngữ." |
| U2 | Xem và xuất gói | Sao chép/xuất outbound. Hiển thị `package_id` và `package_hash` (nội bộ, để echo). | Không hiển thị mục nội bộ. |
| U3 | Nhập tham chiếu và xác nhận | `operator_session_reference`; checkbox xác nhận | "Phải xác nhận đã chạy ngoài hệ thống." |
| U4 | Nộp kết quả | Dán/tải JSON | Lỗi có mã. Ví dụ: "FLAG_RESOLUTION_INVALID: quyết định không nằm trong gói này." |
| U5 | So sánh và cờ | Nguồn, cha, con; cờ; cờ kế thừa; cờ rút B9 | Escape mọi nội dung. |
| U6 | Quyết định Admin | B7 chấp nhận/từ chối; revalidation | Vô hiệu nếu còn cờ chưa giải quyết, có cờ rút B9 chưa xác nhận, hoặc thiếu H2. Không PASS tự động. |

Không có nút chạy Codex hay CLI.

---

## 12. Lưu trữ

| Bản ghi | Loại |
|---|---|
| `content_blob` (byte chuẩn tắc, profile, theo hash) | Append-only |
| `codex_package` (manifest), `codex_package_event` | Append-only |
| `export_policy_record` | Append-only |
| `codex_return_import` | Append-only |
| `draft_version`, `unresolved_flag`, `flag_disposition` | Append-only |
| `draft_decision` (B7), `revalidation_decision` | Append-only |
| `term_decision` (B9) | Append-only, rút bằng sự kiện |
| `codex_package_status_index` | Mutable, dựng lại được |

Không chọn DDL trước H1.

---

## 13. Kịch bản nghiệm thu và ánh xạ K18–K22

Giữ A1–A42. Thêm:

| Mã | Kịch bản | Kết quả | Ánh xạ |
|---|---|---|---|
| A43 | `resolved` tham chiếu `decision_id` không có trong gói | `FLAG_RESOLUTION_INVALID`; nộp bị từ chối, không tạo D | K18 |
| A44 | `resolved` tham chiếu quyết định đã có trong gói nhưng bị rút trước khi nộp | `POLICY_WITHDRAWN`; không tạo D | K18 |
| A45 | `resolved` tham chiếu quyết định B9 tạo **sau** khi gói được chuẩn bị | `FLAG_RESOLUTION_INVALID`; không backfill; cần gói mới để dùng quyết định đó | K18 |
| A46 | Kiểm payload: `outbound_payload` không chứa `outbound_payload_hash`, `package_hash`, hay hash nào; hash manifest khớp hash tính lại trên đúng byte payload | Pass; mọi hash có giá trị xác định, không vòng tròn | K19 |
| A47 | Kết quả có `operator_attestation` = `false`, `"true"`, `1`, hoặc thiếu | `FORMAT_ATTESTATION`, từ chối trước khi tạo D | K20 |
| A48 | `flag_dispositions` có giá trị `disposition` không biết | `FLAG_DISPOSITION_TYPE` | K21 |
| A49 | Hai mục cùng `flag_id` | `FLAG_DISPOSITION_DUPLICATE` | K21 |
| A50 | Mục có `flag_id` không có trong `flag_snapshot` | `FLAG_DISPOSITION_UNKNOWN` | K21 |
| A51 | Thiếu một `flag_id` của snapshot | `FLAG_DROPPED` (đẳng thức tập hợp) | K21 |
| A52 | Mục `preserved` có thêm trường `new_code` | `FLAG_DISPOSITION_FIELDS` | K21 |
| A53 | Kết quả có `canonical_profile` khác `t531-jcs-v1` | `FORMAT_PROFILE` | K22 |
| A54 | Golden G1–G8 (mục 2.4) | Mỗi vector cho đúng kết quả đã nêu | K22, K19 |

Ghi chú: tất cả ca A1–A42 vẫn áp dụng, kể cả A34–A40 cho remediation, nhưng chỉ có hiệu lực runtime sau khi D9 được chọn.

---

## 14. Quyết định Admin và chưa biết

**Bắt buộc trước khi triển khai**
- D5: chọn profile chuẩn hóa. Đề xuất: `t531-jcs-v1` (mục 2.3). Không có profile được chọn thì không được viết code.
- D9: chọn hành vi vòng 3 (mục 10.1). Đến khi chọn, không có hành vi runtime.

**Quyết định khác**
- D1: nháp cha là cơ sở tinh chỉnh hay tham khảo.
- D2: ngưỡng kích thước (đề xuất 256 KiB).
- D3: chính sách nhánh (một con mở cho một cha).
- D4: mẫu prompt chính thức.
- D6: cờ nào chặn B7; ai xác nhận revalidation.
- D7: có cho carry `keep_flag` không (mặc định: không).
- D8: ai ghi `export_policy_record`.

**Chưa biết**
- U-1: H1. U-2: H2. U-4: cách Codex trả kết quả. U-5: độ đầy đủ nguồn theo ID. U-6: quy tắc tự động kiểm. U-7: giới hạn của bộ quét (cần tài liệu bộ quét).

---

## 15. Mâu thuẫn đã tìm

| # | Mâu thuẫn | Xử lý |
|---|---|---|
| M1–M19 | Các vòng trước | Đã xử lý ở v2–v4 |
| M20 (K18) | Disposition `resolved` cho phép tham chiếu quyết định không thuộc gói | Mục 10.4: phải nằm trong snapshot của gói; B9 mới cần gói mới |
| M21 (K19) | `outbound_payload_hash` nằm trong payload nhưng được định nghĩa là hash của payload | Bỏ khỏi payload; giữ trong manifest (mục 2.2) |
| M22 (K20) | `operator_attestation` chỉ kiểm sự có mặt | Yêu cầu boolean `true` đúng nghĩa (mục 3) |
| M23 (K21) | `flag_dispositions` chưa đóng schema | Schema đóng, đẳng thức tập hợp (mục 10.3) |
| M24 (K22) | "JCS-like RFC 8785" bị gọi là RFC thuần | Đặt tên `t531-jcs-v1`, mô tả thuật toán theo byte (mục 2.3) |
| M25 (QA K9-D9) | D9 vừa được "chọn" trong văn bản vừa để Admin chọn | Sửa: đề xuất mặc định, không có hành vi runtime đến khi Admin chọn (mục 10.1) |

---

## 16. Tự kiểm (self-review) cho vòng QA 5

- [x] K18: `resolved` chỉ tham chiếu quyết định trong gói, `approved_rendering`, khớp hash, phạm vi, còn active; B9 mới cần gói mới; có A43–A45.
- [x] K19: không có vòng tròn hash; `outbound_payload_hash` nằm trong manifest; có A46.
- [x] K20: attestation boolean `true` đúng nghĩa; từ chối trước khi tạo D; có A47.
- [x] K21: schema đóng; ba dạng disposition; lỗi có mã; đẳng thức tập hợp; có A48–A52.
- [x] K22: tên `t531-jcs-v1`; thuật toán theo byte; `canonical_profile` trong byte được hash; golden G1–G8; có A53–A54.
- [x] D9: đề xuất mặc định nêu rõ, không có hành vi runtime đến khi Admin chọn.
- [x] Giữ K1–K17 và các điều: không GUI CLI; append-only; không bí mật; rút B9; B7 chỉ Admin.
- [ ] Chờ Codex QA vòng 5. Không ghi là QA-approved.

**Trạng thái:** ĐỀ XUẤT v5. Chưa QA-approved. Không triển khai khi D5 hoặc D9 chưa chốt.

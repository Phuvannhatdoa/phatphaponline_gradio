# Báo cáo — QA7: quy tắc "người khác" theo CHỦ KHOÁ (wt/t-person-approve, 2026-11-19)

Phạm vi: chỉ sửa trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply`/`--revert` trên DB thật
(worktree không có `data/lineage.db`), không chạy `dila_translate`, không đổi
`people.source_origin`.

Backup trước khi sửa: `docs/sessions/2026-11-19/{app.py,canonical_lock.py}.bak-qa7-fix`.

## 1. File:dòng đã sửa

### `daoanh/canonical_lock.py` — `simulate_write_lock_impact`

- `_snapshot()` (~dòng 402-423): lưu thêm `match.canonical_id` (chủ khoá thật
  — dila_id/person_id của nguồn đang LOCK, vd `vn_person_authority.dila_id`,
  `person_name_correction.person_id`, `name_vi_map.dila_id`) vào snapshot
  `before`/`after`, thay vì chỉ `(is_locked, canonical_value, authority_source)`.
- Vòng lặp tính `affected`/`self_locked` (~dòng 439-480): đổi tiêu chí "người
  khác" từ `SELECT id FROM people WHERE name_zh=? AND id != exclude` (so khớp
  VĂN BẢN trong `people.name_zh`) sang **chủ khoá** (`was_owner` = canonical_id
  snapshot trước khi ghi) khác `exclude_person_id`. Chỉ coi là "người khác"
  khi `was_owner` khớp đúng 1 dòng thật trong `people` (an toàn dữ liệu — nếu
  canonical_id là hash `_stable_id` do nguồn thiếu dila_id/person_id thật thì
  không bịa ra 1 "người khác" không tồn tại). `peers` giờ luôn là `[{id, name_vi}]`
  của đúng 1 chủ khoá (không còn dò toàn bảng `people`).

### `daoanh/app.py` — `_t360_resolve_person_name_vi_source` (badge reload)

- Nhánh ưu tiên 0 (name_vi_map của chính người này, ~dòng 7189-7218): khi có
  dòng đã duyệt (`approved_by` thật) nhưng `guard_locks_name` KHÔNG khoá được,
  trả thẳng `("Đã lưu, chưa khóa guard", 0.7, "yellow")` — KHÔNG rơi tiếp
  xuống `person_display_names`/`vn_person_authority` (trước đây rơi xuống có
  thể trả xanh sai — ca C09 — hoặc xám "ZQ tự động" sai).
- Nhánh ưu tiên 2 `vn_person_authority` (~dòng 7245-7275): `status='verified'`
  CHỈ được coi là xanh khi `vn_person_authority.name_vi` TRÙNG ĐÚNG
  `people.name_vi` đang hiển thị; lệch thì hạ xuống mức `'pending'` (không xanh).

Không sửa `admin/person.html` (đã đúng yêu cầu D từ lượt QA6 — xem mục 4) và
không sửa `_t_person_approve_write_name_vi`/API contract response shape.

## 2. Root cause đã xác minh

`simulate_write_lock_impact` cũ suy "người khác" bằng cách tìm `people.name_zh
= <chuỗi Hán đang xét>` — SAI khi chủ khoá B khoá chuỗi Hán đó qua 1 nguồn
authority riêng (`vn_person_authority`, `person_name_correction`,
`name_vi_map`) mà **B không có chuỗi Hán đó trong cột `people.name_zh` của
chính B** (ví dụ B khoá 1 alias/biến thể Hán khác với Hán danh chính của B).
Khi đó dò `people.name_zh` trả rỗng → rơi nhầm vào `self_locked` → app.py hiện
sai câu "khoá bởi nguồn riêng của chính người này" (200) thay vì 409 nêu đúng
B. Đã xác nhận bằng cách chạy lại test E1/C10b trên BẢN CŨ (canonical_lock.py
trước fix) — cả 2 case trả **200 sai** với đúng câu thông báo sai này; chạy
lại trên bản ĐÃ FIX — cả 2 trả **409 đúng, nêu đúng B** (xem mục 3).

## 3. Thay đổi data/API trước → sau

| | Trước | Sau |
|--|-------|-----|
| Tiêu chí "người khác" | `people.name_zh = v` (so văn bản) | chủ khoá = `canonical_id` của entry LOCKED trước khi ghi (dila_id/person_id thật từ nguồn authority) |
| Ca B khoá qua alias không có trong `people.name_zh` của B | Bỏ lỡ → 200 sai, báo nhầm "nguồn riêng của chính người này" | 409 đúng, `affected` nêu đúng B |
| Badge reload, có dòng tự duyệt nhưng CONFLICT | Rơi tiếp xuống `vn_person_authority`/fallback → có thể xanh hoặc xám sai | Vàng "Đã lưu, chưa khóa guard" (0.7) — khớp đúng badge lúc lưu |
| `vn_person_authority.verified` | Luôn xanh nếu status=verified | Chỉ xanh khi `name_vi` khớp `people.name_vi` hiện tại |

## 4. Kết quả test

### 4.1. py_compile + bộ test sẵn có (không regression)

```
python -m py_compile app.py canonical_lock.py          -> COMPILE_OK
python -m pytest tests/test_t166_canonical_lock.py -q   -> 18 passed
python -X utf8 tests/test_t170_person_classify.py       -> 17 PASS · 0 FAIL
python -X utf8 tests/test_t170_verify_pipeline.py       -> 15 PASS · 0 FAIL
node --check (JS trích từ admin/person.html)            -> OK (không sửa file này)
```

### 4.2. Harness mới — gọi THẬT `api_admin_save_person_name_vi` qua Flask
`test_client`, SQLite tạm trong scratchpad (schema subset khớp `data/lineage.db`:
`people`, `name_vi_map`, `vn_person_authority`, `person_name_correction`,
`person_display_names`, `translation_glossary`, `namevi_map_places`,
`canonical_decision`, `places_dila`, `person_hanviet_debug`), override
`app.verify_session`/`app._t427_session_email`, đổi `app.DB_PATH` sang file
tạm mỗi ca. Script: scratchpad phiên này, `qa7/test_qa7.py`.

| Ca | Kỳ vọng | Thực tế | Khớp |
|---|---|---|---|
| X1 (A020 tự sửa, không peer) | 200 | HTTP 200, `approved=true` | ✅ |
| C10 (2 dòng name_vi_map conflict) | 200, `approved=false` | HTTP 200, `approved=false`, CONFLICT đúng | ✅ |
| C10b (chủ khoá B qua `name_vi_map`, B KHÔNG có chữ Hán đó trong `people.name_zh`) | 409, affected có B | HTTP 409, `affected=[{id:C10bB, name_vi_locked:"Cổ Đức B"}]` | ✅ |
| C09 (chủ là chính A009 qua `vn_person_authority`) | 200, `approved=false`, vàng cả 2 lúc | HTTP 200 `approved=false` lúc lưu (vàng); gọi lại `_t360_resolve_person_name_vi_source` → `("Đã lưu, chưa khóa guard", 0.7, "yellow")` — khớp | ✅ |
| A040333 (chủ là chính mình qua `person_name_correction`) | 200, `approved=false` | HTTP 200, `approved=false`, warning đúng nguồn | ✅ |
| C08 (B008) | 409, `name_vi_locked="Liễu Nhiên"` | HTTP 409, `affected=[{id:B008, name_vi_locked:"Liễu Nhiên"}]`, DB không đổi | ✅ |
| C03/S2 (C777) | 409 | HTTP 409, `affected=[{id:C777, name_vi_locked:"Tuệ Viễn"}]`, DB không đổi | ✅ |
| **E1 (A021260 vs chủ A004146)** | 409 có A004146 | HTTP 409, `affected=[{id:A004146, name_vi_locked:"Phương Hội"}]`, DB không đổi | ✅ |
| C01 (người mới, name_zh duy nhất) | 200, `approved=true` | HTTP 200, `approved=true` | ✅ |
| C02 (name_zh 1 chữ) | 200, `approved=false` | HTTP 200, `approved=false` | ✅ |
| Tên không dấu | 200, `approved=false` | HTTP 200, `approved=false` | ✅ |
| B chưa khoá (CANDIDATE, không approved_by) | 200, không chặn | HTTP 200, `approved=true` (R005 chưa từng LOCKED nên không ai mất gì) | ✅ |

**29/29 assertion PASS** (12 ca, nhiều assertion/ca). Mọi ca 409 (C10b, C08,
C03/S2, E1) đều verify DB `iterdump()` trước/sau giống tuyệt đối.

### 4.3. Chứng minh fix có tác dụng (chạy lại trên bản TRƯỚC fix)

Copy tạm bản `canonical_lock.py.bak-qa7-fix` (TRƯỚC fix) đè lên, chạy lại
đúng harness: **C10b và E1 FAIL** — cả 2 trả HTTP 200 (thay vì 409 đúng) với
đúng câu sai "Tên này đang bị khoá bởi nguồn riêng của chính người này
(vn_person_authority.verified = ...)" dù chủ khoá thật là người KHÁC — đúng
root cause mô tả ở mục 2. Đã khôi phục lại bản đã fix ngay sau đó (diff lại =
0 so với bản fix, xác nhận không có sai lệch khi khôi phục), chạy lại harness
→ **29/29 PASS**.

### 4.4. Mục D — không đổi các quy tắc đã đạt

- `approved=true` vẫn chỉ khi `build_canonical_lock` khoá đúng tên (không đổi
  `guard_locks_name`).
- `ROLLBACK` khi 409: `simulate_write_lock_impact` vẫn tự `ROLLBACK TO
  SAVEPOINT` trong mọi trường hợp (không sửa phần này) — xác nhận lại bằng
  DB `iterdump()` bằng nhau ở mọi ca 409 (mục 4.2).
- `admin/person.html`: đọc lại `saveNameEdit()` (dòng ~878-945) — nhánh
  `affected` non-empty hiện danh sách, nhánh `affected` rỗng có câu riêng
  ("Không lưu được: tên này đang bị khoá bởi nguồn của chính người này..."),
  cả 2 nhánh lỗi đều `return` trước `cancelNameEdit()` (khối sửa tên không bị
  đóng). Không cần sửa gì — contract response (`affected: [{id, name_vi_locked,
  name_zh}]`) không đổi hình dạng.

## 5. Chưa kiểm chứng được

1. Chưa test qua browser/click thật trên `person.html` hay HTTP với session
   thật (server Flask + `data/lineage.db` thật không chạy trong worktree này
   — đúng phạm vi "chỉ làm trong worktree").
2. Chưa chạy trên `data/lineage.db` thật — toàn bộ test ở mục 4 dùng SQLite
   tạm trong scratchpad, schema subset tự dựng theo đúng cột `app.py`/
   `canonical_lock.py` dùng (không suy đoán).
3. Ca "C10b" trong yêu cầu không có mô tả setup chi tiết — em tự dựng (chủ
   khoá B qua `name_vi_map.final+approved`, B không có chữ Hán đó trong
   `people.name_zh`) để kiểm đúng Ý NGHĨA quy tắc A qua 1 nguồn khác với E1
   (E1 dùng `vn_person_authority`, C10b dùng `name_vi_map`) — nếu Admin có
   case cụ thể khác với tên "C10b", cần cung cấp lại ID thật để kiểm đúng.
4. Edge case canonical_id là hash `_stable_id` (nguồn thiếu dila_id/person_id
   thật) — có thêm guard an toàn (chỉ coi là "người khác" khi tìm được đúng 1
   dòng `people` khớp canonical_id) nhưng chưa có case thật trong DB để test
   trực tiếp (xem mục 1, `canonical_lock.py` comment "an toàn dữ liệu").

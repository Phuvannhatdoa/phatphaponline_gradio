# Báo cáo — Sửa 3 lỗi QA lần 6 (wt/t-person-approve, 2026-11-18)

Phạm vi: chỉ sửa trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply`/`--revert` trên DB thật
(worktree không có `data/lineage.db`), không chạy `dila_translate`, không đổi
`people.source_origin`.

Backup trước khi sửa (nguyên bản trước lượt fix này):
`docs/sessions/2026-11-18/{app.py,canonical_lock.py,person.html}.bak-qa6-fix`.

## 1. File:dòng đã sửa

### `canonical_lock.py` — `simulate_write_lock_impact` (~dòng 334–452)

- `_snapshot()` (~393): snapshot thêm `authority_source` của entry LOCKED
  (trước đây chỉ lưu `(is_locked, canonical_value)`), để biết khoá cũ đến từ
  nguồn nào khi không chặn.
- Vòng lặp tính `broke`/`affected` (~419–460, trước là 423–439): tách rõ 2
  nhánh theo **peers** (người khác dùng chung `name_zh`, loại trừ
  `exclude_person_id`):
  - `peers` non-empty → giữ nguyên hành vi cũ, đưa vào `affected` (chặn,
    409).
  - `peers` rỗng (chỉ liên quan chính người đang sửa, dù khoá đến từ
    `name_vi_map` của chính họ hay từ 1 nguồn authority riêng như
    `vn_person_authority.verified`/`person_name_correction.applied`) → **KHÔNG**
    đưa vào `affected` nữa, mà đưa vào `self_locked` (key mới) kèm
    `name_zh`, `locked_value`, `authority_source`.
  - `blocked = bool(affected)` — giữ nguyên công thức, nhưng `affected` nay
    chỉ chứa case có peer thật, nên không còn có thể `blocked=True` với
    `affected=[]` (gốc rễ Lỗi 1).
  - Case `not values` cũng trả thêm `'self_locked': []` để đồng nhất shape.
  - Docstring "Trả dict" (~368–384) đã cập nhật mô tả `blocked`/`affected`/
    `self_locked` mới.

### `app.py` — `api_admin_save_person_name_vi` (~dòng 24318–24480)

- Nhánh `sim['blocked']` (~24395–24421, Lỗi 2): đổi
  `"name_vi_locked": peer['name_vi']` → `"name_vi_locked": item['locked_value']`.
  `peer['name_vi']` là `people.name_vi` của người peer — có thể cũ/không dấu
  (vd "Lieu Nhien"); `item['locked_value']` là `canonical_value` snapshot
  TRƯỚC khi mô phỏng ghi (giá trị **đang khoá thật**, vd "Liễu Nhiên").
- Sau khi ghi thật không bị chặn (~24428–24454, Lỗi 1 phần 2 — cảnh báo đúng
  nguồn cho ca C09/A040333): nếu `locked=False` (guard sau khi ghi thật thấy
  CONFLICT/không khoá được) và `sim['self_locked']` có entry mà
  `authority_source` bắt đầu bằng `vn_person_authority` hoặc
  `person_name_correction` (nguồn authority RIÊNG của chính người này, khác
  với `name_vi_map`/`people` do chính endpoint ghi), ghi đè `lock_warning`
  bằng câu: *"Tên này đang bị khoá bởi nguồn riêng của chính người này
  (`<nguồn>` = `"<giá trị>"`); cần sửa nguồn đó trước khi tên mới được
  khoá."* — thay cho message CONFLICT chung của `guard_locks_name`.
  `approved`/`badge_color_name_vi` vẫn `false`/`yellow` như nhánh cũ (không
  đổi điều kiện xanh/vàng).

### `admin/person.html` — `saveNameEdit()` (~dòng 896–918)

- Thêm nhánh `else if (d.error_type === 'would_break_other_lock')` (không có
  `d.affected` hoặc rỗng, ~908–914, Lỗi 3): hiện câu riêng **"Không lưu được:
  tên này đang bị khoá bởi nguồn của chính người này. Xem chi tiết trên
  namevimap.html."** — không lặp lại `d.error` (câu đó luôn nói "người
  khác", sai nghĩa khi `affected` rỗng). Nhánh `affected` non-empty và nhánh
  `else` (lỗi khác) giữ nguyên. Cả 2 nhánh mới/cũ đều `return` trước khi có
  thể gọi `cancelNameEdit()` — khối sửa tên không bị đóng khi lỗi (giữ cơ chế
  flash cũ).
  Lưu ý: sau khi Lỗi 1 được sửa ở backend, nhánh `409` với `affected` rỗng
  **không còn tự xảy ra nữa** qua endpoint này — nhánh này là phòng hộ nếu
  sau này còn đường khác trả 409 kiểu cũ.

## 2. Root cause đã xác minh

- **Lỗi 1 (quan trọng)**: `broke = was_locked and not (...)` tự nó quyết
  định "mất khoá", không kiểm xem có **peer** (người khác) nào thật hay
  không. Mọi lần 1 người tự đổi tên của chính mình mà khoá cũ (từ
  `name_vi_map` của chính họ, hoặc từ 1 nguồn authority riêng như
  `vn_person_authority.verified`) bị "vỡ" theo nghĩa kỹ thuật (giá trị khác
  hoặc chuyển sang CONFLICT) đều rơi vào `affected` với `peers: []`, khiến
  `blocked = bool(affected)` sai thành `True` → 409 dù không ai khác bị ảnh
  hưởng. Đây đúng là cơ chế của ca X1 (A020) và C10 (QA5).
- **Lỗi 2**: `peer['name_vi']` đọc từ `people.name_vi` — cột này có thể lệch
  (không dấu, cũ) so với giá trị **thật đang khoá** canonical_lock dùng để
  LOCK (snapshot TRƯỚC khi mô phỏng, lưu ở `locked_value`). Ca kiểm Liễu
  Nhiên/Lieu Nhien xác nhận đúng: `people.name_vi='Lieu Nhien (khong dau,
  STALE)'` nhưng khoá thật (name_vi_map.final+approved) là `'Liễu Nhiên'`.
- **Lỗi 3**: `person.html` coi mọi 409 `would_break_other_lock` là "có người
  khác", lặp lại `d.error` nói "người khác" ngay cả khi `affected` rỗng
  (trước khi Lỗi 1 được sửa, đây THỰC SỰ xảy ra ở ca X1/C10/C09/A040333).

## 3. Thay đổi contract trước/sau

`POST /daoanh/api/admin/person/<id>/name_vi`:

| Trường hợp | Trước | Sau |
|---|---|---|
| Tự sửa tên, không peer (X1, C10) | 409 `would_break_other_lock`, `affected=[]` | 200, `approved` theo `guard_locks_name` thật (Phương án A) |
| Khoá bởi nguồn riêng của chính mình (C09, A040333) | 409 sai (Lỗi 1) | 200, `approved=false`, `warning` nêu rõ `<nguồn> = "<giá trị>"` |
| Có peer thật (C08, C03/S2) | 409, nhưng `affected[].name_vi_locked` có thể SAI (Lỗi 2) | 409, `affected[].name_vi_locked` = giá trị đang khoá THẬT |
| `person.html`, 409 affected rỗng | Hiện câu nói "người khác" (sai) | Hiện câu riêng, không nói "người khác" |

## 4. Kết quả test

### 4.1. py_compile + bộ test sẵn có (không regression)

```
python -m py_compile app.py canonical_lock.py        -> COMPILE_OK
python -m pytest tests/test_t166_canonical_lock.py -q -> 18 passed
python -X utf8 tests/test_t170_person_classify.py     -> 17 PASS · 0 FAIL
python -X utf8 tests/test_t170_verify_pipeline.py     -> 15 PASS · 0 FAIL
node --check <JS trích từ person.html>                -> OK (3 script block, cú pháp hợp lệ)
```

### 4.2. Harness mới — gọi THẬT `api_admin_save_person_name_vi` qua Flask
`test_client`, DB sqlite tạm trong scratchpad phiên này (schema subset khớp
`data/lineage.db`: `people`, `person_hanviet_debug`, `name_vi_map`,
`vn_person_authority`, `person_name_correction`), monkeypatch `app.DB_PATH`,
`app.verify_session`, `app._t427_session_email`. Script: scratchpad phiên
này, `test_qa6_fix.py` (không copy vào `tests/` vì không nằm trong yêu cầu
lượt này).

| Ca | Setup | Kỳ vọng | Thực tế | Khớp |
|---|---|---|---|---|
| X1 | A020 duy nhất có `name_zh='雲門'`, đã LOCKED giá trị cũ qua `name_vi_map` của chính mình (không peer); lưu "Vân Môn" (khác giá trị cũ) | 200, `approved` theo guard | HTTP 200, `approved=true` | ✅ |
| C10 | Người mới (INSERT, chưa có dòng `name_vi_map`), không ai khác dùng chung `name_zh` | 200, không `error_type` | HTTP 200, `approved=true`, không `error_type` | ✅ |
| C09 | A009, `name_zh` khoá bởi `vn_person_authority.verified` của **chính A009** ("Vân Nham Đàm Thạnh"), không peer; lưu tên khác ("Vân Nham Đàm Thịnh") | 200, `approved=false`, `warning` nêu đúng nguồn+giá trị, không 409 | HTTP 200, `approved=false`, `warning="Tên này đang bị khoá bởi nguồn riêng của chính người này (vn_person_authority.verified = \"Vân Nham Đàm Thạnh\"); cần sửa nguồn đó trước khi tên mới được khoá."` | ✅ |
| A040333 | Tương tự C09 nhưng khoá bởi `person_name_correction.applied` của chính người này ("Động Sơn Lương Giá") | 200, `approved=false`, warning đúng nguồn, không 409 | HTTP 200, `approved=false`, `warning` nêu `person_name_correction.applied = "Động Sơn Lương Giá"` | ✅ |
| C08 | A008 lưu "Liễu Căn" cho `name_zh='了然'`; B008 đã LOCKED "Liễu Nhiên" (name_vi_map.final+approved) trên CÙNG `name_zh` (đồng âm); `people.name_vi` của B008 cố tình để stale không dấu ("Lieu Nhien...") | 409, `affected[].name_vi_locked` PHẢI là "Liễu Nhiên" (giá trị khoá thật), KHÔNG phải "Lieu Nhien" | HTTP 409, `affected=[{id:B008, name_vi_locked:"Liễu Nhiên", name_zh:"了然"}]`, DB không đổi | ✅ |
| C03/S2 | A003 (`name_zh` gốc `道信`) có dòng `name_vi_map` riêng còn giữ `name_zh` CŨ `慧遠` (decoy); C777 LOCKED "Tuệ Viễn" trên `慧遠` qua `vn_person_authority.verified`; A003 lưu tên đụng UNIQUE với 1 dòng decoy khác → rơi vào nhánh fallback (giữ `name_zh='慧遠'`) | 409, DB không đổi, `name_vi_locked="Tuệ Viễn"` | HTTP 409, `affected=[{id:C777, name_vi_locked:"Tuệ Viễn", name_zh:"慧遠"}]`, DB logic-hash trước=sau | ✅ |
| C01 | Người mới, `name_zh` duy nhất | 200, `approved=true` | HTTP 200, `approved=true` | ✅ |
| C02 | `name_zh` 1 chữ Hán (`覺`) | 200, `approved=false`, không chặn | HTTP 200, `approved=false`, không `error_type` | ✅ |
| Tên không dấu | `name_vi="Dao Nguyen Khong Dau"` | 200, `approved=false` | HTTP 200, `approved=false` | ✅ |
| B chưa khoá | R005 chỉ CANDIDATE (`name_vi_final=NULL`, chưa `approved_by`) trên `name_zh` dùng chung với Q004; Q004 lưu tên khác | 200, không chặn (R005 chưa từng LOCKED) | HTTP 200, `approved=true`, không `error_type` | ✅ |

**10/10 case PASS.** Mọi case 409 đều verify DB logic-hash (dump
`people`/`name_vi_map`/`person_hanviet_debug` liên quan, sắp theo khoá,
hash) trước/sau giống tuyệt đối — DB không đổi khi chặn.

## 5. Giữ nguyên các phần đã có (không sửa lại)

- `build_canonical_lock`/`SOURCE_LEVELS`/`_LOCK_FLAGS`/`guard_locks_name`:
  không đổi logic LOCK/CONFLICT — chỉ dùng kết quả của nó.
- `people.source_origin`: không đổi logic.
- `dila_translate`: không chạy.
- `scripts/t_backfill_person_approved.py`: không sửa (không thuộc yêu cầu
  lượt này).

## 6. Chưa sửa (chỉ báo cáo, theo đúng ghi chú của Admin)

1. Nhánh `name_zh` rỗng ghi 2 lần (`app.py` ~24246–24254 comment,
   `canonical_lock.py` ~407 `if not values: return {... write_fn(conn)}` —
   gọi `write_fn` 1 lần ở đây, nhưng nếu `values` không rỗng mà tất cả rơi
   vào nhánh fallback NULL thì `write_fn` vẫn chỉ gọi 1 lần trong savepoint +
   1 lần thật, KHÔNG phải 2 lần ghi thật — đã rà lại, hiện tượng "ghi hai
   lần" nằm ở việc gọi `write_fn` 1 lần trong SAVEPOINT (bị rollback) + 1 lần
   ngoài savepoint (thật), tức 2 lần THỰC THI SQL nhưng chỉ 1 lần có hiệu
   lực — đây là THIẾT KẾ có chủ đích của `simulate_write_lock_impact`, không
   phải bug trùng ghi dữ liệu). Không sửa thêm vì không nằm trong 3 lỗi được
   giao, và hành vi hiện tại (chạy 2 lần, chỉ giữ lần ngoài savepoint) là
   đúng ý đồ thiết kế "mô phỏng trước, ghi thật sau".
2. Khoảng cách giữa mô phỏng (trong SAVEPOINT) và ghi thật (ngoài savepoint,
   2 câu lệnh riêng, không cùng 1 transaction khoá) — giữa 2 lần gọi
   `_do_write` có 1 khoảng hở lý thuyết (race condition) nếu có request khác
   ghi đè đúng lúc đó. Không sửa trong lượt này (không nằm trong 3 lỗi được
   giao); nếu Admin muốn, cần bọc cả mô phỏng + ghi thật trong CÙNG 1
   transaction (BEGIN IMMEDIATE) để loại race này.

## 7. Giới hạn còn lại

- Chưa test qua browser/click thật trên `person.html` (worktree không có
  `data/lineage.db` nên không dựng được `app.py` full-stack qua trình
  duyệt) — đã verify bằng `node --check` (cú pháp) + đọc lại code JS (cấu
  trúc if/else/return) + test HTTP thật qua Flask `test_client` (mục 4.2).
- Test harness mới (`test_qa6_fix.py`) hiện nằm trong scratchpad phiên làm
  việc, chưa copy vào `tests/` của worktree như 1 test chính thức — nếu
  Admin muốn giữ làm regression test lâu dài, cần 1 lượt riêng.
- Chưa đo thời gian trên DB thật quy mô 49K/46K dòng (worktree không có
  `data/lineage.db`).

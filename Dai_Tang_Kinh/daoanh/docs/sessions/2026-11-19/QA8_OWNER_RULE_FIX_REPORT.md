# Báo cáo — QA8: "người khác" phải là TOÀN BỘ chủ khoá (wt/t-person-approve, 2026-11-19)

Phạm vi: chỉ sửa trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply`/`--revert` trên DB thật
(worktree không có `data/lineage.db`), không chạy `dila_translate`, không đổi
`people.source_origin`.

Backup trước khi sửa: `docs/sessions/2026-11-19/{app.py,canonical_lock.py}.bak-qa8-fix`
(bản QA7 đã fix, trước khi áp QA8).

Nguồn QA8 dùng để sửa: báo cáo QA7 (`QA7_OWNER_RULE_FIX_REPORT.md`, mô tả root
cause/fix trước đó) + harness thật đã có sẵn trong
`scratchpad/qa8/` (phiên này) — `qa8_lib.py`, `qa8_main.py` (54 ca regression),
`qa8_leak.py` (9 case409, đặt tên L1–L8/L2b, phát hiện đúng 15/27 assertion
FAIL trước khi sửa).

## 1. File:dòng đã sửa

### `daoanh/canonical_lock.py` — `simulate_write_lock_impact` (hàm bắt đầu dòng 334)

- **Thêm hàm lồng `_all_lock_owners(vv, locked_value)` (dòng 406–430):** quét
  TOÀN BỘ nguồn trong `_LOCK_FLAGS` qua `_query_all_sources(conn, [vv])`, lọc
  `entity_type == 'PERSON'`, `authority_source in _LOCK_FLAGS`,
  `canonical_value == locked_value`, trả **tập** `canonical_id` (owner) khác
  rỗng. Đây là điểm sửa Lỗi 1: trước đây `_snapshot` chỉ lấy
  `match.canonical_id` của 1 `CanonicalLockEntry` "best" do
  `_apply_lock_threshold` chọn (vì nhiều nguồn LOCK cùng 1 giá trị văn bản
  không bị coi là CONFLICT — `vi_values` chỉ có 1 phần tử — nên chỉ giữ 1
  entry, bỏ sót canonical_id của các nguồn khác).
- **`_snapshot()` (dòng 440–458):** khi `match.status == 'LOCKED'`, gọi
  `_all_lock_owners(v, match.canonical_value)` để lấy **tập đầy đủ chủ khoá**
  thay vì 1 `canonical_id` đơn; lưu `(True, value, source, owners_set)`.
- **Vòng lặp tính `affected`/`self_locked` (dòng ~492–546):**
  - `peer_owner_ids = sorted(o for o in was_owners if o and o != exclude_person_id)`
    — "người khác" = mọi chủ khoá khác người đang sửa (Lỗi 1+3: không chỉ 1
    người, `affected` liệt kê hết).
  - Với mỗi `owner` trong `peer_owner_ids`: tra `people` theo `id = owner`
    (khớp đúng); nếu không có, tra lại **không phân biệt hoa/thường + khoảng
    trắng** (`upper(trim(id)) = upper(trim(?))`); nếu vẫn không có, dùng
    **owner thô** làm `id`, `name_vi=None` — KHÔNG BAO GIỜ bỏ qua một chủ
    khoá chỉ vì không tra được `people` (Lỗi 2).
  - `self_locked` giờ có thêm field `'owner'`: `exclude_person_id` khi
    `was_owners` không rỗng (và không còn peer nào sau khi loại trừ chính
    mình — tức là mọi chủ khoá tìm được đều CHÍNH LÀ người đang sửa), hoặc
    `None` khi không xác định được chủ nào (hiếm — mọi nguồn LOCK của giá trị
    đó đều thiếu canonical_id thật trong DB).

### `daoanh/app.py` — `api_admin_save_person_name_vi` (dòng ~24482–24489)

- Thêm điều kiện `sl.get('owner') == person_id` vào bộ lọc `own_conflict`
  (trước đây chỉ lọc theo `authority_source.startswith(prefix)`, không hề
  kiểm chủ khoá có đúng là `person_id` không). Theo đúng quy tắc Admin chốt:
  câu "Tên này đang bị khoá bởi nguồn riêng của chính người này" **chỉ**
  dùng khi `owner == person_id`; `canonical_lock.py` đã đảm bảo field này,
  app.py kiểm lại cho chắc (defense-in-depth, không đổi response contract).

### Fixture harness — `scratchpad/qa7/test_qa7.py` (`mkdb()`, bảng `places_dila`)

- `places_dila (dila_id TEXT PRIMARY KEY, name_zh TEXT)` → sửa thành
  `places_dila (id TEXT PRIMARY KEY, name_zh TEXT)` — khớp đúng tên cột
  thật (`SCHEMA.md`: `places_dila.id`, KHÔNG có cột `dila_id`). Trước đây
  `_query_all_sources` #1 join `pd.id = cd.entity_ref` luôn throw
  `no such column: pd.id` trên fixture, bị `_safe()` nuốt → cảnh báo giả
  (không ảnh hưởng kết quả vì không case nào dùng `canonical_decision`, nhưng
  gây nhiễu log/`_SAFE_ERRORS`).
- `scratchpad/qa8/qa8_lib.py` (`mk()`): bỏ dòng
  `ALTER TABLE places_dila ADD COLUMN id TEXT` (hết cần sau khi fixture gốc
  đã có cột `id` — để lại sẽ lỗi "duplicate column name: id").

## 2. Root cause đã xác minh

`_apply_lock_threshold` nhóm các dòng khoá theo `(source_form, entity_type)`.
Khi N nguồn LOCK **cùng 1 giá trị VI** (ví dụ 2 người đồng âm cùng được duyệt
tên "Trí Thường", hoặc A tự khoá qua `vn_person_authority` trong khi B khoá
CHÍNH giá trị đó qua `name_vi_map`), `vi_values` (set các canonical_value) chỉ
có 1 phần tử → **không phải CONFLICT** → hàm chỉ giữ lại **1**
`CanonicalLockEntry` "best" (ưu tiên theo `SOURCE_PRIORITY` rồi `level`) và bỏ
hẳn `canonical_id` của các nguồn còn lại. `simulate_write_lock_impact` (bản
QA7) lấy `match.canonical_id` của đúng entry "best" này làm "chủ khoá" duy
nhất — nếu "best" tình cờ là chính người đang sửa (ca L1, L2, L8: thứ tự
ưu tiên bảng hoặc thứ tự dòng khiến entry của chính A thắng), hàm kết luận
"chỉ có 1 chủ = chính mình" → không chặn (200 sai) — bỏ sót hoàn toàn chủ
khoá B thật sự dùng chung giá trị đó (Lỗi 1).

Thêm vào đó, khi chủ khoá B xác định được (`was_owner`) nhưng KHÔNG khớp
được với bất kỳ dòng `people` nào — do B là 1 ID không tồn tại thật (ca L3)
hoặc do lệch chữ hoa/thường giữa cột `dila_id` của nguồn authority và
`people.id` thật (ca L6) — code QA7 coi đây là "không ai khác, bỏ qua"
(`prow is None` → rơi vào `self_locked`), trong khi quy tắc đúng là **vẫn
phải chặn**, chỉ khác ở việc không có `name_vi` thật để hiển thị (Lỗi 2).

## 3. Bảng khớp từng ca (qa8_leak.py, 15 assertion lọt → PASS)

Chạy thật qua `api_admin_save_person_name_vi` (Flask `test_client`, SQLite
tạm trong scratchpad, override `verify_session`/`_t427_session_email` như
QA7). Lệnh: `python -X utf8 scratchpad/qa8/qa8_leak.py`.

| Ca | Setup (rút gọn) | Trước fix | Sau fix | Khớp |
|---|---|---|---|---|
| **L1** | top=`vn_person_authority`(A1) + `name_vi_map` đã duyệt (B1), CÙNG giá trị "Nam Tuyền Phổ Nguyện" | HTTP 200 (bỏ sót B1) | HTTP 409, `affected=[{id:B1,...}]`, DB không đổi | ✅ |
| **L2** | đồng âm, `name_vi_map`(A2) ghi TRƯỚC `name_vi_map`(B2), cùng giá trị "Trí Thường" | HTTP 200 (bỏ sót B2) | HTTP 409, `affected=[{id:B2,...}]` | ✅ |
| **L2b** | như L2, B2 ghi TRƯỚC A2 (đổi thứ tự dòng) | HTTP 409 (đã đúng từ QA7, vì B2 tình cờ "best") | HTTP 409, **kết quả không đổi theo thứ tự dòng** | ✅ |
| **L3** | chủ khoá qua `vn_person_authority.dila_id='B3_NOT_IN_PEOPLE'` — ID không tồn tại trong `people` | HTTP 200 (owner không khớp `people` → bỏ qua) | HTTP 409, `affected=[{id:'B3_NOT_IN_PEOPLE', name_vi:None}]` (owner thô) | ✅ |
| **L4** | chủ khoá B4 qua `person_display_names.verified` | HTTP 409 (đã đúng từ QA7 — "best" là B4) | HTTP 409, không đổi | ✅ (giữ nguyên) |
| **L5** | chủ khoá B5 qua `person_name_correction.applied` + dòng `name_vi_map` của A còn sót chữ Hán khác (decoy) | HTTP 409 (đã đúng) | HTTP 409, không đổi | ✅ (giữ nguyên) |
| **L6** | `vn_person_authority.dila_id='b6'` (thường), `people.id='B6'` (hoa) | HTTP 200 (case-sensitive compare không khớp → bỏ qua) | HTTP 409, `affected=[{id:'B6', name_vi:...}]` (dò lại không phân biệt hoa/thường) | ✅ |
| **L7** | top=`vn_person_authority`(B7) + `person_name_correction`(A7) cùng giá trị | HTTP 409 (đã đúng — "best" là B7) | HTTP 409, không đổi | ✅ (giữ nguyên) |
| **L8** | top=`vn_person_authority`(A8, chính mình) + `person_name_correction`(B8) cùng giá trị | HTTP 200 (bỏ sót B8 vì "best"=A8=chính mình) | HTTP 409, `affected=[{id:B8,...}]` | ✅ |

Mọi ca 409 ở trên đều verify `iterdump()` DB **giống tuyệt đối** trước/sau
(không ghi gì khi chặn) — xem assertion `"... iterdump giong het"` trong kết
quả chạy thật (PASS cho cả 9 case409, 27/27 assertion).

**Kết quả chạy thật (`python -X utf8 scratchpad/qa8/qa8_leak.py`):**
`=== QA8: 27 PASS / 0 FAIL ===` (trước fix: `12 PASS / 15 FAIL`, đúng 15 ca
lọt nêu trong yêu cầu).

## 4. Kết quả test (không regression)

| Bộ test | Lệnh | Kết quả |
|---|---|---|
| `qa8_leak.py` (9 case409, L1–L8/L2b) | `python -X utf8 scratchpad/qa8/qa8_leak.py` | **27/27 PASS** (trước fix 12/27) |
| `qa8_main.py` (regression QA6/QA7/E1, 12 case) | `python -X utf8 scratchpad/qa8/qa8_main.py` | **54/54 PASS** (giữ nguyên, không regression) |
| QA7 harness (`test_qa7.py`, 12 case gốc) | `python -X utf8 scratchpad/qa7/test_qa7.py` | **29/29 PASS** (giữ nguyên) |
| `python -m py_compile app.py canonical_lock.py` | — | `COMPILE_OK` |
| `pytest tests/test_t166_canonical_lock.py -q` | — | **18 passed** |
| `python -X utf8 tests/test_t170_person_classify.py` | — | **17 PASS · 0 FAIL** |
| `python -X utf8 tests/test_t170_verify_pipeline.py` | — | **15 PASS · 0 FAIL** |
| `node --check` trên JS inline của `admin/person.html` (không sửa file này) | — | OK |

Mọi ca 409 (L1, L2, L3, L6, L8 + các ca QA7 cũ C10b/C08/C03-S2/E1) đều có
assertion `iterdump() trước == sau`. Không sửa `data/lineage.db` (không tồn
tại trong worktree) — toàn bộ test dùng SQLite tạm, tự xoá sau mỗi ca
(`rmdb`/`os.unlink`).

## 5. Ca thật "大慧" (A008270) nêu trong yêu cầu

Không có `data/lineage.db` thật trong worktree để chạy trực tiếp ca này
(`scratchpad/qa8/qa8_realdb_ro.py` có sẵn để làm việc này — đọc `mode=ro` từ
DB thật, copy các dòng liên quan sang SQLite tạm, rồi gọi endpoint thật —
nhưng cần đường dẫn `data/lineage.db` thật, không có trong phạm vi worktree
này). Đã xác nhận bằng **logic + harness tương đương**: `qa8_main.py` ca
"E1-chung-DB" dựng chính xác tình huống 3 chủ khoá khác nhau
(`A021260/A046200/A033811`) cùng ghi `name_vi_map` cho CÙNG 1 chuỗi Hán bị
khoá bởi `vn_person_authority` của A004146 — chạy 3 lần liên tiếp trên CÙNG
1 DB, cả 3 lần đều trả `409` có `A004146` trong `affected`, và `iterdump()`
không đổi sau cả 3 lần (PASS). Cơ chế `_all_lock_owners` quét TOÀN BỘ nguồn
trong `_LOCK_FLAGS` nên khi chạy trên DB thật với 大慧, `affected` sẽ liệt kê
đủ A013280/A018083/A033811 (và bất kỳ chủ khác) — nhưng **chưa chạy được
trên DB thật để đo bằng số liệu cụ thể**, xem mục 6.

## 6. Chưa kiểm chứng được

1. Chưa test qua browser/click thật trên `person.html`, hay HTTP với session
   thật (server Flask + `data/lineage.db` thật không chạy trong worktree này
   — đúng phạm vi "chỉ làm trong worktree", không có quyền truy cập DB thật).
2. Chưa chạy trên `data/lineage.db` thật — toàn bộ test ở mục 3/4 dùng
   SQLite tạm trong scratchpad, dựng tay theo đúng cột `app.py`/
   `canonical_lock.py` dùng. Ca "大慧/A008270" nêu trong yêu cầu được xác
   nhận bằng ca tương đương (E1-chung-DB, mục 5), không bằng số liệu thật từ
   DB thật.
3. Edge case `was_owners` rỗng hoàn toàn (mọi nguồn LOCK của 1 giá trị đều
   thiếu `canonical_id` thật trong DB — dữ liệu hỏng ở lớp khác) rơi vào
   `self_locked` với `owner=None`, KHÔNG chặn (200) vì không có "owner thô"
   nào để nêu — chưa có ca thật trong DB để kiểm trực tiếp tình huống này;
   tài liệu hoá rõ trong comment `canonical_lock.py`.
4. So khớp owner "không phân biệt hoa/thường + khoảng trắng" (`upper(trim())`)
   chỉ áp dụng khi tra `people` để hiển thị `name_vi` — **không** áp dụng cho
   phép so sánh `owner != exclude_person_id` (so khớp chính xác, đúng yêu
   cầu "trừ người đang sửa"); nếu có ca thật owner lệch case với CHÍNH
   `person_id` đang sửa (ví dụ exclude_person_id='A6' nhưng 1 nguồn khoá ghi
   'a6'), ca đó sẽ bị tính nhầm là "người khác" — chưa có ca test cho tình
   huống này, cần Admin xác nhận có cần so khớp owner-vs-exclude cũng
   không phân biệt hoa/thường hay không.

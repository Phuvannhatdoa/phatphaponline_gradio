# Báo cáo sửa 3 lỗi QA — wt/t-person-approve (2026-11-18)

Phạm vi: chỉ làm trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply` thật, không chạy
`dila_translate`, không đổi `people.source_origin` (rủi ro 2 chờ Admin).

Backup trước khi sửa: `docs/sessions/2026-11-18/person.html.bak-before-qa-fix`,
`app.py.bak-before-qa-fix`, `t_backfill_person_approved.py.bak-before-qa-fix`.

## Lỗi 1 — cảnh báo "CHƯA khoá guard" không hiện

**File:dòng:** `admin/person.html:55-72`

**Root cause xác minh:** `#hdr-name-msg` (dòng 65 cũ) nằm LỒNG trong
`#hdr-name-edit` (dòng 55). `cancelNameEdit()` (dòng 859 cũ) set
`#hdr-name-edit.hidden = true`. Thuộc tính HTML `[hidden]` ẩn CẢ SUBTREE —
dù `flash()` chạy sau đó set `msg.hidden = false`, phần tử con vẫn vô hình vì
cha nó đã bị ẩn. Đây không phải lỗi thứ tự gọi (comment cũ trong code đã nói
đúng về thứ tự gọi `cancelNameEdit()` trước `flash()`), mà là lỗi cấu trúc DOM
(child của element `hidden` không thể tự hiện ra).

**Fix:** đưa `<span id="hdr-name-msg">` ra làm sibling NGOÀI `#hdr-name-edit`
(sau `</div>` đóng `#hdr-name-edit`, trước `#hdr-zh`). Không đổi JS —
`cancelNameEdit()`/`saveNameEdit()`/`flash()` giữ nguyên hành vi (thứ tự gọi
vẫn đúng, nay có tác dụng thật vì không còn bị cha che).

**Bằng chứng:** đọc lại toàn bộ `admin/person.html` xác nhận chỉ có 1 nơi
tham chiếu `hdr-name-msg` (trong `saveNameEdit()`/`cancelNameEdit()`), không
có chỗ khác bị ảnh hưởng. Chưa test bằng click thật trên browser (worktree
không có `data/lineage.db` nên không dựng được `app.py` full-stack để chạy
UI thật — xem mục "Chưa kiểm chứng" cuối báo cáo).

## Lỗi 2 — `count_would_lock` không kiểm `name_zh`

**File:dòng:** `scripts/t_backfill_person_approved.py` (hàm `count_would_lock`,
toàn bộ file được viết lại).

**Root cause xác minh:** hàm cũ chỉ lặp lại đúng điều kiện `NOT EXISTS` (tiêu
chí C) trên `candidate_ids` — nhưng `candidates` đã được lọc theo tiêu chí C
từ `find_candidates()` rồi, nên kết quả LUÔN bằng `len(candidate_ids)`, không
phản ánh được điều kiện LOCK thật của `api_admin_save_person_name_vi`
(`locked = bool(name_zh)` — xem `app.py`).

**Fix:** `count_would_lock()` nay đọc `people.name_zh` cho từng candidate và
trả về tuple `(n_would_lock, n_would_not_lock)` — khớp đúng điều kiện
`name_zh IS NOT NULL AND name_zh != ''`. `run()` in riêng 2 số này + đánh dấu
`se_lock=True/False` cho từng dòng mẫu.

**Nhánh fallback INSERT (UNIQUE conflict, ghi `name_zh=NULL`):** đã rà lại —
khớp đúng pattern của `app.py api_admin_save_person_name_vi` (khi đụng
`UNIQUE(name_vi, name_zh)`, insert với `name_zh=NULL` để không đụng dòng
khác). Đã thêm comment giải thích trong code; không đổi logic vì đã đúng.
**Giới hạn còn lại:** `count_would_lock()` tính theo `people.name_zh` TRƯỚC
khi ghi — nếu một dòng hiếm khi đụng UNIQUE conflict ở bước INSERT thật, kết
quả ghi ra sẽ có `name_zh=NULL` (không LOCK) dù `count_would_lock()` đã đếm
là "sẽ LOCK". Đây là ước lượng trước khi ghi, không phải bảo đảm tuyệt đối —
con số thật sau khi `--apply` lấy từ log `INSERT=.. UPDATE=..`, không phải từ
`count_would_lock()`.

**Bằng chứng test:** dry-run trên DB tạm (`test_backfill.db`, scratchpad) —
3 candidate (A có `name_zh`, B rỗng `name_zh`, C có `name_zh` + đã có dòng
`name_vi_map` cũ) → in đúng `SE LOCK duoc: 2`, `KHONG LOCK duoc: 1`, và từng
dòng mẫu có cờ `se_lock` đúng (xem log chạy ở mục cuối).

## Lỗi 3 — revert DELETE theo điều kiện chung xoá nhầm dòng cũ

**File:dòng:** `scripts/t_backfill_person_approved.py` (hàm `run()`, thêm mới
`write_manifest()` và `do_revert()`).

**Root cause xác minh:** code cũ chỉ IN RA gợi ý
`DELETE FROM name_vi_map WHERE approved_by='backfill_from_person' AND dila_id IN (...)`.
Câu này xoá CẢ dòng `name_vi_map` đã tồn tại TRƯỚC khi backfill chạy (dòng chỉ
bị UPDATE, không phải do backfill tạo ra) — chạy câu này sẽ MẤT VĨNH VIỄN dữ
liệu gốc của dòng đó (name_vi/name_zh/confidence/source cũ, approved_by cũ
nếu có).

**Fix:**
1. `--apply` giờ ghi thêm 1 file **manifest JSON**
   (`data/backups/name_vi_map_t_backfill_manifest_<ts>.json`) chứa
   `inserted_ids` (dòng MỚI do lượt này tạo) và `updated_ids` (dòng ĐÃ CÓ SẴN,
   bị lượt này UPDATE) + đường dẫn tới backup JSON toàn bảng (giá trị CŨ).
2. `--revert --manifest <path>` (hàm `do_revert`):
   - `id` thuộc `inserted_ids` → `DELETE FROM name_vi_map WHERE id=?` (an
     toàn vì dòng này CHÍNH lượt backfill tạo ra).
   - `id` thuộc `updated_ids` → `UPDATE` phục hồi NGUYÊN VẸN mọi cột (trừ
     `id`) về đúng giá trị đọc từ backup JSON theo `id` đó — không đoán, đọc
     thật.
   - Trước khi xoá/phục hồi: kiểm `approved_by` hiện tại của dòng đó còn là
     `'backfill_from_person'` — nếu khác (Admin đã duyệt lại dòng này sau khi
     backfill chạy), SKIP, in cảnh báo, không ghi đè dữ liệu mới hơn.
   - `--revert` tự backup DB + JSON trước khi ghi (cùng rule với `--apply`).
   - `--revert --dry-run` chỉ báo cáo, không ghi.

**Bằng chứng test (trên `test_backfill.db`, scratchpad, KHÔNG chạm
`data/lineage.db`):**
- Apply: 2 INSERT (id=3 `A_LOCK_INSERT` có `name_zh`, id=4 `B_NO_ZH` rỗng
  `name_zh`), 1 UPDATE (id=1 `C_UPDATE_EXISTING` — dòng `name_vi_map` đã tồn
  tại TRƯỚC khi backfill, nguồn `namevimap_manual`, có `name_vi_auto` riêng).
  Dòng `D_ALREADY_APPROVED` (đã duyệt sẵn) đúng như kỳ vọng — KHÔNG bị đụng
  (tiêu chí C loại từ đầu).
- Revert theo manifest: id=3, id=4 bị DELETE (2 dòng) — đúng, vì là dòng
  backfill tạo ra. id=1 được RESTORE về nguyên giá trị gốc
  (`name_vi='Dao Sinh Cu'`, `name_vi_final=NULL`, `approved_by=NULL`,
  `name_vi_auto='Dao Sinh Cu'`, `source='namevimap_manual'`,
  `confidence=0.9`, `created_at` gốc) — khớp 100% với state TRƯỚC `--apply`.
  id=2 (`D_ALREADY_APPROVED`, không liên quan backfill) không đổi trong suốt
  cả apply và revert.
- Test phòng hộ: giả lập Admin duyệt lại id=3 (`approved_by` đổi thành
  `'admin_real_approve'`) SAU khi backfill chạy, rồi revert lại cùng manifest
  → script **SKIP** đúng id=3 (in `[skip] id=3 approved_by da doi ... -> KHONG xoa.`),
  chỉ xử lý 1 DELETE (id=4) + 1 RESTORE (id=1), không đụng dữ liệu mới hơn.

## Vấn đề nhỏ — `canonical_lock` cần `is_valid_vi`

**File:dòng:** `app.py` — import khối `from canonical_lock import (...)` (thêm
`is_valid_vi as _t166_is_valid_vi`); hàm `api_admin_save_person_name_vi`
(3 nhánh `locked = ...`); hàm `_t360_resolve_person_name_vi_source`
(điều kiện đọc lại khi load trang).

**Root cause xác minh:** `canonical_lock._query_all_sources` nguồn #6
(`name_vi_map.final+approved`, mức LOCK 1.0 — `canonical_lock.py:995`) CHỈ
nhận dòng khi `is_valid_vi(name_vi_final)` đúng (có dấu tiếng Việt thật,
"Tri Khai" ASCII thuần → `is_valid_vi` trả `False` → dòng bị bỏ hoàn toàn
khỏi nguồn #6). Trước fix, `locked` trong `api_admin_save_person_name_vi`
chỉ kiểm `bool(name_zh)`, bỏ sót điều kiện này — lưu tên không dấu vẫn báo
`approved=True` dù canonical_lock không bao giờ LOCK được dòng đó.

**Fix:**
- `name_vi_valid = _t166_is_valid_vi(name_vi)` tính 1 lần, AND vào cả 3
  nhánh `locked = ...` (UPDATE thường, UPDATE fallback UNIQUE, INSERT
  thường); nhánh INSERT fallback UNIQUE giữ `locked = False` (đã đúng từ
  trước vì `name_zh=NULL`).
- Khi `name_vi_valid=False`, trả `lock_warning` riêng giải thích rõ "chưa đủ
  dấu tiếng Việt (is_valid_vi=False)" — không trộn với cảnh báo thiếu
  `name_zh` (dùng `if lock_warning is None:` để không ghi đè cảnh báo gốc).
- `_t360_resolve_person_name_vi_source` (đường đọc lại khi **tải lại
  trang**, GET `/api/persons/<id>`) được sửa THÊM đúng điều kiện
  `is_valid_vi(name_vi_final)` — trước fix chỉ kiểm `name_zh`, nên nhãn badge
  khi load lại trang có thể LỆCH với nhãn ngay sau khi lưu (ví dụ: lưu tên
  không dấu → lúc lưu báo "chưa khoá guard" (vàng), nhưng tải lại trang lại
  báo "Đã duyệt" (xanh) vì điều kiện đọc lại thiếu is_valid_vi). Nay cả 2
  đường dùng chung điều kiện `name_zh` + `is_valid_vi`.
- `admin/person.html` — `_nameViBadgeExplain` thêm 2 nhãn còn thiếu:
  `'Đã duyệt'` (dùng chung cho cả response lưu và response tải lại trang) và
  `'Đã lưu, chưa khóa guard'` (chỉ xuất hiện ngay sau 1 lượt lưu chưa đủ điều
  kiện LOCK).

**Chưa kiểm chứng bằng DB thật:** worktree này KHÔNG có `data/lineage.db`
(không tồn tại trong thư mục worktree), nên không chạy được
`api_admin_save_person_name_vi` qua HTTP thật hoặc click UI thật để xác nhận
response JSON cuối-to-cuối. Đã xác minh bằng: (a) đọc lại `canonical_lock.py`
dòng 989-998 xác nhận đúng điều kiện `is_valid_vi` tại nguồn #6; (b)
`python -m py_compile app.py` PASS; (c) `pytest`-style script
`tests/test_t166_canonical_lock.py` (18/18 PASS, bao gồm `test_is_valid_vi`)
không bị ảnh hưởng bởi thay đổi (chỉ thêm 1 import + điều kiện ở nơi dùng,
không đổi `canonical_lock.py`).

## Kết quả test tự động

```
python -m py_compile app.py scripts/t_backfill_person_approved.py
  -> PASS (không lỗi cú pháp)

python -X utf8 tests/test_t170_person_classify.py
  -> T170 classify_person_diff: 17 PASS · 0 FAIL

python -X utf8 tests/test_t170_verify_pipeline.py
  -> T170 verify pipeline (red-team): 15 PASS · 0 FAIL

python -X utf8 tests/test_t166_canonical_lock.py
  -> T166 canonical_lock tests: 18/18 PASS
```

Cả 3 khớp đúng số PASS đã ghi ở QA lần 1 (không regression).

Backfill script — chạy trên SQLite tạm trong scratchpad
(`.../scratchpad/test_backfill.db`), KHÔNG đụng `data/lineage.db` (file này
không tồn tại trong worktree):
- Dry-run: 3 candidate, 2 sẽ LOCK, 1 không LOCK (đúng kỳ vọng theo dữ liệu
  test).
- Apply: INSERT=2, UPDATE=1, tạo đúng manifest + 2 backup (DB + JSON).
- Revert theo manifest: DELETE=2 (đúng 2 dòng INSERT), RESTORE=1 (đúng 1 dòng
  UPDATE, khôi phục nguyên vẹn), dòng không liên quan (`D_ALREADY_APPROVED`)
  không đổi suốt cả 2 lượt.
- Test phòng hộ (Admin duyệt lại sau backfill): revert SKIP đúng dòng đó,
  không ghi đè.

## Chưa kiểm chứng / giới hạn còn lại

1. **Lỗi 1 (HTML/JS):** chưa click thật trên browser (worktree không dựng
   được `app.py` full-stack vì thiếu `data/lineage.db`). Đã xác minh bằng đọc
   code + hiểu đúng ngữ nghĩa thuộc tính `[hidden]` của HTML, nhưng chưa có
   ảnh chụp before/after theo quy tắc `feedback_bug_browser_verify`.
2. **"Vấn đề nhỏ" is_valid_vi:** chưa gọi `api_admin_save_person_name_vi`
   qua HTTP thật (không có DB trong worktree) — chỉ xác minh logic qua đọc
   code + test đơn vị có sẵn của `canonical_lock`.
3. **Backfill:** chưa test nhánh UNIQUE conflict thật (INSERT exception,
   UPDATE exception) trong bộ test tự viết lần này — đã rà logic khớp
   `app.py` bằng đọc code, nhưng chưa có test case riêng cho đụng
   `UNIQUE(name_vi, name_zh)`. Nên bổ sung nếu Admin muốn chắc chắn hơn
   trước khi chạy `--apply` thật trên `data/lineage.db`.
4. Không đổi `people.source_origin` logic (rủi ro 2) theo đúng yêu cầu — vẫn
   chờ Admin chốt.

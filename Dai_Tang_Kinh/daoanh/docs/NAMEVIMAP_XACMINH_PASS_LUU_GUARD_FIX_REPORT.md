# Audit / Bug Fix Report — NAMEVIMAP_XACMINH_PASS_LUU_GUARD_FIX

> Worktree: `wt/t-person-approve`. KHÔNG ghi vào `data/lineage.db` thật — mọi
> test chạy trên DB tạm (temp file, schema tối thiểu dựng lại cho test).

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `name_vi_map` (cột `name_vi`, `name_vi_auto`, `name_vi_final`, `name_zh`, `dila_id`, `approved_by`, `approved_at`, UNIQUE(name_vi, name_zh)); `people` (`id`, `name_zh`, `name_vi`, `source_origin`) |
| API endpoint | `POST /daoanh/api/admin/namevi-map/update` và alias `/api/admin/namevi-map/update` |
| Resolver / logic | `app.py:17099` (`_namevi_map_update_write`, hàm ghi mới) + `app.py:17145` (`admin_namevi_map_update`, route đã viết lại) |
| Component / renderer | `admin/namevimap.html:2219` (`_namevimapLockConflictAlert`, helper mới dùng chung), `admin/namevimap.html:2226` (`passEtlFlag`), `admin/namevimap.html:3336` (`saveEtlFlag`) |
| Guard tái dùng | `canonical_lock.simulate_write_lock_impact` (import sẵn trong app.py dưới tên `_t_person_approve_simulate_impact`, dòng ~117) — CHÍNH guard mà `api_admin_work_verify_pass` (app.py:18117, luồng "Xác minh tác giả") đã dùng |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** resolver (API endpoint ghi DB thiếu guard an toàn đã có sẵn ở 1 luồng chị em).
- **Nguyên nhân chính xác:**
  1. `admin_namevi_map_update` (trước sửa) ghi thẳng `name_vi_map.name_vi_final` +
     `approved_by='admin'` + `people.name_vi` mà KHÔNG gọi
     `canonical_lock.simulate_write_lock_impact`/`guard_locks_name` — khác với
     luồng "Xác minh tác giả" (`api_admin_work_verify_pass`) vốn đã mô phỏng
     ghi trong SAVEPOINT trước, chặn (409) nếu làm mất khoá của người khác
     dùng chung chữ Hán.
  2. Khi `UPDATE`/`INSERT` vào `name_vi_map` đụng `UNIQUE(name_vi, name_zh)`,
     code cũ **nuốt `sqlite3.IntegrityError`** và fallback âm thầm (chỉ ghi
     `name_vi_final`, giữ nguyên `name_vi`/`name_zh` cũ) nhưng vẫn trả
     `{'success': true}` — Admin tưởng đã lưu đúng tên mới trong khi DB giữ
     tên cũ.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Không xung đột | `200 {'success': true, dila_id, name_vi, name_vi_final}` | **Giữ nguyên y hệt** (không đổi contract) |
| Ghi làm mất khoá người khác | `200 {'success': true}` (ghi đè, không cảnh báo) | `409 {'success': false, 'error_type': 'would_break_other_lock', 'error': '...', 'affected': [{'id','name_vi_locked','name_zh'}, ...]}` — **không ghi gì** |
| UNIQUE(name_vi, name_zh) xung đột | `200 {'success': true}` (fallback âm thầm, name_vi cũ không đổi) | `409 {'success': false, 'error': "Tên Việt '…' với tên Hán '…' đã gán cho ID …; cần xử lý trùng trước khi lưu."}` — **không fallback, không ghi gì** |
| `source_origin` | không đổi | **không đổi** (giữ đúng yêu cầu — khác `api_admin_save_person_name_vi` vốn có đổi) |
| Frontend `passEtlFlag`/`saveEtlFlag` | lỗi 409 bị nuốt thành generic error (nút đỏ, không rõ lý do) | `error_type === 'would_break_other_lock'` → `alert()` liệt kê người bị ảnh hưởng (cùng mẫu với `wvPassPerson`), **row KHÔNG bị xoá/ẩn** |

## 4. Files changed

- `daoanh/app.py:17099-17279` — thêm hàm `_namevi_map_update_write` (ghi THẬT,
  không tự nuốt `IntegrityError`) + viết lại `admin_namevi_map_update`: mô
  phỏng ghi trong SAVEPOINT trước (`simulate_write_lock_impact`) → 409
  `would_break_other_lock` nếu chặn → ghi thật; `IntegrityError` ở CẢ pha mô
  phỏng lẫn pha ghi thật đều trả 409 rõ ràng, không fallback.
- `daoanh/admin/namevimap.html:2219-2260` — thêm helper
  `_namevimapLockConflictAlert(d)` (dùng chung) + sửa `passEtlFlag` hiện cảnh
  báo 409 bằng `alert`, không xoá row.
- `daoanh/admin/namevimap.html:3336-3370` — sửa `saveEtlFlag` tương tự.
- Backup trước khi sửa: `daoanh/docs/sessions/2026-11-20/app.py.pre-namevi-map-update-fix`,
  `daoanh/docs/sessions/2026-11-20/namevimap.html.pre-namevi-map-update-fix`.

Lưu ý: `git diff` trên worktree còn show thay đổi ở `api_admin_work_verify_pass`
(app.py ~18117), `api_person_dila_translate` (~23070), `api_admin_save_person_dila_vi`
(~24336) và `wvPassPerson` (namevimap.html ~3230) — đây là **WIP đã có sẵn
trong worktree TRƯỚC khi task này bắt đầu** (commit nền `6e03f07f
feat(person-approve): lưu tên VN đã duyệt qua guard + badge + backfill an
toàn`, chưa commit tiếp phần còn uncommitted), KHÔNG phải do agent này sửa —
đã đối chiếu từng hunk bằng `git diff` để xác nhận không trùng vùng sửa.

## 5. Migration / import / dry-run / rollback

- Không chạm schema, không migration. Chỉ sửa logic Python/JS.
- Không ghi `data/lineage.db` thật ở bất kỳ bước nào (test dùng DB tạm trong
  `tempfile.mkdtemp()`, worktree tự dọn khi hệ thống dọn temp).
- Rollback: khôi phục 2 file backup trong `docs/sessions/2026-11-20/` nếu cần,
  hoặc `git checkout -- daoanh/app.py daoanh/admin/namevimap.html` (chưa
  commit, Admin tự quyết khi nào commit).

## 6. Test cases & kết quả

Chạy bằng Flask `test_client()` thật (route `admin_namevi_map_update` chạy
nguyên vẹn qua HTTP giả lập), `app.SQLITE_DB` trỏ vào DB tạm, `verify_session`
monkeypatch trả `True` (bỏ qua phụ thuộc `server.py:5001` đang chạy hay
không — chỉ test logic ghi, không test auth). Script:
`C:\Users\NAMTHI~1\AppData\Local\Temp\claude\f8b56452e52cb953\10a418ee-b398-4704-8b32-c0091346fd21\scratchpad\test_namevimap_update_fix.py`.

| Case | Input | Expected | Actual (output thật) | PASS/FAIL |
|------|-------|----------|--------|-----------|
| A — Không xung đột | `POST {dila_id:'A0001', name_vi:'An Lẫm'}`, người A0001 có sẵn trong `people`, chưa có dòng `name_vi_map` | `200 success=true`, ghi đúng `name_vi_map` + `people.name_vi` | `200 {'success': True, 'name_vi': 'An Lẫm', 'name_vi_final': 'An Lẫm'}`; DB: `name_vi_map.approved_by='admin'`, `people.name_vi='An Lẫm'` | ✅ |
| B — Xung đột khoá người khác | B001 đã LOCKED (`vn_person_authority.verified`, '天然'→'Đơn Hà Thiên Nhiên'); B002 có dòng `name_vi_map` sẵn (name_zh='天然', chưa approve) → Pass 'Thiên Nhiên Khác' | `409 error_type='would_break_other_lock'`, **không ghi gì** | `409 {'error_type': 'would_break_other_lock', 'affected': [{'id': 'B001', 'name_vi_locked': 'Đơn Hà Thiên Nhiên', 'name_zh': '天然'}]}`; DB: dòng B002 **giữ nguyên 100%** (`name_vi_final=None`, `approved_by=None`), `people.name_vi` vẫn `None` | ✅ |
| C — UNIQUE(name_vi, name_zh) xung đột | C001 đã có dòng `('Giác Phạm', name_zh='覺')`; C002 (cùng name_zh='覺') Pass **cùng** `name_vi='Giác Phạm'` + `name_zh='覺'` tường minh | `409`, **không fallback** (không tạo dòng rác cho C002, C001 không đổi) | `409 {'error': "Tên Việt 'Giác Phạm' với tên Hán '覺' đã gán cho ID C001; cần xử lý trùng trước khi lưu."}`; DB: C002 không có dòng nào, C001 không đổi | ✅ |
| D (edge/fallback) — Hán danh rỗng cả 2 phía | `dila_id` không có trong `people`, cũng chưa có dòng `name_vi_map` cũ | Vẫn ghi thành công bình thường (nhánh skip-simulate) | `200 {'success': True, 'name_vi': 'Tên Rỗng Hán', ...}` | ✅ |
| E (edge/fallback) — sentinel reject `'—'` (dùng bởi `rejectEtlFlag`) | `POST {dila_id:'E001', name_vi:'—'}`, người E001 đã có `name_vi` khác trong `people` | Ghi `name_vi_map` bình thường, **KHÔNG** ghi đè `people.name_vi` (giữ nguyên quy tắc sentinel cũ) | `200 success=true`; `name_vi_map.name_vi_final='—'`; `people.name_vi` vẫn `'Sẵn có'` (không đổi) | ✅ |

`python -m py_compile app.py` → PASS. `node -e "new Function(...)"` parse
toàn bộ `<script>` của `namevimap.html` → `JS_SYNTAX_OK`.

## 7. Limitation / phần CHƯA verify

- **Chưa verify qua trình duyệt thật** (click nút ✓ Pass / Lưu trên
  `http://127.0.0.1:8080/daoanh/admin/namevimap.html`, tab Xác Minh) — theo
  ràng buộc #3, KHÔNG được ghi `data/lineage.db` thật để kiểm chứng. Toàn bộ
  bằng chứng ở trên chạy qua Flask `test_client()` + DB tạm, KHÔNG phải
  browser thật, KHÔNG phải network log thật từ UI.
- App launcher port 5000 (PID 9640, theo thông tin trong yêu cầu) — agent
  **không kiểm tra/không đụng** tiến trình này (đúng ràng buộc #4, không tự
  kill/restart). Nếu đang chạy bản app.py cũ (trước fix), cần Admin tự khởi
  động lại sau khi duyệt code để nạp code mới trước khi verify qua browser.
- Case "UNIQUE xung đột" trong test dùng name_zh 1 ký tự ('覺') để tách bạch
  khỏi canonical_lock (run Hán ≥2 ký tự mới vào `han_runs` nên không tạo
  LOCK/CONFLICT giả) — nếu Admin muốn thêm case UNIQUE xung đột với name_zh
  ≥2 ký tự (vừa đụng UNIQUE vừa đụng guard cùng lúc) để kiểm thêm, có thể yêu
  cầu bổ sung.
- Chưa test nhánh `saveMapping()` (admin/namevimap.html:1512, truyền thêm
  `birth_year/death_year/bio_snippet`) — các field này nằm NGOÀI phạm vi bug
  (code hiện tại không đọc/ghi chúng, hành vi không đổi do fix), chỉ xác
  nhận `name_zh` tường minh qua `saveMapping()` vẫn đi đúng qua guard (đã
  cover bằng tham số `name_zh_provided` trong case C ở trên, dùng chung
  code path).

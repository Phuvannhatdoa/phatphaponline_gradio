# Session log — 2026-11-19 — BUG-054: Panel trái không đổi theo tab Cây DILA/Marcus/TTL/Chồng cây

**Worktree:** `wt/bugs` (branch `wt/bugs`, path `C:/Users/Nam Thien/.claude/worktrees/bugs`)
**Vai trò:** daoanh-debugger (agent), gọi trực tiếp từ điều phối với yêu cầu đã scoped sẵn.
**Trạng thái cuối session:** 🔍 ĐÃ SỬA (code) — CHƯA tích hợp cây chính, CHƯA Admin xác nhận DONE.

## Việc đã làm

1. Đọc `CLAUDE.md`, `AGENTS.md` (worktree + cây chính), `docs/tasktodo.md`, `docs/bugs.md` (mục BUG-053 liền trước — cùng case A013813).
2. Mở `places.html?mode=lineage&focus=A013813` trên server THẬT đang chạy ở cây chính (port 8080, chỉ đọc) — xác nhận lại danh sách panel trái bằng UI thật (Admin yêu cầu không tin mẫu dán sẵn). Danh sách thật khác với mẫu Admin dán (không có ký tự `◈` xen giữa 2 tên trên 1 dòng).
3. Click thật "Cây Marcus" (từ "Cây DILA" mặc định) — quan sát: canvas phải (tree) đổi đúng theo network log (`lineage-tree?...trees=marcus`, "8→7 đệ tử trực tiếp"); panel trái (khối số đời + chuỗi chip) **không đổi gì** — xác nhận đúng mô tả bug của Admin.
4. Trace code: `places.html` → `_fetchAndRenderQuicklist()` (gọi `/ancestor-path`, không đọc `window._currentTreeSource`) và `admin/places-generation-v2.js` → `_ptdaLoadGenerationV2` (gọi `/api/admin/ttl_v2/generation/calculate/<id>`, không có khái niệm "tree source").
5. Trace backend: `app.py::api_monk_ancestor_path` (BFS qua `lineage_edge_consensus`, không nhận tham số nguồn) và `src_python/generation_engine_v2.py::parents()` (hard-code `source_code='DILA'`, by-design, có comment giải thích rõ).
6. Đối chiếu với `app.py::api_monk_lineage_tree` (đã có `trees=`/`overlay=` từ T426) và hàm dùng chung `_t426_neighbors_view()` — xác định đây là cách tái dùng đúng, không tạo schema/endpoint mới.
7. Backup 3 file trước khi sửa: `docs/sessions/2026-11-19/{app.py,places.html,places-generation-v2.js}.pre-bug054`.
8. Sửa 3 file trong worktree:
   - `app.py::api_monk_ancestor_path` — thêm `trees=`/`overlay=` (optional, backward-compatible), BFS qua `_t426_neighbors_view` khi có; thêm field `tree_source` vào response.
   - `places.html::_fetchAndRenderQuicklist()` — đọc `window._currentTreeSource`, truyền vào query.
   - `admin/places-generation-v2.js::renderInto()` — thêm 1 dòng label minh bạch "Số đời tính riêng theo nguồn DILA...".
9. `python -m py_compile app.py` → OK. `node --check admin/places-generation-v2.js` → OK. Kiểm cú pháp 8 block `<script>` trong `places.html` bằng `new Function` → 0 lỗi.
10. Verify logic BFS mới bằng dữ liệu THẬT: viết script Python độc lập (scratchpad) copy nguyên văn `_t426_neighbors_view` + BFS đã patch, mở `data/lineage.db` thật ở cây chính qua `sqlite3` **read-only** (`file:...?mode=ro`), chạy cho A013813 với `trees=dila/marcus/ttl` và `overlay=1` — kết quả: dila/marcus trùng nhau (hợp lý), ttl rỗng (view TTL chưa phủ), overlay khác hẳn đi qua nhánh Lâm Tế (Quy Tỉnh) — khớp phát hiện BUG-053 về cạnh 代付 chưa phân loại.
11. Dựng harness tĩnh QA-only (`python http.server`, scratchpad, không phải deliverable) nạp **hàm `_qlNodeLabel`/`_renderLineageAncestorChain` copy nguyên văn từ `places.html` đã patch** + fixture JSON = kết quả bước 10 (không tính lại, không bịa) — screenshot xác nhận 4 cột DILA/Marcus/TTL/Chồng cây render đúng 4 chuỗi khác nhau; cột TTL hiện đúng trạng thái "chưa có dữ liệu" (icon 🔱 + note "chưa nối tới Huệ Năng" + 1 chip), không fabricate.
12. Dừng server QA tạm.
13. Ghi `docs/bugs.md` (mục BUG-054), `docs/tasktodo.md` (block `<!-- BUG-054:START/END -->`), session log này.

## File đã đổi (trong worktree `wt/bugs`)

- `app.py` — route `/daoanh/api/monk/<dila_id>/ancestor-path`.
- `places.html` — hàm `_fetchAndRenderQuicklist()`.
- `admin/places-generation-v2.js` — hàm `renderInto()`.
- `docs/bugs.md` — thêm mục BUG-054.
- `docs/tasktodo.md` — thêm block `<!-- BUG-054:START/END -->`.
- `docs/sessions/2026-11-19/{app.py,places.html,places-generation-v2.js}.pre-bug054` — backup trước sửa.
- `docs/sessions/2026-11-19_BUG-054-panel-sync-tree-source.md` — file này.

Không `git add/commit` gì (chưa có lệnh rõ ràng từ Admin). Không ghi DB (toàn bộ test dùng kết nối `mode=ro`). Không sửa file ở cây chính.

## Lệnh đã chạy (rút gọn)

```bash
# BEFORE: click thật trên server cây chính đang chạy (chỉ đọc)
# Browser pane: navigate -> places.html?mode=lineage&focus=A013813
# click "Cây Marcus" -> computer screenshot + read_network_requests

# Sau khi sửa code trong worktree:
python -m py_compile app.py                         # PASS
node --check admin/places-generation-v2.js           # PASS

# Verify BFS mới bằng DB thật, read-only (script riêng trong scratchpad):
python -X utf8 bug054_ancestor_path_test.py           # in chuỗi 4 nguồn, khác nhau đúng kỳ vọng
python -X utf8 bug054_build_fixtures.py                # xuất fixtures.json cho harness AFTER

# AFTER DOM: harness tĩnh (scratchpad, ngoài worktree/cây chính)
python -m http.server 8099                             # phục vụ index.html (hàm thật) + fixtures.json (data thật)
# Browser pane: navigate -> http://127.0.0.1:8099/index.html, screenshot + zoom
```

## Câu hỏi / việc cần Admin quyết

1. Xác nhận cách hiểu ký hiệu `◈` (= node đang xem/trung tâm trong quicklist và trong canvas vis.js, không phải root) và việc danh sách tên Admin dán trong yêu cầu gốc không khớp UI thật hiện tại — có cần tìm lại nguồn ảnh/bản build cũ đã sinh ra chuỗi đó không, hay bỏ qua vì đã xác nhận lại bằng UI thật?
2. Quyết định methodology cho khối "Truyền Thừa X · Đời thứ N": giữ DILA-only + label minh bạch (khuyến nghị, đã làm trong fix này), hay mở task riêng để tính số đời độc lập theo từng nguồn Marcus/TTL (thay đổi học thuật, ngoài phạm vi bug UI)?
3. Tích hợp vào cây chính qua `scripts/wt_integrate.py` khi Admin đồng ý — sau đó cần re-verify bằng click thật trên `places.html` đầy đủ (không phải harness QA tĩnh), vì worktree thiếu `data/lineage.db` để tự chạy toàn trang.

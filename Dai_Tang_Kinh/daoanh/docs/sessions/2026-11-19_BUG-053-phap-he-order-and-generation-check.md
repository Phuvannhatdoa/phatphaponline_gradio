# Session log — 2026-11-19 — BUG-053: Panel "Pháp hệ" thứ tự + kiểm số đời

**Worktree:** `wt/bugs` (branch `wt/bugs`, path `C:/Users/Nam Thien/.claude/worktrees/bugs`)
**Vai trò:** daoanh-debugger (agent), gọi trực tiếp từ điều phối với yêu cầu đã scoped sẵn.
**Trạng thái cuối session:** 🔍 ĐÃ SỬA (code) — CHƯA tích hợp cây chính, CHƯA Admin xác nhận DONE.

## Việc đã làm

1. Đọc `CLAUDE.md`, `AGENTS.md`, `docs/rules/data-integrity.md`, `docs/templates/audit-report.md` trong worktree.
2. Audit `admin/places-generation-v2.js` (hàm `renderInto()`) → `api_generation_v2.py` → `src_python/generation_engine_v2.py` (`schemes()`, `parents()`, `compute()`, `calculate_all()`).
3. Vì worktree không có `data/lineage.db` (gitignored), dùng **DB thật ở cây chính** (`E:\...\Dai_Tang_Kinh\daoanh\data\lineage.db`) qua kết nối `sqlite3` **chỉ đọc** (`mode=ro`) và qua API thật đang chạy (`curl http://127.0.0.1:8080/...`) để điều tra — không ghi gì vào cây chính ở bước này.
4. Phát hiện root cause 1 (thứ tự): renderer không sort, dùng thẳng thứ tự API (`ORDER BY scheme_id` alphabet trong `schemes()`).
5. Phát hiện root cause 2 (nghi vấn trùng đời 14): lần theo `provenance.witnesses` của API thật, phát hiện 2 đường Tào Động/Lâm Tế dùng chung 7 người cuối từ Pháp Viễn (A004017) — tra tên xác nhận 7 người đó là Tổ Tào Động trong sử. Giải thích bằng sự kiện 代付 (Pháp Viễn truyền pháp hộ Tào Động cho Nghĩa Thanh dù bổn sư ông là Lâm Tế) — `parents()` không phân biệt loại cạnh này với cạnh bổn sư thường. KHÔNG sửa (cần Admin quyết).
6. Sửa `admin/places-generation-v2.js` trong worktree: thêm sort theo `number` giảm dần, stable, không hard-code tên hệ.
7. `node --check` xác nhận cú pháp OK.
8. Click thật BEFORE trên server cây chính đang chạy (port 8080, chỉ đọc) — tái hiện đúng lỗi, lưu screenshot + network log.
9. Thử backup file cây chính để test tạm AFTER → **bị hook hệ thống chặn** ("CHẶN: lệnh ghi/git nhắm vào cây chính..."). Xác nhận không có đường nào ghi tạm vào cây chính, kể cả có ý định revert.
10. Dựng server QA tĩnh (Python `http.server`, nằm trong scratchpad phiên làm việc — **không phải deliverable**, không nằm trong worktree hay cây chính) phục vụ: file JS thật đã sửa (đọc trực tiếp từ worktree) + fixture JSON = response thật đã `curl` trước đó (nguyên văn). Gọi đúng hook public `_ptdaLoadGenerationV2` — không JS-inject giả state. Screenshot + network log AFTER xác nhận đúng thứ tự Admin yêu cầu.
11. Dừng server QA tạm (`Stop-Process`).
12. Ghi `docs/bugs.md` (BUG-053), `docs/tasktodo.md` (block `<!-- BUG-053:START/END -->`), báo cáo `docs/BUG-053_PHAP_HE_ORDER_AND_GENERATION_CHECK_REPORT.md`, session log này.

## File đã đổi (trong worktree `wt/bugs`)

- `admin/places-generation-v2.js` — thêm 1 dòng sort + comment trong `renderInto()`.
- `docs/bugs.md` — thêm mục BUG-053.
- `docs/tasktodo.md` — thêm block `<!-- BUG-053:START/END -->`.
- `docs/BUG-053_PHAP_HE_ORDER_AND_GENERATION_CHECK_REPORT.md` — báo cáo mới.
- `docs/sessions/2026-11-19_BUG-053-phap-he-order-and-generation-check.md` — file này.

Không `git add/commit` gì (chưa có lệnh rõ ràng từ Admin). Không ghi DB. Không sửa file ở cây chính (hook hệ thống xác nhận chặn khi thử).

## Lệnh đã chạy (rút gọn)

```bash
# Đọc schemes từ DB thật (cây chính, read-only)
python3 -c "... sqlite3.connect('file:data/lineage.db?mode=ro', uri=True) ..."

# Gọi API thật đang chạy
curl -s "http://127.0.0.1:8080/daoanh/api/admin/ttl_v2/generation/calculate/A013813" -o _a013813_gen.json

# Kiểm cú pháp sau khi sửa
node --check admin/places-generation-v2.js   # PASS
```

Browser pane (Claude_Browser): `navigate` → `places.html?mode=lineage&focus=A013813` (BEFORE), `navigate` → `http://127.0.0.1:8099/` (AFTER, harness QA), `read_network_requests` cho cả 2.

## Câu hỏi / việc cần Admin quyết

1. Xác nhận thứ tự mới (Thiền Tông → Tào Động → Lâm Tế Tông, sort theo số đời giảm dần) đúng ý muốn, và xác nhận DONE sau khi tích hợp + re-verify bằng `places.html` thật.
2. Nghi vấn "đời 14 trùng 2 tông": có mở việc riêng để loại cạnh Pháp Viễn→Nghĩa Thanh khỏi đồ thị đếm "Lâm Tế Tông" (dùng cơ chế `dharma_edges.json` có sẵn từ T270) hay không? Hay chỉ cần thêm badge UI phân biệt `candidate`/chưa duyệt? Đây là quyết định học thuật, agent không tự chọn.
3. Tích hợp vào cây chính qua `scripts/wt_integrate.py` khi Admin đồng ý — sau đó cần re-verify bằng click thật trên `places.html` đầy đủ (không phải harness QA tĩnh).

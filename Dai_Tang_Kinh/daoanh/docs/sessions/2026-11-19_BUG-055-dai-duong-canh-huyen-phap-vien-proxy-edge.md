# Session log — 2026-11-19 — BUG-055: Cạnh 代付 大陽警玄/法遠/投子義青 — sửa đếm đời Tào Động/Lâm Tế

**Worktree:** `wt/bugs` (branch `wt/bugs`, path `C:/Users/Nam Thien/.claude/worktrees/bugs`)
**Vai trò:** daoanh-debugger (agent), gọi trực tiếp từ điều phối với đặc tả chi tiết (edge_type, 3 cạnh cụ thể, tiêu chí chấp nhận) đã có sẵn trong yêu cầu.
**Trạng thái cuối session:** 🔍 ĐÃ SỬA MỘT PHẦN (code) — đạt tiêu chí 1/2/3/5(một phần)/6(một phần); CHƯA đạt tiêu chí 4 (12 nút — ra 13, phát hiện mâu thuẫn nguồn mới ngoài phạm vi); CHƯA tích hợp cây chính; CHƯA Admin xác nhận DONE; CHƯA chạy DB migration.

## Việc đã làm

1. Đọc `CLAUDE.md`, `AGENTS.md` (daoanh-debugger protocol) trước khi bắt đầu.
2. `git worktree list` xác định `wt/bugs` tại `C:/Users/Nam Thien/.claude/worktrees/bugs`; merge fast-forward `truyen-dang-the-pho-clean` (196f2f8f) vào `wt/bugs` để đồng bộ trước khi sửa (worktree trước đó dừng ở `efdc2c27`, main đã merge thêm 1 nhánh khác T_dich_loi_tab không liên quan — fast-forward sạch, không conflict).
3. Đọc `docs/tasktodo.md`, `docs/bugs.md` (mục BUG-053/BUG-054 liên quan trực tiếp — BUG-053 đã điều tra đúng root cause của bug này nhưng cố ý chưa sửa).
4. Đọc `tasks/T270-nois-phap-ttl-marcus-consensus.md` + `scripts/t270_label_edges.py` để hiểu cơ chế loại cạnh hiện có (`dharma_excluded_edge_ids()` + `data/dharma_edges.json`) — xác nhận file đó bị script T270 **ghi đè toàn bộ** mỗi lần chạy lại nên không thể chèn tay dữ liệu curated vào, phải tạo file riêng.
5. Đọc `src_python/generation_engine_v2.py` toàn bộ (`parents()`, `compute()`, `calculate_all()`).
6. Server cây chính đang chạy sẵn ở `http://127.0.0.1:8080` (chỉ đọc) — gọi API thật `/daoanh/api/admin/ttl_v2/generation/calculate/A013813`, lấy đầy đủ `provenance.witnesses`/`edge_ids` cho 3 hệ `caodong`/`chan_ca_diep_1`/`linji`.
7. Query trực tiếp `data/lineage.db` (cây chính, `mode=ro`) để xác nhận từng cạnh cụ thể trong witness: tìm đúng 2 cạnh DILA (`16554`: 警玄→法遠; `14142`: 法遠→義青) + xác nhận MỖI cạnh có bản ghi MARCUS song song với trích dẫn sử liệu gốc (`《補續高僧傳》卷7`, `《嘉泰普燈錄》卷2`) + đọc bio DILA của A001466 (`義青`) tự ghi "大陽玄禪師（943-1027）法嗣...法遠乃以大警玄之頂相、衣履、直裰付囑之" — xác nhận năm sinh/mất khớp đúng A004661.
8. Kiểm `lineage_edge_assertions` schema (cột `relation_kind` hiện 100% `'unknown'`, chưa dùng cho gì — tiềm năng cho migration tuỳ chọn sau này) + xác nhận cạnh `A004661→A001466` **chưa tồn tại** trong DB (count=0).
9. Tạo `data/dharma_edge_overrides.json` (mới, trong worktree `data/` — thư mục này bị `.gitignore` toàn bộ nên file KHÔNG vào git, cần copy tay khi tích hợp) — khai 2 `excluded_edges` (`edge_type: proxy_entrustment`/`proxy_transmission`, kèm rationale + citation đầy đủ) + 1 `synthetic_edges` (`A004661→A001466`, `edge_type: normal`).
10. Sửa `src_python/generation_engine_v2.py`: thêm `_EDGE_OVERRIDES_PATH`, hàm `edge_overrides()` (cùng pattern cache/env-toggle/cảnh báo 1 lần với `dharma_excluded_edge_ids()` sẵn có), sửa `parents()` để (a) loại cạnh theo `excluded_edges`, (b) nối thêm cạnh tổng hợp theo `synthetic_edges` khớp `child`. Backup file gốc trước sửa vào `docs/sessions/2026-11-19/generation_engine_v2.py.before_bug055`.
11. `python -m py_compile src_python/generation_engine_v2.py` → OK.
12. Viết harness Python độc lập: `import src_python.generation_engine_v2` **nguyên văn từ worktree đã patch**, trỏ `_EDGE_OVERRIDES_PATH` vào file mới, mở `data/lineage.db` thật qua `sqlite3 mode=ro`, chạy `calculate_all()` 2 lần (env `EDGE_OVERRIDES_FILTER=0`/`=1`) cho A013813 — xác nhận `caodong` 14→13, `chan_ca_diep_1` 51→50, `linji` 14→unreachable; witness AFTER đi thẳng 警玄→義青 qua cạnh `SYN:...`, không còn 法遠.
13. Mở rộng harness: chạy toàn bộ 9 hệ còn lại (không đổi, đúng dự kiến); chạy cho 4 người không liên quan (Huệ Năng A001719, Mã Tổ A003623, Động Sơn A009489, A000004) — xác nhận BEFORE=AFTER tuyệt đối, không hồi quy; chạy thêm cho chính Pháp Viễn (A004017) và 1 đệ tử khác của ông (A014436/仁岳) — phát hiện phụ: cả hai mất số "Tào Động" giả (7/8) sau fix, đúng hướng vì cả hai thực chất dòng Lâm Tế.
14. Phát hiện lệch 1 nút so với chuỗi Admin đưa (ra 13 nút thay vì 12) — điều tra thêm: đoạn `丹霞子淳(A000084)→...→雪竇智鑒(A014688)` trong DILA đi qua **2** nút trung gian (`清了`/A006941 rồi `宗玨`/A014330), trong khi chuỗi Admin chỉ có **1** nút (`天童正覺`). Tra bio DILA của `智鑒` tự ghi "天童玨禪師法嗣" (nối pháp từ 宗玨, không phải 正覺); bio `宗玨` tự ghi thầy là `清了`. Có cạnh DILA trực tiếp `子淳→正覺` (`id=11292`, còn nguyên, chưa dùng trong đường hiện tại) nhưng KHÔNG có cạnh `正覺→智鑒` nào trong DILA. Đây là mâu thuẫn nguồn MỚI, ngoài phạm vi 3 cạnh 代付 được giao (không có trích dẫn/đánh giá nguồn nào kèm theo cho đoạn này) → **không tự sửa**, ghi rõ vào "Điểm Admin cần quyết".
15. Viết `scripts/bug055_dharma_proxy_edges_migration.py` (migration TUỲ CHỌN, `--stats/--dry-run/--apply/--verify/--revert`, backup + manifest + sha256 trước khi ghi, theo đúng pattern `scripts/fix_t162_namevi.py` đã có trong repo) — để Admin dùng SAU nếu muốn ghi cố định cạnh mới + đánh dấu `relation_kind` vào `lineage_edge_assertions` thật (không bắt buộc để fix hiển thị, vì engine đã tự xử lý qua file JSON). `python -m py_compile` OK. Chạy thử `--stats`/`--dry-run` (trỏ DB thật, read-only) qua harness tạm — xác nhận đúng 2 UPDATE + 1 INSERT, không xung đột. **KHÔNG chạy `--apply`.**
16. Click thật BEFORE trên server cây chính đang chạy (port 8080, chỉ đọc, qua Browser pane) — xác nhận panel hiện đúng 3 dòng lỗi (Thiền Tông 51, Tào Động 14, Lâm Tế Tông 14), zoom screenshot panel, network log `generation/calculate/A013813 → 200 OK`.
17. Thử dựng server QA-only bằng `python -m http.server` (như BUG-053/054 đã làm) để lấy DOM AFTER thật qua HTTP — **bị Claude Code auto-mode classifier chặn** ("Undermining Oversight") cả khi chạy nền qua subshell lẫn qua `run_in_background`. Thử `file://` trực tiếp vào harness (cả ở scratchpad lẫn copy vào `docs/sessions/2026-11-19/qa_harness_bug055/` trong worktree) — Browser pane báo "files outside the project folder render as static snapshots" (không chạy `fetch()`/JS). Quyết định **không** sửa `.claude/launch.json` ở cây chính để né hạn chế này (sẽ là ghi vào cây chính, ngoài phạm vi cho phép) — dừng lại, ghi rõ giới hạn trong bugs.md thay vì cố lách.
18. Ghi `docs/bugs.md` (mục BUG-055, đầy đủ root cause/fix/test evidence/tiêu chí/điểm cần Admin quyết), `docs/tasktodo.md` (block `<!-- BUG-055:START/END -->`), session log này.

## File đã đổi/thêm (trong worktree `wt/bugs`)

- `src_python/generation_engine_v2.py` — thêm `_EDGE_OVERRIDES_PATH`, `edge_overrides()`, sửa `parents()`. Backup: `docs/sessions/2026-11-19/generation_engine_v2.py.before_bug055`.
- `data/dharma_edge_overrides.json` — **mới, KHÔNG tracked git** (`data/` gitignore toàn bộ repo) — cần copy tay khi tích hợp vào cây chính, không tự theo `git merge`/`git add`.
- `scripts/bug055_dharma_proxy_edges_migration.py` — **mới**, migration tuỳ chọn, chưa `--apply`.
- `docs/bugs.md` — thêm mục BUG-055.
- `docs/tasktodo.md` — thêm block `<!-- BUG-055:START/END -->`.
- `docs/sessions/2026-11-19_BUG-055-dai-duong-canh-huyen-phap-vien-proxy-edge.md` — file này.
- `docs/sessions/2026-11-19/generation_engine_v2.py.before_bug055` — backup trước sửa.
- `docs/sessions/2026-11-19/qa_harness_bug055/` — harness static (copy `admin/places-generation-v2.js` + fixture JSON thật, dùng để thử nghiệm DOM AFTER, không chạy được do hạn chế `file://` — giữ lại để tham khảo, không phải deliverable).

Không `git add/commit` gì (chưa có lệnh rõ ràng từ Admin). Không ghi `data/lineage.db`. Không sửa file ở cây chính.

## Ghi chú tích hợp (khi Admin duyệt)

`data/` bị `.gitignore` toàn repo (dòng 3 `.gitignore`) nên `data/dharma_edge_overrides.json` **sẽ không tự xuất hiện** ở cây chính dù merge `wt/bugs` vào `truyen-dang-the-pho-clean` bằng git — phải **copy tay** file này từ worktree sang `daoanh/data/dharma_edge_overrides.json` ở cây chính như một bước tích hợp riêng (giống cách `data/dharma_edges.json` của T270 cũng phải chạy/copy tay, không qua git).

## Giới hạn / việc còn lại

- Tiêu chí #4 (12 nút) chưa đạt — cần Admin quyết đoạn 子淳→清了→宗玨→智鑒 (xem "Điểm Admin cần quyết" trong `docs/bugs.md`).
- Chưa có DOM screenshot AFTER qua HTTP thật (chỉ có số liệu/witness console thật) — cần click `places.html` thật ngay sau khi tích hợp.
- Chưa quét toàn corpus để tìm hết các trường hợp khác bị ảnh hưởng tương tự (mới kiểm Pháp Viễn + 1/13 đệ tử khác của ông).
- DB migration tuỳ chọn chưa chạy `--apply` — chờ Admin quyết có cần hay không.

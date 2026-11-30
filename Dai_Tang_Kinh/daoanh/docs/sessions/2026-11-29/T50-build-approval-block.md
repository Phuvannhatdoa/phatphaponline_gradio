# Session 2026-11-29 — T50 Build: khối chạy nháp + khối duyệt (Task B), GET danh sách, restart 5100

## Đã làm
- `admin/translation_progress.html` (worktree): port từ sandbox `E:\qa-tmp\local-run\daoanh\admin\translation_progress.html` (nguồn được chọn vì có đủ dtLoadDraft, dtCurrentId, dtUpdateRunButton, dt-run-reason, khối duyệt; worktree t531 không có các hàm này).
  - Thêm CSS `#dt-ui-style` trước `</head>`; khối tra cứu + S1 preflight + S2 nút chạy nháp + khối duyệt vào `#dt-pane-s1` (trước iframe wireframe). Thanh tab S0–S9 giữ nguyên.
  - JS: dtResolveId, dtLookup, dtLoadDraft, dtRunDraft, khối duyệt. Trong khối duyệt có danh sách bản duyệt (`dt-ap-existing`) đọc bằng GET và nút Rút cho mọi bản còn hiệu lực.
  - `DT_RUN_APPROVED` đặt `false` (khóa). Sandbox đang để `true`; không bật trong worktree vì yêu cầu không cho gọi model.
- `app.py` (worktree và sandbox, cùng khối code): thêm 2 route GET chỉ SELECT, cùng `_t531_admin_gate`:
  - `GET /daoanh/api/admin/term-approval` (lọc `entity_ref`, `limit` ≤ 200, cờ `revoked`)
  - `GET /daoanh/api/admin/draft-decisions` (lọc `draft_id`)

## Kiểm
- `node --check` trên inline script worktree: OK. Thẻ `<script>` mở/đóng: 1 khối thật (dòng 449 và 1468); dòng 580 chỉ là chữ trong comment.
- `ast.parse` app.py worktree và sandbox: OK.
- Bảng DB sandbox (`data\lineage.db`, mở mode=ro): có đủ term_approval, term_approval_event, openrouter_draft, openrouter_draft_decision.
- Chưa kiểm trình duyệt bằng phiên đăng nhập thật.

## Restart 5100 — CHƯA XONG
- PID 20304 (listener 5100) không dừng được: `Stop-Process` trả Access denied. Không dùng quyền cao hơn.
- Đã khởi động thử PID 1444 (pythonw, log `E:\qa-tmp\local-run\logs\app-5100-restart-20261129-221652.log`); PID này không bind được cổng và đã được dừng. Không ảnh hưởng 20304.
- Sau đó: GET `/daoanh/api/admin/term-approval` không token trả 404 (code cũ vẫn đang chạy), đúng kỳ vọng khi chưa restart.

## Còn lại / chưa làm
- Restart app 5100 với code mới: cần dừng PID 20304 (quyền admin/terminal nâng cao), rồi chạy `run_app_guarded.py app.py` với APP_PORT=5100.
- Sau restart: kiểm GET trang 200, POST term-approval không token 401, GET list không token 401.
- Sandbox admin HTML chưa đồng bộ với worktree (không thuộc yêu cầu).
- Chưa kiểm trên trình duyệt.

## Todo tiếp theo
- Admin dừng PID 20304 hoặc cấp quyền; restart; đăng nhập lại tại http://127.0.0.1:8180/daoanh/login.html.
- QA trình duyệt với phiên thật (khối duyệt, Rút, danh sách).

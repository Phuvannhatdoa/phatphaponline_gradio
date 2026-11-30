# Session 2026-11-29 — Dịch Trường: thanh tab S0–S9 (T50 worktree)

## Đã làm
- `admin/translation_progress.html`: thêm khối S0 (tra cứu ID, chỉ hiển thị, chưa nối API) và thanh `.da-tabbar` / `.da-tab` (kiểu dila_person_index.html, gạch cyan #22d3ee) với 9 tab S1–S9 trong `#tab-dich-truong`.
- S1 giữ iframe wireframe cũ (không mất nội dung); S2–S9 là placeholder rõ ràng.
- Hàm `dtSwitch()` chỉ đổi class hiển thị; không đổi logic API.
- Chỉ patch có anchor (3 Edit: CSS trước `</style>`, pane Dịch Trường, hàm JS trước deep-link). `git diff --stat`: +52, 0 dòng xóa.

## Kiểm
- `node --check` trên inline script (trích sang E:\qa-tmp\coord\build\tp_inline.js): OK.
- Chưa kiểm trên trình duyệt (không gọi server 8080 theo ràng buộc).

## Còn lại / chưa làm
- S2–S9 chưa có màn thật; S0 chưa nối tra cứu.
- Chưa backup file trước khi sửa (AGENTS §Backup) — file đã có WIP chưa commit của người khác.
- Thông báo Done: CHƯA gọi được — scripts/notify_done.ps1 không thấy ở E:/claude-worktrees/t50-merge-catalog-tab/scripts (PowerShell Test-Path = False).
otify_done.ps1`.

## Todo tiếp theo
- Nối từng màn S2–S9 khi có spec; QA trình duyệt trước/sau.

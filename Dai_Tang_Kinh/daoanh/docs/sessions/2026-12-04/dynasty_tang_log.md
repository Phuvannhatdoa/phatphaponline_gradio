# 2026-12-04 — Triều đại 唐 → Đường (S1 không mơ hồ)

## Thay đổi DB (`data/lineage.db`, bảng `dynasty_vi_manual`) — đã ghi trực tiếp vào DB chính
- Chèn 1 dòng: `dynasty_zh='唐'`, `dynasty_vi='Đường'`, `added_by='Admin xác nhận 2026-12-04'`, `added_at=2026-12-04T16:24:29.210016`.
- Chèn bằng `INSERT` (không `OR REPLACE`); trước đó kiểm tra chưa có dòng 唐.
- Backup trước khi ghi: `docs/sessions/2026-12-04/dynasty_vi_manual_before_tang.json` (7 dòng gốc, nằm trong cây chính).
- Sau ghi: bảng có 8 dòng.
- Script: `E:\claude-worktrees\_tmpcheck\dynasty_tang_insert.py`.

## Bằng chứng
- `dila_catalog_works`: `唐` → `Đường` 910 dòng (chỉ có một cách dịch, đã kiểm).
- `namevi_map_places` id 60747: `唐` → `Đường Quốc` (reviewed) là tên nước/địa danh, không phải triều đại. Đây là nguồn gây mơ hồ ban đầu.

## Thay đổi code (worktree `wt/s1-dynasty`, chưa tích hợp)
- Thêm `_t531_verified_pairs(conn)` trong `app.py`. Với Hán là tên triều đại (có trong `dynasty_vi_manual` hoặc `dila_catalog_works.dynasty_zh`), chỉ dùng cặp từ nguồn triều đại; cặp địa danh/glossary/catalog cùng Hán bị loại. Các Hán khác giữ nguyên.
- Thay khối gom cặp trùng lặp ở `_or_trial_person` và ở luồng S2 bằng hàm này.
- Test: `tests/test_t531_verified_pairs.py` (4 test, pass).

## Kiểm chứng trên DB thật (chỉ đọc)
- `classify_terms(["唐"])` → verified `唐: Đường`, không mơ hồ.
- `幽州` vẫn mơ hồ (`Phạm Dương Quận` / `U Châu`): dòng `namevi_map_places` id 60971 còn `reviewed`. Chưa xử lý, chờ Admin quyết.

## Chưa làm
- Dòng `translation_glossary` id 542 (`義` → cả câu trích) vẫn `is_locked=1`, chưa xóa.
- Dòng 60971 (`幽州` → `Phạm Dương Quận`) chưa đổi trạng thái.
- Chưa chạy lại "Chạy nháp" để xem bản nháp mới.

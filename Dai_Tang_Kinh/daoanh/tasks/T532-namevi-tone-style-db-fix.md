---
id: T532
title: Sửa dấu thanh kiểu cũ trong name_vi (địa danh, người) — lớp dữ liệu
status: pending
owner: admin
related: [T427, T531]
---

# T532 — Dấu thanh kiểu cũ trong name_vi (sửa DB hàng loạt)

## Triệu chứng
Trang `admin/namevimap.html`, Tab 5, cột "name_vi hiện tại" hiện "Long Hoá Trấn" thay vì "Long Hóa Trấn" (dấu sắc trên o, kiểu hiện đại). Lỗi lan sang nhiều dòng do bảng từ điển sinh tên.

## Nguyên nhân đã xác minh
- `hanviet_fallback (ch, hv)`: 219 / 8.650 ký tự lưu sẵn dấu kiểu cũ (化→hoá, 翠→thuý, 汊→xoà, 畏→uý).
- `bulk_transliterate.py` tra từng ký tự qua bảng này → `namevi_map_places.name_vi`.
- Không phải lỗi render/NFC-NFD (đã loại trừ).

## Mức ảnh hưởng (đo, chỉ đọc)
| Bảng | Cột | Tổng | Lệch |
|---|---|---|---|
| namevi_map_places | name_vi | 60.468 | 1.402 |
| name_vi_map | name_vi | 46.850 | 570 |
| codex_place_name | name_vi | 59.353 | 5 |
| ai_place_name | name_vi_ai | 50.341 | 0 |

## Đã làm (không đổi DB)
Chuẩn hóa dấu kiểu mới ở tầng API `/daoanh/api/places/vi-map` (commit `ad812c50`, đã tích hợp). Các trang đọc trực tiếp bảng (places.html, Nexus, search FTS, `bulk_transliterate.py` chạy lại) vẫn hiện dấu cũ cho tới khi task này xong.

## Việc cần làm (CHƯA làm — chờ Admin duyệt)
1. Sửa 219 dòng `hanviet_fallback.hv` sang kiểu mới.
2. Migration idempotent cập nhật `namevi_map_places.name_vi` (1.402 dòng), `name_vi_map.name_vi` (570 dòng), `places_pending.name_vi` nếu có.
3. Dry-run xuất danh sách trước/sau; backup trước khi apply; có `--revert`.
4. Theo AGENTS.md: KHÔNG `--apply` khi chưa có `approvals/T532.approved` khớp hash dry-run.

## Câu hỏi cho Admin
- Duyệt phạm vi 1–3 ở trên?
- Có muốn sửa cả `bulk_transliterate.py` để lần chạy sau không sinh lại dấu cũ?

## Kiểm chứng sau khi làm
- Dry-run: số dòng đổi khớp 1.402 / 570.
- Không có dòng nào thay đổi ngoài nhóm oa/oe/uy âm mở.
- Tab 5 và places.html hiển thị "Hóa" đúng.

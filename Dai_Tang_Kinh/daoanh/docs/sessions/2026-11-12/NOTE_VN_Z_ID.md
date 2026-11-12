# Ghi chú: các dòng khai tổ VN cần cấp / cập nhật mã Z

Quy ước (Admin 2026-11-12): mã DILA (A-ID) cho khai tổ quốc tế; mã Z (`zq_code`) cho thiền sư Việt Nam.

## A. Dòng VN đã có trong `lineage_founders` nhưng chưa dùng mã Z (cần Admin quyết)

| Dòng (lineage_name) | khai_to_id hiện tại | Khai tổ | Ghi chú |
|---|---|---|---|
| Dòng Lâm Tế Gia Phổ Việt Nam | A001513 (DILA) | Đạo Mân Mộc Trần | Admin đã chọn DILA A001513; không cần Z |
| Dòng Lâm Tế Chúc Thánh Việt Nam | minh_hai_phap_bao | Minh Hải Pháp Bảo | slug, chưa có mã Z |
| Dòng Lâm Tế Liễu Quán Việt Nam | thiet_dieu_lieu_quan | Thiệt Diệu Liễu Quán | slug đã thống nhất; mã Z chưa có |
| Nguyên Thiều Siêu Bạch | nguyen_thieu_sieu_bach | (node trung gian, không phải khai tổ dòng) | Không có dòng riêng trong bảng |

## B. Dòng VN còn thiếu khai tổ, cần mã Z

| Dòng (JSON id) | Khai tổ | Trạng thái mã | Việc cần làm |
|---|---|---|---|
| Thiền Phái Trúc Lâm (TrucLam) | Trần Nhân Tông | `vn_person_authority.zq_code = Z00001` (verified), `is_lineage_founder = 0`, chưa có đời | Admin xác nhận Z00001; quyết định có đặt cờ khai tổ không; cần số đời |
| Lâm Tế Đàng Trong (LamTeDT) | Lương Thân Chủy Ngôn | Không tìm thấy trong DB | Cần Admin cấp mã Z |
| Tào Động Việt Nam (TaoDongVN) | Thông Giác Thủy Nguyệt | Không tìm thấy trong DB | Cần Admin cấp mã Z |
| Thảo Đường VN (ThaoDuong) | Thảo Đường (dòng Thảo Đường VN, khác Kinh Triệu Thảo Đường A027194) | Chưa có ID | Cần Admin cấp mã Z |

## C. Không thuộc diện Z

- Tỳ Ni Đa Lưu Chi: khai tổ Ấn Độ/Trung Hoa, dùng DILA/Marcus A000851 (đề xuất, chờ duyệt). Không phải thiền sư VN.
- Vô Ngôn Thông: `vo_ngon_thong` (đời 37) trong `vn_person_authority`; người Trung Hoa, không cần Z.

## Trạng thái

- Ghi chú này chỉ nằm trong worktree, chưa commit, chưa tích hợp.
- Chưa ghi gì vào DB. Các dòng B sẽ ghi cùng lúc khi có đủ mã Z.

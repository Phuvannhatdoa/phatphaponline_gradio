---
name: han-van-phat-hoc-tra-cuu
description: Tra cứu CHỈ ĐỌC cho các chuỗi Hán đang chờ duyệt (pending_name_slots status=open) trong Đạo Ảnh. Đối chiếu với nguồn đã xác minh và nguồn chưa xác minh, phân loại READY/CONFLICT/CANDIDATE/NONE, rồi lập báo cáo đề xuất để Admin chọn từ ngữ Việt. Dùng khi Admin hỏi "chuỗi này dịch thế nào", "kiểm tra từ đang chờ duyệt", "đề xuất cách gọi cho tên/địa danh Hán", hoặc trước khi duyệt một đợt tên.
---

# Hán Văn Phật Học — Tra cứu từ ngữ chờ duyệt

## Mục đích
Giúp Admin chọn cách gọi Việt cho chuỗi Hán chờ duyệt bằng bằng chứng, không tự đoán.
Skill **không ghi DB**, không sửa bảng xác minh, không gọi LLM để phiên âm.

## Nguyên tắc cứng (theo Q5 và CLAUDE.md)
1. Không phiên âm tên riêng. Chỉ đề xuất đích Việt có nguồn trong DB hoặc nguồn tra cứu được.
2. Tên Việt trong `people.name_vi` và `namevi_map_places` (chưa có dấu xác minh) là **curated/auto**, không phải căn cứ READY. CLAUDE.md ghi mọi tên Việt do ZQ tạo (confidence 0.5).
3. Chỉ bảng tầng **human** (`translation_glossary` đã khoá, `vn_person_authority` verified, `person_display_names`, `canonical_decision`) mới làm trạng thái READY.
4. Báo cáo là đề xuất. Admin quyết định và lưu qua tab đã có (`pending_names.html`, `dila_person_index.html`, `dila_index.html`).

## Cách chạy
```powershell
python -X utf8 .claude/skills/han-van-phat-hoc-tra-cuu/scripts/lookup.py `
  "<đường dẫn lineage.db>" "docs/sessions/<YYYY-MM-DD>/lookup_report.md"
```
Kết nối `mode=ro`. Bảng hoặc cột không tồn tại thì bỏ qua, không đoán.

## Trạng thái
| Trạng thái | Ý nghĩa | Việc của Admin |
|---|---|---|
| READY | Đúng 1 đích Việt ở tầng human | Xác nhận |
| CONFLICT | ≥2 đích Việt khác nhau ở tầng human | Chọn một, ghi lý do |
| CANDIDATE | Chỉ có ứng viên curated/auto | Chọn hoặc tra nguồn ngoài |
| NONE | Không có ứng viên trong DB | Tra nguồn ngoài (DILA/CBETA), rồi nhập |

## Quy trình đề xuất
1. Chạy script, đọc báo cáo.
2. Với mỗi chuỗi CANDIDATE hoặc CONFLICT, nêu: ứng viên, tầng, số ID bị ảnh hưởng.
3. Nếu hai ứng viên khác nhau chỉ ở âm (ví dụ 一行: Nhất Hành / Nhất Hàng), đề xuất giữ cả hai để Admin đối chiếu nguồn gốc, không tự chọn.
4. Với chuỗi NONE, đề nghị tra nguồn ngoài. Không tự phiên âm.
5. Ghi kết luận vào báo cáo dưới dạng đề xuất, không lưu vào bảng.

## Giới hạn
- Chưa có tra cứu nguồn ngoài (DILA/CBETA trực tuyến). Mục NONE cần làm thủ công.
- Chưa phát hiện được biến thể Hán (chữ giản, chữ dị) giữa các bảng.
- `entity_type` trong `pending_name_slots` đang trống, nên không phân được người và địa danh bằng cột này.

---
name: dila-accuracy-check
description: Kiểm độ chính xác website Đạo Ảnh cho MỘT nhân vật DILA mỗi lần. Chọn một ID, đối chiếu DB hệ thống và API website với trang DILA gốc (authority.dila.edu.tw). Báo DONE nếu đúng; nếu sai thì chỉ ra trường nào, link hệ thống nào, lệch so với DILA ra sao. Use when the user asks to check accuracy, kiểm độ chính xác, QA một ID, so sánh với DILA, or gives a places.html lineage link or dila_person_index link to verify.
---

# DILA Accuracy Check

Skill kiểm tra một ID nhân vật mỗi lần. Chuẩn kiểm nằm ở
`docs/process/QA_TESTER_ACCURACY_STANDARD.md` (đọc khi cần tiêu chí chi tiết).

## Đầu vào

- Mặc định: không có ID → script tự chọn ngẫu nhiên một ID DILA (`A…`) chưa kiểm.
- Người dùng có thể chỉ định ID, ví dụ `A000294`, hoặc đưa link như
  `places.html?mode=lineage&focus=A000294`. Khi có link, lấy phần `focus=` làm ID.
- Mỗi lần chỉ kiểm **một** ID.

## Các bước

1. Vào thư mục `daoanh/` của worktree đang làm việc.
2. Chạy:
   ```
   python -X utf8 scripts/qa_accuracy_check.py            # ID ngẫu nhiên chưa kiểm
   python -X utf8 scripts/qa_accuracy_check.py --id A000294
   ```
   Script đọc DB `data/lineage.db` ở chế độ chỉ đọc (`mode=ro`), gọi API
   `http://127.0.0.1:8080/daoanh/api/person/<ID>/profile` và tải trang DILA
   `https://authority.dila.edu.tw/person/search.php?aid=<ID>`.
3. Đọc báo cáo vừa sinh ở `docs/qa_reports/accuracy/<YYYY-MM-DD>_<ID>.md`.
4. Nếu script báo `CHƯA KIỂM ĐƯỢC` (không tải được DILA):
   - Thử lấy trang DILA bằng web-fetch hoặc WebSearch với đúng URL trên.
   - Nếu vẫn không đọc được trang gốc, kết luận **CHƯA KIỂM ĐƯỢC**. Không báo DONE.
5. Với mục lệch mà bạn không chắc (ví dụ chữ Hán dị thể, tên tăng sĩ), tìm thêm
   nguồn thứ hai bằng WebSearch (chế độ standard trước; extended khi kết quả mỏng).
   Ghi rõ nguồn phụ trong báo cáo, không thay thế DILA làm nguồn chính.

## Quy tắc kết luận

| Kết luận | Điều kiện |
|---|---|
| **DONE** | Mọi trường đối chiếu được đều khớp giữa DB, website và DILA |
| **SAI** | Có ít nhất một trường lệch DILA, hoặc DB lệch website |
| **CẦN XÁC NHẬN** | Không có lỗi, nhưng có trường DILA không ghi (ví dụ phái) hoặc quan hệ thừa so với DILA |
| **CHƯA KIỂM ĐƯỢC** | Không đọc được trang DILA gốc |

Script đã tự chuẩn hóa: bỏ tiền tố 釋 khi so tên tăng sĩ; năm đổi sang Công nguyên
(`+0602` → 602). Chữ dị thể như 靖/靜 KHÔNG tự coi là khớp, phải ghi vào báo cáo.

## Cách báo cáo cho người dùng

**Nếu DONE:**

> **DONE** — A000294 (Huyền Trang): khớp DB, website và DILA ở mọi trường đối chiếu.
> Báo cáo: `<đường dẫn .md>`

**Nếu SAI:** liệt kê từng lỗi, mỗi lỗi kèm ba thứ:

1. Trường và giá trị: hệ thống trả gì, DILA ghi gì.
2. Link hệ thống trả về sai: `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=<ID>`
   và `http://127.0.0.1:8080/daoanh/api/person/<ID>/profile`.
3. Link DILA để đối chiếu: `https://authority.dila.edu.tw/person/search.php?aid=<ID>`.

Ví dụ với A000294: năm sinh hệ thống là 2024 nhưng DILA ghi 602; năm mất là 1787 nhưng DILA ghi 664.
Giá trị 2024 và 1787 là số trang trích dẫn bị đọc thành năm.

## Ràng buộc (bắt buộc)

- Chỉ đọc. Không INSERT, UPDATE, DELETE, không đổi schema, không sửa code hay HTML.
- Không sửa lỗi. Lỗi tìm được chuyển cho `daoanh-debugger` kèm ID và đường dẫn báo cáo.
- Không tự báo Admin xác nhận DONE của task. Chỉ Admin chốt DONE.
- Dùng `127.0.0.1`, không dùng `localhost`.
- Không ghi API key hoặc nội dung `.env` vào báo cáo.
- Mọi file ghi ra (báo cáo, log) nằm trong worktree, không ghi vào cây chính.
- Trả lời người dùng bằng tiếng Việt.

## Log và chống lặp ID

Mỗi lần chạy thêm một dòng vào `docs/qa_reports/accuracy/accuracy_check_log.jsonl`.
Khi chọn ngẫu nhiên, script bỏ qua các ID đã có trong log. Hết vòng thì bắt đầu lại.

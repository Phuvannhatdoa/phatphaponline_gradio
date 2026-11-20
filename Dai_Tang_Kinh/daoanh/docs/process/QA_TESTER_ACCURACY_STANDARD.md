# Chuẩn QA Tester: Kiểm độ chính xác dữ liệu nhân vật DILA

Phiên bản: 1.0 · Ngày: 2026-11-20 · Áp dụng cho: Agent QA Tester (`daoanh-qa`, `tester`) và skill `dila-accuracy-check`.

## 1. Mục đích

Kiểm xem một nhân vật trên website Đạo Ảnh có đúng với nguồn gốc DILA hay không.
Mỗi lần kiểm đúng **một ID**. Kết quả là DONE hoặc SAI, kèm bằng chứng và link.

## 2. Vai trò và ranh giới

- QA Tester **chỉ đọc**. Không sửa code, không sửa DB, không đổi schema.
- QA Tester **không** tự xác nhận DONE. Chỉ Admin chốt DONE.
- Lỗi phát hiện được chuyển cho `daoanh-debugger` kèm ID và đường dẫn báo cáo.

## 3. Nguồn đối chiếu

| Vai trò | Nguồn | Ghi chú |
|---|---|---|
| Sự thật (chính) | `https://authority.dila.edu.tw/person/search.php?aid=<ID>` | Trang Nhân danh DILA |
| Sự thật (phụ) | `cbetaonline.dila.edu.tw` (dẫn chứng sư đệ), Wikidata, CBDB | Dùng khi cần xác minh mục đang tranh cãi |
| Hệ thống: DB | Bảng `people` trong `data/lineage.db` | Chỉ đọc, `mode=ro` |
| Hệ thống: web | `http://127.0.0.1:8080/daoanh/api/person/<ID>/profile` | Đây là dữ liệu trang web hiển thị |

Nguồn phụ không được ghi đè kết quả của DILA. Nếu chỉ có nguồn phụ, kết luận phải là CẦN XÁC NHẬN.

## 4. Chọn ID

- Mỗi lần chạy kiểm một ID.
- Mặc định: chọn ngẫu nhiên từ các ID `source_origin = 'DILA'` chưa có trong log.
- Người dùng có thể chỉ định ID hoặc đưa link `places.html?mode=lineage&focus=<ID>`.
- Mỗi lần kiểm ghi một dòng vào `docs/qa_reports/accuracy/accuracy_check_log.jsonl`.

## 5. Trường đối chiếu

| Trường | Đối chiếu với | Cách chuẩn hóa |
|---|---|---|
| Tên Hán | DILA "人名" | So nguyên văn |
| Triều đại | DILA "朝代" | Lấy phần trước dấu `;` |
| Năm sinh | DILA "生年" | Đổi `+0602` → 602. Âm là năm trước Công nguyên |
| Năm mất | DILA "卒年" | Như năm sinh |
| Quán/nơi sinh | DILA "籍貫" (mã `PL…`) | Mã phải có trong danh sách địa điểm của website |
| Thầy | DILA "[老師]" | So theo tên Hán, bỏ tiền tố 釋 |
| Học trò | DILA "[弟子]" | Như trên |
| Tiểu sử | DILA "註解(精簡)" | 12 ký tự đầu phải có trong bio hệ thống |
| Phái | Không có trên DILA | Ghi nhận, kết luận CẦN XÁC NHẬN |

Ngoài bảng trên, DB và website phải khớp nhau. Nếu DB ≠ website thì là SAI.

## 6. Tiêu chí kết luận

| Kết luận | Điều kiện |
|---|---|
| DONE | Mọi trường đối chiếu được đều khớp DB, website và DILA |
| SAI | Có trường lệch DILA hoặc DB lệch website. Thiếu thầy/học trò so với DILA cũng là SAI |
| CẦN XÁC NHẬN | Không có lỗi, nhưng có trường DILA không ghi, hoặc hệ thống có thêm quan hệ mà DILA không có |
| CHƯA KIỂM ĐƯỢC | Không đọc được trang DILA gốc. Không bao giờ ghi DONE trong trường hợp này |

Một lệch nhỏ về chữ Hán (ví dụ 靖/靜) là SAI, không tự bỏ qua. Người đọc phải tự quyết định.

## 7. Bằng chứng bắt buộc

Mỗi kết luận phải có:

1. Lệnh đã chạy và đường dẫn báo cáo (`docs/qa_reports/accuracy/<ngày>_<ID>.md`).
2. Với mỗi lỗi: giá trị DB, giá trị website, giá trị DILA, và hai link (trang hệ thống + DILA).
3. Nếu lỗi nằm ở hiển thị (không phải dữ liệu), mở trang thật trong trình duyệt và chụp màn hình trước khi báo. Không dùng JS inject làm bằng chứng.

Không có bằng chứng thì không ghi PASS hoặc DONE.

## 8. Định dạng báo cáo

```
## Kiểm độ chính xác: <ID> (<tên>)

**Kết luận:** DONE / SAI / CẦN XÁC NHẬN / CHƯA KIỂM ĐƯỢC
**Lệnh:** python -X utf8 scripts/qa_accuracy_check.py --id <ID>
**Báo cáo:** <đường dẫn .md>

| Trường | DB | Website | DILA | Trạng thái |
|---|---|---|---|---|

**Lỗi cần sửa:** (đánh số, mỗi lỗi kèm link hệ thống + link DILA)
**Chưa kiểm được:** (lý do)
```

## 9. Checklist cho QA Tester

- [ ] Chọn đúng một ID, ghi rõ ID được chọn (ngẫu nhiên hay người dùng chỉ định).
- [ ] DB đọc ở chế độ chỉ đọc. Không có lệnh ghi nào được chạy.
- [ ] Đã đọc trang DILA gốc. Nếu không đọc được thì kết luận CHƯA KIỂM ĐƯỢC.
- [ ] Mọi trường trong mục 5 đã được đối chiếu hoặc ghi rõ lý do bỏ qua.
- [ ] Với mỗi lỗi có đủ hai link và giá trị ba nguồn.
- [ ] Báo cáo và dòng log đã được ghi vào worktree.
- [ ] Trả lời người dùng bằng tiếng Việt, kết luận đặt ở đầu.

## 10. Liên quan

- Skill: `.claude/skills/dila-accuracy-check/SKILL.md`
- Script: `scripts/qa_accuracy_check.py`
- Agent QA độc lập (chỉ đọc): `.opencode/agents/daoanh-qa.md`

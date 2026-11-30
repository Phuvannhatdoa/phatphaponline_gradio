# 2026-11-20 · Skill kiểm độ chính xác DILA + chuẩn QA Tester

Nhánh: `wt/qa-accuracy-skill` (worktree `qa-accuracy-skill`). Chưa tích hợp vào cây chính, chờ Admin duyệt rồi mới chạy `scripts/wt_integrate.py`.

## Đã làm

- Tạo skill `.claude/skills/dila-accuracy-check/SKILL.md`: chọn một ID mỗi lần, đối chiếu DB + API website + trang DILA, trả DONE hoặc SAI kèm link.
- Tạo script `scripts/qa_accuracy_check.py` (stdlib, chỉ đọc DB ở `mode=ro`).
  - Chọn ID ngẫu nhiên chưa kiểm hoặc nhận `--id`.
  - Ghi báo cáo `.md` và `.json` vào `docs/qa_reports/accuracy/`, thêm dòng vào `accuracy_check_log.jsonl`.
- Tạo chuẩn `docs/process/QA_TESTER_ACCURACY_STANDARD.md` cho Agent QA Tester.
- Chạy thử một lần trên A000294 (từ link `places.html?mode=lineage&focus=A000294`).

## Kết quả lần chạy thử A000294: SAI

| Trường | Hệ thống (DB = web) | DILA |
|---|---|---|
| Năm sinh | 2024 | 602 |
| Năm mất | 1787 | 664 |
| Thầy | 戒賢 | 戒賢, 勝軍 (thiếu 勝軍) |
| Học trò | thiếu 道昭, 玄覺, 慧立, 明恂, 會隱, 棲玄, 義褒; có 釋靖邁 (DILA: 靜邁) | |

Nguyên nhân năm sai: 2024 và 1787 là số trang trích dẫn (佛光:2024, 佛百:1787.1), bị đọc nhầm thành năm. Chưa sửa code.

Cần Admin xác nhận: phái DB ghi "Thiền Tông", trong khi DILA ghi Huyền Trang là 唯識宗 (Duy Thức). DILA không có trường phái nên không tự kết luận.

## Chưa làm

- Chưa sửa lỗi năm sinh/mất (thuộc `daoanh-debugger`).
- Chưa cập nhật tasktodo/progress.
- Chưa chạy skill trên nhiều ID để kiểm độ ổn định.

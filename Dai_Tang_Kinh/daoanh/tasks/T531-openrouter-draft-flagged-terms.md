---
id: T531
title: OpenRouter dịch nháp + đánh dấu phiên âm thuật ngữ chờ Admin xác minh (lần 1), dùng glossary đã xác minh (lần 2)
status: in_progress
created: 2026-11-27
updated: 2026-11-27
owner: daoanh-debugger
module: Translation / OpenRouter trial
priority: high
parent: CLAUDE.md §22 (phân loại OpenRouter), AGENTS.md §21
plan_approved_at: "2026-11-27 (Admin phê chuẩn đề xuất 4 bước + ràng buộc: OpenRouter chỉ dịch nháp + đánh dấu phiên âm; không ghi translation_cache/translation_glossary; Pass chỉ do Admin)"
plan_doc: docs/plans/T531-openrouter-draft-flagged-terms.md
done_when: >
  (1) Lần dịch 1 của A003623 (馬祖道一) tạo bản nháp trong openrouter_draft, các thuật ngữ chưa có
      trong glossary đã xác minh được đánh dấu highlight, không ai tự ghi glossary.
  (2) Sau khi Admin xác minh và ghi glossary cho từ đó, lần dịch 2 dùng đúng cụm glossary, không highlight lại từ đó.
  (3) Mọi kết quả OpenRouter nằm ngoài translation_cache và translation_glossary (kiểm bằng đếm trước/sau).
  (4) Test đơn vị đạt; QA độc lập (daoanh-qa) đạt; Admin xác nhận DONE.
---

# T531 — OpenRouter dịch nháp + đánh dấu phiên âm chờ xác minh

Chi tiết thiết kế: `docs/plans/T531-openrouter-draft-flagged-terms.md`.

## Phạm vi
- Thay luồng `_or_trial_person` (app.py): từ "dịch cả thẻ + chấm QC" sang "dịch nháp + đánh dấu thuật ngữ".
- Thêm hàm thuần kiểm tra nguồn (glossary khớp đúng Hán + âm Việt đã xác minh; `confirm_vi_form` đã có ở worktree bulk-pass).
- Ghi kết quả vào `openrouter_draft` (đã có). Không ghi `translation_cache`, `translation_glossary`.

## Ngoài phạm vi
- Không gọi Codex, không đổi luồng dịch chính thức.
- Không tự Pass. Không tự ghi glossary (Admin làm qua tab xác minh).

## Trạng thái
- Bước 0 (hiện tại): viết plan + task, chưa sửa code.
- Bước 1: test thuần cho chọn thuật ngữ đã xác minh và đánh dấu.
- Bước 2: viết lại `_or_trial_person` theo plan, không ghi DB ngoài `openrouter_draft`.
- Bước 3: chạy A003623 lần 1 (sau sao lưu DB, có Admin duyệt), rồi lần 2 sau khi Admin xác minh.

## Ràng buộc (không thương lượng)
- Pass chỉ do Admin. OpenRouter không phải căn cứ Pass.
- Trước mọi lần ghi DB: sao lưu vào `E:\Backup 2025\QuaiTieuTu\db_backup_2026-11-26\`, dry-run trước.
- Tên Việt chỉ lấy từ nguồn đã xác minh (lexicon/Phật Quang, glossary đã duyệt). Không tự phiên âm.
- Làm trong worktree `wt/t531-openrouter-draft-flagged`, không sửa cây chính, không commit khi chưa được yêu cầu.

# T531 — OpenRouter dịch nháp + đánh dấu phiên âm chờ Admin xác minh

Trạng thái: ĐÃ PHÊ CHUẨN (Admin, 2026-11-27). Task: `tasks/T531-openrouter-draft-flagged-terms.md`.

## 1. Mục tiêu
OpenRouter là công cụ dịch **nháp**. Nó không được tự quyết tên riêng và không được coi phiên âm của mình là đúng. Mục tiêu:
- Lần dịch 1: bản nháp hoàn chỉnh, với các thuật ngữ chưa có trong glossary đã xác minh được **đánh dấu** để Admin xác minh thủ công.
- Lần dịch 2: thuật ngữ Admin đã xác minh và ghi vào glossary được dùng trực tiếp, **không đánh dấu lại**.
- Số thuật ngữ đánh dấu càng ít càng tốt. Phần lớn phải lấy từ `lexicon` và Phật Quang Đại Từ Điển.

## 2. Vai trò từng bên
| Bên | Việc làm | Không được làm |
|---|---|---|
| OpenRouter | Dịch nháp toàn bộ nguồn. Với mỗi thuật ngữ, dùng âm đã có trong glossary đã xác minh nếu khớp Hán. Nếu chưa có, đề xuất phiên âm và đánh highlight. | Tự quyết tên riêng; coi phiên âm của mình là đúng; ghi glossary; Pass |
| Hệ thống (code mình) | Đối chiếu Hán với `alt_names` DILA, glossary, `lexicon`; kiểm tra âm Việt bằng `confirm_vi_form` (≥2 nguồn độc lập); ghi `openrouter_draft` | Dùng nguồn LLM (`codex_*`) làm căn cứ |
| Admin | Xác minh thủ công từng từ highlight với lexicon/Phật Quang; ghi glossary qua tab xác minh; quyết Pass | — |

## 3. Quy trình
**Lần dịch 1**
1. Lấy nguồn Hán của ID. Với thuật ngữ/tên riêng, xác định Hán chính xác.
2. Tra glossary theo Hán chính xác. Nếu có dòng **đã xác minh** → đưa âm Việt đó vào bản nháp, không đánh dấu.
3. Nếu chưa có → OpenRouter đề xuất phiên âm và đánh highlight `[?phiên âm]`. Phiên âm này chưa được dùng làm căn cứ.
4. Lưu bản nháp vào `openrouter_draft` (kèm danh sách highlight). Không ghi `translation_cache`, `translation_glossary`.
5. Báo số thuật ngữ highlight để Admin biết cần xác minh bao nhiêu từ.

**Admin xác minh**
6. Đối chiếu từng từ highlight với `lexicon` và Phật Quang. Đạt → Admin ghi vào glossary (qua tab xác minh, không phải OpenRouter).

**Lần dịch 2**
7. Từ đã có trong glossary đã xác minh được dùng trực tiếp, không highlight.
8. Từ còn lại vẫn highlight, lặp lại bước 6.

## 4. Luật khớp glossary (lần 1 và 2)
- Khớp theo **Hán chính xác** (không khớp lỏng).
- Chỉ tính dòng glossary có trạng thái đã xác minh (không tính `codex_*` hay bản do LLM sinh).
- Nếu cùng Hán có nhiều âm Việt đã xác minh → không tự chọn, đánh highlight để Admin quyết.

## 5. Luật xác minh phiên âm (highlight)
- Hán của ứng viên phải khớp `alt_names` DILA và chứa lõi tên chính (`_t530_dila_altname_4char` / `pick_alt_form`).
- Âm Việt phải kết thúc bằng âm tên chính và có ≥2 nguồn độc lập trong `lexicon` (`confirm_vi_form`).
- Nếu không đạt → giữ highlight, không tự sinh âm.

## 6. Điều kiện chấp nhận
- Test thuần cho khớp glossary, đánh dấu, và lần 2 không highlight lại (không DB).
- Chạy A003623 lần 1 (sau sao lưu và dry-run): ghi đúng 1 dòng `openrouter_draft`; đếm `translation_cache` và `translation_glossary` trước/sau không đổi.
- Admin xác minh một từ, ghi glossary, chạy lần 2: từ đó không còn highlight.

## 7. Rủi ro đã biết
- Bảng `openrouter_trial` cũ dùng luồng "dịch cả thẻ + QC" và sẽ không còn là đường chính; cần quyết có giữ làm tham chiếu không.
- Thuật ngữ 1 chữ có thể bị over-match; cần ngưỡng độ dài.
- Ổ C đang bị khóa cho session; worktree tạo bằng `wt_new.py` nằm ở C. Dùng bản E (`E:/claude-worktrees/t531-openrouter-draft-flagged`).

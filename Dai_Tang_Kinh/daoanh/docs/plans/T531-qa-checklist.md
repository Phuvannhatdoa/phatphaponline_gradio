# T531 — Checklist QA độc lập (gói cho người kiểm)

Trạng thái:
- **Code: tự kiểm bởi người viết code, CHƯA QA độc lập trên code.** Không dùng kết quả tự kiểm làm bằng chứng đạt.
- **Thiết kế: đã QA 5 vòng giữa Claude và Codex (2026-11-27).** Admin phê chuẩn B8 PA1, B7, B9 về nguyên tắc và phạm vi pilot `partial`/`unverified`.
- Phê chuẩn thiết kế **không** cho phép chạy pilot, ghi DB, migrate, gọi model hay triển khai code.

Đặc tả đối chiếu: `T531-openrouter-draft-flagged-terms.md` **bản v3**. Sổ QA ở §18, kế hoạch code ở §19 của file đó. Mục nào trong checklist mâu thuẫn với bản v3 thì bản v3 có hiệu lực.

## Artifact hiện hành
- Worktree: `E:/claude-worktrees/t531-openrouter-draft-flagged`, HEAD `5124e98a`, có thay đổi chưa commit.
- Bằng chứng tự kiểm **hiện hành**: `E:/claude-worktrees/t531-qa-evidence-r3/` (`pytest.log`, `tracked.patch`, `diffstat.txt`, `sha256.txt`, `head.txt`, `status.txt`). `pytest.log`: 54 passed, `PYTEST_EXIT=0`.
- Bằng chứng **đã thay thế**: `t531-qa-evidence-r2/`. Không dùng để kết luận.
- Lệnh tái chạy: `python -X utf8 -m pytest -v tests/test_or_draft_rules.py tests/test_or_trial_person.py tests/test_or_review_person.py` trong `Dai_Tang_Kinh/daoanh`.

## Nhóm A — mục đã có code, cần QA độc lập
Trạng thái ghi theo tự kiểm. "Đạt tự kiểm" không phải "đạt".

| # | Yêu cầu (§ bản v3) | Vị trí code | Test tự kiểm | Trạng thái |
|---|---|---|---|---|
| 1 | Không gọi Codex trong T531 (§9) | `app.py`: `_or_trial_person`, `_or_review_person`, `_or_draft_queue` | `test_no_codex_or_pass_in_t531_functions` (kiểm tĩnh) | CẦN QA: đọc tay luồng thực thi; test tĩnh chỉ kiểm chuỗi trong dòng code |
| 2 | Dịch nháp dùng ERNIE, ghim ID (§2) | `or_draft_rules.DRAFT_MODEL`, `app._or_trial_person` | `test_or_trial_person` không kiểm tham số model | CẦN QA: xác nhận model truyền vào `chat` |
| 3 | Đánh giá kiểm nghĩa dùng `nvidia/nemotron-3.5-lightning:free` qua OpenRouter (spec v5), ghim ID, không fallback, không dùng `openrouter/free`. Code hiện còn ghim Ling trong `REVIEW_MODELS`: **LỆCH spec v5, chưa sửa** | `or_draft_rules.REVIEW_MODELS`, `app._or_review_person` | `test_pinned_reviewer_then_recommend_codex` | **LỆCH (QA C4):** endpoint nhận model tùy ý từ request (`app.py:24662`, `24598`) |
| 4 | Gemma không nằm trong pilot; Nemotron là người kiểm nghĩa theo spec v5; `openrouter/free` cấm trong pilot/production (§2) | `REVIEW_MODELS`, `app._or_review_person` | Một phần qua `test_review_prompt_does_not_ask_to_translate` | **CHƯA KHỚP v5:** code chưa có Nemotron và chưa chặn `openrouter/free`. CẦN QA: xác nhận không có chỗ nào khác gọi model ngoài danh sách ghim |
| 5 | Thuật ngữ do code kiểm, không do model (§3) | `classify_terms`, `find_glossary_hits`, `check_verified_used` | `test_or_draft_rules` | CẦN QA: model có thể bỏ thuật ngữ khỏi `terms`; chưa có quét độc lập (xem Nhóm B) |
| 6 | Đã xác minh = có bản ghi duyệt B9 còn hiệu lực, đúng thực thể và phạm vi; `is_locked=1` không đủ (§3 v3, B8 PA1) | `_or_trial_person` đọc `translation_glossary WHERE is_locked = 1` (`app.py:24516`) | `test_unlocked_glossary_row_is_not_verified` chỉ kiểm cờ, không kiểm duyệt | **CHƯA ĐẠT ĐẶC TẢ.** Đọc code: `is_locked` được dùng như cờ khóa nguồn cho prompt và kiểm tra khóa (`app.py:22730`, `canonical_lock.py:1561`). Không thấy trường người duyệt hay thời điểm duyệt. Cần bằng chứng duyệt khác (xem B5) |
| 7 | Nhiều âm đã xác minh cho cùng Hán thì không tự chọn (§3) | `classify_terms` | `test_ambiguous_not_chosen` | Đạt tự kiểm |
| 8 | Thuật ngữ chưa xác minh luôn highlight, kể cả khi có chứng cứ (§3) | `classify_terms`, `highlight_draft` | `test_unknown_flagged_in_order_without_dup`, `test_marks_first_occurrence_only` | CẦN QA: xác nhận code không bỏ highlight khi có chứng cứ `confirm_vi_form`. **LỆCH (QA C1, C2):** chỉ đánh lần đầu, bỏ qua không báo khi không định vị được; thuật ngữ nhiều âm không được đánh dấu |
| 9 | Luật tên người áp theo **từng thực thể** trong nguyên văn, không theo ID; glossary khớp loại thực thể và ngữ cảnh (§3) | `_t530_dila_altname_4char` / `pick_alt_form` | Chưa có test phân loại từng thực thể | CHƯA LÀM. Chưa có cơ chế phân loại thực thể trong đường T531 (xem B6) |
| 10 | Chặn gaiji `[X/Y]` chưa giải mã (§4) | `_dila_qc_gaiji` | Có từ trước | CHƯA KIỂM LẠI |
| 11 | Chặn PUA thiếu bảng ánh xạ (§4) | `or_draft_rules.source_rare_chars` | `test_detects_ext_a_and_pua` | Đạt tự kiểm |
| 12 | CJK Ext hợp lệ KHÔNG bị chặn, không tự là lỗi (§4) | `source_rare_chars` đang chặn CJK Ext | `test_common_cjk_not_flagged` chỉ kiểm CJK cơ bản | **LỆCH ĐẶC TẢ.** Code hiện chặn CJK Ext. Cần sửa khi QA đồng ý đặc tả |
| 13 | Gaiji và lỗi giải mã nguồn: trạng thái `blocked`, không gọi model (§4, §5) | `_or_trial_person` | `test_gaiji_source_skips_without_calling_model`, `test_rare_char_source_held_without_model_call` | Đạt tự kiểm; CẦN QA xác nhận trạng thái ghi là `blocked` |
| 14 | Trạng thái xử lý `blocked`/`error`/`awaiting_admin` tách khỏi `decision` (§5) | Chưa có; code hiện dùng `status` chung | Không có | **CHƯA LÀM** |
| 15 | Quyết định `pending_review` / `approved_draft` / `rejected_draft`, gắn `draft_id` + hash, không có Pass (§5) | Chưa có | Không có | **CHƯA LÀM** |
| 16 | Mỗi lỗi có `source_quote`, `source_segment_id`, `occurrence`, `anchor_status` (§6) | `_norm_issue` hiện neo theo nháp | `test_anchored_issue_requires_quote_in_draft` (neo cũ) | **LỆCH ĐẶC TẢ.** Phải neo theo nguyên văn |
| 17 | Trích dẫn không khớp giữ `anchor_status=unverified`, không loại âm thầm (§6) | Chưa có | Không có | **CHƯA LÀM** |
| 18 | Bất kỳ lỗi nào, kể cả `unverified`, làm nháp không sạch (§6) | `review_gate` | `test_any_issue_blocks_codex_even_if_ready` | Đạt tự kiểm (theo logic cũ) |
| 19 | `codex_recommended` không còn là hợp đồng đầu ra T531 (§9) | `review_gate`, `_or_review_person` | `test_gate_recommends_codex_only_when_clean_and_ready` | **LỆCH ĐẶC TẢ.** Cờ còn trong code; chỉ dùng như thông tin tạm |
| 20 | Provenance đủ: provider thực, model trả về, reasoning gửi đi (§10) | `or_draft_rules.provenance`, `openrouter_client.chat` | `test_provenance_marks_unknown_provider_and_term_scan` | **CHƯA ĐỦ.** `provider`, `returned_model` ghi `unknown`; reasoning ghi `unset` cố định |
| 21 | Hash nội dung nháp trong provenance (§5, §10) | `or_draft_rules.provenance` | Một phần | CẦN QA |
| 22 | T531 chỉ thêm dòng vào `openrouter_draft`; quyết định Admin vào `openrouter_draft_decision` (append-only), không sửa nháp (§5, §10) | Các hàm T531. Bảng `openrouter_draft_decision` chưa có | `test_no_codex_or_pass_in_t531_functions` chỉ kiểm chuỗi lệnh GHI | CHƯA LÀM phần quyết định (chờ B7). CẦN QA: hash nội dung hai bảng `translation_cache` và `translation_glossary` trước/sau, không chỉ đếm dòng |
| 23 | Không có lượt gọi tự động (§13) | Endpoint chỉ chạy khi POST | Không có test | CẦN QA: xác nhận không có worker/cron |
| 24 | Vòng hai tạo `draft_id` mới, `decision=pending_review`, không kế thừa (§8) | Chưa có | Không có | **CHƯA LÀM** |

## Nhóm B — chưa có code, chỉ có đặc tả
| # | Yêu cầu (§ bản v3) | Trạng thái |
|---|---|---|
| B1 | `term_coverage`: pilot chỉ `partial`/`unverified`, không có `full` (§7 v3, Admin phê chuẩn) | CHƯA LÀM. Chưa có trường |
| B2 | Quét thuật ngữ độc lập toàn nguyên văn bằng code (§7, §8 bước 5) | CHƯA LÀM. Đây là lỗ hổng lớn nhất: model có thể bỏ sót thuật ngữ |
| B3 | **Ngoài điều kiện hoàn thành T531.** Cổng giai đoạn Codex (§9, mục 17) | Không tính vào trạng thái đạt của T531 |
| B4 | ~~`full` chỉ khi mọi đoạn được xử lý thành công~~. Thay bằng: `reported_review_coverage` theo đoạn có ID do code sinh (§6 v3, QA G2) | CHƯA LÀM |
| B5 | Phải có nguồn chứng minh Admin đã duyệt glossary; không dùng `is_locked` thay thế (§3) | **Trong phần đã kiểm: chưa tìm thấy cơ chế chứng minh duyệt.** Schema trong script seed (`scripts/seed_style_constitution.py:191-199`, có thể không khớp DB hiện tại; cần đọc schema thật): `translation_glossary(id, term_zh, term_vi, source_label DEFAULT 'tu_dien_danh_tac', is_locked INTEGER DEFAULT 1, created_at, UNIQUE(term_zh, term_vi))`. Không có cột người duyệt, thời điểm duyệt, phạm vi. Đường ghi: seed `INSERT OR IGNORE ... VALUES (?,?,?,1)` (`seed_style_constitution.py:304-306`) ghi cứng `is_locked=1` cho `GLOSSARY_LOCK` (nguồn từ điển). Đường đọc: `app.py:22730`, `app.py:24516`, `app.py:27084`, `core.py:11797`, `canonical_lock.py:1561`. **Đính chính:** lượt trước tôi kết luận không có đường ghi trong `scripts/*.py`; kết luận đó sai vì grep dùng mẫu `INSERT (OR REPLACE )?INTO` không khớp `INSERT OR IGNORE`. Đã sửa. Chưa kiểm được các đường ghi ngoài repo này (ví dụ thao tác tay trên DB). |
| B7-note | Lịch sử quyết định bản nháp append-only gắn `draft_id` + hash: **Admin đã phê chuẩn 2026-11-27.** B7 chỉ lưu duyệt bản nháp, không chứng minh thuật ngữ đã duyệt (B5) | Thiết kế đã duyệt; DDL chờ H1; code CHƯA LÀM |
| B8 | Phương án 1: **Admin đã phê chuẩn 2026-11-27.** Thuật ngữ chỉ hết highlight khi có bản ghi duyệt của Admin kèm chứng cứ, phạm vi, thời điểm. Từ điển, `is_locked` và nguồn gốc LLM chỉ là chứng cứ hỗ trợ (§3) | Đã quyết; code CHƯA LÀM (A#6) |
| B9 | Bản ghi duyệt thuật ngữ riêng, append-only, rút bằng sự kiện mới; snapshot giữ lịch sử; UI hiển thị trạng thái "đã rút" hiện tại (plan §15b) | **Admin phê chuẩn về nguyên tắc.** Tên bảng, khóa, quan hệ với `translation_glossary` chờ H1 |
| B6 | Luật Person áp theo từng thực thể trong nguyên văn, không theo ID; glossary khớp loại thực thể và ngữ cảnh (§3) | CHƯA LÀM |
| B7 | Quyết định Admin ở `openrouter_draft_decision` (append-only); nội dung nháp bất biến (§5, §10) | Thiết kế đã duyệt; `decided_by` do server cấp (G1, chờ H2); CHƯA LÀM |

## Nhóm C — sổ QA thiết kế 5 vòng (bổ sung cho Nhóm A và B, KHÔNG thay thế)
Chi tiết và ca chấp nhận ở §18 của đặc tả v3. **Tất cả đang MỞ, chưa sửa.**

| Mã | Tóm tắt | Trạng thái |
|---|---|---|
| C1 | Highlight chỉ lần đầu; không định vị được thì bỏ qua không báo | Đã xác nhận trong code, MỞ |
| C2 | Thuật ngữ nhiều âm không được đánh dấu; prompt bắt model chọn | Đã xác nhận trong code, MỞ |
| C3 | Review ghép theo row id, không theo `draft_id`/hash | Đã xác nhận trong code, MỞ |
| C4 | Model review lấy từ request | Đã xác nhận trong code, MỞ (xem A#3) |
| C5 | Glossary khớp substring; ca thử cần ứng viên dài có sẵn; ứng viên do model đề xuất không phải phát hiện độc lập | Đã xác nhận trong code, MỞ |
| C6 | Review dùng quy tắc hiện hành thay vì snapshot của nháp; quy tắc đổi tự nó không phải lỗi; chưa kiểm mọi bản nháp trong DB | Đã xác nhận trong code, MỞ |
| C7 | Lượt blocked/error không có bản ghi kiểm toán | Lỗ hổng thiết kế, MỞ |
| S1 | Đặc tả v2 coi ghi glossary/`is_locked=1` là đã xác minh | Văn bản v3 đã sửa; code MỞ (A#6) |
| S2 | Đặc tả v2 có `full` | Văn bản v3 đã sửa |
| G1–G4 | Danh tính server cấp; ID đoạn và review coverage; căn chỉnh Hán–Việt; dạng bản ghi kiểm toán | Lỗ hổng thiết kế, MỞ |
| C8 (spec v5) | QA kiểm nghĩa chỉ nêu lỗi có bằng chứng neo vào đoạn nguồn; không xác minh thuật ngữ, không gỡ highlight, không PASS. Model `nvidia/nemotron-3.5-lightning:free` qua OpenRouter; không dùng OpenAI API | Spec đã cập nhật (v5); code chưa cập nhật |
| C9 (spec v5) | Runtime chỉ OpenRouter Free. `openrouter/free` cấm trong pilot/production, chỉ thăm dò thủ công có nhãn. Preflight chỉ đọc trước mỗi lượt; vắng mặt hoặc không kiểm được thì BLOCKED, không thay model. Hạn mức OpenRouter tách khỏi Codex/Claude Code; không ghi số hạn mức nếu chưa có bằng chứng tài khoản | Spec đã cập nhật; code và preflight chưa có |
| C10 (spec v6) | Pool là registry ứng viên đã duyệt, không phải fallback; mỗi lượt ghim đúng một model ID. Ứng viên: nháp ERNIE; kiểm nghĩa chính Nemotron-3.5-lightning; leo thang Nemotron-3-ultra chỉ sau benchmark duyệt. `openrouter/free` cấm. Cổng quota trước pilot: metadata khóa chỉ đọc, chỉ ghi limit/used/remaining/reset; 1000 chưa xác minh cho đến khi limit = 1000; thiếu hoặc lỗi = BLOCKED; ngân sách ≤ remaining trừ dự trữ retry; không hard-code 1000 | Spec đã cập nhật (v6); code chưa có; không gọi API tài khoản |
| C11 (spec v6) | Ranh giới bằng chứng ERNIE: khả năng tiếng Trung hợp lý làm ứng viên nháp, nhưng chưa có bằng chứng về Hán văn cổ điển/Phật học. Tuyên bố chất lượng cần gold set nhỏ do chuyên gia duyệt | Spec đã ghi; chưa có gold set |
| C12 (GĐ2 mock, spec v6) | Acceptance mock preflight: limit=1000 chấp nhận như metadata quan sát; limit=50 hiển thị đúng; thiếu/lỗi → BLOCKED; ngân sách > remaining → BLOCKED; không có khóa trong báo cáo/log; model ngoài pool hoặc openrouter/free → 400 trước khi tạo dòng | Chưa làm (chờ GĐ2) |
| C13 (spec v7) | Hai chế độ runtime: `pilot_free` (model OpenRouter Free đã ghim, không chi phí model trả phí, không batch, không tuyên bố chất lượng thương mại từ smoke) và `production_paid` (kế hoạch, cần phê duyệt riêng, tạo artifact mới, không ghi đè pilot, ghi provider/model/version, hash, usage/chi phí, liên kết phê duyệt) | Spec đã ghi; code chưa có; `production_paid` chưa được phê duyệt |
| C14 (spec v8, thay v7) | `pilot_free` tự động chỉ OpenRouter Free (ERNIE nháp vòng 1, Nemotron kiểm nghĩa). Không gọi Codex tự động từ GUI/backend. Codex vòng 2/3 là bước do người vận hành kích hoạt theo ID, sau quyết định thuật ngữ, tạo bản mới bất biến, lưu hash nguồn/nháp/quy tắc/glossary và tham chiếu người vận hành/phiên/lượt, chờ Admin duyệt; không tự PASS, không xóa highlight B9, không thay quy trình duyệt. Claude Code và Codex còn có vai trò QA ngoại tuyến (không thay thế vòng 2/3) | Spec đã ghi (v8); **khoảng trống:** chưa có hợp đồng thao tác an toàn, giao diện hay provenance cho bước Codex vòng 2/3; không mã hóa, không gọi Codex |
| C15 (spec v8) | `production_paid` là profile riêng, cần phê duyệt riêng; không nhầm với luồng Codex đăng ký của vòng 2/3 | Spec đã ghi; chưa có code |
| C16 (thiết kế, chờ Codex QA) | Thiết kế Codex vòng 2/3: máy trạng thái (prepared, submitted, awaiting_admin; blocked, error, cancelled, rejected_stale, rejected_mismatch), gói có hash, provenance phiên đăng ký, ranh giới an toàn (GUI không chạy CLI), 6 màn hình, 9 kịch bản nghiệm thu, bản ghi logic đề xuất (chưa chọn DDL trước H1). Tài liệu: `docs/plans/T531-CODEX-ROUND23-DESIGN.md` | Đề xuất; chưa QA; chưa triển khai |
| C18 (QA logic vòng 1: NOT READY, sửa K1–K7) | Bản v2 `T531-CODEX-ROUND23-DESIGN.md`: eligibility tách B7 (K1); kiểm toàn vẹn snapshot thay vì so hiện hành, rút B9 là chặn chính sách (K2); lineage cha trực tiếp, round = cha+1 (K3); H2 bắt buộc cho artifact thật (K4); session_ref chỉ kiểm định dạng và trùng (K5); schema nhập có version, size, UTF-8, escape, lỗi có cấu trúc (K6); hồ sơ nguồn theo loại (K7). Ánh xạ ca A1–A19 trong mục 11 | Đề xuất v2; chờ Codex QA vòng 2; không phải QA-approved |
| C19 (QA logic vòng 2: NOT READY, sửa K8–K12) | Bản v3 `T531-CODEX-ROUND23-DESIGN.md`: nội dung bất biến theo blob hash, sub-hash, rendered_outbound (K8); phạm vi B9 theo lần xuất hiện, coverage và entity (K9); quét xác định sau nộp, cờ nội dung lưu bền, không tin flags khai (K10); withdrawal sau D2: D2 giữ nguyên, cờ hiện hành, B7 vô hiệu đến revalidation (K11); canonical JSON đề xuất, D5 bắt buộc chốt, golden vector (K12). Ánh xạ A20–A30 | Đề xuất v3; chờ Codex QA vòng 3; không phải QA-approved; chặn triển khai đến khi D5 chốt |
| C20 (QA logic vòng 3: NOT READY, sửa K13–K17) | Bản v4 `T531-CODEX-ROUND23-DESIGN.md`: hai loại B9 `approved_rendering` và `keep_flag` (K13); `coverage_state` partial/unverified và `scan_snapshot` (K14); blob audit tách outbound, allowlist, cấm khóa nội bộ (K15); `export_policy_record` chặn trước outbound (K16); vòng 3 là remediation có điều kiện với `flag_snapshot` và `flag_dispositions`, FLAG_DROPPED (K17); golden vector Việt NFC và Hán + kết hợp (K12). Ánh xạ A31–A42 | Đề xuất v4; chờ Codex QA vòng 4; không phải QA-approved; D5, D6–D9 mở |
| C21 (QA logic vòng 4: NOT READY, sửa K18–K22) | Bản v5 `T531-CODEX-ROUND23-DESIGN.md`: `resolved` chỉ tham chiếu quyết định trong gói (K18); không tự tham chiếu hash, hash nằm trong manifest (K19); `operator_attestation` boolean true (K20); `flag_dispositions` schema đóng, đẳng thức tập hợp (K21); profile `t531-jcs-v1` với thuật toán theo byte, golden G1–G8 (K22); D9 đề xuất mặc định, không có hành vi runtime đến khi chọn. Ánh xạ A43–A54 | Đề xuất v5; chờ Codex QA vòng 5; không phải QA-approved; D5 và D9 mở |
| C22 (wireframe UX, chờ Codex UI QA) | `T531-DICH-TRUONG-NGOC-HOA-UI-WIREFRAME.md`: personas không ẩn danh; luồng chính 9 bước; nhãn VIEW/MOCK/BLOCKED/OPER-EXT/FUTURE; ASCII desktop và narrow; bảng hành động có điều kiện máy chủ; bảng trạng thái; token; truy cập; 7 walkthrough; phần tử bị chặn bởi D1–D9/H1/H2/GĐ1/GĐ2 | Đề xuất; chờ Codex UI QA; không triển khai; không phải QA-approved |
| C17 (mâu thuẫn mở) | §17 cũ "nháp chỉ để tham khảo" vs v8 "tinh chỉnh từ nháp" (quyết định D1, chờ Admin); §9 cũ "không có nút Dịch Codex" cần đồng bộ với v8 | Mở |
| H1–H4 | Schema DB thật; auth 5001; hook; tái chạy 54 test | Chưa kiểm |

## Rủi ro đã biết (chưa xử lý)
- Model có thể bỏ thuật ngữ khỏi danh sách `terms`. Không có quét độc lập (B2).
- `openrouter_draft` lưu JSON trong cột `draft`, dùng `han` cho nguồn. Schema cũ, không có cột riêng cho `decision` và `round`.
- Hook bảo vệ cây chính đã chặn truy vấn chỉ đọc vào DB; chưa xác định nguyên nhân.
- Bảng `openrouter_trial` cũ vẫn còn; chưa quyết có giữ làm tham chiếu không.

## Không thuộc phạm vi QA này
- Chất lượng dịch: cần bộ đối chiếu đã duyệt (chưa có).
- Quota OpenRouter: CHƯA XÁC MINH. Cổng trước pilot theo bản v6 (xem C10).
- Pilot: WAITING.
- Gold set cấp đoạn: chưa tìm thấy trong các nguồn đã kiểm.
- Cổng Codex (B3): giai đoạn sau, không phải điều kiện hoàn thành T531.

## Thứ tự
1. ~~Admin duyệt bản đặc tả v2.~~ Admin đã phê chuẩn thiết kế (B8 PA1, B7, B9 nguyên tắc, pilot `partial`/`unverified`) ngày 2026-11-27.
2. ~~QA độc lập đối chiếu code với đặc tả.~~ QA thiết kế 5 vòng đã xong; danh sách lệch gồm Nhóm A (mục 3, 6, 8, 9, 12, 14–17, 19, 20, 22, 24), Nhóm B và Nhóm C.
3. Giai đoạn 0 trong §19 của đặc tả: xác minh H1, H2, H4 (chỉ đọc; chạy test cần cho phép).
4. Admin chọn giai đoạn và phê duyệt giao coder. Đề xuất giai đoạn 1 trước, vì không cần DB hay auth.
5. QA độc lập trên code sau mỗi giai đoạn. Pilot cần phê duyệt riêng.

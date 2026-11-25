# Đề xuất: Tên trước — chặn tên Việt do LLM tự tạo trong bản dịch DILA Person

- **Trạng thái:** ĐÃ DUYỆT (2026-11-25) với MỘT ĐIỀU CHỈNH: Lớp B không nâng HARD toàn bộ mà giữ theo quyết định T166 (Admin chốt 2026-11-22), xem mục 3.B. Chưa sửa code, chưa chạy lệnh ghi DB.
- **Ngày:** 2026-11-25
- **Liên quan:** `pending-name-deferred-translation-plan.md` (nhánh `wt/pending-name-deferred-translation`), `dila_quality_checks.py`, `style_constitution.glossary_resolver`, `_dila_generate_core` / `api_person_dila_translate` / `_t50_auto_translate_dila_card` trong `app.py`.
- **Ví dụ thực tế:** A000114 (translation_id 2273) — `identity_status=review_required`, 1 `CANONICAL_INVENTION` ở mức WARN cho nhiều tên tự tạo (Vô Minh Tuệ Kinh, Vô Dị Nguyên Lai, Tuyết Lãng, Vĩnh Giác, Hu Cung Huỳnh…).

---

## 1. Vấn đề

Q5 (Admin chốt): LLM không được tự phiên âm tên riêng. Tên chỉ được lấy từ `dila_person_index` và `dila_index`; tên chưa xác minh giữ dạng `[[N:<Hán>]]`.

Hiện trạng chưa đạt Q5:
- Prompt có hướng dẫn giữ placeholder nhưng **không ràng buộc**. Codex vẫn sinh tên Việt tự tạo ở các trường tên và văn xuôi.
- Lớp kiểm tra (`dila_quality_checks.check_output` + `_t166_post_check_translation`) phát hiện `CANONICAL_INVENTION` nhưng xếp mức **WARN**, nên bản ghi vẫn được lưu và có thể hiển thị.
- Lớp kiểm tra hiện chỉ bắt được Hán lọt, gaiji, và lệch thuật ngữ/địa danh/tên đã khoá. Nó **không bắt được tên tự tạo** khi tên đó không có trong bảng khoá.

Hệ quả: một bản dịch có thể có tên Việt bịa mà hệ thống vẫn coi là hợp lệ.

## 2. Mục tiêu

1. Không có tên Việt tự tạo nào được **lưu hoặc hiển thị** như bản dịch đã xác nhận.
2. Không tốn thêm lượt Codex chỉ để điền tên đã duyệt.
3. Không chặn toàn bộ ID chỉ vì một tên lạ. Phần đúng vẫn dùng được, phần tên lạ được giữ placeholder và đưa vào hàng duyệt.
4. Duyệt theo **tên**, không theo ID. Một tên duyệt một lần, áp dụng cho mọi ID chứa nó.

## 3. Phương án đề xuất (kết hợp 3 lớp)

### Lớp A — Code tra trước, LLM chỉ nhận danh sách cố định

Trước khi gọi Codex, `_dila_generate_core`:
1. Quét các chuỗi Hán trong nguồn (`source_data`).
2. Tra từng chuỗi trong bảng đã xác minh: `dila_person_index`, `dila_index`, `vn_person_authority` (status=verified), `person_display_names`, `canonical_decision`, `translation_glossary` (is_locked=1). Thứ tự ưu tiên giữ nguyên như `glossary_resolver`.
3. Đưa vào prompt một khối **TÊN ĐÃ XÁC MINH** (cố định, không thay đổi bởi LLM), và một câu cấm rõ: "Không được tạo tên Việt nào khác cho các chuỗi Hán không có trong khối này. Giữ nguyên `[[N:<Hán>]]`."

Không thêm lượt gọi. Chỉ thay đổi nội dung prompt.

### Lớp B — Mức nghiêm trọng của CANONICAL_INVENTION (ĐIỀU CHỈNH sau khi kiểm tra)

**Hiện trạng đã có (không phải đề xuất mới):** `canonical_lock.post_assert` đã kiểm tra `CANONICAL_INVENTION` theo từng tên bịa. Theo quyết định Admin 2026-11-22 (`_invention_collides_with_locked`):
- Tên bịa **đụng** một entry LOCKED (chung ít nhất một từ nội dung với `canonical_value`) → **HARD** → `failed`.
- Tên bịa **không đụng** entry LOCKED nào → **WARN** → `review_required`, vẫn lưu.

Hai test khóa hành vi này: `tests/test_t166_invention_severity.py` (case A000108: 方會/白雲/保寧 → WARN, không chặn). Đề xuất gốc muốn nâng HARD toàn bộ trường có cấu trúc. **Điều này bị loại** vì:
1. Trái quyết định Admin đã chốt và làm hỏng test A000108 (sẽ chặn sai cả bản dịch đúng phần lớn).
2. Lớp kiểm tra cũ đã dùng lock làm nguồn tên, nên nhân đôi cơ chế là không cần thiết.

**Phần còn thiếu thực sự** là tên bịa không đụng LOCKED nào (ví dụ "Vô Dị Nguyên Lai" trong A000114 khi chưa có entry). Hướng xử lý: **không đổi mức nghiêm trọng**, mà **bổ sung entry vào lock** khi Admin duyệt tên đó (Lớp A + mục 4). Khi tên đã LOCKED, tên bịa biến thể sẽ tự thành HARD theo quy tắc sẵn có.

Phần nâng cấp chỉ còn là **Lớp A (prompt cấm tự phiên âm)** và việc **điền placeholder theo khóa thực thể** (xem mục 3.D dưới đây).

### Lớp B-bổ sung — Khóa điền placeholder theo thực thể (mới, bắt buộc)

`[[N:博山]]` không mang loại thực thể. Cùng một chuỗi Hán có thể là địa danh (博山 núi) và tên người ở chỗ khác. Vì vậy:
- Điền placeholder phải khóa theo **(chuỗi Hán, entity_type, canonical_id)** từ bảng đã duyệt, không theo chuỗi Hán đơn thuần.
- Nếu một chuỗi Hán có hai đích khác nhau trong bảng đã duyệt (xung đột) → **không điền**, giữ placeholder, route HITL.
- Trả lời câu hỏi "duyệt một lần có áp dụng cho ID sau không": **có, nhưng chỉ cho cùng (chuỗi Hán, loại thực thể)**. Bản ghi duyệt phải được lưu vào bảng xác minh (`name_vi_map` hoặc `vn_person_authority` status=verified) để lock và resolver cùng thấy. Không lưu ở tab mà không lưu bảng thì không có tác dụng với ID sau.

### Lớp C — Cảnh báo WARN ở văn xuôi, đưa vào hàng duyệt

Các trường `bio_concise_vi`, `bio_extensive_vi`, `works_by_vi`, `mentioned_in_vi`, `secondary_lit_vi`, `death_note_vi`: vẫn chạy `CANONICAL_INVENTION` ở mức WARN như hiện nay. Tên lạ trong văn xuôi được ghi vào `pending_name_slots` (status=open) để Admin duyệt.

Lưu ý giới hạn: lớp này không chặn được tên bịa trong văn xuôi. Chấp nhận giới hạn này vì tách tên từ văn xuôi không đáng tin. Trước khi lưu, văn xuôi chỉ đi qua các kiểm tra đã có (Hán lọt, gaiji, glossary).

### Điền tên sau khi duyệt — không gọi LLM

Khi Admin duyệt một tên Hán (ghi vào bảng đã xác minh), resolver (P4) thay `[[N:<Hán>]]` bằng tên đã duyệt trong các bản ghi liên quan. Đây là thay chuỗi thuần tuý, không tốn quota. Sau khi thay, chạy lại lớp kiểm tra; nếu không còn issue HARD thì chuyển sang trạng thái đã duyệt theo quy trình hiện có.

## 4. Thứ tự duyệt tên (ưu tiên)

1. **Địa danh (Place)** trước. Lý do: `PLACE_LOCK` kiểm tra được ngay, và một địa danh lặp lại trong nhiều bio.
2. **Tên người** xuất hiện trong `relations_vi` và `mentioned_in_vi`, xếp theo số ID dùng chung giảm dần.
3. Tên chỉ xuất hiện một lần: để sau. Mỗi ID đã được bảo vệ bằng placeholder.

Cách làm: truy vấn chỉ đọc gom `pending_name_slots` có status=open theo tên Hán, đếm số ID. Admin duyệt từng tên trong tab "Chuẩn hóa tên" (đã có).

**Số liệu đo (P-D1, 2026-11-25, chỉ đọc `data/lineage.db`):**
- `pending_name_slots`: 423 slot `open`, 6 slot `stale`.
- 403 chuỗi Hán unique trong slot mở. **385 chuỗi chỉ xuất hiện 1 lần**, 18 chuỗi xuất hiện 2–4 lần, không có chuỗi nào trên 4 ID.
- 46 ID người bị ảnh hưởng (tất cả đều có tiền tố `A`).
- Chuỗi lặp nhiều nhất: 文煥 và 祖灊 (3 ID); còn lại đa số là 2 ID.

**Diễn giải:** chiến lược "duyệt một tên, áp dụng cho nhiều ID" có lợi ích thật nhưng nhỏ: 18 tên bao phủ khoảng 40 slot. Phần lớn công việc duyệt là 385 tên đơn lẻ, mỗi tên chỉ dùng một lần. Thứ tự "Place trước" không có căn cứ trong hàng đợi này: không có slot nào thuộc địa danh trong `pending_name_slots` (mọi ID đều là người). Địa danh đi qua một đường khác (`namevi_map_places` / `places_pending_fts`), cần đo riêng nếu muốn ưu tiên.

**Đối chiếu A000114 (chỉ đọc):** bản dịch lưu có 70 lần xuất hiện placeholder, thuộc 34 chuỗi Hán unique. Có đúng 34 slot `open` cho A000114, và hai tập trùng khớp hoàn toàn (không thiếu, không thừa). Chênh lệch số lần là do một chuỗi xuất hiện nhiều lần trong văn bản (ví dụ 博山 xuất hiện 18 lần nhưng chỉ có 1 slot). Điều này xác nhận slot được khóa theo (ID, chuỗi Hán), đúng với cách gộp tên đề xuất.

## 5. Xử lý dữ liệu đang có

- Các bản `review_required` (ví dụ A000114) **giữ nguyên**, không xoá, không invalidate hàng loạt.
- Đánh dấu cờ `needs_name_recheck` (hoặc ghi vào `translation_runs`) để Admin biết ID nào có `CANONICAL_INVENTION` cũ.
- Chỉ chạy lại dịch cho ID đã được Admin chọn, sau khi prompt mới được triển khai. Mỗi lần chạy lại tốn 1 lượt Codex, nên xếp theo ưu tiên và theo quota.

## 6. Kế hoạch triển khai (sau khi Admin duyệt)

| Bước | Nội dung | Kiểm chứng |
|---|---|---|
| P-A1 | Hàm `_dila_allowed_names(source_data)` tra bảng đã xác minh, trả về tập tên cho phép và khối prompt | Test thuần (không DB) với bảng giả |
| P-A2 | Chèn khối TÊN ĐÃ XÁC MINH và câu cấm vào prompt (`_dila_generate_core`) | Đọc prompt đã render, so khớp |
| P-B1 | Điền placeholder theo khóa (chuỗi Hán, loại thực thể, canonical_id); xung đột thì không điền | Test: cùng chuỗi Hán hai loại → không điền; một loại → điền đúng |
| P-B2 | Kiểm chứng `CANONICAL_INVENTION` hiện có (T166) trên A000114 và A000108 (chỉ đọc). **Không đổi mức nghiêm trọng.** | Test `test_t166_invention_severity` vẫn pass |
| P-C1 | Giữ WARN cho văn xuôi; ghi `pending_name_slots` cho tên lạ | Kiểm tra số slot tăng đúng |
| P-D1 | Đo số tên và số ID cần duyệt (chỉ đọc) | Ghi vào Nhật ký |
| P-E1 | Chạy lại dịch cho một số ID mẫu (Admin chọn; tiết kiệm quota) | Ghi `translation_runs`, xem output |

Mọi bước làm trong worktree `wt/pending-name-deferred-translation`, commit từng bước, tích hợp bằng `wt_integrate.py` sau khi Admin duyệt. Không sửa cây chính trực tiếp.

## 7. Tiêu chí hoàn thành

- Không còn bản dịch nào được lưu với tên Việt tự tạo trong trường có cấu trúc (kiểm tra bằng test + truy vấn chỉ đọc).
- Các test hiện có vẫn pass (`test_dila_quality_checks`, `test_p2_pending_name_placeholder`, `test_p4_pending_name_resolver`, `test_t165_style_constitution`).
- Số lượt Codex cho một đợt chạy thử không vượt quá số ID đã chọn.
- Admin xác nhận trên ít nhất 3 ID mẫu (gồm A000114) rằng bản dịch đúng quy tắc.

## 8. Rủi ro và cách giảm

| Rủi ro | Cách giảm |
|---|---|
| Nâng HARD làm nhiều ID tạm không hiển thị | Chỉ nâng cho trường có cấu trúc; văn xuôi giữ WARN |
| LLM vẫn bịa tên trong văn xuôi | Chấp nhận có giới hạn; Admin duyệt hàng chờ; ghi rõ trong trang |
| Bảng đã xác minh thiếu tên → nhiều placeholder | Đo số lượng trước (P-D1), ưu tiên duyệt theo mục 4 |
| Tốn quota khi chạy lại | Điền tên bằng code; chỉ chạy lại ID đã chọn |
| Sửa prompt làm đổi chất lượng văn | Chạy mẫu (P-E1) và so sánh với bản cũ trước khi mở rộng |

## 9. Quyết định (Admin duyệt 2026-11-25)

1. ~~Nâng CANONICAL_INVENTION lên HARD cho trường có cấu trúc~~ → **Không**. Giữ quy tắc T166 (HARD khi đụng LOCKED, còn lại WARN). Tên bịa mới được chặn khi Admin duyệt và đưa vào lock.
2. Thứ tự duyệt: **Place trước**, rồi tên người theo số ID dùng chung. *(Đề xuất, đã duyệt.)*
3. Bản `review_required` hiện có: **giữ nguyên và đánh dấu**, chạy lại theo đợt do Admin chọn. *(Đề xuất, đã duyệt.)*
4. Điền placeholder theo khóa (chuỗi Hán, loại thực thể): **bắt buộc** (mục 3.B-bổ sung).

## 10b. Gộp duyệt thuật ngữ vào `translation_rules` (kiểm tra 2026-11-25, chờ Admin duyệt)

**Kiểm tra mã nguồn:**
- Prompt đọc rule `status='active'` từ `translation_rules` (`app.py:1409`).
- `glossary_resolver` Priority 13 cũng đọc rule active và lấy thuật ngữ theo mẫu `Việt (漢字) là ...`, gắn `db_verified` (`style_constitution.py`, cùng nhánh với `app.py:22109`).
- Luồng đề xuất AI đã có: lưu `status='pending'` + `suggested_by` (`app.py:22631`), Admin duyệt → `active` (`app.py:25261`), bỏ qua → `dismissed` (`app.py:25292`). Trang Admin liệt kê rule pending tại `app.py:25161`.
- `translation_glossary` (79 dòng, `is_locked`) là nguồn ép thứ hai, độc lập với `translation_rules`.

**Đề xuất:**
1. Đề xuất thuật ngữ từ OpenRouter ghi vào `translation_rules` với `status='pending'` và `suggested_by='openrouter'`. Không ghi vào `translation_glossary`.
2. Skill `han-van-phat-hoc-tra-cuu` kiểm tra rule có đúng mẫu `Việt (漢字) là ...` trước khi cho duyệt. Nếu sai mẫu, rule chỉ vào prompt và không được ép, phải báo rõ cho Admin.
3. Admin duyệt một lần trên trang rule pending → `active`. Từ đó rule vừa vào prompt vừa được ép.
4. Ngừng ghi mới vào `translation_glossary`. Giữ bảng này làm nguồn đọc (legacy), không xoá.
5. Trước khi làm, kiểm tra không có rule active nào trùng chuỗi Hán với rule đề xuất (tránh hai nguồn cho cùng một thuật ngữ).

**Rủi ro:** mẫu `Việt (漢字) là` quá cứng. Rule không đúng mẫu sẽ không được ép, dù Admin đã duyệt. Cần kiểm thử mẫu trước khi triển khai.

## 10. Nhật ký

- 2026-11-25: viết đề xuất. Admin duyệt, có điều chỉnh Lớp B theo T166 (mục 9).
- 2026-11-25: P-D1 hoàn tất (chỉ đọc). 423 slot mở, 403 tên Hán, 385 tên đơn lẻ, 46 ID người. Script: `docs/sessions/2026-11-25/p_d1_measure.py` (worktree, chưa commit). Chưa triển khai code.
- 2026-11-25: đối chiếu A000114 hoàn tất (chỉ đọc): 34 chuỗi Hán unique trong bản dịch khớp đúng 34 slot open. Script: `docs/sessions/2026-11-25/a000114_reconcile.py`. Dữ liệu GET: `docs/sessions/2026-11-25/a000114_get.json`.
- 2026-11-25: **P-A1 + P-A2 đã triển khai** (trong worktree, CHƯA commit):
  - `dila_name_prompt.py` (hàm thuần: chọn ứng viên Hán có trong nguồn, dựng khối prompt) + `tests/test_p1_approved_name_block.py` (8/8 pass).
  - `app.py`: `_dila_approved_in_source` tra tên đã duyệt bằng `pending_name_resolver.approved_names` (chỉ nhận khi một nghĩa duy nhất); `_build_dila_card_prompt` nhận `approved_names_map` và thêm khối "TÊN ĐÃ DUYỆT XUẤT HIỆN TRONG NGUỒN"; `_dila_generate_core` truyền vào. Các tên đã có ở khối relations/địa danh bị loại để không lặp.
  - Phát hiện: prompt đã có sẵn quy tắc cấm tự phiên âm (quy tắc 1, 7, 12) và khối tên relations. P-A1 chỉ bổ sung phần còn thiếu: tên đã duyệt trong **nội dung bio**.
  - Kiểm chứng trên dữ liệu thật (chỉ đọc, `docs/sessions/2026-11-25/p_a1_check_a000114.py`): nguồn A000114 có 11 ứng viên, 8 tên đã duyệt được đưa vào khối (ví dụ 仰山→Ngưỡng Sơn, 元來→Nguyên Lai, 道舟→Đạo Chu).
  - Test: `test_dila_quality_checks` 18/18, `test_p2` 24/24, `test_p4` 16/16, `test_t165` 15/15, `test_t166_invention_severity` 4/4 (pytest). `test_t50_auto_translate_person` 0/20 do môi trường: worktree không có `data/lineage.db` (gitignored), lỗi "unable to open database file" ngay khi mở DB, không do thay đổi này.
  - Chưa làm (cần Admin duyệt riêng): đưa tên đã duyệt vào QC như khóa cứng (`person_name_lock`), vì sẽ làm tăng số bản bị `failed`.
- 2026-11-25: **chạy thử 2 ID bằng code worktree** (server tạm trên port 5000, DB qua junction tạm, đã gỡ):
  - **A000156** (10 tên đã duyệt trong nguồn): dịch thành công, `translation_id` lưu, `done=false`, 14 placeholder unique. 8/10 tên đã duyệt được dùng đúng (國清→Quốc Thanh, 天界→Thiên Giới, 寂照→Tịch Chiếu, 孫氏→Tôn Thị…). **Lỗi: 等慈 (đã duyệt Đẳng Từ) vẫn bị giữ `[[N:等慈]]`.** LLM không tuân thủ hoàn toàn khối prompt.
  - **A000344** (đối chứng, 0 tên đã duyệt): dịch thành công, `translation_id` 2275, 5 placeholder unique (五老峯, 如祐, 子昇, 泉州, 釋子昇). Khối P-A1 không thêm gì — đúng kỳ vọng.
  - Hạn chế đo được: endpoint GET không trả trường nhận diện (`identity_status`, `identity_issues`) của bản đã lưu, nên không đọc được cổng từ phản hồi GET. Cần đọc từ `translation_runs` hoặc từ bảng `translation_cache` để xác nhận cổng.
  - Điểm cho thấy cần lớp bảo vệ bằng code: `resolve_pending_names` (P4) điền được placeholder đã duyệt mà không cần LLM. Dùng nó để sửa trường hợp 等慈 là hợp lý, không cần gọi lại Codex.
  - Server đã trả về cây chính sau khi chạy thử.
- 2026-11-25: **điền riêng 等慈 → Đẳng Từ cho A000156 (Admin duyệt cách 1)**. P4 chuẩn không làm được vì còn slot chưa duyệt (dry-run: `kept_draft`).
  - Ghi trong DB chính: bản nháp `translation_cache` id 2274 (`translated_text`: 2 placeholder 等慈 → 0; `updated_at` cập nhật); slot 等慈 của A000156 → `resolved` (`resolved_vi`=Đẳng Từ, `resolved_ref`=people:A010134).
  - Giữ nguyên `identity_status=review_required` (còn 27 placeholder khác). Không gọi Codex, không đổi cổng.
  - Sao lưu trước khi ghi: `docs/sessions/2026-11-25/backup_a000156_draft_2274.json` (worktree). Script: `p4_fill_dengtu_a000156.py`.
  - Slot mở còn lại của A000156: 13 (dry-run trước đó: 14).
  - **Còn cần Admin xem:** `岱宗泰 → Đồi Tông Thái` có vẻ sai; `宗 → Tông` là tên một chữ, nên kiểm tra trước khi nạp tự động.
- Việc tiếp theo: (b) commit và tích hợp P-A1/P-A2 vào cây chính, sau khi Admin duyệt; (c) quyết định có làm P4 nạp từng phần (đề xuất riêng).

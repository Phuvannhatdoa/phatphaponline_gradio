# Kế hoạch: Cổng dịch chung T167 (một cổng cho mọi nút dịch)

Ngày lập: 2026-11-12 · Trạng thái: **ĐÃ DUYỆT D0–D4 theo khuyến nghị (Admin, 2026-11-12)** · Chưa sửa code cây chính.

**Quyết định đã chốt:** D0 giữ WIP và commit riêng · D1 Groq mặc định cho passage, Codex dự phòng · D2 FAIL không ghi, đưa vào hàng chờ · D3 passage trước, rồi place · D4 chạy liên tục theo hạn mức thực tế, không nghỉ 1 phút mỗi ID.

## 1. Mục tiêu

Mọi nút dịch (person, place, passage, kinh văn) đi qua **một hàm duy nhất**, đọc **toàn bộ rule active** từ DB mỗi lần chạy, và chỉ ghi kết quả khi qua cổng kiểm tra.

## 2. Hiện trạng (đã kiểm tra bằng grep, 2026-11-12)

| Nơi gọi AI | Nhà cung cấp | Đọc 139 rule? | Ghi DB trực tiếp? |
|---|---|---|---|
| `app.py` `cbdb_place_translate` (ID địa danh) | Groq/Gemini | Không | Có |
| `app.py` `translate_context` / `_call_gemini` | Gemini | Không | Có |
| `app.py` `_t85_translate_unit` | Groq | Không | Có |
| `scripts/cbeta_translate_worker.py` `call_groq` | Groq | Không (có constitution riêng) | Có, ghi trước khi validate |
| `scripts/t50_passage_vi_backfill.py` | Groq | Đang sửa dở (WIP) | Có |
| `scripts/t74_groq_translate_places.py` | Groq | Không | Có |
| `scripts/t50_backfill_ref_translations.py` | Groq | Không | Có |
| `scripts/t514_codex_pilot_translate_nexus.py` | Codex CLI | **Có (139 rule, rules_version)** | Không (chỉ file staging) |
| `scripts/t514_gemini_translate_nexus.py`, `t74b_pilot_gemini_translate.py` | Gemini | Không | Không (pilot) |

Gateway `t167_translate_single_gateway` chỉ tồn tại ở **bản sửa chưa commit** trong cây chính (`cbeta_translate_worker.py:574`), chưa có trong HEAD, và chỉ `t50_passage_vi_backfill.py` (WIP) gọi tới.

Kết luận: chưa có cổng duy nhất. Bản dịch có thể đi qua 6+ đường khác nhau, mỗi đường có prompt riêng.

## 3. Thiết kế đề xuất

Module mới `scripts/t167_gateway.py` (chỉ thêm, không sửa hàm cũ ở bước 1):

```
translate_unit(kind, source_text, ref, provider=None) -> GatewayResult
  kind      : 'person' | 'place' | 'passage' | 'kinh_van'
  provider  : 'codex' | 'groq' | 'gemini' (mặc định theo quyết định D1)
  GatewayResult: {ok, text_vi, rules_version, n_rules, provider, model,
                  validation: {passed, checks[]}, error}
```

Quy trình bên trong, theo thứ tự cố định:
1. **Đọc rule**: `SELECT ... FROM translation_rules WHERE status='active'` (đọc mỗi lần gọi, không cache). Tính `rules_version` = SHA256 của mã + nội dung rule.
2. **Dựng prompt**: khối rule đầy đủ + hướng dẫn riêng theo `kind` (person: xưng hô, niên đại; place: địa danh Hán-Việt chuẩn; passage: giữ cấu trúc đoạn).
3. **Gọi nhà cung cấp** qua adapter duy nhất cho mỗi provider: timeout, retry, pacing (D4).
4. **Kiểm tra** bằng bộ validator hiện có (`translation_validator.validate_text` và `_t514_validate_translation`): CJK sót, pinyin, dấu `[]`, tỷ lệ độ dài, và các rule kiểm tra được bằng máy.
5. **Trả kết quả**. Gateway **không ghi DB**. Nơi gọi quyết định ghi theo `passed`.

Nguyên tắc: không xóa hàm cũ. Nơi gọi chuyển sang gateway sau khi test xanh, và giữ đường cũ sau cờ môi trường để có thể quay lại.

## 4. Các bước thực hiện (sau khi duyệt)

| Bước | Việc | Tiêu chí xong |
|---|---|---|
| 0 | Chốt quyết định D1–D4 | Admin trả lời |
| 1 | Viết `t167_gateway.py` + adapter Codex, Groq, Gemini | Import được, không ghi DB |
| 2 | Test đơn vị: prompt chứa đủ 139 rule; đổi 1 rule thì `rules_version` đổi; FAIL không được ghi | Test xanh trong worktree |
| 3 | Test "không đường lén": quét mã, không còn URL/SDK gọi AI ngoài adapter (trừ snapshot `docs/sessions`) | Quét sạch |
| 4 | Chuyển nút passage (`t50_passage_vi_backfill`, `cbeta_translate_worker`) sang gateway | Chạy 5 ID live, không lỗi |
| 5 | Chuyển nút place và person trong `app.py` | Bấm nút thật trên UI, chụp kết quả |
| 6 | Commit trong worktree, báo Admin | Chờ duyệt |
| 7 | Tích hợp cây chính qua `wt_integrate.py` khi Admin đồng ý | Merge sạch |

Lưu ý quy trình: bước 4–5 sửa code có sẵn, phải giữ hàm cũ (quy tắc "không ghi đè chức năng cũ"). Bước 5 phải có bằng chứng UI (click thật, screenshot, network log) theo quy tắc xác minh bug.

## 5. Quyết định cần Admin

**D1 – Nhà cung cấp mặc định**
- A. Codex (đã có 139 rule trong pilot). Ưu: đã chạy được, chất lượng 5 ID đầu ổn. Nhược: hạn mức gói $20 chưa xác minh, 1 ID timeout, có thể vướng điều khoản dùng hàng loạt.
- B. Groq (đã dùng cho passage, đã có retry). Ưu: ổn định, đã quen. Nhược: hạn mức free có giới hạn; cần xác nhận lại.
- C. Gemini. Ưu: đã có code. Nhược: hạn mức theo ngày, chưa xác minh con số.
- **Khuyến nghị: B làm mặc định cho passage, A làm dự phòng.** Lý do: Groq đã chạy ổn trong dự án; Codex phù hợp làm thử nghiệm, chưa đủ chắc cho khối lượng lớn.

**D2 – Khi kiểm tra FAIL**
- A. Không ghi bản dịch, đưa vào hàng chờ xem lại. Ưu: an toàn, không lọt bản sai. Nhược: chậm hơn, cần người xem.
- B. Ghi bản nháp có cờ `FAIL`. Ưu: nhanh. Nhược: có thể lọt vào giao diện.
- **Khuyến nghị: A.** Đúng với mục tiêu "đồng nhất, theo quy tắc".

**D3 – Phạm vi lần đầu**
- A. Chỉ passage (ít nút nhất, đã có WIP).
- B. Passage + place (vì place có CBDB và Groq riêng).
- C. Tất cả, một lần.
- **Khuyến nghị: A rồi B.** Làm từng nhóm, mỗi nhóm có test riêng.

**D4 – Nhịp chạy**
- Nghỉ 1 phút giữa mỗi ID: 49.000 ID tương đương khoảng 34 ngày chỉ để nghỉ, không khả thi.
- A. Chạy liên tục có giới hạn tốc độ theo hạn mức của nhà cung cấp.
- B. Chạy theo lô, nghỉ giữa các lô.
- **Khuyến nghị: A, với giới hạn đặt theo số lượt thực tế đo được (xem `rate_limit` trong adapter).** Cần con số hạn mức trước khi chốt.

**D5 – Đơn vị dịch (Admin chốt 2026-11-12): dịch theo cả văn bản hoặc theo đoạn có ngữ cảnh, không dịch từng đoạn rời.**

Cách thực hiện:
- Đơn vị là **một văn bản** (ví dụ `Mingsengzhuanchao/1485daoAn.xml`), gồm tất cả đoạn `#1…#n` theo thứ tự `seq`.
- Nếu văn bản ngắn (vừa một lần gọi), dịch cả văn bản một lần.
- Nếu văn bản dài, chia thành cửa sổ liên tiếp, mỗi cửa sổ kèm **đoạn cuối của cửa sổ trước** làm ngữ cảnh (chỉ để hiểu, không dịch lại). Kết quả ghi theo đoạn nguồn `#k` để giữ truy vết.
- Không dịch đoạn đơn lẻ mà bỏ qua đoạn kế tiếp. Đoạn nào không kết thúc câu trong bản dịch thì không ghi, đưa vào hàng chờ (D2).
- Provenance (mục 5b) ghi thêm `unit_id` (văn bản) và `chunk_range` (ví dụ `#1-#3`).
- Lý do: 82,8% đoạn trong DB không kết thúc bằng dấu câu, nên dịch đoạn rời làm bản dịch đứt giữa câu và phải thêm dấu lược.

## 5b. Truy vết nguồn dịch (yêu cầu của Admin, bắt buộc)

Mỗi ID đã dịch phải ghi rõ **ai dịch**, để khi đổi model dịch thì biết bản nào còn dùng được và bản nào cần dịch lại.

**Mỗi lần ghi bản dịch, gateway bắt buộc lưu các trường sau:**

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `provider` | `groq`, `codex`, `gemini`, `code` | Nhà cung cấp hoặc đường code |
| `model_id` | `qwen/qwen3.8-27b`, `codex-cli`, `gemini-…` | Chuỗi model chính xác (không viết tắt) |
| `prompt_version` | `t167-prompt-v1` | Phiên bản khối prompt |
| `rules_version` | `b3557835b7b0f823` | Hash 139 rule lúc dịch |
| `gateway_version` | `t167-gateway-v1` | Phiên bản cổng dịch |
| `translated_at` | `2026-11-12T10:00:00+07:00` | Thời điểm dịch |
| `validation_status` | `PASS` / `FAIL` / `REVIEW` | Kết quả kiểm tra lúc ghi |

**Nơi lưu:**
- **Bảng `translation_provenance`** (thêm mới, additive, không đổi bảng cũ): một dòng cho mỗi lần ghi bản dịch, khóa theo `(kind, entity_id, translated_at)`. Ghi cùng transaction với việc ghi `passage.vi_text` hoặc bảng place.
- **File staging JSONL** (pilot): thêm `provider`, `model_id`, `prompt_version`, `gateway_version` vào mỗi dòng. Các dòng cũ không có trường nào thì gắn nhãn `legacy_unknown`.

**Quy trình khi đổi model:**
1. Đếm theo nguồn: `SELECT provider, model_id, COUNT(*) FROM translation_provenance GROUP BY 1,2`.
2. Đánh dấu cần dịch lại: `model_id` cũ hoặc `rules_version` khác bản hiện tại → trạng thái `needs_retranslate`. Không xóa bản cũ.
3. Dịch lại theo lô, mỗi lần ghi thêm một dòng provenance mới; dòng cũ giữ nguyên để truy vết.
4. Bản dịch có `FAIL` không tính là "đã dùng được".

**Gắn nhãn dữ liệu hiện có (một lần, khi làm bước 1):**
- Passage đã dịch bằng Groq (`t50_passage_vi_backfill`): ghi `provider=groq`, `model_id` lấy từ `translation_cache.model_id` nếu có; nếu không có thì `legacy_unknown`.
- Pilot Codex `Mingsengzhuanchao/batch_20261111_213810.jsonl` (5 ID đầu, trước khi gắn rule): `provider=codex`, `model_id=codex-cli`, `rules_version=null` → **phải dịch lại** vì không có rule.
- Pilot Codex có rule (lần chạy sau khi sửa): `provider=codex`, `model_id=codex-cli`, `rules_version=b3557835b7b0f823`.
- Bản do code tự tạo (không qua AI, nếu có): `provider=code`, `model_id=null`.

## 6. Rủi ro

- **Prompt 18.000 ký tự** (139 rule) tăng chi phí và thời gian mỗi lần gọi; dễ timeout nếu nhà cung cấp chậm.
- **WIP trong cây chính** (`cbeta_translate_worker.py`, `t50_passage_vi_backfill.py`) chưa commit. Phải xử lý trước bước 4 (xem D0 bên dưới).
- **Hạn mức** chưa xác minh cho Codex và Gemini.
- **Số ID**: DB worktree có 44.820 passage, không khớp con số 49k đã nêu. Cần đối chiếu.

**D0 – Xử lý WIP trong cây chính** (cần trước bước 4): giữ WIP (commit riêng rồi gộp), hay khôi phục từ HEAD. Gateway trong WIP có thể dùng làm điểm khởi đầu nếu Admin xác nhận.

## 7. Kiểm chứng sau khi xong

- Test đơn vị và test "không đường lén" xanh.
- 5 ID live qua gateway, mỗi nhóm kind một mẫu.
- Bấm nút thật cho person, place, passage; chụp màn hình và log mạng.
- Đối chiếu `rules_version` trên mọi dòng kết quả với bản rule hiện tại.

# Kế hoạch: Dịch treo tên riêng, chờ chuẩn hóa ID Person/Place rồi nạp lại

> Trạng thái: **Admin đã duyệt kế hoạch gốc (2026-11-23). Bản này cập nhật theo kết quả P0.** Chưa sửa code, chưa sửa DB.
> Chưa cấp ID task. Admin cấp ID theo AGENTS.md §16 (kiểm trùng 2 tầng) trước khi làm P1.
> Ngày lập: 2026-11-23. Cập nhật sau P0: 2026-11-23.
> Worktree: `wt/pending-name-deferred-translation` (HEAD gốc `bc8252c5`). Số dòng trong file này đo trên HEAD đó.

---

## 1. Bối cảnh và vấn đề

Tab **Dịch ID Person** hiện dịch tốt về văn phong Phật giáo và ngữ nghĩa. Lỗi duy nhất là **tên riêng**: khi gặp cụm Hán chưa có authority, LLM tự phiên âm thành tên người tiếng Việt (ví dụ A000111 `今辨`, và các trường hợp trước đó: Phương Hội, Bạch Vân, Bảo Ninh).

Cổng T166 hiện **chặn cả bản dịch**:

- `app.py:23307-23321`: `identity_status == 'failed'` → HTTP 422, không ghi `translation_cache`.
- Cái bị chặn là toàn bộ bản dịch, dù phần lớn nội dung đúng.

**Mục tiêu:** giữ bản dịch đúng văn phong và ngữ nghĩa. Chỉ các tên riêng chưa xác nhận bị **treo** (giữ ở dạng Hán), chờ ID Person / ID Place được Admin xử lý. Khi tên đã được xác nhận trong DB, hệ thống **nạp lại** tên đó vào đúng vị trí, không gọi lại LLM.

---

## 2. Nguyên tắc

1. **Không bịa tên.** Tên chưa có authority không bao giờ được phiên âm thành tên Việt trong bản dịch lưu.
2. **Không chặn toàn bản dịch vì một tên.** Bản dịch có tên treo được lưu nháp.
3. **Không gọi lại LLM để sửa tên.** Tên thay từ placeholder lúc render/nạp lại, không find-replace trên văn bản đã dịch.
4. **Giữ nguyên HARD** khi tên bịa trùng mục LOCKED (xem Q1).
5. **Additive trước.** Schema thay đổi bằng bảng/cột mới, có thể DROP để revert (AGENTS.md §14).
6. **Phạm vi hẹp.** Thay đổi chỉ áp cho `source_type='dila_card'` (Person). Relation, place, retranslate không đổi hành vi (xem §3.6).

---

## 3. Thiết kế

### 3.1 Placeholder tên treo và đổi prompt

**Gốc rễ (P0 phát hiện):** prompt hiện tại bắt LLM phiên âm.
- `app.py:22519` (quy tắc 1): "Tên người và địa danh: phiên âm Hán-Việt tiêu chuẩn Phật học".
- `app.py:22525` (quy tắc 7): "nếu không có trong bảng mới tự phiên âm".

Nếu không đổi hai quy tắc này, LLM sẽ không bao giờ dùng placeholder. Đây là **thay đổi nội dung prompt**, nên sau P2 phải dịch thử một bộ mẫu và so văn phong trước/sau.

Quy tắc mới (thay quy tắc 1 và 7 cho tên người / địa danh chưa có trong bảng TÊN ĐÃ XÁC NHẬN):

```
[[N:今辨]]
```

- Cú pháp cố định: `[[N:` + cụm Hán + `]]`.
- Chỉ dùng cho tên người và địa danh. Tên tác phẩm vẫn giữ theo quy tắc 2 (Hán trong ngoặc đơn).
- Parser kiểm sau dịch: đếm placeholder, kiểm cú pháp, kiểm cụm Hán có trong `source_text`.
- Placeholder hỏng (thiếu `]]`, đổi ký tự, mất placeholder) → lỗi định dạng, không lưu, dịch lại tối đa 1 lần; vẫn lỗi thì `fail` như hiện tại.
- Người đọc không thấy placeholder thô: render thay bằng tên đã duyệt, hoặc nếu chưa duyệt thì hiện cụm Hán kèm nhãn "chờ tên".

### 3.2 Trạng thái (cập nhật sau P0)

**Không thêm trạng thái mới.** Dùng lại `review_required`, vì:
- Gate đã trả `review_required` cho UNKNOWN_REVIEW và ghi cache dưới dạng nháp (`canonical_lock.py:1290`).
- Spec T166 (`docs/Mimo-Flash/X-T166-canonical-identity-guard-SPEC.md:296-297`): trusted read = `identity_status IS NULL OR = 'pass'`. Mọi `review_required` đã không được tin cậy sẵn.

| Trạng thái | Ý nghĩa | Ghi `translation_cache` như bản tin cậy? |
|---|---|---|
| `pass` | Không placeholder, không issue | Có (như hiện tại) |
| `review_required` | Có placeholder chưa duyệt (`identity_issues` chứa mã `PENDING_NAME`), không HARD | **Không**, chỉ nháp (đã đúng sẵn theo spec) |
| `failed` | HARD (MISMATCH/INVENTION trùng LOCKED), hoặc lỗi định dạng placeholder | Không (như hiện tại) |

Điểm cần làm khi P3: nhánh `PENDING_NAME` phải nằm trong `identity_issues` để phân biệt với UNKNOWN_REVIEW. Tab admin lọc theo mã này.

### 3.3 Bảng mới `pending_name_slots`

```sql
CREATE TABLE IF NOT EXISTS pending_name_slots (
  slot_id        INTEGER PRIMARY KEY,
  person_id      TEXT NOT NULL,          -- ID đang dịch (A000111)
  source_hanzi   TEXT NOT NULL,          -- cụm Hán (今辨)
  entity_type    TEXT,                   -- PERSON | PLACE
  run_id         INTEGER,                -- translation_runs.id nơi phát sinh
  status         TEXT NOT NULL DEFAULT 'open',  -- open | resolved | stale
  resolved_vi    TEXT,                   -- tên đã duyệt khi resolved
  resolved_ref   TEXT,                   -- id bản ghi authority đã duyệt
  created_at     TEXT NOT NULL,
  resolved_at    TEXT
);
CREATE INDEX IF NOT EXISTS idx_pns_hanzi_status ON pending_name_slots(source_hanzi, status);
```

- Một bản dịch có nhiều placeholder → nhiều dòng.
- Bảng này không thay thế `vn_person_authority`, chỉ là sổ theo dõi chỗ đang chờ.
- `translation_runs` không có cột `person_id`; khóa thực tế là `entity_id`. Có sẵn cột `run_id` (chưa rõ nghĩa, xem §9). Dùng `translation_runs.id` làm khóa cho `pending_name_slots.run_id`.

### 3.4 Nạp lại khi tên được xác nhận

Job `resolve_pending_names` (chạy khi Admin lưu tên, hoặc chạy tay):

1. Lấy slot `open` có `source_hanzi` vừa có bản ghi authority đã duyệt.
2. Đánh dấu `resolved`, ghi `resolved_vi`, `resolved_ref`.
3. Với mỗi `person_id` bị ảnh hưởng: nếu không còn slot `open` → render lại từ placeholder bằng tên đã duyệt → chuyển `review_required` thành `pass` → ghi cache qua `write_cache` (`style_constitution.py:719`).
4. **Không gọi LLM.** Còn slot `open` ở chỗ khác → giữ `review_required`.

Nếu bản dịch gốc đã bị xóa hoặc đã dịch lại → slot chuyển `stale`, không nạp.

### 3.5 Tab Admin "Chờ chuẩn hóa tên"

- Danh sách slot `open`, nhóm theo `source_hanzi`.
- Cột: cụm Hán, loại (PERSON/PLACE), số bản dịch đang treo, danh sách `person_id`, lần xuất hiện gần nhất, tuổi slot.
- Nút mở ID Person / ID Place liên quan để Admin cập nhật tên.
- Nút "Chạy nạp lại" (job §3.4).
- Chỉ Admin thấy tab.

### 3.6 Nơi cần sửa (cập nhật theo P0)

| Vị trí (HEAD `bc8252c5`) | Thay đổi | Ghi chú |
|---|---|---|
| `app.py:22519`, `:22525` | Đổi quy tắc 1 và 7 của prompt | Gốc rễ, xem §3.1 |
| `canonical_lock.py:693-753` (`_check_canonical_invention`) | Tên bịa không trùng LOCKED (WARN) → sinh mã `PENDING_NAME` và slot | Hiện là WARN, giữ nguyên mức |
| `canonical_lock.py:1270-1300` (`post_assert`) | Không đổi mức HARD. Thêm mã `PENDING_NAME` khi cần | Giữ `failed` cho HARD |
| `canonical_lock.py:1848` (`post_check_translation`) | Chỉ thêm tham số `source_type`/`allow_pending`; mặc định giữ hành vi cũ | Gọi ở 8 nơi, xem dưới |
| `app.py:23307-23321` (endpoint `/dila_translate`) | Nhánh `review_required` có `PENDING_NAME` → lưu nháp, trả 200 kèm cờ; nhánh `failed` giữ 422 | Chỉ khi `source_type='dila_card'` |
| `app.py:23652-23656` (worker `_t50_auto_translate_dila_card`) | Cùng quy tắc | Tách hàm chung trước (P0.5) |
| `app.py:22469` (`_build_dila_card_prompt`) | Đổi quy tắc 1, 7 | Trùng với `core.py:12185` — xem §9 |
| Hàm render | Thay placeholder bằng tên đã duyệt | Mới |
| Mới: `pending_name_resolver.py` | Job §3.4 | Mới |
| Mới: route + trang admin | Tab §3.5 | Mới |

**Các nơi gọi `post_check_translation` (blast radius):** `app.py` 8093 (relation), 22398, 23300 (dila_translate), 23647 (worker), 24277, 24353, 24492 (retranslate/batch), 25346 (place). Chỉ bật nhánh `PENDING_NAME` cho `source_type='dila_card'` (23300, 23647). Các nơi khác giữ hành vi cũ.

**Các đường đọc cache phải render placeholder (kết quả §9):** endpoint `/dila_translate` có 3 nhánh trả bản đã lưu: hit (`app.py:23132-23160`), fallback (`:23171-23195`), stale (`:23197-23214`). Cả ba trả thẳng `translated_text` ra UI. Nếu chưa render placeholder thì UI sẽ thấy `[[N:…]]` thô.

---

## 4. Các bước triển khai

| Bước | Nội dung | Kiểm chứng | Trạng thái |
|---|---|---|---|
| **P0** | Đọc đường ghi cache, worker, handler 422, prompt, gate | Báo cáo + số dòng | **Xong** (kể cả §9) |
| **P0.5** | Tách pipeline dịch Person (endpoint 23049 và worker 23550 đang trùng logic) thành một hàm dùng chung. Không đổi hành vi | Test hồi quy: output cache giống hệt trước/sau trên cùng input | Xong (`e662a46c`). Phạm vi thực tế: tách 4 helper trùng nguyên văn (name vi map, name lock, source, postprocess, store); luồng điều khiển và response của endpoint/worker giữ nguyên. Kiểm: 5 test helper thuần (`tests/test_p05_person_helpers.py`). Chưa có test tích hợp endpoint/worker vì cần DB thật |
| **P1** | Tạo bảng `pending_name_slots` (additive, idempotent); đọc schema `translation_runs` trước | Migration chạy 2 lần không lỗi; `PRAGMA table_info` đúng | Xong (module `pending_name_schema.py`, 7 test trên SQLite trong bộ nhớ). Chưa gắn vào startup của app (thuộc P3). Chưa áp lên DB thật |
| **P2** | Đổi prompt quy tắc 1, 7 + parser placeholder | Dịch thử bộ mẫu (≥5 ID, có tên treo và không tên treo); so văn phong trước/sau; test parser: đúng, thiếu `]]`, sai Hán, nhiều placeholder | **Xong phần prompt + chốt chặn.** Admin trả lời Q5: không tự phiên âm; chỉ dùng tên đã xác nhận. Quy tắc 1 và 7 đổi sang `[[N:…]]` (app.py, `_build_dila_card_prompt`). `_dila_person_postprocess` trả `placeholders` và `placeholder_errors`. Endpoint và worker trả lỗi `pending_name_deferred` (422 / fail) khi có placeholder, KHÔNG lưu cache, để P3 thay bằng lưu nháp. 38 test thuần pass. Chưa kiểm dịch thật (cần DB) **Bổ sung:** địa danh đã duyệt (`namevi_map_places.vn_name_status='reviewed'`, bỏ tên Hán có nhiều cách dịch) xuất hiện trong nguồn được nạp vào prompt (khối "ĐỊA DANH ĐÃ XÁC NHẬN"). Khóa cache (`extra_hash`) đã gồm dòng địa danh, nên khi tên đổi thì cache cũ không còn khớp. Quy tắc 12 đã đồng bộ với quy tắc 1 và 7 (`[[N:…]]` thay vì giữ Hán). Hệ quả: các người có địa danh đã duyệt trong nguồn sẽ có khóa cache mới, nên lần dịch sau sẽ gọi Codex lại (tốn quota). Chưa đo số lượng ||
| **P3** | Nhánh `PENDING_NAME` trong gate + lưu nháp (chỉ `dila_card`) | Tên bịa không LOCKED → `review_required` + `PENDING_NAME`, không 422; trùng LOCKED → vẫn 422; cache không có dòng `pass` mới | **Xong (endpoint `/dila_translate`).** Tên treo hợp lệ → lưu nháp `review_required` + mã `PENDING_NAME` (`pending_gate`), không đưa về `pass`. Trùng LOCKED (`failed`) vẫn 422. Placeholder sai cú pháp → 422 `placeholder_invalid`, không lưu. Cờ `done` = không thiếu trường VÀ không còn placeholder; trả thêm `pending_names`. Ba nhánh đọc cache (hit, fallback, stale) cùng áp dụng. **Worker tự động KHÔNG lưu nháp** (giữ phương án b của Admin: chỉ ghi khi PASS), vẫn trả `fail` `pending_name_deferred`. Đã biết: nhánh đọc trả placeholder THÔ cho UI (chưa render, chờ P5). 48 test thuần pass. Chưa kiểm dịch thật (cần DB) |
| **P4** | Job `resolve_pending_names` | Nạp đúng, không gọi LLM, không ghi cache khi còn slot open | **Xong.** `pending_name_resolver.py`: ghi sổ khi lưu nháp (`open_slots`, phần P3 còn thiếu); tên đã duyệt từ `people.name_vi` và `namevi_map_places` (reviewed), chỉ khi MỌI nguồn cho cùng một tên; thay placeholder trong bản nháp; kiểm lại bằng cổng T166 (`_pn_recheck`); chỉ nâng lên `pass` khi kiểm lại đạt. Không gọi LLM. Mặc định `dry_run`. Slot chỉ chuyển `resolved` khi bản nháp thật sự được nâng; nếu chưa đủ cụm hoặc kiểm lại thất bại thì slot giữ `open`. Chưa có route/nút chạy (P5). Bản nháp tạo TRƯỚC commit này không có sổ, cần backfill từ `identity_issues` (PENDING_NAME). 60 test thuần pass. Chưa kiểm dịch thật |
| **P5** | Tab admin + nút nạp lại | Kiểm tay trên `127.0.0.1:8080` | **Một phần:** trang `admin/pending_names.html` (chỉ admin: token `X-Session-Token`), route `GET /daoanh/api/admin/pending-names` và `POST …/run` (mặc định dry-run; chỉ ghi khi `dry_run:false`). Nút "Nạp lại thật" chỉ bật sau khi xem thử có bản nháp được nâng. **Chưa làm:** (1) hiển thị placeholder cho UI tab Dịch ID Person (`translation_progress.html`) — hiện các nhánh đọc trả placeholder thô; (2) kiểm trên trình duyệt với DB thật. (Backfill sổ cho bản nháp cũ đã làm: `backfill_slots` + `scripts/pending_name_backfill.py`, mặc định dry-run.) JS trang đã kiểm cú pháp; 62 test thuần pass |
| **P6** | QA bằng `daoanh-qa` (chỉ đọc) + `npm run pipeline` | Output thật | Chưa làm |

Mỗi bước là một commit trong worktree. Không `git add .`. Không tự merge. Chỉ Claude điều phối merge qua `wt_integrate.py` sau khi QA đạt.

---

## 5. Test

- **Đơn vị:** parser placeholder; `post_assert` với tên bịa không LOCKED và có LOCKED; `_check_canonical_invention` sinh `PENDING_NAME`.
- **Hồi quy P0.5:** cache output của endpoint và worker giống trước/sau trên cùng input.
- **Tích hợp:** dịch ID có tên treo → `review_required` + `PENDING_NAME`, không có dòng cache `pass`; xác nhận tên → nạp lại → `pass`.
- **Hồi quy gate:** `tests/test_t166_matrix.py`, `tests/test_t166_invention_severity.py`, `tests/test_t166_title_allowlist.py` phải xanh. Đặc biệt ca E (UNKNOWN_REVIEW không phải failed) và ca #12 ("Tôi thích uống trà" → 0 issue).
- **Biên:**
  - Một Hán có hai ID khác nhau.
  - Tên duyệt sau khi bản dịch đã dịch lại → slot `stale`.
  - Nhiều slot cùng `person_id`, chỉ một slot được duyệt → vẫn `review_required`.
  - LLM bỏ mất placeholder → fail, không nháp sai.
- **Kiểm DB:** so `translation_cache` trước/sau.

---

## 6. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Đổi prompt làm giảm chất lượng văn phong | P2 có bộ mẫu so trước/sau, Admin duyệt trước P3 |
| Bản nháp có Hán bị đọc như bản đã duyệt | Giao diện gắn nhãn "chờ tên"; không vào cache tin cậy |
| LLM làm hỏng placeholder | Kiểm cú pháp; dịch lại tối đa 1 lần; sau đó fail |
| Tên duyệt nhưng sai | Chỉ nạp khi có `resolved_ref` từ bản ghi authority đã duyệt |
| Slot tồn đọng | Tab admin hiện tuổi slot; Admin có thể đánh `stale` |
| Nới gate làm yếu chống bịa tên | Chỉ cho tên **không** trùng LOCKED; trùng LOCKED vẫn HARD (Q1) |
| Ảnh hưởng relation/place/retranslate | Phạm vi `dila_card` (§3.6) |
| Sửa một nơi, quên nơi kia (endpoint và worker) | P0.5 gộp thành một hàm trước khi sửa |
| `done: true` giả khi bản còn placeholder (`done` hiện chỉ dựa trên `missing_fields`) | P3 đổi `done` thành: không missing VÀ không còn slot `open` |
| Placeholder thô lộ ra UI qua 3 nhánh đọc cache | Render placeholder trong mọi nhánh trả về (§3.6) |
| Gateway không kiểm placeholder (validator mặc định chỉ kiểm JSON) | Kiểm placeholder ở app (P2), không dựa vào gateway |

---

## 7. Rollback

- Code: `git revert <sha>` từng commit P0.5–P5.
- DB: `DROP TABLE pending_name_slots` (sổ theo dõi, không mất dữ liệu gốc).
- Cache: nhánh mới không ghi dòng `pass` trước P4, nên revert không cần khôi phục cache. Sao lưu `data/lineage.db` trước P1.
- Prompt: revert commit P2 khôi phục quy tắc phiên âm cũ.

---

## 8. Câu hỏi cần Admin quyết

1. **Q1 — Tên bịa trùng từ với mục LOCKED:** giữ HARD hay treo? Đề xuất: **giữ HARD**.
2. **Q2 — Ai được duyệt tên:** chỉ Admin, hay cho người dùng đề xuất? Đề xuất: **chỉ Admin duyệt**.
3. **Q3 — Ngưỡng hoàn tất:** bản dịch chỉ `pass` khi **mọi** slot đã resolved? Đề xuất: **có**.
4. **Q4 — Thứ tự:** làm P0.5–P4 trước, kiểm bằng A000111, rồi mới P5? Đề xuất: **có**.
5. **Q5 — Đổi prompt (mới, từ P0):** Admin có duyệt đổi quy tắc 1 và 7 của prompt không? Đây là thay đổi hành vi dịch cho toàn bộ Person, nên cần duyệt riêng trước P2.

---

## 9. Kết quả kiểm bổ sung (sau P0)

- **Validator T167:** `translate_prompt` (`scripts/t167_gateway.py:413`) mặc định dùng `validate_json_card` (`:~395-410`), chỉ kiểm "JSON object không rỗng". Đường dila không truyền validator. Gateway **không** kiểm placeholder; phải kiểm ở app (P2).
- **Hàm prompt runtime:** `app.py:22469` (`_build_dila_card_prompt`), được gọi tại `app.py:23232` và `:23604`. `core.py` không được `app.py` import. Chú thích `app.py:24018` cho biết code được chép từ core.py sang app.py ngày 2026-11-01. `core.py:12185` là bản sao không chạy cho đường này. **Chỉ sửa prompt ở `app.py`.**
- **Đường đọc cache và cờ `done`:** endpoint `/dila_translate` (`app.py:23050`):
  - Nhánh hit (`:23132-23160`) trả `identity_status`, `identity_issues`, `done`.
  - Nhánh fallback (`:23171-23195`) và stale (`:23197-23214`) không đọc identity.
  - `done` = `len(missing_fields) == 0`, nên bản còn placeholder vẫn ra `done: true` nếu các trường đã có chữ. P3 phải đổi `done` thành: không missing VÀ không còn slot `open`.
  - Giao diện tab tiến độ (`admin/translation_progress.html`) dùng `identity_status` 15 lần, nên đã có chỗ hiện badge nháp. Cần xác nhận khi làm P5.
  - `TRUSTED_IDENTITY = (None, '', 'pass')` (`style_constitution.py:900`). `DRAFT_IDENTITY = ('failed', 'conflict', 'review_required')` (`:904`).
- **Schema `translation_runs` (đọc read-only từ DB chính):** `id, entity_id, source_type, model_id, prompt_version, rules_version, result, error_type, error, run_id, created_at`. Không có `person_id`; khóa thực tế là `entity_id`. Cột `run_id` có sẵn, nghĩa chưa rõ, cần đọc code ghi cột này trước khi dùng. `translation_cache` có sẵn `identity_status` và `identity_issues`.
- **Dữ liệu A000111:** vẫn chưa kiểm. Có thể đọc `translation_cache` của A000111 bằng đường dẫn tuyệt đối tới DB chính (read-only), nếu bạn cho phép.
- Chưa cấp ID task; chưa kiểm trùng ID (AGENTS.md §16).

---

## 10. Nhật ký P0

- Đọc: `style_constitution.py:719` (write_cache), `app.py:23049-23321` (endpoint), `app.py:23550-23677` (worker), `app.py:22469-22540` (prompt), `app.py:22663` (hanzi leakage), `app.py:22793` (missing fields), `canonical_lock.py:1213` (pre_assert), `:1270` (post_assert), `:1848` (post_check_translation), `:1862-1899` (gate wrapper).
- Phát hiện: (a) `review_required` đã có sẵn; (b) prompt quy tắc 1 và 7 là gốc rễ; (c) logic endpoint và worker trùng; (d) gate có 8 nơi gọi; (e) placeholder an toàn với parser JSON và `_post_edit_hanzi_leakage`.

---

## 11. Nhật ký vận hành

- **Backfill sổ `pending_name_slots`** (`scripts/pending_name_backfill.py`, commit `b0769f20`). Chạy xem trước trên DB thật: 0 bản nháp có placeholder, nên chưa ghi sổ nào.
- **Dọn 58 bản nháp `failed` cũ** (`scripts/invalidate_legacy_failed_dila.py`). Đây là dữ liệu ghi trước commit `b04cbf55` (2026-11-15 20:41 +0700), khi code còn cho lưu định danh failed. Đã áp dụng bằng `--apply` do Admin duyệt:
  - Đổi `status` từ `auto` sang `invalidated` cho 58 dòng. Không xóa dòng, không đổi `translated_text` hay `identity_status`.
  - File backup trạng thái cũ: `E:\Backup 2025\QuaiTieuTu\db_backup_2026-11-23\failed_dila_before_invalidate.json` (58 dòng, đều `auto`/`failed`).
  - Xem trước sau khi áp dụng: 0 dòng còn lại.
  - Hoàn tác: đặt lại `status='auto'` theo `id` trong file backup.
- **Bản sao DB đầy đủ** `E:\Backup 2025\QuaiTieuTu\db_backup_2026-11-23\lineage.db`: đã kiểm, tồn tại, cùng dung lượng với DB gốc (1834.0 MB).
- **Thử nghiệm A000019 (2026-11-23, sau khi tích hợp `wt/pending-name-deferred-translation` vào cây chính, merge `e88f0bb4`):**
  - Lần 1, prompt cũ (trước fix): `422 identity_failed`. Lỗi HARD `CANONICAL_IDENTITY_MISMATCH` cho `慧行` (A001706) và `正因` (A000263). LLM dịch cả hai thành cùng một tên người, không dùng placeholder.
  - Fix prompt (`eaf654ad`, đã tích hợp): thêm khối `=== TÊN CHƯA XÁC NHẬN ===` liệt kê từng tên Hán trong `relations` chưa có tên Việt xác nhận, kèm `[[N:<tên Hán>]]`.
  - Lần 2, prompt mới: hết lỗi HARD, lưu được nháp `review_required` với 17 placeholder, `done: false`. Nhưng lần đầu nháp **không được ghi** (dòng 1919 vẫn là bản cũ): `write_cache` dùng `ON CONFLICT ... DO UPDATE WHERE status='invalidated'`, nên khi dòng cùng khóa còn `auto` thì SQLite bỏ qua mà không báo lỗi. Đã xác nhận bằng đọc DB.
  - Xử lý (duyệt bởi Admin): đổi dòng 1919 sang `invalidated` (có backup). Sau đó POST lại: nháp được ghi, `translation_id=1919`, `status=auto`, `review_required`, 17 placeholder, mã `PENDING_NAME`.
  - Lần đầu LLM viết sai 3 tên thành mảnh (`奇`, `從`, `恩`) thay vì `法奇`, `法從`, `法恩`, làm 3 slot rác. Lần POST cuối LLM viết đủ tên. 6 slot rác (3 mảnh + 3 tên đầy đủ mồ côi) đã ở `stale`.
  - Kết quả cuối: 17 slot `open` khớp đúng 17 placeholder của nháp; 6 slot `stale`.
  - Còn lại: WARN `LOCKED_NAME_NOT_RENDERED` cho `慧行` (canonical Tuệ Hàng). Tên này đang treo, cần xem khi duyệt nháp.
  - Lưu ý về sao lưu: file `row_1919_before_invalidate.json` chứa bản 1919 lúc 16:55 (0 placeholder), không phải bản nháp 19:42 như kỳ vọng. Chưa giải thích được nguyên nhân. Không ảnh hưởng dữ liệu hiện tại.
  - Lỗi hook: lệnh ghi nhắm cây chính bị `guard` chặn, nên các bước DB phải do người dùng chạy script trong PowerShell.
  - Chưa làm: sửa `write_cache` để nháp `review_required` được ghi đè dòng `auto` cùng khóa (đề xuất ở bước sau, cần duyệt).


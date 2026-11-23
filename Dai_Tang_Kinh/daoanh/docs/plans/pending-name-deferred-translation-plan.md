# Kế hoạch: Dịch treo tên riêng, chờ chuẩn hóa ID Person/Place rồi nạp lại

> Trạng thái: **ĐỀ XUẤT — chờ Admin duyệt.** Chưa sửa code, chưa sửa DB, chưa commit.
> Chưa cấp ID task. Admin cấp ID theo AGENTS.md §16 (kiểm trùng 2 tầng) khi duyệt.
> Ngày lập: 2026-11-23.
> Vị trí đích khi được duyệt: `docs/plans/pending-name-deferred-translation-plan.md` (trong worktree của task).

---

## 1. Bối cảnh và vấn đề

Tab **Dịch ID Person** hiện dịch tốt về văn phong Phật giáo và ngữ nghĩa. Lỗi duy nhất là **tên riêng**: khi gặp cụm Hán chưa có authority, LLM tự phiên âm thành tên người tiếng Việt (ví dụ A000111 `今辨`, và các trường hợp trước đó: Phương Hội, Bạch Vân, Bảo Ninh).

Cổng T166 hiện **chặn cả bản dịch**:

- `app.py:23307-23321`: `identity_status == 'failed'` → HTTP 422, không ghi `translation_cache`.
- Cái bị chặn là toàn bộ bản dịch, dù phần lớn nội dung đúng. Phải dịch lại toàn bộ chỉ để sửa một cái tên.

**Mục tiêu:** giữ bản dịch đúng văn phong và ngữ nghĩa. Chỉ các tên riêng chưa xác nhận bị **treo** (giữ ở dạng Hán), chờ ID Person / ID Place được Admin xử lý. Khi tên đã được xác nhận trong DB, hệ thống **nạp lại** tên đó vào đúng vị trí, không gọi lại LLM.

---

## 2. Nguyên tắc

1. **Không bịa tên.** Tên chưa có authority không bao giờ được phiên âm thành tên Việt trong bản dịch lưu.
2. **Không chặn toàn bản dịch vì một tên.** Bản dịch có tên treo được lưu ở trạng thái nháp riêng.
3. **Không gọi lại LLM để sửa tên.** Tên được thay từ placeholder lúc render/nạp lại, không find-replace trên văn bản đã dịch (đổi tên có thể làm sai tiểu từ và cách ngắt câu quanh tên).
4. **Giữ nguyên HARD** khi tên bịa trùng mục LOCKED (xem Q1).
5. **Additive trước.** Schema thay đổi bằng bảng/cột mới, có thể DROP để revert (AGENTS.md §14).

---

## 3. Thiết kế

### 3.1 Placeholder tên treo

LLM được hướng dẫn: gặp tên riêng cần authority mà chưa có tên Việt đã duyệt thì **không phiên âm**, thay bằng:

```
[[N:今辨]]
```

- Cú pháp cố định: `[[N:` + cụm Hán + `]]`.
- Parser kiểm sau dịch: đếm placeholder, kiểm cú pháp, kiểm cụm Hán có trong `source_text`.
- Placeholder hỏng (thiếu `]]`, đổi ký tự, mất placeholder) → lỗi định dạng, không lưu, dịch lại tối đa 1 lần; vẫn lỗi thì `fail` như hiện tại.
- Người đọc không bao giờ thấy placeholder thô: render thay bằng tên đã duyệt, hoặc nếu chưa duyệt thì hiện cụm Hán kèm nhãn "chờ tên".

### 3.2 Trạng thái mới

| Trạng thái | Ý nghĩa | Ghi `translation_cache` như bản tin cậy? |
|---|---|---|
| `done` | Không còn placeholder, không có HARD | Có (như hiện tại) |
| `pending_name` (mới) | Còn placeholder chưa duyệt, không có HARD | **Không**, chỉ lưu nháp |
| `fail` / `identity_failed` | Lỗi định dạng hoặc HARD | Không (như hiện tại) |

`pending_name` khác `review_required` hiện có: `review_required` là cả bản dịch đáng nghi; `pending_name` là bản đã kiểm, chỉ thiếu tên.

### 3.3 Bảng mới `pending_name_slots`

```sql
CREATE TABLE IF NOT EXISTS pending_name_slots (
  slot_id        INTEGER PRIMARY KEY,
  person_id      TEXT NOT NULL,          -- ID đang dịch (A000111)
  source_hanzi   TEXT NOT NULL,          -- cụm Hán (今辨)
  entity_type    TEXT,                   -- PERSON | PLACE | ... (nếu biết)
  run_id         INTEGER,                -- translation_runs.id nơi phát sinh
  status         TEXT NOT NULL DEFAULT 'open',  -- open | resolved | stale
  resolved_vi    TEXT,                   -- tên đã duyệt khi resolved
  resolved_ref   TEXT,                   -- nguồn xác nhận (id bản ghi authority)
  created_at     TEXT NOT NULL,
  resolved_at    TEXT
);
CREATE INDEX IF NOT EXISTS idx_pns_hanzi_status ON pending_name_slots(source_hanzi, status);
```

- Một bản dịch có nhiều placeholder → nhiều dòng.
- Bảng này không thay thế `vn_person_authority`, chỉ là sổ theo dõi chỗ đang chờ.

### 3.4 Nạp lại khi tên được xác nhận

Job `resolve_pending_names` (chạy khi Admin lưu tên, hoặc chạy tay):

1. Lấy slot `open` có `source_hanzi` vừa có bản ghi authority đã duyệt.
2. Đánh dấu `resolved`, ghi `resolved_vi`, `resolved_ref`.
3. Với mỗi `person_id` bị ảnh hưởng: nếu không còn slot `open` → render lại từ placeholder bằng tên đã duyệt → chuyển `pending_name` thành `done` → ghi `translation_cache` qua cùng hàm `_t165_write_cache`.
4. **Không gọi LLM.** Còn slot `open` ở chỗ khác → giữ `pending_name`.

Nếu bản dịch gốc đã bị xóa hoặc đã dịch lại → slot chuyển `stale`, không nạp.

### 3.5 Tab Admin "Chờ chuẩn hóa tên"

- Danh sách slot `open`, nhóm theo `source_hanzi`.
- Cột: cụm Hán, loại (PERSON/PLACE), số bản dịch đang treo, danh sách `person_id`, lần xuất hiện gần nhất, tuổi slot.
- Nút mở ID Person / ID Place liên quan để Admin cập nhật tên.
- Nút "Chạy nạp lại" (job §3.4).
- Chỉ Admin thấy tab (theo cơ chế quyền sẵn có của trang admin).

### 3.6 Nơi cần sửa khi triển khai

| Vị trí | Thay đổi |
|---|---|
| `canonical_lock.py:693-753` (`_check_canonical_invention`) | Tên bịa không trùng LOCKED (WARN) → tạo slot, không đưa vào issue chặn |
| `canonical_lock.py:1270-1300` (`post_assert`) | Thêm nhánh `pending_name`; giữ HARD cho `CANONICAL_IDENTITY_MISMATCH` và `CANONICAL_INVENTION` trùng LOCKED |
| `app.py:23307-23321` | Nhánh `pending_name` lưu nháp (không 422); nhánh HARD giữ nguyên |
| `app.py` worker `_t50_auto_translate_dila_card` | Cùng quy tắc: `pending_name` không ghi cache tin cậy |
| Prompt dịch | Thêm hướng dẫn dùng `[[N:…]]` |
| Hàm render bản dịch | Thay placeholder bằng tên đã duyệt |
| Mới: `pending_name_resolver.py` (hoặc tương đương) | Job §3.4 |
| Mới: route + trang admin | Tab §3.5 |

Trước khi sửa phải đọc lại đường ghi cache (`_t165_write_cache`) và worker tự động để biết chính xác nơi ghi `translation_cache`.

---

## 4. Các bước triển khai

| Bước | Nội dung | Kiểm chứng |
|---|---|---|
| **P0** | Đọc đường ghi cache, worker, handler 422, prompt dịch; báo cáo điểm sửa kèm số dòng | Báo cáo ngắn |
| **P1** | Tạo bảng `pending_name_slots` (additive, idempotent) | Chạy migration 2 lần không lỗi; `PRAGMA table_info` đúng |
| **P2** | Parser placeholder + kiểm cú pháp | Test: đúng, thiếu `]]`, sai Hán, nhiều placeholder |
| **P3** | Nhánh `pending_name` trong `post_assert` + lưu nháp | Tên bịa không LOCKED → `pending_name`, không 422; trùng LOCKED → vẫn 422 |
| **P4** | Job `resolve_pending_names` | Nạp đúng, không gọi LLM, không ghi cache khi còn slot open |
| **P5** | Tab admin + nút nạp lại | Kiểm tay trên `127.0.0.1:8080` |
| **P6** | QA bằng `daoanh-qa` (chỉ đọc) + `npm run pipeline` | Output thật |

Mỗi bước là một commit trong worktree của task (ORCA_WORKFLOW). Không `git add .`. Không tự merge.

---

## 5. Test

- **Đơn vị:** parser placeholder; `post_assert` với tên bịa không LOCKED và có LOCKED.
- **Tích hợp:** dịch ID có tên treo → `pending_name`, không có dòng cache tin cậy; xác nhận tên → nạp lại → `done`.
- **Hồi quy:** `tests/test_t166_matrix.py`, `tests/test_t166_invention_severity.py`, `tests/test_t166_title_allowlist.py` phải xanh. Đặc biệt ca E (UNKNOWN_REVIEW không phải failed) và ca #12 ("Tôi thích uống trà" → 0 issue).
- **Biên:**
  - Một Hán có hai ID khác nhau.
  - Tên duyệt sau khi bản dịch đã dịch lại → slot `stale`.
  - Nhiều slot cùng `person_id`, chỉ một slot được duyệt → vẫn `pending_name`.
  - LLM bỏ mất placeholder → fail, không nháp sai.
- **Kiểm DB:** so `translation_cache` trước/sau.

---

## 6. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Bản nháp có Hán bị đọc như bản đã duyệt | Giao diện gắn nhãn "chờ tên"; không vào cache tin cậy |
| LLM làm hỏng placeholder | Kiểm cú pháp; dịch lại tối đa 1 lần; sau đó fail |
| Tên duyệt nhưng sai | Chỉ nạp khi có `resolved_ref` từ bản ghi authority đã duyệt |
| Slot tồn đọng | Tab admin hiện tuổi slot; Admin có thể đánh `stale` |
| Nới cổng làm yếu chống bịa tên | Chỉ nới cho tên **không** trùng LOCKED; trùng LOCKED vẫn HARD (Q1) |

---

## 7. Rollback

- Code: `git revert <sha>` từng commit P1–P5.
- DB: `DROP TABLE pending_name_slots` (chỉ là sổ theo dõi, không mất dữ liệu gốc).
- Cache: nhánh mới không ghi dòng tin cậy trước P4, nên revert không cần khôi phục cache. Vẫn sao lưu `data/lineage.db` trước P1.

---

## 8. Câu hỏi cần Admin quyết

1. **Q1 — Tên bịa trùng từ với mục LOCKED:** giữ HARD hay treo? Đề xuất: **giữ HARD** (sửa tên đã khóa, không phải thiếu authority).
2. **Q2 — Ai được duyệt tên:** chỉ Admin, hay cho người dùng đề xuất? Đề xuất: **chỉ Admin duyệt**.
3. **Q3 — Ngưỡng hoàn tất:** bản dịch chỉ `done` khi **mọi** slot đã resolved? Đề xuất: **có**.
4. **Q4 — Thứ tự:** làm P0–P4 trước, kiểm bằng A000111, rồi mới P5 (tab)? Đề xuất: **có**.

---

## 9. Chưa làm

- Chưa đọc đường ghi cache và worker (P0).
- Chưa kiểm dữ liệu thật A000111 (cần Admin cho phép truy vấn DB, hoặc copy `identity_issues` từ response 422).
- Chưa cấp ID task; chưa kiểm trùng ID (AGENTS.md §16).

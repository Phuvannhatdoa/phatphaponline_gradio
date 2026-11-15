# Audit / Bug Fix Report — NOZH_PERSON_STATUS

> Worktree: `wt/t50-nozh-status-fix`. Chưa commit, chưa tích hợp vào cây chính
> (chờ Admin duyệt rồi merge qua `scripts/wt_integrate.py`).

## 0. Bug gốc (từ Admin)

Tab "Dịch ID Person" trong `/daoanh/admin/translation_progress.html#t50` gắn
nhãn TRẠNG THÁI = "— Không Hán văn" sai cho các person CÓ Hán văn (tiểu sử,
trích dẫn CBETA, kinh trong Đại Tạng…) nhưng chỉ chưa được dịch.

Case mẫu: `A000057` (person.html?id=A000057) — có Hán văn thật nhưng UI báo
"Không Hán văn".

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | SQLite `data/lineage.db` — bảng `people` (cột `bio`) VÀ bảng `ttl_v2_source_records` (`kind='DILA_XML'`, cột `raw_text` — TEI XML gốc DILA, chứa `<note type="extensive">`, `<listBibl>`, `<note type="worksInTripitaka">`, v.v.) |
| API endpoint | `GET /daoanh/api/dila/persons` (trả `items[].has_bio_zh`, `.dila_card_missing`, `.dila_card_done`) — dùng bởi CẢ `admin/translation_progress.html` VÀ `admin/dila_person_index.html` |
| Resolver / logic | `app.py:9710` (SQL `has_bio_zh`), `app.py:9760-9779` (vòng loop gán `dila_card_*`), `app.py:_t148_dila_source_fields` (~22360), `app.py:_t148_dila_missing_fields` (~22386), `app.py:_t148_get_extra`/`_t148_load_dila_extra` (~6175-6408, parse TEI XML từ `ttl_v2_source_records`) |
| Component / renderer | `admin/translation_progress.html:psRenderRows()` (dòng ~1549-1608, nhánh `else if (it.has_bio_zh)` / `else` ở dòng 1581-1586); `admin/dila_person_index.html:227` (badge "— Không có Hán văn") |
| Schema contract | `has_bio_zh` TRƯỚC = `LENGTH(COALESCE(people.bio,''))>0` (chỉ 1 cột) → SAU = true nếu CÓ ÍT NHẤT 1 trong ~13 trường Hán thật (`_DILA_FIELD_LABELS`: `alt_names, occupation, place_of_origin, dynasty_xml, bio_concise(=people.bio), bio_extensive, listbibl, works_tripitaka, works_by, secondary_lit, mentioned_in, active_at, death_note, birth_death_quote`) |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** resolver (API tính sai field `has_bio_zh`, không phải lỗi renderer/UI).
- **Nguyên nhân chính xác:** `app.py` route `api_dila_persons_search` tính
  `has_bio_zh` bằng SQL `(LENGTH(COALESCE(p.bio,'')) > 0)` — CHỈ xét cột
  `people.bio`. Nhưng Hán văn thật của một person DILA nằm rải ở ~13 trường
  khác nhau (bio + "extra" DILA XML: `bio_extensive`, `listbibl`,
  `works_tripitaka`, `works_by`, `death_note`, `birth_death_quote`, …) — đúng
  schema mà HÀM KHÁC trong CÙNG route (`_t148_dila_source_fields` /
  `_t148_dila_missing_fields`, dùng để tính `dila_card_missing`/`dila_card_done`)
  đã xét đúng. Hai hàm tính "có Hán văn" trong cùng 1 response bị LỆCH schema:
  một xét 1 cột, một xét 13 trường — JS (`psRenderRows`) chỉ dùng field hẹp
  (`has_bio_zh`) để quyết nhãn "⏳ Chờ dịch" vs "— Không Hán văn" khi chưa có
  cache/draft, nên sai cho mọi person có Hán văn ở trường khác ngoài `bio`.

  Minh chứng DB cho `A000057` (`people.id='A000057'`):
  - `people.bio` = `NULL` → `has_bio_zh` (cũ) = `False`.
  - `ttl_v2_source_records` (kind='DILA_XML', id=55) chứa TEI person block:
    ```xml
    <ns0:note type="extensive">生平不詳。萬曆三十六年（1608）辭雪浪師于蘇之
    望亭，學之于長安。崇禎八年（1635），於雲棲寺，讐校《禪林寶訓音義》一卷。
    （《禪林寶訓音義》卷首）</ns0:note>
    <ns0:listBibl><ns0:bibl>( CBETA X64n1262_p0435b09 ) 禪林寶訓音義</ns0:bibl></ns0:listBibl>
    <ns0:note type="worksInTripitaka">禪林寶訓音義(X1262)</ns0:note>
    <ns0:note type="worksBy">較《禪林寶訓音義》一卷（《卍續藏》X64）</ns0:note>
    ```
    → có `bio_extensive` + `listbibl` (CBETA) + `works_tripitaka` + `works_by`
    — Hán văn thật, chưa dịch. `has_bio_zh` (cũ) báo `False` là SAI.

  Quy mô bug (đo toàn bộ DB, không chỉ A000057): trong 493 person có
  `people.bio` NULL/rỗng, **492/493 (99.8%)** vẫn có ít nhất 1 trường Hán văn
  khác trong DILA XML extra → `has_bio_zh` (cũ) sai cho gần như toàn bộ nhóm
  này, không phải lỗi riêng lẻ của A000057.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Data | `people.bio` NULL cho A000057 | Không đổi (không sửa data, chỉ sửa cách tính field) |
| API response `GET /daoanh/api/dila/persons` | `has_bio_zh: false` cho A000057 (và 492/493 person cùng nhóm) | `has_bio_zh: true` cho A000057 (tính từ `bio` + extra DILA: `bio_extensive/listbibl/works_tripitaka/works_by/...`) |
| UI `translation_progress.html` | Badge "— Không Hán văn", nút "Không thể dịch" (disabled) | Badge "⏳ Chờ dịch", nút "Dịch ngay" (enabled) |
| UI `dila_person_index.html` | Badge "— Không có Hán văn" | Badge Hán văn đúng (badge khác, theo nhánh có Hán) |

## 4. Files changed

- `daoanh/app.py`
  - Dòng ~9769-9778 (trong `api_dila_persons_search`): thêm 1 dòng đè lại
    `it['has_bio_zh']` bằng `_t148_dila_has_han_source(src_i)` ngay sau khi
    `src_i`/`missing_i`/`dila_card_done` đã được tính (dùng lại CHÍNH `src_i`
    đó — không query thêm, không N+1).
  - Dòng ~22405 (sau `_t148_dila_missing_fields`): thêm hàm mới
    `_t148_dila_has_han_source(source_data)` — tái dùng
    `_t148_dila_missing_fields(source_data, {})` (vi_dict rỗng) để tránh nhân
    đôi logic "has_src" (field nào có Hán nguồn sẽ luôn bị báo "thiếu" khi so
    với bản dịch rỗng → `len(...) > 0` ⇔ "có ít nhất 1 trường Hán văn").
  - KHÔNG đổi SQL (`has_bio_zh` cột SQL ở dòng 9710 vẫn giữ, chỉ không dùng
    trực tiếp nữa — bị field Python đè lại ngay sau).
  - KHÔNG đổi raw DILA XML / `people.bio` / schema DB.

## 5. Migration / import / dry-run / rollback

- Không chạm DB, không migration. Chỉ sửa logic tính 1 field trong response API
  (Python, không SQL schema change) → không cần dry-run/backup DB.
- Backup code trước khi sửa: `docs/sessions/2026-11-15/app.py.before-bug-nozh-status-fix.bak`
  (trong worktree `wt/t50-nozh-status-fix`).
- Revert: `git diff`/`git checkout` trên nhánh `wt/t50-nozh-status-fix` (chưa
  merge vào main nên revert = bỏ worktree, không ảnh hưởng cây chính).

## 6. Test cases & kết quả

Test chạy bằng cách tái tạo CHÍNH XÁC logic parse TEI XML + `_DILA_FIELD_LABELS`
từ `app.py` (đọc trực tiếp DB, read-only, không qua server) — do sandbox chặn
ghi/chạy script tùy ý trong cây chính nên không khởi được Flask server đầy đủ
trong phiên này; đã `python -m py_compile app.py` xác nhận code sửa không lỗi
cú pháp.

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu | `A000057` — `people.bio=NULL`, DILA XML có `bio_extensive`+`listbibl`+`works_tripitaka`+`works_by` | `has_bio_zh=true` (CÓ Hán văn, chưa dịch) | `has_bio_zh` cũ=`False` → mới=`True` | ✅ |
| Fallback — true negative (có record DILA_XML nhưng KHÔNG có trường Hán văn nào trong 13 trường, chỉ có `sex`/`note type=monk`) | `A022714` — raw: `<persName>旁吉肯特</persName><sex value="1"/><note type="monk">否</note>` | `has_bio_zh=false` (đúng "Không Hán văn") | `has_bio_zh` mới = `False` | ✅ |
| Quy mô toàn DB | 493 person `people.bio` NULL/rỗng | Đếm lại theo field mới | 492/493 có Hán văn ở extra (mới=True, đúng); 1/493 (`A022714`) không có field nào (mới=False, đúng); 0/493 hoàn toàn không có record DILA_XML | ✅ |
| `py_compile` | `app.py` sau khi sửa | Không lỗi cú pháp | `COMPILE_OK` | ✅ |

## 7. Limitation / data gap còn lại

- **Chưa verify qua UI thật (browser) / network log** — theo quy tắc
  `feedback_bug_browser_verify`/`feedback_bug_verify_protocol` trong memory,
  việc xác nhận bằng click thật + screenshot before/after + network log cần
  chạy server (`app.py`) thật và mở trình duyệt. Prompt gốc của task này chỉ
  yêu cầu "đọc dữ liệu" và nói rõ KHÔNG gọi thêm agent tốn quota — nên phần
  chạy server + browser verify CHƯA làm trong lượt này. Cần Admin xác nhận có
  muốn chạy `daoanh-qa` hoặc mở server thật để chốt DONE theo quy trình chuẩn
  của harness (`docs/process/HARNESS_WORKFLOW.md`).
- **`GET /daoanh/api/dila/persons/stats`** (tile tổng "Không có Hán văn" /
  "Chờ dịch" ở đầu trang) vẫn dùng `COUNT(*) WHERE bio IS NOT NULL` — CÙNG bug
  gốc, nhưng ở mức tổng (không phải từng dòng). Code đã tự ghi chú lý do cũ
  (dòng ~9861-9868 `app.py`): quét 13 trường cho ~49.490 person trong 1
  request stats sẽ tốn CPU/RAM không cần thiết. KHÔNG sửa trong lượt này vì
  (1) nằm ngoài phạm vi bug Admin báo (cột TRẠNG THÁI + nút lọc theo dòng, đã
  dùng `/daoanh/api/dila/persons` chứ không phải `/stats`), (2) sửa đúng cần
  thiết kế lại cách đếm (cache toàn bộ `_T148_DILA_EXTRA` rồi lặp 1 lần, mất
  ~49s theo đo thực tế ở bước test) — nên để Admin quyết có cần làm task riêng.
- Thay đổi chỉ nằm trong worktree `wt/t50-nozh-status-fix`, **chưa commit,
  chưa merge vào main** — chờ lệnh Admin.

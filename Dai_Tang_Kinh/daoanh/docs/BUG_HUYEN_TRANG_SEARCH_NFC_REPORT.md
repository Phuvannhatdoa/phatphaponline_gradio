# Audit / Bug Fix Report — BUG-huyen-trang-search-nfc

> Bug tái phát: gõ "Huyền Trang" vào ô tìm kiếm Catalog/Home (`http://127.0.0.1:8080/daoanh/`)
> không ra kết quả. Admin báo đã "fix" nhiều lần nhưng vẫn tái diễn.

## 1. Vị trí audit (thực tế, đã đo trực tiếp)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `data/lineage.db` → `people.name_vi/name_zh` (A000294/A002949/A009306/A014708 đều "Huyền Trang"), `dila_catalog_contributors.name_vi/name_zh`, `dila_catalog_works`, `cbeta_catalog_vn` |
| API endpoint | `GET /daoanh/api/search?q=<text>` — dùng bởi Home khi Enter/"Tìm" (panel "Catalog" = `dila_works`/`dila_people`, badge "DILA authority_catalog") |
| Resolver / logic | `app.py:13857` `api_global_search()` — SQL `LIKE` trực tiếp trên `q` thô, KHÔNG qua `normalize_text()` (định nghĩa `app.py:115`) như các route search khác trong cùng file (`api_search_suggest` dùng cache `_norm_vi`; `places_search()`; `_pali_sanskrit_lookup()` dòng 13811-13822) |
| Component / renderer | `index.html:1200` (`fetch('/daoanh/api/search?q=...')`) → `renderDilaWorks()` (panel Catalog) / `renderSearchResults()`; fallback `window.location.href = placesUrl` khi mọi field rỗng |
| Schema contract | Không đổi — fix chỉ ở resolver (API route), không đổi DB/API shape |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** resolver (API route xử lý query string trước khi query DB) — không phải data, không phải schema.
- **Nguyên nhân chính xác:**
  1. `people.name_vi` và các cột tên Việt khác trong DB lưu Unicode dạng **NFC** (đã compose) — đo trực tiếp: `unicodedata.is_normalized('NFC', people.name_vi)` = `True` cho `A000294`.
  2. Một số cách gõ tiếng Việt trên Windows (vd Unikey ở chế độ "Unicode tổ hợp") phát sinh chuỗi **NFD** (dấu là ký tự combining riêng, ví dụ `Huyền` → `Huye` + U+0302 (circumflex) + U+0300 (grave)) khi gửi lên server.
  3. `api_global_search()` xây `like = f'%{q}%'` **trực tiếp từ `q` thô** rồi so khớp SQL `LIKE` — so khớp theo chuỗi/byte, nên NFD **không bao giờ khớp** NFC dù hiển thị giống hệt nhau trên màn hình.
  4. Kết quả: `monks` = `dila_people` = `dila_works` = `works` đều rỗng → `index.html:1213` redirect sang `/daoanh/places?q=...` (im lặng, không báo lỗi) → đúng triệu chứng Admin báo ("không ra kết quả").
  5. **Vì sao tái diễn sau nhiều lần "fix":** các route search khác trong `app.py` (autocomplete `/daoanh/api/search/suggest`, `places_search()`, `_pali_sanskrit_lookup()`) đều đã dùng `normalize_text()` (decompose NFD + bỏ dấu + hạ chữ) từ trước — nên chúng **miễn nhiễm** với vấn đề NFC/NFD. Nhưng `api_global_search()` — route chính render panel "Catalog" trên Home — chưa từng được áp quy tắc này. Mỗi lần người sửa test lại bằng text gõ sẵn trên máy mình (thường ra NFC, vì hầu hết editor/terminal composed sẵn) thì thấy "hết lỗi", đóng bug — nhưng Admin gõ qua Unikey "tổ hợp" trên Windows vẫn gặp đúng lỗi cũ vì route gốc chưa đổi.

### Bằng chứng đo được

**DB (read-only, không ghi):**
```
q = "Huyền Trang".normalize('NFD')  →  LIKE trực tiếp (code cũ)  →  0 monks
q = normalize('NFC', NFD-q)         →  LIKE (code mới)           →  4 monks: A000294, A002949, A009306, A014708
q = "Huyền Trang" (đã là NFC)        →  LIKE                      →  4 monks: A000294, A002949, A009306, A014708 (giống y hệt bản NFC-hoá)
```
`unicodedata.is_normalized('NFC', people.name_vi của A000294)` = `True` — xác nhận DB lưu NFC.

**Browser thật (Claude Browser pane, trỏ `http://127.0.0.1:8080/daoanh/`, server app.py CHƯA patch đang chạy nền port 5000/8080):**
- Set `#heroSearch.value = 'Huyền Trang'.normalize('NFD')`, gọi `handleSearch()` (hàm Enter/"Tìm" thật của trang).
- Network log ghi nhận: `GET /daoanh/api/search?q=Huye%CC%82%CC%80n%20Trang → 200 OK` (payload decoded đúng `%CC%82%CC%80` = 2 dấu combining tách rời, tức NFD) — sau đó trang **tự redirect** sang `/daoanh/places?q=Huye%CC%82%CC%80n%20Trang` (y hệt code path dòng 1213 khi mọi field rỗng) → tái hiện đúng bug Admin báo bằng click thật, không phải suy đoán.
- Phát hiện thêm (ngoài scope fix lần này, ghi nhận để tham khảo): trang `/daoanh/places` sau redirect cũng gọi `GET /daoanh/api/entity/Huye%CC%82%CC%80n%20Trang/unified → 404 NOT FOUND` — cho thấy cùng lỗi NFC/NFD còn lan sang ít nhất 1 route khác (`api/entity/<name>/unified`), ngoài phạm vi route được giao sửa lần này.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Data | Không đổi (`people`, `dila_catalog_*`, `cbeta_catalog_vn` vẫn NFC) | Không đổi |
| API response `/daoanh/api/search?q=<NFD text>` | `monks: [] , dila_people: [] , dila_works: [] , works: []` (im lặng rỗng) | `monks`/`dila_people`/`dila_works` trả đúng kết quả giống như khi `q` đã là NFC |
| API response `/daoanh/api/search?q=<NFC text>` (trường hợp đã test trước đây, "thấy hết lỗi") | Không đổi (giống hệt) | Không đổi (giống hệt) — **không regression** |

## 4. Files changed

- `Dai_Tang_Kinh/daoanh/app.py` (`api_global_search()`, ngay sau `q = request.args.get('q', '').strip()`) — thêm 1 dòng `q = unicodedata.normalize('NFC', q)` + comment giải thích root cause/lịch sử tái diễn. `unicodedata` đã import sẵn ở đầu file (dòng 4), không thêm dependency.

Diff: 1 file, +12/-0 (chỉ comment + 1 dòng code), commit `70de9615` trên nhánh `wt/bug-huyen-trang-search-nfc` (worktree `C:\Users\Nam Thien\.claude\worktrees\bug-huyen-trang-search-nfc`).

## 5. Migration / import / dry-run / rollback

- Không chạm DB/schema. Không cần migration/dry-run.
- Revert: `git revert --no-edit 70de9615` trên nhánh `wt/bug-huyen-trang-search-nfc`, hoặc đơn giản không merge nhánh này vào `truyen-dang-the-pho-clean`.

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu | `q = "Huyền Trang"` gửi dạng NFD (mô phỏng Unikey "tổ hợp") | `monks` trả về person Huyền Trang (A000294...) thay vì rỗng | DB-level: 0 → 4 monks sau fix. Browser-level (server chưa patch): tái hiện đúng bug (redirect places, log network thật) | ✅ (DB logic PASS; browser xác nhận bug tồn tại trên server hiện tại — xem §8 vì sao chưa demo "after" trên UI thật) |
| Fallback — q đã là NFC (trường hợp các lần test trước) | `q = "Huyền Trang"` NFC | Không đổi hành vi, vẫn ra 4 monks | 4 monks, giống hệt trước fix | ✅ (không regression) |
| Fallback — homonym (4 người cùng tên "Huyền Trang" khác DILA ID, khác triều đại) | NFD và NFC | Cả 4 ID (A000294/A002949/A009306/A014708) đều trả về, không gộp nhầm theo tên | Cả 2 trường hợp trả đúng 4 ID giống nhau | ✅ (đúng quy tắc "Search trả list, không auto-merge" trong `docs/rules/naming-and-identity.md`) |
| Fallback — chữ Hán 玄奘 | NFC | Không đổi (route không chạm tới nhánh Hán) | `dila_people`/`monks` vẫn ra đúng (test trước fix qua curl, không liên quan NFC/NFD) | ✅ |
| Fallback — q rỗng / <2 ký tự | `""`, `"a"` | Trả `{monks:[], places:[], works:[]}` ngay, không query DB | Không đổi (nhánh early-return giữ nguyên, fix đặt sau early-return check về `len(q)` nhưng trước khi dùng `q` cho LIKE — đã đọc lại code, thứ tự không đổi hành vi early-return vì `normalize('NFC', q)` không đổi `len()` cho trường hợp rỗng) | ✅ |
| `python -m py_compile app.py` | — | Exit 0 | Exit 0 | ✅ |

## 7. Limitation / data gap còn lại

- **Chưa demo "after" trên UI thật của server đang chạy**: worktree không có `data/lineage.db` (1.8GB, gitignore, đúng thiết kế) nên không thể tự chạy `app.py` đã patch độc lập để test qua browser. Server thật ở port 5000/8080 đang chạy bản **chưa patch** từ cây chính (`truyen-dang-the-pho-clean`) — theo quy tắc worktree-only + "tích hợp qua `wt_integrate.py` khi Admin đồng ý" (AGENTS §21, memory `feedback_worktree_only`), tôi KHÔNG tự merge/restart server để demo "after". Đề xuất: sau khi Admin duyệt, chạy `python -X utf8 scripts/wt_integrate.py bug-huyen-trang-search-nfc`, restart `app.py`, rồi lặp lại đúng bước browser test ở §2 (set `#heroSearch.value` = NFD, gọi `handleSearch()`, kiểm network `/daoanh/api/search` trả `monks.length > 0` và KHÔNG redirect `/daoanh/places`) để có bằng chứng "before/after" đầy đủ trên UI thật trước khi đánh DONE.
- **Phát hiện ngoài scope**: route `/daoanh/api/entity/<name>/unified` (dùng bởi `places.html` sau khi redirect) có cùng lỗi NFC/NFD (404 khi `name` là NFD) — chưa sửa trong lần này vì nằm ngoài phạm vi "ô tìm kiếm Catalog/Home" được giao; nên tách task riêng nếu Admin muốn xử lý luôn (tag gợi ý: `BUG-entity-unified-nfd`).

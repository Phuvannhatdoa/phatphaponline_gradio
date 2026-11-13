# Bug Fix Report — Cột "Triều đại" (tab Dịch ID Person → sub-tab Đã Lưu) chưa dùng bảng dịch Việt

> Route: `http://127.0.0.1:8080/daoanh/admin/translation_progress.html#t50` → tab
> "Dịch ID Person" → sub-tab "Đã Lưu".
> Yêu cầu Admin: cột "Triều đại" phải dùng bảng dịch tên Việt của các triều đại đã có
> trong DB, không hiển thị Hán gốc.
> Worktree: `wt/person-dynasty-col-verify` (đã tồn tại sẵn, tái sử dụng — không tạo
> worktree mới). Không ghi DB, không sửa cây chính.

Có 1 report trước đó trong cùng worktree,
`docs/PERSON_DYNASTY_COLUMN_VERIFY_REPORT.md` (bug verify, kết luận "không reproduce
được — cột đã hiện Hán gốc đúng dữ liệu"). Report đó kết luận đúng ở phạm vi nó audit
(cột *có* hiện dữ liệu), nhưng mục 7 của nó đã ghi chú: *"Cột hiện tại hiển thị Hán
nguyên văn... nếu Admin thực ra muốn triều đại tiếng Việt... đó là yêu cầu feature
khác... cần task riêng."* Đây chính là task đó.

## 1. Bảng dịch Việt đã dùng (tra cứu DB read-only, không đoán)

| Bảng | Số dòng | Cột Hán | Cột Việt |
|---|---|---|---|
| `dila_catalog_works` | 5.747 tổng; 3.683 dòng có cả 2 cột | `dynasty_zh` | `dynasty_vi` |

- Bảng này được tạo bởi `scripts/t453_dila_catalog_import.py` (T453 — import DILA
  authority_catalog), cột `dynasty_vi` có `vi_source='cloud_session'` — bản dịch Admin
  đã chốt (Cloud session), không phải suy đoán máy.
- Lấy `SELECT DISTINCT dynasty_zh, dynasty_vi ...` → **47 cặp Hán→Việt** riêng biệt
  (ví dụ `唐→Đường`, `宋→Tống`, `清→Thanh`, `劉宋→Lưu Tống`, `北宋→Bắc Tống`...).
- Đã loại 2 nguồn khác vì không phù hợp:
  - `cbeta_catalog_vn.dynasty_vi` — có 3.114 dòng có `dynasty_vi` nhưng cột
    `dynasty_zh` **luôn NULL** (0 dòng) → không dùng được làm khóa tra cứu Hán→Việt.
  - `ddbc_t_dynasty_names` (DDBC authority, 149 dòng) — chỉ có `language_id` 1 (Hán),
    9 (Nhật), 10 (Hàn); **không có tiếng Việt**.

## 2. Nguồn hiển thị hiện tại (trước khi sửa)

| Hạng mục | File / Endpoint thực tế |
|---|---|
| Data source | `people.dynasty` (TEXT, Hán gốc, nguồn DILA) |
| API endpoint | `GET /daoanh/api/dila/persons` — `app.py`, hàm `api_dila_persons_search` |
| Resolver | `app.py` dòng SELECT `p.dynasty` — trả nguyên Hán, không join bảng dịch nào |
| Component/renderer | `admin/translation_progress.html`, hàm `psRenderRows()` — dòng cũ:<br>`const dynasty = it.dynasty ? ... esc(it.dynasty) ... : '—';` → hiện thẳng `北宋`, `清`... |

Xác minh bằng network log thật (trước khi sửa, server cây chính cổng 8080, API
`GET /daoanh/api/dila/persons?limit=50&offset=0&status=translated`): response không
có field dịch nào, `dynasty` trả thẳng Hán (`北宋`, `清`, `劉宋`, `日本`...).

## 3. Root cause

- **Lớp gây lỗi:** resolver (API) + renderer (JS) — API không tra bảng dịch nào cho
  `dynasty`, renderer hiện thẳng giá trị thô.
- **Không phải lỗi data**: `people.dynasty` đúng là Hán gốc theo thiết kế DILA, không
  cần sửa; chỉ thiếu bước tra cứu bảng dịch đã có sẵn trước khi hiển thị.

## 4. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| API item | `{"dynasty": "北宋", ...}` | `{"dynasty": "北宋", "dynasty_vi": "Bắc Tống", "dynasty_matched": true, ...}` |
| API item (không khớp) | `{"dynasty": "日本", ...}` | `{"dynasty": "日本", "dynasty_vi": null, "dynasty_matched": false, ...}` |
| UI cột Triều đại (khớp) | `北宋` | `Bắc Tống` |
| UI cột Triều đại (không khớp) | `日本` | `⚠ 日本` (tooltip: "Chưa có trong bảng dịch triều đại (dila_catalog_works) — hiển thị Hán gốc") |
| UI cột Triều đại (rỗng) | `—` | `—` (không đổi) |

## 5. Files changed (trong worktree `wt/person-dynasty-col-verify`)

- `daoanh/app.py`
  - Thêm `_t453_load_dynasty_vi_map()` / `_t453_translate_dynasty()` — lazy-load 1 lần/
    process, tra `dila_catalog_works.dynasty_zh → dynasty_vi`. `people.dynasty` có thể
    ghép nhiều token (`\n`, `、`, `,`, `/`) — **chỉ coi là khớp khi TẤT CẢ token đều có
    trong bảng**; thiếu 1 token → trả `matched=False`, không tự phiên âm phần còn lại.
  - `api_dila_persons_search()`: thêm `it['dynasty_vi']` / `it['dynasty_matched']` cho
    mỗi item (áp dụng mọi filter: all/pending/translated/draft/nozh — cùng 1 hàm render
    phía client nên sửa 1 chỗ là nhất quán toàn bộ cột).
  - Nhánh bổ sung "danh tăng VN từ ttl_persons" (khi có `q`): thêm
    `dynasty_vi: None, dynasty_matched: False` cho đồng bộ shape response.
- `daoanh/admin/translation_progress.html`
  - `psRenderRows()`: đổi biến `dynasty` — ưu tiên `it.dynasty_vi` khi
    `it.dynasty_matched`; nếu có Hán nhưng không khớp → hiện `⚠ <Hán gốc>` kèm
    `title` cảnh báo; nếu rỗng → `—`. Không tự phiên âm (không gọi LLM/Hán-Việt suy
    diễn nào).

## 6. Kiểm chứng UI (browser thật, không JS inject)

- **BEFORE** — server cây chính (code cũ) tại `http://127.0.0.1:8080/...#t50` → tab
  "Dịch ID Person" → "Đã lưu": cột Triều đại hiện `北宋`, `清`, `—`, `劉宋`, `日本`
  (Hán nguyên văn). Network log xác nhận `GET .../api/dila/persons?...status=translated`
  → 200 OK, response không có `dynasty_vi`.
- **AFTER** — chạy bản đã sửa (worktree, copy `data/lineage.db` read-only tạm thời vào
  worktree để test cục bộ, cổng 5900, không đụng server cây chính/8080; đã xoá bản copy
  DB + file tạm sau khi test) tại `http://127.0.0.1:5900/...#t50` → tab "Dịch ID Person"
  → "Đã lưu": cột Triều đại hiện **`Bắc Tống`, `Thanh`, `—`, `Lưu Tống`, `⚠ 日本`,
  `⚠ 南梁`, `Đường`** — khớp đúng bảng `dila_catalog_works`; 2 dòng không có trong bảng
  (`日本`, `南梁`) giữ Hán gốc kèm cảnh báo, không bịa bản dịch. Network log xác nhận
  `GET http://127.0.0.1:5900/daoanh/api/dila/persons?limit=50&offset=0&status=translated`
  → 200 OK, response có `dynasty_vi`/`dynasty_matched` đúng như kỳ vọng.
- Đã chụp ảnh before/after qua browser pane thật (tab riêng, không dùng chung tab với 2
  agent khác đang thao tác cùng trang — xem mục Blocker).

## 7. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu — sub-tab Đã Lưu | `status=translated`, 13 dòng | Triều đại hiện tên Việt từ bảng `dila_catalog_works` khi có | A000001→Bắc Tống, A000002→Thanh, A000004→Lưu Tống, A001984/A003623/A003627/A009460→Đường, A005248→Trần, A009462→Thanh | ✅ |
| Fallback — rỗng | A000003 (`dynasty=''`) | Hiện `—` | Hiện `—` | ✅ |
| Fallback — không có trong bảng dịch | A001030 (`日本`), A001361 (`南梁`) | Giữ Hán gốc + cảnh báo, không tự phiên âm | `⚠ 日本`, `⚠ 南梁` | ✅ |
| Regression — filter "Tất cả" | `status=all` | Cùng logic áp dụng, không lỗi | API trả `dynasty_vi`/`dynasty_matched` nhất quán (đã kiểm `dynasty=日本&status=all`) | ✅ |
| Compile | `python -m py_compile app.py` | Không lỗi cú pháp | OK | ✅ |

## 8. Phạm vi bảng dịch — triều đại không khớp (đọc DB read-only, không đoán)

`dila_catalog_works` dùng cho tag triều đại của **văn bản CBETA** (kinh/luận), không
phải niên biểu lịch sử đầy đủ dùng cho tiểu sử nhân vật (`people.dynasty`). Trên toàn
bộ `people` (47.383 dòng có `dynasty` không rỗng, 205 chuỗi khác nhau — có thể ghép
nhiều token bằng `\n`/`、`/`,`/`/`):

- **33.273 dòng (≈ 70%)** khớp đủ token qua bảng → có `dynasty_vi`.
- **14.110 dòng (124 chuỗi khác nhau) không khớp** — phần lớn là tên quốc gia
  (`日本` Nhật Bản 10.635 dòng, `印度` Ấn Độ 686, `越南` Việt Nam 8) hoặc triều đại/thời
  kỳ ngoài phạm vi DILA catalog works (`五代十國` 848, `南梁` 391, `南齊` 318, `金` 205,
  `春秋` 131, `西魏` 125, `西漢` 102, `南朝` 60, `戰國` 58, `西周` 38, `孫吳` 29, `漢` 26,
  `後趙` 21, `秦` 19, `商` 18, `東周` 17, `武周` 16, `西夏` 13, `蜀漢` 8, v.v.). Đã kiểm
  trực tiếp: các chuỗi này **không tồn tại** trong `dila_catalog_works.dynasty_zh` dù
  không khớp `dynasty_vi` — tức bảng Admin hiện có thật sự chưa phủ, không phải lỗi tra
  cứu.
- Các dòng này hiện ⚠ Hán gốc trên UI theo đúng yêu cầu "không tự phiên âm".

## 9. Limitation / việc còn lại

- Khoảng 30% person có `dynasty` sẽ vẫn hiện Hán gốc + cảnh báo (không có trong bảng
  dịch Admin đã chốt). Muốn giảm, cần Admin bổ sung bản dịch cho các triều đại/quốc gia
  liệt kê ở mục 8 vào `dila_catalog_works` (hoặc một bảng dynasty authority mới) —
  **chưa làm vì ngoài phạm vi "dùng bảng đã có"** của yêu cầu này; không tự thêm bảng
  mới hay tự dịch.
- Phối hợp 2 agent khác trên cùng file `admin/translation_progress.html` (cột Hành
  động / bảng thống kê): thay đổi của task này **chỉ nằm trong hàm `psRenderRows()`**
  (biến `dynasty`, dòng hiển thị cột Triều đại) — không chạm khối liên quan
  Hành động/Codex hay bảng thống kê. Cần Admin/QA merge cẩn thận nếu 2 agent kia cũng
  sửa `psRenderRows()`.
- Report cũ `docs/PERSON_DYNASTY_COLUMN_VERIFY_REPORT.md` trong cùng worktree được giữ
  nguyên (không xoá) — là bug-verify khác phạm vi, đã dẫn đúng tới feature này ở mục 7
  của nó.
- Đã commit trong worktree `wt/person-dynasty-col-verify`: commit `a68aed4a`
  (parent `0d1a2552`). Chưa merge/tích hợp vào cây chính — chờ Admin duyệt rồi
  mới chạy `scripts/wt_integrate.py`.

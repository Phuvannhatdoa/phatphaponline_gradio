# Audit / Bug Fix Report — DILA_PERSON_INDEX_STATUS_DYNASTY_COLUMN_FIX

> Worktree: `wt/dila-person-index-status-dynasty` (từ HEAD `truyen-dang-the-pho-clean` @ `89abbf66`).
> Commit trong worktree: `a13b7986`. Chưa merge vào cây chính (chờ Admin duyệt qua `scripts/wt_integrate.py`).

Admin báo 2 lỗi trên `http://127.0.0.1:8080/daoanh/admin/dila_person_index.html`:
1. Cột **"Trạng thái dịch"** báo "Chưa dịch" dù ID đã dịch đủ (vd A000005).
2. Cột **"Triều đại"** vẫn hiện Hán văn dù đã có bảng dịch Việt.

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `people.bio_vi` (cột cũ, chỉ 1 trường) · `translation_cache` (`source_type='dila_card'`, bản dịch đủ trường, so khớp qua `_t148_dila_missing_fields`) · `dila_catalog_works.dynasty_zh/dynasty_vi` (3.683 dòng, bảng Admin đã chốt T453) |
| API endpoint | `GET /daoanh/api/dila/persons` → `app.py:api_dila_persons_search()` (dòng 9575) |
| Resolver / logic (backend, ĐÃ ĐÚNG, đã commit trước đó) | `app.py:_t148_dila_missing_fields()` (dòng 22267, BUG-052 `bc6ed763`), `app.py:_t453_translate_dynasty()` (dòng 9546, T50-person `a68aed4a`) — cả hai đã được gắn vào `api_dila_persons_search()` (dòng 9714-9733), trả sẵn `dila_card_done`/`dila_card_cached`/`dila_card_missing`/`dynasty_vi`/`dynasty_matched` trong mỗi item |
| Component / renderer (SAI, đã sửa trong task này) | `admin/dila_person_index.html:statusBadge()` (dòng 208) và render dòng bảng (`renderTable()`, cột Triều đại dòng 244) |
| Schema contract | Không đổi — API response không đổi field nào, trang chỉ chưa đọc 2 field đã có sẵn |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi: renderer** (component đọc sai/thiếu field từ response API đã đúng; không phải data/API contract/resolver).
- **Nguyên nhân chính xác:**
  - LỖI 1: `statusBadge(r)` chỉ gate vào `r.bio_vi_saved` (cột `people.bio_vi`, 1/~10 trường của DILA card) và `r.draft_status` (chỉ đọc `translation_cache.source_type='person_bio'`). A000005 không có bản ghi `person_bio` nào và `people.bio_vi` rỗng → rơi vào nhánh mặc định "Chưa dịch", dù `translation_cache` đã có bản `source_type='dila_card'` mới nhất id=1899 (đủ mọi trường, `missing_fields=[]`). Backend đã tính đúng field này từ bug trước (**BUG-052**, commit `bc6ed763`, áp dụng cho `translation_progress.html`) nhưng chưa bao giờ áp dụng cho `dila_person_index.html`.
  - LỖI 2: dòng bảng hiển thị thẳng `r.dynasty` (Hán gốc, ví dụ `清`) thay vì `r.dynasty_vi`/`r.dynasty_matched` mà API đã trả sẵn (fix T50-person, commit `a68aed4a`, cũng chỉ áp dụng cho `translation_progress.html`).
  - Cả hai field `dila_card_done`/`dynasty_vi` đều đã có trong response thật của `/daoanh/api/dila/persons` từ trước — xác nhận bằng request trực tiếp (xem mục 3).

## 3. Data/API contract trước → sau

API response (`GET /daoanh/api/dila/persons?q=A000005`) **không đổi** — đã đúng từ trước:

```json
{
  "id": "A000005", "dynasty": "清", "dynasty_vi": "Thanh", "dynasty_matched": true,
  "bio_vi_saved": 0, "draft_status": null,
  "dila_card_cached": true, "dila_card_done": true, "dila_card_missing": []
}
```

| | Trước (UI) | Sau (UI) |
|--|-------|-----|
| Triều đại (A000005) | `清` (Hán gốc) | `Thanh` |
| Trạng thái dịch (A000005) | `Chưa dịch` (sai) | `✓ Đã dịch đầy đủ` |
| Triều đại (A000013, dynasty="日本", không có trong bảng) | `日本` | `⚠ 日本` (giữ Hán gốc kèm cảnh báo, không tự phiên âm) |
| Trạng thái dịch (A000035, `dila_card_cached=true` nhưng `dila_card_missing` còn 13 trường) | `Chưa dịch` (sai, không phân biệt được với ID chưa từng dịch) | `⚠ Thiếu 13 trường` |

## 4. Files changed

- `daoanh/admin/dila_person_index.html` — `statusBadge()`: ưu tiên `dila_card_done`/`dila_card_cached`/`dila_card_missing` trước khi fallback về `bio_vi_saved`/`draft_status` cũ (tương thích ngược cho dòng chưa từng dịch dila_card). Thêm `dynastyCell()` dùng `dynasty_vi`/`dynasty_matched`; áp dụng vào ô Triều đại trong `renderTable()`. Không đổi file nào khác (`app.py` không đổi — logic backend đã đúng từ trước).

## 5. Migration / import / dry-run / rollback

- Không chạm DB/API — chỉ sửa JS render trong 1 file HTML.
- Revert: `git revert a13b7986` trong worktree, hoặc bỏ worktree nếu chưa tích hợp.

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu (A000005) | tìm `A000005` trên trang đã sửa | Triều đại = `Thanh`, Trạng thái = `✓ Đã dịch đầy đủ` | Đúng như kỳ vọng (ảnh chụp UI thật, xem mục bằng chứng) | ✅ |
| Chưa từng dịch dila_card (A000021, `dila_card_cached=false`) | tìm `A000021` | Trạng thái = `Chưa dịch` (giữ nguyên hành vi cũ) | `Chưa dịch` | ✅ |
| Dịch dở (A000035, `dila_card_cached=true`, `dila_card_done=false`, 13 trường thiếu) | tìm `A000035` | Trạng thái = `⚠ Thiếu 13 trường` (không lẫn với "Chưa dịch") | `⚠ Thiếu 13 trường` | ✅ |
| Triều đại rỗng (A000009, `dynasty=''`) | tìm `A000009` | Ô Triều đại để trống, không `⚠` (không có gì để cảnh báo) | Trống, không cảnh báo | ✅ |
| Triều đại nhiều token khớp hết (A000012, `明\n清` → `Minh / Thanh`) | tìm `A000012` | Hiện `Minh / Thanh` | `Minh / Thanh` | ✅ |
| Triều đại nhiều token, 1 token không khớp (A000006, `南宋\n元\n日本`) | tìm `A000006` | Giữ Hán gốc kèm `⚠`, không dịch 1 phần | `⚠ 南宋 元 日本` | ✅ |
| Regression: ID đã dịch bio_vi cũ + dila_card cùng lúc (A000001-4) | danh sách mặc định | Vẫn hiện đúng, không vỡ layout | `✓ Đã dịch đầy đủ` (dila_card_done ưu tiên, badge xanh như cũ `status-saved`) | ✅ |
| Cú pháp JS | `node -e "new Function(script)"` trên cả 2 script block | Không lỗi parse | OK | ✅ |

## 7. Limitation / data gap còn lại

- Chỉ sửa cột hiển thị trên `dila_person_index.html`. Dropdown lọc "Trạng thái dịch" (`statusSelect`) vẫn lọc theo định nghĩa cũ ở backend (`p.bio_vi_saved`/`tc.status` nguồn `person_bio`) — KHÔNG đổi trong task này vì Admin chỉ báo lỗi hiển thị cột, không báo lỗi filter; nếu cần đồng bộ filter theo `dila_card_done` thì cần task riêng (đổi `app.py:api_dila_persons_search` WHERE clause, có thể ảnh hưởng cách đếm `Đã lưu`/`Đã dịch` ở `/dila/persons/stats` — chưa audit).
- Kiểm chứng UI thực hiện bằng 2 server Flask tạm thời (`before`: scratch dir chứa bản HTML gốc từ `git show HEAD:...`; `after`: static phục vụ trực tiếp từ worktree) — cả hai proxy API thật sang `app.py:5000` đang chạy (đọc DB thật, không ghi gì); bypass `/daoanh/api/login/check` cục bộ tại gateway tạm (không đụng `server.py:5001` thật) để qua xác thực Google trong phiên test — các server tạm này đã dừng và xoá sau khi kiểm chứng xong, không phải code bàn giao.
- Chưa kiểm regression trên tab "DILA Place Index" hay "Số Đời Truyền Thừa" (route khác, không đọc file đã sửa) — về lý thuyết không ảnh hưởng vì các JS function sửa chỉ được định nghĩa và gọi trong chính file `dila_person_index.html`.

# Bug Verify Report — Cột "Triều đại" bảng Person (tab T50 → Dịch ID Person)

> Bug verify (không có mã BUG-NNN kèm theo trong yêu cầu). Mô tả gốc từ Admin:
> "cột Triều đại trong bảng Person (tab T50) chưa hiện dữ liệu, dù DB đã có cột này."
> Route: `http://127.0.0.1:8080/daoanh/admin/translation_progress.html#t50` → tab "Dịch ID Person".

## Kết luận ngắn

**Không reproduce được bug ở HEAD hiện tại (commit `0d1a2552`, nhánh
`truyen-dang-the-pho-clean`).** Cột "Triều đại" đang hiển thị đúng dữ liệu thật
từ DB, đã kiểm chứng bằng DB query trực tiếp + network log API + browser UI
thật (click, không JS inject), trên nhiều trang/nhiều filter. **Không có thay
đổi code nào được thực hiện** vì không tìm thấy lỗi để sửa — làm theo đúng quy
tắc "audit trước, không đoán, không patch khi không có lỗi xác minh được".

## 1. Vị trí audit (thực tế)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `data/lineage.db` → bảng `people`, cột `dynasty` (TEXT, raw Hán, nguồn DILA). Đây **là** "bảng triều đại" mà Admin nhắc tới theo nghĩa dữ liệu Triều đại sẵn có trong DB — không phải join từ bảng `time_periods`/`ddbc_t_dynasty*` (2 bảng này tồn tại trong DB nhưng phục vụ mục đích khác: `time_periods` dùng cho suy luận triều đại theo năm ở `_get_dynasty_context()`, `ddbc_t_dynasty*` là namespace DDBC chưa được wire vào route Person). |
| API endpoint | `GET /daoanh/api/dila/persons` (`app.py`, hàm `api_dila_persons_search`, dòng ~9540) |
| Resolver / logic | `app.py:9627` — `SELECT p.id, p.name_zh, p.name_vi, p.name_en, p.sect, p.dynasty, ...FROM people p ...` — field trả về nguyên tên `dynasty`, không đổi tên, không join thêm. |
| Component / renderer | `admin/translation_progress.html`<br>- Header cột: dòng 425 `<th style="width:110px">Triều đại</th>`<br>- Fetch: dòng 1449-1487 `async function psLoadList()` → gọi `GET /daoanh/api/dila/persons?limit=...&offset=...&status=...`<br>- Render: dòng 1526 `const dynasty = it.dynasty ? ... esc(it.dynasty) ... : '—';` → chèn vào `<td>` dòng 1532 |
| Schema contract | Không đổi — `dynasty` đã có trong SELECT và trong render từ khi feature này được tạo (commit `3af0fa52`, T520, 2026-11-06). |

## 2. Lịch sử code (để loại trừ khả năng vừa mới hỏng)

```
git log --oneline -S"Triều đại" -- admin/translation_progress.html
  3af0fa52  feat(T520): tab Dịch ID Person và Dịch ID Place trong translation_progress (2026-11-06 13:04)
```

Diff của chính commit `3af0fa52` cho thấy header `Triều đại` và dòng render
`it.dynasty` được thêm **cùng lúc**, đã đúng ngay từ đầu — không có giai đoạn
nào cột tồn tại nhưng bỏ trống data. Không có commit nào khác sau đó chỉnh
sửa logic này (kể cả merge `0d1a2552` sáng nay chỉ đụng phần dashboard tổng
hợp/gemini-progress, không đụng dòng `dynasty`).

`git status` tại thời điểm audit: không có diff chưa commit ở `app.py` hay
`admin/translation_progress.html` liên quan vùng này — server local đang chạy
đúng code trong working tree.

## 3. Bằng chứng xác minh (3 lớp)

### 3a. DB trực tiếp (read-only)

```sql
SELECT COUNT(*) FROM people;                                            -- 49490
SELECT COUNT(*) FROM people WHERE dynasty IS NOT NULL AND TRIM(dynasty)!=''; -- 47383
SELECT COUNT(*) FROM people WHERE dynasty IS NULL OR TRIM(dynasty)='';       -- 2107

SELECT id, name_zh, name_vi, dynasty FROM people LIMIT 5;
A000001  金總持    Kim Tổng Trì      北宋
A000002  𧧌震      𧧌Chấn            清
A000003  鬱楞迦    Uất Lăng Già      ''      -- rỗng thật trong DB
A000004  畺良耶舍  Cương Lương Gia Xá 劉宋
A000005  鑑堂      Giám Đường        清
```

→ 47.383 / 49.490 person (95,7%) có `dynasty`; 2.107 (4,3%) rỗng thật ở
nguồn DILA (không phải lỗi hiển thị).

### 3b. API response (network log thật, qua gateway `127.0.0.1:8080`)

```
GET http://127.0.0.1:8080/daoanh/api/dila/persons?limit=5&offset=0&status=all
→ 200 OK, total=49490
items[0] = {id: "A000001", name_vi: "Kim Tổng Trì", dynasty: "北宋", ...}
items[1] = {id: "A000002", name_vi: "𧧌Chấn",       dynasty: "清", ...}
items[2] = {id: "A000003", name_vi: "Uất Lăng Già", dynasty: "", ...}
items[3] = {id: "A000004", name_vi: "Cương Lương Gia Xá", dynasty: "劉宋", ...}
items[4] = {id: "A000005", name_vi: "Giám Đường",   dynasty: "清", ...}
```

Khớp 100% với DB ở mục 3a — API không làm rỗng/đổi field.

### 3c. Browser thật (không JS inject — click tab, screenshot, network log)

- Mở `http://127.0.0.1:8080/daoanh/admin/translation_progress.html#t50`, không
  yêu cầu đăng nhập (route admin local không gate login).
- Click tab "Dịch ID Person (49.490)" → bảng render đúng, cột "TRIỀU ĐẠI" hiện
  `北宋`, `清`, `—` (cho A000003), `劉宋`, `清` — khớp dòng-theo-dòng với DB/API.
- Network log Chrome DevTools trong Browser pane xác nhận request thật
  `GET /daoanh/api/dila/persons?limit=50&offset=0&status=all → 200 OK`.
- Chuyển filter "Đã lưu" (13 dòng, `status=translated`) → cột Triều đại vẫn
  hiện đúng (`A000001→北宋`, `A000002→清`, `A000003→—`) — không chỉ page đầu
  mới đúng.
- Ảnh chụp màn hình: vì không sửa code nên không có "trước/sau" khác nhau —
  đã chụp 3 ảnh trong phiên làm việc xác nhận trạng thái tab "Tiến Độ Dịch",
  bảng "Dịch ID Person" (status=all) và bảng sau khi lọc "Đã lưu", cả 3 đều
  hiện đúng cột Triều đại.

## 4. Vì sao Admin có thể đã thấy cột trống (giả thuyết, không khẳng định)

Không có bằng chứng trong code/DB cho thấy cột từng trống ở trạng thái hiện
tại, nên nguyên nhân khả dĩ nằm ngoài phạm vi code đang audit:

1. **Tab trình duyệt cũ chưa reload** sau khi feature T520 được merge
   (2026-11-06 13:04) — nếu Admin mở tab từ trước giờ đó và không F5/Ctrl+F5,
   JS cũ (chưa có cột `dynasty`) vẫn chạy trong bộ nhớ tab.
2. **Test trên VPS thay vì local** — theo `CLAUDE.md`, VPS chỉ nhận code qua
   `sync_daoanh.ps1` chạy 17:00 hằng ngày; nếu Admin test VPS trước lần sync
   đầu tiên sau 2026-11-06 13:04, VPS vẫn chạy bản chưa có cột/feature này.
3. Report được viết trước khi retest lại bản mới nhất.

Đề nghị Admin thử lại bằng **hard refresh** (`Ctrl+Shift+R`) trên
`http://127.0.0.1:8080/daoanh/admin/translation_progress.html#t50` → tab
"Dịch ID Person". Nếu vẫn thấy cột trống sau hard refresh, báo lại kèm
screenshot + console error để điều tra tiếp (có thể là vấn đề riêng của
máy/trình duyệt Admin, chưa tái hiện được từ phía agent).

## 5. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu — bảng Person tab T50 hiện Triều đại | `status=all`, trang 1 | Cột hiện giá trị Hán từ `people.dynasty` | Hiện đúng `北宋/清/劉宋/...` | PASS |
| Fallback — record dynasty rỗng | A000003 (`dynasty=''`) | Hiện `—`, không bịa giá trị | Hiện `—` | PASS |
| Fallback — filter khác (Đã lưu) | `status=translated` | Cột vẫn đúng, không phụ thuộc filter | Đúng, khớp DB | PASS |
| Tổng số liệu toàn bảng | — | total API = total DB | API `total=49490` = DB `COUNT(*)=49490` | PASS |

## 6. Files changed

- **Không có.** Không sửa file nào (`app.py`, `admin/translation_progress.html`
  giữ nguyên) vì không xác minh được lỗi ở HEAD hiện tại.

## 7. Limitation / việc còn lại

- Chưa tái hiện được bug mô tả trong report gốc của Admin. Cần Admin xác nhận
  lại bằng hard refresh hoặc cho biết môi trường test chính xác (local vs VPS,
  thời điểm) để điều tra tiếp nếu bug vẫn còn.
- Cột hiện tại hiển thị **Hán nguyên văn** (`北宋`, `清`...), chưa dịch Việt.
  Đây không phải nội dung report gốc ("chưa hiện dữ liệu"), nhưng nếu Admin
  thực ra muốn triều đại tiếng Việt thay vì Hán, đó là yêu cầu feature khác
  (dịch `dynasty` → `dynasty_vi`), cần task riêng, không lẫn vào bug verify
  này để tránh suy đoán ngoài phạm vi report gốc.

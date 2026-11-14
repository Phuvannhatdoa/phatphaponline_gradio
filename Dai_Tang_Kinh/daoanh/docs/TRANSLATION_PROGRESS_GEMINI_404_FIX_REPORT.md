# Audit / Bug Fix Report — translation-progress-gemini-404

> Route: `GET /daoanh/api/admin/gemini-progress` 404 trên `admin/translation_progress.html`
> (biểu hiện khi admin mở `#t50`). Worktree: `wt/translation-progress-gemini-404`.

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | Không có — không tìm thấy bảng DB nào lưu `gemini_vi`/`approved`/`editor` cho place (grep `app.py` + `scripts/*.py` cho `approved_name_vi`, `gemini_at`: 0 kết quả) |
| API endpoint | `GET /daoanh/api/admin/gemini-progress` và `POST /daoanh/api/admin/gemini-progress/approve` — **không tồn tại** trong `app.py` (grep `gemini-progress`: 0 match trong `app.py`, chỉ có trong `admin/translation_progress.html` và log lỗi) |
| Resolver / logic | Không có backend handler nào xử lý route này — chưa từng được implement |
| Component / renderer | `admin/translation_progress.html` — hàm `load()` (dòng ~615, trước sửa) gọi fetch route trên; được gọi **vô điều kiện** ở dòng 712 ngay khi script chạy (không nằm trong `TAB_REGISTRY` lazy-init — tab `progress` đã đánh dấu `loaded:true` sẵn) |
| Schema contract | Trước: FE kỳ vọng JSON `{ok, summary:{total_places, gemini_done, approved, pending_review, gemini_orphan, last_dila_id, last_created_at, log_tail}, items[], total, pages}`. Sau: FE không gọi route này nữa. |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** API contract (route thiếu ở backend) kết hợp renderer (gọi network vô điều kiện lúc load trang, không gate theo tab).
- **Nguyên nhân chính xác:** Tab đầu tiên của trang (`id="tab-progress"`, tiêu đề "Tiến Độ Dịch — Gemini", mô tả "Gemini phiên âm tên địa danh Hán → Việt") gọi `load()` ngay dòng 712 của script, **không phụ thuộc** tab nào đang active hay hash URL nào được mở. Route `/daoanh/api/admin/gemini-progress` **chưa từng được cài trong `app.py`** — không có `@app.route` tương ứng, cũng không có cột/bảng DB nào khớp các trường UI cần (`gemini_vi`, `gemini_model`, `approved_name_vi`, `editor`...). Dự án đã bỏ luồng dịch bằng Gemini/Groq sau task T167 (cổng dịch chung chuyển sang Codex) — đối chiếu comment "Bug verify 2026-11-07" sẵn có trong file xác nhận route này đã biết là thiếu từ trước nhưng chưa được xử lý tận gốc (chỉ thêm kiểm tra `content-type` để báo lỗi rõ hơn, không ngăn request network/404). Vì `load()` chạy mỗi lần trang mở (kể cả khi điều hướng thẳng tới `#t50`), admin luôn thấy 404 trong console bất kể đang thao tác ở tab nào.
- Bằng chứng tái hiện: mở backup file (trước sửa) qua gateway cô lập cổng 18081 → network log ghi đúng `GET /daoanh/api/admin/gemini-progress?page=1&size=50&filter=all → 404 NOT FOUND`, khớp 100% log thật trong `app_run.err` (06/11–12/11).

## 3. Lựa chọn hướng sửa

**Chọn (a) — gỡ bỏ lời gọi + hiển thị, không tạo route mới.** Lý do:
1. Route và toàn bộ schema dữ liệu nó cần (`gemini_vi`, `approved_name_vi`, `editor`, …) **chưa từng tồn tại trên backend** — không phải trường hợp "mất route do refactor", mà là tính năng front-end được viết trước, backend chưa bao giờ làm, hoặc đã bỏ hẳn cùng lúc dự án rút khỏi luồng Gemini (T167 → cổng dịch chung Codex).
2. Dữ liệu tương đương (dịch/duyệt tên địa danh) đã có ở tab "Dịch ID Place" trong cùng trang (dùng `/daoanh/api/place/<dila_id>/translate` + bảng `translation_cache`, cổng dịch chung) — không mất chức năng cho admin.
3. Tạo route mới đòi hỏi thiết kế lại bảng lưu đề xuất Gemini cho địa danh — không có yêu cầu nghiệp vụ rõ ràng nào đang chờ tính năng này hoạt động lại; làm vậy vượt phạm vi "fix 404", vi phạm nguyên tắc "không tạo route mới khi chưa có lý do rõ ràng".

## 4. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Network call | `GET /daoanh/api/admin/gemini-progress?...` chạy mỗi lần mở trang → luôn 404 | Không còn request nào tới route này (toàn bộ lịch sử network sau sửa không có `gemini-progress`) |
| UI tab "Tiến Độ Dịch" | Tiles/log/table kẹt "Đang tải…" vĩnh viễn + `showErr()` hiện thông báo lỗi dài | Banner tĩnh giải thích tab đã ngừng dùng (route chưa từng tồn tại + luồng Gemini bị thay bằng Codex T167), tiles hiện `—`, bảng hiện 1 dòng hướng dẫn dùng tab "Dịch ID Place" |
| Các tab khác (T50, Dịch Nexus, Catalog, Dịch ID Person, Dịch ID Place) | Không đổi | Không đổi (đã verify network/console không có request mới nào khác bị ảnh hưởng) |

## 5. Files changed

- `daoanh/admin/translation_progress.html` — hàm `load()` (tab `progress`) không còn `fetch()` tới route không tồn tại; thêm banner tĩnh (`.nx-note`) giải thích deprecate; comment ghi lại bằng chứng (grep 0 kết quả, link T167). Không đụng `approve()` (đã bất khả thi vì bảng không còn render nút "Chấp thuận"), không đụng tab khác.
- Backup trước sửa: `daoanh/docs/sessions/2026-11-14/translation_progress.html.bak_before_gemini_progress_404_fix`

## 6. Migration / import / dry-run / rollback

- Không chạm DB/schema — thuần frontend JS/HTML, không cần migration.
- Revert: copy đè `daoanh/docs/sessions/2026-11-14/translation_progress.html.bak_before_gemini_progress_404_fix` → `daoanh/admin/translation_progress.html`.

## 7. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu | Mở `translation_progress.html#t50` qua gateway cô lập (cổng 18080, serve từ worktree, proxy API sang app.py :5000 đang chạy thật) | Không còn `GET .../gemini-progress` nào trong Network, không còn lỗi throw liên quan trong console | Network log sau sửa: 0 request `gemini-progress` qua toàn bộ vòng đời trang (load ban đầu + chuyển tab t50 + chuyển tab Dịch ID Person); console chỉ còn 403 (pre-existing, không liên quan) | ✅ |
| Baseline / regression đối chứng | Cùng URL mở qua gateway cổng 18081 serve bản backup (trước sửa) | Phải tái hiện đúng 404 y hệt log thật | `GET /daoanh/api/admin/gemini-progress?page=1&size=50&filter=all → 404 NOT FOUND` — khớp | ✅ (xác nhận bug tái hiện đúng trước khi coi là đã sửa) |
| Tab khác không regression | Chuyển sang tab "Dịch ID Person" (nút `pagetab-person`, id `person`) sau khi vào `#t50` | Vẫn tải dữ liệu thật (49.490 Total Person, 13 có bio_vi, …), không lỗi JS chặn render | Tiles hiện đúng số liệu thật từ `/daoanh/api/dila/persons/stats`, `/daoanh/api/dila/persons` — không khác gì trước sửa | ✅ |
| Tab "Tiến Độ Dịch" vẫn mở được, không vỡ layout | Click nút "Tiến Độ Dịch" | Hiện banner giải thích, tiles `—`, bảng có dòng hướng dẫn, không còn "Đang tải…" kẹt vĩnh viễn | Screenshot xác nhận đúng như mong đợi | ✅ |

## 8. Limitation / data gap còn lại

- Chưa test qua trình duyệt thật của Admin với `admin_session` hợp lệ (test dùng localStorage trống trong tab ẩn danh của Browser pane) — 2 route `work-verify` và `namevi-map/xcm-stats` trả 403 ở cả before/after như nhau, nên không phải regression của fix này, nhưng Admin nên tự xác nhận lại khi đăng nhập thật.
- Chưa commit/merge — theo đúng ràng buộc task, giữ nguyên trong worktree `wt/translation-progress-gemini-404`, chờ Admin duyệt trước khi tích hợp qua `scripts/wt_integrate.py`.
- `approve()` (dòng ~674) vẫn còn gọi `/daoanh/api/admin/gemini-progress/approve` trong code nhưng **không còn đường nào gọi tới nó** (nút "Chấp thuận" không còn được render) — để nguyên vì không ảnh hưởng hành vi, tránh sửa rộng hơn phạm vi cần thiết; nếu Admin muốn dọn hẳn có thể xoá hàm này trong một lượt sửa riêng.

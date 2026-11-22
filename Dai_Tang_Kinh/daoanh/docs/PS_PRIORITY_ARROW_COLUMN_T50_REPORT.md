# Audit / Bug Fix Report — PS_PRIORITY_ARROW_COLUMN_T50

> Task: thêm cột "Ưu tiên" (▲/▼, sắp xếp được) vào tab "Dịch ID Person" trong
> `translation_progress.html` (#t50), để admin thấy ID nào sẵn sàng bấm
> "Dịch ngay" mà không cần đọc lần lượt từng badge trạng thái.
> Nhánh: `wt/ps-priority-arrow` (worktree riêng, không ghi cây chính).

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `/daoanh/api/dila/persons` — field đã có: `has_bio_zh`, `dila_card_done`, `dila_card_cached`, `dila_card_missing`, `draft_status` (xem `app.py` → `api_dila_persons_search` → `_t148_dila_missing_fields`). Không đọc/sửa DB trực tiếp, không thêm route mới. |
| API endpoint | Không đổi — vẫn `GET /daoanh/api/dila/persons?limit=&offset=&status=` (phân trang server, `PS_LIMIT=50`). |
| Resolver / logic | JS thuần trong `translation_progress.html`: hàm mới `psIsReady(it)`, `psSortedItems(items)`, `psToggleSortPriority()`; tái dùng đúng điều kiện đã có ở `psClientMatch('pending')` (dòng ~1501) và ở nhánh `else if (it.has_bio_zh)` của `psRenderRows` (dòng ~1657, hiện nút "Dịch ngay"). |
| Component / renderer | `daoanh/admin/translation_progress.html` — `psRenderRows` (~dòng 1625-1690), `psLoadList` (~dòng 1566-1623), `<thead>` bảng `#ps-body` (~dòng 483-496). |
| Schema contract | Không đổi — đây là tính toán client-side từ response JSON đã có, không thêm trường mới ở API. |

## 2. Root cause / vì sao cần sửa lớp nào

- Đây không phải bug mà là **yêu cầu tính năng mới**: không có root cause lỗi,
  chỉ cần hiển thị lại dữ liệu đã có theo cách dễ quét hơn.
- **Lớp sửa:** renderer (component JS), hoàn toàn client-side. Không chạm
  data/API/resolver backend vì mọi field cần thiết đã nằm trong response
  `/daoanh/api/dila/persons` hiện có.
- **Lý do không thêm route/sort phía server:** trang hiện phân trang phía
  server 50 dòng/trang và lọc "Chờ dịch"/"Không Hán văn" vốn đã làm phía
  client (ghi chú sẵn trong code, dòng ~1570-1580) vì API chỉ nhận
  `status ∈ {translated, draft, none, all}`. Thêm sort ưu tiên cũng theo đúng
  giới hạn đó để không lệch kiến trúc hiện tại, và vì yêu cầu admin ghi rõ
  "KHÔNG thêm route mới trừ khi cần" — ở đây không cần.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Data | Field `has_bio_zh/dila_card_done/dila_card_cached/draft_status` chỉ dùng để chọn badge + nút hành động, không có cách nhìn tổng quan "dòng nào ưu tiên". | Cùng field, tính thêm `psIsReady(it)` dùng chung cho cả badge/nút VÀ cột Ưu tiên mới — không có trường mới, không gọi thêm API. |
| API response | Không đổi. | Không đổi. |
| UI | Bảng `#ps-body` 7 cột: DILA ID, Tên Hán, Tên Việt, Tông phái, Triều đại, Trạng thái, Hành động. | Thêm cột đầu "Ưu tiên" (▲/▼ + tooltip) → 8 cột. Bấm tiêu đề cột sắp xếp lại (chu kỳ: thứ tự API → ▲ trước → ▼ trước → về thứ tự API), chỉ trong phạm vi trang đang xem. |

## 4. Files changed

- `daoanh/admin/translation_progress.html` — duy nhất file sửa, bằng `Edit` theo anchor (không Write toàn file):
  - `<thead>` bảng `#ps-body`: thêm `<th id="ps-th-priority">` đầu tiên, có `onclick="psToggleSortPriority()"` + `title` giải thích tiêu chí và giới hạn T166.
  - `colspan="7"` → `colspan="8"` ở 6 chỗ thuộc riêng bảng `#ps-body` (loading ban đầu, "Đang tải…", "Đang quét trang…", lỗi, 2 trạng thái rỗng trong `psRenderRows`). Các `colspan="7"` của bảng khác (`#pl-body`, tab tìm kiếm Kinh) **không đụng tới**.
  - Thêm `psIsReady(it)`, `_psSortDir`, `_psCurrentItems`, `_psCurrentHiddenCount`, `psSortedItems()`, `psToggleSortPriority()` ngay dưới `psClientMatch`.
  - `psLoadList`: sau khi tính `items`/`hiddenDoneCount`, lưu vào `_psCurrentItems`/`_psCurrentHiddenCount` rồi gọi `psRenderRows(psSortedItems(items), hiddenDoneCount)` thay vì `psRenderRows(items, hiddenDoneCount)`.
  - `psRenderRows`: thêm `<td>` đầu tiên cho mỗi dòng (▲/▼ + tooltip, dùng `psIsReady(it)`).

## 5. Migration / import / dry-run / rollback

- Không chạm DB, không migration. Thay đổi thuần HTML/JS tĩnh.
- Revert: `git revert 98227873` trên nhánh `wt/ps-priority-arrow`, hoặc bỏ merge khi tích hợp qua `wt_integrate.py`.

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Syntax JS | Parse toàn bộ `<script>` trong file bằng `new Function(...)` (Node) | Không lỗi cú pháp | "ALL SCRIPT BLOCKS PARSE OK" | ✅ |
| Diff phạm vi | `git diff --stat` sau khi sửa | Chỉ 1 file, không đổi gì ngoài `translation_progress.html` | `1 file changed, 59 insertions(+), 7 deletions(-)` — đúng 1 file | ✅ |
| Tiêu chí ▲ khớp nút "Dịch ngay" | Đọc lại `psIsReady()` vs điều kiện nhánh `else if (it.has_bio_zh)` trong `psRenderRows` và `psClientMatch('pending')` | Cùng 1 biểu thức boolean | `has_bio_zh && !dila_card_done && !dila_card_cached && !draft_status` — khớp cả 2 nơi | ✅ |
| colspan không lệch | `grep colspan="[78]"` quanh `ps-body` | Mọi state (loading/scan/error/empty) của `#ps-body` = 8, các bảng khác (`#pl-body`, tab Kinh) vẫn = 7 | Đúng | ✅ |
| **Click thật trên trang** (yêu cầu bắt buộc) | Mở `http://127.0.0.1:8081/daoanh/admin/translation_progress.html` (gateway tạm trỏ vào mã của worktree, cổng 8081, KHÔNG đụng cổng 8080 đang chạy cây chính) qua Browser pane | Vào được tab Person, thấy cột Ưu tiên, bấm tiêu đề để đổi ▲/▼ | **Trang tự redirect sang `/daoanh/login.html?reason=expired`** (phiên hết hạn/không có session token trong profile trình duyệt tự động) — ảnh chụp + network log đã lưu, xem mục 7 | ❌ BLOCKED (không phải do code mới — xem mục 7) |

## 7. Limitation / blocker còn lại

- **BLOCKER xác minh UI bằng click thật:** Browser pane tự động (origin
  `127.0.0.1:8081`, dùng để serve mã của worktree mà không đụng cổng 8080
  thật) không có session đăng nhập — `window.location` bị JS của trang tự
  chuyển sang `http://127.0.0.1:8081/daoanh/login.html?reason=expired` ngay
  khi tải trang (network log: `GET .../translation_progress.html → 200 OK`,
  sau đó tab hiện `login.html?reason=expired`). Theo đúng yêu cầu, **tôi
  dừng lại ở đây, không tự đăng nhập**. Cần Admin/điều phối đăng nhập Google
  trong Browser pane (tab đang mở, server tạm ở cổng **8081** — phục vụ
  static trực tiếp từ `C:\Users\Nam Thien\.claude\worktrees\ps-priority-arrow\Dai_Tang_Kinh\daoanh`,
  proxy API sang `127.0.0.1:5000`/`5001` đang chạy sẵn — không khởi động
  server mới, không ghi gì vào cây chính) để tôi tiếp tục chụp ảnh
  before/after + network log cho đúng cột Ưu tiên hiển thị dữ liệu thật.
  Server tạm này có thể dừng theo yêu cầu bất cứ lúc nào (script tạm nằm
  ngoài project, trong scratchpad của phiên).
- **Giới hạn đã ghi rõ trong tooltip cột + báo cáo (theo yêu cầu):**
  1. Cổng danh tính T166 (422 `identity_failed`) chỉ kiểm được **SAU khi
     dịch xong** — ▲ "Sẵn sàng" chỉ có nghĩa "đúng điều kiện hiện nút Dịch
     ngay theo field đã có", **không đảm bảo dịch sẽ thành công**.
  2. Danh sách phân trang phía server (`PS_LIMIT=50`/trang) — sắp xếp bằng
     cột Ưu tiên **chỉ áp dụng trong trang đang xem**, không sắp xếp toàn bộ
     ~49k person. Không có thay đổi route/tham số server nào cho việc này
     (đúng yêu cầu "không thêm route mới trừ khi cần" — ở đây không cần).
- Do blocker đăng nhập, **chưa có** ảnh chụp before/after với dữ liệu thật
  từ API (chỉ có ảnh chụp màn hình login-wall làm bằng chứng blocker). Khi
  Admin đăng nhập xong trong tab đang mở, tôi sẽ tiếp tục: chụp ảnh cột Ưu
  tiên hiển thị đúng, bấm tiêu đề đổi ▲/▼/về mặc định, đọc network log xác
  nhận KHÔNG có request nào tới `/dila_translate` trong lúc kiểm (tức không
  vô tình dịch thật ID nào).

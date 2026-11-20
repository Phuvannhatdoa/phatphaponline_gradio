# Session 2026-11-20 — BUG-056: Panel "Pháp hệ" gộp nhiều đời chung 1 dòng, thiếu số đời

**Worktree:** `wt/bugs` (`C:\Users\Nam Thien\.claude\worktrees\bugs\Dai_Tang_Kinh\daoanh`)
**Trạng thái:** 🔍 ĐÃ SỬA (code) — CHƯA `git add/commit`, CHƯA tích hợp, CHƯA Admin xác nhận DONE.
**Case:** `https://phatphaponline.org/daoanh/places.html?mode=lineage&focus=A020304&lm=tree` (黃龍 Hoàng Long)

## 1. Yêu cầu Admin

Panel "Pháp hệ" (chuỗi tổ sư Huệ Năng → tâm, `#lineage-quicklist`): nhiều tên của các đời
khác nhau nằm chung một dòng (ví dụ "Đức Sơn Tuyên Giám" và "Toàn Khoát" chung 1 dòng;
"Huyền Tuyền"/"Hối Cơ" cũng vậy). Yêu cầu: mỗi đời = 1 dòng riêng, có số đời trước tên,
ví dụ "Đời thứ 43 - Hoàng Long", "Đời thứ 35 - Thạch Đầu Hy Thiên".

## 2. Reproduce (BEFORE) — browser thật, không JS inject

Mở `http://127.0.0.1:8081/daoanh/places.html?mode=lineage&focus=A020304&lm=tree` (server cây
chính do Admin chạy, đọc branch `truyen-dang-the-pho-clean`, chỉ đọc — không ghi).

Screenshot xác nhận: panel trái hiện các dòng, trong đó "Đức Sơn Tuyên Giám" và
"Toàn Khoát" cùng 1 hàng ngang; "Huyền Tuyền" và "Hối Cơ" cũng cùng 1 hàng.

DOM thật (`document.getElementById('lineage-quicklist').outerHTML`, đọc qua
`javascript_tool`, không phải inject để "chứng minh xong việc" — chỉ đọc để xác nhận
cấu trúc HTML gây lỗi):

```
<div id="lineage-quicklist" style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:10px">
  <div style="display:flex;align-items:center;gap:5px;margin-bottom:2px">
    <span>·</span><button ...>Đức Sơn Tuyên Giám</button>
  </div>
  <div style="margin-left:15px;...">↓</div>
  <div style="display:flex;align-items:center;gap:5px;margin-bottom:2px">
    <span>·</span><button ...>Toàn Khoát</button>
  </div>
  ...
</div>
```

Container cha là `display:flex;flex-wrap:wrap` — mỗi "đời" là 1 `<div>` con không có
`width:100%`/`flex-basis:100%`, nên flex-wrap đóng gói nhiều div ngắn chung 1 hàng ngang
thay vì ép mỗi item xuống dòng riêng (flex-wrap chỉ xuống dòng khi KHÔNG CÒN CHỖ NGANG).

## 3. Trace root cause

1. **Layout gộp dòng** — `places.html` dòng 636:
   `<div id="lineage-quicklist" style="display:flex;flex-wrap:wrap;gap:4px;...">`.
   `_renderLineageAncestorChain()` (dòng ~6611-6661, hàm render chuỗi tổ sư có thứ tự xác
   nhận, path = root→...→center từ API `/ancestor-path`) dựng mỗi đời thành 1 `<div>` row
   rồi `ql.appendChild(row)` trực tiếp — không set width cho row.
2. **Thiếu số đời** — `_renderLineageAncestorChain()` chỉ gọi `_qlNodeLabel(n)` lấy tên,
   không gắn số đời. Dữ liệu số đời từng người **đã có sẵn** (không cần sửa backend):
   API `/daoanh/api/admin/ttl_v2/generation/calculate/<id>` (gọi bởi
   `admin/places-generation-v2.js::load()` cho khối "Truyền Thừa X · Đời thứ N" phía trên)
   trả `report.results[i].provenance.witnesses[String(number)].person_ids` — mảng id theo
   đúng thứ tự anchor→...→center, mỗi bước **+1 đời** (xác nhận bằng
   `src_python/generation_engine_v2.py::compute()` dòng 558-568: witness dựng bằng cách đi
   ngược con trỏ `previous`, mỗi bước `nums.add(n+1)`).

   Xác nhận bằng fetch thật trong browser (`/generation/calculate/A020304`):
   `results[0].label = "Thiền Tông · Ca Diếp 1"`, `number=43`,
   `provenance.witnesses["43"].person_ids` = 16 phần tử
   `[A001361, A003881, A001601, A003654, A000237, A001719(Huệ Năng), A003666, A010291,
   A010299, A010427, A003868, A008167, A020172, A009468, A009467, A020304(Hoàng Long)]`.
   `/ancestor-path?root=A001719` trả đúng 11 phần tử cuối (từ Huệ Năng tới Hoàng Long) —
   là đúng dãy con liên tiếp của mảng trên (index 5..15), nên
   `generation(path[j]) = 43 - (10 - j)`, vd j=0 (Huệ Năng) = 33, j=2 (Thạch Đầu Hy Thiên)
   = 35, j=10 (Hoàng Long) = 43 — khớp đúng 2 ví dụ Admin nêu.

## 4. Fix (lớp renderer — không sửa data/API)

### `admin/places-generation-v2.js`
- Tách filter+sort (BUG-053) ra hàm dùng chung `_visibleSortedResults(results)` — để
  `renderInto()` và hàm mới bên dưới luôn chọn **đúng cùng 1 hệ** (tránh lệch số đời giữa
  2 panel).
- Thêm `window._ptdaGetGenerationNumbers(id)` (async): tự fetch riêng
  `/generation/calculate/<id>` (độc lập `load()`/biến `serial` — tránh race BUG-033/BUG-033
  vòng 2 đã từng gặp), lấy `visible[0]`, đọc `witnesses[number].person_ids`, suy generation
  từng id theo vị trí. Trả `null` nếu không tính được — nơi gọi tự xử lý "không có số".

### `places.html`
- `_renderLineageAncestorChain()`: ép `ql.style.flexDirection='column'; flexWrap='nowrap';
  gap='0'` khi render (chỉ cho renderer này). Build xong tên/mũi tên trước (không chặn UI),
  rồi gọi `window._ptdaGetGenerationNumbers(centerId)` (async, token `_qlGenSerial` chống
  stale update khi đổi tâm liên tục qua `centerLineageOn`/click node) để gắn
  `"Đời thứ N - "` trước tên — chỉ gắn khi có trong `info.map`.
- `_renderLineageQuicklistFlat()` (fallback khi `/ancestor-path` không có path): KHÔNG gắn
  số đời (không phải chuỗi có thứ tự xác nhận) + reset lại layout chip ngang gốc
  (`flexDirection='row'; flexWrap='wrap'; gap='4px'`) vì dùng chung container với renderer
  trên.

## 5. Test

- `node --check admin/places-generation-v2.js` → OK.
- Kiểm cú pháp mọi `<script>` trong `places.html` bằng `new Function(code)` cho từng block
  (8 block) → 0 lỗi.
- **AFTER qua browser thật**: dựng gateway riêng từ chính worktree (không sửa file nào
  khác, chỉ override 2 biến module trong bộ nhớ qua `python -c`):
  ```python
  import local_gateway as lg
  lg.GATEWAY_PORT = 8098   # cổng mới, không trùng 5000/5001/5010/8080/8081
  lg.APP_PORT = 5010       # trỏ về ĐÚNG backend Admin dùng cho BEFORE (port 8081→5010)
  lg.app.run(host='127.0.0.1', port=8098, debug=False, threaded=True)
  ```
  `local_gateway.py` phục vụ static file (`places.html`, `admin/*.js`) từ `BASE_DIR` của
  chính nó (= worktree), còn API vẫn proxy sang app.py đang chạy sẵn ở port 5010 (không
  khởi động/dừng server nào của phiên khác) — nên AFTER phản ánh đúng code đã sửa, cùng
  dữ liệu DB với BEFORE.
  - `http://127.0.0.1:8098/daoanh/places.html?mode=lineage&focus=A020304&lm=tree`:
    `#lineage-quicklist` 11 nút `<button>`, mỗi nút 1 dòng, `textContent`:
    ```
    Đời thứ 33 - Huệ Năng
    Đời thứ 34 - Thanh Nguyên Hành Tư
    Đời thứ 35 - Thạch Đầu Hy Thiên
    Đời thứ 36 - Thích Đạo Ngộ
    Đời thứ 37 - Long Đàm Sùng Tín
    Đời thứ 38 - Đức Sơn Tuyên Giám
    Đời thứ 39 - Toàn Khoát
    Đời thứ 40 - Huyền Tuyền
    Đời thứ 41 - Hối Cơ
    Đời thứ 42 - Kế Đạt
    Đời thứ 43 - Hoàng Long
    ```
    Khớp đúng 2 ví dụ Admin nêu; Đức Sơn Tuyên Giám/Toàn Khoát đã tách dòng.
  - Click nút "Kế Đạt" (recenter) → `centerLineageOn()` chạy, URL đổi
    `focus=A009467&chain=A020304`, chuỗi quicklist dựng lại đúng 10 dòng (kết thúc
    "Đời thứ 42 - Kế Đạt", bỏ Hoàng Long vì không còn trên đường root→tâm mới) — không lỗi
    console, xác nhận token `_qlGenSerial` hoạt động đúng (không bị gắn nhầm số đời cũ).
  - `read_console_messages(onlyErrors: true)` → không có lỗi, cả khi vừa load lẫn sau click.
- **Hồi quy A013813** (`http://127.0.0.1:8098/daoanh/places.html?mode=lineage&focus=A013813&lm=tree`):
  - Khối "Truyền Thừa X · Đời thứ N" (`#lineage-gen-v2-body` innerText):
    `"Truyền Thừa Thiền Tông · Đời thứ 50\nTruyền Thừa Tào Động · Đời thứ 13\n..."` — đúng
    như sau khi BUG-055 đóng (2026-11-20), không đổi.
  - Chuỗi quicklist: 19 nút, mỗi nút 1 dòng, từ "Đời thứ 33 - Huệ Năng" đến "Đời thứ 50 -
    Thiên Đồng Như Tịnh"; có 1 nút "Phù Sơn Pháp Viễn" KHÔNG có số đời — người này không
    nằm trong `witnesses` của hệ Thiền Tông ở nhánh này (có nhiều đường/khả năng bị
    `compute()` đánh dấu `conflicting_paths` nên bị loại khỏi witness chain đơn nhất) —
    đúng thiết kế "không có bằng chứng thì không gắn số", không phải lỗi mới phát sinh.
  - `read_console_messages(onlyErrors: true)` → không có lỗi.

## 6. Giới hạn / việc chưa làm

- AFTER chạy qua gateway tự dựng từ worktree (port 8098), KHÔNG phải qua chính port 8081
  (server chỉ-đọc của Admin, không ghi đè được) — cần Admin hoặc agent re-verify qua
  `places.html` thật ngay sau khi tích hợp vào cây chính.
- Chưa kiểm sâu `_renderLineageQuicklistFlat()` (trường hợp `/ancestor-path` không trả
  `found=true`/không có `path`) bằng 1 case thật cụ thể — rủi ro thấp vì logic giữ nguyên,
  chỉ thêm 3 dòng reset style ở đầu hàm.
- Chưa `git add/commit` (đúng ràng buộc task — không tự ý commit).
- Chưa tích hợp vào cây chính, chưa Admin xác nhận DONE.

## 7. Files changed

- `daoanh/admin/places-generation-v2.js` — thêm `_visibleSortedResults()`,
  `window._ptdaGetGenerationNumbers()`; `renderInto()` dùng lại `_visibleSortedResults()`.
- `daoanh/places.html` — `_renderLineageAncestorChain()` (~dòng 6611-6694): ép layout cột +
  gắn số đời async; `_renderLineageQuicklistFlat()` (~dòng 6695-6714): reset layout chip
  ngang.
- Backup trước sửa: `daoanh/docs/sessions/2026-11-20/places.html.before_bug056`,
  `daoanh/docs/sessions/2026-11-20/places-generation-v2.js.before_bug056`.
- Docs: `daoanh/docs/bugs.md` (mục BUG-056 mới), `daoanh/docs/tasktodo.md` (block
  `<!-- BUG-056:START -->`), file session log này.

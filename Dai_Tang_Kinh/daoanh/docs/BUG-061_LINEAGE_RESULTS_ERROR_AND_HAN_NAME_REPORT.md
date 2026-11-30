# Audit / Bug Fix Report — BUG-061: Tab Truyền Thừa / Pháp hệ · 元省 (Nguyên Tỉnh) A000117

> Bug verify: BUG-061: Tab Truyền Thừa, Pháp hệ · 元省 (Nguyên Tỉnh) A000117 — lỗi JS
> "results is not defined" + tên hiển thị Hán-trước-Việt thay vì bản dịch Codex.

Route/case: `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A000117&lm=tree`

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `people` (`id='A000117'`, `name_zh='元省'`, `name_vi='Nguyên Tỉnh'`) · `vn_person_authority` (1 dòng, `dila_id='A000117'`, `ttl_filename='TS-Dai-Tuy-Nguyen-Tinh'`, `status='auto_ttl'`) · `codex_person_name` (1 dòng, `dila_id='A000117'`, `name_vi='Nguyên Tỉnh'`, `model='claude-xml-import@0d2ea40'`, `status='suggested'`) · `person_display_names` = 0 dòng · `people_name_vi_history` = 0 dòng |
| API endpoint | `GET /daoanh/api/monk/A000117/lineage-tree?trees=dila` (node `center`, field `display_name`) · `GET /daoanh/api/monk/A000117/ancestor-path?root=A001719&trees=dila` (quicklist) |
| Resolver / logic | `app.py::api_monk_lineage_tree()` nhánh `view_name=='dila'` (cây CHÍNH, dòng ~7662: gọi thẳng `_t506_dila_only_display_name()`, KHÔNG có `_t530_dila_altname_upgrade()`) |
| Component / renderer | `places.html::_t86NodeLabel()` (~dòng 6229-6242) + `admin/places-generation-v2.js::renderInto()` (~dòng 21-57) |
| Schema contract | `display_name.is_formal_name` (bool) — quyết định `_t86NodeLabel()` dùng `display_name.primary` hay rơi về `_fmtPersonName(name_zh,name_vi)` |

## 2. Root cause (đã xác minh) — CẢ 2 TRIỆU CHỨNG ĐỀU LÀ BUG ĐÃ BIẾT, ĐÃ SỬA SẴN TRONG `wt/bugs`, CHƯA TÍCH HỢP VÀO CÂY CHÍNH

**Lớp gây lỗi:** resolver (triệu chứng 2) + renderer/state (triệu chứng 1) — nhưng gốc rễ
thực sự là **tích hợp/triển khai**: code sửa đã tồn tại, test đã PASS trong worktree
`wt/bugs` (commit `2d000173`, `3af5c3d7`), nhưng branch đang chạy ở cổng 8080
(`truyen-dang-the-pho-clean`, HEAD `65d9caae`) **chưa merge** 2 commit đó.

### Triệu chứng 1 — "results is not defined" = BUG-058 y hệt, tái phát vì thiếu tích hợp

`admin/places-generation-v2.js::renderInto()` trên cây chính (file hiện có ở
`Dai_Tang_Kinh/daoanh/admin/places-generation-v2.js`, commit `7be3a918` = BUG-056) dòng 36:

```js
if(!results.length){if(wrap)wrap.style.display='none';}
```

`results` không tồn tại trong scope của `renderInto(container,id,data,wrap)` — biến cục bộ
đúng tên là `visible` (từ `_visibleSortedResults()`, BUG-056). Khi **toàn bộ** hệ truyền
thừa trả `number:null` (đúng trường hợp A000117 — xác nhận qua
`GET /daoanh/api/admin/ttl_v2/generation/calculate/A000117`: không hệ nào có `number`
khác null), nhánh này chạy và ném `ReferenceError: results is not defined`; vì `load()`
gọi `renderInto()` trong khối `try`, lỗi bị `catch(e){...textContent = e.message}` nuốt và
in nguyên văn ra panel trái — đúng as-is những gì Admin thấy.

Đây **chính là BUG-058** (đã audit + sửa + test PASS ngày 2026-11-20, xem
`docs/bugs.md` mục "BUG-058" trong worktree `wt/bugs`, commit `2d000173`). Bản sửa đổi
dòng 36 thành `if(!rawResults||!rawResults.length)` (giữ biến gốc trước khi lọc) — đã có
sẵn, PASS test tại thời điểm đó, nhưng **commit `2d000173` chưa merge vào
`truyen-dang-the-pho-clean`** nên cây chính (cổng 8080/5000) vẫn còn bug.

### Triệu chứng 2 — tên hiển thị "元省 (Nguyên Tỉnh)" (Hán trước) thay vì "Nguyên Tỉnh" (bản dịch) = cùng lớp lỗi đã sửa ở BUG-057/059, cũng chưa tích hợp

`places.html::_t86NodeLabel()` (dòng 6229-6242):

```js
function _t86NodeLabel(n){
  var base;
  if (n.display_name && n.display_name.is_formal_name && n.display_name.primary)
      base = n.display_name.primary;
  else
      base = _fmtPersonName(n.name_zh, n.name_vi) || n.id;
  ...
}
function _fmtPersonName(name_zh, name_vi) {
  const zh = (name_zh || '').trim();
  const vi = (name_vi || '').trim();
  if (!zh && !vi) return '';
  if (zh && vi && zh !== vi) return zh + ' (' + vi + ')';   // <-- Hán trước, Việt sau
  ...
}
```

Trên cây chính, `api_monk_lineage_tree()` nhánh `view_name=='dila'` (app.py, ~dòng 7662)
gọi thẳng:

```python
nd['display_name'] = _t506_dila_only_display_name(conn, pid, nd)
```

Hàm `_t506_dila_only_display_name()` **luôn trả `is_formal_name=False`** theo thiết kế gốc
T506 (2026-11-01) — nghĩa là dù `people.name_vi` ĐÃ ĐÚNG là bản dịch Codex
("Nguyên Tỉnh", xác nhận khớp `codex_person_name.name_vi` 100%), `_t86NodeLabel()` vẫn đi
nhánh `else` → `_fmtPersonName("元省","Nguyên Tỉnh")` → `"元省 (Nguyên Tỉnh)"` (Hán trước).
Đây **không phải do chưa có bản dịch** (bản dịch đã có, đúng, và đã nằm sẵn trong
`display_name.primary`/`name_vi` của API response) — mà do cờ `is_formal_name=False`
khiến renderer bỏ qua `display_name.primary` và tự ghép lại theo thứ tự Hán-trước.

Fix cho đúng vấn đề này **đã có sẵn** trong `wt/bugs` (`_t530_dila_altname_upgrade()`,
app.py ~dòng 7031, do BUG-057/BUG-059 2026-11-20/21 viết): ép `is_formal_name=True` để
`_t86NodeLabel()` luôn dùng `display_name.primary` (nguồn `people.name_vi`/SQLite), đồng
thời thử nâng lên tên 4 chữ qua `alt_names` DILA nếu có. `api_monk_lineage_tree()` nhánh
`view_name=='dila'` trong `wt/bugs` gọi:

```python
nd['display_name'] = _t530_dila_altname_upgrade(
    conn, pid, _t506_dila_only_display_name(conn, pid, nd))
```

— chính là đoạn còn thiếu trên cây chính. Cũng **chưa merge** (cùng commit `2d000173`).

### Bằng chứng xác nhận bằng dữ liệu thật (không suy đoán)

So sánh trực tiếp bytecode/log của `app.py` giữa 2 tree (grep, không chạy server):

```
$ grep -n "_t530_dila_altname_upgrade\|def api_monk_lineage_tree" \
     Dai_Tang_Kinh/daoanh/app.py   # cây chính (truyen-dang-the-pho-clean)
7381:def api_monk_lineage_tree(dila_id):
7001:def _t506_dila_only_display_name(...)
# KHÔNG có dòng nào gọi _t530_dila_altname_upgrade — hàm này không tồn tại trên cây chính
```

```
$ git show HEAD:Dai_Tang_Kinh/daoanh/app.py | grep -n "_t530_dila_altname_upgrade"
  (worktree wt/bugs, HEAD=3af5c3d7)
7031: def _t530_dila_altname_upgrade(conn, person_id, display_name):
7651:     nd['display_name'] = _t530_dila_altname_upgrade(
8186:     info['display_name'] = _t530_dila_altname_upgrade(
```

`git log --oneline -3 -- admin/places-generation-v2.js` (cây chính) chỉ dừng ở `7be3a918`
(BUG-056); `wt/bugs` có thêm `2d000173` (BUG-057/058/059/060) và `3af5c3d7` (docs) —
`merge-base` của 2 branch = `7be3a918`, tức cây chính **thiếu đúng 2 commit** mà
`wt/bugs` đã có.

## 3. Data/API contract trước → sau (đo bằng server thật, DB thật — xem mục 6)

| | Trước (cây chính, cổng 8080/8081 — `_t506` thuần) | Sau (patch `wt/bugs`, cổng 8083 — `_t530_dila_altname_upgrade`) |
|--|--|--|
| `display_name.is_formal_name` | `false` | `true` |
| `display_name.primary` | (bị bỏ qua vì `is_formal_name=false`) | `"Nguyên Tỉnh"` |
| Tiêu đề panel `#lineage-sidebar-title` | `元省 (Nguyên Tỉnh)` | `Nguyên Tỉnh` |
| Quicklist/chip | `Nguyên Tỉnh` (đã đúng từ trước, không đổi) | `Nguyên Tỉnh` (không đổi) |
| Panel trái (results is not defined) | Hiện nguyên văn lỗi JS | Không còn lỗi; panel trống đúng cách (vì A000117 thật sự không có hệ nào có `number` xác định — không phải bug, là trạng thái hợp lệ) |

Ghi chú: A000117 không có alt_name DILA 4 chữ khớp quy tắc `_t530_dila_altname_4char`
(đã kiểm — không ứng viên nào qua guard), nên sau patch tên vẫn là "Nguyên Tỉnh" (2 từ,
đúng `people.name_vi`/bản dịch Codex), không nâng được lên 4 chữ kiểu TTL "Đại Tùy Nguyên
Tỉnh" — đúng thiết kế ("0 ứng viên → không suy đoán, giữ tên cũ"), không phải thiếu sót
của bản vá này.

## 4. Files changed

**KHÔNG có file code nào bị sửa trong phiên audit này.** Bản vá cho cả 2 triệu chứng
**đã tồn tại và đã PASS test** tại 2 commit sau trong `wt/bugs` (chưa merge vào
`truyen-dang-the-pho-clean`):

- `2d000173` — fix: BUG-057/058/059/060 tên 4 chữ cây DILA, lỗi results, thống nhất
  nguồn tên, Khai Tổ 🔱 (sửa `app.py`, `places.html`, `admin/places-generation-v2.js`)
- `3af5c3d7` — docs: BUG-058/059 kiểm chứng lại 2026-11-22

File duy nhất agent này tạo/sửa trong worktree riêng `wt/bug061-a000117-lineage-name`
(branch từ `wt/bugs`@`3af5c3d7`, **không đụng 5 file WIP đang dở của session khác**:
`admin/namevimap.html`, `admin/placevn.html`, `app.py`, `package.json`,
`scripts/e2e-test.js` — các file này không tồn tại ở dạng "dirty" trong worktree mới vì
worktree được tạo sạch từ commit, không kế thừa working-copy chưa commit của `wt/bugs`):

- `docs/bugs.md` — thêm mục "BUG-061" (append cuối file, sau mục BUG-060).
- `docs/BUG-061_LINEAGE_RESULTS_ERROR_AND_HAN_NAME_REPORT.md` — báo cáo này.
- Backup trước khi sửa: `docs/sessions/2026-11-22/bugs.md.before_bug061`.

## 5. Migration / import / dry-run / rollback

Không chạm DB, không migration. Không ghi gì vào `data/lineage.db`.

## 6. Test cases & kết quả (browser thật, không JS inject, DB thật read-only qua 2 server đã chạy sẵn)

Dùng lại đúng hạ tầng kiểm chứng đã thiết lập bởi các phiên BUG-055/056/057/058 trước đó
(script launcher trong scratchpad dự án, KHÔNG sửa file nào trong repo, KHÔNG đụng cổng
8080/5000 Admin đang dùng):

- Cổng **8081** → `run_main_app_5010.py` (app.py **CÂY CHÍNH**, DB thật) + gateway 8081 →
  5010 = đại diện chính xác hành vi cổng 8080 hiện tại (đã đối chiếu: cùng `_t506` thuần,
  cùng thiếu `_t530`).
- Cổng **8083** → `run_wt_app_5012.py` (app.py **worktree `wt/bugs`**, có patch
  `2d000173`/`3af5c3d7`, DB thật) + gateway 8083 → 5012.

| Case | Input | Expected | Actual TRƯỚC (cổng 8081) | Actual SAU (cổng 8083) | PASS/FAIL |
|------|-------|----------|---------------------------|--------------------------|-----------|
| Case yêu cầu (triệu chứng 1) | `places.html?mode=lineage&focus=A000117&lm=tree`, panel trái | Không hiện "results is not defined" | Hiện nguyên văn "results is not defined" dưới tiêu đề (ảnh chụp) | Không còn lỗi; panel hiện đúng, không có dòng lỗi nào (ảnh chụp + `read_console_messages(onlyErrors)` = rỗng) | ✅ |
| Case yêu cầu (triệu chứng 2) | cùng URL, tiêu đề `#lineage-sidebar-title` | Hiện bản dịch Việt ("Nguyên Tỉnh"), không phải Hán trước | `元省 (Nguyên Tỉnh)` (Hán trước) | `Nguyên Tỉnh` (thuần Việt, đúng `people.name_vi`/`codex_person_name.name_vi`) | ✅ |
| API trực tiếp (curl, không qua browser) | `GET /daoanh/api/monk/A000117/lineage-tree?trees=dila` | `display_name.is_formal_name=true`, `primary="Nguyên Tỉnh"` | `is_formal_name:false` | `is_formal_name:true, primary:"Nguyên Tỉnh"` (đo trực tiếp bằng `curl`, HTTP 200, 0.04s) | ✅ |
| Fallback/hồi quy — tab "Cây Marcus" (không thuộc phạm vi patch) | Click tab Cây Marcus trên cổng 8083 | Giữ nguyên hành vi cũ (Hán trước) — vì patch chỉ áp cho `view_name=='dila'`/`'overlay'` | — | `元省 (Nguyên Tỉnh)` — đúng như thiết kế, KHÔNG đổi, không có lỗi console | ✅ (không regression) |
| Fallback — tab "Chồng cây" / "Phả hệ mở rộng" (sub-view canvas mở rộng) | Click tab Chồng cây trên cổng 8083 | (quan sát thêm, ngoài phạm vi 2 triệu chứng chính) | — | Tiêu đề panel VẪN hiện "元省 (Nguyên Tỉnh)" dù node trên canvas hiện "Nguyên Tỉnh"; không lỗi console, không 4xx/5xx | ⚠️ Xem mục 7 |

`read_console_messages(onlyErrors)` trên cả 2 cổng, tất cả bước trên: không có lỗi JS
mới. `read_network_requests`: toàn bộ request (`lineage-tree`, `ancestor-path`,
`generation/calculate`, `admin/lineages`, `persons/A000117`, `dila_full`,
`dila_translate`, `cbeta-mentions`, `evidence`, `ancestor-spine`, `graph`...) đều `200
OK` trên cả 2 cổng — không có request lỗi nào bị che giấu.

## 7. Limitation / việc còn lại

1. **Đây không phải bug mới cần code thêm — là việc tích hợp còn thiếu.** Toàn bộ fix
   cho cả 2 triệu chứng đã được viết, audit, test PASS trong `wt/bugs` ngày 2026-11-20/21
   (ghi trong `docs/bugs.md` mục BUG-057/058/059/060 của worktree đó) nhưng **2 commit
   `2d000173` và `3af5c3d7` chưa được tích hợp vào `truyen-dang-the-pho-clean`** (nhánh
   đang chạy ở cổng 8080 — nơi Admin phát hiện BUG-061). Đề xuất: tích hợp 2 commit này
   qua `scripts/wt_integrate.py` sau khi Admin duyệt (đây cũng là việc đang treo từ
   BUG-057/058/059/060, không phải việc mới phát sinh riêng cho BUG-061).
2. **Tab "Chồng cây"/"Phả hệ mở rộng"** (bảng Test case cuối, mục 6): ngay cả trên code đã
   patch (cổng 8083), tiêu đề panel trái vẫn hiện "元省 (Nguyên Tỉnh)" khi ở view mở rộng
   này (khác với tiêu đề đúng "Nguyên Tỉnh" ở view "Pháp mạch" mặc định) dù node trên
   canvas đã hiện đúng "Nguyên Tỉnh". Chưa xác định chắc hàm/route nào set tiêu đề ở
   sub-view này (có thể là 1 code path khác chưa được BUG-059 Phiên 5 (`overlay`) đụng
   tới, hoặc tiêu đề không re-render khi chuyển sang chế độ "mở rộng"). **Chưa audit sâu
   trong phiên này** (ngoài phạm vi 2 triệu chứng Admin nêu cho A000117) — ghi nhận để
   Admin quyết có cần mở bug riêng hay gộp vào đợt tích hợp BUG-057-060/061.
3. Chưa browser-verify trên chính cổng 8080 sau khi tích hợp thật (vì tích hợp cần Admin
   duyệt trước, ngoài phạm vi audit-only của phiên này — đúng ràng buộc "không ghi vào
   cây chính").
4. Không ghi DB, không sửa 5 file WIP bị cấm, không `git add/commit`, không đánh dấu
   Done.

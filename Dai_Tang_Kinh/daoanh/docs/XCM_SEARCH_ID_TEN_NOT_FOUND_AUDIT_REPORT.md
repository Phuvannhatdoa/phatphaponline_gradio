# Audit Report — Tab Xác Minh (namevimap.html): ô tìm kiếm báo "Không tìm thấy" với A014516 / A015120 / "Nhân Kiệm"

> Route: `http://127.0.0.1:8080/daoanh/admin/namevimap.html` → tab **🔍 Xác Minh**.
> Triệu chứng báo: gõ `A014516`, `A015120` (ID) hoặc `Nhân Kiệm` (tên Việt), bấm Enter → "Không tìm thấy" /
> nghi ngờ "danh sách không lọc đúng".
> Giả thuyết ban đầu cần đo trước khi tin: JS xử lý sai `q` / debounce / kết hợp `hide_done=true` + `mode=xcm`.

## 1. Vị trí audit (thực tế, đo được — không đoán)

| Hạng mục | File / dòng |
|---|---|
| Frontend search box | `admin/namevimap.html:814-816` (`<input id="xcm-search" oninput="xcmSearchDebounce()">`) |
| Debounce + load | `admin/namevimap.html:2372-2378` (`xcmSearchDebounce`), `:2434+` (`xcmLoad`) |
| API endpoint | `app.py:17345-17347` `admin_namevi_flag_list()` (route duy nhất, không có route trùng) |
| Điều kiện WHERE **cố định**, áp dụng cho MỌI giá trị `hide_done`/`mode`/`filter`/`q` | `app.py:17371-17375`: `va.name_vi IS NOT NULL AND va.name_vi != '' AND p.name_vi IS NOT NULL AND p.name_vi != '' AND va.name_vi != p.name_vi` |
| Điều kiện `q` (áp dụng sau điều kiện cố định ở trên) | `app.py:17378-17381`: `(p.id LIKE ? OR p.name_zh LIKE ? OR p.name_vi LIKE ? OR va.name_vi LIKE ?)` |
| Text mô tả scope ngay trong UI | `admin/namevimap.html:780-784` |

## 2. Đo trực tiếp — giả thuyết JS/mode/hide_done đã bị **bác bỏ**

Gọi API thật (server local đang chạy, port 8080) với MỌI tổ hợp tham số có thể từ frontend:

```
GET /daoanh/api/admin/namevi/flag-list?mode=xcm&hide_done=true&q=A014516   → total:0
GET /daoanh/api/admin/namevi/flag-list?mode=xcm&hide_done=false&q=A014516 → total:0
GET /daoanh/api/admin/namevi/flag-list?hide_done=true&q=A014516           → total:0  (không mode)
GET /daoanh/api/admin/namevi/flag-list?filter=rejected&q=A014516          → total:0
```

Kết quả **giống hệt nhau ở mọi tổ hợp** → không phải do JS chọn sai `mode`/`hide_done`, vì điều kiện
`va.name_vi != p.name_vi` (dòng 17371-17375) được áp dụng **vô điều kiện**, trước khi `hide_done`/`mode`/`q`
được xét tới. Ghi nhận trong prompt task ("gọi API trực tiếp với q=A014516 trả 200 có đúng dòng") **không tái
hiện được** — đã đo lại nhiều lần, không có tổ hợp nào trả `total>0` cho ID này.

Network log thật từ browser (click real UI, xem mục 4) xác nhận frontend gửi đúng request mong đợi:
```
GET /api/admin/namevi/flag-list?page=1&per_page=50&sort_by=confidence_cross&sort_dir=desc&q=A014516&hide_done=true&mode=xcm → 200 OK, total:0
GET /api/admin/namevi/flag-list?page=1&per_page=50&sort_by=confidence_cross&sort_dir=desc&q=Nh%C3%A2n+Ki%E1%BB%87m&hide_done=true&mode=xcm → 200 OK, total:0
```
→ Encode UTF-8 đúng, tham số đúng, debounce không làm mất ký tự. **Không có bug ở lớp JS/encoding/debounce.**

## 3. Root cause thật — data scope, không phải mapping/API contract/resolver/renderer

Query trực tiếp `data/lineage.db` (mode=ro):

```
SELECT id, name_zh, name_vi FROM people WHERE id='A014516';
→ ('A014516','慧元','Tuệ Nguyên')
SELECT dila_id, name_vi, status FROM vn_person_authority WHERE dila_id='A014516';
→ ('A014516','Tuệ Nguyên','pending')          -- TTL name_vi = DILA name_vi: GIỐNG NHAU

SELECT id, name_zh, name_vi FROM people WHERE id='A015120';
→ ('A015120','仁儉','Nhân Kiệm')
SELECT dila_id, name_vi, status FROM vn_person_authority WHERE dila_id='A015120';
→ ('A015120','Nhân Kiệm','auto_ttl')          -- TTL name_vi = DILA name_vi: GIỐNG NHAU
```

Cả hai ID **tồn tại thật** trong `people` và trong `vn_person_authority` (khác hẳn case `A031573` đã audit
trước đây, nơi ID không có dòng nào trong `vn_person_authority`). Nhưng `va.name_vi == p.name_vi` — TTL và
DILA đã **khớp tên**, không có mâu thuẫn cần xác minh. Theo thiết kế của route (comment dòng 17348-17349:
*"Trả danh sách các DILA ID có FLAG: vn_person_authority.name_vi != people.name_vi"*), đây chính xác là điều
kiện loại trừ — ID không có FLAG thì không thuộc tập dữ liệu của tab Xác Minh, bất kể gõ gì vào ô tìm kiếm.

Đo quy mô loại trừ này trên toàn DB:

```sql
-- join vn_person_authority ⋈ people, không điều kiện gì khác
Tổng ID join được:                         1274
Trong đó có FLAG (va.name_vi != p.name_vi): 396
Trong đó KHÔNG có FLAG (va.name_vi = p.name_vi): 878   -- 69% bị loại khỏi tab Xác Minh
```

→ **878/1274 ID** (69%) trong `vn_person_authority` không bao giờ xuất hiện trong tab Xác Minh, dù tìm kiếm
bằng cách nào, vì không thỏa điều kiện FLAG cố định — kể cả khi chưa được admin Pass.

## 4. Bằng chứng click UI thật (không phải JS inject) — screenshot + network log

Đã mở `http://127.0.0.1:8080/daoanh/admin/namevimap.html`, click tab 🔍 Xác Minh, gõ thật vào ô search,
bấm Enter thật (phím Return), chụp màn hình trước/sau mỗi lần:

| Input | Kết quả UI | Network request thật |
|---|---|---|
| `A014516` | "Không tìm thấy" | `...?q=A014516&hide_done=true&mode=xcm` → `total:0` |
| `Nhân Kiệm` | "Không tìm thấy" | `...?q=Nh%C3%A2n+Ki%E1%BB%87m&hide_done=true&mode=xcm` → `total:0` |
| `A000113` (ID có FLAG thật) | **1 dòng** đúng — A000113, 介諶, "✓ Đã xác nhận" | `...?q=A000113...` → `total:1` |
| `介諶` (Hán tự của A000113) | **1 dòng** đúng, cùng record | `...?q=%E4%BB%8B%E8%AB%B6...` → `total:1` |
| `Giới Thầm` (tên Việt của A000113) | **1 dòng** đúng, cùng record | `...?q=Gi%E1%BB%9Bi+Th%E1%BA%A7m...` → `total:1` |

→ Khi ID/Hán tự/tên Việt **thuộc tập dữ liệu có FLAG**, tìm kiếm hoạt động đúng cho cả 3 kiểu input, không
phá nút "✓ Đã xác nhận" / "✓ Cùng người" / "✗ Khác người" (các nút này vẫn hiển thị nguyên vẹn, không đổi
code nào chạm tới `xcmPassFlag`/`xcmLoad` ngoài việc đọc).

## 5. Kết luận

- **Không phải bug** ở lớp JS (debounce/encoding/Enter-key), API contract, resolver hay renderer.
- Đây là **giới hạn phạm vi dữ liệu có chủ đích** của route (`va.name_vi != p.name_vi`), giống hệt lớp lỗi
  đã audit trước đó ở `docs/XCM_SEARCH_NOT_FOUND_A0315xx_REPORT.md` (ID `A031573` nhóm) — nhưng khác nguyên
  nhân cụ thể: ở đó ID không có dòng `vn_person_authority`; ở đây ID có dòng nhưng tên đã khớp.
- **Vấn đề thật cần Admin quyết (không tự sửa)**: text mô tả ngay trong UI
  (`admin/namevimap.html:781`) viết *"Danh sách dưới đây gồm **tất cả** vị trong `vn_person_authority`
  chưa được admin Pass"* — nhưng thực tế backend chỉ trả về tập con có FLAG (31% của join), không phải
  "tất cả". Đây là **sai lệch giữa copy UI và hành vi thật của API**, khiến admin tìm ID hợp lệ (có trong
  `vn_person_authority`, chưa Pass) nhưng không thấy, và hiểu nhầm là lỗi tìm kiếm.
  - Phương án A (sửa text, không đổi data): sửa dòng 781 thành *"...gồm các vị có khác biệt tên TTL ↔ DILA,
    chưa được admin Pass"* — fix tối thiểu, không đổi ý nghĩa dữ liệu, không ảnh hưởng 878 ID kia.
  - Phương án B (mở rộng scope): bỏ điều kiện `va.name_vi != p.name_vi`, cho tab hiển thị toàn bộ
    `vn_person_authority` chưa Pass — đây là **thay đổi phạm vi tính năng** (ảnh hưởng 878 ID, đổi ý nghĩa
    "FLAG" đã ghi trong docstring route dòng 17348-17349), cần task riêng + Admin duyệt trước khi code,
    đúng theo kết luận của audit trước (`A031573`).
  - Agent **không tự chọn A hay B** — đây là quyết định phạm vi, không phải fix bug.

## 6. Files changed

- **Không file nào** — đúng theo nguyên tắc "audit trước, không đoán"; vì root cause là scope dữ liệu có chủ
  đích (không phải code lỗi), sửa code ở đây sẽ là đổi phạm vi tính năng mà chưa có quyết định Admin.
- Report này được viết trong worktree riêng `wt/xcm-search-id-ten-filter-fix`
  (`C:\Users\Nam Thien\.claude\worktrees\xcm-search-id-ten-filter-fix`), chưa tích hợp vào cây chính.

## 7. Test cases & kết quả

| Case | Input | Expected (theo scope FLAG hiện tại) | Actual | PASS/FAIL |
|---|---|---|---|---|
| Case yêu cầu 1 | `A014516` | "Không tìm thấy" (không có FLAG: TTL=DILA) | `total:0`, UI "Không tìm thấy" | ✅ đúng theo scope |
| Case yêu cầu 2 | `A015120` | "Không tìm thấy" (không có FLAG) | `total:0` | ✅ đúng theo scope |
| Case yêu cầu 3 | `Nhân Kiệm` | "Không tìm thấy" (tên của A015120, không có FLAG) | `total:0` | ✅ đúng theo scope |
| Fallback — ID có FLAG thật | `A000113` | 1 dòng | `total:1`, hiện đúng dòng | ✅ |
| Fallback — Hán tự của ID có FLAG | `介諶` | 1 dòng, cùng record | `total:1` | ✅ |
| Fallback — tên Việt của ID có FLAG | `Giới Thầm` | 1 dòng, cùng record | `total:1` | ✅ |
| Fallback — không q (toàn bộ xcm) | (trống) | `total` khớp badge "199" trên tab | `total:199` qua `hide_done=true&mode=xcm` | ✅ |
| Regression — nút hành động | mở lại A000113 | nút "✓ Đã xác nhận" vẫn hiện, không vỡ layout | hiện đúng, không đổi code `xcmPassFlag` | ✅ không regression |

## 8. Giới hạn / chưa làm

- Không click thật nút "✓ Cùng người" / "✗ Khác người" / "✓ Pass" vì các nút này **ghi DB thật**
  (`name_vi_map`, `vn_person_authority`) — vi phạm ràng buộc "Không ghi DB thật" của task. Xác nhận không
  regression bằng cách: (a) không sửa bất kỳ dòng code nào liên quan `xcmPassFlag`/`xcmLoad`/route API;
  (b) các nút vẫn render đúng và đúng trạng thái (`✓ Đã xác nhận` cho A000113) qua 3 phép tìm kiếm khác nhau.
- Không mở rộng scope (Phương án B ở mục 5) vì đây là quyết định Admin, ngoài phạm vi "fix bug search".

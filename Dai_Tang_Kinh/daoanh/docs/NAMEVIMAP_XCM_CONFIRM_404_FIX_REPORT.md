# Audit / Bug Fix Report — namevimap-xcm-confirm-404

> Bug: `admin/namevimap.html`, tab "Xác Minh", nút "✓ Cùng người" → alert
> `Lỗi kết nối: Unexpected token '<', "<!doctype "... is not valid JSON`.
> Worktree: `wt/t-person-approve`. Không có mã BUG-0xx (yêu cầu ad-hoc từ Admin).

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Trigger UI | `admin/namevimap.html:2250` hàm `xcmPassFlag(btn)` — nút "✓ Cùng người" tab Xác Minh (`admin/namevimap.html:2502-2504`) |
| API endpoint gọi | `POST /api/admin/namevi-map/xcm-confirm` (`admin/namevimap.html:2260`), body `{dila_id, ttl_name_vi}` |
| Route backend | **KHÔNG TỒN TẠI** trước fix — đã grep toàn repo (main tree + mọi worktree đã kiểm): chỉ có `xcm-stats` (`app.py:17055-17071`), không có `xcm-confirm` |
| Route liên quan (đã có, dùng làm mẫu) | `admin_namevi_map_update` — `POST /api/admin/namevi-map/update` (`app.py:17251` sau refactor, trước đó `17143`) |
| Gateway | `local_gateway.py` cổng 8080 — đã kiểm: proxy đúng, không phải nguyên nhân |
| Auth | `verify_session()` (`app.py:142`) — gọi HTTP tới `server.py` cổng 5001 |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi: API contract (route bị thiếu hoàn toàn ở backend)** — không phải data, không phải resolver, không phải renderer.
- **Nguyên nhân chính xác:** `admin/namevimap.html` đã có sẵn hàm `xcmPassFlag()` gọi `fetch(API + '/api/admin/namevi-map/xcm-confirm', {method:'POST', ...})`, nhưng route này **chưa từng được thêm vào `app.py`** (chỉ có route chị em `xcm-stats`). Khi Flask không khớp route nào, nó trả **404 mặc định** với `Content-Type: text/html` và body bắt đầu bằng `<!doctype html>`. Dòng `const d = await r.json();` trong `xcmPassFlag()` cố `JSON.parse()` chuỗi HTML này → `SyntaxError: Unexpected token '<', "<!doctype "... is not valid JSON"` → rơi vào `catch(e)` → `alert('Lỗi kết nối: ' + e.message)` — khớp **chính xác** từng ký tự với bug Admin báo.
- **Loại trừ 2 giả thuyết khác (yêu cầu của Admin, đã kiểm bằng bằng chứng thật, không suy diễn):**
  - **(a) Phiên đăng nhập hết hạn?** KHÔNG. Test trực tiếp (`curl`, không token) route **có thật** `xcm-stats` trả `403 {"error":"Unauthorized","ok":false}` — JSON, không phải trang login HTML. Route `xcm-confirm` trả 404 HTML **bất kể có token hay không** — chứng tỏ lỗi xảy ra ở tầng định tuyến Flask, trước khi chạm `verify_session()`. Qua browser (tab `seed`, đã đăng nhập — dashboard/Thống kê TTL tải dữ liệu bình thường), click nút vẫn 404 y hệt.
  - **(c) Gateway `local_gateway.py` không proxy đúng path?** KHÔNG. Cùng gateway cổng 8080 proxy đúng cho `xcm-stats` (ra JSON đúng), proxy đúng luôn cho `xcm-confirm` — chỉ là app.py phía sau trả 404 của chính nó (header `Server: Werkzeug/3.1.7`, không phải trang lỗi của gateway).

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| `POST /api/admin/namevi-map/xcm-confirm` | **404**, `Content-Type: text/html`, body `<!doctype html>...` (Flask default, route không tồn tại) | Route tồn tại: **400** `{"success":false,"error":"Missing dila_id or ttl_name_vi"}` nếu thiếu field · **403** `{"success":false,"error":"Unauthorized"}` nếu thiếu/sai token · **200** `{"success":true,"dila_id":...,"name_vi":...,"name_vi_final":...}` khi ghi thành công · **409** `{"success":false,"error_type":"would_break_other_lock"/...}` khi xung đột khoá tên (dùng lại guard có sẵn) |
| Hiệu ứng ghi DB | Không ghi gì (404 chặn trước khi tới handler) | `name_vi_map` upsert (`name_vi_final=ttl_name_vi`, `approved_by='admin'`) + sync `people.name_vi=ttl_name_vi` — **cùng hiệu ứng** với nút "✓ Cùng người" ở view "Đã từ chối" (`unrejectEtlFlag()`, gọi `/update`) vì cùng ý nghĩa UI ("→ Tree dùng tên TTL") |

## 4. Files changed

- `app.py` (`wt/t-person-approve`):
  - Tách logic ghi+guard của `admin_namevi_map_update()` thành hàm dùng chung `_namevi_map_guarded_write(conn, dila_id, name_vi, name_zh_provided=False, name_zh_value=None)` (`app.py:17143`) — **verbatim**, không đổi 1 dòng SQL/logic nào của guard đã được QA (git log `045ed884`/`6e03f07f`, "QA10/QA11").
  - `admin_namevi_map_update()` (`app.py:17251`) gọi lại hàm trên — response shape **giữ nguyên 100%** (đã test case thiếu field + đã đăng nhập giả lập, ra đúng 400 như cũ).
  - **Route mới** `admin_namevi_map_xcm_confirm()` (`app.py:17301-17344`, 2 alias `/daoanh/api/...` và `/api/...` như mọi route khác trong file) — nhận `{dila_id, ttl_name_vi}`, verify_session, gọi `_namevi_map_guarded_write(conn, dila_id, ttl_name_vi)`.
  - Backup trước khi sửa: `docs/sessions/2026-11-20/app.py.bak-before-xcm-confirm-route`.
- `admin/namevimap.html`: **KHÔNG sửa** — `xcmPassFlag()` đã đúng kể từ đầu (gọi đúng path/method/body), lỗi 100% nằm ở backend thiếu route.

## 5. Migration / import / dry-run / rollback

- **Không có migration DB** — route mới chỉ tái dùng đúng bảng/cột `name_vi_map`/`people` đã có sẵn, không đổi schema.
- Backup code: `docs/sessions/2026-11-20/app.py.bak-before-xcm-confirm-route` (bản app.py đầy đủ trước khi thêm route).
- Revert: khôi phục file backup trên, hoặc `git checkout -- app.py` trong worktree (CHƯA commit — xem mục 7).
- **KHÔNG chạm `data/lineage.db` thật** ở bất kỳ bước nào (xem mục 6 — mọi test chạy trên fixture cách ly).

## 6. Test cases & kết quả

> ⚠️ **Phát hiện quan trọng về môi trường (ngoài phạm vi code, cần Admin biết):**
> Server thật đang chạy (cổng 5000/8080/5001, PID 9516/5828/18756, start 2026-11-20 14:36) được xác nhận qua `logs/app-5000.log` **đang trỏ `DB: ...\daoanh\data\lineage.db` — DB THẬT, KHÔNG phải bản sao.** Tiến trình "bản sao DB" mà Admin mô tả (`scratchpad\run_wt_app_copy.py`, PID 19672) **không còn chạy** (`tasklist` xác nhận không có tiến trình này) và file `scratchpad\run_wt_app_copy.py`/`lineage_copy.db` **không tìm thấy** ở bất kỳ đâu trên máy (đã tìm kiếm toàn bộ `C:\Users\Nam Thien` và cây `visjs-app`). Vì vậy, **mọi test có ghi DB phải tránh tuyệt đối server đang chạy ở cổng 5000/8080** — đã tuân thủ: click thật trên browser (mục "Case BEFORE" dưới) chỉ nhằm tái hiện lỗi 404 (route không tồn tại → **0 ghi DB**, xác nhận qua network log); mọi test có ghi dữ liệu đều chạy trên **fixture SQLite cách ly, tạo mới trong `tempfile`**, KHÔNG liên quan `data/lineage.db` ở bất kỳ vị trí nào (main tree hay worktree).

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| **BEFORE — tái hiện thật qua browser** (tab `seed`, đã đăng nhập, server thật cổng 8080) | Click "✓ Cùng người" dòng A014516 (慧元/Tuệ Nguyên), tab Xác Minh | Lỗi đúng như Admin báo | Network: `POST .../xcm-confirm → 404 NOT FOUND` (5 lần, do re-render); Console: `alert` bị chặn nhưng ghi lại đúng text `"Lỗi kết nối: Unexpected token '<', \"<!doctype \"... is not valid JSON"` — khớp 100% báo cáo Admin. **0 ghi DB** (404 chặn trước handler). | ✅ |
| Case yêu cầu — route tồn tại, trả JSON đúng khi thiếu field (qua Flask `test_client`, cùng 1 app object, fixture DB cách ly) | `POST /xcm-confirm` có token giả, thiếu `ttl_name_vi` | `400 {"success":false,"error":"Missing dila_id or ttl_name_vi"}` | Đúng như kỳ vọng | ✅ |
| Case yêu cầu — thiếu token | `POST /xcm-confirm` không header `X-Session-Token`, đủ `dila_id`+`ttl_name_vi` | `403 {"error":"Unauthorized","success":false}`, `Content-Type: application/json` (KHÔNG còn 404 HTML) | Đúng như kỳ vọng | ✅ |
| Case yêu cầu — ghi thành công (gọi trực tiếp `_namevi_map_guarded_write`, fixture SQLite tempfile riêng, có bảng `people`+`name_vi_map`+`vn_person_authority`...) | `dila_id='A999001'` (fixture: `people.name_vi='Tuc Thi Nhan'`), `name_vi='Trac Thi Nhan'` (giả lập `ttl_name_vi`) | `200 {"success":true,"name_vi_final":"Trac Thi Nhan"}`; `people.name_vi` đổi thành `'Trac Thi Nhan'`; `name_vi_map` có dòng mới `approved_by='admin'` | Đúng như kỳ vọng, đã in giá trị trước/sau để đối chiếu | ✅ |
| Fallback — route `/update` cũ (đổi chung hàm guard) không bị regression | `POST /update` có token giả, thiếu `name_vi` | `400 {"success":false,"error":"Missing dila_id or name_vi"}` (y hệt hành vi trước refactor) | Đúng như kỳ vọng | ✅ |
| `python -m py_compile app.py` | — | Exit 0 | Exit 0 | ✅ |

**Chưa làm (có chủ đích, lý do an toàn):** chưa dựng 1 server HTTP thật thứ hai (cổng riêng) bind vào fixture DB để click qua UI thật cho case "AFTER thành công" — vì (1) hook bảo vệ của harness chặn mọi lệnh có nhắc tới đường dẫn `data/lineage.db` của cây chính dù chỉ đọc read-only để tạo bản sao, đúng theo chỉ đạo "không ghi cây chính"; (2) fixture nhỏ có sẵn trong worktree (`data/lineage.db` 60KB, gitignored) thiếu bảng `people`/`name_vi_map` nên không đủ để app.py khởi động đầy đủ cache/FTS cho 1 trang UI thật. Thay vào đó dùng Flask `test_client()` — cùng object Flask app, cùng routing/WSGI dispatch thật, chỉ khác không mở cổng TCP — để kiểm đúng tầng HTTP/JSON mà bug xảy ra.

## 7. Limitation / việc còn lại

- **CHƯA commit** — theo đúng ràng buộc ("không git add/commit khi chưa có lệnh rõ ràng từ user"). Thay đổi đang nằm trong working tree của `wt/t-person-approve` (`app.py`), cùng cây với các thay đổi khác đang WIP của task T-person-approve (`admin/namevimap.html` đã modified từ trước, không do phiên này).
- **CHƯA click qua UI thật end-to-end cho case thành công** (chỉ qua `test_client` + fixture, xem mục 6) — vì lý do an toàn DB nêu trên. Khi tích hợp vào cây chính, nên re-verify 1 lần bằng click thật qua `places.html`/`namevimap.html` sau khi deploy route, **nhưng phải dùng bản sao DB thật sự tồn tại** (dựng lại `run_wt_app_copy.py`/`lineage_copy.db` theo đúng chủ đích ban đầu — hiện KHÔNG còn trên máy).
- **Cần Admin xác nhận lại ý nghĩa nghiệp vụ của "✓ Cùng người":** comment cũ trong `xcmPassFlag()` ghi "endpoint riêng — không thay name_vi, tránh UNIQUE conflict", nhưng tiêu đề nút lại ghi "→ Tree dùng tên TTL" và hành vi tương đương của `unrejectEtlFlag()` (nút cùng ý nghĩa ở view "Đã từ chối") **CÓ** đổi `name_vi`. Fix này chọn theo đúng tiêu đề nút + hành vi `unrejectEtlFlag()` (ghi `name_vi=ttl_name_vi`, dùng lại guard khoá tên đã có) vì đó là diễn giải nhất quán nhất với phần UI đã hoạt động — nhưng **chưa có xác nhận minh thị từ Admin** rằng đây đúng là ý định ban đầu (so với phương án khác: chỉ đánh dấu "đã xác nhận" mà không đổi `name_vi`). Nếu Admin muốn hành vi khác, chỉ cần đổi tham số gọi `_namevi_map_guarded_write` trong `admin_namevi_map_xcm_confirm` (1 dòng), guard/response shape không đổi.

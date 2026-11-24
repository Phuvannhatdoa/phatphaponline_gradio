# Audit / Bug Fix Report — BUG A016682 Save Name "Lỗi kết nối"

> Bug verify: admin/person.html?id=A016682 — sửa Name "Linh Tuân" rồi bấm Save báo "Lỗi kết nối".
> Worktree: `E:/ClaudeWorktrees/bug-a016682-name-vi-conflict-500` (branch `wt/bug-a016682-name-vi-conflict-500`,
> tách từ `truyen-dang-the-pho-clean` @ `6782e540`). KHÔNG commit/merge/ghi DB — chỉ sửa trong worktree này,
> chờ Admin duyệt rồi tích hợp qua `scripts/wt_integrate.py`.

## 0. Giới hạn tái hiện qua trình duyệt thật

Không thể đăng nhập admin thật qua Google OAuth để bấm nút Save trên UI (ngoài phạm vi cho phép của agent —
không tự tạo/giả session đăng nhập). Đã tái hiện **chính xác đoạn code chạy khi bấm Save** bằng cách gọi lại
đúng các hàm backend (`person_name_writer.set_person_name_vi`, cùng tham số `on_conflict='raise'` mà route
dùng) trên một DB in-memory được dựng lại ĐÚNG state thật của `data/lineage.db` (đọc read-only, không ghi gì
vào DB thật) cho 2 người A016682/A019830. Kết quả khớp 100% với hành vi observe được qua code review — xem
mục 2 và 6.

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | bảng `people` (id, name_zh, name_vi), bảng `name_vi_map` (UNIQUE(name_vi, name_zh)) trong `data/lineage.db` |
| API endpoint | `POST /daoanh/api/admin/person/<person_id>/name_vi` |
| Resolver / logic | `app.py:25037` `api_admin_save_person_name_vi()` → `app.py:25020` `_t_person_approve_write_name_vi()` → `person_name_writer.py:117` `set_person_name_vi(on_conflict='raise')` → `person_name_writer.py:74` `except sqlite3.IntegrityError: raise NameViConflict(...)` |
| Component / renderer | `admin/person.html:878` `saveNameEdit()`, catch ở dòng 944: `.catch(function(){ flash('Lỗi kết nối', false); })` |
| Proxy | `local_gateway.py` cổng 8080 → forward đúng tới app.py cổng 5000 (không phải nguyên nhân — xem mục 2.3) |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** resolver (thiếu try/except quanh một lời gọi có thể raise exception nghiệp vụ hợp lệ) → lộ ra thành lỗi tầng renderer (JSON.parse) ở frontend.

### 2.1 Dữ liệu thật gây xung đột

Query trực tiếp `data/lineage.db` (read-only):

```
people:        A016682  name_zh='令遵'  name_vi='Lệnh Tuân'   (trước khi sửa)
name_vi_map:   id=13861 dila_id=A016682 name_vi='Lệnh Tuân' name_zh='令遵'
name_vi_map:   id=35718 dila_id=A019830 name_vi='Linh Tuân' name_zh='令遵'  ← ĐÃ tồn tại từ trước
```

A016682 và A019830 là 2 người KHÁC NHAU cùng tên Hán `令遵` (đồng âm Hán — hiện tượng thật, không phải lỗi
nhập liệu). A019830 đã được lưu/khoá `name_vi='Linh Tuân'` cho đúng cặp `(name_vi, name_zh)` này từ trước.
Bảng `name_vi_map` có ràng buộc `UNIQUE(name_vi, name_zh)`.

### 2.2 Chuỗi gọi khi Admin bấm Save "Linh Tuân" cho A016682

1. `admin/person.html` `saveNameEdit()` → `POST .../A016682/name_vi {name_vi:"Linh Tuân"}`.
2. `app.py:25037 api_admin_save_person_name_vi()` đọc `name_zh='令遵'` từ `people`, gọi:
   ```python
   sim = _t_person_approve_simulate_impact(conn, person_id, candidate_zh, _do_write)   # dòng 25111 (trước fix)
   ```
3. `simulate_write_lock_impact()` (`canonical_lock.py:566-572`) chạy `write_fn(conn)` (= `_do_write` =
   `_t_person_approve_write_name_vi` = `set_person_name_vi(on_conflict='raise')`) **trong SAVEPOINT**.
4. `_upsert_name_vi_map()` (`person_name_writer.py:36`) UPDATE/INSERT dòng `name_vi_map` của A016682 thành
   `('Linh Tuân', '令遵')` → đụng `UNIQUE(name_vi, name_zh)` với dòng `id=35718` của A019830 →
   `sqlite3.IntegrityError` → bắt lại và **raise `NameViConflict('A019830')`** (đúng thiết kế, docstring
   `person_name_writer.py:28-33`).
5. `simulate_write_lock_impact()` có `finally: ROLLBACK TO/RELEASE savepoint` (an toàn, DB không hỏng) nhưng
   **không có `except`** — exception `NameViConflict` tiếp tục nổi lên.
6. **`api_admin_save_person_name_vi()` (bản TRƯỚC fix) không có `try/except` quanh lời gọi ở bước 2** — chỉ
   có `try/finally: conn.close()` bao toàn hàm. Exception thoát thẳng ra khỏi view function Flask.
7. Flask (debug=off, không có `@app.errorhandler` toàn cục cho `Exception`/500) trả **HTTP 500 kèm trang HTML
   lỗi mặc định**, không phải JSON.
8. `local_gateway.py` (`proxy()`) chỉ tự bọc JSON cho 2 trường hợp đặc biệt: mất kết nối TCP
   (`ConnectionError` → 502) và timeout (`Timeout` → 504, dòng 58-70) — **500 từ backend được forward
   NGUYÊN VẸN** (dòng 71-73, không có nhánh riêng cho status 500), tức là HTML lỗi đi thẳng qua proxy tới
   trình duyệt.
9. `admin/person.html:894 .then(function(r){ return r.json(); })` cố `JSON.parse` một trang HTML → ném
   `SyntaxError` → rơi vào `.catch(function(){ flash('Lỗi kết nối', false); })` (dòng 944) → Admin thấy
   **"Lỗi kết nối"** — tên gây hiểu lầm, thực chất không phải lỗi mạng/proxy mà là **lỗi nghiệp vụ hợp lệ
   (đồng âm Hán) bị throw thẳng thành crash 500** vì thiếu 1 khối try/except.

### 2.3 Vì sao KHÔNG phải do khởi động lại app.py hay do proxy

- Server hiện đang chạy ổn định (`app_local.err` log GET/POST bình thường tới `17:21-17:23`, không có
  traceback nào quanh thời điểm hiện tại — tiến trình app.py đã chạy xong giai đoạn khởi tạo FTS/lexicon/DILA
  index từ lâu, không còn đang restart).
- `local_gateway.py` proxy đúng route (`/daoanh/api/admin/person/...` không khớp `AUTH_PREFIXES` → forward
  đúng tới cổng 5000 `app.py`, đúng thiết kế).
- Lỗi này **deterministic theo dữ liệu**: bất kỳ lúc nào Admin lưu `name_vi="Linh Tuân"` cho A016682 (hoặc
  bất kỳ cặp `(name_vi, name_zh)` nào đã bị người khác chiếm trong `name_vi_map`) đều sẽ crash y hệt, không
  liên quan gì tới việc app.py vừa restart hay chưa — đây là bug code có sẵn từ khi route này được viết
  (route khác xử lý đúng cùng loại xung đột này — xem mục 2.4), không phải artifact của phiên restart hiện tại.

### 2.4 Bằng chứng route khác ĐÃ xử lý đúng — xác nhận đây là thiếu sót cục bộ, không phải thiết kế cố ý

`app.py:17611-17665` (route lưu tên dùng bởi `namevimap.html`) bọc **chính xác cùng 2 lời gọi**
(`simulate_write_lock_impact` và `_do_write`) trong `try/except (sqlite3.IntegrityError, NameViConflict)`,
rollback rồi trả JSON 409 rõ ràng (`_integrity_conflict_response()`). `api_admin_save_person_name_vi()`
(route của `admin/person.html`) là bản sau, copy gần như y hệt logic (`candidate_zh`, `_do_write`,
`simulate_write_lock_impact`, `locked`/`lock_warning`) nhưng **thiếu đúng khối try/except này** — thiếu sót
cục bộ khi viết route mới, không phải do dữ liệu hỏng hay do source DILA/Marcus/CBETA.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Input | `POST .../A016682/name_vi {"name_vi":"Linh Tuân"}` khi `name_zh='令遵'` đã bị A019830 chiếm cặp `(name_vi,name_zh)` | như cũ |
| Response (lỗi) | HTTP 500, Content-Type `text/html`, body = trang lỗi Flask mặc định (không parse được) | HTTP 409, `application/json`: `{"ok": false, "error_type": "name_vi_zh_conflict", "error": "Không thể lưu: tên Việt 'Linh Tuân' với tên Hán '令遵' đã gán cho người khác (A019830, đồng âm Hán). Cần xử lý trùng qua Name-VI Map (namevimap.html) trước khi lưu."}` |
| DB sau request lỗi | Savepoint tự rollback (OK, không hỏng) nhưng Admin UI "treo" ở "Lỗi kết nối" không rõ lý do | DB vẫn không đổi gì (rollback) — UI hiện đúng lý do bằng tiếng Việt, không đóng ô sửa tên (giữ nguyên hành vi `flash()` không `cancelNameEdit()` khi lỗi) |
| Tên hiển thị trên UI | Không đổi được (crash trước khi update) | Không đổi được (409 đúng ý nghĩa: phải xử lý trùng tên qua `namevimap.html` trước) — ĐÚNG hành vi mong đợi, không phải vá cho qua |

## 4. Files changed

- `Dai_Tang_Kinh/daoanh/app.py` (trong worktree `E:/ClaudeWorktrees/bug-a016682-name-vi-conflict-500`) —
  hàm `api_admin_save_person_name_vi()` (~dòng 25107-25186): thêm `try/except (sqlite3.IntegrityError,
  NameViConflict)` quanh `_t_person_approve_simulate_impact(...)` và quanh `_do_write(conn)` (lần ghi thật),
  trả 409 JSON `{"ok": false, "error_type": "name_vi_zh_conflict", "error": "..."}" thay vì để exception rơi
  tự do thành 500 HTML. Theo đúng pattern đã có sẵn ở `app.py:17611-17665`.
- Backup trước khi sửa: `docs/sessions/2026-11-24/app.py.before_bug_a016682_name_vi_500` (trong cùng worktree).
- KHÔNG sửa `admin/person.html`, KHÔNG sửa `local_gateway.py`, KHÔNG sửa DB, KHÔNG sửa raw DILA/TTL.

## 5. Migration / import / dry-run / rollback

- Không chạm DB, không migration. Đây là sửa code thuần (thêm try/except, không đổi schema/dữ liệu).
- Revert: `git worktree remove` worktree này hoặc đơn giản không tích hợp nhánh `wt/bug-a016682-name-vi-conflict-500`
  — cây chính (`truyen-dang-the-pho-clean`) hoàn toàn chưa bị đụng tới.

## 6. Test cases & kết quả

Chạy bằng Python trực tiếp (không qua Flask/HTTP, không cần session admin — gọi thẳng
`person_name_writer.set_person_name_vi` + logic try/except y hệt route), trên DB tạm (in-memory, dựng lại
đúng state thật của A016682/A019830 đọc từ `data/lineage.db`):

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu — A016682 → "Linh Tuân" (đụng A019830) | `set_person_name_vi(A016682, 'Linh Tuân', name_zh='令遵', on_conflict='raise')` qua code TRƯỚC fix | Exception rơi tự do (mô phỏng chính xác nguyên nhân 500/"Lỗi kết nối") | `NameViConflict` raised, `conflict_id='A019830'` — khớp đúng dự đoán | ✅ (xác nhận root cause) |
| Case yêu cầu — cùng input, qua code SAU fix (try/except mới) | như trên | Trả JSON `{"ok": false, "error_type": "name_vi_zh_conflict", ...}` status 409, DB không đổi | Đúng như expected, `people.name_vi` A016682 vẫn `'Lệnh Tuân'` sau rollback | ✅ |
| Fallback — tên không đụng (A016682 → "Lệnh Tuấn", không ai chiếm) | `set_person_name_vi(A016682, 'Lệnh Tuấn', name_zh='令遵', on_conflict='raise')` | Ghi thành công, không raise | `{'name_vi_final': 'Lệnh Tuấn'}`, `people.name_vi` cập nhật đúng | ✅ (không regression đường ghi bình thường) |
| `python -m py_compile app.py` | — | Không lỗi cú pháp | `COMPILE OK` | ✅ |

**Chưa làm được (giới hạn quyền agent):** click thật nút Save trên `admin/person.html` qua trình duyệt với
session admin thật (cần đăng nhập Google OAuth — ngoài phạm vi agent tự thực hiện). Khuyến nghị Admin tự
đăng nhập, mở lại `admin/person.html?id=A016682`, sửa tên thành "Linh Tuân" và bấm Save để xác nhận UI hiện
đúng thông báo 409 mới (không còn "Lỗi kết nối") — SAU KHI code trong worktree này được tích hợp vào cây
chính qua `scripts/wt_integrate.py` và app.py cây chính được restart.

## 7. Limitation / data gap còn lại

- Chưa tích hợp fix vào cây chính (`truyen-dang-the-pho-clean`) — đang chờ Admin duyệt theo đúng yêu cầu
  nhiệm vụ ("Không đánh dấu Done. Admin sẽ xác nhận").
- Chưa browser-verify bằng click thật (xem mục 6) — cần session admin thật, ngoài phạm vi agent.
- Đồng âm Hán `令遵` giữa A016682/A019830 là dữ liệu DILA gốc có thật (2 tăng nhân lịch sử khác nhau cùng
  tên Hán) — fix này KHÔNG cố gắng tự chọn tên nào "đúng hơn", chỉ đảm bảo Admin được báo lỗi rõ ràng thay
  vì app crash; việc xử lý trùng tên (đổi tên A019830 hoặc A016682) vẫn cần Admin quyết qua `namevimap.html`
  như thông báo lỗi mới đã hướng dẫn.
- Chưa kiểm tra toàn bộ các cặp `(name_vi, name_zh)` khác trong DB có khả năng gặp cùng loại crash — phạm vi
  audit này chỉ giới hạn ở route `api_admin_save_person_name_vi` theo đúng case Admin báo (A016682).
- **Phát hiện thêm (ngoài phạm vi sửa lần này, báo để Admin cân nhắc):** route "work_verify_pass"
  (`app.py:18621`, cũng gọi `_t_person_approve_simulate_impact`) có cùng lỗ hổng một phần — nó CÓ bọc
  `try/except (sqlite3.IntegrityError, NameViConflict)` quanh lần ghi thật (`app.py:18639-18649`, xử lý đúng,
  trả 409), nhưng **KHÔNG** bọc quanh chính lời gọi `_t_person_approve_simulate_impact(...)` ở dòng 18621 —
  nếu xung đột UNIQUE xảy ra ngay trong bước mô phỏng (savepoint), exception vẫn rơi tự do như bug vừa sửa.
  Route tham chiếu đúng đầy đủ nhất là `app.py:17611-17665` (bọc cả 2 lời gọi). KHÔNG sửa route này trong
  phiên này vì ngoài phạm vi case A016682 được giao — chỉ ghi nhận lại cho Admin quyết có cần sửa thêm không.

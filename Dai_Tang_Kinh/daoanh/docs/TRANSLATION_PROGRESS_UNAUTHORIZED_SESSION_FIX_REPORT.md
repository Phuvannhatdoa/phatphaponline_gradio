# Audit / Bug Fix Report — translation-progress-unauthorized-session-fix

> Worktree: `wt/t50-unauth-login-redirect` (rẽ từ HEAD của `wt/translation-progress-gemini-404`
> tại commit `7cb7ee13`), KHÔNG commit/merge/push — chỉ sửa trong worktree này.

## 0. Bối cảnh

Nút "▶ Dịch tự động" ở tab Dịch ID Person
(`/daoanh/admin/translation_progress.html#t50`) báo "Lỗi: Unauthorized".
Nguyên nhân khung đã biết trước (từ prompt giao việc): session admin lưu trong
RAM của `server.py` (port 5001), TTL 24h, mất hết khi restart; trang không
kiểm phiên khi mở nên chỉ hiện "Unauthorized" trơ trọi, không tự đưa về login.

## 1. Vị trí audit (thực tế, đã verify trên máy này)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Auth gateway | `server.py:191` — `app.run(port=5001)`; `SESSIONS` lưu RAM, `SESSION_TTL=24h` |
| Verify session | `app.py:104 verify_session()` → POST `127.0.0.1:5001/api/login/check` |
| API lỗi | `POST/GET /daoanh/api/admin/person_auto_translate`, `.../status` — `app.py` ~22958, trả 403 `{"ok":false,"error":"Unauthorized"}` khi `verify_session(token)` fail |
| Component | `admin/translation_progress.html` — hàm `psAutoTranslateStart/Stop/FetchStatus` (~dòng 1845-1945 sau patch) |
| Pattern tham chiếu đã hoạt động | `admin/person.html:151-154` (IIFE kiểm phiên khi mở trang) |

## 2. Root cause (đã xác minh trên máy local, không đoán)

- **Lớp gây lỗi:** state (thiếu kiểm phiên khi mở trang) + UI renderer (hiện message lỗi thô "Unauthorized" thay vì thông báo có nghĩa).
- **KHÔNG phải lỗi auth gateway/API** — đã verify cơ chế xác thực hoạt động đúng:
  - `server.py` (PID 33028) đang chạy, khởi động `2026-11-14 13:50:39`.
  - `POST /daoanh/api/login/check` với `session_token` rỗng hoặc token giả →
    `{"valid":false}` (đúng hành vi mong đợi, không phải bug).
  - `POST /daoanh/api/admin/person_auto_translate` và
    `GET .../person_auto_translate/status` không kèm `X-Session-Token` hợp lệ →
    `403 {"ok":false,"error":"Unauthorized"}` (tái hiện đúng lỗi admin báo).
- **Nguyên nhân UI:** `translation_progress.html` trước đây **không kiểm phiên
  khi mở trang** (khác với `person.html` đã có IIFE kiểm `/daoanh/api/login/check`
  ở dòng 151-154) và khi các hàm `psAutoTranslateStart/Stop/FetchStatus` nhận
  `{error:'Unauthorized'}` thì chỉ in thẳng chuỗi `'Lỗi: Unauthorized'` (hoặc với
  `FetchStatus` thì im lặng `return`), không cho biết "phiên đã hết hạn, đăng
  nhập lại" và không tự đưa người dùng về `/daoanh/login.html`.
- Vậy khi `admin_session` trong `localStorage` hết hạn/bị xoá do `server.py`
  restart, người dùng mở trang vẫn thấy toàn bộ UI (vì trang không kiểm), chỉ
  khi bấm nút mới thấy "Lỗi: Unauthorized" khó hiểu.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Mở trang với session không hợp lệ/rỗng | Không kiểm gì, hiện toàn bộ UI bình thường | Gọi `POST /daoanh/api/login/check`; nếu `!valid` → xoá `admin_session`, chuyển `/daoanh/login.html?reason=expired` |
| `person_auto_translate` start/stop trả `{ok:false,error:'Unauthorized'}` | `el.textContent = 'Lỗi: Unauthorized'` | `el.textContent = 'Phiên đăng nhập đã hết hạn, hãy đăng nhập lại.'` rồi chuyển về login |
| `person_auto_translate/status` trả `{ok:false,error:'Unauthorized'}` | im lặng `return` (không báo gì, polling tiếp tục im lặng) | hiện thông báo thân thiện, dừng polling, chuyển về login |
| `login.html` mở với `?reason=expired` | không có xử lý, không hiện gì thêm | hiện `showError('Phiên đăng nhập đã hết hạn, hãy đăng nhập lại.')` |
| Backend API (`app.py`, `server.py`) | không đổi | không đổi — **không sửa cơ chế xác thực**, chỉ sửa trải nghiệm UI |

## 4. Files changed

- `admin/translation_progress.html` — thêm IIFE `checkSessionOnLoad()` (anchor sau
  `showErr()`, trước `async function load()` — **không đụng `load()`**); thêm hằng
  `SESSION_EXPIRED_MSG`, hàm `goToLoginExpired()`, `isUnauthorizedResp()`; sửa 3
  điểm xử lý lỗi trong `psAutoTranslateStart()`, `psAutoTranslateStop()`,
  `psAutoTranslateFetchStatus()` để nhận diện `Unauthorized` → thông báo thân
  thiện + chuyển về login (thay vì in "Unauthorized" trơ trọi hoặc im lặng).
- `login.html` — thêm IIFE `showExpiredReasonIfAny()` (anchor trước khối
  `DOMContentLoaded` có sẵn, không sửa khối đó) đọc query `?reason=expired` và
  gọi `showError()` có sẵn của trang.
- Backup trước khi sửa: `docs/sessions/2026-11-14/translation_progress.html.bak`,
  `docs/sessions/2026-11-14/login.html.bak`.
- Không sửa `app.py`, `server.py`, không đổi cơ chế xác thực, không đụng hàm
  `load()` của tab Tiến Độ Dịch (agent khác đang sửa ở `wt/translation-progress-gemini-404`).

## 5. Migration / import / dry-run / rollback

- Không có migration DB — chỉ sửa 2 file HTML/JS tĩnh.
- Revert: `git checkout -- admin/translation_progress.html login.html` trong
  worktree này, hoặc copy ngược từ 2 file `.bak` ở mục 4.
- Không commit/merge/push (đúng ràng buộc giao việc).

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Reproduce gốc (curl) | `POST /daoanh/api/admin/person_auto_translate` không `X-Session-Token` | `403 {"error":"Unauthorized"}` | `403 {"ok":false,"error":"Unauthorized"}` — khớp | ✅ (xác nhận root cause, không phải fix) |
| Mở trang, không có `admin_session` | Load `translation_progress.html` trong trình duyệt thật | Chuyển về `login.html?reason=expired`, hiện thông báo | Network log: `GET .../translation_progress.html` → sau đó tab tự chuyển sang `login.html?reason=expired`; `get_page_text` hiện đúng dòng "Phiên đăng nhập đã hết hạn, hãy đăng nhập lại." | ✅ |
| Mở trang, `admin_session` = token giả (`fake-expired-token-test`) | Set `localStorage.admin_session` rồi load trang | Gọi `/daoanh/api/login/check` → `valid:false` → xoá token, chuyển login kèm thông báo | Network log: `POST /daoanh/api/login/check → 200 OK`; sau đó tab chuyển `login.html?reason=expired`, thông báo hiện đúng | ✅ |
| Fallback: `psAutoTranslateStart/Stop/FetchStatus` nhận `{ok:false,error:'Unauthorized'}` | Unit test Node — nạp đúng script trong `translation_progress.html`, mock `fetch` trả `Unauthorized`, mock `document/localStorage/location` | `el.textContent` = thông báo thân thiện; `localStorage.admin_session` bị xoá; `location.href` = `/daoanh/login.html?reason=expired` | Cả 3 hàm đều cho kết quả đúng như Expected (xem log lệnh `node -e ...`) | ✅ |
| Cú pháp JS | `new Function(scriptBlock)` cho `translation_progress.html` và `login.html` | Không throw | Không throw (OK) | ✅ |
| Regression: tab Tiến Độ Dịch (`load()`), các tab khác trong file | Diff `git diff` | Không đổi ngoài vùng patch đã khai báo | `git diff` chỉ chạm 3 vùng đã liệt kê ở mục 4, không đụng `load()` hay API khác | ✅ |

## 7. Limitation / điều CHƯA kiểm chứng

- **Click thật nút "▶ Dịch tự động" với session hợp lệ (case (b) trong yêu
  cầu) — CHƯA kiểm.** Lý do: không có tài khoản test, và việc click Start thật
  sẽ gọi Gemini dịch thật (đốt quota) — bị cấm rõ trong ràng buộc giao việc.
  Đã verify logic qua đường khác: code nhánh "thành công" (`d.ok === true`)
  hoàn toàn không đổi so với trước patch — patch chỉ thêm nhánh xử lý khi
  `d.ok === false && error === 'Unauthorized'`; nhánh thành công/khác lỗi giữ
  nguyên hành vi cũ.
- Không verify được bằng cách bấm nút thật trong trình duyệt khi session
  không hợp lệ, vì ngay khi mở trang với session không hợp lệ, trang đã tự
  chuyển về `login.html` trước khi có thể bấm gì (đây chính là hành vi mong
  muốn của fix — "chặn ở cổng vào" nên nút không còn cơ hội hiện "Unauthorized"
  trong trường hợp session hỏng từ đầu). Đã bù bằng unit test Node chạy trực
  tiếp đoạn script thật trong file (mục 6, dòng "Fallback") để xác nhận 3 hàm
  `psAutoTranslateStart/Stop/FetchStatus` xử lý đúng cho trường hợp session
  hết hạn *giữa lúc* đang mở tab (sau khi đã qua được kiểm tra lúc mở trang).
- Chưa kiểm trên VPS/production — theo đúng quy tắc "local là bản chính",
  chỉ test local.

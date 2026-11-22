---
name: dich-thuat-debug
description: Debug và QA luồng Dịch Thuật của Đạo Ảnh (dịch ID Person, Place, Nexus, T50 Kinh, tab 7075 lệch Hán, Xác Minh tên Việt). Dùng khi người dùng báo lỗi nút Dịch, lưu Hán/tên Việt không đổi, tab mất/ẩn, ID không tìm thấy, hoặc hỏi "ID này dịch được chưa". Skill tự tra cấu trúc route, bảng DB, tab và quy trình đã kiểm chứng để debug mà không cần người dùng dán lại chi tiết. Use when the user reports a translation button error, a Hán/Việt save that does not persist, a missing tab, a 422/identity failure, or asks whether an ID can be translated.
---

# Dịch Thuật — Debug và QA

Skill này gom các bước đã QA/debug thành công trong dự án. Mục tiêu: khi có lỗi
thuộc luồng dịch, tự đi đúng đường thay vì hỏi lại từ đầu.

Nguồn đối chiếu: `AGENTS.md` (§21, §22), `docs/process/ORCA_WORKFLOW.md`,
`.claude/skills/dila-accuracy-check/SKILL.md`. Các thông tin dưới đây đều đã đo
trên máy này; khi có mâu thuẫn, ưu tiên đọc lại code/DB thật.

## 1. Bản đồ hệ thống

| Thành phần | Vị trí | Ghi chú |
|---|---|---|
| Gateway (static + proxy) | `local_gateway.py`, cổng 8080 | Trang admin đi qua 8080, API proxy sang 5000 |
| Server chính | `app.py`, cổng 5000 | Toàn bộ route admin/API |
| Đăng nhập | `server.py`, cổng 5001 | `/daoanh/login.html`. Không tự đăng nhập hộ người dùng |
| DB | `data/lineage.db` (SQLite) | Chỉ đọc bằng `mode=ro`, xem mục 4 |
| Trang dịch | `admin/translation_progress.html#t50` | Các tab: Dịch Nexus, T50 Kinh, Catalog, Dịch ID Person, Dịch ID Place |
| Trang tên Việt | `admin/namevimap.html` | Tab Xác Minh (xcm), tab "7075" (lệch Hán), tab Xác minh tác giả |
| Trang Person | `admin/person.html?id=A…` | Sửa tên Việt, nút DỊCH THÔ, AI Dịch DILA |
| Trang Place | `admin/placevn.html?id=PL…` | Sửa địa danh |
| Cổng dịch người | `scripts/t167_gateway.py` | `FORBIDDEN_TRANSLATE_PROVIDERS={'groq','gemini'}`; chỉ Codex |
| Cổng danh tính | `canonical_lock.py` (`_check_canonical_invention`) | HARD khi có LOCKED, WARN khi không; trả 422 `identity_failed` |
| Ghi tên Việt | `person_name_writer.py` (`set_person_name_vi`) | Điểm ghi duy nhất cho tên người |

Bảng liên quan: `people` (name_zh, name_vi; nguồn chuẩn tên người), `vn_person_authority`
(name_vi, status, superseded_by), `name_vi_map` (name_vi, name_vi_final, approved_by),
`people_name_vi_history`, `person_hanviet_debug`, `namevi_map_places` (name_zh, name_vi,
vn_name_status), `places_dila` (name_zh gốc DILA), `codex_place_name`, `ai_place_name`,
`translation_runs` (lỗi dịch), `ttl_v2_source_records` (XML DILA gốc).

Route chính (đã xác minh):
- `POST /daoanh/api/person/<ID>/dila_translate` — dịch người bằng Codex (nút "Dịch ngay").
- `GET  /daoanh/api/admin/dila_translate_errors?limit=&offset=` — danh sách lỗi dịch.
- `GET  /daoanh/api/admin/namevi-map-places/lech?page&per_page&q&hide_pass` — tab 7075.
- `POST /daoanh/api/admin/namevi-map-places/zh-fix` — lưu chữ Hán tab 7075.
- `POST /daoanh/api/places/vi-map/<ID>/edit` và `/approve` — sửa và Pass tên địa danh.
- `GET  /daoanh/api/admin/namevi/flag-list?mode=xcm&q=` — tab Xác Minh.
- `POST /api/admin/namevi-map/xcm-confirm` — nút Cùng người.
- `POST /daoanh/api/admin/person/<ID>/name_vi` — lưu tên người trên trang Person.

## 2. Quy trình debug (theo thứ tự)

1. **Xác định tab, route, ID.** Hỏi lại ID cụ thể nếu chưa có (ví dụ PL000000000014 hoặc A000108).
2. **Tái hiện trên trang thật** (trình duyệt Browser, tab `seed`, trang 8080).
   - Nếu bị đẩy sang `login.html`: dừng, báo người dùng đăng nhập trong tab. Không nhập thông tin đăng nhập.
   - Dùng `find`/`read_page` để lấy ref. Ref cũ sẽ báo "stale" sau khi bảng vẽ lại: lấy lại ref.
   - Ô tìm kiếm có debounce: công cụ gõ phím có thể không phát sự kiện `input`. Khi cần, gửi đúng sự kiện `input` bằng JS (đây là thao tác tương đương người dùng gõ, không phải JS xác nhận kết quả).
3. **Đọc network log và body lỗi** (`read_network_requests`, sau đó `requestId` để lấy body). Status code cho biết lớp lỗi:
   - 403: chưa đăng nhập hoặc token sai.
   - 404: sai route hoặc route bị đổi tên (kiểm tra `app.py` có hai bản `/api/...` và `/daoanh/api/...` không).
   - 422 `identity_failed`: bị cổng danh tính T166 chặn, dữ liệu KHÔNG được ghi (xem bảng mục 3).
   - 500: đọc `logs/app-5000-err.log` (xem mục 5).
4. **Đối chiếu DB** (chỉ đọc). Xem mục 4.
5. **Phân loại** trước khi sửa: (a) lỗi code/route, (b) lỗi dữ liệu, (c) cổng chặn có chủ đích (không phải bug), (d) lỗi hiển thị (DB đúng nhưng UI cũ).
6. **Sửa trong worktree** (mục 6). Không sửa trực tiếp cây chính.
7. **Kiểm chứng bằng click thật** (mục 7). Không dùng JS inject để xác nhận.
8. **Tích hợp** qua `scripts/wt_integrate.py`, sau QA.

## 3. Bảng lỗi đã gặp và nguyên nhân đã xác minh

| Triệu chứng | Nguyên nhân đã xác minh | Cách xử lý |
|---|---|---|
| Dịch người báo 422 `identity_failed` với `CANONICAL_INVENTION` | Cổng T166 chặn tên người không có trong authority (ví dụ Phương Hội, Bạch Vân, Bảo Ninh, 2026-11-22). Đây là chặn có chủ đích, DB không bị ghi | Không coi là bug code. Chờ quyết định Admin HARD hay WARN; nếu cần, đề xuất theo mẫu quyết định |
| Dịch "Dịch ngay" chạy vài phút rồi báo lỗi timeout | Codex CLI chậm; thông báo nêu timeout 300 giây | Bấm "Thử lại". Nếu lặp nhiều ID liên tiếp, kiểm tra tiến trình `codex.exe` |
| Lưu chữ Hán tab 7075 không đổi DB | Hai khả năng: request không tới server (trình duyệt cũ, chưa Ctrl+F5), hoặc giao diện không tải lại sau lưu. Agent không tái hiện được lỗi trên code hiện tại (2026-11-22) | Yêu cầu người dùng mở F12 Network khi lưu lại, rồi kiểm tra `zh-fix` có xuất hiện không |
| Tab "7075" biến mất sau khi bấm Xác minh tác giả | Thanh tab có `overflow:hidden`, khi có nhiều tab thì nút "7075" bị cắt. Đã tái hiện, chưa sửa (2026-11-22) | Sửa CSS thanh tab, không đổi logic tab |
| Tìm ID trong Xác Minh báo "không tìm thấy" | Tab Xác Minh chỉ liệt kê ID có xung đột (`va.name_vi != p.name_vi`). ID đã khớp không hiện. Đã tích hợp thông báo rõ (2026-11-21) | Không phải lỗi tìm kiếm |
| Tab 7075 hiện cả dòng đã Pass | Trước đây không có cờ lọc. Đã thêm `hide_pass` mặc định 1 (2026-11-22) | Bỏ tick "Ẩn đã Pass" để xem lại |
| Lưu tên người trên trang Person không đổi | Đã sửa: toàn bộ ghi tên đi qua `set_person_name_vi` (2026-11-20) | Nếu tái diễn, kiểm `person_name_writer.py` và `vn_person_authority` |
| Nút Cùng người ghi tên sai | Ưu tiên `people.name_vi`, chỉ dùng tên TTL khi người đó chưa có tên (2026-11-20) | Kiểm `name_vi_final` trong `name_vi_map` |
| Phân trang Xác Minh hiện số trang cũ | Race condition: hai request trả về không đúng thứ tự trong `xcmLoad` | Task `task_3a5923dc`, chưa sửa |
| API trả 500 thoáng qua trên flag-list | Chưa tái hiện được; lần gọi lại trả 200 (2026-11-20) | Ghi lại thời điểm, kiểm log |
| Trang tiến độ dịch có chữ "Gemini" trong tiêu đề | Chữ hiển thị cũ, không phải provider của tab Person (đã kiểm: Dịch ngay gọi `/dila_translate`, thông báo lỗi nói Codex CLI) | Không coi là lỗi provider. Nếu cần, đổi chữ tiêu đề |

## 4. Đối chiếu DB an toàn

- Đọc bằng `sqlite3.connect('file:<đường dẫn>?mode=ro', uri=True)`. Không bao giờ mở ở chế độ ghi.
- Hook của dự án chặn lệnh Bash/PowerShell có đường dẫn cây chính khi nhìn thấy từ khóa ghi/git. Khi bị chặn, không lách hook. Thay vào đó: đọc qua API đã đăng nhập, hoặc đọc trong worktree có sẵn dữ liệu, hoặc nhờ người dùng chạy.
- Luôn so sánh trước/sau khi lưu bằng cùng một truy vấn.
- Với tab 7075, logic lọc giống hệt API: `m.name_zh IS NOT NULL AND m.name_zh <> p.name_zh`, và `vn_name_status IS NOT 'reviewed'` khi ẩn Pass.
- Pass (nút ✓ Pass) đặt `namevi_map_places.vn_name_status = 'reviewed'`.

## 5. Log và khởi động lại server

- Log: `logs/app-5000.log` (stdout), `logs/app-5000-err.log` (werkzeug access + traceback). Access log chỉ có dòng request, không có body.
- Trên Windows có thể có nhiều tiến trình `app.py` cùng bind cổng 5000 (SO_REUSEADDR). Requests bị chia cho bản cũ. Khi khởi động lại:
  1. Liệt kê tiến trình có `app.py` trong CommandLine, không tính gateway.
  2. Dừng hết, rồi khởi động đúng một tiến trình: `python -X utf8 app.py` với WorkingDirectory `daoanh`, stdout/stderr vào `logs/app-5000*.log`.
  3. Kiểm `Get-NetTCPConnection -LocalPort 5000 -State Listen` chỉ còn một PID.
- Đừng dừng tiến trình không thuộc phiên của mình (ví dụ tiến trình thử từ phiên khác) khi chưa hỏi người dùng.

## 6. Làm việc an toàn (bắt buộc)

- Mọi thay đổi code chạy trong worktree riêng: `git worktree add <đường dẫn> -b wt/<tên>` từ thư mục `visjs-app`.
- Commit trong worktree. Không `git add -A`. Kiểm `git diff --cached --name-only` trước khi commit.
- Tích hợp: `python -X utf8 Dai_Tang_Kinh/daoanh/scripts/wt_integrate.py wt/<tên>` chạy từ `visjs-app`. Tên nhánh phải là `wt/<tên>` hoặc `t<số>-<mô tả>`.
- Sau khi sửa `app.py`, khởi động lại server (mục 5). Sửa HTML tĩnh thì chỉ cần tải lại trang.
- Không `git reset --hard`, `git stash`, `git checkout --`, `git restore` trên bất kỳ cây nào.
- Không ghi DB thật khi chỉ đang kiểm tra. Ghi thật chỉ khi người dùng yêu cầu rõ cho ID cụ thể.
- Với tên Việt: mọi ghi đi qua `set_person_name_vi` (người) hoặc tương đương (địa danh). Không UPDATE trực tiếp.
- Với dịch người: chỉ Codex. Groq và Gemini không được dùng cho bản dịch lưu cache (AGENTS §22). Kết quả OpenRouter chỉ dùng để phân loại pass/fail, không ghi vào `translation_cache`.

## 7. Kiểm chứng (theo bug verify protocol)

- Click thật trên trang, chụp screenshot trước và sau, ghi network log (URL, method, status, body).
- Đọc DB trước/sau bằng chế độ chỉ đọc. Chỉ báo DONE khi cả ba khớp: UI, network, DB.
- Không dùng JS inject để xác nhận kết quả. JS chỉ dùng để gửi sự kiện `input` hoặc đọc DOM khi cần định vị phần tử.
- Nếu không tái hiện được lỗi, báo rõ đã thử gì và loại trừ gì. Không báo DONE.
- Khi báo DONE, gọi `scripts/notify_done.ps1` (AGENTS §20).

## 8. Kiểm trả lời câu hỏi "ID này dịch được chưa?"

1. Xác định loại ID: `A…` là người (tab Dịch ID Person), `PL…` là địa danh (tab Dịch ID Place).
2. Tab Person hiện không lọc theo trạng thái Pass; mỗi dòng có "Dịch ngay".
3. Tab 7075 không có nút dịch. Muốn dịch địa danh đã Pass, kiểm tra tab Dịch ID Place trước khi trả lời (chưa kiểm xong ở 2026-11-22).
4. Trả lời kèm kết quả thực: chạy thử một ID, ghi status và body. Đừng chạy thử hàng loạt khi chưa được yêu cầu.

## 9. Việc chưa làm, cần hỏi trước khi làm

- Quyết định HARD hay WARN cho cổng danh tính T166.
- Thêm nút dịch cho tab 7075 (nếu cần).
- Sửa CSS tab bị cắt, sửa race phân trang `xcmLoad`.
- Kiểm xác thực cho `namevi-map/approve` (route không kiểm session token, có sẵn từ trước).

# T50 — Ẩn ID đã Đủ Trường (tab Person) + xác nhận model dịch (Codex)

Worktree: `wt/t50-person-hide-done-v2` (từ HEAD cây chính `7f59de50`, KHÔNG sửa cây
chính). Chưa tích hợp — chờ Admin duyệt qua `scripts/wt_integrate.py`.

## 1. UX — Ẩn ID đã "Đủ Trường" trong tab Dịch ID Person

**Trạng thái trước khi làm:** cây chính (`truyen-dang-the-pho-clean`, HEAD
`7f59de50`) **CHƯA có** checkbox này. Tính năng từng được code ở nhánh/worktree
`wt/bugfix-t50-person-translate-json` (commit `e9ed4d3c`, amend của `fd3d8499`)
nhưng **chưa tích hợp** — lần tích hợp trước fail vì ổ E: hết dung lượng. Xác
minh bằng git:
- `git merge-base --is-ancestor e9ed4d3c HEAD` → NOT_ANCESTOR.
- `admin/translation_progress.html` không có commit nào chạm vào giữa
  `0b51a4aa` (base của nhánh cũ) và HEAD hiện tại (`git log 0b51a4aa..HEAD --
  admin/translation_progress.html` → rỗng) ⇒ file ở HEAD **byte-identical**
  với bản ở `0b51a4aa`, nên patch của `e9ed4d3c` áp lại y nguyên không conflict.

**Việc đã làm:** tạo worktree mới `wt/t50-person-hide-done-v2` từ HEAD cây
chính bằng `scripts/wt_new.py` (đúng quy trình AGENTS §21), patch lại ĐÚNG 3
hunk gốc của `e9ed4d3c` vào `admin/translation_progress.html` bằng anchor-based
Edit (không ghi đè toàn file):
1. Thêm `<label><input type="checkbox" id="ps-hide-done" checked ...></label>`
   vào toolbar (mặc định tick).
2. `psLoadList()`: lọc `items` theo `!it.dila_card_done` khi checkbox tick,
   đếm `hiddenDoneCount`, nối ghi chú "— đã ẩn N dòng Đủ Trường..." vào
   `#ps-count`.
3. `psRenderRows(items, hiddenDoneCount)`: khi toàn bộ trang bị ẩn, hiện thông
   báo rõ lý do thay vì "Không có dữ liệu".

Verify: `git diff e9ed4d3c -- admin/translation_progress.html` (so với file đã
patch trong worktree) → **rỗng** — khớp 100% với bản đã viết trước đó.

Commit: `bbdd48b0` trên `wt/t50-person-hide-done-v2`
(`feat(t50): checkbox an ID da Du Truong trong tab Dich ID Person`).
Chỉ 1 file đổi: `admin/translation_progress.html` (+26/-5). Không đổi
DB/API/`app.py`/`local_gateway.py`.

### Bằng chứng UI (click thật, không inject JS)

- **BEFORE** (cây chính, `http://127.0.0.1:8080/...#t50` → tab "Dịch ID
  Person"): không có checkbox; 3 dòng đầu A000001–A000003 đều hiện
  "✓ Đủ trường" chiếm chỗ bảng.
- **AFTER**: dựng gateway TEST TẠM trong worktree (`local_gateway.py`, đổi
  `GATEWAY_PORT` 8080→8091 CHỈ để test, revert ngay sau khi xong — không nằm
  trong commit cuối), proxy API sang đúng backend thật đang chạy (port
  5000/5001, không đụng DB, không copy 1.8GB DB). Mở
  `http://127.0.0.1:8091/...#t50` → tab Person:
  - Checkbox hiện, tick sẵn; dòng đếm: "49.490 dòng — đã ẩn 10 dòng Đủ Trường
    trên trang này"; bảng bắt đầu từ A000007 (bỏ qua A000001–A000006,
    A000011–A000014 vì `dila_card_done=true`).
  - Click bỏ tick checkbox (real click, `coordinate [32,391]`) → bảng hiện lại
    đầy đủ từ A000001, dòng đếm trở về "49.490 dòng" (không ghi chú ẩn).
  - Network log (`read_network_requests`): `GET
    http://127.0.0.1:8091/daoanh/api/dila/persons?limit=50&offset=0&status=all`
    → 200 OK, cùng dữ liệu thật với bản 8080 (field `dila_card_done` có thật
    trong response, không phải suy đoán).
- Dọn dẹp: dừng tiến trình test 8091, sửa `local_gateway.py` về
  `GATEWAY_PORT = 8080` nguyên trạng (manual edit, không dùng
  `git checkout --` vì bị guard chặn lệnh git phá hủy). `git status --short`
  trong worktree sau cùng: sạch, chỉ còn commit `bbdd48b0`.

## 2. Xác nhận model dịch — nút "Bắt đầu dịch" (tab Person)

### Trace code (xác nhận bằng đọc source, không suy đoán)

1. UI: `admin/translation_progress.html` — nút `<button
   onclick="psStartTranslation()">▶ Bắt đầu dịch</button>` (dòng 473) →
   `psStartTranslation()` (dòng 1663) → `psProcessNext()` (dòng 1694) →
   `fetch(API + '/daoanh/api/person/' + id + '/dila_translate', {method:
   'POST', ...})` (dòng 1712, lặp lại khi retry rate-limit ở dòng 1725). Nút
   "Dịch ngay" từng dòng (`psTranslateOne`, dòng ~1594) gọi **cùng** endpoint.
   Toàn bộ fetch liên quan Person trong file này chỉ trỏ tới
   `/daoanh/api/person/<id>/dila_translate` — không còn endpoint `/translate`
   cũ nào cho tab Person.
2. Route Flask: `app.py:22259
   @app.route('/daoanh/api/person/<person_id>/dila_translate', methods=['GET',
   'POST'])` → `api_person_dila_translate`. Nhánh dịch thật (cache miss hoặc
   `force=1`), `app.py:22423`:
   `res = _t167.translate_prompt('person', prompt, f'dila:{person_id}',
   'codex', timeout=300)` — provider **hard-code 'codex'**. Không có nhánh
   Groq/Gemini nào khác trong route này (đọc toàn bộ hàm `app.py:22259-22499`).
   `model_id = res['provenance']['model_id']` (dòng 22432), trả về trong JSON
   ở response thành công (`app.py:22492 "model_id": model_id`).
3. Cổng: `scripts/t167_gateway.py:253-257` —
   `PROVIDERS = {'codex': {'call': _call_codex, 'model_id': lambda:
   'codex-cli'}, 'groq': {...}, 'gemini': {...}}`. Với provider `'codex'`,
   `model_id` luôn là chuỗi cố định `"codex-cli"`. `_call_codex`
   (dòng 167-191) gọi thật `subprocess.run([codex_exe, 'exec', '--sandbox',
   'read-only', '-o', out_file, '-'], ...)` — xác nhận CLI `codex` có cài trên
   máy (`codex-cli 0.167.0`, `where codex` → npm global).
4. `git merge-base --is-ancestor 5b972208 HEAD` → **YES** — commit "api_person_
   dila_translate qua cong (Codex); bo Groq/Gemini" đã nằm trong cây chính
   hiện tại; `git diff --stat` cây chính cho `app.py`/`t167_gateway.py` →
   rỗng (không có sửa uncommitted nào khác lệch HEAD).
5. Quá trình chạy app.py (PID 25764, port 5000) **start lúc 2026-11-13
   11:20:44**, SAU commit HEAD hiện tại (2026-11-13 10:58:44) và sau
   `5b972208` (2026-11-12 17:19:13) ⇒ tiến trình đang chạy chắc chắn nạp đúng
   code Codex-only, không phải bản cũ Groq/qwen còn trong RAM.

**Kết luận code-level: route `/daoanh/api/person/<id>/dila_translate` (nút
"Bắt đầu dịch" VÀ "Dịch ngay" tab Person) chỉ gọi Codex, không có đường
Groq/Gemini nào trong route này.**

### Gọi thật 1 lần (đúng giới hạn Admin cho phép)

Đã gọi **đúng 1 lần**:
`POST http://127.0.0.1:8080/daoanh/api/person/A000005/dila_translate?force=1`
(qua gateway 8080, A000005 vốn đã cache/done nên phải thêm `force=1` để ép
dịch lại thật — không có `force` sẽ chỉ trả bản cache, không gọi Codex, không
có `model_id` trong JSON theo đúng code đã đọc ở trên).

**Kết quả: KHÔNG lấy được `model_id` qua JSON — lý do xác định được, không
phải lỗi Codex:**

- Client nhận `HTTP 500` (trang lỗi HTML mặc định của Flask) sau đúng
  **60.12s**.
- Nguyên nhân: `local_gateway.py` (bản HIỆN TẠI trên cây chính, CHƯA có fix
  từ `e9ed4d3c`) có `timeout=60` cứng trong `requests.request(...)` của hàm
  `proxy()`, trong khi `app.py` cho Codex tới `timeout=300`. Gateway bỏ cuộc ở
  giây 60, ném `requests.exceptions.ReadTimeout` — hàm `proxy()` chỉ bắt
  `ConnectionError` (không bắt `Timeout`) nên exception này lọt lên, Flask
  của `local_gateway.py` tự trả trang lỗi HTML mặc định — **đây đúng là bug
  đã mô tả trong message của commit `e9ed4d3c`/`fd3d8499`** (chưa tích hợp),
  tái hiện được bằng dữ liệu thật.
- Theo dõi `translation_cache` (đọc DB, không ghi) nhiều lần trong hơn 5 phút
  sau đó: dòng mới nhất cho `entity_id='A000005', source_type='dila_card'`
  vẫn là `id=1899, model_id='qwen/qwen3.8-27b', updated_at=2026-11-12T17:15:33`
  (dịch bằng Groq/qwen, **4 phút trước** commit chuyển Codex `5b972208`) —
  không có dòng mới nào được ghi. Vì request đã bị gateway cắt kết nối ở giây
  60, tôi **không có cách xác định chắc chắn** backend `app.py` (thread riêng,
  không phụ thuộc kết nối gateway) sau đó đã: (a) chạy `codex` thật nhưng
  JSON không đạt validate → trả 422, **không ghi cache** (đúng code
  `app.py:22427-22430`), (b) lỗi runtime khác trước khi tới bước ghi cache,
  hoặc (c) không chạy được do thread bị ảnh hưởng khi socket gateway đóng.
  Không thấy tiến trình `codex` nào đang chạy tại các lần kiểm tra.
- **Theo đúng giới hạn Admin ("chỉ gọi 1 lần")**, tôi KHÔNG gọi lại lần 2 (kể
  cả gọi trực tiếp cổng 5000) để tránh tốn thêm 1 lượt Codex. Vì vậy **không
  có bằng chứng JSON thật `"model_id":"codex-cli"` từ phiên làm việc này** —
  chỉ có bằng chứng code-level (mục trên) rất chắc chắn nhưng chưa phải bằng
  chứng runtime trọn vẹn như Admin yêu cầu.

### Phát hiện phụ (ngoài yêu cầu, nên báo)

Cache cũ của các ID đã "Đủ Trường" trước ngày 2026-11-12 (vd. A000005,
`updated_at=2026-11-12T17:15:33`, chỉ 4 phút trước khi đổi sang Codex) vẫn
đang **mang `model_id='qwen/qwen3.8-27b'` (Groq)** và được UI hiển thị y
nguyên là "✓ Đủ trường"/"✓ Đã dịch đầy đủ" — route chỉ dùng Codex cho bản DỊCH
MỚI, không tự động dịch lại các bản cache cũ bằng Groq. Không phải bug của
route (đúng thiết kế cache), nhưng Admin có thể muốn biết nếu mục tiêu là
"toàn bộ nội dung hiển thị phải do Codex dịch" — cần một đợt `force` lại các
ID cache trước `5b972208` nếu muốn.

### Đường Groq/Gemini khác còn tồn tại (KHÔNG thuộc trang/nút này)

`app.py` vẫn còn các hàm `_call_gemini` (dòng 3493, thật ra gọi
`_t167.PROVIDERS['groq']['call']`, dùng cho tóm tắt/giải thích — không phải
dịch) và `_t73_call_gemini` (dòng 21582, dùng trong route T447
`/daoanh/api/admin/translate/retranslate` ở dòng ~22630) — nhưng đã kiểm
(mục Trace code bước 1) **không có fetch nào trong `admin/translation_progress.html`
gọi tới các route đó** từ nút trong tab Person. Ngoài phạm vi yêu cầu này nên
chỉ ghi nhận, không sửa.

## Chưa kiểm chứng / cần Admin quyết định

1. **Chưa có bằng chứng JSON runtime `model_id` thật** cho 1 lần dịch mới (do
   bug gateway timeout chặn response, xem trên). Đề xuất 1 trong 2 hướng —
   **cần Admin chọn trước khi gọi thêm**:
   - (a) Tích hợp fix timeout gateway từ `wt/bugfix-t50-person-translate-json`
     (hoặc port riêng phần `local_gateway.py` timeout 60→320s) qua
     `scripts/wt_integrate.py`, rồi gọi lại 1 lần cho ID khác (ID mới, chưa
     "Đủ Trường", để chắc chắn có dịch thật thay vì rơi vào nhánh cache).
   - (b) Gọi trực tiếp cổng 5000 (bỏ qua gateway 8080) với client timeout dài
     (>300s) — không cần sửa code, nhưng vẫn tốn 1 lượt Codex thật.
2. Không xác nhận được A000005 cụ thể có dịch lại thành công hay không (422
   hay lỗi khác) — chỉ biết chắc nó KHÔNG ghi cache mới.
3. Chưa restart lại server port 5000/5001/8080 — các tiến trình hiện tại vẫn
   nguyên trạng (không đụng để tránh ảnh hưởng phiên làm việc khác đang dùng
   chung).

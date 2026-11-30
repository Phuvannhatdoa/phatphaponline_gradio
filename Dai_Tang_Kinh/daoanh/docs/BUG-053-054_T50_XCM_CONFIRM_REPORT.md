# Audit / Bug Fix Report — BUG-053 (tab "Dịch ID Person" sau đổi Codex) + BUG-054 (namevimap "Xác Minh" xcm-confirm 404)

> Worktree: `wt/bug053-054-t50-xcm-verify` (`C:\Users\Nam Thien\.claude\worktrees\bug053-054-t50-xcm-verify`).
> KHÔNG ghi cây chính. KHÔNG ghi `data/lineage.db` thật (DB không có trong worktree —
> gitignore, 1.4GB). Tích hợp vào `truyen-dang-the-pho-clean` do điều phối quyết
> định qua `scripts/wt_integrate.py`, sau khi QA đạt.

## BUG-053 — translation_progress.html#t50, tab "Dịch ID Person": UI sau khi đổi route sang Codex (be80d674)

### 1. Vị trí audit

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| API endpoint | `POST /daoanh/api/person/<id>/dila_translate` — `app.py:22524` (`api_person_dila_translate`) |
| Resolver / logic lỗi | `app.py:22684-22752` — nhánh POST gọi `_t167.translate_prompt('person', ..., 'codex', ...)` |
| 422 identity_failed | `app.py:22748-22752` (identity check `t166['identity_status']=='failed'` — KHÔNG ghi cache) |
| 429 quota_exceeded | `app.py:22698-22703` (`_t50_auto_is_quota_error`) |
| Component / renderer | `admin/translation_progress.html` — `psTranslateOne()` (1654), `psProcessNext()` (1768), `psSequentialTranslate()` (1911) |

### 2. Root cause — ĐÃ XÁC MINH: KHÔNG có bug, code hiện tại đã đúng

- **Lớp kiểm tra:** resolver (backend) + renderer (frontend) — kết luận: cả hai đã khớp nhau theo đúng tài liệu.
- Commit `be80d674` (2026-11-17) đổi `translate_han_vi`, `api_relation_translate`,
  `api_translate_passage`, `api_person_translate` (route `/translate`, chỉ `bio`)
  sang Codex qua `_t167_codex_text()`. Route `/dila_translate` (route tab này
  THẬT SỰ gọi, xem BUG-052) **không bị đổi trực tiếp** trong commit đó, nhưng đã
  dùng cổng T167/Codex từ trước (dòng 22695, không qua `_t167_codex_text`/
  `_t73_call_gemini`) — xác nhận bằng `git show be80d674` (chỉ sửa 69 dòng, không
  đụng `api_person_dila_translate`).
- 422 `identity_failed` (dòng 22748) và 429 `quota_exceeded` (dòng 22700) là 2
  nhánh lỗi **được backend cố ý thiết kế** (comment ngay trong code, sửa
  2026-11-15 "bước 3") — không phải lỗi phát sinh từ việc đổi Codex.
- Đối chiếu 3 ID batch test của Admin (A000076, A000084, A000096) với
  `translation_cache` thật (đọc, KHÔNG ghi):
  - A000076, A000084: **không có row nào** trong `translation_cache` (source_type=
    'dila_card') — đúng với thiết kế: cả 422 và 429 đều **không ghi cache**
    (dòng 22706 chỉ chạy khi `write_allowed`; nhánh 422/429 return sớm, không
    tới `_t165_write_cache`).
  - A000096: có 1 row (`id=2141`, `status='auto'`, `identity_status=
    'review_required'`) — khác `failed`, nên KHÔNG bị chặn 422, được ghi cache
    bình thường (đây là ID thứ 3 "thành công có WARN", không phải 1 trong 2 mã
    lỗi admin liệt kê).
- Đối chiếu frontend 3 hàm gọi `/dila_translate`:
  - `psProcessNext()` dòng 1793-1801: `error_type==='quota_exceeded'` → dừng
    NGAY (`psAbortJob`, không retry) — đúng yêu cầu "429 phải dừng".
    `identity_failed` rơi vào nhánh `else if (!d.ok)` dòng 1811-1812 → log lỗi
    thật `d.error` ("Định danh không đạt, chưa lưu: ..."), tăng `error`/`consec`,
    dừng sau 3 lỗi liên tiếp (`PS_MAX_CONSECUTIVE_FAIL=3`, dòng 1824) — không bị
    hiểu nhầm thành "done".
  - `psSequentialTranslate()` dòng 1952-1953: `quota_exceeded`/`auto_running` →
    `break` dừng hẳn; mọi lỗi khác (gồm 422) → `fail++`, log "(bỏ qua)", đi tiếp
    — đúng comment thiết kế dòng 1907-1909 ("lỗi 422/502 ghi log rồi đi tiếp,
    dừng hẳn khi 429").
  - `psTranslateOne()` dòng 1673: `!d.ok` → `throw new Error(d.error...)` →
    `alert('Lỗi: ' + e.message)` hiện đúng message backend trả (không che giấu
    422 hay 429 sau 1 thông báo chung).
  - `psRenderRows()` (1572) chỉ dùng `dila_card_done`/`dila_card_cached`/
    `dila_card_missing` từ API list — không có cache row thì không có cách nào
    hiện nhầm "done" cho A000076/A000084.

### 3. Data/API contract trước → sau

Không đổi — đây là audit xác minh, không có patch nào áp dụng cho BUG-053.

### 4. Files changed

- Không file nào bị sửa cho BUG-053 (kết luận: code hiện tại đúng theo thiết kế).

### 5. Migration

Không áp dụng.

### 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| 429 quota_exceeded trong "Bắt đầu dịch" | `d.error_type='quota_exceeded'` | Dừng ngay, không tính thành "done" | `psAbortJob()` dừng, `_psJobStats.rateLimit++` | ✅ (đọc code, khớp comment thiết kế) |
| 422 identity_failed trong "Bắt đầu dịch" | `d.ok=false, error_type='identity_failed'` | Không "done", log lỗi thật, dừng sau 3 lỗi liên tiếp | Khớp dòng 1808-1827 | ✅ |
| 422/429 trong "Dịch Tuần Tự" | như trên | 422 bỏ qua tiếp tục; 429 dừng hẳn | Khớp dòng 1952-1964 | ✅ |
| DB thật A000076/A000084 (422/429, không ghi cache) | SELECT translation_cache | Không có row | Không có row (đã SELECT) | ✅ |
| DB thật A000096 (identity review_required, không phải failed) | SELECT translation_cache | Có row, `identity_status != 'failed'` | `identity_status='review_required'` | ✅ |

**Chưa làm được (giới hạn, không phải lỗi):** chưa click thật trên browser có
đăng nhập (không có `X-Session-Token` hợp lệ — route login yêu cầu email Gmail
admin thật, không có bypass dev; không tự đăng nhập hộ theo quy tắc "Testing the
user's own application" vì cần OTP email thật của Admin). Việc click xác nhận
trực quan (ảnh trước/sau theo "Bug browser verify protocol") cần Admin tự đăng
nhập hoặc giao cho `daoanh-qa` nếu agent đó có token sẵn.

### 7. Limitation còn lại

- Không phát hiện bug code cho BUG-053 — kết luận dựa trên đọc source + đối
  chiếu DB thật (read-only), chưa có ảnh chụp click thật qua UI đã đăng nhập.
- Nếu Admin vẫn thấy UI hiển thị sai khi tự click thật, cần mô tả **chính xác
  trạng thái sai** (ảnh chụp + network response) — khả năng cao là lỗi khác
  ngoài 3 hàm đã audit (ví dụ cache trình duyệt cũ, chưa F5 sau khi đổi commit).

---

## BUG-054 — admin/namevimap.html, tab "Xác Minh": click "✓ Cùng người" → "Lỗi kết nối: Unexpected token '<' ..."

### 1. Vị trí audit

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Frontend gọi | `admin/namevimap.html:2260` — `xcmPassFlag()` → `fetch(API + '/api/admin/namevi-map/xcm-confirm', {method:'POST', body:{dila_id, ttl_name_vi}})` |
| Backend (TRƯỚC fix) | **Không tồn tại** — `app.py` chỉ có `/api/admin/namevi-map/xcm-stats` (GET, dòng 16955), không có `xcm-confirm` nào, ở bất kỳ commit nào trong lịch sử (`git log --all -S"xcm-confirm" -- app.py` → rỗng) |
| Schema liên quan | `name_vi_map` (`UNIQUE(name_vi, name_zh)`), tiêu chí "Pass" dùng ở `xcm-stats` (app.py:16964-16967) và `flag-list?mode=xcm` (app.py:17360-17369): `approved_by='admin' AND name_vi_final NOT NULL/''/'—'` |

### 2. Root cause — ĐÃ XÁC MINH bằng request thật

- **Lớp gây lỗi: API contract** — frontend gọi 1 endpoint mà backend **chưa từng
  implement**. Không phải lỗi gateway/proxy, không phải lỗi auth.
- Bằng chứng (curl thật, không giả lập):
  ```
  POST http://127.0.0.1:8080/daoanh/api/admin/namevi-map/xcm-confirm
  → HTTP 404, Content-Type: text/html
  <!doctype html>
  <html lang=en>
  <title>404 Not Found</title>
  <h1>Not Found</h1>
  <p>The requested URL was not found on the server...
  ```
  So sánh route có thật cùng nhóm (`xcm-stats`, GET):
  ```
  GET http://127.0.0.1:8080/daoanh/api/admin/namevi-map/xcm-stats
  → HTTP 403, Content-Type: application/json
  {"error":"Unauthorized","ok":false}
  ```
  → xác nhận route thiếu, không phải lỗi auth/proxy (route có thật trả JSON kể cả khi token sai).
- `fetch().json()` trên body `<!doctype html>...` ném đúng lỗi admin báo:
  `Unexpected token '<', "<!doctype "... is not valid JSON` — khớp 100% báo cáo gốc.
- Lịch sử: `xcmPassFlag()` được thêm ở commit `b46f81b8` (trước `a4397c2a`); route
  backend **chưa bao giờ được viết** — không phải do xoá nhầm trong refactor nào.

### 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| `POST /api/admin/namevi-map/xcm-confirm` | 404 (route không tồn tại) | 200 `{"success": true, "dila_id", "name_vi_final"}` khi hợp lệ; 400 thiếu param; 403 chưa đăng nhập |
| Ghi DB | — | `name_vi_map.name_vi_final` + `approved_by='admin'` + `approved_at` — **CHỈ 2 cột đó**, giữ nguyên `name_vi`/`name_zh` của row hiện có (đúng comment gốc frontend "không thay name_vi, tránh UNIQUE conflict"); **không** sync `people.name_vi` (khác hẳn `/update`) |

### 4. Files changed (trong worktree `wt/bug053-054-t50-xcm-verify`)

- `daoanh/app.py` — thêm route `admin_namevi_xcm_confirm()` (POST
  `/api/admin/namevi-map/xcm-confirm` + `/daoanh/...`), ngay sau `xcm-stats`
  (dòng ~16976). Không sửa route nào khác, không xoá code Groq/Gemini/Claude.
- `daoanh/tests/test_bug054_xcm_confirm.py` (mới) — test cô lập (Flask blueprint
  + sqlite tempfile, cùng pattern `tests/test_t233_codex_namevi.py` đã có trong
  repo), KHÔNG đụng `data/lineage.db` thật.
- `daoanh/docs/BUG-053-054_T50_XCM_CONFIRM_REPORT.md` — báo cáo này.

### 5. Migration / DB

- Route mới KHÔNG cần migration schema — `name_vi_map.name_vi_final`/
  `approved_by`/`approved_at` đã tồn tại sẵn (cùng cột `/update` đang dùng).
- Chưa chạy trên `data/lineage.db` thật (không có trong worktree — gitignore,
  1.4GB, và task yêu cầu không ghi DB thật nếu chưa xác nhận). Test chạy trên
  sqlite tempfile mô phỏng đúng schema thật (`UNIQUE(name_vi, name_zh)` +
  đủ cột).
- Rollback nếu tích hợp: xoá route (revert commit) — route mới không đổi cột
  nào đã có, không cần revert dữ liệu riêng; chỉ hàng nào Admin bấm "✓ Cùng
  người" sau khi tích hợp mới có `approved_by/approved_at/name_vi_final` mới —
  revert = `UPDATE name_vi_map SET approved_by=NULL, approved_at=NULL,
  name_vi_final=NULL WHERE id IN (...)` nếu cần, kèm log các `id` đã ghi.

### 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Reproduce lỗi gốc (trước fix) | `curl -X POST .../xcm-confirm` trên server thật đang chạy | 404 HTML | 404 HTML, body khớp | ✅ (xác nhận đúng bug) |
| So sánh route có thật | `curl GET .../xcm-stats` (token sai) | 403 JSON (không phải 404) | 403 JSON `{"error":"Unauthorized"}` | ✅ |
| Thiếu `dila_id`/`ttl_name_vi` | POST thiếu field | 400 `success:false` | `test_01_missing_params_400` PASS | ✅ |
| Không có token | POST không có `X-Session-Token` | 403 | `test_02_unauthorized_without_token` PASS | ✅ |
| Row đã tồn tại (case UPDATE) | dila_id có sẵn row `name_vi_map` | Chỉ `name_vi_final/approved_by/approved_at` đổi; `name_vi`/`name_zh` GIỮ NGUYÊN | `test_03_existing_row_updates_only_name_vi_final` PASS | ✅ |
| Row chưa tồn tại (case INSERT) | dila_id chưa có trong `name_vi_map` | Insert mới, `name_vi_final` = ttl_name_vi | `test_04_new_row_inserted_when_absent` PASS | ✅ |
| Tiêu chí "Pass" ở xcm-stats/flag-list | Sau khi confirm | row thoả điều kiện `approved_by='admin' AND name_vi_final NOT NULL/''/'—'` | `test_05_meets_xcm_stats_and_flaglist_pass_criteria` PASS | ✅ |
| Fallback: dila_id không có trong `people` (dữ liệu bất thường) | POST với `dila_id` lạ | Không 500, vẫn ghi được (`name_zh=NULL`) | `test_06_unknown_dila_id_still_inserts_with_null_name_zh` PASS | ✅ |
| `python -m py_compile app.py` | — | OK | OK | ✅ |

Lệnh chạy test: `python -m pytest tests/test_bug054_xcm_confirm.py -v` → **6/6 PASS**.

### 7. Limitation / việc còn lại

- **Chưa test end-to-end qua server thật đang chạy** (port 5000/8080) vì: (a)
  route mới chỉ có trong file `app.py` của **worktree**, server thật đang chạy
  từ file `app.py` của cây chính (chưa tích hợp); (b) `data/lineage.db` thật
  không có trong worktree (gitignore) nên không thể khởi chạy app.py worktree
  với DB thật tại chỗ; (c) task yêu cầu không ghi DB thật nếu chưa xác nhận —
  kể cả khi có DB, sẽ không tự ý POST ghi thật mà chưa hỏi.
- Việc còn lại: Admin/điều phối quyết định tích hợp qua `scripts/wt_integrate.py`
  (không phải debugger agent tự merge), sau đó cần Admin **tự đăng nhập thật**
  bấm "✓ Cùng người" 1 lần trên UI thật để `daoanh-qa` chụp ảnh/network log làm
  bằng chứng cuối (theo "Bug browser verify protocol") — bước này cần session
  token thật mà agent không có.
- Chưa chạy toàn bộ `npm run pipeline`/`tester:agent` (không bắt buộc theo
  prompt task, và sẽ cần DB thật cho một số check khác không liên quan 2 bug
  này) — chỉ chạy test mới + `py_compile` theo đúng scope BUG-054.

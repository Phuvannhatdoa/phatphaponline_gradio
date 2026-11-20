# Audit / Bug Fix Report — person.html "Sửa" không lưu được vào DB

> Bug: `http://127.0.0.1:8080/daoanh/admin/person.html?id=A001361` — bấm "✎ Sửa"
> trong khối "Bản dịch tiếng Việt (Phật học hàn lâm)" (DILA split), chỉnh field,
> bấm "💾 Lưu tất cả" → UI không báo lỗi nhưng DB không đổi, reload mất sửa.

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `translation_cache` (source_type='dila_card', entity_id=<person_id>), cột `translated_text` (JSON) |
| API đọc | `GET /daoanh/api/person/<id>/dila_translate` — `app.py:22834` |
| API lưu | `POST /daoanh/api/admin/person/<id>/dila_vi` — `app.py:24191` (`api_admin_save_person_dila_vi`) |
| Component / renderer | `admin/person.html` — `loadDilaExtra()` (~L780), `renderDilaSideBySide()` (~L187-205), `startDilaEdit()`/`saveDilaEdit()` (~L585-651) |
| Schema contract | GET response thiếu `translation_id` ở 2 nhánh fallback → frontend không capture được id để gửi lại khi lưu |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** API contract (thiếu field trong response) **+** resolver/backend (silent no-op báo success sai).
- **Nguyên nhân chính xác (2 lớp, cùng 1 chuỗi lỗi):**

  1. `GET /daoanh/api/person/<id>/dila_translate` có 4 nhánh trả JSON khi `request.method=='GET'`:
     nhánh cache khớp hash hiện tại (`existing`, L22917) có trả `translation_id`; nhưng 2 nhánh còn lại
     **dùng thực tế rất phổ biến** — "fallback: hash changed (source evolved)" (L22956-22971) và
     "last resort: invalidated" (L22972-22986) — **không trả `translation_id`** dù đã `SELECT id, translated_text ...`
     và có sẵn `fallback['id']`/`stale['id']`. Case A001361 rơi đúng nhánh fallback (rules/lock version đã đổi
     từ lúc dịch → `src_hash` hiện tại không khớp `existing`, nhưng vẫn còn bản dịch cũ theo `entity_id`).

     Bằng chứng (trước sửa, GET thật): `{"done":true,"from_cache":true,"missing_fields":[],"ok":true,"vi":{...}}` —
     **không có `translation_id`**.

  2. Frontend `admin/person.html:794` đọc `var tId = tv.ok ? tv.translation_id : null;` → `undefined`
     (vì key không tồn tại). `renderDilaSideBySide(..., tId)` → dòng 205:
     `if (tId !== undefined) _dilaTranslationId = tId || null;` — điều kiện sai nên biến module
     `_dilaTranslationId` giữ nguyên giá trị khởi tạo `null`.

  3. `saveDilaEdit()` (L624) gửi `payload = {translation_id: _dilaTranslationId}` = `translation_id: null`.

  4. `api_admin_save_person_dila_vi` (L24234): `if translation_id:` — khối DUY NHẤT ghi vào
     `translation_cache.translated_text` nằm trong `if` này. Khi `translation_id` falsy, khối này bị
     **bỏ qua hoàn toàn**. Đường ghi còn lại chỉ có `if 'bio_concise_vi' in updates: UPDATE people SET bio_vi=...`
     (L24267) — chỉ áp dụng cho đúng 1 field. Mọi field khác (`place_of_origin_vi`, `dynasty_vi`,
     `occupation_vi`, `works_tripitaka_vi`, …) **không có đường ghi nào** khi `translation_id` null.
     `conn.commit()` chạy (không đổi gì), route vẫn trả `{"ok": true, "status": "edited", "translation_id": null}`
     — **false-positive**: UI hiện "✓ Đã lưu" dù DB không đổi.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| `GET /dila_translate` (nhánh fallback hash-evolved) | `{"ok":true,"from_cache":true,"vi":{...},"missing_fields":[],"done":true}` — thiếu `translation_id` | `{"ok":true,"from_cache":true,"translation_id":2028,"vi":{...},...}` |
| `GET /dila_translate` (nhánh stale/invalidated) | thiếu `translation_id` | có `translation_id: stale['id']` |
| `POST /dila_vi` khi `translation_id` rỗng + field ngoài `bio_concise_vi` | `200 {"ok":true,"status":"edited","translation_id":null}` (không ghi gì — false-positive) | `409 {"ok":false,"error":"Chưa có bản dịch DILA (translation_id) để lưu — hãy bấm 'AI Dịch DILA' hoặc tải lại trang rồi thử lại."}` |
| `POST /dila_vi` khi chỉ sửa `bio_concise_vi`, không có `translation_id` | ghi `people.bio_vi` bình thường | không đổi (vẫn ghi `people.bio_vi` bình thường — guard không chặn nhánh này) |

## 4. Files changed

- `Dai_Tang_Kinh/daoanh/app.py`
  - `GET /daoanh/api/person/<id>/dila_translate`, nhánh fallback hash-evolved (~L22964-22973): thêm
    `"translation_id": fallback['id']` vào response.
  - cùng route, nhánh stale/invalidated (~L22979-22989): thêm `"translation_id": stale['id']`.
  - `POST /daoanh/api/admin/person/<id>/dila_vi` (`api_admin_save_person_dila_vi`, ~L24233-24248): thêm
    guard — nếu `translation_id` falsy **và** có field edit ngoài `bio_concise_vi` → trả `409` thay vì
    âm thầm bỏ qua và báo `ok:true`.
  - Backup trước khi sửa: `docs/sessions/2026-11-20/app.py.bak-before-dila-vi-save-fix`.

Không sửa `admin/person.html` (frontend logic đọc `tv.translation_id` đã đúng — chỉ vì backend
không gửi field này nên nó nhận `undefined`; sửa backend trả đủ field là đủ, không cần đổi JS).

## 5. Migration / import / dry-run / rollback

- Không có migration schema/DB — chỉ sửa logic Python trong `app.py` (route handler), không đổi cột/bảng.
- Backup code: `docs/sessions/2026-11-20/app.py.bak-before-dila-vi-save-fix` (bản đầy đủ trước sửa).
- Revert: copy backup trên đè lại `app.py`, hoặc revert diff 3 đoạn nêu ở mục 4 (chưa commit — xem mục 7).
- Dữ liệu thật `A001361`: trong lúc verify đã ghi tạm `place_of_origin_vi = "Nam Ấn Thổ [QA-FIX-VERIFY-20261120]"`
  vào `translation_cache.id=2028`, sau đó **đã khôi phục lại `"Nam Ấn Thổ"`** qua đúng luồng Sửa → Lưu
  trên UI thật (xem mục 6, case 1) — verify bằng query DB + reload trang, giá trị khớp bản gốc.

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu — `A001361`, sửa `place_of_origin_vi` qua UI thật, Lưu, reload | Click ✎ Sửa → sửa field → 💾 Lưu tất cả → reload trang | Giá trị mới còn sau reload; network POST `/dila_vi` trả `ok:true, translation_id` khác null | `POST /daoanh/api/admin/person/A001361/dila_vi → 200 {"ok":true,"status":"edited","translation_id":2028}`; sau reload field hiện đúng giá trị vừa lưu (screenshot + DB query khớp); đã khôi phục lại giá trị gốc `"Nam Ấn Thổ"` cùng cách (POST thứ 2, cũng `translation_id:2028`, verify DB khớp) | ✅ |
| Fallback/edge — person chưa từng dịch (không có `translation_cache` row nào), sửa field ngoài `bio_concise_vi`, không gửi `translation_id` | `test_client().post(..., json={"place_of_origin_vi": "..."})`, không `translation_id` | Trả lỗi rõ ràng (không phải `ok:true` giả) | `409 {"ok":false,"error":"Chưa có bản dịch DILA (translation_id) để lưu — hãy bấm 'AI Dịch DILA' hoặc tải lại trang rồi thử lại."}` | ✅ |
| Regression — sửa chỉ `bio_concise_vi`, không có `translation_id` (đường ghi `people.bio_vi` cũ, không phụ thuộc `translation_cache`) | `test_client().post(..., json={"bio_concise_vi": "..."})`, không `translation_id` | Không bị guard mới chặn, vẫn `200 ok:true` như hành vi cũ | `200 {"ok":true,"status":"edited","translation_id":null}` | ✅ |
| Syntax | `python -m py_compile app.py` | Không lỗi | `COMPILE_OK` | ✅ |

Ghi chú: test fallback/regression dùng `person_id` giả `A999999_NO_SUCH_PERSON` (không tồn tại trong
bảng `people`) qua `app.test_client()` nội bộ (monkeypatch `verify_session` để bỏ qua auth thật — không
có creds admin thật trong tay agent) — xác minh `UPDATE people ... WHERE id='A999999_NO_SUCH_PERSON'`
khớp 0 dòng (không đụng dữ liệu thật) trước và sau khi chạy.

## 7. Limitation / data gap còn lại

- **Chưa commit** — theo yêu cầu "không git add/commit/reset khi chưa có lệnh rõ ràng từ user". Thay đổi
  đang nằm trong working tree của worktree `wt/t-person-approve`
  (`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh\app.py`), chưa tích hợp
  vào cây chính.
- Server local trên port 5000 đã được restart để nạp code mới (chạy qua launcher
  `scratchpad/run_wt_app.py`, trỏ `DB_PATH`/`SQLITE_DB` sang DB thật của cây chính) — nếu Admin/agent
  khác restart lại server theo cách khác (không qua launcher này), cần đảm bảo nạp đúng `app.py` đã sửa.
- Chưa kiểm tra toàn bộ các field khác trong `TEXT_FIELDS` (chỉ test trực tiếp qua UI với
  `place_of_origin_vi`; các field còn lại dùng chung 1 code path nên rủi ro thấp nhưng chưa test riêng
  từng field qua UI thật).
- Hiện tượng tương tự (API trả `ok:true` dù không ghi gì) có thể tồn tại ở các route lưu khác dùng pattern
  "chỉ ghi khi có `id`/`translation_id` truyền vào" — ngoài phạm vi bug này, chưa rà soát toàn bộ `app.py`.

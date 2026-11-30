# Feature Report — Dịch tự động Person (worker nền, thread daemon)

> Worktree: `wt/auto-translate-person` (tạo từ HEAD `truyen-dang-the-pho-clean`,
> commit `5f4aeac5`). Chưa commit, chưa merge vào cây chính — chờ Admin duyệt.

## 1. Mục tiêu

Thêm nút **"▶ Dịch tự động"** trên tab Dịch ID Person
(`admin/translation_progress.html#person`), trong khối "Điều khiển chạy dịch"
đã có (không đổi thứ tự khối). Nút khởi động một worker **nền** (thread daemon
trong tiến trình `app.py`, không phải subprocess) chạy **tuần tự** từng Person
ID qua đúng cổng dịch Codex hiện có (`t167_gateway.translate_prompt`), và:

- Chỉ ghi `translation_cache` khi **PASS thật sự** (JSON hợp lệ **và** đủ
  trường theo `_t148_dila_missing_fields() == []`) — khác route tương tác
  `/dila_translate` vốn vẫn ghi cache dù thiếu trường (hành vi BUG-052 cũ,
  **không đổi**).
- Fail (JSON hỏng / thiếu trường / lỗi API) → **không ghi cache**, vào bảng
  chờ `t50_auto_translate_waitlist` kèm lý do.
- Hết quota (heuristic theo chuỗi lỗi) → tự chờ rồi tiếp tục, không chết hẳn.
- Nút "⏹ Dừng" dừng sau ID hiện tại.
- Chỉ 1 worker tại 1 thời điểm.

## 2. Vị trí thay đổi (file:dòng)

| Hạng mục | File:dòng |
|---|---|
| Logic chọn ID kế tiếp (fresh/waitlist) | `app.py` — `_t50_auto_pick_next_id()` |
| Dịch 1 Person (đúng cổng/luồng BUG-052) | `app.py` — `_t50_auto_translate_dila_card()` |
| Worker loop (thread daemon) | `app.py` — `_t50_auto_worker_loop()` |
| Start/stop worker + state | `app.py` — `_t50_auto_start_worker()`, `_t50_auto_stop_worker()`, `_t50_auto_set_state()`, `_t50_auto_snapshot()` |
| Bảng hàng chờ (migration idempotent) | `app.py` — `_t50_auto_ensure_schema()` (tạo `t50_auto_translate_waitlist` nếu chưa có) |
| Route start/stop | `app.py` — `POST /daoanh/api/admin/person_auto_translate` → `api_admin_person_auto_translate()` |
| Route trạng thái | `app.py` — `GET /daoanh/api/admin/person_auto_translate/status` → `api_admin_person_auto_translate_status()` |
| Route xem hàng chờ | `app.py` — `GET /daoanh/api/admin/person_auto_translate/waitlist` → `api_admin_person_auto_translate_waitlist()` |
| UI nút + khối trạng thái | `admin/translation_progress.html` — thêm trong khối `.t50-section` "Điều khiển chạy dịch" (tab `#tab-person`), ngay sau `<div class="err" id="ps-err">` đã có |
| JS nút Start/Stop/poll | `admin/translation_progress.html` — `psAutoTranslateStart()`, `psAutoTranslateStop()`, `psAutoTranslateFetchStatus()`, `psAutoTranslateRenderStatus()`, `psAutoTranslateStartPolling()` (khối mới, ngay trước `/* Tab Place */`) |
| Hook tải trạng thái khi mở tab | `admin/translation_progress.html` — `psInit()` gọi thêm `psAutoTranslateFetchStatus();` |
| Test đơn vị | `tests/test_t50_auto_translate_person.py` (mới, 8 test case) |

Toàn bộ code mới nằm **sau** route `api_person_dila_translate` hiện có
(block comment `T-AUTO`, 2026-11-13) — **không sửa 1 dòng nào** của route đó
hay của `_t148_dila_missing_fields`/`_build_dila_card_prompt`/các hàm T165/T166
đã có. Code mới chỉ **gọi lại** các hàm này, giống hệt cách route hiện tại gọi.

## 3. Endpoint mới

| Method | Path | Auth | Việc làm |
|---|---|---|---|
| POST | `/daoanh/api/admin/person_auto_translate` | `X-Session-Token` | Body `{"action":"start"}` hoặc `{"action":"stop"}` |
| GET | `/daoanh/api/admin/person_auto_translate/status` | `X-Session-Token` | Trạng thái worker + `remaining_fresh`/`waitlist_pending` (COUNT, không tải bảng `people` vào RAM) |
| GET | `/daoanh/api/admin/person_auto_translate/waitlist` | `X-Session-Token` | `?status=pending\|resolved\|all&limit=N` — xem danh sách ID lỗi/thiếu trường |

Auth theo đúng pattern các route admin khác trong `app.py`
(`request.headers.get('X-Session-Token', '')` + `verify_session(token)`,
**không phải** cơ chế `Authorization: Bearer` của `server.py`).

## 4. Logic chọn ID kế tiếp (Zero-RAM)

`_t50_auto_pick_next_id(conn, cursor_id)`:

```sql
SELECT p.id FROM people p
WHERE p.id > :cursor
  AND NOT EXISTS (SELECT 1 FROM translation_cache tc
                  WHERE tc.entity_id = p.id AND tc.source_type = 'dila_card')
  AND NOT EXISTS (SELECT 1 FROM t50_auto_translate_waitlist w
                  WHERE w.person_id = p.id)
ORDER BY p.id ASC LIMIT 1
```

ID `people.id` có dạng cố định độ rộng (`A000001`…`A049749`) nên so sánh
lexical = so sánh số — không cần ép kiểu. Khi hết "fresh" (không còn ID nào
thoả điều kiện trên), worker **chụp 1 snapshot** các dòng
`t50_auto_translate_waitlist WHERE status='pending'` và chạy **đúng 1 lượt**
qua từng ID đó rồi dừng (`phase='completed'`) — **không lặp vô hạn** hâm lại
các ID vẫn tiếp tục lỗi (tránh đốt quota Codex vô ích khi 1 ID hỏng vĩnh viễn,
ví dụ bio quá đặc biệt). Hệ quả: nếu **mọi ID trong 1 lượt chạy đều fail**,
mỗi ID bị thử **2 lần** trong phiên đó (1 lần "fresh" + 1 lần "waitlist") —
đã kiểm trong test (`attempts == 2`, `fail_count == 2 × số người`).

ID vẫn fail sau lượt đó **tiếp tục nằm trong** `t50_auto_translate_waitlist`
(status vẫn `'pending'`) — admin bấm "▶ Dịch tự động" lần nữa sẽ tự động làm
thêm 1 lượt waitlist nữa (vì fresh đã hết, pick_next_id lập tức rơi vào
waitlist).

## 5. Hết quota — thiết kế & giới hạn đã biết

`_t50_auto_is_quota_error(err)` là **heuristic theo từ khoá** trong chuỗi lỗi
provider (`'quota'`, `'rate_limit'`, `'rate limit'`, `'429'`, `'too many
request'`). **Lý do:** cổng `_call_codex()` trong `scripts/t167_gateway.py`
(không sửa trong task này) hiện **không trả mã lỗi có cấu trúc riêng** cho
quota — chỉ trả `codex_exit_<returncode>` khi subprocess Codex thoát lỗi,
không capture `stderr` để biết chính xác lý do. Nếu Codex CLI thật trả lỗi
quota mà thông báo của nó **không chứa** 1 trong các từ khoá trên, worker sẽ
coi đó là `fail` thường (vào waitlist) thay vì `waiting_quota` — **đây là hạn
chế đã biết, chưa kiểm chứng với Codex thật** (xem mục 8).

Khi heuristic nhận diện đúng quota: worker chuyển `phase='waiting_quota'`,
tính `retry_at = now + 5 giờ` (`_T50AUTO_QUOTA_SLEEP_SECONDS = 5*3600`, biến
module-level — **đổi được** nếu Admin xác nhận chu kỳ reset quota khác), ngủ
theo từng bước 30s (`_T50AUTO_POLL_SECONDS`) để nút Dừng phản hồi trong ≤30s
thay vì phải đợi hết 5 giờ, rồi thử lại **đúng ID đang dở** (không advance
cursor, không ghi waitlist cho ID đó).

## 6. Kết quả test (3 trường hợp yêu cầu + case khác)

Chạy: `python -m pytest tests/test_t50_auto_translate_person.py -v`
(trong worktree, DB tạm — **không chạm** `data/lineage.db` thật, không gọi
Codex thật). Chạy lặp lại 4 lần liên tiếp đều PASS ổn định (không phát hiện
flaky do thread/timing).

| Case | Mô tả | Kết quả |
|---|---|---|
| PASS | Provider giả trả JSON hợp lệ + đủ trường → ghi `translation_cache(dila_card, status='auto')`, không tạo waitlist | ✅ `test_pass_writes_cache_and_completes` |
| FAIL | Provider giả trả text không phải JSON → cổng `validate_json_card` FAIL → **không ghi cache**, vào waitlist (`status='pending'`, có `reason`); mỗi ID bị thử 2 lần (fresh + 1 lượt waitlist) | ✅ `test_fail_goes_to_waitlist_not_cache` |
| quota | Provider giả FAIL lần gọi đầu với chuỗi lỗi chứa `rate_limit`/`quota`, PASS từ lần 2 — test rút ngắn `_T50AUTO_QUOTA_SLEEP_SECONDS=0.5s`/`_T50AUTO_POLL_SECONDS=0.1s` (giả lập thời gian, **không ngủ thật 5 giờ**) | ✅ `test_quota_waits_then_resumes_same_id` |
| Chỉ 1 worker | Start lần 2 khi đang chạy → từ chối (409, message "Worker đang chạy") | ✅ `test_cannot_start_second_worker_while_running` |
| Dừng giữa chừng | Start rồi stop khi đang `running` → dừng sau ID hiện tại, `pass_count` < tổng | ✅ `test_stop_mid_run_stops_after_current_id` |
| pick_next_id | fresh ưu tiên tăng dần theo id; hết fresh → waitlist; hết cả hai → `(None, None)` | ✅ `test_pick_next_id_prefers_fresh_ascending_then_waitlist` |
| Auth | Thiếu `X-Session-Token` → 403 cho cả 3 route | ✅ `test_routes_require_session_token` |
| End-to-end qua Flask test client | start → poll `/status` → `completed`, `waitlist_pending=0`, `remaining_fresh=0`; GET `/waitlist?status=all` → rỗng | ✅ `test_route_start_then_status_reports_counts` |

**Không ghi DB thật khi test** — mỗi test tự tạo file sqlite tạm
(`tempfile.mkstemp`), monkeypatch `app.DB_PATH` **và** `t167_gateway.DB_PATH`
(phát hiện trong lúc viết test: `t167_gateway.load_active_rules()` mở
connection RIÊNG theo biến module của chính nó, độc lập với `conn` truyền
vào — nếu không patch cả 2 biến, test sẽ vô tình đọc `data/lineage.db` thật/
placeholder), monkeypatch `app.verify_session`, `app._T148_DILA_EXTRA`/
`_T148_EXTRA_LOADED` (tránh load XML DILA thật), và
`t167_gateway.PROVIDERS['codex']` (nhà cung cấp giả).

Regression check: `python -m pytest tests/test_t167_constitution_portal.py -q`
→ 5 passed (route/luồng T167 khác không bị ảnh hưởng). `python -m py_compile
app.py` → OK. JS trong `translation_progress.html` kiểm cú pháp qua
`new Function(...)` cho từng khối `<script>` → không lỗi.

## 7. Kiểm chứng UI thật (trình duyệt thật, server thật)

Không chạy vòng dịch thật trên DB thật (theo đúng giới hạn task). Thay vào
đó: viết runner tạm (không nằm trong worktree, đã xoá sau khi dùng) import
`app.py` của **chính worktree này**, trỏ `DB_PATH`/`t167_gateway.DB_PATH` vào
1 DB sqlite tạm (7 person giả, Hán văn giả), thay `verify_session` bằng hàm
chấp nhận 1 token test, và thay `t167_gateway.PROVIDERS['codex']` bằng hàm
giả (ngủ vài giây rồi trả JSON hợp lệ — **không gọi Codex thật, không tốn
quota**). Chạy `app.run()` thật trên cổng riêng (5057), mở bằng trình duyệt
thật, bấm nút thật:

1. Mở tab "Dịch ID Person" → khối trạng thái hiện ngay
   `Chưa chạy · Đạt: 0 · Lỗi: 0 · Còn lại: 3 · Hàng chờ: 0` (poll tự động lúc
   mở tab, trước khi bấm gì).
2. Bấm "▶ Dịch tự động" → trạng thái chuyển `Đang chạy · ID hiện tại:
   A0000xx · …` theo đúng chu kỳ poll 5s; nút Start bị disable, nút Dừng được
   enable (xác minh qua DOM, không chỉ quan sát hình).
3. Bấm "⏹ Dừng" giữa chừng (ở lần test có 7 ID + delay 4s/ID) → trạng thái
   chuyển `Đã dừng · Đạt: 3 · … · Còn lại: 4`, nút Start enable lại, nút Dừng
   disable lại.
4. Mạng (DevTools-equivalent) xác nhận các request thật:
   `POST .../person_auto_translate` (action=start, action=stop) và
   `GET .../person_auto_translate/status` đều trả `200 OK`; `GET
   .../person_auto_translate/waitlist?status=all` trả `{"ok":true,"count":0,
   "items":[]}` sau lượt chạy toàn PASS.

Ghi chú vận hành phát sinh khi dựng runner: worktree mới **không có**
`data/lineage.db` (bị `.gitignore`), nên `import app` sẽ lỗi ngay ở
module-level (`ensure_cbeta_ref_table()` mở connection lúc import) nếu không
có file DB nào ở `data/lineage.db`. Đã tạo 1 file sqlite rỗng
(`CREATE TABLE _placeholder`) tại `<worktree>/data/lineage.db` **chỉ để
import không crash** — không phải dữ liệu thật, không commit (thư mục
`data/` đã có trong `.gitignore`). Khi tích hợp vào cây chính (đã có DB
thật) hoặc chạy trên máy đã có `data/lineage.db`, bước này không cần.

## 8. Cách chạy / dừng / xem hàng chờ (cho Admin)

- **Chạy** (qua UI): tab "Dịch ID Person" → bấm "▶ Dịch tự động".
- **Dừng**: bấm "⏹ Dừng" (dừng sau khi xong ID hiện tại, không ngắt giữa
  chừng 1 lần gọi Codex).
- **Xem hàng chờ lỗi**: `GET /daoanh/api/admin/person_auto_translate/waitlist?status=pending`
  (kèm header `X-Session-Token`), hoặc trực tiếp:
  ```bash
  sqlite3 data/lineage.db "SELECT person_id, reason, detail, attempts, updated_at FROM t50_auto_translate_waitlist WHERE status='pending' ORDER BY updated_at DESC"
  ```
- **Trạng thái hiện tại** (không cần UI): `GET /daoanh/api/admin/person_auto_translate/status`.

## 9. Migration DB

Additive, idempotent, tự chạy (không cần lệnh riêng):
`_t50_auto_ensure_schema()` — `CREATE TABLE IF NOT EXISTS
t50_auto_translate_waitlist (...)` + 1 index trên `status`. Không đụng bảng
nào khác, không có cột nào bị xoá/đổi kiểu ở bảng cũ. Rollback (nếu cần):
`DROP TABLE t50_auto_translate_waitlist;` (không mất dữ liệu `translation_cache`
vì worker không bao giờ ghi đè/xoá cache cũ).

## 10. Phần CHƯA kiểm chứng — Admin phải duyệt trước khi chạy thật

- **Chưa chạy thật qua Codex CLI thật** (chỉ nhà cung cấp giả trong test +
  UI check). Chưa biết thông báo lỗi THẬT của Codex khi hết quota có khớp
  heuristic `_t50_auto_is_quota_error()` hay không — nếu Codex trả lỗi quota
  bằng câu chữ khác, worker sẽ coi đó là `fail` (vào waitlist) thay vì chờ
  quota. **Cần Admin xác nhận câu lỗi thật của Codex khi hết hạn mức** (chạy
  thử 1-2 ID thật, cố ý sau khi đã dùng hết quota, hoặc theo dõi log) để tinh
  chỉnh heuristic nếu cần.
- **Chưa chạy qua 1 chu kỳ quota reset thật (~5 giờ)** — hành vi "chờ rồi tự
  tiếp tục" chỉ được giả lập bằng cách rút ngắn hằng số trong test, chưa chạy
  live.
- **Chưa chạy trên `data/lineage.db` thật** với toàn bộ 49.490 Person thật —
  mọi test dùng DB tạm 3–7 người giả. Cần Admin duyệt chạy thật (giới hạn vài
  ID) trước khi để chạy không giám sát trên toàn bộ.
- Route mới **chưa qua `daoanh-qa`** (agent kiểm chứng độc lập, chỉ đọc) theo
  quy trình chuẩn của dự án — nên chạy bước này trước khi tích hợp vào cây
  chính.
- Chưa tích hợp vào cây chính — việc này do Claude (điều phối) thực hiện qua
  `scripts/wt_integrate.py` sau khi Admin đồng ý, theo đúng quy tắc worktree
  đã nêu trong yêu cầu.

**Nhắc lại: Admin phải duyệt trước khi bấm "▶ Dịch tự động" chạy thật trên
`data/lineage.db` sản xuất** — mỗi lần chạy thật tốn lượt gọi Codex thật.

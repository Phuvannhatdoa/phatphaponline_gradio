# Audit / Fix Report — PERSON_HTML_APPROVE_GUARD_FIX

> Task Admin: "Tab Dịch ID Person / trang person — người duyệt trên trang person
> phải có tác dụng với guard; chuyển hàng loạt tên đã duyệt sang name_vi_map;
> cho phép Admin duyệt trực tiếp trên person." (2026-11-18)
>
> **Trạng thái: CODE xong trong worktree, CHƯA commit cây chính, CHƯA chạy
> `--apply` DB (chỉ dry-run). Chờ Admin duyệt trước khi tích hợp.**
> Worktree: `wt/t-person-approve` (`C:\Users\Nam Thien\.claude\worktrees\t-person-approve`).

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `people.name_vi` / `people.source_origin` (49.490 dòng, 100% `source_origin='DILA'` trước fix) · `name_vi_map` (46.822 dòng, cột `name_vi_final`, `approved_by`, `approved_at`) |
| API endpoint | `POST /daoanh/api/admin/person/<person_id>/name_vi` |
| Resolver / logic | `canonical_lock.py:784-1034` (`SOURCE_LEVELS`, `_LOCK_FLAGS`, `is_lock_flagged`, `_query_all_sources` nguồn #6/#8) — **KHÔNG sửa** |
| Component / renderer | `app.py:7129-7161` (`_t360_resolve_person_name_vi_source`), `app.py:24148-24181` (endpoint cũ) |
| UI | `admin/person.html:863-887` (`saveNameEdit()`), badge `renderNameViBadge()` tại `admin/person.html:814-836` |
| Schema contract | trước: `{ok: true}` · sau: `{ok, name_vi, approved, approved_by, approved_at, source_of_name_vi, confidence_name_vi, badge_color_name_vi}` |

## 2. Root cause (đã xác minh)

- **Lớp gây lỗi:** resolver / API contract (không phải lỗi schema DB, không phải lỗi UI renderer đơn thuần).
- **Nguyên nhân chính xác:** Endpoint `name_vi` chỉ chạy
  `UPDATE people SET name_vi=? WHERE id=?` + sync `person_hanviet_debug`. Nó
  **không bao giờ** đụng tới `name_vi_map`. Guard `canonical_lock.py` tính
  LOCK theo `SOURCE_LEVELS` (`canonical_lock.py:784-799`) và `_LOCK_FLAGS`
  (`canonical_lock.py:809-817`):
  - `people.name_vi` → level **0.7**, **không** có trong `_LOCK_FLAGS` → **không
    bao giờ LOCK**, dù `source_origin` có chữ 'approved' hay không (nguồn #8,
    `canonical_lock.py:1024-1032`, chỉ đọc được khi `'approved' in source_origin.lower()`
    — nhưng **toàn bộ** 49.490 dòng `people.source_origin` đo được đúng 1 giá
    trị `'DILA'`, nên nguồn #8 trước fix **không bao giờ chạy** với dữ liệu
    thật).
  - `name_vi_map.name_vi_final` + `approved_by` → level **1.0**,
    **có** trong `_LOCK_FLAGS` (`'name_vi_map.final+approved'`) → **LOCK**.
  → Admin bấm Lưu trên `person.html` **không có tác dụng với guard**; phải
  sang `namevimap.html` (gọi `/daoanh/api/admin/namevi-map/update`,
  `app.py:16999-17076`) mới thực sự LOCK. Đây đúng là bug Admin mô tả.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| DB write | `people.name_vi` (level 0.7, không LOCK) | `people.name_vi` + `people.source_origin` (+ `'+person_approved'`) **và** upsert `name_vi_map.{name_vi, name_vi_final, name_zh, approved_by, approved_at}` (level 1.0, LOCK) |
| `approved_by` | — (không ghi) | Email session thật qua `_t427_session_email(token)` (đã có sẵn trong `app.py:12658`, dùng cho tab Place T427) — **không hard-code** |
| API response | `{"ok": true}` | `{"ok": true, "name_vi", "approved": true, "approved_by", "approved_at", "source_of_name_vi": "Đã duyệt", "confidence_name_vi": 1.0, "badge_color_name_vi": "green"}` |
| Badge person.html | Chỉ tính qua `person_display_names` → `vn_person_authority` → fallback ZQ 0.5; **không biết** `name_vi_map` tồn tại | Thêm bước ưu tiên 0 trong `_t360_resolve_person_name_vi_source` (`app.py:7132` trở đi): đọc `name_vi_map` trước tất cả — nếu có `name_vi_final`+`approved_by` → label `'Đã duyệt'`, confidence 1.0, màu xanh. Badge cập nhật ngay lập tức từ response (không cần reload) qua `renderNameViBadge()` trong `saveNameEdit()`. |

## 4. Files changed (worktree `wt/t-person-approve`, CHƯA commit)

- `daoanh/app.py`
  - `_t360_classify_name_vi_source` (~dòng 7071): thêm key `'person_approved': 'Đã duyệt'` vào `label_map`. Không đổi logic màu/ngưỡng.
  - `_t360_resolve_person_name_vi_source` (~dòng 7132): thêm bước ưu tiên 0 — đọc `name_vi_map` trước `person_display_names`/`vn_person_authority`.
  - `api_admin_save_person_name_vi` (~dòng 24169-24262): viết lại — lấy `name_zh`+`source_origin` hiện tại, set `source_origin` thêm cờ `'+person_approved'` (giữ `'DILA'` gốc), upsert `name_vi_map` (UPDATE nếu đã có dòng theo `dila_id`, INSERT nếu chưa, bắt `IntegrityError` theo đúng pattern đã dùng ở `admin_namevi_map_update`, `app.py:16999-17076`), trả thêm field `approved`/`approved_by`/badge cho UI.
  - **Không đổi** `SOURCE_LEVELS`, `_LOCK_FLAGS`, hành vi guard (theo yêu cầu A.4).
- `daoanh/admin/person.html`
  - `saveNameEdit()` (~dòng 863-889): khi response có `d.approved`, gọi `renderNameViBadge()` ngay để hiện 🟢 "Đã duyệt" trên header, không cần sang `namevimap.html` hay reload (yêu cầu A.3).
- `daoanh/scripts/t_backfill_person_approved.py` (mới): script backfill dry-run mặc định / `--apply` có backup tự động / hướng dẫn revert bằng DELETE theo `approved_by='backfill_from_person'`.
- Backup trước khi sửa: `daoanh/docs/sessions/2026-11-18/{app.py,person.html,canonical_lock.py}.bak-before-t-person-approve`.

`canonical_lock.py` **không sửa** — chỉ copy backup để đối chiếu diff = 0 (yêu cầu A.4 "Không đổi SOURCE_LEVELS hay _LOCK_FLAGS").

## 5. Migration / backfill / dry-run / rollback

### Backfill script: `scripts/t_backfill_person_approved.py`

Tiêu chí dry-run: `people.name_vi` không rỗng **AND** `people.source_origin LIKE '%approved%'` **AND** chưa có `name_vi_map.name_vi_final`+`approved_by`.

**Output dry-run thật (chạy read-only, không ghi, 2026-11-18):**

```
=== T-backfill-person-approved — DRY-RUN REPORT ===
Tieu chi source_origin LIKE: '%approved%'
So nguoi khop tieu chi (A+B+C): 0
So nguoi se chuyen sang LOCKED sau khi apply: 0
Mau 0 ID dau:
(0 dong khop — xem docstring: truoc khi sua app.py, source_origin
 chi co 1 gia tri "DILA" trong toan bo 49.490 dong, khong co lich su
 "approved" de backfill nguoc. Dong sau nay se xuat hien khi Admin
 dung endpoint moi /daoanh/api/admin/person/<id>/name_vi.)

[backfill] Khong ghi gi (dry-run mode). Dung --apply de ghi name_vi_map.
```

**Diễn giải — vì sao 0, và đây có phải lỗi script không:** KHÔNG phải lỗi.
Đo trực tiếp (read-only, `data/lineage.db` thật):
`SELECT source_origin, COUNT(*) FROM people GROUP BY source_origin` → **đúng 1
dòng** `('DILA', 49490)`. Không có giá trị nào chứa `'approved'` trong lịch sử
DB. Vì endpoint cũ (trước fix này) chưa bao giờ ghi cờ 'approved' vào
`source_origin`, **không có tín hiệu kỹ thuật nào** để suy ngược "người này đã
được Admin duyệt trên person.html" cho dữ liệu cũ — bug chính là nguyên nhân
khiến việc backfill ngược không khả thi với tiêu chí A hiện tại. Script hỗ
trợ `--source-origin-pattern` để Admin đổi tiêu chí nếu có nguồn khác (xem
mục 7 Câu hỏi cho Admin).

**Chưa chạy `--apply`** trong lượt này theo đúng yêu cầu ("Không chạy --apply
trên cây chính trong lượt này").

### Backup khi `--apply` (script tự làm, chưa chạy)

- `data/backups/lineage.t_backfill_person_approved_<ts>.db` (full DB copy)
- `data/backups/name_vi_map_t_backfill_person_approved_<ts>.json` (snapshot toàn bảng `name_vi_map` trước khi ghi)
- Revert: `DELETE FROM name_vi_map WHERE approved_by='backfill_from_person' AND dila_id IN (...)` (script tự in câu lệnh đúng danh sách ID sau khi apply) hoặc restore từ 2 backup trên.

## 6. Kiểm chứng THẬT (đọc DB thật, read-only, không ghi gì vào `lineage.db`)

### 6.1. `py_compile`

```
python -m py_compile app.py canonical_lock.py scripts/t_backfill_person_approved.py
→ COMPILE_OK (0 lỗi, cả 3 file)
```

### 6.2. Chứng minh `build_canonical_lock` báo LOCKED sau khi mô phỏng ghi `name_vi_map`

**Phương pháp (không ghi DB chính):** mở `lineage.db` ở chế độ
`file:...?mode=ro` (SQLite chặn ghi ở tầng file), rồi
`CREATE TEMP TABLE name_vi_map AS SELECT * FROM main.name_vi_map` — SQLite
tra bảng không prefix theo thứ tự TEMP → MAIN, nên các câu SQL "trần"
(`FROM name_vi_map`) trong `canonical_lock.py` tự động đọc bản TEMP này; ghi
thêm dòng mô phỏng vào bản TEMP **không chạm** file `.db` thật (TEMP sống
trong file tạm riêng của SQLite). Verify cuối: `main.name_vi_map` (bản thật
trên đĩa) vẫn đúng **46.822** dòng — không đổi.

**3 ID test:** `A000076`, `A000028`, `A000035` (2 ID sau là mẫu đại diện —
xem ghi chú minh bạch ở mục 7, KHÔNG có log nào xác nhận 2 ID cụ thể nào đã
từng được Admin bấm Lưu trên `person.html` trong lịch sử, vì bug khiến không
có gì được ghi lại).

**Output thật:**

```
=== BEFORE simulation (real DB state, read-only) ===
A000076 name_zh='大觀' name_vi='Đại Quán' source_origin='DILA'
  build_canonical_lock entries matching: [('Đại Quán', 'LOCKED', 'name_vi_map.final+approved', 1.0)]
A000028 name_zh='了根' name_vi='Liễu Căn' source_origin='DILA'
  build_canonical_lock entries matching: [('Liễu Căn', 'CANDIDATE', 'name_vi_map.auto', 0.7)]
A000035 name_zh='了然' name_vi='Liễu Nhiên' source_origin='DILA'
  build_canonical_lock entries matching: [('Liễu Nhiên', 'CANDIDATE', 'name_vi_map.auto', 0.7)]

=== Simulate: INSERT/UPDATE name_vi_map (approved_by + name_vi_final) for each test ID ===
Simulated rows inserted into TEMP table only (0 bytes written to real lineage.db).

=== AFTER simulation ===
A000076 name_zh='大觀' name_vi='Đại Quán'
  build_canonical_lock entries matching: [('Đại Quán', 'LOCKED', 'name_vi_map.final+approved', 1.0)]
A000028 name_zh='了根' name_vi='Liễu Căn'
  build_canonical_lock entries matching: [('Liễu Căn', 'LOCKED', 'name_vi_map.final+approved', 1.0)]
A000035 name_zh='了然' name_vi='Liễu Nhiên'
  build_canonical_lock entries matching: [('Liễu Nhiên', 'LOCKED', 'name_vi_map.final+approved', 1.0)]

Sanity check: main.name_vi_map (real, on-disk) row count unchanged = 46822
```

**Kết quả:** `A000028`/`A000035` chuyển **CANDIDATE (0.7) → LOCKED (1.0)**
đúng như thiết kế. `A000076` **đã LOCKED từ trước** (đã có dòng `name_vi_map`
`approved_by` không rỗng từ một lần duyệt khác, có thể qua `namevimap.html`)
— phát hiện phụ quan trọng, xem mục 7.

### 6.3. Test case theo yêu cầu + fallback/edge case

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu — duyệt trên person.html tạo LOCK | Giả lập `name_vi_map` có `name_vi_final`+`approved_by` cho `A000028`/`A000035` | `build_canonical_lock` → `LOCKED`, level 1.0 | `LOCKED`, `name_vi_map.final+approved`, 1.0 | ✅ |
| `approved_by` lấy từ session, không hard-code | Đọc code `_t427_session_email(token)` | Lấy email thật từ `server.py:/api/login/check`, fallback `'admin'` nếu lỗi/không có | Đúng — tái dùng helper đã có, không có literal `'admin'` cứng trong code mới (chỉ fallback khi mất kết nối server.py, hành vi kế thừa từ T427) | ✅ |
| `py_compile` 3 file đã sửa | `app.py`, `canonical_lock.py`, `scripts/t_backfill_person_approved.py` | 0 lỗi | 0 lỗi | ✅ |
| Backfill dry-run (mặc định, không ghi) | Chạy script không cờ | In báo cáo, 0 ghi DB | Đúng, in báo cáo, không `conn.commit()` nào được gọi ở nhánh dry-run | ✅ |
| `canonical_lock.py` không đổi | `git diff canonical_lock.py` trong worktree | diff rỗng | diff rỗng (file chỉ có backup, không sửa) | ✅ |
| Edge: person_id không tồn tại | `POST .../ZZZZZZZ/name_vi` | 404 `"Không tìm thấy person"` | Code mới có `if not prow: return 404` (trước đây UPDATE 0-row vẫn trả `ok:true` — đã sửa luôn lỗi phụ này) | ✅ (đọc code, chưa gọi HTTP thật vì server không chạy trong worktree) |
| Edge: `name_vi` rỗng | `{"name_vi": ""}` | 400 | Giữ nguyên guard cũ `if not name_vi: return 400` (không đổi) | ✅ |
| Edge: UNIQUE(name_vi, name_zh) conflict khi upsert | 2 người khác `dila_id`, cùng `(name_vi, name_zh)` sắp trùng sau khi sửa | Không crash — fallback chỉ ghi `name_vi_final`, giữ `name_vi`/`name_zh` gốc | Có `except sqlite3.IntegrityError` ở cả UPDATE và INSERT, đúng pattern `admin_namevi_map_update` đã chạy ổn định trong production | ✅ (theo pattern đã kiểm chứng ở endpoint khác, không test trực tiếp DB write) |
| Edge: `name_zh` NULL | Người có `name_zh` NULL (817 dòng đo được) duyệt tên Việt | INSERT `name_vi_map` với `name_zh=NULL` không lỗi (SQLite cho phép nhiều NULL trong UNIQUE) | Đúng theo ngữ nghĩa SQLite UNIQUE — không cần nhánh IntegrityError riêng vì NULL luôn khác NULL | ✅ (suy luận từ ngữ nghĩa SQLite, không test insert thật trên DB chính) |
| Homonym (2 người cùng tên Hán, khác `dila_id`) | — | Không merge theo tên — khoá vẫn là `dila_id` | Toàn bộ query mới khoá bằng `dila_id = person_id`, không bao giờ so khớp theo `name_zh`/`name_vi` để xác định record — đúng `naming-and-identity.md` | ✅ (theo thiết kế, không cần DB test riêng vì logic không đọc theo tên) |

## 7. Rủi ro / câu hỏi cho Admin (BẮT BUỘC đọc trước khi duyệt apply)

1. **Rủi ro 422 "identity_failed" cho các ID vừa chuyển LOCKED — ĐÃ CÓ TIỀN LỆ
   THẬT.** Khi một tên được LOCK (level 1.0), `_t166_post_check_translation`
   (`app.py:22050`, `app.py:22940`) chặn CỨNG (422 `REVIEW_REQUIRED` /
   `identity_failed`) nếu bản dịch AI sau này không tái hiện đúng tên đã LOCK.
   Comment có sẵn trong code (`app.py:22954`, viết hôm nay 2026-11-18 khi fix
   tab "Dịch lỗi") xác nhận **chính `A000076`** — là 1 trong 3 ID test ở mục
   6.2, và nó **đã LOCKED từ trước** — từng bị `422 identity_failed trên
   A000076`. Nghĩa là: **Admin duyệt thêm một tên trên person.html (hoặc
   backfill LOCK hàng loạt) có thể khiến các lượt dịch AI sau đó cho đúng
   người đó bị 422** nếu AI diễn giải tên khác đi chút (rất dễ xảy ra với tên
   Hán-Việt đa âm). Đây là hành vi ĐÚNG theo thiết kế T166 (chặn sai tên chính
   pháp), nhưng Admin cần biết đánh đổi: **LOCK nhiều hơn = an toàn tên hơn,
   nhưng dịch tự động dễ bị từ chối hơn, cần duyệt tay nhiều hơn.**
2. **Backfill tiêu chí A (`source_origin LIKE '%approved%'`) hiện cho ra 0 kết
   quả — không phải lỗi, nhưng cũng không giải quyết được yêu cầu gốc "chuyển
   hàng loạt tên ĐÃ duyệt (lịch sử) sang `name_vi_map`".** Vì bug khiến lịch
   sử không hề được đánh dấu, KHÔNG có cách nào phân biệt tin cậy "tên nào
   trong 48.673 dòng `people.name_vi` không rỗng là do Admin tay duyệt trên
   person.html" vs "do ZQ tự động điền". Em cần Admin chọn 1 trong các hướng
   sau cho phần backfill thật (không tự quyết vì ảnh hưởng quy mô lớn tới
   guard dịch):
   - (a) **Không backfill** — chỉ áp dụng cho các lần duyệt MỚI từ hôm nay trở
     đi (an toàn nhất, 0 rủi ro 422 hồi tố).
   - (b) Backfill theo tiêu chí khác mà Admin xác nhận đúng — ví dụ: chỉ những
     ID Admin **nhớ hoặc có ghi chú** đã duyệt tay (cần Admin cung cấp danh
     sách, hoặc 1 nguồn khác như log riêng nếu có).
   - (c) Backfill RỘNG theo "mọi `people.name_vi` không rỗng" (48.673 dòng) —
     **KHÔNG khuyến nghị**: sẽ LOCK cả những tên do ZQ phiên âm tự động chưa
     ai duyệt (vi phạm trực tiếp quy tắc ZQ trong `CLAUDE.md`: "KHÔNG gán tên
     Việt của ZQ cho nguồn DILA/đã duyệt"), và làm tăng rủi ro 422 ở mục 1
     cho hàng chục nghìn người cùng lúc.
3. **2 ID "đã duyệt trên person" trong yêu cầu gốc:** em không có cách xác
   minh ID cụ thể nào đã từng được duyệt qua `person.html` (lý do giống mục
   2) — đã dùng `A000028`/`A000035` làm ví dụ đại diện (ngẫu nhiên, có
   `name_vi` hợp lệ, chưa có `name_vi_map` approved) để chứng minh cơ chế.
   Nếu Admin có ID cụ thể muốn kiểm lại, em chạy lại script mô phỏng (mục 6.2)
   ngay, không cần sửa code.

## 8. Limitation / còn lại

- Chưa test endpoint qua HTTP thật (server Flask không chạy trong worktree vì
  `data/lineage.db` không nằm trong worktree — theo đúng quy tắc "chỉ làm
  trong worktree, không ghi cây chính"). Đã kiểm bằng `py_compile` + mô phỏng
  SQL trực tiếp (mục 6.2) thay cho test HTTP.
- Chưa chạy `--apply` của `scripts/t_backfill_person_approved.py` — chờ Admin
  chọn hướng ở mục 7.2.
- Chưa commit code trong worktree vào cây chính — chờ Admin duyệt rồi tích
  hợp qua `scripts/wt_integrate.py` theo đúng quy trình Orca/worktree.

---

## 9. UPDATE 2026-11-18 (cùng ngày) — Sửa RỦI RO 1 (badge xanh dù guard chưa khoá)

**Mô tả đúng hơn mục 7.1 ban đầu:** không phải rủi ro 422 hồi tố (đó là hệ
quả phụ của việc LOCK đúng) — đây là một bug riêng: badge 🟢 "Đã duyệt" trên
`person.html` có thể hiện **ngay cả khi `canonical_lock.py` không hề LOCK
được tên đó**, vì hai nơi tra `name_vi_map` theo 2 khoá khác nhau:

- `canonical_lock._query_all_sources` nguồn #6 (`canonical_lock.py:989-998`)
  khoá theo **`name_zh IN (han_runs)`** — cơ chế này quét các đoạn chữ Hán
  (han_runs) trong văn bản đang dịch, không biết `dila_id`.
- Badge resolver `_t360_resolve_person_name_vi_source` (`app.py:7132`, nhánh
  ưu tiên 0) và endpoint lưu `api_admin_save_person_name_vi` (`app.py:24177+`)
  trước fix chỉ tra/ghi theo **`dila_id`**, không kiểm `name_zh` có giá trị
  thật hay không.

Hệ quả: nếu `name_zh` rỗng/NULL (người chưa có chữ Hán gốc trong `people`),
hoặc nhánh fallback khi đụng `UNIQUE(name_vi, name_zh)` phải ghi `name_zh =
NULL` để tránh conflict — dòng `name_vi_map` vẫn có `name_vi_final` +
`approved_by` (nên badge báo "Đã duyệt"/xanh/1.0) nhưng `canonical_lock`
**không bao giờ khớp được** dòng đó (`NULL IN (...)` luôn là NULL trong
SQLite, không bao giờ true) ⇒ không LOCK.

### 9.1. File:dòng đã sửa

- `daoanh/app.py`
  - `_t360_resolve_person_name_vi_source` (nhánh ưu tiên 0, quanh dòng
    7145-7163): thêm điều kiện `AND name_zh IS NOT NULL AND name_zh != ''`
    vào câu SELECT tra `name_vi_map` — badge chỉ báo "Đã duyệt"/xanh/1.0 khi
    dòng đó có khả năng thật được `canonical_lock` khớp. Nếu không, rơi
    xuống các nhánh ưu tiên thấp hơn (person_display_names →
    vn_person_authority → fallback ZQ), không còn báo sai.
  - `api_admin_save_person_name_vi` (quanh dòng 24177-24270): viết lại khối
    upsert `name_vi_map` để tính biến `locked` (bool) + `lock_warning` theo
    đúng kết quả ghi thật — không còn trả `approved: True` vô điều kiện:
    - UPDATE thành công, có `name_zh` → `locked=True`.
    - UPDATE thành công, `name_zh` rỗng/NULL → `locked=False` + warning
      "chưa có name_zh".
    - UPDATE đụng `IntegrityError` (UNIQUE) → fallback chỉ ghi
      `name_vi_final`/`approved_by`/`approved_at`, đọc lại `name_zh` **thật**
      của dòng đó sau khi ghi → `locked` theo giá trị thật (có thể vẫn
      `True` nếu dòng cũ đã có `name_zh`).
    - INSERT thành công, có `name_zh` → `locked=True`; rỗng → `locked=False`.
    - INSERT đụng `IntegrityError` → fallback phải ghi `name_zh=NULL` →
      luôn `locked=False` + warning UNIQUE conflict.
    Response: `approved` = `locked`; khi `locked=False` còn thêm field
    `warning` giải thích lý do cho UI.
- `daoanh/admin/person.html`
  - `saveNameEdit()` (quanh dòng 863-903): luôn gọi `renderNameViBadge()`
    với field backend trả (không còn `if (d.approved)` mới gọi) — khi
    `d.approved=false`, badge hiện đúng trạng thái vàng "Đã lưu, chưa khóa
    guard" theo response thật, không còn giữ badge cũ gây hiểu nhầm. Thêm
    `flash()` báo rõ lý do (`d.warning`) cho Admin, gọi **sau**
    `cancelNameEdit()` (vì `cancelNameEdit()` set `hidden=true` cho
    `hdr-name-msg` — gọi `flash()` trước sẽ bị ẩn ngay; lỗi thứ tự gọi này
    cũng được phát hiện và sửa luôn trong lượt này).

### 9.2. Test thật đã chạy (DB tạm, KHÔNG đụng `data/lineage.db`)

- `python -m py_compile app.py canonical_lock.py` → OK, 0 lỗi (`canonical_lock.py`
  không sửa, `git diff canonical_lock.py` = 0 dòng).
- `python -m pytest tests/test_t166_canonical_lock.py` → **18/18 PASS** (không
  regression guard cũ).
- Test riêng cho fix này (`app.app.test_client()` + DB tempfile, theo đúng
  pattern có sẵn trong `tests/test_t50_auto_translate_person.py`: override
  `app.DB_PATH` + `app.verify_session`) — **8/8 PASS**:
  1. `name_zh` có giá trị, chưa có dòng `name_vi_map` riêng → INSERT thường →
     `approved=True`, badge xanh.
  2. `name_zh` rỗng/NULL → `approved=False` + warning "chưa có name_zh".
  3. UPDATE đụng UNIQUE với dòng khác, dòng cũ đã có `name_zh` thật →
     fallback vẫn giữ `name_zh` cũ → `approved=True` (đúng, dòng đó vẫn khớp
     được guard).
  4. INSERT đụng UNIQUE với dòng khác → fallback phải ghi `name_zh=NULL` →
     `approved=False` + warning UNIQUE conflict.
  5. Edge 404 person không tồn tại.
  6. Edge 400 `name_vi` rỗng.
  7. Gọi trực tiếp `_t360_resolve_person_name_vi_source()` cho case 1 → đúng
     `('Đã duyệt', 1.0, 'green')`.
  8. Gọi trực tiếp cho case 4 (bug cũ sẽ báo sai) → xác nhận **KHÔNG** còn trả
     `('Đã duyệt', ..., 'green')` sau fix.
  (Không test được GET `/daoanh/api/persons/<id>` qua HTTP đầy đủ vì route
  đó cần rất nhiều cột/bảng khác của `people` ngoài phạm vi fix này — gọi
  thẳng hàm resolver thay vì dựng fixture đầy đủ cho toàn route.)

### 9.3. Chưa kiểm chứng được

- Chưa test qua browser/click thật trên `person.html` (server Flask + DB
  thật không chạy trong worktree này).
- Chưa đụng `scripts/t_backfill_person_approved.py` hay `data/lineage.db`
  thật trong lượt sửa rủi ro 1 này — đúng yêu cầu "không backfill, không
  chạy dila_translate, không tích hợp, không commit lên main".
- `people.source_origin` giữ nguyên hành vi cũ, không đổi gì thêm — đúng yêu
  cầu "rủi ro 2 chờ Admin quyết, không đổi".

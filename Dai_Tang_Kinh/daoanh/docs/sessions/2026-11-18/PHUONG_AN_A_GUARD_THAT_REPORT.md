# Báo cáo — Phương án A: approved CHỈ theo build_canonical_lock thật (2026-11-18)

Phạm vi: chỉ làm trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply`/`--revert` trên
`data/lineage.db` thật (file này không tồn tại trong worktree), không chạy
`dila_translate`, không đổi `people.source_origin` (rủi ro 2 vẫn chờ Admin).

Backup trước khi sửa: `docs/sessions/2026-11-18/{app.py,canonical_lock.py,
t_backfill_person_approved.py}.bak-before-phuong-an-a`.

## 1. File:dòng đã sửa

- `daoanh/canonical_lock.py`
  - `can_lock_name_vi_map_row` (~dòng 142-207): đổi THỨ TỰ kiểm — so
    `name_zh_row` với `people_name_zh` (lệch gốc) TRƯỚC khi báo "chưa có
    name_zh" (QA4 mục 4, ca B06: trước đây khi `name_zh_row` rỗng nhưng
    `people_name_zh` không rỗng, báo nhầm "chưa có name_zh" trong khi người
    này CÓ name_zh gốc, chỉ là dòng vừa ghi không giữ được nó).
  - **Hàm mới `guard_locks_name(conn, name_zh, name_vi, written_zh=None)`**
    (~dòng 215-310): gọi CHÍNH `build_canonical_lock(conn, name_zh)` (guard
    thật dùng khi dịch) — tìm entry `source_form == name_zh`,
    `entity_type == 'PERSON'`, `status == 'LOCKED'`,
    `canonical_value == name_vi`. `name_zh` ở đây BẮT BUỘC là Hán danh GỐC
    của người (`people.name_zh`), không phải name_zh thực tế ghi vào 1 dòng
    `name_vi_map` cụ thể — `written_zh` (tuỳ chọn) chỉ dùng để
    `can_lock_name_vi_map_row` sinh lý do nhanh, KHÔNG ảnh hưởng quyết định
    cuối. Trả `(locked, reason, conflicts)`; khi CONFLICT, `conflicts` là
    list `{'authority_source','canonical_value'}` của mọi claim đang tranh
    chấp. `build_canonical_lock` chính nó **không đổi**.

- `daoanh/app.py`
  - Import (~dòng 92-112): bỏ import trực tiếp `can_lock_name_vi_map_row`
    (nay chỉ dùng NỘI BỘ trong `canonical_lock.guard_locks_name`), thêm
    `guard_locks_name as _t_person_approve_guard_locks`.
  - `_t360_resolve_person_name_vi_source` (~dòng 7177-7200): badge "Đã
    duyệt"/xanh CHỈ khi `guard_locks_name(conn, people_name_zh,
    row['name_vi_final'], written_zh=row['name_zh'])` trả `locked=True`. Bỏ
    điều kiện SQL `name_zh IS NOT NULL AND name_zh != ''` cũ (không cần nữa
    — `guard_locks_name` tự xử lý đúng).
  - `api_admin_save_person_name_vi` (~dòng 24270-24395): cả 4 nhánh ghi
    (UPDATE thường, UPDATE fallback UNIQUE, INSERT thường, INSERT fallback
    UNIQUE) đều gọi `guard_locks_name(conn, name_zh, name_vi,
    written_zh=...)` NGAY SAU khi ghi, TRƯỚC `commit()`, trong CÙNG
    connection — `name_zh` luôn là Hán danh GỐC (`people.name_zh`), `written_zh`
    là giá trị thực tế vừa ghi vào dòng riêng. Nhánh INSERT fallback UNIQUE
    (trước đây hard-code `locked=False`) nay cũng hỏi `guard_locks_name` —
    bắt đúng case 2 người cùng Hán danh (B07/B08) đã được LOCK qua dòng của
    NGƯỜI KHÁC. `resp["lock_conflicts"]` thêm khi `locked=False` và có
    CONFLICT (list claim đang tranh chấp cho UI).

- `daoanh/scripts/t_backfill_person_approved.py`
  - Import: bỏ `can_lock_name_vi_map_row`, dùng `guard_locks_name`.
  - Xoá `predict_name_zh_after_write()` + `count_would_lock()` (đánh giá
    TỪNG người RIÊNG LẺ trước khi ai ghi — không thấy được ảnh hưởng qua lại
    cùng lượt). Thêm `execute_backfill_batch(conn, candidates)`: ghi TUẦN TỰ
    (y hệt SQL cũ của `--apply`) trong 1 transaction, gọi
    `guard_locks_name(conn, name_zh, name_vi, written_zh=written_zh)` NGAY
    SAU TỪNG DÒNG vừa ghi để đếm LOCK đúng ảnh hưởng qua lại (homonym/CONFLICT
    giữa 2 người cùng lượt).
  - `run()`: dry-run (mặc định hoặc `--apply --dry-run`) chạy
    `execute_backfill_batch` trong transaction rồi **ROLLBACK**; `--apply`
    thật backup (`backup_full_db`/`backup_name_vi_map_json`) TRƯỚC khi gọi
    `execute_backfill_batch`, rồi **COMMIT**. Không còn đếm trước riêng lẻ.
  - `do_revert()`: bọc `json.load(backup_json)` (đọc file backup toàn bảng)
    trong `try/except json.JSONDecodeError/OSError` — báo lỗi tiếng Việt,
    `sys.exit(2)`, không traceback (mục 5; trước đây chỉ manifest.json có
    try/except, backup_json chưa có).

## 2. Test đã chạy

### 2.1. py_compile + test có sẵn (không regression)

```
python -m py_compile app.py canonical_lock.py scripts/t_backfill_person_approved.py
  -> COMPILE_OK
python -X utf8 tests/test_t170_person_classify.py   -> 17 PASS · 0 FAIL
python -X utf8 tests/test_t170_verify_pipeline.py    -> 15 PASS · 0 FAIL
python -m pytest tests/test_t166_canonical_lock.py   -> 18 passed
```

### 2.2. QA4 harness C01–C15 (gọi THẬT `api_admin_save_person_name_vi` qua
Flask test_client trên SQLite tạm, đối chiếu `build_canonical_lock` thật)

Dùng lại harness có sẵn trong scratchpad (`qa4/ep_test.py`, `qa4/base.db` —
schema copy từ cây chính, dữ liệu test tổng hợp), chỉ sửa 1 dòng regex không
liên quan logic. 15/15 case: `approved` (response lưu) khớp đúng
`build_canonical_lock` thật — không còn case nào `approved=True` sai hoặc
`approved=False` sai:

| Case | Mô tả | approved | lock_that (build_canonical_lock) | Khớp |
|---|---|---|---|---|
| C01 | INSERT thường | True | True | ✅ |
| C02 | name_zh 1 chữ Hán ('覺') | False | False | ✅ |
| C03 | UPDATE đụng UNIQUE, giữ name_zh CŨ khác người (bug tìm thấy — xem mục 3) | False | False | ✅ (sau fix) |
| C04 | INSERT đụng UNIQUE → name_zh NULL | False | False | ✅ |
| C05 | tên không dấu | False | False | ✅ |
| C06 | chỉ còn từ danh hiệu | False | False | ✅ |
| C07 | tiền tố danh hiệu hợp lệ + tên | True | True | ✅ |
| C08 | 2 người cùng name_zh (đồng âm), người khác đã duyệt tên khác | False (CONFLICT) | False | ✅ |
| C09 | vn_person_authority.verified có giá trị khác | False (CONFLICT) | False | ✅ (badge reload — xem mục 4 giới hạn) |
| C10 | người có 2 dòng name_vi_map | False (CONFLICT) | False | ✅ |
| C11 | UPDATE thường | True | True | ✅ |
| C12 | people.name_zh NULL | False | False | ✅ |
| C13 | name_zh có dấu cách (không phải 1 run Hán liên tục) | False | False | ✅ |
| C14 | UPDATE đụng UNIQUE, dòng cũ ĐÃ cùng name_zh | True | True | ✅ |
| C15 | UPDATE đụng UNIQUE, dòng kia có final khác (chưa duyệt) → CONFLICT | False | False | ✅ |

Badge lúc lưu (`save_badge`) và lúc tải lại (`reload`, gọi trực tiếp
`_t360_resolve_person_name_vi_source`) khớp nhau ở **14/15** case; C09 có
chênh lệch đã hiểu rõ nguyên nhân — xem mục 4.

### 2.3. Bug tìm thấy và đã sửa trong lượt test này (ca C03)

Lần viết đầu `guard_locks_name` gọi `build_canonical_lock` bằng CHÍNH
`name_zh` **đã ghi vào dòng** (có thể LỆCH người thật khi đụng UNIQUE).
Ca C03: dòng `name_vi_map` của A003 giữ `name_zh` CŨ `"道信禪師"` (khác
`people.name_zh`="道信" thật của A003, do nhánh fallback UNIQUE không đổi
được `name_zh`). `build_canonical_lock("道信禪師")` vô tình khoá được đúng
chuỗi đó với đúng tên vừa lưu → báo `approved=True` SAI (Hán danh THẬT
"道信" của A003 không hề được khoá). **Đã sửa**: `guard_locks_name` luôn
nhận Hán danh GỐC (`people.name_zh`) làm tham số quyết định; `written_zh`
chỉ dùng để sinh lý do nhanh. Xác nhận lại bằng QA4: C03 → `approved=False`
đúng.

Ngược lại, case B07/B08 (xem 2.4) xác nhận thiết kế đúng: 2 người CÙNG
name_zh CÙNG muốn CÙNG name_vi — người ghi SAU (B08) bị đụng UNIQUE phải để
`name_zh=NULL` trên dòng CỦA RIÊNG MÌNH, nhưng Hán danh GỐC của B08 VẪN được
khoá đúng (qua dòng của B07) — `guard_locks_name` trả `True` đúng, vì
"guard có khoá đúng (name_zh, name_vi) này" không quan tâm dòng DB nào đứng
ra cung cấp lock.

### 2.4. QA4 harness B01–B11 (backfill, trên DB tạm `fake/` — KHÔNG đụng
`data/lineage.db` thật, file này không tồn tại trong worktree)

Dùng lại `qa4/bf_test.py`, chạy cả 2 mode:

**Mode `--clean`** (không có Admin duyệt lại sau backfill):

```
DRY-RUN: md5 DB TRƯỚC = SAU (KHÔNG ĐỔI)
  So nguoi khop tieu chi: 11
  So nguoi SE LOCK (dry-run, ghi trong transaction roi kiem, ROLLBACK): 4
APPLY: Da ghi INSERT=9 UPDATE=2
  LOCKED THAT (sau commit, build_canonical_lock thật): 4
DU DOAN SE LOCK=4  LOCKED THAT=4  -> KHOP
REVERT: DELETE=9 RESTORE=2 SKIP=0
BANG KHOP 100% TRUOC APPLY: True
```

| Case | Mô tả | se_lock (dry-run) | lock_that (apply) | Khớp |
|---|---|---|---|---|
| B01 | INSERT thường | True | True | ✅ |
| B02 | name_zh 1 chữ ('覺') | False | False | ✅ |
| B03 | tên không dấu | False | False | ✅ |
| B04 | UPDATE thường | True | True | ✅ |
| B05 | UPDATE đụng UNIQUE, giữ name_zh cũ lệch gốc | False | False | ✅ |
| B06 | INSERT đụng UNIQUE → name_zh NULL | False | False | ✅ |
| B07 | INSERT thường (1 trong 2 người cùng name_zh) | True | True | ✅ |
| B08 | INSERT đụng UNIQUE với B07 (cùng name_zh, cùng name_vi) → name_zh NULL nhưng VẪN lock qua dòng B07 | True | True | ✅ |
| B09 | 2 người cùng name_zh, name_vi KHÁC nhau → CONFLICT | False | False | ✅ |
| B10 | (cùng cặp B09) | False | False | ✅ |
| B11 | người khác đã duyệt tên khác cho cùng name_zh → CONFLICT | False | False | ✅ |

Dry-run dự đoán **khớp 100%** với kết quả apply thật (4/4) — đạt đúng yêu
cầu "không đếm trước từng người riêng lẻ", vì B08 CHỈ lock được khi tính
TUẦN TỰ sau khi B07 đã ghi trong CÙNG lượt (tính trước, riêng lẻ, sẽ cho
B08=False sai — đã xác nhận bằng cách chạy lại code CŨ, xem lịch sử sửa ở
mục 3 phía trên; bản cũ `count_would_lock`/`predict_name_zh_after_write`
cho `DU DOAN SE LOCK=3` LỆCH với `LOCKED THAT=4`).

**Mode mặc định** (giả lập Admin duyệt lại B01 + B04 SAU khi backfill chạy,
rồi revert): `REVERT` **SKIP đúng 2 dòng** Admin đã duyệt lại
(`id=1` B04, `id=7` B01) — không ghi đè; chỉ phục hồi/xoá 9 dòng còn lại.
Kết quả: `"chi khac o dong Admin duyet lai va giu dung gia tri Admin: True"`.

### 2.5. Edge case `do_revert` — backup JSON hỏng (mục 5)

Test riêng: manifest hợp lệ nhưng trỏ tới file `backup_json` có nội dung
JSON hỏng (`{not valid json`). Kết quả: `rc=2`, thông báo tiếng Việt rõ ràng
(`"LOI: file backup JSON ... khong dung dinh dang JSON (...)"`), **không có
traceback** trong stderr.

## 3. Thời gian đo build_canonical_lock (mục 6)

**KHÔNG đo được trên DB thật trong lượt này.** Worktree không có
`data/lineage.db` (đúng phạm vi "chỉ làm trong worktree", không chủ động mở
cây chính). Trong scratchpad chỉ có các bản sao DB **schema thật nhưng dữ
liệu tổng hợp nhỏ** (`qa4/base.db`, vài KB, ~15-20 dòng test) — đo thời gian
trên đó không phản ánh được quy mô thật (49.490 `people`, 46.822
`name_vi_map`) nên không ghi số liệu để tránh gây hiểu nhầm là benchmark
thật. Theo đúng hướng dẫn mục 6 ("nếu không có [bản sao đủ bảng nguồn trong
scratchpad], ghi rõ không đo được trên DB thật").

## 4. Giới hạn còn lại / chưa kiểm chứng

1. **C09 — badge reload vẫn xanh nhưng từ NGUỒN KHÁC (ngoài phạm vi sửa).**
   Khi nguồn `name_vi_map` (ưu tiên 0, dòng ~7177-7200) đúng đắn trả
   `locked=False` (CONFLICT), resolver rơi xuống ưu tiên 2
   (`vn_person_authority.status='verified'`, dòng ~7227-7247 — KHÔNG nằm
   trong phạm vi sửa được giao "~7165-7196") — nhánh này tự nó trả màu xanh
   nếu `status='verified'`, KHÔNG kiểm `name_vi` của dòng đó còn khớp giá
   trị đang hiển thị hay không. Đây là hành vi ĐỘC LẬP, có từ trước, không
   do bug Phương án A gây ra — xác nhận: dưới code CŨ (trước lượt sửa này),
   case C09 còn SAI NẶNG hơn (badge "Đã duyệt"/xanh ngay từ ưu tiên 0, vì
   `can_lock_name_vi_map_row` không biết CONFLICT). Lượt sửa này đã chặn
   đúng ưu tiên 0 không còn báo sai "Đã duyệt" — phần ưu tiên 2 hiện xanh vì
   lý do RIÊNG của nó nằm ngoài dòng được giao sửa; nêu rõ cho Admin quyết
   định có muốn mở rộng phạm vi sửa nhánh ưu tiên 2 không.
2. Chưa chạy `--apply` thật trên `data/lineage.db` — đúng yêu cầu, chỉ test
   trên DB tạm (`fake/`, `qa4/`), không đụng cây chính.
3. `people.source_origin` không đổi gì thêm (rủi ro 2 vẫn chờ Admin, như
   lượt trước).
4. Thời gian `build_canonical_lock` trên DB thật — không đo được (mục 3).
5. `admin/person.html` không sửa trong lượt này (không nằm trong 6 việc cần
   làm của Phương án A) — diff hiện tại trong worktree với file này là từ
   lượt sửa trước (QA_FIX, risk1), không do lượt này gây ra.

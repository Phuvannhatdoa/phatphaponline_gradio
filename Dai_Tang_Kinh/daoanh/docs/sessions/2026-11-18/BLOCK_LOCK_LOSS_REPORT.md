# Báo cáo — Chặn lưu person.html khi làm mất khoá người khác (2026-11-18)

Phạm vi: chỉ làm trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply`/`--revert` trên
`data/lineage.db` thật (file này không tồn tại trong worktree), không chạy
`dila_translate`, không đổi logic `people.source_origin` ngoài phạm vi đã có
(rủi ro 2 vẫn chờ Admin).

Backup trước khi sửa: `docs/sessions/2026-11-18/{app.py,canonical_lock.py,
person.html}.bak-block-lock-loss`.

## 1. File:dòng đã sửa

- `daoanh/canonical_lock.py`
  - Hàm mới `simulate_write_lock_impact(conn, exclude_person_id,
    candidate_name_zh, write_fn)` (ngay sau `guard_locks_name`, trước
    `_check_canonical_invention`): snapshot `build_canonical_lock(conn, V)`
    TRƯỚC cho từng chuỗi Hán `V` trong `candidate_name_zh`; mở
    `SAVEPOINT t_wbol`; gọi `write_fn(conn)` (thực thi ĐÚNG câu SQL ghi
    thật); snapshot lại SAU; luôn `ROLLBACK TO t_wbol; RELEASE t_wbol`
    (trong `finally`, cả khi `write_fn` raise); so khớp — nếu `V` nào đó
    chuyển từ `(LOCKED, value)` sang khác (CONFLICT/không khoá được/giá trị
    khác) thì liệt kê người khác (`people.name_zh = V AND id != exclude_person_id`)
    vào `affected`. Trả `{'blocked', 'affected', 'write_result'}`.
    `build_canonical_lock` chính nó **không đổi**.

- `daoanh/app.py`
  - Import (dòng ~112-118): thêm
    `simulate_write_lock_impact as _t_person_approve_simulate_impact`.
  - Hàm mới `_t_person_approve_write_name_vi(conn, person_id, name_zh,
    name_vi, new_origin, editor_email, now)` (ngay trước route, ~dòng
    24212): tách nguyên vẹn khối ghi cũ (UPDATE `people`, UPDATE
    `person_hanviet_debug`, upsert `name_vi_map` + 2 nhánh fallback
    `IntegrityError`, gọi `guard_locks_name`) thành 1 hàm KHÔNG tự
    commit/rollback, để gọi được 2 lần: 1 lần trong mô phỏng (bị rollback),
    1 lần thật.
  - `api_admin_save_person_name_vi` (~dòng 24310-24460): đọc `prow` (404
    check) + `new_origin` + `nrow_before` (name_zh HIỆN TẠI trên dòng
    `name_vi_map` riêng của người này, nếu có) — TOÀN BỘ là ĐỌC, chưa ghi gì.
    Gom `candidate_zh = [name_zh] + ([nrow_before.name_zh] nếu có)`. Gọi
    `simulate_write_lock_impact(conn, person_id, candidate_zh, _do_write)`.
    Nếu `blocked`: trả **409** `{ok:false, error_type:'would_break_other_lock',
    error: <câu tiếng Việt>, affected: [{id, name_vi_locked, name_zh}, ...]}` —
    KHÔNG ghi gì (savepoint đã tự rollback), KHÔNG `commit()`. Nếu không
    chặn: gọi lại `_do_write(conn)` THẬT (ngoài savepoint) rồi `conn.commit()`,
    giữ nguyên response/behavior Phương án A như trước.

- `daoanh/admin/person.html`
  - `saveNameEdit()` (~dòng 896-912): nhánh `if (!d.ok)` cũ (chỉ flash
    `d.error`) nay rẽ thêm: khi `d.error_type === 'would_break_other_lock'`
    và có `d.affected`, dựng câu tiếng Việt liệt kê từng người bị ảnh hưởng
    (`id`, tên đang khoá, chữ Hán) rồi `flash(..., false)`. Nhánh `else` giữ
    hành vi cũ. Cả 2 nhánh đều `return` TRƯỚC khi gọi `cancelNameEdit()` (kế
    thừa code cũ) — khối sửa tên KHÔNG bị đóng khi lỗi, đúng yêu cầu.
    `#hdr-name-msg` đã là sibling NGOÀI `#hdr-name-edit` từ QA fix trước nên
    thông báo hiện được ngay dù khối sửa còn mở.

## 2. Cách phát hiện (đã cài đúng như yêu cầu)

Trước khi ghi: đọc `name_zh` gốc của người đang sửa + `name_zh` hiện tại
trên dòng `name_vi_map` riêng (nếu có) → đây là tập chuỗi Hán "có thể bị ảnh
hưởng". Với mỗi chuỗi, hỏi `build_canonical_lock` (guard thật, giống hệt
cái dùng khi dịch) để biết ai đang LOCKED. Mở `SAVEPOINT`, chạy đúng logic
ghi thật trong `app.py` (không chép lại SQL riêng), hỏi lại
`build_canonical_lock` cho cùng các chuỗi đó, rồi `ROLLBACK TO SAVEPOINT` —
không để lại dấu vết trên `conn`/DB. Nếu bất kỳ chuỗi nào rớt từ LOCKED
xuống khác (CONFLICT hoặc không khoá được) → chặn, không ghi thật, trả 409.

## 3. Test đã chạy (DB tạm trong scratchpad, KHÔNG đụng `data/lineage.db` —
file này không tồn tại trong worktree)

### 3.1. py_compile + bộ test có sẵn (không regression)

```
python -m py_compile app.py canonical_lock.py          -> COMPILE_OK
python -m pytest tests/test_t166_canonical_lock.py -q   -> 18 passed
python -X utf8 tests/test_t170_person_classify.py       -> 17 PASS · 0 FAIL
python -X utf8 tests/test_t170_verify_pipeline.py       -> 15 PASS · 0 FAIL
```

### 3.2. Harness mới — gọi THẬT `api_admin_save_person_name_vi` qua Flask
`test_client`, DB sqlite tạm (schema subset khớp `data/lineage.db`, giống
pattern `tests/test_t50_auto_translate_person.py`: monkeypatch
`app.DB_PATH`, `app.verify_session`, `app._t427_session_email`)

| Ca | Setup | Kỳ vọng | Thực tế | Khớp |
|---|---|---|---|---|
| C08 | A008 lưu "Liễu Căn" cho `name_zh='了然'`; B008 đã LOCKED sẵn "Liễu Nhiên" trên CÙNG `name_zh` (đồng âm) | 409, DB không đổi | HTTP 409, `error_type=would_break_other_lock`, `affected=[{id:B008, name_vi_locked:"Lieu Nhien", name_zh:"了然"}]`, DB logic-hash trước=sau | ✅ |
| C03/S2 | A003 (name_zh gốc `道信`) có dòng `name_vi_map` riêng còn giữ `name_zh` CŨ `='慧遠'` (name_zh của C777, data ô nhiễm); C777 đã LOCKED "Tuệ Viễn" trên `慧遠` qua `vn_person_authority.verified`; A003 lưu tên mới đụng UNIQUE với 1 dòng decoy → rơi vào nhánh fallback UPDATE (giữ nguyên `name_zh='慧遠'`, chỉ nâng `approved_by`) | 409, DB không đổi | HTTP 409, `affected=[{id:C777, name_vi_locked:"Tue Vien", name_zh:"慧遠"}]`, DB logic-hash trước=sau | ✅ |
| NORMAL (lưu bình thường) | N001, `name_zh` duy nhất, không ai khác dùng chung | 200, approved theo guard thật | HTTP 200, `approved=true` | ✅ |
| C01 (INSERT thường) | Person mới, chưa có dòng `name_vi_map` | 200, approved=true | HTTP 200, `approved=true` | ✅ |
| C02 (`name_zh` 1 chữ Hán `覺`) | — | 200, approved=false, KHÔNG chặn (không ai LOCK được chuỗi 1 chữ) | HTTP 200, `approved=false`, không có `error_type` | ✅ |
| Tên không dấu | `name_vi="Dao Nguyen"` | 200, approved=false | HTTP 200, `approved=false` | ✅ |
| B không đang khoá | R005 chỉ ở mức CANDIDATE (`name_vi_map.auto`, chưa `approved_by`) trên `name_zh` dùng chung với Q004; Q004 lưu tên khác | KHÔNG chặn (R005 chưa từng LOCKED) dù trạng thái chung đổi CANDIDATE→CONFLICT | HTTP 200, không có `error_type`, `approved=false` (CONFLICT cho Q004 — đúng, nhưng không chặn vì R005 chưa LOCKED trước đó) | ✅ |

**7/7 case PASS.** Script test: đã chạy trong phiên này (không lưu lại dưới
dạng file test chính thức trong `tests/` vì nằm trong scratchpad của phiên —
nếu Admin muốn giữ lại như regression test thật, cần 1 lượt chuyển vào
`tests/test_t_person_approve_block_lock_loss.py`, chưa làm trong lượt này vì
không nằm trong yêu cầu).

### 3.3. Thời gian đo (mục 6 yêu cầu)

Mỗi lượt gọi `api_admin_save_person_name_vi` (bao gồm mô phỏng + ghi thật
khi không chặn) đo được **0.027 – 0.046 giây** trên DB test — dưới ngưỡng
~1s yêu cầu. **Lưu ý minh bạch:** DB test chỉ ~15-20 dòng (`people`,
`name_vi_map`), **KHÔNG đại diện** cho quy mô thật (49.490 `people`, 46.822
`name_vi_map`) — worktree không có `data/lineage.db` nên không đo được trên
DB thật trong lượt này (giống hạn chế đã ghi nhận ở các báo cáo trước của
cùng task). Về mặt thuật toán: chi phí thêm so với trước là gọi
`build_canonical_lock` thêm 2 lần/chuỗi `candidate_zh` (trước + sau mô
phỏng) — mỗi lần là 1 query `IN (han_runs)` có index, không quét toàn bảng —
nên kỳ vọng vẫn dưới 1s ở quy mô thật, nhưng **chưa đo thật được**.

### 3.4. Phát hiện quan trọng — raw file md5 KHÔNG phải invariant đáng tin
cho "DB không đổi"

Test riêng (`test_savepoint_sqlite2.py`, `test_savepoint_sqlite3_wal.py`,
scratchpad): mở connection, `SAVEPOINT`, `UPDATE`, `ROLLBACK TO SAVEPOINT`,
`RELEASE` — **KHÔNG hề `commit()`** — md5 của FILE `.db` trên đĩa vẫn đổi
mỗi lần (xác nhận cả ở journal mode mặc định và WAL). Đây là hành vi nội
bộ của SQLite (page/header housekeeping khi mở một write-transaction, dù
sau đó rollback), không phản ánh thay đổi DỮ LIỆU LOGIC. Vì vậy báo cáo này
dùng **hash nội dung logic** của các bảng bị ảnh hưởng (`people`,
`name_vi_map`, `person_hanviet_debug` — dump toàn bộ cột liên quan, sắp theo
khoá, hash) làm tiêu chí "DB không đổi" cho case bị chặn (mục 3.2 cột "DB
logic-hash trước=sau") — đây là tiêu chí ĐÚNG nghĩa hơn so với so khớp byte
file thô. Đã verify: ở mọi case 409, hash logic trước/sau giống nhau tuyệt
đối (0 dòng/cột đổi); raw-file md5 vẫn được in ra trong log test nhưng chỉ
để tham khảo, không dùng làm tiêu chí PASS/FAIL.

## 4. Giữ nguyên các phần đã có (không sửa lại)

- Backfill `scripts/t_backfill_person_approved.py` (dry-run/apply/revert):
  **không sửa**, đúng yêu cầu "nếu Admin chưa yêu cầu thì không tự thêm
  chặn cho backfill". **Rủi ro cần nêu rõ:** `execute_backfill_batch()`
  (xem `PHUONG_AN_A_GUARD_THAT_REPORT.md` mục 1) ghi TUẦN TỰ nhiều người
  trong 1 transaction và chỉ gọi `guard_locks_name` SAU từng dòng — nó
  **KHÔNG** có lớp chặn "mất khoá người khác" như endpoint `name_vi` vừa
  sửa trong báo cáo này. Nghĩa là nếu Admin chạy `--apply` backfill trên 1
  lô có người đồng âm với người ĐÃ LOCKED từ trước (ngoài lô), batch này
  VẪN có thể tạo CONFLICT làm mất khoá người đó, giống đúng cơ chế C08 —
  script hiện tại không phát hiện/không chặn case này. Chưa thêm chặn vì
  không nằm trong yêu cầu của lượt này; nêu rõ để Admin quyết có cần áp
  cùng cơ chế `simulate_write_lock_impact` cho backfill không.
- `people.source_origin`: không đổi logic (rủi ro 2 vẫn chờ Admin).
- `dila_translate`: không chạy.
- Guard thật `build_canonical_lock`/`SOURCE_LEVELS`/`_LOCK_FLAGS`: không đổi.

## 5. Chưa kiểm chứng / giới hạn còn lại

1. **Chưa test qua browser/click thật** trên `person.html` (worktree không
   có `data/lineage.db` nên không dựng được `app.py` full-stack để chạy UI
   thật qua trình duyệt) — đã verify bằng đọc lại code JS (cấu trúc
   if/else, brace khớp) + test HTTP thật qua Flask `test_client` (mục 3.2).
2. **Chưa đo thời gian trên DB thật** quy mô 49K/46K dòng (mục 3.3).
3. **Backfill chưa được áp cùng cơ chế chặn** (mục 4) — chờ Admin quyết.
4. Chưa chạy `--apply`/`--revert` thật trên `data/lineage.db` — đúng yêu
   cầu, chỉ test trên DB tạm.
5. Test harness mới (`test_block_lock_loss.py`) hiện nằm trong scratchpad
   phiên làm việc, chưa được copy vào `tests/` của worktree như 1 test
   chính thức — nếu Admin muốn giữ như regression test lâu dài, cần 1 lượt
   riêng để thêm vào `tests/`.

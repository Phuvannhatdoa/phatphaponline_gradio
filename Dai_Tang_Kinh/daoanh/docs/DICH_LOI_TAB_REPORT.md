# Tab "Dịch lỗi" — Dịch ID Person (translation_progress.html)

- Worktree: `C:\Users\Nam Thien\.claude\worktrees\t-dich-loi-tab` (nhánh `wt/t-dich-loi-tab`)
- Commit: `0c005417` (chưa merge vào `truyen-dang-the-pho-clean` — cần `wt_integrate.py` + Admin duyệt)
- Backup trước sửa: `docs/sessions/2026-11-18/{app.py,translation_progress.html,translation_runs.py}.pre-dich-loi-tab`

## 1. Root cause riêng: vì sao `translation_runs` không có dòng 422 identity_failed thật (A000076)

**Đã xác minh (không phải giả định):** `app.py` hàm `api_person_dila_translate`
(route `/daoanh/api/person/<id>/dila_translate`), nhánh `t166['identity_status']
== 'failed'` (422), gọi `_dila_run_log(...)` rồi **return luôn, KHÔNG
`conn.commit()`**. Hàm chạy trong `try: ... finally: conn.close()`.
`sqlite3.Connection.close()` **không tự commit** transaction đang mở — INSERT
từ `_dila_run_log` → `translation_runs.record_run()` bị **rollback câm lặng**.
Nhánh "done/fail" (dòng dưới) không bị lỗi này vì có `conn.commit()` sau khi
ghi `translation_cache`.

Bằng chứng (không đụng DB thật — dựng DB tạm cùng schema, xem
`scripts/t_dich_loi_selfcheck.py`, hàm `test_commit_bug_repro`):
```
[PASS] Tái hiện bug: INSERT không commit() -> mất sau close()
[PASS] Fix: INSERT + commit() -> còn sau close()
```
**Fix:** thêm `conn.commit()` ngay sau lời gọi `_dila_run_log` ở nhánh
identity_failed (app.py, trong hàm `api_person_dila_translate`).

**Phát hiện thêm (ngoài câu hỏi gốc, cùng gốc thiếu-commit/thiếu-log):** 3 nhánh
lỗi khác của CÙNG endpoint hoàn toàn **chưa từng gọi** `_dila_run_log`:
quota_exceeded (429), api_error/timeout (503), invalid_output (422 gate không
qua), invalid_json (500). Vì tab "Dịch lỗi" được Admin yêu cầu phải thấy cả
429/502/"lỗi khác", đã thêm log + commit cho cả 4 nhánh này (xem app.py diff).
Không đổi response/status code nào — chỉ thêm ghi nhật ký.

## 2. Chọn nguồn dữ liệu lỗi: `translation_runs` (không dùng `ps_seq_runs.jsonl`)

| | `translation_runs` (SQLite) | `ps_seq_runs.jsonl` | `t50_auto_translate_waitlist` |
|---|---|---|---|
| Ghi khi nào | MỌI lượt gọi `/dila_translate` (nút đơn **và** "Dịch Tuần Tự") | CHỈ khi bấm "Dịch Tuần Tự" (JS gọi riêng `ps_seq_log` sau fetch) | Chỉ worker nền "Dịch tự động" (pipeline khác hẳn, không qua route Admin đang dùng) |
| Truy vấn theo ID + "lượt gần nhất" | Có sẵn (SQL, có index `entity_id,source_type,model_id`) | Phải đọc cả file, dedupe thủ công | Không áp dụng (schema khác mục đích) |
| Lưu bền / idempotent-safe | Có (bảng đã tồn tại, chỉ-thêm) | Có nhưng file phẳng, không index | Có |

→ Chọn **`translation_runs`** vì là nguồn DUY NHẤT phủ cả nút "Dịch ngay/Dịch
lại" đơn lẻ (phần lớn lượt dịch thật) — dùng `ps_seq_runs.jsonl` sẽ cho tab
"Dịch lỗi" thiếu phần lớn lỗi. Không trộn thêm `t50_auto_translate_waitlist`
vì đó là pipeline "Dịch tự động" (nền, tab/nút riêng), không phải lỗi của
tab "Dịch ID Person" mà Admin đang hỏi.

## 3. Thay đổi

### Backend (`app.py`)
- Fix thiếu `conn.commit()` ở nhánh `identity_failed`.
- Thêm `_dila_run_log(...)+conn.commit()` ở 3 nhánh lỗi còn lại của
  `api_person_dila_translate` (quota/timeout-api_error/invalid_output/invalid_json).
- API mới `GET /daoanh/api/admin/dila_translate_errors?limit=&offset=`:
  - Lấy lượt **MỚI NHẤT** mỗi `entity_id` (source_type='dila_card') có
    `result != 'done'`, kèm `attempts` = tổng số lượt đã thử (mọi kết quả).
  - Join `people` lấy `name_zh`/`name_vi` — không có row thì trả rỗng, không bịa.
  - Yêu cầu `X-Session-Token` như các route admin khác. Read-only, 0 ALTER.
  - "Dịch lại thành công chuyển sang Đã lưu": **không cần code riêng** — khi
    dịch lại ra `done`, một dòng MỚI được insert (bảng chỉ-thêm) → dòng có
    `id` lớn nhất đổi thành `done` → sub-query loại ID khỏi kết quả.

### Frontend (`admin/translation_progress.html`)
- Thêm nút tab "⚠ Dịch lỗi" (có badge số lỗi hiện ngay khi mở trang, qua
  `psRefreshErrorBadge()` gọi trong `psInit()`).
- Bảng riêng `#ps-error-wrap`/`#ps-error-body` (không dùng chung `#ps-body`
  vì schema cột khác hẳn: Mã lỗi / Chi tiết lỗi / Cách sửa thủ công / Số lần
  thử / Thời điểm lỗi / Dịch lại).
- `psErrHint(error_type)`: văn bản hướng dẫn sửa tay cố định theo 7 loại lỗi
  (identity_failed, missing_fields, quota_exceeded, timeout, api_error,
  invalid_output, invalid_json) + nhánh "lỗi chưa phân loại" mặc định.
- `psRetryError()`: gọi lại **đúng** `/dila_translate?force=1` (không có
  endpoint "retry" riêng). Dùng `force=1` **bắt buộc** vì nhánh `fail`
  (missing_fields) đã ghi `translation_cache` dù thiếu trường (BUG-052
  cũ) — nếu không force, request chỉ trả lại cache cũ, trông như nút không
  làm gì. Các nhánh lỗi khác (identity_failed/quota/timeout/invalid_*)
  không ghi cache nên `force=1` với chúng vô hại.

### Test (`scripts/t_dich_loi_selfcheck.py`)
DB SQLite tạm trong `%TEMP%`, không đụng `data/lineage.db`. 10/10 PASS:
root-cause repro (2) + 8 case cho câu SQL mới (copy nguyên văn từ app.py để
tránh lệch khi sửa 1 bên quên sửa bên kia): identity_failed đơn,
fail→quota (lượt gần nhất đúng là quota, attempts=2), fail→done (rời khỏi
danh sách lỗi), timeout, join `people` có/không có row.

```
python -X utf8 scripts/t_dich_loi_selfcheck.py
→ ALL PASS (10/10)
```

## 4. Đã kiểm chứng / CHƯA kiểm chứng

**Đã kiểm chứng:**
- `python -m py_compile app.py scripts/t_dich_loi_selfcheck.py` — PASS.
- `node --check` trên bản sao các hàm JS mới (không đụng file UI qua shell
  — theo đúng ràng buộc "cấm ghi đè file UI", chỉ dùng tool Edit/Read sanctioned
  cho `translation_progress.html`, dùng `node --check` trên file JS riêng
  copy nội dung để kiểm cú pháp) — PASS.
- Logic SQL mới + hành vi "rời danh sách khi dịch lại thành công" — kiểm bằng
  DB tạm, 10/10 PASS (mục 3).
- Root cause thiếu `conn.commit()` — tái hiện được bằng DB tạm, khớp đúng mô
  tả triệu chứng Admin báo (A000076 422 identity_failed, _dila_run_log có
  chạy nhưng bảng rỗng).

**CHƯA kiểm chứng (cần Admin/app.py thật chạy):**
- Chưa chạy `app.py` thật (worktree không có `data/lineage.db` — `data/` không
  git-track, đúng như T50 robustness note trong memory) → **chưa gọi** route
  `GET /daoanh/api/admin/dila_translate_errors` hay `/dila_translate` qua
  HTTP thật, chưa mở browser xem tab render trên UI thật. Theo đúng ràng
  buộc "không gọi dila_translate để thử (tốn quota Codex)", và vì không có
  DB + server trong worktree nên dù muốn cũng không gọi HTTP thật được ở đây.
- Chưa xác nhận A000076 (lượt chạy thật của Admin) sẽ xuất hiện trong tab
  mới **sau khi fix được tích hợp vào cây chính và chạy lại 1 lượt dịch
  thật** — vì dòng 422 cũ (trước fix) đã bị mất, tab sẽ CHƯA thấy A000076
  cho tới khi dịch lại 1 lần nữa (hoặc Admin chấp nhận "từ nay log mới mới
  được tính").

## 5. Chưa làm / cần Admin quyết

- **Dòng trạng thái ở `home.html` (public, người dùng cuối):** CHƯA áp dụng.
  `home.html` là trang public (title "Đạo Ảnh", không phải trang admin) —
  hiển thị chi tiết lỗi dịch nội bộ ở đây không hợp lý/không cần thiết cho
  khách; đề xuất thay vào đó 1 dòng tổng quát kiểu "Đã dịch X/Y hồ sơ nhân
  vật sang tiếng Việt" (không lộ lỗi/Person ID), lấy qua 1 API public mới
  KHÔNG cần token (chỉ trả 2 số tổng, không trả danh sách/lỗi). Cách làm cụ
  thể nếu Admin chốt: (a) thêm route `GET /daoanh/api/public/dila_translate_stats`
  trả `{total, translated_saved}` (SELECT COUNT thuần, không JOIN người),
  (b) thêm 1 `<div>` nhỏ trong `home.html` + fetch khi trang load, patch qua
  anchor (không Write đè toàn file, theo đúng ràng buộc). Chưa làm vì cần
  Admin xác nhận nội dung câu chữ + có muốn public lộ số liệu này không.
- **Câu hỏi cho Admin:** (1) Có đồng ý mở rộng log cho cả 4 nhánh lỗi
  (quota/timeout/invalid_output/invalid_json) như đã làm, hay chỉ muốn fix
  đúng case identity_failed ban đầu? (2) Có cần `force=1` áp dụng luôn cho
  nút "Dịch lại" ở tab Person THƯỜNG (nút cũ `psTranslateOne`, đang KHÔNG
  force — nghi vấn bug riêng, *ngoài phạm vi task này*, chỉ phát hiện phụ)?
  (3) Nội dung dòng trạng thái `home.html` — đồng ý hướng "chỉ 2 số tổng,
  không lộ lỗi" không?

## 6. Tích hợp

Chưa merge vào cây chính. Khi Admin duyệt: chạy `scripts/wt_integrate.py`
từ nhánh `wt/t-dich-loi-tab` (commit `0c005417`) vào `truyen-dang-the-pho-clean`,
sau đó restart `app.py` để nạp route mới, rồi QA thật trên UI (mở
`translation_progress.html#t50` → tab Person → "⚠ Dịch lỗi").

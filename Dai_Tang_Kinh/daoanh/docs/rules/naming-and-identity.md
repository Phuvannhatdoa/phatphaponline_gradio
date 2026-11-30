# Quy tắc Naming & Identity — PTDA

## ID formats

| Entity | Canonical ID | Format | Table.column |
|--------|-------------|--------|-------------|
| Place | DILA Place ID | `PL000000000001` | `places.dila_id` |
| Person | DILA Person ID | `A000001` | `people.id` |
| Time | DILA Time ID | `T...` | `time_periods.time_id` |
| Event (T97) | UUID | `uuid` | `events.event_id` |
| Time mention | auto-increment | integer | `time_mentions.mention_id` |
| VN monk (không có DILA ID) | slug nội bộ | `vo_ngon_thong` | `vn_person_authority.id` |
| VN monk — ZQ Local ID | `Z` + 5 chữ số | `Z00001` (Trần Nhân Tông) | `vn_person_authority.zq_code` |

### ZQ Local ID (Admin 2026-11-10)

Mỗi thiền sư Việt Nam trong `vn_person_authority` có một mã ZQ Local ID, dùng song song với slug (`id`) và DILA ID (nếu có).

| Trường | Ghi chú |
|--------|---------|
| `zq_code` | Khóa định danh, dạng `Z\d{5}`, bất biến, không tái sử dụng |
| `id` (slug) | Khóa nội bộ cho TTL và anchor, không đổi |
| `name_vi` | Nguồn ZQLOCAL (`source_id = 5`), không ghi là DILA |
| `name_zh` | Chỉ điền khi đã kiểm chứng; để trống nếu chưa |
| `dila_id` | Nếu có, liên kết chứ không thay thế `zq_code` |
| `generation_order`, `is_lineage_founder`, `entity_type` | Số đời, cờ khai tổ, loại thực thể |
| `status` | `pending` / `verified` / `superseded` |
| `superseded_by` | `zq_code` của bản ghi thay thế, nếu cấp trùng |
| `verified_by`, `verified_at` | Ai xác nhận và thời điểm xác nhận |
| `ttl_filename` | File TTL liên kết; `manual:zq:<zq_code>` khi chưa có file |

**Quy tắc:**
1. Mã đã cấp không đổi và không cấp lại. Nếu sai, đánh dấu `superseded` và trỏ `superseded_by` sang mã đúng.
2. Tên không phải khóa. Đổi tên chỉ cập nhật `name_vi`/`name_zh`, không đổi `zq_code`.
3. Một người có tối đa một ZQ ID. Khi có DILA, giữ cả hai và liên kết (`owl:sameAs` trong TTL).
4. Cấp tuần tự từ `Z00001`, dải `Z00001`–`Z99999`.

Đã cấp: `Z00001` — Trần Nhân Tông (`tran_nhan_tong`).

**Ngoại lệ VN (Admin 2026-11-08):** thiền sư Việt Nam chưa có DILA ID dùng slug của `vn_person_authority.id` làm khóa khai tổ dòng (`scripts/anchors_khai_to_dong.json`, trường `id_source = vn_person_authority`). Slug không phải tên hiển thị và không được dùng để đoán ID DILA.

**Cảnh báo:** `people.id` = DILA person ID — **không có** field `people.dila_id`.

---

## Display name priority (person)

1. `people.name_vi` — nếu có (**100% filled**: 48.673/48.673 rows, xác minh DB thật 2026-09-06 — docs cũ ghi "0% filled" là LỖI THỜI, không dùng làm argument trong audit/fix nữa)
2. `people.name_zh` — Hán danh gốc
3. `people.name_en` — tiếng Anh
4. Fallback: DILA ID

---

## Display name priority (place)

1. `entity_claims (source=ZQLOCAL, confidence≥0.8)` — name_vi đã duyệt
2. `namevi_map_places.name_vi` — phiên âm tự động
3. `places.name_zh` — Hán danh gốc (DILA)
4. `places.name_en` — tiếng Anh (DILA)

---

## Alias và homonym

- Nhiều tên Việt có thể map cùng 1 DILA ID (alias).
- Không merge 2 DILA entity dù tên giống nhau — entity identity do DILA quyết định.
- Homonym (cùng tên, khác entity): phân biệt bằng DILA ID, không bằng tên.
- Search trả về list kết quả, không auto-merge.

---

## Tên sách / triều đại

Không suy dynasty hay tên sách từ context — chỉ dùng giá trị từ `source_book` hoặc `cbeta_ref` field.

---

## CBETA ref format

- Format: `T0123n0001_p0001a01` (CBETA canonical)
- Dùng làm link mở passage: `https://cbetaonline.dila.edu.tw/...`
- Không tự tạo CBETA ref từ title hay nhan đề.

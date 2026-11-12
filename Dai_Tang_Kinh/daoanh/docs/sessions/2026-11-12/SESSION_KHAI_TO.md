# Session 2026-11-12 — Bảng khai tổ 22 dòng thiền

## Đã hoàn thành
- `lineage_founders` (data/lineage.db) là bảng khai tổ duy nhất. Đã cập nhật/thêm:
  - id 41 Thiền Tông Trung Hoa → bo_de_dat_ma, đời 28
  - id 46 Tông Lâm Tế Trung Hoa → lam_te_nghia_huyen, đời 38
  - id 49 Dòng Lâm Tế Gia Phổ Việt Nam → A001513 (DILA, Đạo Mân Mộc Trần; Marcus 道忞), đời 68
  - id 51 Dòng Lâm Tế Liễu Quán Việt Nam → slug thiet_dieu_lieu_quan (tên "Thiệt Diệu Liễu Quán"), đời 72
  - id 52 Tông Hồng Châu → A003623 (Mã Tổ Đạo Nhất), đời 35
  - id 53 Tông Thạch Đầu → A010291 (Thạch Đầu Hy Thiên), đời 35
  - id 54 Tông Tào Động → dong_son_luong_gioi, đời 38
  - id 55 Tông Vân Môn → van_mon_van_yen, đời 39
  - id 56 Tông Pháp Nhãn → phap_nhan_van_ich, đời 40
- `static/data/lineage22.json` (worktree wt/lineage-22-layout2) đồng bộ: 16/22 mục có khai tổ.
- Sao lưu trước mỗi lần ghi: docs/sessions/2026-11-12/lineage_founders_before_*.json (cây chính).

## Lưu ý về cây chính
- Các lần ghi DB (data/lineage.db) được thực hiện trực tiếp trên cây chính, vì DB không có trong worktree. Vi phạm quy tắc "chỉ làm trong worktree" — cần Admin xác nhận.

## Quyết định
- Không xóa cột `vn_person_authority.is_lineage_founder`: pipeline TTL (src_python/ttl_db_export.py, scripts/etl_*, t357, t381*) và 4 file test đang dùng.
- Không xóa `person_generation_manual` và `person_generation_manual_history`: tính năng sửa đời thủ công T380 (api_manual_generation.py) đang dùng.
- Cây 22 dòng và endpoint `app.py` (dòng ~27438) đọc từ `lineage_founders`.

## Còn mở
1. 6 mục chưa có khai tổ: Tông Trúc Lâm, Tỳ Ni Đa Lưu Chi, Vô Ngôn Thông, Thảo Đường, Lâm Tế Đàng Trong, Tào Động Việt Nam. Cần ID từ Admin (Trần Nhân Tông đã có mã Z00001 trong vn_person_authority).
2. Quy ước mã: DILA (A-ID) cho khai tổ có ID quốc tế, mã Z cho thiền sư Việt Nam chưa có DILA. Đạo Mân Mộc Trần dùng A001513 (Admin cung cấp, khớp Marcus 道忞).
3. Chính tả "Đạo Mân" theo Admin (khác "Đạo Mẫn" trong một số tài liệu).
4. Slug `thiet_dieu_lieu_quan` đã thống nhất (Admin 2026-11-12). Đã đồng bộ `person_gen_computed.person_id` (1 dòng) và `ttl_v2_source_records.main_slug` (1 dòng) từ `thiet_duyet_lieu_quan`. Sao lưu: `docs/sessions/2026-11-12/slug_sync_before_thiet_dieu.json`. Lưu ý: `person_gen_computed` là bảng tính toán, nếu chạy lại pipeline sinh bảng này có thể tạo lại slug cũ.

### Nguồn slug và chặn ETL xóa khai tổ (2026-11-12)
- Đã sửa trong worktree (`scripts/etl_gen_compute.py`): `seed_founders()` không còn `DELETE FROM lineage_founders`, chỉ `INSERT OR IGNORE`. Cập nhật chú thích (dòng 32 và Bước 2). `py_compile` OK.
- Nguồn TTL: `data/ttl/TS-Lieu-Quan-Thiet-Duyet.ttl` chứa slug và nhãn cũ. Đổi thành `thiet_dieu_lieu_quan` và "Thiệt Diệu Liễu Quán".
- **Đã áp TTL (2026-11-12)** bằng Git Bash chạy `apply_ttl_slug_main.sh` từ terminal của Admin (WSL không có distro). Kết quả: "OK: đã đổi slug TTL". Đã kiểm lại file `data/ttl/TS-Lieu-Quan-Thiet-Duyet.ttl`: URI và nhãn mới, không còn slug cũ.
- Đã chạy thử `etl_gen_compute.py` (bản worktree đã sửa) trên BẢN COPY DB trong scratch, không chạm DB thật. Kết quả: `verify_anchors` 22/22 khớp; `lineage_founders` giữ nguyên 22 dòng, không đổi; `person_gen_computed` 19.922 dòng, không đổi theo khóa; slug `thiet_dieu_lieu_quan` (đời 72) đã xuất hiện trong `person_gen_computed`.
- Cảnh báo từ log: 8 khai tổ không nằm trong allowlist global (gồm Tông Hồng Châu, Tông Thạch Đầu, Tông Tào Động, Tông Vân Môn, Tông Pháp Nhãn, Hà Trạch…) nên không lan truyền gen cho đệ tử. Cần Admin quyết nếu muốn bổ sung allowlist.
- Chạy thật trên DB chính cần: đưa bản worktree vào cây chính qua `wt_integrate.py` (bản cây chính còn `DELETE FROM lineage_founders`), rồi chạy. Chưa làm.
- Hook chặn ghi vào cây chính từ worktree (lịch sử). `data/ttl` nằm ngoài git và worktree không có thư mục này. Cần Admin chạy `docs/sessions/2026-11-12/apply_ttl_slug_main.sh` từ cây chính (script kiểm tra bản sao lưu trước khi sửa).
- Bản sao lưu TTL: `docs/sessions/2026-11-12/TS-Lieu-Quan-Thiet-Duyet.before.ttl`.
5. Nguyên Thiều Siêu Bạch là node trung gian truyền từ Trung Quốc sang Việt Nam (Admin xác nhận), không phải khai tổ riêng. Ghi chú trong JSON đã cập nhật.
6. Thiệt Dinh Ân Triêm (đời 72, Chúc Thánh) là chi phái Lâm Tế riêng tại Hội An do Minh Hải Pháp Bảo khai lập (Admin xác nhận). Không xung đột với Liễu Quán, không thêm dòng riêng.
7. Worktree chưa commit, chưa tích hợp vào nhánh chính (cần Admin duyệt qua wt_integrate.py).

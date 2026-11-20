#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-person-approve (backfill) — Chuyển người đã duyệt tên Việt trên person.html
sang name_vi_map (để guard canonical_lock LOCK đúng)
=================================================================================

Bối cảnh
--------
Trước khi sửa `app.py` (POST /daoanh/api/admin/person/<id>/name_vi), endpoint
CHỈ ghi `people.name_vi` + `people.source_origin` KHÔNG có cờ 'approved' — tức
là KHÔNG CÓ cách nào tra ngược những người đã được Admin bấm lưu/duyệt trên
person.html trước ngày sửa (2026-11-18). Script này CHỈ tìm được những dòng mà
`people.source_origin` có chứa 'approved' (tiêu chí Admin yêu cầu) — tức là
NHỮNG DÒNG TỪ SAU KHI route mới chạy, không phải lịch sử cũ.

ĐÃ KIỂM CHỨNG (2026-11-18, đọc DB thật, read-only):
  SELECT source_origin, COUNT(*) FROM people GROUP BY source_origin;
  -> CHỈ 1 giá trị duy nhất trong toàn bộ 49.490 dòng: ('DILA', 49490).
  Không có dòng nào chứa 'approved' tại thời điểm viết script này. Do đó
  dry-run mặc định (tiêu chí A) sẽ luôn trả 0 dòng cho ĐẾN KHI admin bắt đầu
  dùng endpoint mới. KHÔNG CÓ tiêu chí thay thế đáng tin cậy để suy ngược
  "đã duyệt trên person" cho dữ liệu lịch sử — xem phần "Rủi ro / câu hỏi cho
  Admin" trong báo cáo đi kèm. Script hỗ trợ --source-origin-pattern để Admin
  tự đổi tiêu chí nếu có bằng chứng khác (ví dụ cột mới, log riêng).

Tiêu chí (mặc định, Admin có thể đổi bằng --source-origin-pattern)
-------------------------------------------------------------------
  A) people.name_vi KHÔNG rỗng
  B) people.source_origin LIKE '%approved%' (lower, không phân biệt hoa/thường)
  C) CHƯA có name_vi_map.name_vi_final (đã duyệt: name_vi_final IS NOT NULL
     AND approved_by IS NOT NULL) cho dila_id = người đó

[Phương án A, Admin chốt 2026-11-18] Con số "sẽ LOCK"/"đã LOCK" KHÔNG còn suy
diễn trước (không còn `count_would_lock`/`predict_name_zh_after_write` đánh
giá TỪNG người riêng lẻ TRƯỚC khi ai ghi). `execute_backfill_batch()` nay ghi
TUẦN TỰ từng dòng trong 1 transaction rồi gọi NGAY `canonical_lock.guard_locks_name`
(gọi CHÍNH `build_canonical_lock` — guard thật dùng khi dịch) SAU TỪNG DÒNG vừa
ghi — bắt đúng cả ảnh hưởng qua lại GIỮA CÁC NGƯỜI cùng lượt (ví dụ 2 người
`dila_id` khác nhau nhưng CÙNG `name_zh` — đồng âm/trùng Hán danh — ghi 2
`name_vi` khác nhau trong CÙNG lượt backfill sẽ CONFLICT với nhau; đánh giá
trước, riêng lẻ, không ai ghi trước, KHÔNG thể thấy ảnh hưởng này). Dry-run
chạy ĐÚNG vòng ghi này trong 1 transaction rồi ROLLBACK — số liệu in ra chính
xác NHƯ THẬT (không phải suy diễn), nhưng KHÔNG byte nào xuống đĩa.

Cách dùng
---------
    python -X utf8 scripts/t_backfill_person_approved.py                 # DRY-RUN (mặc định)
    python -X utf8 scripts/t_backfill_person_approved.py --dry-run       # tương đương
    python -X utf8 scripts/t_backfill_person_approved.py --apply         # ghi name_vi_map (có backup tự động + manifest revert)
    python -X utf8 scripts/t_backfill_person_approved.py --revert --manifest <path_manifest_json>  # revert ĐÚNG lượt chạy đó
    python -X utf8 scripts/t_backfill_person_approved.py --revert --manifest <path> --dry-run       # chỉ báo cáo, không ghi

Ghi (--apply)
-------------
- Backup `name_vi_map` TOÀN BẢNG ra JSON trước khi ghi: data/backups/name_vi_map_t_backfill_person_approved_<ts>.json
- Backup DB đầy đủ: data/backups/lineage.t_backfill_person_approved_<ts>.db (shutil.copy2)
- UPSERT theo dila_id (giống pattern admin_namevi_map_update / api_admin_save_person_name_vi):
    approved_by = 'backfill_from_person'  (để truy vết, KHÔNG trộn với approved_by thật của Admin)
    approved_at = thời điểm chạy script (ISO)
    name_vi_final = people.name_vi hiện tại
    name_zh = people.name_zh hiện tại (giữ nguyên nếu đã có để tránh UNIQUE conflict)
- Idempotent: dòng nào đã có name_vi_map.name_vi_final+approved_by thì bị tiêu
  chí C loại ngay từ dry-run, chạy lại --apply không ghi đè lần 2.
- [QA fix 3] Sau khi ghi, lưu thêm 1 file MANIFEST JSON
  (data/backups/name_vi_map_t_backfill_manifest_<ts>.json) ghi rõ, theo id
  name_vi_map thật:
    inserted_ids: dòng MỚI do lượt backfill này INSERT (chưa từng có trong
      name_vi_map trước khi chạy)
    updated_ids: dòng ĐÃ CÓ SẴN trong name_vi_map, bị lượt này UPDATE (ghi đè
      approved_by/approved_at/name_vi_final — và có thể name_vi/name_zh)
  cùng đường dẫn tới file backup JSON toàn bảng (giá trị CŨ, dùng để phục hồi
  updated_ids). Đây là input bắt buộc cho --revert.

Revert — [QA fix 3, 2026-11-18]
--------------------------------
TRƯỚC ĐÂY (SAI): script chỉ IN RA câu lệnh gợi ý
  `DELETE FROM name_vi_map WHERE approved_by='backfill_from_person' AND dila_id IN (...)`
Câu này XOÁ CẢ những dòng name_vi_map ĐÃ TỒN TẠI TRƯỚC KHI backfill chạy (dòng
chỉ bị UPDATE, không phải do backfill tạo ra) — revert kiểu đó làm MẤT VĨNH VIỄN
dữ liệu gốc của dòng đó (name_vi/name_zh/confidence/source cũ...), không phải
"revert" mà là xoá nhầm.

NAY: `--revert --manifest <path>` làm đúng theo loại hành động, không DELETE
theo điều kiện chung:
  - id thuộc inserted_ids  -> DELETE FROM name_vi_map WHERE id=? (dòng này do
    chính lượt backfill tạo ra, xoá theo id là an toàn).
  - id thuộc updated_ids   -> UPDATE phục hồi NGUYÊN VẸN giá trị cũ của đúng
    id đó, đọc từ file backup JSON toàn bảng đã lưu TRƯỚC khi ghi.
  - Trước khi xoá/phục hồi 1 dòng, kiểm `approved_by` HIỆN TẠI của dòng đó vẫn
    còn là 'backfill_from_person' — nếu Admin đã duyệt lại dòng này sau khi
    backfill chạy (approved_by đổi khác), SKIP, không ghi đè dữ liệu mới hơn.
  - Revert tự backup DB + JSON trước khi ghi (cùng rule với --apply).

KHÔNG tự chạy --apply trên cây chính trong lượt build này (chỉ dry-run).
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

# [QA fix 2 lan 2, 2026-11-18] import canonical_lock tu daoanh/
# (script nam trong scripts/) — pattern giong scripts/t166_identity_audit.py:240-244.
DAOANH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DAOANH not in sys.path:
    sys.path.insert(0, DAOANH)
# [Phuong an A, Admin chot 2026-11-18] guard_locks_name = QUYET DINH CUOI
# "dong name_vi_map nay guard THAT (build_canonical_lock) co khoa duoc
# khong", dung CHUNG voi app.py (api_admin_save_person_name_vi +
# _t360_resolve_person_name_vi_source) — KHONG con tu doan truoc khi ghi
# (count_would_lock/predict_name_zh_after_write cu danh gia TUNG nguoi RIENG
# LE, truoc khi ghi ai ca, nen khong thay duoc anh huong qua lai giua cac
# nguoi CUNG luot — vi du 2 nguoi dila_id khac nhau nhung CUNG name_zh
# (dong am) ghi 2 name_vi khac nhau trong CUNG 1 luot backfill se CONFLICT
# voi nhau, chi build_canonical_lock DOC DUOC SAU KHI DA GHI ca 2 moi thay).
from canonical_lock import guard_locks_name  # noqa: E402

# [QA lan 3 fix, 2026-11-18] DB_PATH/BACKUP_DIR truoc day la duong dan TUONG
# DOI theo cwd ('data/lineage.db') — chay script tu mot cwd khac (khong dung
# tai daoanh/) se tro sai file hoac bao loi "khong tim thay". Tinh theo vi tri
# FILE NAY (DAOANH = thu muc cha cua scripts/) de luon dung bat ke cwd nao.
DB_PATH = os.path.join(DAOANH, 'data', 'lineage.db')
BACKUP_DIR = os.path.join(DAOANH, 'data', 'backups')

# Cột đầy đủ của name_vi_map theo đúng CREATE TABLE thật (SCHEMA.md / PRAGMA
# table_info đã đọc trên DB thật 2026-11-18) — dùng để phục hồi nguyên vẹn 1
# dòng khi --revert (updated_ids).
NAME_VI_MAP_COLUMNS = [
    'name_vi', 'name_zh', 'birth_year', 'death_year', 'bio_snippet',
    'dila_id', 'marcus_ids', 'source', 'confidence', 'created_at',
    'name_vi_auto', 'name_vi_final', 'approved_by', 'approved_at',
]


def connect(db_path):
    conn = sqlite3.connect(db_path, timeout=60)
    conn.row_factory = sqlite3.Row
    return conn


def find_candidates(conn, source_origin_pattern):
    """Tiêu chí A+B+C. source_origin_pattern là chuỗi LIKE (đã có %...%)."""
    rows = conn.execute(
        """
        SELECT p.id AS dila_id, p.name_zh, p.name_vi, p.source_origin
        FROM people p
        WHERE p.name_vi IS NOT NULL AND TRIM(p.name_vi) != ''
          AND lower(p.source_origin) LIKE lower(?)
          AND NOT EXISTS (
                SELECT 1 FROM name_vi_map n
                WHERE n.dila_id = p.id
                  AND n.name_vi_final IS NOT NULL AND TRIM(n.name_vi_final) != ''
                  AND n.approved_by IS NOT NULL AND TRIM(n.approved_by) != ''
          )
        ORDER BY p.id
        """,
        (source_origin_pattern,)
    ).fetchall()
    return rows


def execute_backfill_batch(conn, candidates):
    """[Phương án A, Admin chốt 2026-11-18] Chạy ĐÚNG 1 lượt ghi name_vi_map
    (y hệt thao tác SQL của --apply) trong transaction HIỆN TẠI của `conn`,
    rồi đếm LOCK bằng `guard_locks_name` (CHÍNH build_canonical_lock — guard
    thật) NGAY SAU TỪNG DÒNG VỪA GHI — không tính trước riêng từng người.

    Lý do bắt buộc phải ghi trước rồi mới đếm: canonical_lock nguồn #6 khớp
    theo `name_zh IN (han_runs)`, KHÔNG phân biệt dila_id — 2 người KHÁC
    dila_id nhưng CÙNG name_zh (đồng âm/trùng Hán danh) ghi 2 name_vi KHÁC
    NHAU trong CÙNG 1 lượt backfill sẽ CONFLICT với nhau. Tính trước (đánh
    giá từng người riêng lẻ, chưa ai ghi) không thể thấy ảnh hưởng này; phải
    ghi tuần tự rồi kiểm NGAY sau mỗi dòng mới bắt đúng ảnh hưởng qua lại.

    KHÔNG tự commit/rollback — hàm gọi (run()) quyết định: dry-run ROLLBACK,
    --apply commit sau khi backup.

    Trả dict:
      n_inserted, n_updated       : số dòng ghi theo loại (để log + manifest)
      n_would_lock, n_would_not_lock : đếm bằng guard_locks_name SAU khi ghi
      inserted_ids, updated_ids   : id name_vi_map theo loại (cho manifest/revert)
      rows_detail                 : list dict mỗi candidate — dila_id, name_zh,
                                     name_vi, written_zh (name_zh THẬT đã ghi),
                                     se_lock, ly_do, conflicts (cho report mẫu)
    """
    now = datetime.now().isoformat(timespec='seconds')
    n_inserted = 0
    n_updated = 0
    n_lock = 0
    n_not_lock = 0
    inserted_ids = []
    updated_ids = []
    rows_detail = []

    for r in candidates:
        dila_id = r['dila_id']
        name_zh = r['name_zh']
        name_vi = r['name_vi']
        written_zh = name_zh

        existing = conn.execute(
            "SELECT id FROM name_vi_map WHERE dila_id = ? ORDER BY confidence DESC, id ASC LIMIT 1",
            (dila_id,)
        ).fetchone()
        if existing:
            try:
                conn.execute(
                    "UPDATE name_vi_map SET name_vi=?, name_vi_final=?, name_zh=?, "
                    "    approved_by='backfill_from_person', approved_at=? WHERE id=?",
                    (name_vi, name_vi, name_zh, now, existing['id'])
                )
            except sqlite3.IntegrityError:
                conn.execute(
                    "UPDATE name_vi_map SET name_vi_final=?, "
                    "    approved_by='backfill_from_person', approved_at=? WHERE id=?",
                    (name_vi, now, existing['id'])
                )
                row_after = conn.execute(
                    "SELECT name_zh FROM name_vi_map WHERE id=?", (existing['id'],)
                ).fetchone()
                written_zh = row_after['name_zh'] if row_after else None
            updated_ids.append(existing['id'])
            n_updated += 1
        else:
            try:
                cur = conn.execute(
                    "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, "
                    "    approved_by, approved_at, confidence, created_at) "
                    "VALUES (?,?,?,?, 'backfill_from_person', ?, 1.0, ?)",
                    (name_vi, name_vi, name_zh, dila_id, now, now)
                )
            except sqlite3.IntegrityError:
                # [QA fix 2 ghi chu, giu nguyen] Khop voi app.py
                # api_admin_save_person_name_vi (dung UNIQUE conflict -> ghi
                # name_zh=NULL de khong dung dong khac) — dong nay chac chan
                # KHONG LOCK duoc (name_zh=NULL), guard_locks_name duoi day se
                # tu bao dung ly do, khong can doan truoc.
                cur = conn.execute(
                    "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, "
                    "    approved_by, approved_at, confidence, created_at) "
                    "VALUES (?,?,NULL,?, 'backfill_from_person', ?, 1.0, ?)",
                    (name_vi, name_vi, dila_id, now, now)
                )
                written_zh = None
            inserted_ids.append(cur.lastrowid)
            n_inserted += 1

        # Dem LOCK NGAY SAU KHI GHI dong nay — build_canonical_lock doc dung
        # trang thai DB tai thoi diem nay (da co anh huong cua MOI dong ghi
        # TRUOC no trong CUNG luot, bao gom ca CONFLICT dong am giua 2 nguoi).
        # [Phuong an A, bat bang QA4 C03/B07/B08] Tham so DAU phai la `name_zh`
        # (Han danh GOC cua nguoi nay) — KHONG phai `written_zh` (name_zh
        # THUC TE da ghi vao dong rieng cua nguoi nay, co the lech do fallback
        # UNIQUE). `written_zh` chi dung lam tham so `written_zh=` de sinh ly
        # do nhanh ("lech goc") khi khong lock duoc.
        locked, reason, conflicts = guard_locks_name(
            conn, name_zh, name_vi, written_zh=written_zh)
        if locked:
            n_lock += 1
        else:
            n_not_lock += 1
        rows_detail.append({
            'dila_id': dila_id, 'name_zh': name_zh, 'name_vi': name_vi,
            'written_zh': written_zh, 'se_lock': locked, 'ly_do': reason,
            'conflicts': conflicts,
        })

    return {
        'n_inserted': n_inserted, 'n_updated': n_updated,
        'n_would_lock': n_lock, 'n_would_not_lock': n_not_lock,
        'inserted_ids': inserted_ids, 'updated_ids': updated_ids,
        'rows_detail': rows_detail,
    }


def backup_name_vi_map_json(conn):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    rows = [dict(r) for r in conn.execute('SELECT * FROM name_vi_map').fetchall()]
    path = os.path.join(BACKUP_DIR, f'name_vi_map_t_backfill_person_approved_{ts}.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print(f'[backfill] Backup name_vi_map ({len(rows)} dong) -> {path}')
    return path


def backup_full_db(db_path):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    dst = os.path.join(BACKUP_DIR, f'lineage.t_backfill_person_approved_{ts}.db')
    shutil.copy2(db_path, dst)
    print(f'[backfill] Backup full DB -> {dst}')
    return dst


def write_manifest(backup_json_path, backup_db_path, inserted_ids, updated_ids):
    """[QA fix 3] Manifest 1 lượt --apply — input bắt buộc cho --revert.
    Lưu riêng id INSERT và id UPDATE để revert xử lý đúng từng loại, không
    DELETE theo điều kiện chung (xem docstring đầu file).

    [QA fix 3, lần 2 — QA lần 2 2026-11-18] `backup_json`/`backup_db` lưu bằng
    os.path.abspath — nếu Admin sau này chạy --revert từ một cwd khác (không
    đứng tại daoanh/), đường dẫn tương đối cũ (`data/backups/...`) có thể trỏ
    sai chỗ hoặc không tìm thấy file; abspath cố định tại thời điểm --apply
    chạy nên không phụ thuộc cwd lúc --revert.
    """
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    path = os.path.join(BACKUP_DIR, f'name_vi_map_t_backfill_manifest_{ts}.json')
    data = {
        'created_at': datetime.now().isoformat(timespec='seconds'),
        'backup_json': os.path.abspath(backup_json_path),
        'backup_db': os.path.abspath(backup_db_path),
        'inserted_ids': inserted_ids,
        'updated_ids': updated_ids,
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f'[backfill] Manifest (id INSERT/UPDATE cho --revert) -> {path}')
    return path


def run(db_path, dry_run, apply_, source_origin_pattern, sample_n=20):
    """[Phương án A, Admin chốt 2026-11-18] Dry-run và --apply chạy ĐÚNG CÙNG
    1 vòng ghi (`execute_backfill_batch`) trong CÙNG 1 transaction — không
    còn đếm trước từng người riêng lẻ (count_would_lock/predict_name_zh_after_write
    cũ, đã bỏ):
      - Không --apply (mặc định) hoặc --apply kèm --dry-run: ghi trong
        transaction rồi ROLLBACK ngay — không có byte nào xuống đĩa, nhưng
        số liệu LOCK đếm được chính xác NHƯ THẬT vì build_canonical_lock đọc
        đúng trạng thái DB (trong transaction) sau khi đã ghi.
      - --apply (không kèm --dry-run): backup TRƯỚC khi ghi (để updated_ids
        còn phục hồi được giá trị CŨ khi --revert), ghi trong transaction,
        rồi COMMIT — số liệu LOCK in ra là số liệu THẬT đã xảy ra, không phải
        dự đoán.
    """
    apply_for_real = apply_ and not dry_run
    conn = connect(db_path)
    try:
        candidates = find_candidates(conn, source_origin_pattern)

        backup_db_path = None
        backup_json_path = None
        if apply_for_real and candidates:
            # Backup PHẢI chạy TRƯỚC batch ghi (đọc state name_vi_map còn
            # NGUYÊN giá trị cũ) — backup_full_db copy file trên đĩa (an toàn
            # vì SQLite chưa flush gì khi transaction chưa commit);
            # backup_name_vi_map_json SELECT qua chính `conn` nên phải chạy
            # trước khi `execute_backfill_batch` ghi bất kỳ dòng nào.
            backup_db_path = backup_full_db(db_path)
            backup_json_path = backup_name_vi_map_json(conn)

        result = execute_backfill_batch(conn, candidates)

        mode = 'APPLY (da ghi + commit)' if apply_for_real else 'DRY-RUN (ghi trong transaction, se ROLLBACK)'
        print(f'=== T-backfill-person-approved — {mode} ===')
        print(f'Tieu chi source_origin LIKE: {source_origin_pattern!r}')
        print(f'So nguoi khop tieu chi (A+B+C): {len(candidates)}')
        verb = 'DA LOCK' if apply_for_real else 'SE LOCK (dung guard_locks_name=build_canonical_lock THAT, ghi trong transaction roi kiem, chua commit)'
        print(f'So nguoi {verb}: {result["n_would_lock"]}')
        print(f'So nguoi KHONG LOCK duoc (xem ly do tung dong o mau duoi day): {result["n_would_not_lock"]}')
        print(f'Mau {min(sample_n, len(result["rows_detail"]))} ID dau:')
        for d in result['rows_detail'][:sample_n]:
            extra = ''
            if not d['se_lock']:
                extra = f"  ly_do_khong_lock={d['ly_do']!r}"
                if d['conflicts']:
                    extra += f"  conflicts={d['conflicts']!r}"
            print(
                f"  {d['dila_id']}  name_zh={d['name_zh']!r}  name_vi={d['name_vi']!r}  "
                f"written_zh={d['written_zh']!r}  se_lock={d['se_lock']}{extra}"
            )
        if not candidates:
            print('(0 dong khop — xem docstring: truoc khi sua app.py, source_origin')
            print(' chi co 1 gia tri "DILA" trong toan bo 49.490 dong, khong co lich su')
            print(' "approved" de backfill nguoc. Dong sau nay se xuat hien khi Admin')
            print(' dung endpoint moi /daoanh/api/admin/person/<id>/name_vi.)')

        if not apply_:
            conn.rollback()
            print()
            print('[backfill] Khong ghi gi (dry-run mode, da ROLLBACK). Dung --apply de ghi name_vi_map.')
            return 0

        if dry_run:
            conn.rollback()
            print('[backfill] --apply duoc truyen nhung --dry-run cung duoc truyen -> uu tien dry-run, da ROLLBACK, KHONG ghi.')
            return 0

        if not candidates:
            conn.rollback()
            print('[backfill] --apply: khong co dong nao de ghi.')
            return 0

        conn.commit()
        print(f"[backfill] Da ghi: INSERT={result['n_inserted']}, UPDATE={result['n_updated']}, "
              f"tong={result['n_inserted'] + result['n_updated']}")

        manifest_path = write_manifest(
            backup_json_path, backup_db_path, result['inserted_ids'], result['updated_ids'])
        print('[backfill] De REVERT DUNG lo nay (KHONG dung DELETE theo approved_by chung —')
        print(' se xoa nham ca nhung dong name_vi_map da ton tai truoc do, chi bi UPDATE):')
        print(f'  python -X utf8 scripts/t_backfill_person_approved.py --revert --manifest {manifest_path}')
        return 0
    finally:
        conn.close()


def do_revert(db_path, manifest_path, dry_run_revert):
    """[QA fix 3, 2026-11-18] Revert dung tung dong theo loai hanh dong da
    ghi trong manifest (xem write_manifest / docstring dau file). KHONG
    DELETE theo dieu kien chung approved_by='backfill_from_person'.

    [QA fix 3, lan 2 - QA lan 2 2026-11-18] Neu file manifest hoac file backup
    JSON (backup_json trong manifest) khong ton tai -> in thong bao tieng Viet
    ro rang va thoat voi ma loi (sys.exit), KHONG de FileNotFoundError nem
    traceback tho ra man hinh (nguoi dung cuoi la Admin no-code, khong doc
    duoc traceback Python)."""
    if not os.path.isfile(manifest_path):
        print(f'[backfill] LOI: khong tim thay file manifest tai: {manifest_path}', file=sys.stderr)
        print('[backfill] Kiem tra lai duong dan --manifest da truyen, hoac lo --apply', file=sys.stderr)
        print('[backfill] tuong ung co thuc su chay va ghi ra manifest hay chua.', file=sys.stderr)
        sys.exit(2)

    # [QA lan 3 fix, 2026-11-18] File manifest hong (JSON loi cu phap) hoac
    # thieu khoa 'backup_json' truoc day nem JSONDecodeError/KeyError thang
    # ra man hinh (traceback Python) — Admin no-code khong doc duoc. Bat loi,
    # bao tieng Viet ro rang, thoat voi ma khac 0.
    try:
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
    except json.JSONDecodeError as exc:
        print(f'[backfill] LOI: file manifest {manifest_path} khong dung dinh dang JSON ({exc}).', file=sys.stderr)
        print('[backfill] File co the bi hong hoac bi sua tay. Khong the revert an toan.', file=sys.stderr)
        sys.exit(2)
    except OSError as exc:
        print(f'[backfill] LOI: khong doc duoc file manifest {manifest_path} ({exc}).', file=sys.stderr)
        sys.exit(2)

    if not isinstance(manifest, dict) or 'backup_json' not in manifest:
        print(f'[backfill] LOI: file manifest {manifest_path} thieu khoa "backup_json" bat buoc.', file=sys.stderr)
        print('[backfill] File manifest nay co ve khong phai do --apply cua script nay tao ra.', file=sys.stderr)
        sys.exit(2)

    backup_json_path = manifest['backup_json']
    inserted_ids = manifest.get('inserted_ids', [])
    updated_ids = manifest.get('updated_ids', [])

    if not os.path.isfile(backup_json_path):
        print(f'[backfill] LOI: manifest {manifest_path} tro toi file backup JSON', file=sys.stderr)
        print(f'[backfill] khong con ton tai: {backup_json_path}', file=sys.stderr)
        print('[backfill] Khong the revert an toan vi khong co gia tri CU de phuc hoi', file=sys.stderr)
        print('[backfill] updated_ids. Kiem tra file co bi xoa/di chuyen khong.', file=sys.stderr)
        sys.exit(2)

    # [Phương án A, mục 5, Admin chốt 2026-11-18] File backup_json hong (JSON
    # loi cu phap) hoac khong doc duoc truoc day nem thang
    # json.JSONDecodeError/OSError ra man hinh (traceback Python) — Admin
    # no-code khong doc duoc. Bat loi, bao tieng Viet ro rang, thoat ma 2,
    # giong pattern da dung cho manifest.json o tren.
    try:
        with open(backup_json_path, 'r', encoding='utf-8') as f:
            backup_rows = json.load(f)
    except json.JSONDecodeError as exc:
        print(f'[backfill] LOI: file backup JSON {backup_json_path} khong dung dinh dang JSON ({exc}).', file=sys.stderr)
        print('[backfill] File co the bi hong hoac bi sua tay. Khong the revert an toan.', file=sys.stderr)
        sys.exit(2)
    except OSError as exc:
        print(f'[backfill] LOI: khong doc duoc file backup JSON {backup_json_path} ({exc}).', file=sys.stderr)
        sys.exit(2)
    backup_by_id = {row['id']: row for row in backup_rows}

    print('=== T-backfill-person-approved — REVERT REPORT ===')
    print(f'Manifest: {manifest_path}')
    print(f'Backup JSON (gia tri cu, dung de phuc hoi updated_ids): {backup_json_path}')
    print(f'So dong do backfill INSERT (se DELETE theo id): {len(inserted_ids)}')
    print(f'So dong do backfill UPDATE (se phuc hoi gia tri cu theo id): {len(updated_ids)}')

    if dry_run_revert:
        print('[backfill] --revert --dry-run: KHONG ghi gi, chi bao cao.')
        return 0

    conn = connect(db_path)
    try:
        # An toan: backup truoc khi revert, giong rule bat buoc cua moi migration.
        backup_full_db(db_path)
        backup_name_vi_map_json(conn)

        n_deleted = 0
        n_restored = 0
        n_skipped = 0

        for rid in inserted_ids:
            row = conn.execute(
                "SELECT approved_by FROM name_vi_map WHERE id=?", (rid,)
            ).fetchone()
            if not row:
                continue
            if row['approved_by'] != 'backfill_from_person':
                print(f"  [skip] id={rid} approved_by da doi ({row['approved_by']!r}) -> KHONG xoa.")
                n_skipped += 1
                continue
            conn.execute("DELETE FROM name_vi_map WHERE id=?", (rid,))
            n_deleted += 1

        for rid in updated_ids:
            row = conn.execute(
                "SELECT approved_by FROM name_vi_map WHERE id=?", (rid,)
            ).fetchone()
            if not row:
                print(f"  [skip] id={rid} khong con trong bang (da bi xoa noi khac) -> bo qua.")
                n_skipped += 1
                continue
            if row['approved_by'] != 'backfill_from_person':
                print(f"  [skip] id={rid} approved_by da doi ({row['approved_by']!r}) -> KHONG phuc hoi (tranh de mat du lieu moi hon).")
                n_skipped += 1
                continue
            old = backup_by_id.get(rid)
            if not old:
                print(f"  [warn] id={rid} khong tim thay trong backup_json -> bo qua (khong the phuc hoi an toan).")
                n_skipped += 1
                continue
            set_clause = ', '.join(f'{c}=?' for c in NAME_VI_MAP_COLUMNS)
            params = [old.get(c) for c in NAME_VI_MAP_COLUMNS] + [rid]
            conn.execute(
                f"UPDATE name_vi_map SET {set_clause} WHERE id=?",
                params
            )
            n_restored += 1

        conn.commit()
        print(f'[backfill] Revert xong: DELETE={n_deleted}, RESTORE={n_restored}, SKIP={n_skipped}')
        return 0
    finally:
        conn.close()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(
        description='Backfill name_vi_map cho nguoi da duyet tren person.html (tieu chi source_origin LIKE)'
    )
    ap.add_argument('--dry-run', action='store_true', help='chi in bao cao, khong ghi (mac dinh khi khong co --apply); voi --revert: chi bao cao, khong revert')
    ap.add_argument('--apply', action='store_true', help='ghi name_vi_map (co backup tu dong + manifest truoc khi ghi)')
    ap.add_argument('--revert', action='store_true', help='phuc hoi dung lo --apply theo --manifest (KHONG dung DELETE theo dieu kien chung)')
    ap.add_argument('--manifest', default=None, help='duong dan file manifest JSON tao ra khi --apply (bat buoc voi --revert)')
    ap.add_argument('--source-origin-pattern', default='%approved%',
                     help="tieu chi LIKE tren people.source_origin (mac dinh '%%approved%%')")
    ap.add_argument('--sample', type=int, default=20, help='so dong mau in ra (mac dinh 20)')
    ap.add_argument('--db-path', default=DB_PATH,
                     help=f'duong dan file SQLite (mac dinh {DB_PATH!r}) — dung de test tren DB tam, KHONG doi khi chay thuc te')
    args = ap.parse_args()

    if args.revert:
        if not args.manifest:
            print('[backfill] --revert can --manifest <path>.', file=sys.stderr)
            sys.exit(1)
        sys.exit(do_revert(args.db_path, args.manifest, dry_run_revert=args.dry_run))

    sys.exit(run(args.db_path, dry_run=args.dry_run, apply_=args.apply,
                 source_origin_pattern=args.source_origin_pattern, sample_n=args.sample))

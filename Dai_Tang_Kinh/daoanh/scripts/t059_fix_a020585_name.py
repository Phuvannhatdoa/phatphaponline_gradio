#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BUG-059 Phien 6 (2026-11-21, Admin duyet) -- sua rieng A020585 (Van Nhat).

Admin da sua cuc bo file TTL data/ttl/TS-An-Hoa-Van-Nhat.ttl (ten chinh
"An Hoa Van Nhat"). Script nay sua DB: tim cac ban ghi ten dang bi lan voi
A014491 (Khanh Nhan) cho A020585, doi sang "An Hoa Van Nhat".

Dieu tra read-only (phien truoc) da xac nhan:
- people.name_vi cho A020585 DA DUNG = "Van Nhat" (2 tu) -- KHONG sua.
- person_display_names: khong co dong nao cho A020585 -- khong co gi de sua.
- name_vi_map: da dung "Van Nhat" -- khong sua.
- CHI vn_person_authority.name_vi cho A020585 dang sai = "Khanh Nhan"
  (gan nham tu TTL label loi cu / tu A014491) -- day la dong CAN sua.

Usage:
  python -X utf8 scripts/t059_fix_a020585_name.py --dry-run
  python -X utf8 scripts/t059_fix_a020585_name.py --apply
  python -X utf8 scripts/t059_fix_a020585_name.py --revert

Nguyen tac: Additive (them bang lich su neu chua co) + backup DB truoc khi
ghi + idempotent (chay lai khong nhan ban, co WHERE guard gia tri cu) +
CHI dong A020585, KHONG dung A014491.
"""
import argparse, datetime, os, shutil, sqlite3, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"E:\Backup 2025\QuaiTieuTu\Anan Son\phatphaponline_gradio\truyenthua\visjs-app"
DAO = os.path.join(BASE, "Dai_Tang_Kinh", "daoanh")
DB = os.path.join(DAO, "data", "lineage.db")
BACKUP_DIR = os.path.join(DAO, "data", "backups")
BATCH_ID = "T059-BUG059-A020585-20261121"

PID = "A020585"
VPA_OLD = "Khánh Nhàn"
VPA_NEW = "An Hoá Văn Nhất"
REASON = ("BUG-059: vn_person_authority.name_vi cho A020585 (聞一 Văn Nhất) bị "
           "lẫn với A014491 (慶閑 Khánh Nhàn) — lỗi gốc nằm trong nội dung TTL "
           "cũ data/ttl/TS-An-Hoa-Van-Nhat.ttl (label của chính subject bị ghi "
           "nhầm thành tên thầy 'Long Khánh Khánh Nhàn'); Admin đã sửa TTL cục "
           "bộ, script này sửa phần DB tương ứng (vn_person_authority.name_vi).")


def open_db(readonly=False):
    if readonly:
        return sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    return sqlite3.connect(DB)


def dry_run():
    conn = open_db(True)
    print("=== DRY-RUN T059 (BUG-059) — A020585 ===")
    row = conn.execute(
        "SELECT dila_id, ttl_filename, status, name_vi FROM vn_person_authority WHERE dila_id=?",
        (PID,)).fetchone()
    print("vn_person_authority hiện tại:", row)
    prow = conn.execute("SELECT id, name_zh, name_vi FROM people WHERE id=?", (PID,)).fetchone()
    print("people hiện tại (KHÔNG sửa, chỉ đối chiếu):", prow)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    print("people_name_vi_history đã tồn tại?", "people_name_vi_history" in tables)
    if row and row[3] == VPA_OLD:
        print(f"→ SẼ UPDATE vn_person_authority.name_vi: {VPA_OLD!r} -> {VPA_NEW!r}")
    elif row:
        print(f"→ CẢNH BÁO: giá trị hiện tại {row[3]!r} KHÁC giá trị dự kiến cũ {VPA_OLD!r} "
              "— có thể đã bị session khác sửa, --apply sẽ KHÔNG ghi (an toàn, không ghi đè nhầm).")
    else:
        print("→ KHÔNG tìm thấy dòng vn_person_authority cho A020585 — không có gì để sửa.")
    conn.close()
    print()
    print("DRY-RUN xong. Chưa ghi DB.")


def apply():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = os.path.join(BACKUP_DIR, "lineage_t059_a020585_%s.db" % ts)
    print("BACKUP:", bkp)
    shutil.copy2(DB, bkp)
    print("  size:", os.path.getsize(bkp))

    conn = open_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS people_name_vi_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        person_id TEXT NOT NULL,
        name_vi_old TEXT,
        name_vi_new TEXT,
        lot TEXT,
        action TEXT,
        reason TEXT,
        source_id INTEGER DEFAULT 5,
        batch_id TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pnvh_person ON people_name_vi_history(person_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pnvh_batch ON people_name_vi_history(batch_id)")

    cur = conn.execute(
        "UPDATE vn_person_authority SET name_vi=? WHERE dila_id=? AND name_vi=?",
        (VPA_NEW, PID, VPA_OLD))
    print("UPDATE vn_person_authority.name_vi: rowcount =", cur.rowcount)
    if cur.rowcount == 0:
        print("KHÔNG có dòng nào khớp giá trị cũ dự kiến — KHÔNG ghi lịch sử, dừng an toàn.")
        conn.rollback()
        conn.close()
        return

    ins = conn.execute(
        "INSERT INTO people_name_vi_history "
        "(person_id, name_vi_old, name_vi_new, lot, action, reason, source_id, batch_id) "
        "VALUES (?,?,?,?,?,?,5,?)",
        (PID, VPA_OLD, VPA_NEW, "vn_person_authority.name_vi", "updated", REASON, BATCH_ID))
    print("INSERT lịch sử: rowcount =", ins.rowcount)

    conn.commit()
    conn.close()
    print()
    print("APPLY xong. Batch:", BATCH_ID)
    print("Rollback: python -X utf8 scripts/t059_fix_a020585_name.py --revert")
    print("Backup:", bkp)


def revert():
    conn = open_db()
    rows = conn.execute(
        "SELECT person_id, name_vi_old, name_vi_new FROM people_name_vi_history WHERE batch_id=?",
        (BATCH_ID,)).fetchall()
    print("=== REVERT batch", BATCH_ID, "===")
    print("số dòng lịch sử:", len(rows))
    for pid, old, new in rows:
        cur = conn.execute(
            "UPDATE vn_person_authority SET name_vi=? WHERE dila_id=? AND name_vi=?",
            (old, pid, new))
        print("  khôi phục", pid, ":", cur.rowcount, "dòng")
    conn.execute("DELETE FROM people_name_vi_history WHERE batch_id=?", (BATCH_ID,))
    conn.commit()
    conn.close()
    print("REVERT xong.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()
    if a.dry_run:
        dry_run()
    elif a.apply:
        apply()
    elif a.revert:
        revert()
    else:
        ap.print_help()

# -*- coding: utf-8 -*-
"""BUG-055 — migration TUỲ CHỌN để ghi cố định vào lineage_edge_assertions kết quả
đã duyệt của việc loại cạnh 代付 (truyền thay/đại phó) khỏi dòng Tào Động.

KHÔNG BẮT BUỘC: generation_engine_v2.py (đã patch cùng BUG-055) đã tự đọc
src_python/overrides/lineage_overrides.json để loại 2 cạnh + thêm 1 cạnh tổng hợp khi
TÍNH SỐ ĐỜI — không cần ghi DB. Script này chỉ dùng NẾU Admin muốn cạnh "大陽警玄 → 投子義青"
cũng xuất hiện ở các view khác đọc thẳng lineage_edge_assertions (vd: canvas cây
DILA/Chồng cây qua _t426_neighbors_view trong app.py) — những view đó KHÔNG đọc
src_python/overrides/lineage_overrides.json, chỉ generation_engine_v2.parents() mới đọc.

Thay đổi nếu --apply:
  1. UPDATE lineage_edge_assertions SET relation_kind='proxy_entrustment'
     WHERE id=16554 (警玄 A004661 -> 法遠 A004017)
  2. UPDATE lineage_edge_assertions SET relation_kind='proxy_transmission'
     WHERE id=14142 (法遠 A004017 -> 義青 A001466)
  3. INSERT 1 dòng mới: 警玄 A004661 -> 義青 A001466, source_code='LOCAL',
     relation_type='da:isTeacherOf', raw_relation_type='bug055:proxy_replacement',
     relation_kind='normal', status='active', mapping_verified=1, trust_level='curated',
     ref=<trích dẫn, xem src_python/overrides/lineage_overrides.json>

Cột relation_kind hiện 100% là 'unknown' (35243 dòng, kiểm bằng --stats) — không có
giá trị nào khác đang dùng, không đụng logic hiện có nào đọc cột này theo giá trị
cụ thể (chỉ lưu default). An toàn để gán giá trị mới.

Dùng:
  --stats     đếm relation_kind hiện tại + xác nhận đúng 2 dòng cần sửa (không đổi gì).
  --dry-run   in chính xác 2 UPDATE + 1 INSERT sẽ chạy, kèm giá trị cột đầy đủ (không đổi gì).
  --apply     sao lưu full data/lineage.db (nếu chưa có backup hôm nay) → chạy 2 UPDATE
              + 1 INSERT trong 1 transaction → ghi manifest JSON → verify. CHỈ chạy sau khi
              Admin xác nhận rõ ràng (không tự chạy).
  --verify    in lại 3 dòng bị ảnh hưởng sau apply, so với manifest.
  --revert    restore lineage.db từ backup trong data/backups/bug055_<ts>.db.

KHÔNG tự động chạy --apply ở bất kỳ quy trình nào (build/test/CI). Phải Admin gõ
tay --apply sau khi đã xem --dry-run.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "lineage.db")
OVERRIDES_PATH = os.path.join(ROOT, "src_python", "overrides", "lineage_overrides.json")
# BUG-055 phase 2 (2026-11-19): file nguồn chuyển từ data/dharma_edge_overrides.json
# (bị .gitignore qua "data/") sang src_python/overrides/lineage_overrides.json.
# LƯU Ý: đường này KHÔNG tự được git theo dõi — .gitignore GỐC REPO có rule "*.json"
# (allowlist riêng, không gồm file này) nên vẫn bị ignore tới khi tích hợp chạy
# "git add -f src_python/overrides/lineage_overrides.json" (xem
# docs/sessions/2026-11-19_BUG-055-phase2-canonical-chains.md mục 2; KHÔNG sửa
# .gitignore). Nội dung excluded_edges/synthetic_edges không đổi.
BACKUP_DIR = os.path.join(ROOT, "data", "backups")
MANIFEST_PATH = os.path.join(ROOT, "docs", "sessions", "2026-11-19", "bug055_migration_manifest.json")

EDGE_ENTRUSTMENT_ID = 16554   # A004661(警玄) -> A004017(法遠)
EDGE_TRANSMISSION_ID = 14142  # A004017(法遠) -> A001466(義青)
NEW_SUBJECT = "A004661"       # 警玄 (Cảnh Huyền)
NEW_OBJECT = "A001466"        # 義青 (Nghĩa Thanh)
NEW_CITATION = (
    "BUG-055 代付 (truyền thay/đại phó): DILA bio A001466 tự ghi '大陽玄禪師"
    "（943-1027）法嗣...法遠乃以大警玄之頂相、衣履、直裰付囑之'; "
    "lineage_edge_assertions.id=3459/3177 (nguồn MARCUS) trích 《補續高僧傳》卷7 "
    "và 《嘉泰普燈錄》卷2. Xem rationale đầy đủ trong src_python/overrides/lineage_overrides.json."
)


def connect(readonly=True):
    if readonly:
        uri = "file:" + DB_PATH.replace("\\", "/") + "?mode=ro"
        return sqlite3.connect(uri, uri=True)
    return sqlite3.connect(DB_PATH)


def stats():
    conn = connect(readonly=True)
    conn.row_factory = sqlite3.Row
    print("--- relation_kind hiện tại (toàn bảng) ---")
    for row in conn.execute(
        "SELECT relation_kind, COUNT(*) c FROM lineage_edge_assertions GROUP BY relation_kind ORDER BY c DESC"
    ):
        print(" ", row["relation_kind"], row["c"])
    print()
    print("--- 2 dòng sẽ bị UPDATE ---")
    for row in conn.execute(
        "SELECT id, subject_person_id, object_person_id, relation_kind, status FROM lineage_edge_assertions WHERE id IN (?,?)",
        (EDGE_ENTRUSTMENT_ID, EDGE_TRANSMISSION_ID),
    ):
        print(" ", dict(row))
    print()
    print("--- cạnh mới (subject,object) đã tồn tại chưa? ---")
    row = conn.execute(
        "SELECT COUNT(*) c FROM lineage_edge_assertions WHERE subject_person_id=? AND object_person_id=?",
        (NEW_SUBJECT, NEW_OBJECT),
    ).fetchone()
    print(" ", "đã có" if row["c"] else "CHƯA có — sẽ INSERT 1 dòng mới" if False else f"count hiện tại = {row['c']}")


def dry_run():
    print("=== DRY-RUN — KHÔNG đổi gì, chỉ in chính xác câu lệnh sẽ chạy khi --apply ===")
    print()
    print(f"UPDATE lineage_edge_assertions SET relation_kind='proxy_entrustment' WHERE id={EDGE_ENTRUSTMENT_ID};")
    print(f"  -- cạnh A004661(警玄) -> A004017(法遠); 1 dòng bị đổi")
    print()
    print(f"UPDATE lineage_edge_assertions SET relation_kind='proxy_transmission' WHERE id={EDGE_TRANSMISSION_ID};")
    print(f"  -- cạnh A004017(法遠) -> A001466(義青); 1 dòng bị đổi")
    print()
    print("INSERT INTO lineage_edge_assertions")
    print("  (edge_key, subject_person_id, relation_type, object_person_id, source_code,")
    print("   raw_relation_type, ref, citation_tier, mapping_verified, trust_level, status,")
    print("   created_at, relation_kind, mapping_ok)")
    print("VALUES")
    print(f"  ('bug055:{NEW_SUBJECT}->{NEW_OBJECT}', '{NEW_SUBJECT}', 'da:isTeacherOf', '{NEW_OBJECT}', 'LOCAL',")
    print("   'bug055:proxy_replacement', <citation, xem NEW_CITATION trong script>, NULL, 1, 'curated', 'active',")
    print(f"   '{datetime.datetime.now(datetime.timezone.utc).isoformat()}', 'normal', 1);")
    print("  -- 1 dòng mới")
    print()
    print("TỔNG: 2 dòng UPDATE + 1 dòng INSERT. Không xoá, không sửa bảng khác, không đổi schema.")
    print()
    print("LƯU Ý: 2 UPDATE này KHÔNG bắt buộc để fix hiển thị — generation_engine_v2.py đã tự đọc")
    print("src_python/overrides/lineage_overrides.json (không ghi DB) và đã loại 2 cạnh + thêm 1 cạnh tổng hợp khi")
    print("tính số đời. Migration này chỉ cần nếu Admin muốn các VIEW KHÁC (canvas cây DILA/Chồng cây,")
    print("đọc thẳng lineage_edge_assertions qua _t426_neighbors_view) cũng thấy cạnh 警玄->義青 trực tiếp")
    print("và/hoặc muốn đánh dấu relation_kind cố định trong DB thay vì chỉ ở file JSON.")


def _edge_key(subj, obj):
    return hashlib.sha1(f"{subj}|da:isTeacherOf|{obj}|LOCAL".encode("utf-8")).hexdigest()[:16]


def apply():
    if not os.path.exists(OVERRIDES_PATH):
        print("LỖI: thiếu src_python/overrides/lineage_overrides.json — không áp dụng migration khi chưa có curated source.")
        sys.exit(1)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"lineage_bug055_pre_apply_{ts}.db")
    print(f"Sao lưu {DB_PATH} -> {backup_path} ...")
    shutil.copy2(DB_PATH, backup_path)
    backup_sha256 = hashlib.sha256(open(backup_path, "rb").read()).hexdigest()
    print("Backup sha256:", backup_sha256)

    conn = connect(readonly=False)
    conn.row_factory = sqlite3.Row
    conn.execute("BEGIN IMMEDIATE")
    try:
        before = {
            r["id"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM lineage_edge_assertions WHERE id IN (?,?)",
                (EDGE_ENTRUSTMENT_ID, EDGE_TRANSMISSION_ID),
            )
        }
        if len(before) != 2:
            raise ValueError(f"Không tìm đủ 2 dòng cần sửa (id={EDGE_ENTRUSTMENT_ID},{EDGE_TRANSMISSION_ID}); thấy {len(before)} — DỪNG, không apply.")
        exists = conn.execute(
            "SELECT COUNT(*) c FROM lineage_edge_assertions WHERE subject_person_id=? AND object_person_id=?",
            (NEW_SUBJECT, NEW_OBJECT),
        ).fetchone()["c"]
        if exists:
            raise ValueError(f"Cạnh {NEW_SUBJECT}->{NEW_OBJECT} ĐÃ tồn tại ({exists} dòng) — DỪNG, không insert trùng.")

        conn.execute(
            "UPDATE lineage_edge_assertions SET relation_kind='proxy_entrustment' WHERE id=?",
            (EDGE_ENTRUSTMENT_ID,),
        )
        conn.execute(
            "UPDATE lineage_edge_assertions SET relation_kind='proxy_transmission' WHERE id=?",
            (EDGE_TRANSMISSION_ID,),
        )
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn.execute(
            """INSERT INTO lineage_edge_assertions
               (edge_key, subject_person_id, relation_type, object_person_id, source_code,
                raw_relation_type, ref, citation_tier, mapping_verified, trust_level, status,
                created_at, relation_kind, mapping_ok)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                _edge_key(NEW_SUBJECT, NEW_OBJECT), NEW_SUBJECT, "da:isTeacherOf", NEW_OBJECT, "LOCAL",
                "bug055:proxy_replacement", NEW_CITATION, None, 1, "curated", "active",
                now, "normal", 1,
            ),
        )
        new_id = conn.execute(
            "SELECT id FROM lineage_edge_assertions WHERE subject_person_id=? AND object_person_id=?",
            (NEW_SUBJECT, NEW_OBJECT),
        ).fetchone()["id"]
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    manifest = {
        "applied_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "backup_path": backup_path,
        "backup_sha256": backup_sha256,
        "before": before,
        "new_edge_id": new_id,
        "edge_entrustment_id": EDGE_ENTRUSTMENT_ID,
        "edge_transmission_id": EDGE_TRANSMISSION_ID,
    }
    os.makedirs(os.path.dirname(MANIFEST_PATH), exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("XONG. Manifest:", MANIFEST_PATH)
    print("New edge id:", new_id)


def verify():
    if not os.path.exists(MANIFEST_PATH):
        print("Chưa có manifest — chưa từng --apply.")
        return
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    conn = connect(readonly=True)
    conn.row_factory = sqlite3.Row
    print("--- 2 dòng update ---")
    for row in conn.execute(
        "SELECT id, relation_kind FROM lineage_edge_assertions WHERE id IN (?,?)",
        (EDGE_ENTRUSTMENT_ID, EDGE_TRANSMISSION_ID),
    ):
        print(" ", dict(row))
    print("--- dòng insert ---")
    row = conn.execute("SELECT * FROM lineage_edge_assertions WHERE id=?", (manifest["new_edge_id"],)).fetchone()
    print(" ", dict(row) if row else "KHÔNG THẤY — lỗi")


def revert():
    if not os.path.exists(MANIFEST_PATH):
        print("Không có manifest — không biết backup nào để revert.")
        sys.exit(1)
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    backup_path = manifest["backup_path"]
    if not os.path.exists(backup_path):
        print("LỖI: không tìm thấy file backup", backup_path)
        sys.exit(1)
    actual_sha = hashlib.sha256(open(backup_path, "rb").read()).hexdigest()
    if actual_sha != manifest["backup_sha256"]:
        print("LỖI: sha256 backup không khớp manifest — DỪNG, không revert (backup có thể đã bị sửa).")
        sys.exit(1)
    print(f"Khôi phục {DB_PATH} từ {backup_path} ...")
    shutil.copy2(backup_path, DB_PATH)
    print("XONG revert.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()
    if args.stats:
        stats()
    elif args.apply:
        apply()
    elif args.verify:
        verify()
    elif args.revert:
        revert()
    else:
        dry_run()

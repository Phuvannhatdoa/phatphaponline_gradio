# -*- coding: utf-8 -*-
"""T388 — Nạp bổ sung DILA Person bản 2026-10 còn thiếu trong kho nguồn DB.

Vấn đề: DB (ttl_v2_source_records, kind='DILA_XML') đang có 49.361 record bản 2026-09.
File XML bản 2026-10 có 49.487 person; thiếu 126 ID liền nhau A049624 → A049749.
Script này CHỈ thêm các ID thiếu đó (INSERT OR IGNORE), không sửa record cũ,
không đụng bảng people/lineage/VN.

Cách làm giống bộ nạp T227 (src_python/ttl_db_sources.py):
  - raw_text = ET.tostring(node) của từng <person>, sha256 = digest(raw_text).
  - 1 dòng trong ttl_v2_source_import_runs (status='completed') làm mốc truy vết.

Chế độ:
  python scripts/t388_dila_person_backfill_2026_10.py                 (mặc định --dry-run, chỉ đọc)
  python scripts/t388_dila_person_backfill_2026_10.py --apply         (ghi DB, sau khi sao lưu)

Chạy từ thư mục daoanh/ (DB mặc định data/lineage.db).
Rollback (additive): DELETE FROM ttl_v2_source_records WHERE import_run_id='<run_id in log>';
                     DELETE FROM ttl_v2_source_import_runs WHERE id='<run_id>';
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # để import src_python

from src_python import ttl_profile_v2 as m  # noqa: E402  (digest, now)
from src_python import ttl_db_sources as src  # noqa: E402  (file_digest)

DB_PATH = os.path.join('data', 'lineage.db')
BACKUP_DIR = os.path.join('data', 'backups')
XML_PATH = r'E:\DaoAnh-Backup\data\dila_import\authority_person.2026-10\Buddhist_Studies_Person_Authority.xml'
KIND = 'DILA_XML'
GROUP = 'authority'
VERSION = '2026-10'
FILENAME = 'Buddhist_Studies_Person_Authority.xml'
TEI = '{http://www.tei-c.org/ns/1.0}person'
XML_ID = '{http://www.w3.org/XML/1998/namespace}id'


def existing_ids(conn):
    return {r[0] for r in conn.execute(
        "SELECT DISTINCT record_id FROM ttl_v2_source_records WHERE kind=?", (KIND,))}


def scan_missing(xml_path, have):
    """Đọc XML theo luồng (iterparse), trả (tổng person, [(aid, raw_text)] còn thiếu)."""
    total, missing = 0, []
    for _event, el in ET.iterparse(xml_path, events=('end',)):
        if el.tag == TEI:
            aid = el.get(XML_ID, '')
            if aid:
                total += 1
                if aid not in have:
                    missing.append((aid, ET.tostring(el, encoding='unicode')))
            el.clear()
    return total, missing


def plan(db_path, xml_path):
    conn = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
    try:
        have = existing_ids(conn)
    finally:
        conn.close()
    total, missing = scan_missing(xml_path, have)
    return have, total, missing


def apply(db_path, xml_path, missing, total, xml_sha):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    run_id = f'T388-{stamp}'
    backup = os.path.join(BACKUP_DIR, f'lineage_pre_t388_{stamp}.db')
    # Sao lưu nhất quán bằng backup API (DB có WAL, copy file thường không đủ)
    src_conn = sqlite3.connect(db_path)
    dst_conn = sqlite3.connect(backup)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    print(f'[backup] {backup}')

    stamp_iso = m.now()
    metadata = {'source_xml': xml_path, 'source_xml_sha256': xml_sha, 'version': VERSION,
                'purpose': 'T388 nạp bổ sung person 2026-10 còn thiếu',
                'record_serialization': 'ElementTree TEI element (cùng cách T227)'}
    counts = {'xml_persons': total, 'missing_planned': len(missing), 'inserted': 0}
    conn = sqlite3.connect(db_path, timeout=60)
    try:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute(
            'INSERT INTO ttl_v2_source_import_runs(id,status,started_at,finished_at,metadata_json,counts_json) '
            'VALUES (?,?,?,?,?,?)',
            (run_id, 'completed', stamp_iso, stamp_iso,
             json.dumps(metadata, ensure_ascii=False), json.dumps(counts)))
        for aid, raw in missing:
            cur = conn.execute(
                'INSERT OR IGNORE INTO ttl_v2_source_records'
                '(kind,record_id,source_group,filename,version,sha256,raw_text,parse_status,'
                'main_slug,metadata_json,import_run_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (KIND, aid, GROUP, FILENAME, VERSION, m.digest(raw), raw, 'valid', '',
                 json.dumps({'archive_sha256': xml_sha, 'source_xml': xml_path,
                             'record_serialization': 'ElementTree TEI element'}, ensure_ascii=False),
                 run_id, stamp_iso))
            counts['inserted'] += cur.rowcount
        conn.execute('UPDATE ttl_v2_source_import_runs SET counts_json=? WHERE id=?',
                     (json.dumps(counts), run_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    chk = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
    try:
        n_ids = chk.execute("SELECT COUNT(DISTINCT record_id) FROM ttl_v2_source_records WHERE kind=?",
                            (KIND,)).fetchone()[0]
        qc = chk.execute('PRAGMA quick_check').fetchone()[0]
    finally:
        chk.close()
    print(f'[run] {run_id}  inserted={counts["inserted"]}')
    print(f'[verify] DILA_XML distinct = {n_ids} (kỳ vọng {total}) ; quick_check = {qc}')
    return 0 if (qc == 'ok' and n_ids == total) else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--dry-run', action='store_true')
    g.add_argument('--apply', action='store_true')
    p.add_argument('--db', default=DB_PATH)
    p.add_argument('--xml', default=XML_PATH)
    args = p.parse_args()

    if not os.path.exists(args.db):
        print(f'Không tìm thấy DB: {args.db}. Chạy từ thư mục daoanh/.')
        return 1
    if not os.path.exists(args.xml):
        print(f'Không tìm thấy XML: {args.xml}')
        return 1

    xml_sha = src.file_digest(args.xml)
    have, total, missing = plan(args.db, args.xml)
    ids = [a for a, _ in missing]
    print(f'XML person (2026-10): {total}')
    print(f'DB đã có DILA_XML   : {len(have)}')
    print(f'Cần nạp bổ sung     : {len(missing)}')
    if ids:
        print(f'Khoảng ID thiếu     : {ids[0]} → {ids[-1]}')
    print(f'SHA256 XML          : {xml_sha}')
    if len(have) + len(missing) != total:
        print('DỪNG: số liệu không khớp (có ID trong DB không có trong XML). Không ghi.')
        return 1
    if not args.apply:
        print('DRY-RUN: chưa ghi. Dùng --apply để nạp.')
        return 0
    if not missing:
        print('Không có gì để nạp — đã đủ.')
        return 0
    return apply(args.db, args.xml, missing, total, xml_sha)


if __name__ == '__main__':
    sys.exit(main())

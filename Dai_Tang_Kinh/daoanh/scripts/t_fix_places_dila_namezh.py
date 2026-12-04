# -*- coding: utf-8 -*-
"""Sửa places_dila.name_zh: đặt lại thành tên Hán CHÍNH (placeName không có type) trong raw_xml.

Lỗi gốc: ~7.100 dòng có name_zh là tên khác (type="alternative") thay vì tên chính.
Mặc định DRY-RUN (không ghi DB). --apply mới ghi, sau khi sao lưu DB bằng sqlite backup API.
Mỗi thay đổi được ghi vào log JSON để --revert khôi phục đúng giá trị cũ.
Bỏ qua dòng mà tên chính không đọc được hoặc còn thực thể HTML (&) — báo riêng, không sửa.

Usage (chạy từ thư mục daoanh):
  python -X utf8 scripts/t_fix_places_dila_namezh.py --db data/lineage.db --outdir docs/sessions/2026-12-04/places_dila_namezh
  python -X utf8 scripts/t_fix_places_dila_namezh.py --db data/lineage.db --outdir ... --apply
  python -X utf8 scripts/t_fix_places_dila_namezh.py --db data/lineage.db --revert <log.json>
"""
import argparse
import datetime
import json
import os
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET

# Chữ Hán (CJK Unified Ideographs). Tên chính không có chữ Hán (Latinh, kana) thì không sửa.
HAN_RE = re.compile(r'[一-鿿㐀-䶿]')


def primary_name(raw_xml):
    """Trả tên Hán chính (placeName không có thuộc tính type) hoặc None nếu không đọc được."""
    if not raw_xml:
        return None
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError:
        return None
    for el in root.iter():
        if el.tag.rsplit('}', 1)[-1] == 'placeName' and 'type' not in el.attrib:
            text = (el.text or '').strip()
            return text or None
    return None


def plan(conn):
    """Trả (changes, skipped). changes: list dict(id, old, new). skipped: list dict(id, reason)."""
    changes, skipped = [], []
    for pid, name_zh, raw in conn.execute('SELECT id, name_zh, raw_xml FROM places_dila'):
        new = primary_name(raw)
        if new is None:
            skipped.append({'id': pid, 'reason': 'không đọc được placeName chính'})
            continue
        if '&' in new:
            skipped.append({'id': pid, 'reason': 'tên chính còn thực thể HTML: ' + new})
            continue
        if not HAN_RE.search(new):
            skipped.append({'id': pid, 'reason': 'tên chính không phải chữ Hán: ' + new})
            continue
        if (name_zh or '') == new:
            continue
        changes.append({'id': pid, 'old': name_zh, 'new': new})
    return changes, skipped


def backup(conn_src, outdir, stamp):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, f'lineage_before_places_dila_namezh_{stamp}.db')
    dst = sqlite3.connect(path)
    try:
        conn_src.backup(dst)
    finally:
        dst.close()
    return path


def apply_changes(conn, changes):
    with conn:  # một transaction: lỗi giữa chừng thì rollback hết
        for c in changes:
            cur = conn.execute('UPDATE places_dila SET name_zh = ? WHERE id = ? AND COALESCE(name_zh, \'\') = ?',
                               (c['new'], c['id'], c['old'] or ''))
            if cur.rowcount != 1:
                raise RuntimeError(f"Dòng {c['id']} đã đổi sau khi lập kế hoạch; hủy toàn bộ.")


def revert(conn, log_path):
    with open(log_path, encoding='utf-8') as f:
        log = json.load(f)
    with conn:
        for c in log['changes']:
            cur = conn.execute('UPDATE places_dila SET name_zh = ? WHERE id = ? AND name_zh = ?',
                               (c['old'], c['id'], c['new']))
            if cur.rowcount != 1:
                raise RuntimeError(f"Dòng {c['id']} không còn ở trạng thái sau khi sửa; hủy toàn bộ.")
    return len(log['changes'])


def main(argv=None):
    ap = argparse.ArgumentParser(description='Sửa places_dila.name_zh về tên Hán chính trong XML')
    ap.add_argument('--db', required=True)
    ap.add_argument('--outdir', default='places_dila_namezh_out')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--revert', default=None, help='đường dẫn log JSON để khôi phục')
    args = ap.parse_args(argv)

    conn = sqlite3.connect(args.db, timeout=60)
    try:
        if args.revert:
            n = revert(conn, args.revert)
            print(f'Đã khôi phục {n} dòng từ {args.revert}')
            return 0

        changes, skipped = plan(conn)
        print(f'Sẽ đổi name_zh: {len(changes)} dòng; bỏ qua: {len(skipped)} dòng')
        for s in skipped[:10]:
            print('  bỏ qua', s)
        for c in changes[:8]:
            print('  ', c)

        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        os.makedirs(args.outdir, exist_ok=True)
        plan_path = os.path.join(args.outdir, f'plan_{stamp}.json')
        with open(plan_path, 'w', encoding='utf-8') as f:
            json.dump({'changes': changes, 'skipped': skipped}, f, ensure_ascii=False, indent=2)
        print('Kế hoạch ghi tại', plan_path)

        if not args.apply:
            print('DRY-RUN: chưa ghi DB. Thêm --apply để thực hiện.')
            return 0

        bpath = backup(conn, args.outdir, stamp)
        print('Sao lưu:', bpath)
        apply_changes(conn, changes)
        log_path = os.path.join(args.outdir, f'applied_{stamp}.json')
        with open(log_path, 'w', encoding='utf-8') as f:
            json.dump({'backup': bpath, 'changes': changes, 'skipped': skipped}, f, ensure_ascii=False, indent=2)
        print(f'Đã áp dụng {len(changes)} dòng. Log khôi phục:', log_path)
        return 0
    finally:
        conn.close()


if __name__ == '__main__':
    sys.exit(main())

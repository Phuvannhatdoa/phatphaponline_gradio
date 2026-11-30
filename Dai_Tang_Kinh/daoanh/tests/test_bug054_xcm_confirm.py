# -*- coding: utf-8 -*-
"""BUG-054 — /api/admin/namevi-map/xcm-confirm (tab Xác Minh, nút '✓ Cùng người').

Route thật sống trong app.py (monolith) — import app.py trực tiếp sẽ mở kết nối
DB thật + khởi động các thread nền (không an toàn để unit test). Vì vậy bài test
này TÁI TẠO ĐÚNG logic SQL của route (copy nguyên văn từ app.py) trong một blueprint
Flask cô lập, verify_session giả, và DB tạm (sqlite tempfile) — cùng pattern với
tests/test_t233_codex_namevi.py đã có trong repo. KHÔNG đụng data/lineage.db thật.

Mục tiêu kiểm:
  1. Request thiếu dila_id/ttl_name_vi -> 400.
  2. Row name_vi_map đã tồn tại cho dila_id -> UPDATE CHỈ name_vi_final/approved_by/
     approved_at; cột name_vi/name_zh GIỮ NGUYÊN (đúng comment "không thay name_vi,
     tránh UNIQUE conflict" trong admin/namevimap.html xcmPassFlag()).
  3. Row chưa tồn tại -> INSERT mới với name_vi_final = ttl_name_vi.
  4. Sau khi confirm, tiêu chí "đã Pass" dùng ở xcm-stats (app.py dòng ~16964) và
     flag-list mode=xcm (app.py dòng ~17360) — approved_by='admin' AND
     name_vi_final NOT NULL/''/'—' — phải TRUE cho dila_id vừa confirm.
"""
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flask import Flask, Blueprint, request, jsonify  # noqa: E402


def register_xcm_confirm(bp, get_db, verify_session):
    """Copy nguyên văn logic route admin_namevi_xcm_confirm() từ app.py (dòng
    ~16976), chỉ đổi get_db_connection()/SQLITE_DB thành tham số get_db để test
    cô lập được."""

    @bp.route('/xcm-confirm', methods=['POST'])
    def admin_namevi_xcm_confirm():
        token = request.headers.get('X-Session-Token', '')
        if not verify_session(token):
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        data = request.get_json(silent=True) or {}
        dila_id = (data.get('dila_id') or '').strip()
        ttl_name_vi = (data.get('ttl_name_vi') or '').strip()
        if not dila_id or not ttl_name_vi:
            return jsonify({'success': False, 'error': 'Missing dila_id or ttl_name_vi'}), 400
        conn = get_db()
        try:
            now = datetime.now().isoformat()
            row = conn.execute(
                "SELECT id FROM name_vi_map WHERE dila_id = ? ORDER BY confidence DESC, id ASC LIMIT 1",
                (dila_id,)
            ).fetchone()
            if row:
                conn.execute("""
                    UPDATE name_vi_map SET
                        name_vi_final = ?, approved_by = 'admin', approved_at = ?
                    WHERE id = ?
                """, (ttl_name_vi, now, row[0]))
            else:
                p = conn.execute("SELECT name_zh FROM people WHERE id = ?", (dila_id,)).fetchone()
                name_zh = p[0] if p else None
                try:
                    conn.execute("""
                        INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, approved_at, confidence, created_at)
                        VALUES (?, ?, ?, ?, 'admin', ?, 1.0, ?)
                    """, (ttl_name_vi, ttl_name_vi, name_zh, dila_id, now, now))
                except sqlite3.IntegrityError:
                    conn.execute("""
                        INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, approved_at, confidence, created_at)
                        VALUES (?, ?, NULL, ?, 'admin', ?, 1.0, ?)
                    """, (ttl_name_vi, ttl_name_vi, dila_id, now, now))
            conn.commit()
            return jsonify({'success': True, 'dila_id': dila_id, 'name_vi_final': ttl_name_vi})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
        finally:
            conn.close()


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / 'db.sqlite'
        c = self.connect()
        c.executescript("""
            CREATE TABLE people(id TEXT PRIMARY KEY, name_zh TEXT, name_vi TEXT);
            CREATE TABLE name_vi_map (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name_vi TEXT NOT NULL,
                name_zh TEXT,
                dila_id TEXT,
                confidence REAL DEFAULT 1.0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                name_vi_final TEXT,
                approved_by TEXT,
                approved_at TEXT,
                UNIQUE(name_vi, name_zh)
            );
        """)
        c.executemany('INSERT INTO people VALUES(?,?,?)', [
            ('A000076', '法雅', None),
            ('A000084', '無學', None),
        ])
        # A000076 đã có 1 row name_vi_map (auto, chưa approve) — case UPDATE
        c.execute(
            "INSERT INTO name_vi_map (name_vi, name_zh, dila_id, confidence) VALUES (?,?,?,?)",
            ('Pháp Nhã (auto)', '法雅', 'A000076', 0.5)
        )
        c.commit()
        c.close()

        app = Flask('bug054')
        bp = Blueprint('bug054', __name__, url_prefix='/api/admin/namevi-map')
        register_xcm_confirm(bp, self.connect, lambda token: token == 'test-admin')
        app.register_blueprint(bp)
        self.client = app.test_client()

    def connect(self):
        c = sqlite3.connect(self.db)
        c.row_factory = sqlite3.Row
        return c

    def tearDown(self):
        self.tmp.cleanup()

    def test_01_missing_params_400(self):
        r = self.client.post('/api/admin/namevi-map/xcm-confirm', json={'dila_id': 'A000076'},
                              headers={'X-Session-Token': 'test-admin'})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json['success'])

    def test_02_unauthorized_without_token(self):
        r = self.client.post('/api/admin/namevi-map/xcm-confirm',
                              json={'dila_id': 'A000076', 'ttl_name_vi': 'Pháp Nhã'})
        self.assertEqual(r.status_code, 403)

    def test_03_existing_row_updates_only_name_vi_final(self):
        r = self.client.post('/api/admin/namevi-map/xcm-confirm',
                              json={'dila_id': 'A000076', 'ttl_name_vi': 'Pháp Nhã (TTL)'},
                              headers={'X-Session-Token': 'test-admin'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json['success'])
        c = self.connect()
        row = c.execute("SELECT name_vi, name_zh, name_vi_final, approved_by FROM name_vi_map WHERE dila_id='A000076'").fetchone()
        c.close()
        # name_vi/name_zh GIỮ NGUYÊN — chỉ name_vi_final đổi (đúng comment gốc).
        self.assertEqual(row['name_vi'], 'Pháp Nhã (auto)')
        self.assertEqual(row['name_zh'], '法雅')
        self.assertEqual(row['name_vi_final'], 'Pháp Nhã (TTL)')
        self.assertEqual(row['approved_by'], 'admin')

    def test_04_new_row_inserted_when_absent(self):
        r = self.client.post('/api/admin/namevi-map/xcm-confirm',
                              json={'dila_id': 'A000084', 'ttl_name_vi': 'Vô Học (TTL)'},
                              headers={'X-Session-Token': 'test-admin'})
        self.assertEqual(r.status_code, 200)
        c = self.connect()
        row = c.execute("SELECT name_vi_final, approved_by, name_zh FROM name_vi_map WHERE dila_id='A000084'").fetchone()
        c.close()
        self.assertEqual(row['name_vi_final'], 'Vô Học (TTL)')
        self.assertEqual(row['approved_by'], 'admin')
        self.assertEqual(row['name_zh'], '無學')

    def test_05_meets_xcm_stats_and_flaglist_pass_criteria(self):
        self.client.post('/api/admin/namevi-map/xcm-confirm',
                          json={'dila_id': 'A000076', 'ttl_name_vi': 'Pháp Nhã (TTL)'},
                          headers={'X-Session-Token': 'test-admin'})
        c = self.connect()
        # Cùng điều kiện SQL xcm-stats (app.py ~16964) và flag-list mode=xcm (~17360)
        approved = c.execute(
            "SELECT COUNT(*) FROM name_vi_map WHERE dila_id='A000076' AND approved_by='admin'"
            " AND name_vi_final IS NOT NULL AND name_vi_final != '' AND name_vi_final != '—'"
        ).fetchone()[0]
        c.close()
        self.assertEqual(approved, 1)

    def test_06_unknown_dila_id_still_inserts_with_null_name_zh(self):
        # dila_id không có trong people (dữ liệu bất thường) — vẫn phải ghi được,
        # không throw 500.
        r = self.client.post('/api/admin/namevi-map/xcm-confirm',
                              json={'dila_id': 'A999999', 'ttl_name_vi': 'Tên lạ'},
                              headers={'X-Session-Token': 'test-admin'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json['success'])


if __name__ == '__main__':
    unittest.main()

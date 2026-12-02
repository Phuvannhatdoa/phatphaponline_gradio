# -*- coding: utf-8 -*-
"""GET /daoanh/api/admin/glossary-locked — kiểm 2 nguồn Pass bổ sung (S3 Thuật ngữ & cờ).

Route thật sống trong app.py (monolith) — import app.py trực tiếp sẽ mở kết nối DB
thật + khởi động các thread nền (không an toàn để unit test). Vì vậy bài test này
TÁI TẠO ĐÚNG logic SQL của route (copy nguyên văn từ app.py sau fix) trong một
blueprint Flask cô lập, verify_session giả, và DB tạm SQLite TRONG BỘ NHỚ (sqlite
``:memory:`` dùng cache=shared để nhiều kết nối cùng thấy 1 DB) — cùng pattern với
tests/test_bug054_xcm_confirm.py và tests/test_t233_codex_namevi.py đã có trong
repo. KHÔNG đụng data/lineage.db thật, KHÔNG UPDATE/INSERT/ALTER lên DB thật.

Mục tiêu kiểm (yêu cầu task glossary-locked-fix):
  1. name_vi_map: approved_by IS NOT NULL -> vào catalog_passed, giá trị lấy
     COALESCE(NULLIF(name_vi_final,''), name_vi).
  2. name_vi_map: approved_by IS NULL -> KHÔNG vào catalog_passed.
  3. dynasty_vi_manual: có dòng -> vào locked (frontend đánh dấu "Đã khóa ✓").
  4. Thiếu bảng dynasty_vi_manual -> không lỗi (try/except sqlite3.Error), vẫn
     trả ok=True.
"""
import sqlite3
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from flask import Flask, Blueprint, request, jsonify  # noqa: E402


def register_glossary_locked(bp, get_db, verify_session):
    """Copy nguyên văn logic route api_admin_glossary_locked() từ app.py (sau fix
    T<glossary-locked-fix>), chỉ đổi get_db_connection()/_t531_admin_gate() thành
    tham số get_db/verify_session để test cô lập được."""

    @bp.route('/glossary-locked', methods=['GET'])
    def api_admin_glossary_locked():
        token = request.headers.get('X-Session-Token', '')
        if not verify_session(token):
            return jsonify({'ok': False, 'error': 'Unauthorized'}), 401
        hans = [h.strip() for h in (request.args.get('han') or '').split(',') if h.strip()][:300]
        out = {h: [] for h in hans}
        if hans:
            conn = get_db()
            try:
                q = ','.join('?' * len(hans))
                for r in conn.execute("SELECT term_zh, term_vi FROM translation_glossary "
                                       "WHERE is_locked = 1 AND term_zh IN (" + q + ")", hans).fetchall():
                    out.setdefault(r['term_zh'], []).append(r['term_vi'])
            finally:
                conn.close()
        cp = {h: [] for h in hans}
        if hans:
            conn2 = get_db()
            try:
                q2 = ','.join('?' * len(hans))
                for r in conn2.execute("SELECT title_zh, title_vi FROM dila_catalog_works "
                                       "WHERE vi_source='admin_pass' AND vi_status='approved' "
                                       "AND title_zh IN (" + q2 + ")", hans).fetchall():
                    cp.setdefault(r['title_zh'], []).append(r['title_vi'])
            except sqlite3.Error:
                pass
            finally:
                conn2.close()
        if hans:
            conn3 = get_db()
            try:
                q3 = ','.join('?' * len(hans))
                for r in conn3.execute("SELECT name_zh, name_vi FROM namevi_map_places "
                                       "WHERE vn_name_status='reviewed' AND COALESCE(name_vi,'')<>'' "
                                       "AND name_zh IN (" + q3 + ")", hans).fetchall():
                    cp.setdefault(r['name_zh'], []).append(r['name_vi'])
            except sqlite3.Error:
                pass
            finally:
                conn3.close()
        # (a) name_vi_map: Pass của tên người (approved_by IS NOT NULL) -> catalog_passed.
        if hans:
            conn4 = get_db()
            try:
                q4 = ','.join('?' * len(hans))
                for r in conn4.execute(
                        "SELECT name_zh, COALESCE(NULLIF(name_vi_final,''), name_vi) AS vi "
                        "FROM name_vi_map WHERE approved_by IS NOT NULL "
                        "AND name_zh IN (" + q4 + ")", hans).fetchall():
                    if r['vi']:
                        cp.setdefault(r['name_zh'], []).append(r['vi'])
            except sqlite3.Error:
                pass
            finally:
                conn4.close()
        # (b) dynasty_vi_manual: Admin đã chốt tên triều đại -> locked.
        if hans:
            conn5 = get_db()
            try:
                q5 = ','.join('?' * len(hans))
                for r in conn5.execute(
                        "SELECT dynasty_zh, dynasty_vi FROM dynasty_vi_manual "
                        "WHERE dynasty_zh IN (" + q5 + ")", hans).fetchall():
                    out.setdefault(r['dynasty_zh'], []).append(r['dynasty_vi'])
            except sqlite3.Error:
                pass
            finally:
                conn5.close()
        return jsonify({'ok': True, 'locked': out, 'catalog_passed': cp})

    return api_admin_glossary_locked


class GlossaryLockedPassesTests(unittest.TestCase):
    """DB tạm SQLite trong bộ nhớ (cache=shared) — sống trong suốt 1 test, huỷ ở tearDown."""

    def setUp(self):
        # URI riêng mỗi test (uuid) để các test không chia sẻ dữ liệu với nhau.
        self._uri = f"file:glossary_locked_{uuid.uuid4().hex}?mode=memory&cache=shared"
        # Giữ 1 kết nối sống xuyên suốt test để DB trong bộ nhớ không bị GC mất.
        self.keepalive = sqlite3.connect(self._uri, uri=True)
        self.keepalive.row_factory = sqlite3.Row
        self.keepalive.executescript("""
            CREATE TABLE translation_glossary (term_zh TEXT, term_vi TEXT, is_locked INTEGER);
            CREATE TABLE name_vi_map (
                name_zh TEXT, name_vi TEXT, name_vi_final TEXT, approved_by TEXT
            );
        """)
        self.keepalive.commit()

        app = Flask('glossary-locked-fix')
        bp = Blueprint('glossary-locked-fix', __name__, url_prefix='/daoanh/api/admin')
        register_glossary_locked(bp, self.connect, lambda token: token == 'test-admin')
        app.register_blueprint(bp)
        self.client = app.test_client()

    def connect(self):
        c = sqlite3.connect(self._uri, uri=True, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def tearDown(self):
        self.keepalive.close()

    def _get(self, han):
        return self.client.get('/daoanh/api/admin/glossary-locked', query_string={'han': han},
                                headers={'X-Session-Token': 'test-admin'})

    # 1. approved_by IS NOT NULL -> catalog_passed, dùng COALESCE(name_vi_final, name_vi).
    def test_name_vi_map_approved_goes_to_catalog_passed(self):
        self.keepalive.execute(
            "INSERT INTO name_vi_map (name_zh, name_vi, name_vi_final, approved_by) VALUES (?,?,?,?)",
            ('弘瑫', 'Hoang Dao (auto)', 'Hoằng Đào', 'nhatdoaphuvan@gmail.com'))
        self.keepalive.commit()
        r = self._get('弘瑫')
        data = r.get_json()
        self.assertTrue(data['ok'])
        self.assertIn('Hoằng Đào', data['catalog_passed'].get('弘瑫', []))

    # 2. approved_by IS NULL -> không vào catalog_passed.
    def test_name_vi_map_unapproved_not_included(self):
        self.keepalive.execute(
            "INSERT INTO name_vi_map (name_zh, name_vi, name_vi_final, approved_by) VALUES (?,?,?,?)",
            ('未核准名', 'Chua Duyet', None, None))
        self.keepalive.commit()
        r = self._get('未核准名')
        data = r.get_json()
        self.assertTrue(data['ok'])
        self.assertEqual(data['catalog_passed'].get('未核准名', []), [])

    # 3. dynasty_vi_manual có dòng -> vào locked.
    def test_dynasty_vi_manual_goes_to_locked(self):
        self.keepalive.execute("CREATE TABLE dynasty_vi_manual (dynasty_zh TEXT, dynasty_vi TEXT)")
        self.keepalive.execute(
            "INSERT INTO dynasty_vi_manual (dynasty_zh, dynasty_vi) VALUES (?,?)",
            ('五代十國', 'Ngũ Đại Thập Quốc'))
        self.keepalive.commit()
        r = self._get('五代十國')
        data = r.get_json()
        self.assertTrue(data['ok'])
        self.assertIn('Ngũ Đại Thập Quốc', data['locked'].get('五代十國', []))

    # 4. Thiếu bảng dynasty_vi_manual -> không lỗi, vẫn ok=True.
    def test_missing_dynasty_table_does_not_error(self):
        # Không tạo bảng dynasty_vi_manual trong test này.
        r = self._get('隨便詞')
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertTrue(data['ok'])
        self.assertEqual(data['locked'].get('隨便詞', []), [])


if __name__ == '__main__':
    unittest.main()

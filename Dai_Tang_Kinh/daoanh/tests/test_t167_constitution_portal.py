# -*- coding: utf-8 -*-
"""
test_t167_constitution_portal.py — T167 "Hiến chương dịch" (Translation Constitution)
read-only portal.

Kiểm tra:
  - GET /daoanh/api/admin/translation-constitution trả đúng cấu trúc JSON
    (rulesets, canonical_rules của ruleset t167-constitution-v1, segment_counts,
    legacy_segment_count cho nhóm ruleset_id rỗng).
  - Route KHÔNG có câu lệnh ghi SQL nào (static source guard).
  - Trang admin/translation_constitution.html trả 200 và KHÔNG chứa nút ghi/duyệt/xóa.

DB dùng trong test: file sqlite tạm tạo bởi tempfile, KHÔNG đụng data/lineage.db thật.
app.DB_PATH và app.verify_session được monkeypatch trong setUp/tearDown (test isolation —
verify_session thật gọi ra auth server ngoài qua HTTP, không chạy được/không nên chạy
trong unit test), và được khôi phục nguyên trạng ngay sau mỗi test.
"""
import inspect
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAOANH = os.path.dirname(HERE)
sys.path.insert(0, DAOANH)

FIXTURE_TOKEN = 'fixture-token-t167'


def _build_fixture_db(path):
    """Tạo DB tạm với schema tối giản khớp đúng cột route thật sẽ SELECT
    (xem scripts/t167_schema_migrate.py cho schema đầy đủ production)."""
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE translation_rulesets (
            ruleset_id      TEXT PRIMARY KEY,
            ruleset_version TEXT NOT NULL,
            description     TEXT NOT NULL,
            is_canonical    INTEGER NOT NULL DEFAULT 0,
            created_by      TEXT DEFAULT 'system',
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE translation_ruleset_rules (
            ruleset_id TEXT NOT NULL,
            rule_code  TEXT NOT NULL,
            priority   INTEGER NOT NULL DEFAULT 0,
            is_active  INTEGER NOT NULL DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (ruleset_id, rule_code)
        )
    """)
    conn.execute("""
        CREATE TABLE translation_rules (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_code       TEXT UNIQUE,
            rule_type       TEXT,
            description     TEXT,
            rule_text       TEXT,
            is_active       INTEGER DEFAULT 1,
            priority        INTEGER DEFAULT 50,
            status          TEXT DEFAULT 'active',
            suggested_by    TEXT,
            created_at      TEXT,
            updated_at      TEXT,
            ruleset_id      TEXT DEFAULT '',
            ruleset_version TEXT DEFAULT '',
            is_canonical    INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE translation_segments (
            translation_id TEXT PRIMARY KEY,
            work_id        TEXT,
            ruleset_id     TEXT DEFAULT ''
        )
    """)

    conn.execute(
        "INSERT INTO translation_rulesets (ruleset_id, ruleset_version, description, is_canonical) "
        "VALUES (?,?,?,1)",
        ('t167-constitution-v1', 'v1.0.0-test', 'Hiến chương dịch canonical (fixture test)'))
    conn.execute(
        "INSERT INTO translation_rulesets (ruleset_id, ruleset_version, description, is_canonical) "
        "VALUES (?,?,?,0)",
        ('old-ruleset-x', 'v0.0.1', 'Ruleset cũ không canonical'))

    rules = [
        ('RULE-001', 'forbidden', 'No Addition', 'Không thêm nội dung ngoài nguyên bản.', 1, 10),
        ('RULE-002', 'forbidden', 'No Omission', 'Không bỏ nội dung của nguyên bản.', 1, 20),
        ('RULE-011', 'terminology', 'Unknown Term -> REVIEW', 'Thuật ngữ lạ phải đánh dấu REVIEW.', 1, 30),
    ]
    for code, rtype, desc, text, active, prio in rules:
        conn.execute(
            "INSERT INTO translation_rules (rule_code, rule_type, description, rule_text, "
            "is_active, priority, status, ruleset_id, ruleset_version, is_canonical) "
            "VALUES (?,?,?,?,?,?, 'active', 't167-constitution-v1', 'v1.0.0-test', 1)",
            (code, rtype, desc, text, active, prio))
        conn.execute(
            "INSERT INTO translation_ruleset_rules (ruleset_id, rule_code, priority, is_active) "
            "VALUES ('t167-constitution-v1', ?, ?, ?)",
            (code, prio, active))

    # Edge case: rule_code có trong mapping ruleset nhưng KHÔNG có trong translation_rules
    # (vd rule đã bị xoá khỏi bảng rules nhưng mapping còn sót) -> route phải LEFT JOIN
    # trả NULL, không được bịa/suy ra nội dung.
    conn.execute(
        "INSERT INTO translation_ruleset_rules (ruleset_id, rule_code, priority, is_active) "
        "VALUES ('t167-constitution-v1', 'RULE-999-MISSING', 999, 1)")

    # translation_segments: 2 bản gắn ruleset canonical, 1 bản gắn ruleset khác,
    # 3 bản ruleset_id rỗng (= bản dịch cũ, trước T167).
    seg_rows = [
        ('tid-1', 'wk1', 't167-constitution-v1'),
        ('tid-2', 'wk1', 't167-constitution-v1'),
        ('tid-3', 'wk2', 'old-ruleset-x'),
        ('tid-4', 'wk3', ''),
        ('tid-5', 'wk3', ''),
        ('tid-6', 'wk3', ''),
    ]
    for tid, wid, rid in seg_rows:
        conn.execute(
            "INSERT INTO translation_segments (translation_id, work_id, ruleset_id) VALUES (?,?,?)",
            (tid, wid, rid))

    conn.commit()
    conn.close()


class TestT167ConstitutionPortal(unittest.TestCase):

    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix='_t167_fixture.db')
        os.close(fd)
        os.remove(self.db_path)  # start clean; _build_fixture_db tạo lại
        _build_fixture_db(self.db_path)

        import app as app_module
        self.app_module = app_module
        self._orig_db_path = app_module.DB_PATH
        self._orig_verify = app_module.verify_session
        app_module.DB_PATH = self.db_path
        # Test isolation: verify_session thật gọi HTTP ra server auth cục bộ (127.0.0.1:5001),
        # không chạy trong unit test. Thay bằng kiểm tra token tĩnh, khôi phục ở tearDown.
        app_module.verify_session = lambda token: token == FIXTURE_TOKEN
        app_module.app.config['TESTING'] = True
        self.client = app_module.app.test_client()

    def tearDown(self):
        self.app_module.DB_PATH = self._orig_db_path
        self.app_module.verify_session = self._orig_verify
        try:
            os.remove(self.db_path)
        except OSError:
            pass

    # ── route: auth ──────────────────────────────────────────────────────

    def test_unauthorized_without_token(self):
        r = self.client.get('/daoanh/api/admin/translation-constitution')
        self.assertEqual(r.status_code, 403)

    # ── route: cấu trúc JSON ────────────────────────────────────────────

    def test_json_structure(self):
        r = self.client.get(
            '/daoanh/api/admin/translation-constitution',
            headers={'X-Session-Token': FIXTURE_TOKEN})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertTrue(d['ok'])
        self.assertEqual(d['canonical_ruleset_id'], 't167-constitution-v1')

        # rulesets: cả hai có mặt, canonical được đánh dấu đúng
        by_id = {rs['ruleset_id']: rs for rs in d['rulesets']}
        self.assertIn('t167-constitution-v1', by_id)
        self.assertIn('old-ruleset-x', by_id)
        self.assertEqual(by_id['t167-constitution-v1']['is_canonical'], 1)
        self.assertEqual(by_id['old-ruleset-x']['is_canonical'], 0)

        # canonical_rules: 4 dòng (3 rule thật + 1 edge-case thiếu trong translation_rules),
        # sắp theo priority tăng dần
        self.assertEqual(d['canonical_rule_count'], 4)
        codes_in_order = [row['rule_code'] for row in d['canonical_rules']]
        self.assertEqual(
            codes_in_order,
            ['RULE-001', 'RULE-002', 'RULE-011', 'RULE-999-MISSING'])
        missing_row = d['canonical_rules'][-1]
        self.assertIsNone(missing_row['rule_text'])  # LEFT JOIN miss -> NULL, không bịa nội dung

        # segment_counts: ruleset_id rỗng KHÔNG xuất hiện, được gom riêng vào legacy
        seg_by_id = {s['ruleset_id']: s['count'] for s in d['segment_counts']}
        self.assertNotIn('', seg_by_id)
        self.assertEqual(seg_by_id['t167-constitution-v1'], 2)
        self.assertEqual(seg_by_id['old-ruleset-x'], 1)
        self.assertEqual(d['legacy_segment_count'], 3)
        self.assertIn('trước T167', d['legacy_note'])

    def test_no_write_statement_in_route_source(self):
        """Static guard: source của route function không chứa câu lệnh ghi SQL nào."""
        src = inspect.getsource(self.app_module.api_admin_translation_constitution)
        forbidden = ['INSERT INTO', 'UPDATE ', 'DELETE FROM', 'DROP TABLE',
                     'ALTER TABLE', 'CONN.COMMIT', 'CONN.EXECUTEMANY']
        upper_src = src.upper()
        for kw in forbidden:
            self.assertNotIn(kw, upper_src,
                              f"Route chứa dấu hiệu ghi dữ liệu '{kw}' — vi phạm ràng buộc chỉ đọc.")

    def test_empty_db_fallback(self):
        """Edge case: DB có bảng nhưng chưa seed gì -> route trả danh sách rỗng, không crash."""
        fd, empty_path = tempfile.mkstemp(suffix='_t167_empty.db')
        os.close(fd)
        os.remove(empty_path)
        conn = sqlite3.connect(empty_path)
        conn.execute(
            "CREATE TABLE translation_rulesets (ruleset_id TEXT PRIMARY KEY, "
            "ruleset_version TEXT, description TEXT, is_canonical INTEGER DEFAULT 0, "
            "created_at TEXT)")
        conn.execute(
            "CREATE TABLE translation_ruleset_rules (ruleset_id TEXT, rule_code TEXT, "
            "priority INTEGER DEFAULT 0, is_active INTEGER DEFAULT 1)")
        conn.execute(
            "CREATE TABLE translation_rules (rule_code TEXT, rule_type TEXT, "
            "rule_text TEXT, status TEXT, description TEXT)")
        conn.execute(
            "CREATE TABLE translation_segments (translation_id TEXT, ruleset_id TEXT DEFAULT '')")
        conn.commit()
        conn.close()
        try:
            self.app_module.DB_PATH = empty_path
            r = self.client.get(
                '/daoanh/api/admin/translation-constitution',
                headers={'X-Session-Token': FIXTURE_TOKEN})
            self.assertEqual(r.status_code, 200)
            d = r.get_json()
            self.assertTrue(d['ok'])
            self.assertEqual(d['rulesets'], [])
            self.assertEqual(d['canonical_rules'], [])
            self.assertEqual(d['segment_counts'], [])
            self.assertEqual(d['legacy_segment_count'], 0)
        finally:
            self.app_module.DB_PATH = self.db_path
            try:
                os.remove(empty_path)
            except OSError:
                pass

    # ── trang HTML ───────────────────────────────────────────────────────

    def test_html_page_200_and_readonly(self):
        r = self.client.get('/daoanh/admin/translation_constitution.html')
        self.assertEqual(r.status_code, 200)
        body = r.get_data(as_text=True)
        self.assertIn('Hiến Chương Dịch', body)
        # Chỉ đọc: không có nút ghi/duyệt/xóa/invalidate nào trong trang.
        forbidden_markers = [
            'upsertRule', 'approveRule(', 'dismissRule(', 'invalidateAll',
            "method: 'POST'", 'method:"POST"', '<button',
        ]
        for marker in forbidden_markers:
            self.assertNotIn(marker, body, f"Trang chứa marker ghi dữ liệu: {marker}")


if __name__ == '__main__':
    unittest.main()

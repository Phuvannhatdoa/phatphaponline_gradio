"""T531 bước đánh giá: kiểm _or_review_person và _or_draft_queue với DB tạm (sqlite :memory:).

Model đánh giá được giả lập: không gọi mạng, không ghi DB thật. Kiểm: thử lần lượt model dự
phòng khi lỗi, đề xuất Codex chỉ khi nháp sạch + ready=True, không ghi translation_cache/glossary.
"""
import json
import os
import sqlite3
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)

import openrouter_client as _orc  # noqa: E402
import app as _app  # noqa: E402

OK_PAYLOAD = {'status': 'ok', 'draft_raw': 'Mã Tổ Đạo Nhất thị chúng.', 'draft_highlighted': 'Mã Tổ Đạo Nhất thị chúng.',
              'verified': {'馬祖道一': 'Mã Tổ Đạo Nhất'}, 'ambiguous': {}, 'flags': [], 'highlight_applied': 0}


def make_db(payload):
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute(_app._OPENROUTER_DRAFT_DDL)
    conn.execute('CREATE TABLE translation_cache (id INTEGER PRIMARY KEY, x TEXT)')
    conn.execute('CREATE TABLE translation_glossary (id INTEGER PRIMARY KEY, x TEXT)')
    conn.execute('CREATE TABLE translation_rules (rule_code TEXT, rule_type TEXT, description TEXT, '
                 'rule_text TEXT, status TEXT, priority INTEGER)')
    conn.execute("INSERT INTO translation_rules VALUES ('R01','style','Dịch sát','Không thêm ý.','active',1)")
    conn.execute("INSERT INTO openrouter_draft (person_id, han, draft, model, created_at, source) "
                 "VALUES ('A003623', '馬祖道一示眾', ?, 'nvidia/nemotron-3.5-lightning:free', "
                 "'2026-11-27T10:00:00', 't531_draft')", (json.dumps(payload, ensure_ascii=False),))
    return conn


class ScriptedReviewer:
    """Trả lời theo thứ tự: mỗi phần tử là text hoặc Exception."""
    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, prompt, timeout=300, model=None, **_kw):
        self.calls.append(model)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item, model


class ReviewPersonTests(unittest.TestCase):
    def setUp(self):
        self._orig = _orc.chat

    def tearDown(self):
        _orc.chat = self._orig

    def test_pinned_reviewer_then_recommend_codex(self):
        conn = make_db(OK_PAYLOAD)
        rev = ScriptedReviewer(['{"ready": true, "issues": []}'])
        _orc.chat = rev
        out = _app._or_review_person(conn, 'A003623')
        self.assertEqual(rev.calls, ['inclusionai/ling-3.2-flash:free'])
        self.assertEqual(out['status'], 'recommend_codex')
        self.assertTrue(out['codex_recommended'])
        self.assertEqual(out['review']['review_model'], 'inclusionai/ling-3.2-flash:free')
        # Lưu bản đánh giá, không ghi translation_cache/glossary.
        rows = conn.execute("SELECT source FROM openrouter_draft ORDER BY id").fetchall()
        self.assertEqual([r[0] for r in rows], ['t531_draft', 't531_review'])
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM translation_cache').fetchone()[0], 0)

    def test_not_ready_blocks_codex(self):
        conn = make_db(OK_PAYLOAD)
        _orc.chat = ScriptedReviewer(['{"ready": false, "issues": ["bỏ sót câu 2"]}'])
        out = _app._or_review_person(conn, 'A003623')
        self.assertEqual(out['status'], 'review_failed')
        self.assertFalse(out['codex_recommended'])
        self.assertEqual([i['text'] for i in out['review']['issues']], ['bỏ sót câu 2'])
        self.assertIn('provenance', out['review'])
        self.assertEqual(out['review']['provenance']['returned_model'], 'unknown')

    def test_no_codex_or_pass_in_t531_functions(self):
        # Static: các hàm T531 không được chứa lời gọi Codex hay ghi trạng thái pass.
        import inspect
        for fn in (_app._or_trial_person, _app._or_review_person, _app._or_draft_queue):
            # Chỉ xét dòng code, bỏ qua dòng chú thích/docstring-comment bắt đầu bằng '#'.
            code = '\n'.join(l for l in inspect.getsource(fn).splitlines() if not l.strip().startswith('#'))
            src = code.lower()
            # Cờ 'codex_recommended' / gate 'recommend_codex' chỉ là ĐỀ XUẤT cho Admin, được phép.
            # Cấm mọi lời gọi tới cổng dịch Codex.
            for forbidden in ('translate_unit(', 'translate_prompt(', '_call_codex', "provider='codex'",
                              'provider="codex"', 'codex_namevi'):
                self.assertNotIn(forbidden, src, (fn.__name__, forbidden))
            self.assertNotIn("'pass'", src, fn.__name__)
            # Đọc glossary/rules được phép; cấm mọi lệnh GHI vào translation_cache/glossary.
            import re
            writes = re.findall(r'(insert\s+into|update|delete\s+from|replace\s+into)\s+translation_(cache|glossary)', src)
            self.assertEqual(writes, [], fn.__name__)

    def test_any_issue_blocks_codex_even_if_ready(self):
        conn = make_db(OK_PAYLOAD)
        _orc.chat = ScriptedReviewer(['{"ready": true, "issues": ["có lỗi"]}'])
        out = _app._or_review_person(conn, 'A003623')
        self.assertEqual(out['status'], 'review_failed')
        self.assertFalse(out['codex_recommended'])

    def test_all_models_fail(self):
        conn = make_db(OK_PAYLOAD)
        _orc.chat = ScriptedReviewer([_orc.OpenRouterError('http_503')] * 3)
        out = _app._or_review_person(conn, 'A003623')
        self.assertEqual(out['status'], 'review_error')
        self.assertEqual(out['reason'], 'http_503')

    def test_invalid_draft_is_not_reviewed(self):
        conn = make_db({'status': 'invalid_output', 'error': 'invalid_json'})
        rev = ScriptedReviewer([])
        _orc.chat = rev
        out = _app._or_review_person(conn, 'A003623')
        self.assertEqual(out['status'], 'not_ready_draft')
        self.assertEqual(rev.calls, [])

    def test_no_draft(self):
        conn = make_db(OK_PAYLOAD)
        self.assertEqual(_app._or_review_person(conn, 'A999999')['status'], 'no_draft')

    def test_queue_shows_status_per_id(self):
        conn = make_db(OK_PAYLOAD)
        _orc.chat = ScriptedReviewer(['{"ready": true, "issues": []}'])
        _app._or_review_person(conn, 'A003623')
        items = _app._or_draft_queue(conn)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['status'], 'recommend_codex')
        self.assertEqual(items[0]['flag_count'], 0)

    def test_queue_needs_review_before_review(self):
        conn = make_db(OK_PAYLOAD)
        items = _app._or_draft_queue(conn)
        self.assertEqual(items[0]['status'], 'needs_review')


if __name__ == '__main__':
    unittest.main()

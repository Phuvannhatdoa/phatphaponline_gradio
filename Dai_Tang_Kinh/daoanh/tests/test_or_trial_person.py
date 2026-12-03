"""T531 bước 2: kiểm tra end-to-end _or_trial_person với DB TẠM (sqlite :memory:).

Không ghi DB thật, không gọi mạng: các hàm đọc nguồn DILA và OpenRouter.chat được thay thế.
Kiểm: (1) bản nháp + highlight đúng, (2) chỉ glossary is_locked=1 được coi là đã xác minh,
(3) prompt chứa bộ quy tắc active + thuật ngữ đã xác minh, (4) không ghi translation_cache
và translation_glossary, (5) lỗi/gaiji/thiếu nguồn không ghi bản nháp hợp lệ.
"""
import json
import os
import sqlite3
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))

import openrouter_client as _orc  # noqa: E402
import app as _app  # noqa: E402

SRC = '馬祖道一示眾，行思在焉。'


def make_db(glossary_rows, rules_rows):
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE people (id TEXT PRIMARY KEY, name_zh TEXT, bio TEXT, dynasty TEXT)')
    conn.execute("INSERT INTO people VALUES ('A003623', '道一', '', '')")
    conn.execute('CREATE TABLE translation_glossary (id INTEGER PRIMARY KEY, term_zh TEXT, '
                 'term_vi TEXT, is_locked INTEGER DEFAULT 1)')
    conn.executemany('INSERT INTO translation_glossary (term_zh, term_vi, is_locked) VALUES (?,?,?)',
                     glossary_rows)
    conn.execute('CREATE TABLE translation_rules (rule_code TEXT, rule_type TEXT, description TEXT, '
                 'rule_text TEXT, status TEXT, priority INTEGER)')
    conn.executemany('INSERT INTO translation_rules VALUES (?,?,?,?,?,?)', rules_rows)
    conn.execute('CREATE TABLE name_vi_map (name_zh TEXT, name_vi TEXT, name_vi_final TEXT, '
                 'approved_by TEXT)')
    conn.execute('CREATE TABLE translation_cache (id INTEGER PRIMARY KEY, x TEXT)')
    conn.execute('CREATE TABLE translation_runs (id INTEGER PRIMARY KEY, x TEXT)')
    return conn


class FakeChat:
    def __init__(self, text=None, error=None):
        self.text, self.error, self.prompts = text, error, []

    def __call__(self, prompt, timeout=300, **_kw):
        self.prompts.append(prompt)
        if self.error:
            raise _orc.OpenRouterError(self.error)
        return self.text, 'fake-model'


class OrTrialPersonTests(unittest.TestCase):
    RULES = [('R01', 'style', 'Dịch sát nguyên văn', 'Không thêm ý.', 'active', 1),
             ('R02', 'style', 'Bỏ qua', 'không dùng', 'dismissed', 2)]

    def setUp(self):
        self._saved = {k: getattr(_app, k) for k in
                       ('_t148_get_extra', '_dila_person_name_vi_map', '_dila_person_name_lock',
                        '_dila_person_source', '_dila_qc_gaiji')}
        self._orig_chat = _orc.chat
        _app._t148_get_extra = lambda pid: {'alt_names': ['馬祖道一']}
        _app._dila_person_name_vi_map = lambda conn, extra: {}
        _app._dila_person_name_lock = lambda extra, vmap: {}
        _app._dila_person_source = lambda extra, zh, bio, lock: ({}, 'h', SRC, [])
        _app._dila_qc_gaiji = lambda text: False

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(_app, k, v)
        _orc.chat = self._orig_chat

    def run_once(self, conn, chat):
        _orc.chat = chat
        return _app._or_trial_person(conn, 'A003623')

    def drafts(self, conn):
        return conn.execute('SELECT * FROM openrouter_draft').fetchall()

    def test_happy_path_verified_not_flagged_unverified_highlighted(self):
        conn = make_db([('馬祖道一', 'Mã Tổ Đạo Nhất', 1)], self.RULES)
        out_json = json.dumps({'draft': 'Mã Tổ Đạo Nhất thị chúng, Hành Tư ở đó.',
                               'terms': [{'han': '馬祖道一', 'vi': 'Mã Tổ Đạo Nhất'},
                                         {'han': '行思', 'vi': 'Hành Tư'}]}, ensure_ascii=False)
        chat = FakeChat(text=out_json)
        out = self.run_once(conn, chat)
        self.assertEqual(out['status'], 'ok')
        self.assertEqual(out['verified'], {'馬祖道一': 'Mã Tổ Đạo Nhất'})
        self.assertEqual(out['flags'], [{'han': '行思', 'vi': 'Hành Tư'}])
        self.assertIn('[?Hành Tư]', out['highlighted_text'])
        self.assertNotIn('[?Mã Tổ', out['highlighted_text'])
        self.assertEqual(out['highlight_applied'], 1)
        # Bản nháp đã lưu đúng 1 dòng, source t531_draft.
        rows = self.drafts(conn)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['source'], 't531_draft')
        self.assertEqual(rows[0]['person_id'], 'A003623')
        self.assertEqual(rows[0]['model'], 'fake-model')
        # Không ghi translation_cache / translation_glossary.
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM translation_cache').fetchone()[0], 0)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM translation_glossary').fetchone()[0], 1)

    def test_prompt_contains_active_rules_and_verified_only(self):
        conn = make_db([('馬祖道一', 'Mã Tổ Đạo Nhất', 1)], self.RULES)
        chat = FakeChat(text='{"draft": "x", "terms": []}')
        self.run_once(conn, chat)
        p = chat.prompts[0]
        self.assertIn('[R01] Không thêm ý.', p)          # quy tắc active đưa vào
        self.assertNotIn('[R02]', p)                       # quy tắc dismissed không đưa vào
        self.assertIn('馬祖道一 = Mã Tổ Đạo Nhất', p)      # thuật ngữ đã xác minh
        self.assertIn('phiên dịch viên Phật học Hán–Việt', p)

    def test_unlocked_glossary_row_is_not_verified(self):
        conn = make_db([('馬祖道一', 'Mã Tổ Đạo Nhất', 0)], self.RULES)
        out_json = json.dumps({'draft': 'Mã Tổ Đạo Nhất thị chúng.',
                               'terms': [{'han': '馬祖道一', 'vi': 'Mã Tổ Đạo Nhất'}]}, ensure_ascii=False)
        out = self.run_once(conn, FakeChat(text=out_json))
        self.assertEqual(out['verified'], {})
        self.assertEqual(out['flags'], [{'han': '馬祖道一', 'vi': 'Mã Tổ Đạo Nhất'}])
        self.assertIn('[?Mã Tổ Đạo Nhất]', out['highlighted_text'])

    def test_invalid_json_saved_as_invalid_output(self):
        conn = make_db([], self.RULES)
        out = self.run_once(conn, FakeChat(text='không phải json'))
        self.assertEqual(out['status'], 'invalid_output')
        rows = self.drafts(conn)
        self.assertEqual(len(rows), 1)
        self.assertIn('invalid_output', rows[0]['draft'])

    def test_openrouter_error_writes_nothing(self):
        conn = make_db([], self.RULES)
        out = self.run_once(conn, FakeChat(error='http_429'))
        self.assertEqual(out, {'person_id': 'A003623', 'name_zh': '道一', 'status': 'error',
                               'reason': 'http_429'})
        self.assertEqual(self.drafts(conn), [])

    def test_gaiji_source_skips_without_calling_model(self):
        conn = make_db([], self.RULES)
        _app._dila_qc_gaiji = lambda text: True
        chat = FakeChat(text='{"draft": "x", "terms": []}')
        out = self.run_once(conn, chat)
        self.assertEqual(out['status'], 'skip')
        self.assertEqual(out['reason'], 'gaiji_source')
        self.assertEqual(chat.prompts, [])
        self.assertEqual(self.drafts(conn), [])

    def test_rare_char_source_held_without_model_call(self):
        conn = make_db([], self.RULES)
        _app._dila_person_source = lambda extra, zh, bio, lock: ({}, 'h', '馬祖道一', [])
        chat = FakeChat(text='{"draft": "x", "terms": []}')
        out = self.run_once(conn, chat)
        self.assertEqual(out['status'], 'skip')
        self.assertEqual(out['reason'], 'rare_char_source')
        self.assertEqual(out['rare_chars'], [''])
        self.assertEqual(chat.prompts, [])
        self.assertEqual(self.drafts(conn), [])

    def test_no_source_skips(self):
        conn = make_db([], self.RULES)
        _app._t148_get_extra = lambda pid: {}
        conn.execute("UPDATE people SET bio = ''")
        out = self.run_once(conn, FakeChat(text='{"draft": "x", "terms": []}'))
        self.assertEqual(out['status'], 'skip')
        self.assertEqual(out['reason'], 'no_source')


if __name__ == '__main__':
    unittest.main()

"""P0.5 — kiểm helper dùng chung của đường dịch Person, KHÔNG cần DB.

app.py không import được trong môi trường test (ensure_cbeta_ref_table cần DB thật),
nên test trích đúng các hàm cần thiết bằng AST rồi nạp vào namespace riêng.
"""
import ast
import json
import re
import unittest
from pathlib import Path

APP_PATH = Path(__file__).resolve().parents[1] / 'app.py'
WANTED = [
    '_dila_person_name_vi_map', '_dila_person_name_lock', '_dila_person_source',
    '_dila_person_postprocess', '_dila_person_store',
    # phụ thuộc thuần của các helper trên
    '_ok_hanviet_name', '_parse_dila_vi_json', '_post_edit_hanzi_leakage',
    '_t148_dila_missing_fields', '_t148_dila_source_fields', '_t73_source_hash',
    '_NON_HANVIET_NAME_WORDS', '_DILA_FIELD_LABELS',
    '_dila_place_reviewed_map', '_dila_place_lock', '_build_dila_card_prompt',
]


def _name_of(node):
    if isinstance(node, ast.FunctionDef):
        return node.name
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        return node.targets[0].id
    return None


def _load_helpers():
    src = APP_PATH.read_text(encoding='utf-8')
    tree = ast.parse(src)
    nodes = [n for n in tree.body if _name_of(n) in WANTED]
    found = {_name_of(n) for n in nodes}
    missing = set(WANTED) - found
    assert not missing, f'không tìm thấy trong app.py: {sorted(missing)}'
    mod = ast.Module(body=nodes, type_ignores=[])
    # source_hash nằm ở style_constitution (module thuần, không cần DB)
    import sys
    root = str(APP_PATH.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    import style_constitution
    ns = {'json': json, 're': re, '_t165_source_hash': style_constitution.source_hash}
    exec(compile(mod, str(APP_PATH), 'exec'), ns)
    return ns


class TestP05PersonHelpers(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.h = _load_helpers()

    def test_name_lock_keeps_only_valid_hanviet_names(self):
        extra = {'relations': [
            {'person_id': 'A000001', 'name': '法海 '},
            {'person_id': 'A000002', 'name': '今辨'},
            {'person_id': '', 'name': '無名'},
        ]}
        name_vi_map = {'A000001': 'Pháp Hải', 'A000002': ''}
        lock = self.h['_dila_person_name_lock'](extra, name_vi_map)
        self.assertEqual(lock, {'法海': {'name_vi': 'Pháp Hải', 'person_id': 'A000001'}})

    def test_name_vi_map_empty_when_no_relations(self):
        conn = _FakeConn()
        self.assertEqual(self.h['_dila_person_name_vi_map'](conn, {'relations': []}), {})
        self.assertEqual(conn.calls, 0)

    def test_source_matches_original_formula(self):
        extra = {'relations': [{'person_id': 'A000001', 'name': '法海'}]}
        person_name_lock = {'法海': {'name_vi': 'Pháp Hải', 'person_id': 'A000001'}}
        source_data, src_hash, res_src, lock_lines = self.h['_dila_person_source'](
            extra, '甲', '乙丙', person_name_lock)
        expected = self.h['_t148_dila_source_fields']('甲', '乙丙', extra)
        expected['relations'] = [{'person_id': 'A000001', 'name': '法海'}]
        self.assertEqual(source_data, expected)
        self.assertEqual(src_hash, self.h['_t73_source_hash'](
            json.dumps(expected, ensure_ascii=False, sort_keys=True)))
        self.assertEqual(lock_lines, ['法海=Pháp Hải(A000001)'])
        self.assertIn('乙丙', res_src)

    def test_postprocess_reports_placeholders_from_source_hanzi(self):
        source_data = {'name_zh': '今辨'}
        payload = {'bio_concise_vi': 'Sư [[N:今辨]] trụ chùa.'}
        pp = self.h['_dila_person_postprocess'](
            source_data, {}, json.dumps(payload, ensure_ascii=False))
        self.assertEqual(pp['placeholders'], ['今辨'])
        self.assertEqual(pp['placeholder_errors'], [])

    def test_postprocess_flags_placeholder_not_in_source(self):
        source_data = {'name_zh': '今辨'}
        payload = {'bio_concise_vi': 'Sư [[N:白雲]].'}
        pp = self.h['_dila_person_postprocess'](
            source_data, {}, json.dumps(payload, ensure_ascii=False))
        self.assertTrue(pp['placeholder_errors'])

    def test_prompt_rule_forbids_self_transliteration(self):
        src = APP_PATH.read_text(encoding='utf-8')
        self.assertIn('TUYỆT ĐỐI KHÔNG tự phiên âm Hán-Việt', src)
        self.assertIn('[[N:<cụm Hán>]]', src)
        self.assertNotIn('phiên âm Hán-Việt tiêu chuẩn Phật học (Thích Pháp Hải', src)

    def test_postprocess_invalid_json_returns_none(self):
        self.assertIsNone(self.h['_dila_person_postprocess']({}, {}, 'không phải json'))

    def test_postprocess_splits_suggested_rules_and_overrides_names(self):
        source_data = {'name_zh': '甲'}
        person_name_lock = {'法海': {'name_vi': 'Pháp Hải', 'person_id': 'A000001'}}
        payload = {
            'relations_vi': [{'person_id': 'A000001', 'name_vi': 'Sai Tên'}],
            'suggested_rules': [{'rule_code': 'X_Y'}],
        }
        pp = self.h['_dila_person_postprocess'](
            source_data, person_name_lock, json.dumps(payload, ensure_ascii=False))
        self.assertIsNotNone(pp)
        self.assertEqual(pp['suggested_raw'], [{'rule_code': 'X_Y'}])
        self.assertNotIn('suggested_rules', pp['vi_dict'])
        self.assertNotIn('suggested_rules', json.loads(pp['vi_json']))
        self.assertEqual(pp['vi_dict']['relations_vi'][0]['name_vi'], 'Pháp Hải')
        self.assertEqual(pp['missing'],
                         self.h['_t148_dila_missing_fields'](source_data, pp['vi_dict']))


class _FakeConn:
    def __init__(self):
        self.calls = 0

    def execute(self, *a, **k):
        self.calls += 1
        raise AssertionError('không được truy vấn DB khi không có relation')


class TestPlaceLock(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.h = _load_helpers()

    def _conn(self, rows):
        import sqlite3
        c = sqlite3.connect(':memory:')
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE namevi_map_places (name_zh TEXT, name_vi TEXT, vn_name_status TEXT)")
        c.executemany("INSERT INTO namevi_map_places VALUES (?,?,?)", rows)
        return c

    def test_only_reviewed_rows_count(self):
        c = self._conn([('少林寺', 'Thiếu Lâm Tự', 'reviewed'),
                        ('白雲寺', 'Bạch Vân Tự', 'auto')])
        m = self.h['_dila_place_reviewed_map'](c)
        self.assertEqual(m, {'少林寺': 'Thiếu Lâm Tự'})

    def test_ambiguous_reviewed_names_are_dropped(self):
        c = self._conn([('寺甲', 'A', 'reviewed'), ('寺甲', 'B', 'reviewed')])
        self.assertEqual(self.h['_dila_place_reviewed_map'](c), {})

    def test_place_lock_only_names_present_in_source(self):
        c = self._conn([('少林寺', 'Thiếu Lâm Tự', 'reviewed'),
                        ('天台山', 'Thiên Thai Sơn', 'reviewed')])
        lock, lines = self.h['_dila_place_lock'](c, '住於少林寺修道')
        self.assertEqual(lock, {'少林寺': 'Thiếu Lâm Tự'})
        self.assertEqual(lines, ['P:少林寺=Thiếu Lâm Tự'])

    def test_single_han_char_names_are_ignored(self):
        c = self._conn([('寺', 'Tự', 'reviewed')])
        lock, _ = self.h['_dila_place_lock'](c, '住於寺')
        self.assertEqual(lock, {})

    def test_prompt_contains_place_block_only_when_present(self):
        with_block = self.h['_build_dila_card_prompt'](
            {}, None, {}, {'少林寺': 'Thiếu Lâm Tự'})
        self.assertIn('=== ĐỊA DANH ĐÃ XÁC NHẬN', with_block)
        self.assertIn('少林寺 → Thiếu Lâm Tự', with_block)
        without = self.h['_build_dila_card_prompt']({}, None, {}, None)
        self.assertNotIn('=== ĐỊA DANH ĐÃ XÁC NHẬN', without)

    def test_prompt_lists_unconfirmed_relation_names_as_placeholders(self):
        data = {'relations': [
            {'person_id': 'A001706', 'name': '慧行'},
            {'person_id': 'A000263', 'name': '正因'},
            {'person_id': 'A000001', 'name': '少林'},
        ]}
        lock = {'少林': {'name_vi': 'Thiếu Lâm', 'person_id': 'A000001'}}
        p = self.h['_build_dila_card_prompt'](data, None, lock, None)
        self.assertIn('=== TÊN CHƯA XÁC NHẬN', p)
        self.assertIn('  慧行 → [[N:慧行]]', p)
        self.assertIn('  正因 → [[N:正因]]', p)
        # tên đã xác nhận KHÔNG được liệt kê là chưa xác nhận
        self.assertNotIn('  少林 → [[N:少林]]', p)
        # không có relation chưa xác nhận → không có khối
        none_block = self.h['_build_dila_card_prompt']({'relations': []}, None, {}, None)
        self.assertNotIn('=== TÊN CHƯA XÁC NHẬN', none_block)


if __name__ == '__main__':
    unittest.main()

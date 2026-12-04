"""T531: _t531_verified_pairs — triều đại chỉ đối chiếu với nguồn triều đại.

Chạy: python -m pytest tests/test_t531_verified_pairs.py -q
"""
import ast
import os
import sqlite3
import unittest

# Chỉ nạp riêng hàm từ app.py (import app kéo theo lineage.db, không cần cho test này).
_APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app.py')
_tree = ast.parse(open(_APP, encoding='utf-8').read())
_node = next(n for n in _tree.body if isinstance(n, ast.FunctionDef) and n.name == '_t531_verified_pairs')
_ns = {'sqlite3': sqlite3}
exec(compile(ast.Module([_node], []), _APP, 'exec'), _ns)
_verified_pairs = _ns['_t531_verified_pairs']


def _conn(with_manual=True, with_dila=True):
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.executescript("""
        CREATE TABLE translation_glossary (term_zh TEXT, term_vi TEXT, is_locked INTEGER);
        CREATE TABLE namevi_map_places (name_zh TEXT, name_vi TEXT, vn_name_status TEXT);
        CREATE TABLE dila_catalog_works (title_zh TEXT, title_vi TEXT, vi_source TEXT,
                                         vi_status TEXT, dynasty_zh TEXT, dynasty_vi TEXT);
    """)
    if with_manual:
        c.execute("CREATE TABLE dynasty_vi_manual (dynasty_zh TEXT, dynasty_vi TEXT)")
    c.execute("INSERT INTO namevi_map_places VALUES ('唐', 'Đường Quốc', 'reviewed')")
    c.execute("INSERT INTO namevi_map_places VALUES ('幽州', 'U Châu', 'reviewed')")
    c.execute("INSERT INTO namevi_map_places VALUES ('幽州', 'Phạm Dương Quận', 'reviewed')")
    if with_dila:
        c.execute("INSERT INTO dila_catalog_works VALUES (NULL, NULL, NULL, NULL, '唐', 'Đường')")
        c.execute("INSERT INTO dila_catalog_works VALUES (NULL, NULL, NULL, NULL, '清', 'Thanh')")
    if with_manual:
        c.execute("INSERT INTO dynasty_vi_manual VALUES ('唐', 'Đường')")
    return c


class TestVerifiedPairs(unittest.TestCase):
    def test_dynasty_han_uses_only_dynasty_sources(self):
        pairs = _verified_pairs(_conn())
        tang = {v for z, v in pairs if z == '唐'}
        self.assertEqual(tang, {'Đường'})  # place row 唐→Đường Quốc bị loại

    def test_dila_dynasty_pair_counts_without_manual_row(self):
        pairs = _verified_pairs(_conn(with_manual=False))
        self.assertEqual({v for z, v in pairs if z == '唐'}, {'Đường'})
        self.assertIn(('清', 'Thanh'), pairs)

    def test_non_dynasty_han_keeps_place_pairs(self):
        pairs = _verified_pairs(_conn())
        self.assertIn(('幽州', 'U Châu'), pairs)
        self.assertIn(('幽州', 'Phạm Dương Quận'), pairs)  # không đổi hành vi ngoài triều đại

    def test_missing_tables_tolerated(self):
        c = sqlite3.connect(':memory:')
        c.row_factory = sqlite3.Row
        self.assertEqual(_verified_pairs(c), [])


if __name__ == '__main__':
    unittest.main()

# -*- coding: utf-8 -*-
import json
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import t_fix_places_dila_namezh as fx  # noqa: E402

XML_OK = ('<place xmlns="http://www.tei-c.org/ns/1.0" xml:id="PL1">'
          '<placeName xml:lang="zho-Hant">幽州</placeName>'
          '<placeName type="alternative" xml:lang="zho-Hant">范陽郡</placeName></place>')
XML_BAD_ENT = ('<place xmlns="http://www.tei-c.org/ns/1.0" xml:id="PL2">'
               '<placeName xml:lang="zho-Hant">濛&amp;#x23FDE</placeName></place>')


def make_db(path):
    c = sqlite3.connect(path)
    c.execute('CREATE TABLE places_dila (id TEXT PRIMARY KEY, name TEXT, name_zh TEXT, raw_xml TEXT)')
    c.execute("INSERT INTO places_dila VALUES ('PL1','幽州','范陽郡',?)", (XML_OK,))
    c.execute("INSERT INTO places_dila VALUES ('PL3','x','x',?)", ('<place xmlns="http://www.tei-c.org/ns/1.0"/>',))
    c.execute("INSERT INTO places_dila VALUES ('PL2','濛','濛',?)", (XML_BAD_ENT,))
    c.execute("INSERT INTO places_dila VALUES ('PL4','ok','ok',NULL)")
    c.commit()
    return c


class FixTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, 'db.sqlite')
        make_db(self.db).close()

    def test_primary_name_skips_alternative(self):
        self.assertEqual(fx.primary_name(XML_OK), '幽州')

    def test_plan_lists_only_real_changes(self):
        c = sqlite3.connect(self.db)
        changes, skipped = fx.plan(c)
        self.assertEqual(changes, [{'id': 'PL1', 'old': '范陽郡', 'new': '幽州'}])
        reasons = {s['id']: s['reason'] for s in skipped}
        self.assertIn('PL2', reasons)  # còn thực thể HTML → không sửa
        self.assertIn('PL3', reasons)  # không có placeName chính
        self.assertIn('PL4', reasons)  # không có XML
        c.close()

    def test_non_han_primary_is_skipped(self):
        c = sqlite3.connect(self.db)
        xml_lat = ('<place xmlns="http://www.tei-c.org/ns/1.0" xml:id="PL5">'
                   '<placeName xml:lang="sa-Latn">Bāxtriš</placeName>'
                   '<placeName type="alternative" xml:lang="zho-Hant">藍氏</placeName></place>')
        c.execute("INSERT INTO places_dila VALUES ('PL5','B','藍氏',?)", (xml_lat,))
        c.commit()
        changes, skipped = fx.plan(c)
        self.assertNotIn('PL5', [x['id'] for x in changes])
        self.assertIn('PL5', [s['id'] for s in skipped])
        c.close()

    def test_dry_run_writes_nothing(self):
        fx.main(['--db', self.db, '--outdir', self.tmp])
        c = sqlite3.connect(self.db)
        self.assertEqual(c.execute("SELECT name_zh FROM places_dila WHERE id='PL1'").fetchone()[0], '范陽郡')
        c.close()

    def test_apply_then_revert_roundtrip(self):
        fx.main(['--db', self.db, '--outdir', self.tmp, '--apply'])
        c = sqlite3.connect(self.db)
        self.assertEqual(c.execute("SELECT name_zh FROM places_dila WHERE id='PL1'").fetchone()[0], '幽州')
        c.close()
        logs = [f for f in os.listdir(self.tmp) if f.startswith('applied_')]
        self.assertEqual(len(logs), 1)
        fx.main(['--db', self.db, '--revert', os.path.join(self.tmp, logs[0])])
        c = sqlite3.connect(self.db)
        self.assertEqual(c.execute("SELECT name_zh FROM places_dila WHERE id='PL1'").fetchone()[0], '范陽郡')
        c.close()

    def test_apply_aborts_when_row_changed_meanwhile(self):
        c = sqlite3.connect(self.db)
        changes, _ = fx.plan(c)
        c.execute("UPDATE places_dila SET name_zh='khác' WHERE id='PL1'")
        c.commit()
        with self.assertRaises(RuntimeError):
            fx.apply_changes(c, changes)
        self.assertEqual(c.execute("SELECT name_zh FROM places_dila WHERE id='PL1'").fetchone()[0], 'khác')
        c.close()


if __name__ == '__main__':
    unittest.main()

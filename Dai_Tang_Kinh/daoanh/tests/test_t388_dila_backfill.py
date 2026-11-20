# -*- coding: utf-8 -*-
"""T388 — kiểm thử nạp bổ sung DILA person (DB tạm, không chạm DB thật).
Chạy: python -X utf8 -m unittest tests.test_t388_dila_backfill -v   (từ daoanh/)
"""
import importlib.util
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAOANH = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, DAOANH)

from src_python import ttl_db_sources as src  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    't388', os.path.join(DAOANH, 'scripts', 't388_dila_person_backfill_2026_10.py'))
t388 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t388)

XML_TMPL = '''<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0" xmlns:xml="http://www.w3.org/XML/1998/namespace">
<text><body><listPerson>
{persons}
</listPerson></body></text></TEI>'''


def _person(aid, name):
    return (f'<person xml:id="{aid}"><persName xml:lang="zho-Hant">{name}</persName></person>')


class BackfillTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        d = self._td.name
        self.xml = os.path.join(d, 'auth.xml')
        persons = [_person('A000001', '甲'), _person('A000002', '乙'),
                   _person('A000003', '丙'), _person('A000004', '丁')]
        with open(self.xml, 'w', encoding='utf-8') as f:
            f.write(XML_TMPL.format(persons='\n'.join(persons)))
        self.db = os.path.join(d, 'lineage.db')
        conn = sqlite3.connect(self.db)
        conn.executescript(src.SCHEMA)
        # DB đã có 2 record 2026-09 (A000001, A000002); thiếu A000003, A000004
        for aid in ('A000001', 'A000002'):
            conn.execute(
                "INSERT INTO ttl_v2_source_records(kind,record_id,source_group,filename,version,sha256,"
                "raw_text,parse_status,main_slug,metadata_json,import_run_id,created_at) "
                "VALUES('DILA_XML',?, 'authority','x','2026-09','h','<person/>','valid','','{}','old',"
                "'2026-09-01')", (aid,))
        conn.commit()
        conn.close()
        self._old_backup = t388.BACKUP_DIR
        t388.BACKUP_DIR = os.path.join(d, 'backups')

    def tearDown(self):
        t388.BACKUP_DIR = self._old_backup
        self._td.cleanup()

    def test_plan_tim_dung_id_thieu(self):
        have, total, missing = t388.plan(self.db, self.xml)
        self.assertEqual(total, 4)
        self.assertEqual(have, {'A000001', 'A000002'})
        self.assertEqual([a for a, _ in missing], ['A000003', 'A000004'])

    def test_apply_chi_them_thieu_va_giu_nguyen_cu(self):
        have, total, missing = t388.plan(self.db, self.xml)
        rc = t388.apply(self.db, self.xml, missing, total, src.file_digest(self.xml))
        self.assertEqual(rc, 0)
        conn = sqlite3.connect(self.db)
        try:
            ids = sorted(r[0] for r in conn.execute(
                "SELECT record_id FROM ttl_v2_source_records WHERE kind='DILA_XML'"))
            self.assertEqual(ids, ['A000001', 'A000002', 'A000003', 'A000004'])
            # record cũ không đổi
            old = conn.execute("SELECT version, raw_text FROM ttl_v2_source_records "
                               "WHERE record_id='A000001'").fetchone()
            self.assertEqual(old, ('2026-09', '<person/>'))
            # record mới là bản 2026-10 và có run truy vết
            new = conn.execute("SELECT version, import_run_id, parse_status FROM ttl_v2_source_records "
                               "WHERE record_id='A000003'").fetchone()
            self.assertEqual(new[0], '2026-10')
            self.assertTrue(new[1].startswith('T388-'))
            self.assertEqual(new[2], 'valid')
            run = conn.execute("SELECT status FROM ttl_v2_source_import_runs WHERE id=?",
                               (new[1],)).fetchone()
            self.assertEqual(run[0], 'completed')
        finally:
            conn.close()
        # sao lưu đã được tạo
        self.assertTrue(os.listdir(t388.BACKUP_DIR))

    def test_apply_lan_hai_khong_nhan_doi(self):
        have, total, missing = t388.plan(self.db, self.xml)
        t388.apply(self.db, self.xml, missing, total, src.file_digest(self.xml))
        have2, _t, missing2 = t388.plan(self.db, self.xml)
        self.assertEqual(missing2, [])
        self.assertEqual(len(have2), 4)


if __name__ == '__main__':
    unittest.main()

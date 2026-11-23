"""P4 — kiểm sổ tên treo và nạp lại (SQLite trong bộ nhớ, không chạm DB thật, không LLM)."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pending_name_resolver import (  # noqa: E402
    approved_names, backfill_slots, list_pending_groups, open_slots, render_vi, resolve_pending_names)

PASS = {'identity_status': 'pass', 'identity_issues': [], 'identity_lock_hash': 'h'}
FAIL = {'identity_status': 'failed', 'identity_issues': [{'code': 'X'}], 'identity_lock_hash': 'h'}


def _db():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE people (id TEXT PRIMARY KEY, name_zh TEXT, name_vi TEXT)")
    c.execute("CREATE TABLE namevi_map_places (id INTEGER PRIMARY KEY, name_zh TEXT, name_vi TEXT,"
              " vn_name_status TEXT)")
    c.execute("CREATE TABLE translation_cache (id INTEGER PRIMARY KEY, entity_id TEXT, source_type TEXT,"
              " status TEXT, translated_text TEXT, identity_status TEXT, identity_issues TEXT,"
              " identity_lock_hash TEXT, updated_at TEXT)")
    return c


def _draft(c, pid, vi):
    c.execute("INSERT INTO translation_cache (entity_id, source_type, status, translated_text,"
              " identity_status, identity_issues) VALUES (?,?,?,?,?,?)",
              (pid, 'dila_card', 'auto', json.dumps(vi, ensure_ascii=False), 'review_required', '[]'))


class TestRender(unittest.TestCase):

    def test_replaces_approved_and_keeps_unapproved(self):
        vi = {'a': 'Sư [[N:今辨]] và [[N:方會]]', 'b': [{'n': '[[N:今辨]]'}], 'k': 3}
        out = render_vi(vi, {'今辨': 'Kim Biện'})
        self.assertEqual(out, {'a': 'Sư Kim Biện và [[N:方會]]', 'b': [{'n': 'Kim Biện'}], 'k': 3})


class TestApprovedNames(unittest.TestCase):

    def test_people_single_value_is_approved(self):
        c = _db()
        c.execute("INSERT INTO people VALUES ('A000001','今辨','Kim Biện')")
        approved, refs = approved_names(c, ['今辨'])
        self.assertEqual(approved, {'今辨': 'Kim Biện'})
        self.assertEqual(refs['今辨'], 'people:A000001')

    def test_unreviewed_place_is_ignored(self):
        c = _db()
        c.execute("INSERT INTO namevi_map_places VALUES (1,'少林寺','Thiếu Lâm Tự','auto')")
        self.assertEqual(approved_names(c, ['少林寺'])[0], {})

    def test_reviewed_place_is_approved(self):
        c = _db()
        c.execute("INSERT INTO namevi_map_places VALUES (1,'少林寺','Thiếu Lâm Tự','reviewed')")
        self.assertEqual(approved_names(c, ['少林寺'])[0], {'少林寺': 'Thiếu Lâm Tự'})

    def test_conflicting_sources_are_not_approved(self):
        c = _db()
        c.execute("INSERT INTO people VALUES ('A000001','寺甲','Giáp A')")
        c.execute("INSERT INTO namevi_map_places VALUES (1,'寺甲','Giáp B','reviewed')")
        self.assertEqual(approved_names(c, ['寺甲'])[0], {})


class TestOpenSlots(unittest.TestCase):

    def test_dedup_within_open_slots(self):
        c = _db()
        self.assertEqual(open_slots(c, 'A1', ['今辨', '今辨', '方會'], now='t'), 2)
        self.assertEqual(open_slots(c, 'A1', ['今辨'], now='t'), 0)


class TestResolve(unittest.TestCase):

    def _setup_one(self):
        c = _db()
        c.execute("INSERT INTO people VALUES ('A000111','今辨','Kim Biện')")
        _draft(c, 'A000111', {'bio_concise_vi': 'Sư [[N:今辨]] trụ chùa.'})
        open_slots(c, 'A000111', ['今辨'], now='t0')
        return c

    def test_promotes_draft_when_recheck_passes(self):
        c = self._setup_one()
        seen = {}

        def recheck(pid, vi_json):
            seen['vi'] = json.loads(vi_json)
            return PASS

        rep = resolve_pending_names(c, recheck, dry_run=False)
        self.assertEqual(rep['promoted'], ['A000111'])
        self.assertEqual(seen['vi']['bio_concise_vi'], 'Sư Kim Biện trụ chùa.')
        row = c.execute("SELECT translated_text, identity_status FROM translation_cache").fetchone()
        self.assertEqual(row['identity_status'], 'pass')
        self.assertNotIn('[[', row['translated_text'])
        slot = c.execute("SELECT status, resolved_vi, resolved_ref FROM pending_name_slots").fetchone()
        self.assertEqual((slot['status'], slot['resolved_vi']), ('resolved', 'Kim Biện'))
        self.assertEqual(slot['resolved_ref'], 'people:A000111')

    def test_dry_run_writes_nothing(self):
        c = self._setup_one()
        rep = resolve_pending_names(c, lambda pid, vj: PASS, dry_run=True)
        self.assertEqual(rep['promoted'], ['A000111'])
        self.assertEqual(c.execute("SELECT identity_status FROM translation_cache").fetchone()[0],
                         'review_required')
        self.assertEqual(c.execute("SELECT status FROM pending_name_slots").fetchone()[0], 'open')

    def test_recheck_failure_keeps_draft_and_open_slots(self):
        c = self._setup_one()
        rep = resolve_pending_names(c, lambda pid, vj: FAIL, dry_run=False)
        self.assertEqual(rep['recheck_failed'][0]['person_id'], 'A000111')
        self.assertEqual(c.execute("SELECT identity_status FROM translation_cache").fetchone()[0],
                         'review_required')
        self.assertEqual(c.execute("SELECT status FROM pending_name_slots").fetchone()[0], 'open')

    def test_person_with_another_open_name_is_not_promoted(self):
        c = _db()
        c.execute("INSERT INTO people VALUES ('A000111','今辨','Kim Biện')")
        _draft(c, 'A000111', {'x': '[[N:今辨]] và [[N:方會]]'})
        open_slots(c, 'A000111', ['今辨', '方會'], now='t0')
        rep = resolve_pending_names(c, lambda pid, vj: PASS, dry_run=False)
        self.assertEqual(rep['promoted'], [])
        self.assertEqual(rep['kept_draft'][0]['still_open'], ['方會'])
        self.assertEqual(c.execute("SELECT status FROM pending_name_slots WHERE source_hanzi='今辨'")
                         .fetchone()[0], 'open')

    def test_missing_draft_marks_slots_stale(self):
        c = _db()
        c.execute("INSERT INTO people VALUES ('A000222','方會','Phương Hội')")
        open_slots(c, 'A000222', ['方會'], now='t0')
        rep = resolve_pending_names(c, lambda pid, vj: PASS, dry_run=False)
        self.assertEqual(rep['stale'], ['A000222'])
        self.assertEqual(c.execute("SELECT status FROM pending_name_slots").fetchone()[0], 'stale')

    def test_unapproved_hanzi_changes_nothing(self):
        c = _db()
        _draft(c, 'A000333', {'x': '[[N:白雲]]'})
        open_slots(c, 'A000333', ['白雲'], now='t0')
        rep = resolve_pending_names(c, lambda pid, vj: PASS, dry_run=False)
        self.assertEqual(rep['promoted'], [])
        self.assertEqual(c.execute("SELECT status FROM pending_name_slots").fetchone()[0], 'open')


class TestListGroups(unittest.TestCase):

    def test_groups_by_hanzi_with_approved_hint(self):
        c = _db()
        c.execute("INSERT INTO people VALUES ('A000111','今辨','Kim Biện')")
        open_slots(c, 'A000111', ['今辨', '方會'], now='t1')
        open_slots(c, 'A000222', ['今辨'], now='t2')
        groups = list_pending_groups(c)
        self.assertEqual(groups[0]['source_hanzi'], '今辨')
        self.assertEqual(groups[0]['slot_count'], 2)
        self.assertEqual(groups[0]['person_ids'], ['A000111', 'A000222'])
        self.assertEqual(groups[0]['approved_vi'], 'Kim Biện')
        self.assertEqual(groups[0]['oldest'], 't1')
        other = [g for g in groups if g['source_hanzi'] == '方會'][0]
        self.assertIsNone(other['approved_vi'])

    def test_resolved_slots_not_listed(self):
        c = _db()
        open_slots(c, 'A1', ['今辨'], now='t')
        c.execute("UPDATE pending_name_slots SET status='resolved'")
        self.assertEqual(list_pending_groups(c), [])


class TestBackfill(unittest.TestCase):

    def _cache(self, c, pid, text, identity='review_required', status='auto'):
        c.execute("INSERT INTO translation_cache (entity_id, source_type, status, translated_text,"
                  " identity_status, identity_issues) VALUES (?,?,?,?,?,?)",
                  (pid, 'dila_card', status, text, identity, '[]'))

    def test_finds_drafts_with_placeholders_only(self):
        c = _db()
        self._cache(c, 'A1', json.dumps({'x': 'Sư [[N:今辨]]'}, ensure_ascii=False))
        self._cache(c, 'A2', json.dumps({'x': 'không có tên treo'}, ensure_ascii=False))
        self._cache(c, 'A3', json.dumps({'x': '[[N:方會]]'}, ensure_ascii=False), identity='pass')
        self._cache(c, 'A4', 'không phải json [[N:白雲]]')
        rep = backfill_slots(c, dry_run=True, now='t')
        self.assertEqual(rep['drafts_found'], 1)
        self.assertEqual(rep['plan'][0]['person_id'], 'A1')
        # dry-run không được tạo bảng (có thể đang mở ở chế độ chỉ đọc)
        self.assertIsNone(c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='pending_name_slots'").fetchone())

    def test_apply_creates_slots_and_is_idempotent(self):
        c = _db()
        self._cache(c, 'A1', json.dumps({'x': '[[N:今辨]] và [[N:方會]]'}, ensure_ascii=False))
        first = backfill_slots(c, dry_run=False, now='t')
        self.assertEqual(first['slots_added'], 2)
        second = backfill_slots(c, dry_run=False, now='t')
        self.assertEqual(second['slots_added'], 0)
        rows = c.execute("SELECT source_hanzi FROM pending_name_slots WHERE status='open'"
                         " ORDER BY source_hanzi").fetchall()
        self.assertEqual([r[0] for r in rows], ['今辨', '方會'])


if __name__ == '__main__':
    unittest.main()

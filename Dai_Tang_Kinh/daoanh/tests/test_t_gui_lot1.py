# -*- coding: utf-8 -*-
"""Lượt 1 (đợt d): vòng lặp dừng đúng, chỉ ID thành công được tính, lỗi tạm thời thử lại rồi dừng."""
import json
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import or_draft_rules as ord_  # noqa: E402

OK = {'status': 'ok'}
UNLOCKED = {'status': 'glossary_unlocked', 'unlocked_terms': ['禪']}
TEMP = {'status': 'error', 'reason': 'http_429'}
INVALID = {'status': 'invalid_output', 'reason': 'bad json'}
SKIP = {'status': 'skip', 'reason': 'no_source'}


class Harness:
    """Hàm giả lập: trial_fn trả theo kịch bản; ghi lại gọi, sleep, ghi hàng chờ."""

    def __init__(self, script, stop_after=None, clock_step=0.0):
        self.script = script          # pid -> list kết quả theo lần thử (hoặc một kết quả)
        self.calls = []
        self.sleeps = []
        self.records = []
        self.t = 0.0
        self.clock_step = clock_step
        self.stop_after = stop_after  # số lần should_stop() trả True sau bao nhiêu lần gọi
        self._stop_checks = 0

    def trial(self, pid):
        self.calls.append(pid)
        seq = self.script[pid]
        if isinstance(seq, dict):
            return seq
        r = seq.pop(0) if len(seq) > 1 else seq[0]
        return r

    def sleep(self, s):
        self.sleeps.append(s)

    def clock(self):
        self.t += self.clock_step
        return self.t

    def should_stop(self):
        self._stop_checks += 1
        return self.stop_after is not None and self._stop_checks > self.stop_after

    def record(self, pid, outcome, result, attempts):
        self.records.append((pid, outcome, attempts))

    def run(self, cands, **kw):
        return ord_.lot1_run_loop(cands, self.trial, self.record, self.sleep, self.clock,
                                  self.should_stop, **kw)


class Lot1LoopTest(unittest.TestCase):
    def test_stops_at_target_of_successes(self):
        ids = ['P%03d' % i for i in range(30)]
        h = Harness({p: OK for p in ids})
        out = h.run(ids)
        self.assertEqual(out['ok_count'], 20)
        self.assertEqual(out['scanned'], 20)
        self.assertEqual(out['status'], 'done')
        self.assertIn('đủ 20', out['stop_reason'])

    def test_only_successes_count_toward_target(self):
        ids = ['P%03d' % i for i in range(60)]
        script = {p: (OK if i % 2 == 0 else UNLOCKED) for i, p in enumerate(ids)}
        h = Harness(script)
        out = h.run(ids)
        self.assertEqual(out['ok_count'], 20)
        # OK ở chỉ số chẵn: thành công thứ 20 là chỉ số 38 ⇒ quét 39 ID (20 ok + 19 unlocked)
        self.assertEqual(out['scanned'], 39)
        unlocked_recorded = [r for r in h.records if r[1] == 'glossary_unlocked']
        self.assertEqual(len(unlocked_recorded), 19)

    def test_glossary_unlocked_does_not_call_model_spacing(self):
        ids = ['P1', 'P2']
        h = Harness({'P1': UNLOCKED, 'P2': UNLOCKED})
        out = h.run(ids)
        self.assertEqual(out['ok_count'], 0)
        self.assertEqual(h.sleeps, [])  # không gọi model ⇒ không chờ 3 giây

    def test_temp_error_retries_then_stops_whole_run(self):
        ids = ['P1', 'P2', 'P3']
        h = Harness({'P1': OK, 'P2': TEMP, 'P3': OK})
        out = h.run(ids)
        self.assertEqual(h.calls.count('P2'), 3)      # thử tối đa 3 lần
        self.assertNotIn('P3', h.calls)               # dừng cả lượt
        self.assertEqual(out['status'], 'stopped')
        self.assertIn('lỗi tạm thời ở P2', out['stop_reason'])
        self.assertEqual(out['ok_count'], 1)
        self.assertEqual(h.records[-1], ('P2', 'temp', 3))

    def test_temp_error_recovers_on_retry(self):
        ids = ['P1', 'P2']
        h = Harness({'P1': [TEMP, OK], 'P2': OK})
        out = h.run(ids)
        self.assertEqual(out['ok_count'], 2)
        self.assertEqual(out['status'], 'done')
        self.assertEqual(h.calls.count('P1'), 2)

    def test_invalid_exhausted_goes_to_queue_and_continues(self):
        ids = ['P1', 'P2']
        h = Harness({'P1': INVALID, 'P2': OK})
        out = h.run(ids)
        self.assertEqual(h.calls.count('P1'), 3)
        self.assertEqual(out['ok_count'], 1)           # P1 không tính, P2 thành công
        self.assertEqual(out['status'], 'done')
        self.assertEqual(h.records[0], ('P1', 'invalid', 3))

    def test_permanent_skip_recorded_not_counted(self):
        ids = ['P1', 'P2']
        h = Harness({'P1': SKIP, 'P2': OK})
        out = h.run(ids)
        self.assertEqual(out['ok_count'], 1)
        self.assertEqual(h.records[0], ('P1', 'permanent', 1))

    def test_time_cap_stops(self):
        ids = ['P%d' % i for i in range(10)]
        h = Harness({p: OK for p in ids}, clock_step=3000.0)
        out = h.run(ids, max_seconds=7200)
        self.assertEqual(out['stop_reason'], 'hết 2 giờ')
        self.assertLess(out['ok_count'], 20)

    def test_stop_request_before_start(self):
        ids = ['P1']
        h = Harness({'P1': OK}, stop_after=0)
        out = h.run(ids)
        self.assertEqual(out['stop_reason'], 'dừng theo yêu cầu')
        self.assertEqual(out['scanned'], 0)
        self.assertEqual(h.calls, [])

    def test_spacing_after_model_call(self):
        ids = ['P1', 'P2']
        h = Harness({'P1': OK, 'P2': OK})
        h.run(ids, spacing=3)
        self.assertEqual(h.sleeps, [3, 3])  # sau mỗi lần gọi model (kể cả lần cuối)


class Lot1HelpersTest(unittest.TestCase):
    def test_outcome_mapping(self):
        self.assertEqual(ord_.lot1_outcome(OK), 'ok')
        self.assertEqual(ord_.lot1_outcome(UNLOCKED), 'glossary_unlocked')
        self.assertEqual(ord_.lot1_outcome(INVALID), 'invalid')
        self.assertEqual(ord_.lot1_outcome(TEMP), 'temp')
        self.assertEqual(ord_.lot1_outcome(SKIP), 'permanent')

    def test_called_model(self):
        self.assertTrue(ord_.lot1_called_model(OK))
        self.assertFalse(ord_.lot1_called_model(UNLOCKED))
        self.assertFalse(ord_.lot1_called_model(SKIP))

    def _db(self):
        c = sqlite3.connect(':memory:')
        c.execute('CREATE TABLE people (id TEXT PRIMARY KEY, bio TEXT)')
        c.execute('CREATE TABLE openrouter_draft (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT, '
                  'model TEXT, source TEXT, draft TEXT)')
        c.executemany('INSERT INTO people VALUES (?,?)',
                      [('P1', '傳'), ('P2', '傳'), ('P3', '傳'), ('P4', ''), ('P5', None)])
        c.executemany('INSERT INTO openrouter_draft (person_id, model, source, draft) VALUES (?,?,?,?)', [
            ('P2', 'm', 't531_draft', json.dumps({'status': 'ok'})),
            ('P3', 'm', 't531_draft', json.dumps({'status': 'invalid_output'})),
        ])
        ord_.lot1_ensure(c)
        return c

    def test_candidates_need_bio_and_no_ok_draft(self):
        c = self._db()
        ids = [r[0] for r in c.execute(ord_.lot1_candidate_sql()).fetchall()]
        # P1: có bio, chưa nháp → ứng viên; P3: nháp invalid vẫn là ứng viên; P2 đã có nháp ok; P4/P5 không bio.
        self.assertEqual(ids, ['P1', 'P3'])

    def test_editor_queue_dedupes_open_entries(self):
        c = self._db()
        self.assertTrue(ord_.editor_queue_add(c, 'P1', 'glossary_unlocked', '禪', 1, '2026-12-06T10:00:00'))
        self.assertFalse(ord_.editor_queue_add(c, 'P1', 'glossary_unlocked', '禪', 2, '2026-12-07T10:00:00'))
        self.assertTrue(ord_.editor_queue_add(c, 'P1', 'no_source', '', 2, '2026-12-07T10:00:00'))
        self.assertEqual(c.execute("SELECT COUNT(*) FROM dt_editor_queue").fetchone()[0], 2)

    def test_ran_today_detects_schedule_run(self):
        c = self._db()
        c.execute("INSERT INTO dt_lot1_run (trigger, started_at, status) VALUES ('schedule','2026-12-06T10:00:01','done')")
        self.assertTrue(ord_.lot1_ran_today(c, '2026-12-06'))
        self.assertFalse(ord_.lot1_ran_today(c, '2026-12-07'))

    def test_manual_run_does_not_block_schedule(self):
        c = self._db()
        c.execute("INSERT INTO dt_lot1_run (trigger, started_at, status) VALUES ('manual','2026-12-06T15:00:00','done')")
        self.assertFalse(ord_.lot1_ran_today(c, '2026-12-06'))


if __name__ == '__main__':
    unittest.main()

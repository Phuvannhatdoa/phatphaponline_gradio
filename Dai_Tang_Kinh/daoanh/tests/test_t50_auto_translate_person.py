# -*- coding: utf-8 -*-
"""
test_t50_auto_translate_person.py — "Dịch tự động" Person (worker nền, thread
daemon) thêm trong worktree wt/auto-translate-person (2026-11-13).

Kiểm:
  - PASS: dịch đạt (JSON hợp lệ + đủ trường) → ghi translation_cache(dila_card),
    cursor/worker tiến tới ID kế tiếp.
  - FAIL (JSON hỏng / không PASS cổng validate): KHÔNG ghi translation_cache,
    đưa vào t50_auto_translate_waitlist (status='pending'), không ghi đè gì cũ.
  - quota (heuristic theo chuỗi lỗi): worker KHÔNG chết — chuyển phase
    'waiting_quota', "ngủ" (giả lập thời gian qua _T50AUTO_QUOTA_SLEEP_SECONDS/
    _T50AUTO_POLL_SECONDS rút ngắn — KHÔNG ngủ thật 5 giờ), rồi tự tiếp tục
    ĐÚNG ID đang dở, không tính là fail/không vào waitlist.
  - Chỉ 1 worker cùng lúc (start lần 2 khi đang chạy → từ chối).
  - Dừng giữa chừng (nút Dừng / action=stop) dừng sau ID hiện tại.
  - pick_next_id: ưu tiên ID "fresh" (chưa dịch lần nào) tăng dần theo id,
    hết fresh mới sang waitlist; không ID nào → None.
  - Route auth: thiếu X-Session-Token → 403.

DB dùng trong test: file sqlite tạm tạo bởi tempfile, KHÔNG đụng
data/lineage.db thật. app.DB_PATH, app.verify_session, app._T148_DILA_EXTRA/
_T148_EXTRA_LOADED (tránh load XML DILA thật) và t167_gateway.PROVIDERS['codex']
(nhà cung cấp giả — KHÔNG gọi Codex thật) đều được monkeypatch trong setUp,
khôi phục nguyên trạng ở tearDown.
"""
import os
import sqlite3
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAOANH = os.path.dirname(HERE)
sys.path.insert(0, DAOANH)

FIXTURE_TOKEN = 'fixture-token-t50auto'
PEOPLE_IDS = ['A000001', 'A000002', 'A000003']


def _build_fixture_db(path):
    """Schema tối giản khớp đúng cột production thật cần (xem data/lineage.db
    qua `sqlite3 ... PRAGMA table_info` khi viết test này — translation_cache
    giữ UNIQUE(source_hash, source_type) vì style_constitution.write_cache()
    dùng ON CONFLICT(source_hash, source_type))."""
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE people (
            id TEXT PRIMARY KEY,
            name_zh TEXT,
            name_vi TEXT,
            bio TEXT,
            source_origin TEXT DEFAULT 'DILA',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE translation_cache (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            source_hash     TEXT NOT NULL,
            source_type     TEXT DEFAULT 'person_bio',
            entity_id       TEXT,
            source_text     TEXT NOT NULL,
            translated_text TEXT NOT NULL,
            model_id        TEXT,
            rules_version   TEXT,
            status          TEXT DEFAULT 'auto',
            report_count    INTEGER DEFAULT 0,
            approved_by     TEXT,
            approved_at     TEXT,
            created_at      TEXT DEFAULT (datetime('now')),
            updated_at      TEXT DEFAULT (datetime('now')),
            history_json TEXT, identity_status TEXT, identity_issues TEXT,
            identity_lock_hash TEXT, constitution_hash TEXT,
            selected_rule_codes TEXT, glossary_hash TEXT,
            validation_status TEXT, validation_report TEXT, validated_at TEXT,
            UNIQUE(source_hash, source_type)
        )
    """)
    conn.execute("""
        CREATE TABLE translation_rules (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_code   TEXT UNIQUE NOT NULL,
            rule_type   TEXT,
            description TEXT,
            rule_text   TEXT NOT NULL,
            is_active   INTEGER DEFAULT 1,
            priority    INTEGER DEFAULT 100,
            created_by  TEXT DEFAULT 'system',
            created_at  TEXT DEFAULT (datetime('now')),
            updated_at  TEXT DEFAULT (datetime('now')),
            status TEXT DEFAULT 'active', suggested_by TEXT,
            ruleset_id TEXT DEFAULT '', ruleset_version TEXT DEFAULT '',
            is_canonical INTEGER NOT NULL DEFAULT 0,
            identity_lock_policy TEXT DEFAULT 'P-PARTIAL',
            match_scope TEXT DEFAULT 'always', match_terms TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE translation_glossary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            term_zh TEXT NOT NULL,
            term_vi TEXT NOT NULL,
            source_label TEXT DEFAULT 'tu_dien_danh_tac',
            is_locked INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE (term_zh, term_vi)
        )
    """)
    conn.execute("""
        CREATE TABLE translation_exemplar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zh TEXT NOT NULL,
            vi TEXT NOT NULL,
            source_lexicon TEXT DEFAULT '',
            source_label TEXT DEFAULT 'tu_dien_danh_tac',
            length_zh INTEGER DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    for pid in PEOPLE_IDS:
        conn.execute(
            "INSERT INTO people (id, name_zh, bio) VALUES (?,?,?)",
            (pid, pid[-3:] + '禪師', pid + '者，測試人物傳記文字也，生平不詳。'))
    conn.commit()
    conn.close()


class TestT50AutoTranslatePerson(unittest.TestCase):

    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix='_t50auto_fixture.db')
        os.close(fd)
        os.remove(self.db_path)
        _build_fixture_db(self.db_path)

        import app as app_module
        import t167_gateway as t167_module
        self.app_module = app_module
        self.t167_module = t167_module

        self._orig_db_path = app_module.DB_PATH
        self._orig_verify = app_module.verify_session
        self._orig_extra = app_module._T148_DILA_EXTRA
        self._orig_extra_loaded = app_module._T148_EXTRA_LOADED
        self._orig_codex_provider = dict(t167_module.PROVIDERS['codex'])
        self._orig_quota_sleep = app_module._T50AUTO_QUOTA_SLEEP_SECONDS
        self._orig_poll = app_module._T50AUTO_POLL_SECONDS
        self._orig_t167_db_path = t167_module.DB_PATH

        app_module.DB_PATH = self.db_path
        # t167_gateway.load_active_rules() mở CONNECTION RIÊNG theo t167_gateway.DB_PATH
        # (độc lập với app.DB_PATH / conn truyền vào) — phải trỏ cả biến này về fixture,
        # nếu không sẽ đọc nhầm data/lineage.db thật (lỗi 'no such table: translation_rules'
        # khi chạy trong worktree chưa có DB thật).
        t167_module.DB_PATH = self.db_path
        # Test isolation: verify_session thật gọi HTTP ra server auth cục bộ
        # (127.0.0.1:5001) — không chạy trong unit test.
        app_module.verify_session = lambda token: token == FIXTURE_TOKEN
        # extra rỗng cho mọi id -> _t148_dila_source_fields chỉ còn bio_concise
        # (từ people.bio) là trường có Hán văn thật -> missing_fields chỉ xét
        # 'bio_concise_vi' trong JSON AI trả về (đơn giản hoá fixture provider).
        app_module._T148_DILA_EXTRA = {}
        app_module._T148_EXTRA_LOADED = True
        app_module.app.config['TESTING'] = True
        self.client = app_module.app.test_client()

        app_module._T50AUTO_STATE.update({
            'phase': 'idle', 'current_id': None, 'pass_count': 0, 'fail_count': 0,
            'cursor_id': '', 'started_at': None, 'last_update_at': None,
            'retry_at': None, 'stop_requested': False, 'last_log': [],
            'thread_alive': False,
            # Thêm 2026-11-14 (quota guard) — reset để test không ăn trạng thái
            # còn sót của test trước (module-level dict dùng chung cả file).
            'consecutive_fail_count': 0, 'calls_in_window': 0,
            'window_started_at': None, '_window_started_epoch': None,
            'manual_inflight': 0,
        })
        app_module._T50AUTO_THREAD = None
        app_module._T50AUTO_STOP_EVENT = None

    def tearDown(self):
        ev = self.app_module._T50AUTO_STOP_EVENT
        if ev:
            ev.set()
        th = self.app_module._T50AUTO_THREAD
        if th and th.is_alive():
            th.join(timeout=3)
        self.app_module.DB_PATH = self._orig_db_path
        self.app_module.verify_session = self._orig_verify
        self.app_module._T148_DILA_EXTRA = self._orig_extra
        self.app_module._T148_EXTRA_LOADED = self._orig_extra_loaded
        self.t167_module.PROVIDERS['codex'] = self._orig_codex_provider
        self.t167_module.DB_PATH = self._orig_t167_db_path
        self.app_module._T50AUTO_QUOTA_SLEEP_SECONDS = self._orig_quota_sleep
        self.app_module._T50AUTO_POLL_SECONDS = self._orig_poll
        try:
            os.remove(self.db_path)
        except OSError:
            pass

    # ── helpers ──────────────────────────────────────────────────────────
    def _auth(self):
        return {'X-Session-Token': FIXTURE_TOKEN}

    def _conn(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        return c

    def _status(self):
        return self.app_module._t50_auto_snapshot()

    def _wait_until(self, cond, timeout=5, interval=0.05):
        start = time.time()
        while time.time() - start < timeout:
            if cond():
                return
            time.sleep(interval)
        self.fail('Timeout chờ điều kiện trong %.1fs' % timeout)

    def _set_fake_codex(self, call_fn):
        self.t167_module.PROVIDERS['codex'] = {'call': call_fn, 'model_id': lambda: 'fake-codex'}

    # ── Case 1: PASS ─────────────────────────────────────────────────────
    def test_pass_writes_cache_and_completes(self):
        self._set_fake_codex(lambda prompt, timeout, key=None:
                              ('{"bio_concise_vi": "Bản dịch mẫu."}', None))

        ok, err = self.app_module._t50_auto_start_worker()
        self.assertTrue(ok, err)
        self._wait_until(lambda: self._status()['phase'] == 'completed', timeout=5)

        st = self._status()
        self.assertEqual(st['pass_count'], 3)
        self.assertEqual(st['fail_count'], 0)

        conn = self._conn()
        rows = conn.execute(
            "SELECT entity_id, status FROM translation_cache "
            "WHERE source_type='dila_card' ORDER BY entity_id").fetchall()
        wl = conn.execute("SELECT COUNT(*) n FROM t50_auto_translate_waitlist").fetchone()['n']
        conn.close()
        self.assertEqual([r['entity_id'] for r in rows], PEOPLE_IDS)
        self.assertTrue(all(r['status'] == 'auto' for r in rows))
        self.assertEqual(wl, 0, 'PASS không được tạo waitlist entry')

    # ── Case 2: FAIL -> waitlist, KHÔNG ghi cache ────────────────────────
    # CẬP NHẬT 2026-11-14: thêm guard "N=3 lỗi FAIL liên tiếp -> dừng worker"
    # (_T50AUTO_MAX_CONSECUTIVE_FAIL). Fixture này có đúng len(PEOPLE_IDS)==3 ID và
    # provider giả fail 100% -> cả 3 ID fail liên tiếp ngay ở giai đoạn "fresh" nên
    # worker DỪNG tại đó (phase='stopped'), KHÔNG còn chạy tới lượt thử lại waitlist
    # nữa như hành vi cũ (assertion cũ 'attempts==2'/'fail_count==2*3' đã lỗi thời,
    # xem docs/sessions/2026-11-14/… report cho chi tiết thay đổi hành vi này).
    def test_fail_goes_to_waitlist_not_cache(self):
        self._set_fake_codex(lambda prompt, timeout, key=None: ('không phải JSON', None))

        ok, err = self.app_module._t50_auto_start_worker()
        self.assertTrue(ok, err)
        self._wait_until(lambda: self._status()['phase'] == 'stopped', timeout=5)

        st = self._status()
        self.assertEqual(st['pass_count'], 0)
        # Guard dừng NGAY khi đạt N=3 lỗi liên tiếp -> mỗi ID chỉ bị thử 1 lần
        # (chưa kịp sang giai đoạn thử lại waitlist) -> fail_count == len(PEOPLE_IDS).
        self.assertEqual(st['fail_count'], len(PEOPLE_IDS))
        self.assertEqual(st['consecutive_fail_count'],
                          self.app_module._T50AUTO_MAX_CONSECUTIVE_FAIL)
        self.assertTrue(
            any('Dừng' in line and 'lỗi liên tiếp' in line for line in st['last_log']),
            'Phải có log lý do dừng rõ ràng')

        conn = self._conn()
        cache_n = conn.execute("SELECT COUNT(*) n FROM translation_cache").fetchone()['n']
        wl_rows = conn.execute(
            "SELECT person_id, status, reason, attempts FROM t50_auto_translate_waitlist "
            "ORDER BY person_id").fetchall()
        conn.close()
        self.assertEqual(cache_n, 0, 'FAIL không được ghi translation_cache')
        self.assertEqual([r['person_id'] for r in wl_rows], PEOPLE_IDS)
        self.assertTrue(all(r['status'] == 'pending' for r in wl_rows))
        self.assertTrue(all(r['reason'] for r in wl_rows))
        self.assertTrue(all(r['attempts'] == 1 for r in wl_rows),
                         'Guard dừng trước khi có lượt thử lại waitlist -> mỗi ID 1 lần')

    # ── Guard N=3 lỗi liên tiếp: PASS xen giữa phải reset bộ đếm, KHÔNG dừng ──
    def test_consecutive_fail_reset_on_pass_does_not_stop(self):
        seq = {'n': 0}
        FAIL_TEXT = 'không phải JSON'
        PASS_TEXT = '{"bio_concise_vi": "Bản dịch mẫu."}'

        def fake_call(prompt, timeout, key=None):
            seq['n'] += 1
            n = seq['n']
            # Thứ tự thật tế: 1=A000001(fresh,fail) 2=A000002(fresh,fail)
            # 3=A000003(fresh,PASS -> reset bộ đếm) 4=A000001(waitlist retry,fail)
            # 5=A000002(waitlist retry,fail) -> tối đa 2 lỗi liên tiếp mỗi nhịp,
            # không bao giờ chạm N=3 -> KHÔNG được dừng sớm.
            if n in (1, 2, 4, 5):
                return (FAIL_TEXT, None)
            return (PASS_TEXT, None)

        self._set_fake_codex(fake_call)
        ok, err = self.app_module._t50_auto_start_worker()
        self.assertTrue(ok, err)
        self._wait_until(lambda: self._status()['phase'] == 'completed', timeout=5)

        st = self._status()
        self.assertEqual(st['phase'], 'completed',
                          'Reset-on-PASS phải tránh dừng sớm dù có lỗi rải rác')
        self.assertEqual(st['pass_count'], 1)
        self.assertEqual(st['fail_count'], 4)
        self.assertLess(st['consecutive_fail_count'],
                         self.app_module._T50AUTO_MAX_CONSECUTIVE_FAIL)
        self.assertEqual(st['calls_in_window'], 5,
                          'calls_in_window phải đếm cả PASS lẫn FAIL, mỗi lượt gọi 1 lần')

    # ── Case 3: quota -> "ngủ" (giả lập thời gian) rồi tự tiếp tục ───────
    def test_quota_waits_then_resumes_same_id(self):
        # Rút ngắn thời gian chờ quota để test không cần chờ 5 giờ thật.
        self.app_module._T50AUTO_QUOTA_SLEEP_SECONDS = 0.5
        self.app_module._T50AUTO_POLL_SECONDS = 0.1
        calls = {'n': 0}

        def fake_call(prompt, timeout, key=None):
            calls['n'] += 1
            if calls['n'] == 1:
                return (None, 'rate_limit_exceeded: quota het han muc, thu lai sau')
            return ('{"bio_concise_vi": "Bản dịch mẫu."}', None)
        self._set_fake_codex(fake_call)

        ok, err = self.app_module._t50_auto_start_worker()
        self.assertTrue(ok, err)

        self._wait_until(lambda: self._status()['phase'] == 'waiting_quota', timeout=3)
        st = self._status()
        self.assertEqual(st['current_id'], 'A000001')
        self.assertIsNotNone(st['retry_at'])

        self._wait_until(lambda: self._status()['phase'] == 'completed', timeout=5)
        st = self._status()
        self.assertEqual(st['pass_count'], 3)
        self.assertEqual(st['fail_count'], 0)

        conn = self._conn()
        wl = conn.execute("SELECT COUNT(*) n FROM t50_auto_translate_waitlist").fetchone()['n']
        cache_n = conn.execute("SELECT COUNT(*) n FROM translation_cache").fetchone()['n']
        conn.close()
        self.assertEqual(wl, 0, 'Quota không được tính là fail / không vào waitlist')
        self.assertEqual(cache_n, 3)

    # ── Chỉ 1 worker cùng lúc ────────────────────────────────────────────
    def test_cannot_start_second_worker_while_running(self):
        self._set_fake_codex(lambda prompt, timeout, key=None: (
            time.sleep(0.3),
            ('{"bio_concise_vi": "x"}', None))[1])
        ok1, err1 = self.app_module._t50_auto_start_worker()
        self.assertTrue(ok1, err1)
        ok2, err2 = self.app_module._t50_auto_start_worker()
        self.assertFalse(ok2)
        self.assertIn('đang chạy', err2)

    # ── Dừng giữa chừng ──────────────────────────────────────────────────
    def test_stop_mid_run_stops_after_current_id(self):
        self._set_fake_codex(lambda prompt, timeout, key=None: (
            time.sleep(0.25),
            ('{"bio_concise_vi": "x"}', None))[1])
        ok, err = self.app_module._t50_auto_start_worker()
        self.assertTrue(ok, err)
        self._wait_until(lambda: self._status()['phase'] == 'running', timeout=2)

        ok, err = self.app_module._t50_auto_stop_worker()
        self.assertTrue(ok, err)
        self._wait_until(lambda: self._status()['phase'] == 'stopped', timeout=4)
        st = self._status()
        self.assertLessEqual(st['pass_count'], 2, 'Phải dừng trước khi dịch hết cả 3 ID')

    # ── pick_next_id: fresh tăng dần trước, waitlist sau ─────────────────
    def test_pick_next_id_prefers_fresh_ascending_then_waitlist(self):
        conn = self._conn()
        self.app_module._t50_auto_ensure_schema(conn)
        pid, src = self.app_module._t50_auto_pick_next_id(conn, '')
        self.assertEqual((pid, src), ('A000001', 'fresh'))

        conn.execute(
            "INSERT INTO translation_cache "
            "(source_hash, source_type, entity_id, source_text, translated_text, "
            " model_id, rules_version, status) "
            "VALUES ('h1','dila_card','A000001','s','t','m','r1','auto')")
        conn.commit()
        pid, src = self.app_module._t50_auto_pick_next_id(conn, '')
        self.assertEqual((pid, src), ('A000002', 'fresh'),
                          'A000001 đã có cache dila_card -> phải bỏ qua')

        pid, src = self.app_module._t50_auto_pick_next_id(conn, 'A000002')
        self.assertEqual((pid, src), ('A000003', 'fresh'))

        self.app_module._t50_auto_upsert_waitlist(conn, 'A000002', 'missing_fields', 'thiếu x')
        pid, src = self.app_module._t50_auto_pick_next_id(conn, 'A000003')
        self.assertEqual((pid, src), ('A000002', 'waitlist'),
                          'Hết fresh (id > cursor) -> phải rơi về waitlist')

        conn.execute("DELETE FROM t50_auto_translate_waitlist")
        conn.commit()
        pid, src = self.app_module._t50_auto_pick_next_id(conn, 'A000003')
        self.assertIsNone(pid)
        self.assertIsNone(src)
        conn.close()

    # ── Route auth ───────────────────────────────────────────────────────
    def test_routes_require_session_token(self):
        r = self.client.get('/daoanh/api/admin/person_auto_translate/status')
        self.assertEqual(r.status_code, 403)
        r = self.client.get('/daoanh/api/admin/person_auto_translate/waitlist')
        self.assertEqual(r.status_code, 403)
        r = self.client.post('/daoanh/api/admin/person_auto_translate', json={'action': 'start'})
        self.assertEqual(r.status_code, 403)

    # ── Route end-to-end: start -> completed -> status/waitlist phản ánh đúng ──
    def test_route_start_then_status_reports_counts(self):
        self._set_fake_codex(lambda prompt, timeout, key=None:
                              ('{"bio_concise_vi": "ok"}', None))
        r = self.client.post('/daoanh/api/admin/person_auto_translate',
                              json={'action': 'start'}, headers=self._auth())
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()['ok'])

        self._wait_until(lambda: self._status()['phase'] == 'completed', timeout=5)

        r = self.client.get('/daoanh/api/admin/person_auto_translate/status', headers=self._auth())
        d = r.get_json()
        self.assertTrue(d['ok'])
        self.assertEqual(d['phase'], 'completed')
        self.assertEqual(d['pass_count'], 3)
        self.assertEqual(d['waitlist_pending'], 0)
        self.assertEqual(d['remaining_fresh'], 0)
        # Thêm 2026-11-14: /status phải trả 2 khoá mới.
        self.assertEqual(d['calls_in_window'], 3)
        self.assertIsNotNone(d['window_started_at'])

        r2 = self.client.get('/daoanh/api/admin/person_auto_translate/waitlist?status=all',
                              headers=self._auth())
        d2 = r2.get_json()
        self.assertTrue(d2['ok'])
        self.assertEqual(d2['count'], 0)

    # ── Thêm 2026-11-14 (1/3): mở rộng từ khoá nhận diện quota ───────────────
    # Test THUẦN HÀM (_t50_auto_is_quota_error), không gọi Codex thật, không chạy
    # worker — đúng yêu cầu "chỉ kiểm bằng test giả lập, KHÔNG gọi Codex thật".
    # ── 2026-11-15 (bước 1): stderr của codex exec được giữ lại và nhận diện quota ──
    def test_codex_quota_stderr_is_detected(self):
        import types
        fake = types.SimpleNamespace(
            returncode=1, stdout=b'',
            stderr=b'ERROR: You have hit your usage limit. Try again later.')
        orig = self.t167_module.subprocess.run
        self.t167_module.subprocess.run = lambda *a, **k: fake
        try:
            text, err = self.t167_module._call_codex('prompt', 5)
        finally:
            self.t167_module.subprocess.run = orig
        self.assertIsNone(text)
        self.assertIn('usage limit', err)
        self.assertTrue(self.app_module._t50_auto_is_quota_error(err))

    # ── 2026-11-15 (bước 2): định danh 'failed' không được ghi cache, đi vào waitlist ──
    def test_identity_failed_not_written_to_cache(self):
        self._set_fake_codex(lambda prompt, timeout, key=None:
                              ('{"bio_concise_vi": "Bản dịch mẫu."}', None))
        orig = self.app_module._t166_post_check_translation

        def failed_check(conn, src, out, policy=None):
            return {'ok': False, 'output': '', 'error_code': 'REVIEW_REQUIRED',
                    'identity_status': 'failed',
                    'identity_issues': [{'code': 'CANONICAL_INVENTION'}],
                    'identity_lock_hash': 'x'}
        self.app_module._t166_post_check_translation = failed_check
        try:
            ok, err = self.app_module._t50_auto_start_worker()
            self.assertTrue(ok, err)
            self._wait_until(lambda: self._status()['phase'] == 'stopped', timeout=5)
        finally:
            self.app_module._t166_post_check_translation = orig

        st = self._status()
        self.assertEqual(st['pass_count'], 0)
        conn = self._conn()
        n_cache = conn.execute(
            "SELECT COUNT(*) n FROM translation_cache WHERE source_type='dila_card'").fetchone()['n']
        reasons = [r['reason'] for r in conn.execute(
            "SELECT reason FROM t50_auto_translate_waitlist").fetchall()]
        conn.close()
        self.assertEqual(n_cache, 0, 'Định danh failed không được ghi translation_cache')
        self.assertTrue(reasons and all(r == 'identity_failed' for r in reasons))

    # 2026-11-15: báo Admin khi 1 lượt dịch tự động xong (không báo khi Admin tự Dừng).
    def test_worker_completion_notifies_once(self):
        calls = []
        orig = self.app_module._notify_translate_done
        self.app_module._notify_translate_done = lambda title, msg: calls.append(title)
        self._set_fake_codex(lambda prompt, timeout, key=None:
                              ('{"bio_concise_vi": "Bản dịch mẫu."}', None))
        try:
            ok, err = self.app_module._t50_auto_start_worker()
            self.assertTrue(ok, err)
            self._wait_until(lambda: self._status()['phase'] == 'completed', timeout=5)
            self._wait_until(lambda: not self._status()['thread_alive'], timeout=5)
        finally:
            self.app_module._notify_translate_done = orig
        self.assertEqual(len(calls), 1)
        self.assertIn('xong 1 lượt', calls[0])

    def test_notify_endpoint_requires_session(self):
        r = self.client.post('/daoanh/api/admin/notify-translate-done', json={'title': 't'})
        self.assertEqual(r.status_code, 403)

    def test_stats_exposes_last_dila_card_at(self):
        # 2026-11-15: ô "Lần chạy gần nhất" trên UI lấy từ đây.
        conn = self._conn()
        # fixture people tối giản — thêm các cột endpoint stats cần (DB thật đã có sẵn).
        for col in ('sect', 'dynasty', 'bio', 'bio_vi'):
            try:
                conn.execute('ALTER TABLE people ADD COLUMN %s TEXT' % col)
            except sqlite3.OperationalError:
                pass  # đã tồn tại
        conn.execute(
            "INSERT INTO translation_cache (source_hash, source_type, entity_id, source_text, "
            "translated_text, model_id, rules_version, status, updated_at) "
            "VALUES ('hlast','dila_card','A000001','s','t','m','r1','auto','2026-11-15T10:00:00')")
        conn.commit()
        conn.close()
        r = self.client.get('/daoanh/api/dila/persons/stats', headers=self._auth())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()['last_dila_card_at'], '2026-11-15T10:00:00')

    # ── 2026-11-15 (bước 3): tốp 20 thủ công dùng chung quy tắc quota với worker ──
    def _manual_post(self, pid='A000001'):
        return self.client.post('/daoanh/api/person/%s/dila_translate' % pid,
                                headers=self._auth())

    def test_manual_quota_returns_429_quota_exceeded(self):
        self._set_fake_codex(lambda prompt, timeout, key=None: (None, 'Error: usage limit reached'))
        r = self._manual_post()
        j = r.get_json()
        self.assertEqual(r.status_code, 429)
        self.assertEqual(j['error_type'], 'quota_exceeded')
        self.assertFalse(j['ok'])
        # inflight phải về 0 sau lượt gọi (finally), không kẹt khoá
        self.assertEqual(self._status()['manual_inflight'], 0)

    def test_manual_identity_failed_422_not_written(self):
        self._set_fake_codex(lambda prompt, timeout, key=None:
                              ('{"bio_concise_vi": "Bản dịch mẫu."}', None))
        orig = self.app_module._t166_post_check_translation

        def failed_check(conn, src, out, policy=None):
            return {'ok': False, 'output': '', 'error_code': 'REVIEW_REQUIRED',
                    'identity_status': 'failed',
                    'identity_issues': [{'code': 'CANONICAL_INVENTION'}],
                    'identity_lock_hash': 'x'}
        self.app_module._t166_post_check_translation = failed_check
        try:
            r = self._manual_post()
        finally:
            self.app_module._t166_post_check_translation = orig
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.get_json()['error_type'], 'identity_failed')
        conn = self._conn()
        n = conn.execute(
            "SELECT COUNT(*) n FROM translation_cache WHERE source_type='dila_card' "
            "AND entity_id='A000001'").fetchone()['n']
        conn.close()
        self.assertEqual(n, 0, 'Định danh failed không được ghi translation_cache (tốp 20)')

    def test_manual_refused_while_auto_worker_running(self):
        called = []
        self._set_fake_codex(lambda prompt, timeout, key=None: called.append(1) or ('{}', None))
        self.app_module._T50AUTO_STATE['phase'] = 'running'
        try:
            r = self._manual_post()
        finally:
            self.app_module._T50AUTO_STATE['phase'] = 'idle'
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.get_json()['error_type'], 'auto_running')
        self.assertEqual(called, [], 'Không được gọi Codex khi worker tự động đang chạy')

    def test_auto_start_refused_while_manual_inflight(self):
        self.app_module._T50AUTO_STATE['manual_inflight'] = 1
        try:
            ok, err = self.app_module._t50_auto_start_worker()
        finally:
            self.app_module._T50AUTO_STATE['manual_inflight'] = 0
        self.assertFalse(ok)
        self.assertIn('thủ công', err)

    def test_quota_keyword_expansion_heuristic(self):
        f = self.app_module._t50_auto_is_quota_error
        # Nhóm cũ (2026-11-13), phải vẫn nhận đúng.
        self.assertTrue(f('Error: quota exceeded'))
        self.assertTrue(f('HTTP 429 Too Many Requests'))
        self.assertTrue(f('rate_limit_exceeded: thu lai sau'))
        # Mở rộng 2026-11-14 — ĐOÁN MẪU, CHƯA xác nhận chuỗi lỗi thật của Codex CLI.
        self.assertTrue(f('Usage limit exceeded for this session'))
        self.assertTrue(f('You have reached your limit. Limit reached.'))
        self.assertTrue(f('You have hit your limit, please try again later.'))
        # 'try again later' một mình (không kèm limit/quota) KHÔNG được coi là
        # quota — cụm này quá chung, lỗi mạng/timeout tạm thời cũng dùng.
        self.assertFalse(f('Connection reset, please try again later'))
        self.assertFalse(f('timeout, try again later'))
        self.assertFalse(f(''))
        self.assertFalse(f(None))

    # ── Thêm 2026-11-14 (3/3): đếm calls_in_window + reset theo cửa sổ 5h ───
    # Gọi trực tiếp _t50_auto_record_call() (hàm nội bộ) — không cần chạy worker
    # thật / không gọi Codex thật.
    def test_calls_in_window_counts_and_resets_on_new_window(self):
        rec = self.app_module._t50_auto_record_call
        rec()
        st = self._status()
        self.assertEqual(st['calls_in_window'], 1)
        self.assertIsNotNone(st['window_started_at'])

        rec()
        rec()
        st = self._status()
        self.assertEqual(st['calls_in_window'], 3, 'Cùng cửa sổ phải cộng dồn')
        old_started_at = st['window_started_at']

        # Giả lập đã qua cửa sổ 5h bằng cách lùi mốc epoch nội bộ về quá khứ —
        # KHÔNG sleep thật (_T50AUTO_CALL_WINDOW_SECONDS mặc định 5*3600s).
        with self.app_module._T50AUTO_LOCK:
            self.app_module._T50AUTO_STATE['_window_started_epoch'] -= (
                self.app_module._T50AUTO_CALL_WINDOW_SECONDS + 10)
        rec()
        st2 = self._status()
        self.assertEqual(st2['calls_in_window'], 1,
                          'Qua cửa sổ 5h phải reset về 1, không cộng dồn tiếp')
        self.assertNotEqual(st2['window_started_at'], old_started_at)


if __name__ == '__main__':
    unittest.main()

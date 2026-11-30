"""T167 bước 2 — test đơn vị cho cổng dịch chung (scripts/t167_gateway.py).

Không gọi nhà cung cấp thật: dùng provider giả. Không ghi vào DB thật:
dùng DB tạm trong thư mục temp.
Chạy: python -X utf8 -m unittest tests.test_t167_gateway -v   (từ thư mục daoanh)
"""
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAOANH = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(DAOANH, 'scripts'))

import t167_gateway as g  # noqa: E402


def _make_rules(n=139):
    """Tạo n rule giả giống cấu trúc thật (rule_code, rule_type, description, rule_text)."""
    return [{'rule_code': f'R{i:03d}', 'rule_type': 'terminology',
             'description': f'mô tả {i}', 'rule_text': f'Quy tắc số {i}: dùng dạng Hán-Việt {i}.'}
            for i in range(n)]


def _make_db(path, rules):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE translation_rules (rule_code TEXT, rule_type TEXT, description TEXT, "
                 "rule_text TEXT, status TEXT, priority INTEGER)")
    for i, r in enumerate(rules):
        conn.execute("INSERT INTO translation_rules VALUES (?,?,?,?,?,?)",
                     (r['rule_code'], r['rule_type'], r['description'], r['rule_text'], 'active', i))
    conn.execute("INSERT INTO translation_rules VALUES ('OFF','x','x','rule tắt','inactive',999)")
    conn.commit()
    conn.close()


class RulesTest(unittest.TestCase):
    def test_load_active_rules_chi_lay_rule_active(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 't.db')
            _make_db(p, _make_rules(139))
            rules = g.load_active_rules(p)
            self.assertEqual(len(rules), 139)
            self.assertNotIn('OFF', [r['rule_code'] for r in rules])

    def test_prompt_chua_du_tat_ca_rule(self):
        rules = _make_rules(139)
        prompt = g.build_prompt('person', '道安本姓衛。', rules)
        for r in rules:
            self.assertIn(f"[{r['rule_code']}]", prompt)
        self.assertIn('道安本姓衛。', prompt)

    def test_rule_rong_dung_mo_ta_thay_the(self):
        rules = [{'rule_code': 'NO_PINYIN', 'rule_type': 'forbidden',
                  'description': 'Không dùng pinyin', 'rule_text': '_keep_'}]
        block = g.rules_block(rules)
        self.assertIn('Không dùng pinyin', block)
        self.assertNotIn('_keep_', block)

    def test_rules_version_on_dinh_va_doi_khi_sua_rule(self):
        rules = _make_rules(10)
        v1 = g.rules_version(rules)
        self.assertEqual(v1, g.rules_version(_make_rules(10)))
        rules[3] = dict(rules[3], rule_text='nội dung đã sửa')
        self.assertNotEqual(v1, g.rules_version(rules))

    def test_rules_version_doi_khi_them_rule(self):
        self.assertNotEqual(g.rules_version(_make_rules(10)), g.rules_version(_make_rules(11)))


class ValidateTest(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(g.validate('道安本姓衛。', 'Đạo An vốn họ Vệ.')['status'], 'PASS')

    def test_fail_con_chu_han(self):
        self.assertEqual(g.validate('道安。', 'Đạo An 道.')['status'], 'FAIL')

    def test_fail_pinyin(self):
        self.assertEqual(g.validate('道安。', 'Dào Ān vốn họ Vệ.')['status'], 'FAIL')

    def test_fail_ngoac_vuong(self):
        self.assertEqual(g.validate('道安。', 'Đạo An [chú thích].')['status'], 'FAIL')

    def test_fail_rong(self):
        self.assertEqual(g.validate('道安。', '')['status'], 'FAIL')

    def test_review_dau_luoc_cuoi(self):
        self.assertEqual(g.validate('孩讀書。', 'Thuở bé...')['status'], 'REVIEW')

    def test_tieu_de_ngan_khong_bi_giu_vi_thieu_dau_cau(self):
        # Đúng 5 passage đã thử: tiêu đề 5–8 chữ Hán, bản dịch không có dấu kết câu.
        self.assertEqual(g.validate('西京咸空禪師', 'Thiền Sư Hàm Không ở Tây Kinh')['status'], 'PASS')
        self.assertEqual(g.validate('廣州吳頭陀', 'Đầu Đà họ Ngô ở Quảng Châu')['status'], 'PASS')

    def test_tieu_de_ngan_van_bi_loi_neu_con_chu_han(self):
        self.assertEqual(g.validate('西京咸空禪師', 'Thiền Sư Hàm Không 西京')['status'], 'FAIL')

    def test_nguyen_van_ngan_co_dau_cau_van_la_cau(self):
        # Ngắn nhưng có dấu câu bên trong -> là câu văn, phải có dấu kết câu.
        self.assertEqual(g.validate('道安本姓衛。諸偽秦書', 'Đạo An vốn họ Vệ, các sách')['status'], 'REVIEW')

    def test_cau_dai_van_can_dau_ket_cau(self):
        self.assertEqual(g.validate('道安本姓衛。諸偽秦書並云。常山扶柳人也。', 'Đạo An vốn họ Vệ, các sách đều chép ngài là người Phù Liễu')['status'], 'REVIEW')

    def test_review_khong_ket_thuc_cau(self):
        self.assertEqual(g.validate('道安本姓衛。諸偽秦書', 'Đạo An vốn họ Vệ, các sách')['status'], 'REVIEW')


class PlanUnitsTest(unittest.TestCase):
    def test_van_ban_ngan_mot_cua_so(self):
        rows = [('Sách/1.xml#1', 1, '道安本姓衛。'), ('Sách/1.xml#2', 2, '諸偽秦書。')]
        units = g.plan_units(rows, max_chars=1500)
        self.assertEqual(len(units), 1)
        self.assertEqual(len(units[0]['windows']), 1)
        self.assertEqual(units[0]['windows'][0]['chunk_range'], '#1-#2')

    def test_van_ban_dai_nhieu_cua_so_co_ngu_canh(self):
        # Mỗi đoạn một bộ chữ riêng để đuôi cửa sổ trước không lẫn vào nguyên văn cửa sổ sau.
        rows = [(f'Sách/1.xml#{k}', k, ''.join(chr(0x4E00 + k * 100 + j) for j in range(100)))
                for k in range(1, 6)]  # 500 ký tự
        units = g.plan_units(rows, max_chars=250)
        wins = units[0]['windows']
        self.assertGreater(len(wins), 1)
        self.assertEqual(wins[0]['context_tail'], '')
        self.assertTrue(wins[1]['context_tail'])
        # Ngữ cảnh không được nằm trong nguyên văn của cửa sổ (không dịch lại)
        self.assertNotIn(wins[1]['context_tail'], wins[1]['source_text'])
        # Mọi đoạn được phủ đúng một lần
        keys = [k for w in wins for k in w['chunk_keys']]
        self.assertEqual(sorted(keys), sorted(r[0] for r in rows))

    def test_tach_unit_theo_van_ban(self):
        rows = [('A.xml#1', 1, '甲。'), ('B.xml#1', 2, '乙。')]
        self.assertEqual({u['unit_id'] for u in g.plan_units(rows)}, {'A.xml', 'B.xml'})


class TranslateUnitTest(unittest.TestCase):
    def setUp(self):
        self._saved = dict(g.PROVIDERS)

    def tearDown(self):
        g.PROVIDERS.clear()
        g.PROVIDERS.update(self._saved)

    def _fake(self, text, err=None):
        calls = []

        def call(prompt, timeout, key=None):
            calls.append(prompt)
            return (text, err)
        return call, calls

    def test_pass_duoc_phep_ghi_va_co_provenance(self):
        call, calls = self._fake('Đạo An vốn họ Vệ.')
        g.PROVIDERS['fake'] = {'call': call, 'model_id': lambda: 'fake-model-1'}
        res = g.translate_unit('person', '道安本姓衛。', 'ref1', 'fake',
                               rules=_make_rules(139), unit_id='U', chunk_range='#1')
        self.assertTrue(res['ok'])
        self.assertTrue(res['write_allowed'])
        p = res['provenance']
        self.assertEqual((p['provider'], p['model_id'], p['rules_count']), ('fake', 'fake-model-1', 139))
        self.assertEqual(p['gateway_version'], g.GATEWAY_VERSION)
        self.assertEqual(p['unit_id'], 'U')
        self.assertEqual(p['chunk_range'], '#1')
        self.assertIn('[R138]', calls[0])

    def test_fail_khong_duoc_ghi(self):
        call, _ = self._fake('Đạo An 道.')
        g.PROVIDERS['fake'] = {'call': call, 'model_id': lambda: 'fake-model-1'}
        res = g.translate_unit('person', '道安。', 'ref1', 'fake', rules=_make_rules(3))
        self.assertTrue(res['ok'])
        self.assertEqual(res['validation']['status'], 'FAIL')
        self.assertFalse(res['write_allowed'])

    def test_review_khong_duoc_ghi(self):
        call, _ = self._fake('Thuở bé...')
        g.PROVIDERS['fake'] = {'call': call, 'model_id': lambda: 'fake-model-1'}
        res = g.translate_unit('passage', '孩讀書。', 'ref1', 'fake', rules=_make_rules(3))
        self.assertEqual(res['validation']['status'], 'REVIEW')
        self.assertFalse(res['write_allowed'])

    def test_loi_nha_cung_cap(self):
        call, _ = self._fake(None, err='timeout')
        g.PROVIDERS['fake'] = {'call': call, 'model_id': lambda: 'fake-model-1'}
        res = g.translate_unit('person', '道安。', 'ref1', 'fake', rules=_make_rules(3))
        self.assertFalse(res['ok'])
        self.assertEqual(res['error'], 'timeout')
        self.assertFalse(res['write_allowed'])
        self.assertIsNone(res['validation'])

    def test_provider_la_khong_duoc_ho_tro(self):
        with self.assertRaises(ValueError):
            g.translate_unit('person', '道安。', 'ref1', 'khong_co', rules=_make_rules(3))

    def test_ngu_canh_nam_trong_prompt_nhung_khong_nam_trong_nguyen_van(self):
        call, calls = self._fake('Tiếp theo ngài đi.')
        g.PROVIDERS['fake'] = {'call': call, 'model_id': lambda: 'fake-model-1'}
        g.translate_unit('passage', '其後往見。', 'ref1', 'fake', rules=_make_rules(3),
                         context_tail='前文已述。')
        self.assertIn('前文已述。', calls[0])
        self.assertIn('CHỈ để hiểu', calls[0])


class TranslatePromptTest(unittest.TestCase):
    def setUp(self):
        self._saved = dict(g.PROVIDERS)

    def tearDown(self):
        g.PROVIDERS.clear()
        g.PROVIDERS.update(self._saved)

    def test_json_hop_le_duoc_ghi(self):
        g.PROVIDERS['fake'] = {'call': lambda p, t, k=None: ('{"name_vi": "Đạo An"}', None),
                               'model_id': lambda: 'fake-m'}
        res = g.translate_prompt('person', 'prompt', 'A000005', 'fake', rules=_make_rules(3))
        self.assertTrue(res['write_allowed'])
        self.assertEqual(res['provenance']['kind'], 'person')

    def test_json_hong_khong_duoc_ghi(self):
        g.PROVIDERS['fake'] = {'call': lambda p, t, k=None: ('không phải json', None),
                               'model_id': lambda: 'fake-m'}
        res = g.translate_prompt('person', 'prompt', 'A000005', 'fake', rules=_make_rules(3))
        self.assertTrue(res['ok'])
        self.assertFalse(res['write_allowed'])
        self.assertEqual(res['validation']['status'], 'FAIL')

    def test_json_co_fence_markdown_van_pass(self):
        self.assertEqual(g.validate_json_card('```json\n{"a": 1}\n```')['status'], 'PASS')

    def test_loi_nha_cung_cap_khong_ghi(self):
        g.PROVIDERS['fake'] = {'call': lambda p, t, k=None: (None, 'timeout'),
                               'model_id': lambda: 'fake-m'}
        res = g.translate_prompt('person', 'prompt', 'A000005', 'fake', rules=_make_rules(3))
        self.assertFalse(res['ok'])
        self.assertFalse(res['write_allowed'])


class NoProviderNoDbWriteTest(unittest.TestCase):
    def test_translate_unit_khong_ghi_db(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 't.db')
            _make_db(p, _make_rules(3))
            before = os.path.getmtime(p), os.path.getsize(p)
            saved = dict(g.PROVIDERS)
            try:
                g.PROVIDERS['fake'] = {'call': lambda pr, t, k=None: ('Đạo An vốn họ Vệ.', None),
                                       'model_id': lambda: 'fake-model-1'}
                g.translate_unit('person', '道安本姓衛。', 'ref1', 'fake',
                                 rules=g.load_active_rules(p))
            finally:
                g.PROVIDERS.clear()
                g.PROVIDERS.update(saved)
            self.assertEqual(before, (os.path.getmtime(p), os.path.getsize(p)))


if __name__ == '__main__':
    unittest.main()

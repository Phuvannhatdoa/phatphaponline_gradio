"""Test THUẦN cho khối TÊN ĐÃ DUYỆT trong prompt (P-A1/P-A2). Không DB, không LLM."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dila_name_prompt import candidate_hanzi, render_approved_block  # noqa: E402


class CandidateHanzi(unittest.TestCase):
    def test_only_names_present_in_source(self):
        src = '信州博山能仁禪寺，師生於建州'
        self.assertEqual(candidate_hanzi(src, ['博山', '建州', '金陵']), ['博山', '建州'])

    def test_single_char_ignored(self):
        self.assertEqual(candidate_hanzi('洪武年間', ['洪']), [])

    def test_dedup_and_empty_inputs(self):
        self.assertEqual(candidate_hanzi('博山博山', ['博山', '博山', '']), ['博山'])
        self.assertEqual(candidate_hanzi('', ['博山']), [])
        self.assertEqual(candidate_hanzi('博山', None), [])


class RenderBlock(unittest.TestCase):
    def test_empty_returns_empty_string(self):
        self.assertEqual(render_approved_block({}), '')
        self.assertEqual(render_approved_block(None), '')

    def test_lists_approved_pairs_sorted(self):
        out = render_approved_block({'建州': 'Kiến Châu', '博山': 'Bác Sơn'})
        self.assertIn('  博山 → Bác Sơn', out)
        self.assertIn('  建州 → Kiến Châu', out)
        self.assertLess(out.index('博山'), out.index('建州'))

    def test_excluded_names_are_not_repeated(self):
        out = render_approved_block({'博山': 'Bác Sơn', '建州': 'Kiến Châu'}, exclude={'博山'})
        self.assertNotIn('博山 →', out)
        self.assertIn('建州 → Kiến Châu', out)

    def test_all_excluded_returns_empty(self):
        self.assertEqual(render_approved_block({'博山': 'Bác Sơn'}, exclude={'博山'}), '')

    def test_contains_completeness_rule(self):
        out = render_approved_block({'博山': 'Bác Sơn'})
        self.assertIn('[[N:<cụm Hán>]]', out)
        self.assertIn('KHÔNG phiên âm', out)


if __name__ == '__main__':
    unittest.main()

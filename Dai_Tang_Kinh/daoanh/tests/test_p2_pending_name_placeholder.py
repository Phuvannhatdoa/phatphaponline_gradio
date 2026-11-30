"""P2 — kiểm parser placeholder [[N:<Hán>]] (thuần, không DB, không LLM)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pending_name_placeholder import (  # noqa: E402
    DRAFT_PENDING_NAME_RULE, collect_placeholders, find_placeholders, pending_gate,
    render_placeholders, validate_placeholders, validate_vi_dict)

SRC = '楊岐方會禪師，今辨，居於寺'


class TestFindPlaceholders(unittest.TestCase):

    def test_finds_all_in_order(self):
        self.assertEqual(find_placeholders('A [[N:今辨]] và [[N:方會]]'), ['今辨', '方會'])

    def test_empty(self):
        self.assertEqual(find_placeholders(''), [])
        self.assertEqual(find_placeholders(None), [])

    def test_ignores_non_han_content(self):
        self.assertEqual(find_placeholders('[[N:abc]]'), [])


class TestValidatePlaceholders(unittest.TestCase):

    def test_valid_placeholder_passes(self):
        res = validate_placeholders('Sư là [[N:今辨]].', SRC)
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['placeholders'], ['今辨'])

    def test_plain_text_without_placeholder_passes(self):
        self.assertTrue(validate_placeholders('Không có tên treo.', SRC)['ok'])

    def test_missing_closing_brackets_fails(self):
        res = validate_placeholders('Sư là [[N:今辨.', SRC)
        self.assertFalse(res['ok'])

    def test_single_bracket_form_fails(self):
        res = validate_placeholders('Sư là [N:今辨].', SRC)
        self.assertFalse(res['ok'])
        self.assertTrue(any(e.startswith('thiếu cặp ngoặc [[ ]]') for e in res['errors']))

    def test_missing_prefix_fails(self):
        res = validate_placeholders('Sư là [[今辨]].', SRC)
        self.assertFalse(res['ok'])
        self.assertTrue(any(e.startswith('thiếu tiền tố N:') for e in res['errors']))

    def test_whitespace_inside_fails(self):
        res = validate_placeholders('Sư là [[ N : 今辨 ]].', SRC)
        self.assertFalse(res['ok'])

    def test_empty_placeholder_fails(self):
        self.assertFalse(validate_placeholders('[[N:]]', SRC)['ok'])

    def test_han_not_in_source_fails(self):
        res = validate_placeholders('Sư là [[N:白雲]].', SRC)
        self.assertFalse(res['ok'])
        self.assertTrue(any('白雲' in e for e in res['errors']))


class TestValidateViDict(unittest.TestCase):

    def test_walks_nested_strings(self):
        vi = {'bio_concise_vi': 'Sư [[N:今辨]].',
              'relations_vi': [{'name_vi': '[[N:方會]]'}]}
        res = validate_vi_dict(vi, SRC)
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['placeholders'], ['今辨', '方會'])

    def test_reports_field_path_on_error(self):
        vi = {'relations_vi': [{'name_vi': '[N:方會]'}]}
        res = validate_vi_dict(vi, SRC)
        self.assertFalse(res['ok'])
        self.assertTrue(any(e.startswith('relations_vi[0].name_vi') for e in res['errors']))

    def test_non_string_values_ignored(self):
        self.assertTrue(validate_vi_dict({'n': 1, 'ok': None, 'l': []}, SRC)['ok'])


class TestRenderPlaceholders(unittest.TestCase):

    def test_resolved_name_replaces_placeholder(self):
        out = render_placeholders('Sư là [[N:今辨]].', {'今辨': 'Kim Biện'})
        self.assertEqual(out, 'Sư là Kim Biện.')

    def test_unresolved_shows_label_not_raw_placeholder(self):
        out = render_placeholders('Sư là [[N:今辨]].', {})
        self.assertEqual(out, 'Sư là 今辨 (chờ tên).')
        self.assertNotIn('[[', out)

    def test_empty_resolved_value_treated_as_unresolved(self):
        out = render_placeholders('[[N:今辨]]', {'今辨': ''})
        self.assertEqual(out, '今辨 (chờ tên)')

    def test_text_without_placeholder_unchanged(self):
        self.assertEqual(render_placeholders('abc', {'x': 'y'}), 'abc')


class TestDraftRule(unittest.TestCase):

    def test_draft_mentions_exact_syntax(self):
        self.assertIn('[[N:今辨]]', DRAFT_PENDING_NAME_RULE)


class TestCollectAndGate(unittest.TestCase):

    def test_collect_walks_nested(self):
        vi = {'a': '[[N:今辨]]', 'b': [{'c': 'x [[N:方會]]'}], 'n': 1}
        self.assertEqual(collect_placeholders(vi), ['今辨', '方會'])

    def test_gate_without_placeholder_keeps_t166(self):
        t = {'identity_status': 'pass', 'identity_issues': []}
        blocked, out = pending_gate(t, [])
        self.assertFalse(blocked)
        self.assertIs(out, t)

    def test_gate_failed_identity_stays_blocked(self):
        t = {'identity_status': 'failed', 'identity_issues': [{'code': 'CANONICAL_IDENTITY_MISMATCH'}]}
        blocked, _ = pending_gate(t, ['今辨'])
        self.assertTrue(blocked)

    def test_gate_pending_saves_draft_never_pass(self):
        t = {'identity_status': 'pass', 'identity_issues': []}
        blocked, out = pending_gate(t, ['今辨'])
        self.assertFalse(blocked)
        self.assertEqual(out['identity_status'], 'review_required')
        codes = [i['code'] for i in out['identity_issues']]
        self.assertIn('PENDING_NAME', codes)
        self.assertNotEqual(out['identity_status'], 'pass')

    def test_gate_keeps_existing_warn_issues(self):
        t = {'identity_status': 'review_required',
             'identity_issues': [{'code': 'UNKNOWN_REVIEW'}]}
        _, out = pending_gate(t, ['今辨'])
        codes = [i['code'] for i in out['identity_issues']]
        self.assertEqual(codes, ['UNKNOWN_REVIEW', 'PENDING_NAME'])


if __name__ == '__main__':
    unittest.main()

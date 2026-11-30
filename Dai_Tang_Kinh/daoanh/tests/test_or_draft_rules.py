"""Test thuần cho or_draft_rules (T531 bước 1). Không DB, không mạng."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from or_draft_rules import (build_prompt, classify_terms, find_glossary_hits,  # noqa: E402
                            highlight_draft, pair_rows, parse_model_output)


class FindGlossaryHits(unittest.TestCase):
    def test_only_exact_substring_hits(self):
        hits = find_glossary_hits('馬祖道一示眾', [('馬祖道一', 'Mã Tổ Đạo Nhất'), ('京師', 'Kinh Đô')])
        self.assertEqual(hits, {'馬祖道一': {'Mã Tổ Đạo Nhất'}})

    def test_multiple_vi_for_same_han(self):
        hits = find_glossary_hits('京師', [('京師', 'Bắc Kinh'), ('京師', 'Thần Kinh')])
        self.assertEqual(hits, {'京師': {'Bắc Kinh', 'Thần Kinh'}})


class BuildPrompt(unittest.TestCase):
    def test_contains_source_and_verified_rule(self):
        p = build_prompt('馬祖道一示眾', {'馬祖道一': {'Mã Tổ Đạo Nhất'}})
        self.assertIn('馬祖道一示眾', p)
        self.assertIn('馬祖道一 = Mã Tổ Đạo Nhất', p)
        self.assertIn('"terms"', p)

    def test_no_verified_section_when_empty(self):
        self.assertNotIn('=== THUẬT NGỮ ĐÃ XÁC MINH', build_prompt('甲', {}))

    def test_role_is_buddhist_translator(self):
        p = build_prompt('甲', {})
        self.assertIn('phiên dịch viên Phật học Hán–Việt', p)
        self.assertIn('Dịch sát nguyên văn', p)


class ParseModelOutput(unittest.TestCase):
    SRC = '馬祖道一示眾，行思在焉。'

    def test_clean_json(self):
        out = parse_model_output('{"draft": "Mã Tổ Đạo Nhất thị chúng.", '
                                 '"terms": [{"han": "馬祖道一", "vi": "Mã Tổ Đạo Nhất"}]}', self.SRC)
        self.assertTrue(out['ok'])
        self.assertEqual(out['terms'], [('馬祖道一', 'Mã Tổ Đạo Nhất')])

    def test_json_wrapped_in_text(self):
        out = parse_model_output('Kết quả: {"draft": "x", "terms": []} xong', self.SRC)
        self.assertTrue(out['ok'])

    def test_invalid_json_and_missing_draft(self):
        self.assertEqual(parse_model_output('không phải json', self.SRC)['error'], 'invalid_json')
        self.assertEqual(parse_model_output('{"terms": []}', self.SRC)['error'], 'missing_draft')
        self.assertEqual(parse_model_output('{"draft": "  ", "terms": []}', self.SRC)['error'],
                         'missing_draft')

    def test_term_not_in_source_is_dropped(self):
        out = parse_model_output('{"draft": "x", "terms": [{"han": "不在", "vi": "Bất Tại"}]}', self.SRC)
        self.assertEqual(out['terms'], [])

    def test_dedupe_and_malformed_terms(self):
        out = parse_model_output(
            '{"draft": "x", "terms": [{"han": "行思", "vi": "Hành Tư"}, {"han": "行思", "vi": "Hàng Tư"},'
            ' "junk", {"han": "", "vi": "x"}, {"han": "馬祖道一", "vi": ""}]}', self.SRC)
        self.assertEqual(out['terms'], [('行思', 'Hành Tư')])


class ClassifyTerms(unittest.TestCase):
    GLOSS = {
        '馬祖道一': {'Mã Tổ Đạo Nhất'},          # đã xác minh → dùng, không highlight
        '京師': {'Bắc Kinh', 'Thần Kinh'},        # 2 âm đã xác minh → ambiguous
        '行思': set(),                             # không có → flag
    }

    def test_verified_used_without_flag(self):
        r = classify_terms(['馬祖道一'], self.GLOSS)
        self.assertEqual(r['verified'], {'馬祖道一': 'Mã Tổ Đạo Nhất'})
        self.assertEqual(r['flag'], [])

    def test_ambiguous_not_chosen(self):
        r = classify_terms(['京師'], self.GLOSS)
        self.assertEqual(r['ambiguous'], {'京師': ['Bắc Kinh', 'Thần Kinh']})
        self.assertNotIn('京師', r['verified'])
        self.assertEqual(r['flag'], [])

    def test_unknown_flagged_in_order_without_dup(self):
        r = classify_terms(['甲乙', '行思', '甲乙', '', None], self.GLOSS)
        self.assertEqual(r['flag'], ['甲乙', '行思'])

    def test_second_run_no_highlight_after_admin_verified(self):
        # Lần 1: 馬祖道一 chưa có → flag. Admin xác minh + ghi glossary → lần 2 không flag.
        run1 = classify_terms(['馬祖道一'], {})
        self.assertEqual(run1['flag'], ['馬祖道一'])
        run2 = classify_terms(['馬祖道一'], {'馬祖道一': {'Mã Tổ Đạo Nhất'}})
        self.assertEqual(run2['flag'], [])
        self.assertEqual(run2['verified'], {'馬祖道一': 'Mã Tổ Đạo Nhất'})

    def test_empty_glossary_and_terms(self):
        # R4: thay doi ky hop theo dac biet v3 muc 5 va so QA C-series:
        # - classify_terms them khoa not_clean: True khi con flag, ambiguous, hoac unlocated
        # - Neu khong co flag ho ambiguous thi not_clean la False
        # Khai báo 'occurrences' trong dict kết quả (R6): rỗng khi không có source_text.
        self.assertEqual(classify_terms([], None), {'verified': {}, 'ambiguous': {}, 'flag': [], 'not_clean': False,
                                                    'occurrences': []})

    def test_blank_vi_in_glossary_is_ignored(self):
        r = classify_terms(['行思'], {'行思': {'', '  '}})
        self.assertEqual(r['flag'], ['行思'])


class HighlightDraft(unittest.TestCase):
    def test_marks_first_occurrence_only(self):
        # R10: thay doi ky hop theo C1 dac biet v3 muc 3:
        # - Phia Han: DÁNH DẤU MỖI LẦN xuất hiện cua Vietnamese term bang khop Han chinh xac.
        # - Phia Vietnamese: Dinh vi dinh chi (khong phai day het tat ca cac lan xuat hien).
        # - Test nay thay doi tu "chi dau xuat hien dau" sang "tat ca cac lan xuat hien".
        # - code da thay doi: highlight_draft se mark tat ca [?Vi] thay vi chi dau dau tien.
        text, n = highlight_draft('Mã Tổ Đạo Nhất nói; Mã Tổ Đạo Nhất đáp.',
                                  [('馬祖道一', 'Mã Tổ Đạo Nhất')])
        # C1: Mỗi lan xuat hien cua vi duoc danh dau bang [?Vi]
        self.assertEqual(text, '[?Mã Tổ Đạo Nhất] nói; [?Mã Tổ Đạo Nhất] đáp.')
        # C1: tat ca 2 lan xuat hien deu duoc danh dau
        self.assertEqual(n, 2)

    def test_missing_vi_not_counted(self):
        text, n = highlight_draft('không có gì', [('行思', 'Hành Tư')])
        self.assertEqual((text, n), ('không có gì', 0))

    def test_empty_suggestion_skipped(self):
        self.assertEqual(highlight_draft('abc', [('甲', '')]), ('abc', 0))


class CodexGate(unittest.TestCase):
    def test_blocked_while_any_flag_remains(self):
        from or_draft_rules import codex_gate
        ok, why = codex_gate({'flags': [{'han': '行思', 'vi': 'Hành Tư'}], 'ambiguous': {}})
        self.assertFalse(ok)
        self.assertIn('1 thuật ngữ highlight', why)

    def test_blocked_while_ambiguous_remains(self):
        from or_draft_rules import codex_gate
        ok, why = codex_gate({'flags': [], 'ambiguous': {'京師': ['Bắc Kinh', 'Thần Kinh']}})
        self.assertFalse(ok)

    def test_allowed_when_nothing_pending(self):
        from or_draft_rules import codex_gate
        self.assertEqual(codex_gate({'flags': [], 'ambiguous': {}}), (True, ''))
        self.assertEqual(codex_gate({}), (True, ''))


class CodexPrompt(unittest.TestCase):
    def test_public_quality_rules_and_draft_included(self):
        from or_draft_rules import build_codex_prompt
        p = build_codex_prompt('馬祖道一示眾', {'馬祖道一': {'Mã Tổ Đạo Nhất'}}, '- [R01] x',
                               'Mã Tổ Đạo Nhất thị chúng.')
        self.assertIn('chuyên gia Phật học Hán–Việt', p)
        self.assertIn('đại chúng', p)
        self.assertIn('không dấu [?…]', p)
        self.assertIn('Mã Tổ Đạo Nhất thị chúng.', p)   # nghĩa của OpenRouter được đưa vào
        self.assertIn('馬祖道一 = Mã Tổ Đạo Nhất', p)


class CheckPublicOutput(unittest.TestCase):
    def test_clean_text_passes(self):
        from or_draft_rules import check_public_output
        self.assertEqual(check_public_output('Mã Tổ Đạo Nhất thị chúng.'), [])

    def test_leftovers_fail(self):
        from or_draft_rules import check_public_output
        self.assertEqual(check_public_output('[?Hành Tư] đến'), ['con_highlight'])
        self.assertIn('con_han', check_public_output('Hành 行思 đến'))
        self.assertIn('con_placeholder', check_public_output('[[N:行思]] đến'))
        self.assertIn('tam_dich_marker', check_public_output('Hành Tư (Tạm dịch)'))
        self.assertEqual(check_public_output('   '), ['rong'])


class ReviewStep(unittest.TestCase):
    def test_parse_review_ready_and_issues(self):
        from or_draft_rules import parse_review
        r = parse_review('{"ready": true, "issues": []}')
        self.assertEqual(r, {'ok': True, 'ready': True, 'issues': []})
        r = parse_review('Kết quả {"ready": false, "issues": ["bỏ sót câu 2"]} xong')
        self.assertFalse(r['ready'])
        self.assertEqual([i['text'] for i in r['issues']], ['bỏ sót câu 2'])
        self.assertFalse(r['issues'][0]['anchored'])  # chuỗi tự do không đối chiếu được

    def test_anchored_issue_requires_quote_in_draft(self):
        from or_draft_rules import parse_review
        draft = 'Mã Tổ Đạo Nhất thị chúng.'
        r = parse_review('{"ready": false, "issues": [{"text": "sai chủ thể", "quote": "Mã Tổ Đạo Nhất"},'
                         ' {"text": "trích không có", "quote": "không tồn tại"}]}', draft)
        self.assertTrue(r['issues'][0]['anchored'])
        self.assertFalse(r['issues'][1]['anchored'])

    def test_provenance_marks_unknown_provider_and_term_scan(self):
        from or_draft_rules import provenance
        p = provenance('prompt', 'baidu/ernie-5.5-flash-preview:free', '馬祖道一', 'rules', [('馬祖道一', 'Mã Tổ')])
        self.assertEqual(p['returned_model'], 'unknown')
        self.assertEqual(p['provider'], 'unknown')
        self.assertEqual(p['term_scan'], 'glossary_and_model_only')
        self.assertEqual(len(p['prompt_sha256']), 64)
        self.assertEqual(p['prompt_version'], 't531-draft-v1')

    def test_string_true_is_not_ready(self):
        from or_draft_rules import parse_review
        self.assertFalse(parse_review('{"ready": "true", "issues": []}')['ok'])

    def test_invalid_review(self):
        from or_draft_rules import parse_review
        self.assertEqual(parse_review('không json')['error'], 'invalid_review')

    def test_gate_recommends_codex_only_when_clean_and_ready(self):
        from or_draft_rules import review_gate
        clean = {'status': 'ok', 'flags': [], 'ambiguous': {}}
        self.assertEqual(review_gate(clean, {'ok': True, 'ready': True, 'issues': []}),
                         'recommend_codex')
        self.assertEqual(review_gate(clean, None), 'needs_review')
        self.assertEqual(review_gate(clean, {'ok': True, 'ready': False, 'issues': ['x']}),
                         'review_failed')
        # Ready nhưng còn highlight → không được đề xuất Codex.
        dirty = {'status': 'ok', 'flags': [{'han': '行思', 'vi': 'Hành Tư'}], 'ambiguous': {}}
        self.assertEqual(review_gate(dirty, {'ok': True, 'ready': True, 'issues': []}),
                         'review_failed')
        self.assertEqual(review_gate({'status': 'invalid_output'}, None), 'not_ready_draft')

    def test_review_prompt_does_not_ask_to_translate(self):
        from or_draft_rules import build_review_prompt, REVIEW_MODELS
        p = build_review_prompt('甲', 'Giáp')
        self.assertIn('Chỉ ĐÁNH GIÁ', p)
        self.assertIn('"ready"', p)
        self.assertEqual(REVIEW_MODELS, ['inclusionai/ling-3.2-flash:free'])
        self.assertTrue(all(not m.startswith('nvidia/') for m in REVIEW_MODELS))
        self.assertNotIn('gemma', ' '.join(REVIEW_MODELS))


class SourceRareChars(unittest.TestCase):
    def test_detects_ext_a_and_pua(self):
        from or_draft_rules import source_rare_chars
        # R7: thay doi ky tu co chu muc ly do theo A12 dac biet v3 muc 4:
        # - CJK Extension A (U+3400) KHONG bi chan (cho qua quet nhu Han khac)
        # - PUA BMP U+E000-F8FF VAN bi chan (thieu bang x ma)
        # Ky tu 㞧 (U+37A7) thuoc Kanbun, khong phai PUA, nen hien tai chi PUA duoc chan.
        self.assertEqual(source_rare_chars('馬祖道一㞧示眾'), [])
        self.assertEqual(source_rare_chars('甲乙'), [''])

    def test_common_cjk_not_flagged(self):
        from or_draft_rules import source_rare_chars
        self.assertEqual(source_rare_chars('馬祖道一示眾，行思在焉。'), [])
        self.assertEqual(source_rare_chars(''), [])


class PairRows(unittest.TestCase):
    def test_aligned_lines(self):
        rows = pair_rows(['原一', '原二'], ['Bản một', 'Bản hai'])
        self.assertEqual([r['n'] for r in rows], [1, 2])
        self.assertFalse(any(r['mismatch'] for r in rows))

    def test_missing_side_marked_mismatch_without_shifting(self):
        rows = pair_rows(['原一', '原二', '原三'], ['Bản một'])
        self.assertEqual(rows[1]['draft'], '')
        self.assertTrue(rows[1]['mismatch'])
        self.assertEqual(rows[2]['source'], '原三')

    def test_blank_on_both_sides_is_not_mismatch(self):
        rows = pair_rows(['', 'x'], ['', 'y'])
        self.assertFalse(rows[0]['mismatch'])


class ScanSourceHanR3(unittest.TestCase):
    def test_three_occurrences_and_span_tuple_has_four_items(self):
        from or_draft_rules import scan_source_han
        spans = scan_source_han('行思甲行思乙行思', '行思')
        self.assertEqual(spans, [(0, 2, '行思', 1), (3, 5, '行思', 2), (6, 8, '行思', 3)])
        self.assertEqual(len(spans[0]), 4)

    def test_no_overlap_counting(self):
        from or_draft_rules import scan_source_han
        self.assertEqual(scan_source_han('AAAA', 'AA'), [(0, 2, 'AA', 1), (2, 4, 'AA', 2)])

    def test_missing_and_empty_han(self):
        from or_draft_rules import scan_source_han
        self.assertEqual(scan_source_han('甲乙', '丙'), [])
        self.assertEqual(scan_source_han('甲乙', ''), [])


class ClassifyR4R6(unittest.TestCase):
    def test_unlocated_sets_not_clean_only_when_passed(self):
        from or_draft_rules import classify_terms
        gloss = {'馬祖道一': {'Mã Tổ Đạo Nhất'}}
        self.assertFalse(classify_terms(['馬祖道一'], gloss)['not_clean'])
        self.assertTrue(classify_terms(['馬祖道一'], gloss, unlocated=['Thiền'])['not_clean'])
        self.assertFalse(classify_terms(['馬祖道一'], gloss, unlocated=[])['not_clean'])

    def test_occurrence_inside_longer_candidate_is_ambiguous_standalone_stays_verified(self):
        from or_draft_rules import classify_terms
        src = '馬祖道一示眾，道一說。'
        gloss = {'道一': {'Đạo Nhất'}, '馬祖道一': {'Mã Tổ Đạo Nhất'}}
        r = classify_terms(['道一'], gloss, all_terms_source=['馬祖道一', '道一'], source_text=src)
        self.assertEqual(r['verified'], {'道一': 'Đạo Nhất'})
        self.assertEqual(r['ambiguous'], {})
        self.assertEqual(r['occurrences'], [
            {'han': '道一', 'start': 2, 'end': 4, 'occurrence': 1, 'status': 'ambiguous'},
            {'han': '道一', 'start': 7, 'end': 9, 'occurrence': 2, 'status': 'verified'},
        ])
        # QA-2 (truy vết): kỳ vọng cũ assertFalse(not_clean) là SAI. Lần 1 ambiguous nên phải not_clean=True,
        # dù Hán vẫn verified toàn cục nhờ lần 2 đứng riêng.
        self.assertTrue(r['not_clean'])

    def test_all_occurrences_covered_goes_global_ambiguous(self):
        from or_draft_rules import classify_terms
        r = classify_terms(['道一'], {'道一': {'Đạo Nhất'}}, all_terms_source=['馬祖道一'], source_text='馬祖道一')
        self.assertEqual(r['ambiguous'], {'道一': ['Đạo Nhất']})
        self.assertNotIn('道一', r['verified'])
        self.assertTrue(r['not_clean'])

    def test_two_readings_always_ambiguous_and_occurrences_marked(self):
        from or_draft_rules import classify_terms
        r = classify_terms(['京師'], {'京師': {'Bắc Kinh', 'Thần Kinh'}}, source_text='京師甲京師')
        self.assertEqual(r['ambiguous'], {'京師': ['Bắc Kinh', 'Thần Kinh']})
        self.assertEqual([o['status'] for o in r['occurrences']], ['ambiguous', 'ambiguous'])

    def test_without_source_longer_candidate_is_global_ambiguous(self):
        from or_draft_rules import classify_terms
        r = classify_terms(['道一'], {'道一': {'Đạo Nhất'}}, all_terms_source=['馬祖道一'])
        self.assertEqual(r['ambiguous'], {'道一': ['Đạo Nhất']})
        self.assertEqual(r['occurrences'], [])

    def test_flag_han_has_no_occurrence_rows(self):
        from or_draft_rules import classify_terms
        r = classify_terms(['行思'], {}, source_text='行思')
        self.assertEqual(r['flag'], ['行思'])
        self.assertEqual(r['occurrences'], [])


class BuildPromptR5(unittest.TestCase):
    def test_forced_rule_only_for_single_reading(self):
        from or_draft_rules import build_prompt
        p = build_prompt('甲乙', {'甲': {'Giáp'}, '乙': {'Ất', 'Ắt'}})
        self.assertIn('ĐÚNG MỘT âm', p)
        self.assertNotIn('Nếu một thuật ngữ có trong danh sách ĐÃ XÁC MINH', p)
        self.assertNotIn('R5', p)
        self.assertIn('甲 = Giáp', p)
        line = [ln for ln in p.split('\n') if ln.startswith('乙 = ')][0]
        self.assertIn('KHÔNG CHỌN', line)
        self.assertIn('Ất', line)
        self.assertIn('Ắt', line)


class AnchorIssueR8(unittest.TestCase):
    SRC = '馬祖道一示眾\n行思在焉\n\n甲乙行思'

    def test_split_segments_ids_and_offsets(self):
        from or_draft_rules import split_segments
        segs = split_segments(self.SRC)
        self.assertEqual([s[0] for s in segs], ['seg-0001', 'seg-0002', 'seg-0003'])
        self.assertEqual(segs[0], ('seg-0001', '馬祖道一示眾', 0))
        self.assertEqual(segs[1], ('seg-0002', '行思在焉', 7))
        self.assertEqual(segs[2][2], 13)

    def test_unique_quote_verified_occurrence_one(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'text': 'sai chủ thể', 'quote': '馬祖道一'}, segs)
        self.assertEqual((r['source_segment_id'], r['occurrence'], r['offset'], r['anchor_status']),
                         ('seg-0001', 1, 0, 'verified'))
        self.assertEqual(r['text'], 'sai chủ thể')

    def test_offset_is_within_segment(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'quote': '在焉'}, segs)
        self.assertEqual((r['source_segment_id'], r['offset'], r['anchor_status']), ('seg-0002', 2, 'verified'))

    def test_repeated_quote_is_unverified_but_kept(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'text': 'x', 'quote': '行思'}, segs)  # có ở seg-0002 và seg-0003
        self.assertEqual(r['anchor_status'], 'unverified')
        # QA-3 (truy vết): kỳ vọng cũ source_segment_id == 'seg-0002' là SAI. Khớp đầu tiên
        # không được dùng làm verified/pointer khi reviewer không khai vị trí.
        self.assertIsNone(r['source_segment_id'])
        self.assertEqual(r['text'], 'x')

    def test_empty_missing_and_no_source_unverified(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        for issue in ({'text': 'a', 'quote': ''}, {'text': 'a', 'quote': '不存在'}, 'chuỗi tự do'):
            r = anchor_issue(issue, segs)
            self.assertEqual(r['anchor_status'], 'unverified')
            self.assertIsNone(r['source_segment_id'])
        r = anchor_issue({'text': 'a', 'quote': '馬祖道一'}, [])
        self.assertEqual(r['anchor_status'], 'unverified')


class TermCoverageR9(unittest.TestCase):
    def test_all_done_is_partial_never_full(self):
        from or_draft_rules import term_coverage
        self.assertEqual(term_coverage({'draft': 'done', 'review': 'done'}), 'partial')

    def test_failed_or_not_run_is_unverified(self):
        from or_draft_rules import term_coverage
        self.assertEqual(term_coverage({'draft': 'done', 'review': 'failed'}), 'unverified')
        self.assertEqual(term_coverage({'draft': 'done', 'review': 'not_run'}), 'unverified')
        self.assertEqual(term_coverage({}), 'unverified')
        self.assertEqual(term_coverage(None), 'unverified')


class HighlightBoundaryR11(unittest.TestCase):
    def test_letter_adjacent_match_is_skipped_and_standalone_marked(self):
        from or_draft_rules import highlight_draft_detailed
        text, n, unloc = highlight_draft_detailed('AMã Tổ và Mã Tổ.', [('甲', 'Mã Tổ')])
        self.assertEqual(text, 'AMã Tổ và [?Mã Tổ].')
        self.assertEqual(n, 1)
        self.assertEqual(unloc, [])

    def test_only_letter_adjacent_match_is_unlocated(self):
        from or_draft_rules import highlight_draft_detailed
        self.assertEqual(highlight_draft_detailed('AMã Tổ', [('甲', 'Mã Tổ')]), ('AMã Tổ', 0, ['Mã Tổ']))

    def test_boundary_helper_direct(self):
        from or_draft_rules import _is_vietnamese_boundary
        self.assertTrue(_is_vietnamese_boundary('a。', 0, 1))
        self.assertFalse(_is_vietnamese_boundary('ab', 0, 1))


class ParseReviewQA1(unittest.TestCase):
    """QA-1: parse_review có và không có nguồn."""
    SRC = '馬祖道一示眾\n行思在焉\n\n甲乙行思'
    DRAFT = 'Mã Tổ Đạo Nhất thị chúng.'

    def test_without_source_issue_kept_unverified_and_draft_not_used_as_source(self):
        from or_draft_rules import parse_review
        r = parse_review('{"ready": false, "issues": [{"text": "sai", "quote": "Mã Tổ Đạo Nhất"}]}', self.DRAFT)
        self.assertTrue(r['ok'])
        i = r['issues'][0]
        self.assertEqual(i['text'], 'sai')
        self.assertTrue(i['anchored'])            # chỉ nghĩa: quote có trong BẢN NHÁP
        self.assertEqual(i['anchor_status'], 'unverified')
        self.assertIsNone(i['source_segment_id'])
        self.assertIsNone(i['source_quote'])

    def test_quote_only_in_draft_is_unverified_when_source_given(self):
        from or_draft_rules import parse_review
        r = parse_review('{"ready": false, "issues": [{"text": "sai", "quote": "Mã Tổ Đạo Nhất"}]}',
                         self.DRAFT, source_text=self.SRC)
        self.assertEqual(r['issues'][0]['anchor_status'], 'unverified')
        self.assertIsNone(r['issues'][0]['source_segment_id'])

    def test_with_source_anchors_to_source_and_keeps_unmatched(self):
        from or_draft_rules import parse_review
        raw = ('{"ready": false, "issues": ['
               '{"text": "a", "quote": "馬祖道一"},'
               '{"text": "b", "quote": "在焉"},'
               '{"text": "c", "quote": "不在原文"}]}')
        r = parse_review(raw, self.DRAFT, source_text=self.SRC)
        a, b, c = r['issues']
        self.assertEqual((a['source_segment_id'], a['occurrence'], a['offset'], a['anchor_status']),
                         ('seg-0001', 1, 0, 'verified'))
        self.assertEqual(a['source_quote'], '馬祖道一')
        self.assertEqual((b['source_segment_id'], b['offset'], b['anchor_status']), ('seg-0002', 2, 'verified'))
        self.assertEqual((c['text'], c['anchor_status'], c['source_quote']), ('c', 'unverified', None))

    def test_reviewer_declared_position_is_checked_against_source(self):
        from or_draft_rules import parse_review
        raw = ('{"ready": false, "issues": ['
               '{"text": "ok", "quote": "行思", "source_segment_id": "seg-0003", "occurrence": 1},'
               '{"text": "sai", "quote": "行思", "source_segment_id": "seg-0001", "occurrence": 1}]}')
        ok, bad = parse_review(raw, self.DRAFT, source_text=self.SRC)['issues']
        self.assertEqual((ok['source_segment_id'], ok['offset'], ok['anchor_status']), ('seg-0003', 2, 'verified'))
        self.assertEqual((bad['text'], bad['anchor_status'], bad['source_segment_id']), ('sai', 'unverified', None))


class AnchorVerifyQA3(unittest.TestCase):
    SRC = '馬祖道一示眾\n行思在焉\n\n甲乙行思'

    def test_valid_segment_and_occurrence_verified(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'quote': '行思', 'source_segment_id': 'seg-0003', 'occurrence': 1}, segs)
        self.assertEqual((r['source_segment_id'], r['occurrence'], r['offset'], r['anchor_status']),
                         ('seg-0003', 1, 2, 'verified'))
        r = anchor_issue({'quote': '行思', 'declared_source_segment_id': 'seg-0002', 'declared_occurrence': 1}, segs)
        self.assertEqual((r['source_segment_id'], r['offset'], r['anchor_status']), ('seg-0002', 0, 'verified'))

    def test_wrong_occurrence_or_segment_unverified_but_kept(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'text': 'giữ', 'quote': '行思', 'source_segment_id': 'seg-0003', 'occurrence': 2}, segs)
        self.assertEqual(r['anchor_status'], 'unverified')
        self.assertIsNone(r['source_segment_id'])
        self.assertEqual(r['text'], 'giữ')
        r = anchor_issue({'text': 'giữ', 'quote': '行思', 'source_segment_id': 'seg-0001', 'occurrence': 1}, segs)
        self.assertEqual(r['anchor_status'], 'unverified')
        self.assertEqual(r['text'], 'giữ')

    def test_partial_declaration_unverified(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'quote': '行思', 'source_segment_id': 'seg-0003'}, segs)
        self.assertEqual(r['anchor_status'], 'unverified')

    def test_repeated_quote_without_occurrence_unverified(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        self.assertEqual(anchor_issue({'quote': '行思'}, segs)['anchor_status'], 'unverified')

    def test_unique_quote_with_wrong_declaration_unverified(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        r = anchor_issue({'quote': '馬祖道一', 'source_segment_id': 'seg-0002', 'occurrence': 1}, segs)
        self.assertEqual(r['anchor_status'], 'unverified')
        self.assertIsNone(r['source_segment_id'])

    def test_first_match_never_verified_by_default(self):
        from or_draft_rules import split_segments, anchor_issue
        segs = split_segments(self.SRC)
        self.assertNotEqual(anchor_issue({'quote': '行思'}, segs)['anchor_status'], 'verified')


class MixedOccurrenceQA2(unittest.TestCase):
    def test_pure_verified_occurrences_not_clean(self):
        from or_draft_rules import classify_terms
        r = classify_terms(['道一'], {'道一': {'Đạo Nhất'}}, source_text='道一甲道一')
        self.assertEqual([o['status'] for o in r['occurrences']], ['verified', 'verified'])
        self.assertFalse(r['not_clean'])

    def test_mixed_ambiguous_and_verified_is_not_clean(self):
        from or_draft_rules import classify_terms
        gloss = {'道一': {'Đạo Nhất'}}
        r = classify_terms(['道一'], gloss, all_terms_source=['馬祖道一'], source_text='馬祖道一甲道一')
        self.assertEqual(r['verified'], {'道一': 'Đạo Nhất'})
        self.assertEqual([o['status'] for o in r['occurrences']], ['ambiguous', 'verified'])
        self.assertTrue(r['not_clean'])


class MarkerNestingQA4(unittest.TestCase):
    def test_duplicate_vi_pairs_do_not_nest_markers(self):
        from or_draft_rules import highlight_draft_detailed
        text, n, unloc = highlight_draft_detailed('Mã Tổ nói.', [('A', 'Mã Tổ'), ('A', 'Mã Tổ')])
        self.assertEqual(text, '[?Mã Tổ] nói.')
        self.assertNotIn('[?[?', text)
        self.assertEqual((n, unloc), (1, []))

    def test_vi_that_is_substring_of_other_vi_does_not_nest(self):
        from or_draft_rules import highlight_draft_detailed
        text, n, unloc = highlight_draft_detailed('Mã Tổ Đạo Nhất và Mã Tổ.',
                                                  [('A', 'Mã Tổ Đạo Nhất'), ('B', 'Mã Tổ')])
        self.assertEqual(text, '[?Mã Tổ Đạo Nhất] và [?Mã Tổ].')
        self.assertEqual((n, unloc), (2, []))

    def test_substring_only_inside_marker_is_unlocated(self):
        from or_draft_rules import highlight_draft_detailed
        self.assertEqual(highlight_draft_detailed('Mã Tổ Đạo Nhất', [('A', 'Mã Tổ Đạo Nhất'), ('B', 'Mã Tổ')]),
                         ('[?Mã Tổ Đạo Nhất]', 1, ['Mã Tổ']))

    def test_reverse_order_substring_does_not_nest(self):
        from or_draft_rules import highlight_draft_detailed
        text, n, unloc = highlight_draft_detailed('Mã Tổ Đạo Nhất', [('B', 'Mã Tổ'), ('A', 'Mã Tổ Đạo Nhất')])
        self.assertEqual(text, '[?Mã Tổ] Đạo Nhất')
        self.assertNotIn('[?[?', text)
        self.assertEqual((n, unloc), (1, ['Mã Tổ Đạo Nhất']))


if __name__ == '__main__':
    unittest.main()


def test_citation_parenthesis_not_flagged():
    import or_draft_rules as r
    text = 'Tổ Đường Tập, Năm Đường thứ tư (Tổ Đường Tập: 260; Phật Quang: 4347).'
    out, n, unl = r.highlight_draft_detailed(text, [('唐', 'Đường')])
    assert '(Tổ Đường Tập: 260' in out, out
    assert out.count('[?Đường]') == 2, out  # hai chỗ ngoài ngoặc; trong ngoặc trích dẫn thì không


def test_glossary_violation_detected():
    import or_draft_rules as r
    v = r.glossary_violations('bình thường tâm thị đạo', {'心': 'Ủy Tâm', '法嗣': 'pháp tự'})
    assert v == [{'han': '心', 'vi': 'Ủy Tâm'}, {'han': '法嗣', 'vi': 'pháp tự'}], v
    assert r.glossary_violations('bình thường Ủy Tâm thị đạo', {'心': 'Ủy Tâm'}) == []

"""Test kiểm tra chất lượng xác định cho bản dịch DILA (không DB, không LLM)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dila_quality_checks import check_output, source_gaiji  # noqa: E402


class SourceGaiji(unittest.TestCase):
    def test_gaiji_in_source_detected(self):
        self.assertEqual(source_gaiji('投[髟/未]嗣貴落鬀'), ['[髟/未]'])

    def test_clean_source_has_no_gaiji(self):
        self.assertEqual(source_gaiji('投嗣貴落鬀為僧（X75）'), [])


def codes(issues):
    return sorted(i['code'] for i in issues)


class HanLeak(unittest.TestCase):
    def test_clean_text_passes(self):
        self.assertEqual(check_output('Tăng sĩ, người huyện Ngô.', '吳縣僧'), [])

    def test_single_han_in_parentheses_is_flagged(self):
        self.assertEqual(codes(check_output('Tăng sĩ (是)', '')), ['HAN_LEAK'])

    def test_han_outside_parentheses_is_flagged(self):
        self.assertEqual(codes(check_output('Tự 慶忠 truyền pháp', '')), ['HAN_LEAK'])

    def test_section_numeral_in_parentheses_is_allowed(self):
        self.assertEqual(check_output('Phần （一） và （二） của sách', ''), [])

    def test_multi_char_han_in_parentheses_is_allowed(self):
        self.assertEqual(check_output('Năm Vĩnh Lạc (永樂) thứ 5', '永樂'), [])

    def test_nested_title_in_parentheses_is_allowed(self):
        # đúng dạng bản cũ: "(tháp minh) (吳都法乘（塔銘）)"
        self.assertEqual(check_output('Pháp thừa đất Ngô (tháp minh) (吳都法乘（塔銘）)', ''), [])

    def test_han_inside_placeholder_is_allowed(self):
        self.assertEqual(check_output('Tự [[N:慶忠]] truyền pháp', '慶忠'), [])

    def test_gaiji_is_flagged(self):
        self.assertEqual(codes(check_output('theo [髟/未] Tự Quý', '')), ['GAIJI_LEAK'])

    def test_cbeta_ref_is_not_flagged(self):
        self.assertEqual(check_output('( CBETA X75n1515_p0748a08 ) Tục Phật Tổ Thống Kỷ', ''), [])


class Glossary(unittest.TestCase):
    G = [{'term_zh': '天台', 'term_vi': 'Thiên Thai'}]

    def test_term_used_correctly_passes(self):
        self.assertEqual(check_output('học Thiên Thai chỉ quán', '天台止觀', glossary=self.G), [])

    def test_wrong_translation_is_flagged(self):
        # đúng lỗi thực tế: 天台 bị dịch thành "Thuỷ Phong"
        self.assertEqual(codes(check_output('học Chỉ Quán Thuỷ Phong', '天台止觀', glossary=self.G)),
                         ['GLOSSARY_MISMATCH'])

    def test_term_absent_from_source_is_not_checked(self):
        self.assertEqual(check_output('không liên quan', 'abc', glossary=self.G), [])


class Locks(unittest.TestCase):
    def test_place_lock_mismatch_flagged(self):
        out = check_output('ở chùa Gia Định', '嘉定圓通寺', place_lock={'嘉定': 'Gia Thành'})
        self.assertEqual(codes(out), ['PLACE_LOCK_MISMATCH'])

    def test_place_lock_match_passes(self):
        out = check_output('ở chùa Gia Thành', '嘉定圓通寺', place_lock={'嘉定': 'Gia Thành'})
        self.assertEqual(out, [])

    def test_name_lock_mismatch_flagged(self):
        out = check_output('Tuệ Hành', '慧行', person_name_lock={'慧行': {'name_vi': 'Tuệ Hàng'}})
        self.assertEqual(codes(out), ['NAME_LOCK_MISMATCH'])

    def test_name_lock_absent_from_source_not_checked(self):
        out = check_output('nội dung khác', 'abc', person_name_lock={'慧行': {'name_vi': 'Tuệ Hàng'}})
        self.assertEqual(out, [])


if __name__ == '__main__':
    unittest.main()

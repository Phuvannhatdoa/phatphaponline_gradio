"""BUG namevimap-tone-style (2026-12-03) — chuẩn hoá dấu kiểu mới cho name_vi
hiển thị trên Tab 5 (admin/namevimap.html, cột "name_vi hiện tại").

app.py không import được trong môi trường test (cần DB thật ở module-level),
nên test trích đúng 3 hàm liên quan bằng AST rồi nạp vào namespace riêng —
cùng pattern đã dùng ở tests/test_p05_person_helpers.py.
"""
import ast
import unittest
from pathlib import Path

APP_PATH = Path(__file__).resolve().parents[1] / 'app.py'
WANTED = [
    '_T427_TONE_STYLE_SUFFIX_PAIRS',
    '_t427_modernize_tone_word',
    't427_modernize_tone_style',
]


def _name_of(node):
    if isinstance(node, ast.FunctionDef):
        return node.name
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        return node.targets[0].id
    return None


def _load_helpers():
    src = APP_PATH.read_text(encoding='utf-8')
    tree = ast.parse(src)
    nodes = [n for n in tree.body if _name_of(n) in WANTED]
    found = {_name_of(n) for n in nodes}
    missing = set(WANTED) - found
    assert not missing, f'không tìm thấy trong app.py: {sorted(missing)}'
    mod = ast.Module(body=nodes, type_ignores=[])
    ns = {}
    exec(compile(mod, str(APP_PATH), 'exec'), ns)
    return ns


class TestNameviMapToneStyle(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.h = _load_helpers()

    def _fn(self):
        return self.h['t427_modernize_tone_style']

    # Case yêu cầu — ví dụ đúng Admin báo: "Long Hoá Trấn" -> "Long Hóa Trấn"
    # (PL000000002246/PL000000005743, đo trực tiếp trên namevi_map_places).
    def test_case_yeu_cau_long_hoa_tran(self):
        fn = self._fn()
        self.assertEqual(fn('Long Hoá Trấn'), 'Long Hóa Trấn')

    def test_other_real_rows_oa_oe_uy(self):
        fn = self._fn()
        self.assertEqual(fn('Thanh Hoá Trấn'), 'Thanh Hóa Trấn')
        self.assertEqual(fn('Hoàng Hoả Trấn'), 'Hoàng Hỏa Trấn')
        self.assertEqual(fn('Thị Xoà'), 'Thị Xòa')
        self.assertEqual(fn('Thuý Sơn'), 'Thúy Sơn')
        self.assertEqual(fn('Vô Uý Đường'), 'Vô Úy Đường')
        self.assertEqual(fn('A Phú Hãn Y Tư Lan Cộng Hoà Quốc'), 'A Phú Hãn Y Tư Lan Cộng Hòa Quốc')

    # Fallback 1 — âm tiết có phụ âm cuối (hoạch/hoàn/hoành...): KHÔNG có tranh
    # chấp dấu cũ/mới, phải giữ nguyên tuyệt đối (không được "sửa" nhầm).
    def test_fallback_closed_syllable_unchanged(self):
        fn = self._fn()
        for word in ['Thái Hoàng Tự', 'Hoài Nhu', 'Hoành Sơn', 'Hoàn Cốc Sơn', 'Hoạch Định']:
            self.assertEqual(fn(word), word)

    # Fallback 2 — "qu" + y (Quý/Quỳ...) không có tranh chấp dấu -> giữ nguyên.
    def test_fallback_qu_y_unchanged(self):
        fn = self._fn()
        self.assertEqual(fn('Thượng Quý Tự'), 'Thượng Quý Tự')
        self.assertEqual(fn('Quý Sơn Trấn'), 'Quý Sơn Trấn')

    # Fallback 3 — None / rỗng / không dấu: không crash, trả về y nguyên.
    def test_fallback_empty_and_none(self):
        fn = self._fn()
        self.assertIsNone(fn(None))
        self.assertEqual(fn(''), '')
        self.assertEqual(fn('Trường An'), 'Trường An')

    # Fallback 4 — giữ hoa/thường của chữ đầu khi đổi dấu.
    def test_fallback_preserves_case(self):
        fn = self._fn()
        self.assertEqual(fn('hoá'), 'hóa')
        self.assertEqual(fn('Hoá'), 'Hóa')


if __name__ == '__main__':
    unittest.main()

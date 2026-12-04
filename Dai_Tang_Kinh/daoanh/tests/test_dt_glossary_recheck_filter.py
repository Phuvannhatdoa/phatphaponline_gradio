# -*- coding: utf-8 -*-
"""Nút "Chạy Glossary" (S2 — Dịch Trưởng, admin/translation_progress.html).

Yêu cầu Admin (2026-12-04): bấm "Chạy Glossary" KHÔNG gọi lại Ernie/Codex/OpenRouter/
model nào — chỉ lấy bản nháp ĐANG HIỂN THỊ (ví dụ bản nháp #35 của A020418) và đối
chiếu lại các Hán trong "flags" (Thuật ngữ chưa xác minh) + "ambiguous" (Mơ hồ) với
translation_glossary ĐÃ KHÓA (is_locked=1) hiện tại; Hán nào đã có trong Glossary thì
bỏ khỏi CẢ HAI danh sách.

Logic lọc (dtGlossaryFilterTerms) sống trong admin/translation_progress.html, không
phải Python — bài test này trích ĐÚNG NGUYÊN VĂN hàm đó ra khỏi file thật (regex, không
copy tay để tránh test chạy sai so với code thật đang chạy) rồi thực thi bằng Node
(subprocess), theo đúng cách các bài test UI khác trong repo đã làm (xem
docs/sessions/2026-11-19_BUG-053-*.md mục harness tĩnh). KHÔNG import app.py (không mở
DB thật, không khởi thread nền). KHÔNG ghi DB bất kỳ đâu trong bài test này.

Case thật đã kiểm bằng sqlite3 read-only trên data/lineage.db (cây chính, KHÔNG sửa):
  - 唐:  translation_glossary hiện có đúng 1 dòng is_locked=1 -> "Đường". Vốn trong bản
    nháp #35 "Mơ hồ" ghi 2 lựa chọn "Đường | Đường Quốc" (ảnh chụp glossary lúc tạo
    nháp, khi đó có 2 dòng khóa) -> sau khi lọc lại phải BỊ BỎ khỏi "Mơ hồ" (đã có
    trong Glossary, bất kể bản nháp cũ ghi mấy lựa chọn).
  - 幽州: translation_glossary KHÔNG có dòng nào cho "幽州" (2 lựa chọn "Phạm Dương Quận
    | U Châu" trong bản nháp đến từ namevi_map_places, KHÔNG phải translation_glossary)
    -> phải GIỮ LẠI trong "Mơ hồ" sau khi lọc (đúng phạm vi Admin yêu cầu: chỉ
    translation_glossary).
  - 義: translation_glossary CÓ 3 dòng is_locked=1 cho "義", trong đó 1 dòng (id=542) là
    dữ liệu lỗi đã biết (term_vi là cả câu trích dẫn, không phải phiên âm) — Admin yêu
    cầu KHÔNG sửa dòng 542, và nếu nó làm "義" biến mất khỏi "Mơ hồ" một cách sai thì
    phải báo cáo, không âm thầm bỏ qua. Theo đúng luật "đã có trong Glossary thì bỏ"
    (không phân biệt dòng đúng/lỗi), "義" vẫn BỊ BỎ khỏi "Mơ hồ" — bài test khẳng định
    hành vi này đúng như luật đã định, KHÔNG phải một lỗi ẩn.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML_PATH = ROOT / 'admin' / 'translation_progress.html'

_FUNC_RE = re.compile(
    r'function dtGlossaryFilterTerms\(flagsArr, ambObj, lockedMap\) \{.*?\n\}\n',
    re.S,
)


def _extract_filter_function():
    """Trích nguyên văn hàm dtGlossaryFilterTerms từ admin/translation_progress.html.

    Không copy tay: nếu ai sửa hàm trong file HTML mà quên cập nhật test, bài test này
    vẫn chạy đúng code MỚI (hoặc báo lỗi rõ nếu hàm bị xóa/đổi tên), chứ không chạy một
    bản sao cũ im lặng sai."""
    html = HTML_PATH.read_text(encoding='utf-8')
    m = _FUNC_RE.search(html)
    if not m:
        raise AssertionError(
            'Không tìm thấy function dtGlossaryFilterTerms trong admin/translation_progress.html '
            '— hàm bị xóa/đổi tên? Cập nhật _FUNC_RE trong bài test này nếu đã đổi có chủ đích.')
    return m.group(0)


def _run_filter(flags_arr, amb_obj, locked_map):
    """Chạy dtGlossaryFilterTerms thật (trích từ HTML) bằng Node, trả dict kết quả JSON.

    KHÔNG dùng DOM, KHÔNG fetch — hàm này THUẦN theo thiết kế (xem comment trong HTML)."""
    func_src = _extract_filter_function()
    node = shutil.which('node')
    if not node:
        raise unittest.SkipTest('Không có "node" trong PATH — không chạy được test JS này.')
    script = (
        func_src +
        '\nconst flagsArr = ' + json.dumps(flags_arr, ensure_ascii=False) + ';' +
        '\nconst ambObj = ' + json.dumps(amb_obj, ensure_ascii=False) + ';' +
        '\nconst lockedMap = ' + json.dumps(locked_map, ensure_ascii=False) + ';' +
        '\nprocess.stdout.write(JSON.stringify(dtGlossaryFilterTerms(flagsArr, ambObj, lockedMap)));'
    )
    proc = subprocess.run([node, '-e', script], capture_output=True, text=True,
                          encoding='utf-8', timeout=30)
    if proc.returncode != 0:
        raise AssertionError('Node lỗi: ' + proc.stderr)
    return json.loads(proc.stdout)


class DtGlossaryFilterTermsTests(unittest.TestCase):

    def test_html_has_the_function(self):
        # Nếu hàm bị đổi tên/xóa, muốn lỗi rõ ở ĐÂY trước, không lẫn vào lỗi khác.
        src = _extract_filter_function()
        self.assertIn('isLocked', src)

    def test_flag_removed_when_term_is_in_locked_glossary(self):
        out = _run_filter(
            flags_arr=[{'han': '幽州', 'vi': 'U Châu'}],
            amb_obj={},
            locked_map={'幽州': ['U Châu']},
        )
        self.assertEqual(out['keptFlags'], [])
        self.assertEqual(out['removedFlags'], [{'han': '幽州', 'vi': 'U Châu'}])

    def test_flag_kept_when_term_absent_from_locked_glossary(self):
        out = _run_filter(
            flags_arr=[{'han': '景德傳燈錄', 'vi': 'Cảnh Đức Truyền Đăng Lục'}],
            amb_obj={},
            locked_map={},
        )
        self.assertEqual(out['keptFlags'], [{'han': '景德傳燈錄', 'vi': 'Cảnh Đức Truyền Đăng Lục'}])
        self.assertEqual(out['removedFlags'], [])

    def test_flag_kept_when_locked_key_present_but_empty_list(self):
        # glossary-locked trả {h: []} cho mọi han được hỏi dù không có dòng nào -> rỗng = chưa có.
        out = _run_filter(
            flags_arr=[{'han': 'X', 'vi': 'y'}], amb_obj={}, locked_map={'X': []},
        )
        self.assertEqual(out['keptFlags'], [{'han': 'X', 'vi': 'y'}])
        self.assertEqual(out['removedFlags'], [])

    def test_ambiguous_removed_when_key_in_locked_glossary(self):
        out = _run_filter(
            flags_arr=[], amb_obj={'唐': ['Đường', 'Đường Quốc']}, locked_map={'唐': ['Đường']},
        )
        self.assertEqual(out['keptAmb'], {})
        self.assertEqual(out['removedAmbKeys'], ['唐'])

    def test_ambiguous_kept_when_key_absent_from_locked_glossary(self):
        out = _run_filter(
            flags_arr=[], amb_obj={'幽州': ['Phạm Dương Quận', 'U Châu']}, locked_map={},
        )
        self.assertEqual(out['keptAmb'], {'幽州': ['Phạm Dương Quận', 'U Châu']})
        self.assertEqual(out['removedAmbKeys'], [])

    def test_a020418_draft35_real_case(self):
        """Case thật Admin nêu: bản nháp #35 của A020418, flags rỗng, Mơ hồ 3 Hán.
        locked_map dưới đây là ĐÚNG dữ liệu translation_glossary thật đọc read-only từ
        data/lineage.db (cây chính, 2026-12-04) cho 3 Hán này — xem docstring module."""
        flags_arr = []
        amb_obj = {
            '唐': ['Đường', 'Đường Quốc'],
            '幽州': ['Phạm Dương Quận', 'U Châu'],
            '義': ['Nghĩa', 'Ngãi',
                   '“時 有 僧 問。如 何 是 第 一'],
        }
        locked_map = {
            '唐': ['Đường'],
            '幽州': [],
            '義': ['Ngãi', '“時 有 僧 問。如 何 是 第 一',
                   'Nghĩa'],
        }
        out = _run_filter(flags_arr, amb_obj, locked_map)
        self.assertEqual(out['keptFlags'], [])
        self.assertEqual(out['removedFlags'], [])
        # 唐 và 義 đã có trong Glossary -> bỏ. 幽州 chưa có dòng nào trong translation_glossary
        # (chỉ có ở namevi_map_places) -> giữ lại, đúng phạm vi Admin yêu cầu.
        self.assertEqual(out['keptAmb'], {'幽州': ['Phạm Dương Quận', 'U Châu']})
        self.assertEqual(sorted(out['removedAmbKeys']), ['唐', '義'])

    def test_empty_input_no_error(self):
        out = _run_filter(flags_arr=[], amb_obj={}, locked_map={})
        self.assertEqual(out, {'removedFlags': [], 'keptFlags': [], 'removedAmbKeys': [], 'keptAmb': {}})


if __name__ == '__main__':
    unittest.main()

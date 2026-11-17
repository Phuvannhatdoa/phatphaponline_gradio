# -*- coding: utf-8 -*-
"""T166 — bộ lọc tên tác phẩm (2026-11-16, phương án A).

"Thiền Sư Ngữ Lục" (語錄) là tên sách, không phải người; không được coi là
CANONICAL_INVENTION. Tên người thật vẫn phải được trích để kiểm tra.
Chạy: python -X utf8 -m unittest tests.test_t166_title_allowlist -v  (từ daoanh/)
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))

import canonical_lock as cl  # noqa: E402


class TitleAllowlistTest(unittest.TestCase):
    def test_ten_sach_khong_bi_coi_la_nguoi(self):
        self.assertEqual(cl._extract_personlike_vi('Thiền Sư Ngữ Lục của ngài'), [])

    def test_ten_nguoi_that_van_duoc_trich(self):
        self.assertEqual(cl._extract_personlike_vi('Thiền Sư Pháp Vân'), ['Pháp Vân'])

    def test_luc_to_va_van_thu_van_la_nguoi(self):
        # 'Lục' và 'Văn' là tên người thật → vẫn phải được trích để kiểm tra bịa tên.
        self.assertEqual(cl._extract_personlike_vi('Ngài Lục Tổ Huệ Năng'), ['Lục Tổ Huệ Năng'])
        self.assertEqual(cl._extract_personlike_vi('Ngài Văn Thù'), ['Văn Thù'])

    def test_chi_kiem_tu_dau_cum(self):
        # 'Pháp Tập' có chữ 'tập' ở giữa → không bị loại
        self.assertEqual(cl._extract_personlike_vi('Thiền Sư Pháp Tập'), ['Pháp Tập'])


if __name__ == '__main__':
    unittest.main()

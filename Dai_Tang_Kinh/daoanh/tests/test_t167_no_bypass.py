"""T167 bước 3 — quét "đường lén": mọi lời gọi AI phải đi qua scripts/t167_gateway.py.

Quét mã nguồn của dự án (bỏ snapshot lịch sử và báo cáo) tìm:
- URL nhà cung cấp: api.groq.com, generativelanguage.googleapis.com
- Gọi CLI Codex: subprocess với 'codex' + 'exec'

Test này SẼ FAIL cho đến khi các nút dịch được chuyển sang cổng (bước 4–5).
Danh sách vi phạm in ra là đường chuyển đổi còn lại.

Chạy: python -X utf8 -m unittest tests.test_t167_no_bypass -v   (từ thư mục daoanh)
"""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DAOANH = os.path.abspath(os.path.join(HERE, '..'))

# Các thư mục không quét: snapshot lịch sử, báo cáo, dữ liệu, cache.
SKIP_DIRS = {'docs', '_book', 'data', '__pycache__', '.codegraph', 'tests', 'node_modules'}
# Các file được phép gọi AI trực tiếp (chính là cổng và adapter của nó).
ALLOWED_FILES = {os.path.normpath(os.path.join('scripts', 't167_gateway.py'))}

PATTERNS = {
    'groq_url': re.compile(r'api\.groq\.com'),
    'gemini_url': re.compile(r'generativelanguage\.googleapis\.com'),
    # Bắt cả khi lệnh được dựng qua biến (cmd = [CODEX_EXE, 'exec', ...]) và shutil.which('codex').
    'codex_cli': re.compile(r"\bCODEX_EXE\b|shutil\.which\(\s*['\"]codex['\"]\s*\)|['\"]codex['\"]\s*,\s*['\"]exec['\"]"),
}


def scan(root=DAOANH):
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if not fn.endswith('.py'):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.normpath(os.path.relpath(full, root))
            if rel in ALLOWED_FILES:
                continue
            try:
                with open(full, 'r', encoding='utf-8', errors='replace') as f:
                    for lineno, line in enumerate(f, 1):
                        for kind, rx in PATTERNS.items():
                            if rx.search(line):
                                hits.append((rel, lineno, kind, line.strip()[:120]))
            except OSError:
                continue
    return hits


class NoBypassTest(unittest.TestCase):
    def test_khong_con_duong_goi_ai_ngoai_cong(self):
        hits = scan()
        if hits:
            print('\nĐường gọi AI còn lại ngoài cổng (cần chuyển sang t167_gateway):')
            for rel, ln, kind, text in hits:
                print(f'  {rel}:{ln} [{kind}] {text}')
        self.assertEqual(hits, [], f'Còn {len(hits)} đường gọi AI ngoài cổng')


if __name__ == '__main__':
    unittest.main()

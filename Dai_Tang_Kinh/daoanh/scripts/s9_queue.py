# -*- coding: utf-8 -*-
"""Hàng đợi S9 (đợt c): Claude Code đọc job và trả bản trau chuốt qua file.

Usage (chạy từ thư mục daoanh):
  python -X utf8 scripts/s9_queue.py list
  python -X utf8 scripts/s9_queue.py show <job_id>
  python -X utf8 scripts/s9_queue.py answer <job_id> <đường_dẫn_file_txt_bản_trau_chuốt>

- list: job chưa có kết quả.
- show: in đoạn S8 và danh sách thuật ngữ đã khóa phải giữ nguyên.
- answer: ghi kết quả. Không sửa job, không ghi DB. Admin nộp ở trang S9.
"""
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(os.path.dirname(HERE), 'data', 's9_queue')
JOB_RE = re.compile(r'^s9-(\d+)-[0-9a-f]{8}$')


def _read(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def cmd_list():
    if not os.path.isdir(QUEUE):
        print('Chưa có job nào.')
        return 0
    n = 0
    for fn in sorted(os.listdir(QUEUE)):
        if not fn.endswith('.json') or fn.endswith('.result.json'):
            continue
        job_id = fn[:-5]
        if not JOB_RE.match(job_id) or os.path.exists(os.path.join(QUEUE, job_id + '.result.json')):
            continue
        job = _read(os.path.join(QUEUE, fn))
        print(job_id, job.get('person_id'), job.get('created_at'))
        n += 1
    print('Số job chờ trả lời:', n)
    return 0


def cmd_show(job_id):
    if not JOB_RE.match(job_id):
        print('job_id không hợp lệ')
        return 2
    job = _read(os.path.join(QUEUE, job_id + '.json'))
    print('--- ĐOẠN S8 (giữ nguyên thuật ngữ khóa) ---')
    print(job['s8_text'])
    print('--- THUẬT NGỮ ĐÃ KHÓA (âm Việt phải còn nguyên trong bản trau chuốt) ---')
    for zh, vi in job['locked_pairs']:
        print('%s → %s' % (zh, vi))
    return 0


def cmd_answer(job_id, text_path):
    if not JOB_RE.match(job_id):
        print('job_id không hợp lệ')
        return 2
    if not os.path.exists(os.path.join(QUEUE, job_id + '.json')):
        print('Không có job này')
        return 2
    with open(text_path, encoding='utf-8') as f:
        text = f.read().strip()
    if not text:
        print('Bản trau chuốt rỗng')
        return 2
    out = os.path.join(QUEUE, job_id + '.result.json')
    tmp = out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'job_id': job_id, 'text_polished': text, 'answered_by': 'claude-code',
                   'answered_at': datetime.now().isoformat()}, f, ensure_ascii=False, indent=2)
    os.replace(tmp, out)
    print('Đã ghi kết quả:', out)
    return 0


def main(argv):
    if len(argv) >= 2 and argv[1] == 'list':
        return cmd_list()
    if len(argv) == 3 and argv[1] == 'show':
        return cmd_show(argv[2])
    if len(argv) == 4 and argv[1] == 'answer':
        return cmd_answer(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))

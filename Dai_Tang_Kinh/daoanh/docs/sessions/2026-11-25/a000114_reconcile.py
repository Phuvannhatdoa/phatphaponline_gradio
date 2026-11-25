"""CHỈ ĐỌC: đối chiếu placeholder [[N:…]] trong bản dịch đã lưu của A000114
với pending_name_slots (person_id='A000114'). Không ghi DB."""
import json
import re
import sqlite3
import sys
from collections import Counter

JSON_PATH, DB_PATH = sys.argv[1], sys.argv[2]
text = open(JSON_PATH, encoding='utf-8-sig').read()
data = json.loads(text)
text = json.dumps(data, ensure_ascii=False)  # giải mã \uXXXX trước khi regex

# 1) Placeholder thực sự có trong bản dịch (mọi trường vi, kể cả văn xuôi)
ph_all = re.findall(r'\[\[N:([^\]]*)\]\]', text)
ph_count = Counter(ph_all)
print('placeholder tokens in stored output:', len(ph_all))
print('unique placeholder strings:', len(ph_count))

# 2) Danh sách pending_names từ payload (nếu có)
pn = data.get('pending_names') or []
pn_count = Counter(pn)
print('pending_names entries:', len(pn), '| unique:', len(pn_count))

# 3) Slot trong DB
c = sqlite3.connect(f'file:{DB_PATH}?mode=ro', uri=True)
slots = c.execute(
    "SELECT source_hanzi, status, COUNT(*) FROM pending_name_slots "
    "WHERE person_id='A000114' GROUP BY source_hanzi, status").fetchall()
slot_open = Counter()
slot_other = Counter()
for hz, st, n in slots:
    (slot_open if st == 'open' else slot_other)[hz] += n
print('slots for A000114: open rows =', sum(slot_open.values()),
      '| unique open hanzi =', len(slot_open),
      '| other status rows =', sum(slot_other.values()))

ph_set = set(ph_count)
open_set = set(slot_open)
print('\n== Placeholder trong bản dịch nhưng KHÔNG có slot open:')
for s in sorted(ph_set - open_set):
    print('  ', s, 'x', ph_count[s], '| other-status:', slot_other.get(s, 0))
print('\n== Slot open nhưng KHÔNG có placeholder trong bản dịch:')
for s in sorted(open_set - ph_set):
    print('  ', s, 'x', slot_open[s])
print('\n== Số lần xuất hiện: placeholder vs slot open (chỉ các chuỗi chung):')
for s in sorted(ph_set & open_set):
    if ph_count[s] != slot_open[s]:
        print('  ', s, 'ph=', ph_count[s], 'slot=', slot_open[s])
print('\nPlaceholder unique trùng slot:', len(ph_set & open_set),
      '/ placeholder unique:', len(ph_set), '/ slot unique:', len(open_set))

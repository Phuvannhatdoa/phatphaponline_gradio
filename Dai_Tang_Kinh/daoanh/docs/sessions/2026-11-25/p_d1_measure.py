"""CHỈ ĐỌC (mode=ro): đo số tên Hán và số ID cần duyệt cho bước P-D1.
Không ghi gì vào DB."""
import sqlite3
import sys
from collections import defaultdict

c = sqlite3.connect(f'file:{sys.argv[1]}?mode=ro', uri=True)

cols = [r[1] for r in c.execute("PRAGMA table_info(pending_name_slots)")]
print('pending_name_slots columns:', cols)

print('slots by status:', c.execute(
    "SELECT status, COUNT(*) FROM pending_name_slots GROUP BY status").fetchall())

rows = c.execute(
    "SELECT source_hanzi, person_id FROM pending_name_slots WHERE status='open'"
).fetchall()
print('open slots:', len(rows))

by_name = defaultdict(set)
for hz, pid in rows:
    by_name[hz].add(pid)

print('unique open Hán names:', len(by_name))
buckets = defaultdict(int)
for hz, ids in by_name.items():
    n = len(ids)
    key = '1' if n == 1 else ('2-4' if n <= 4 else ('5-19' if n <= 19 else '20+'))
    buckets[key] += 1
print('names by number of distinct IDs:', dict(buckets))

top = sorted(by_name.items(), key=lambda kv: -len(kv[1]))[:20]
print('top 20 names (Hán, số ID):')
for hz, ids in top:
    print(' ', hz, len(ids))

ids_all = {pid for _, pid in rows}
print('distinct IDs with open slots:', len(ids_all))
print('distinct IDs starting with A:', sum(1 for p in ids_all if (p or '').startswith('A')))

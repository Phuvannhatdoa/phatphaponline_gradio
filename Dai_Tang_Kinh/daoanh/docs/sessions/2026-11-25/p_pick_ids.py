"""CHỈ ĐỌC: chọn 2 ID người (có bio, chưa có bản dịch hợp lệ, bio không gaiji).
Ưu tiên 1 ID có tên đã duyệt trong bio (test khối P-A1) và 1 ID không có (đối chứng)."""
import re
import sqlite3
import sys

WT = sys.argv[1]
c = sqlite3.connect(f'file:{sys.argv[2]}?mode=ro', uri=True)
c.row_factory = sqlite3.Row
sys.path.insert(0, WT)
from dila_name_prompt import candidate_hanzi  # noqa: E402
from pending_name_resolver import approved_names  # noqa: E402

GAIJI = re.compile(r'\[[^\[\]]{1,12}/[^\[\]]{1,12}\]')
known = [r[0] for r in c.execute(
    "SELECT DISTINCT name_zh FROM people WHERE name_zh IS NOT NULL AND name_vi IS NOT NULL "
    "AND name_vi != '' UNION SELECT DISTINCT name_zh FROM namevi_map_places "
    "WHERE vn_name_status='reviewed' AND name_zh IS NOT NULL AND name_vi IS NOT NULL "
    "AND name_vi != ''").fetchall()]
rows = c.execute(
    "SELECT p.id, p.name_zh, p.bio FROM people p WHERE LENGTH(COALESCE(p.bio,'')) > 0"
    " AND NOT EXISTS (SELECT 1 FROM translation_cache t WHERE t.entity_id = p.id"
    " AND t.source_type = 'dila_card' AND t.status != 'invalidated')"
    " ORDER BY p.id LIMIT 300").fetchall()
with_names, without = [], []
for r in rows:
    src = (r['name_zh'] or '') + ' ' + (r['bio'] or '')
    if GAIJI.search(src):
        continue
    cands = candidate_hanzi(src, known)
    appr, _ = approved_names(c, cands)
    entry = (r['id'], len(appr), len(src))
    (with_names if appr else without).append(entry)
print('có tên đã duyệt trong bio (id, số tên, độ dài):', with_names[:8])
print('không có (id, 0, độ dài):', without[:8])

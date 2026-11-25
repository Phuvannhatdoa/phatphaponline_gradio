"""CHỈ ĐỌC: kiểm P-A1 trên nguồn thật của A000114 — liệt kê tên đã duyệt sẽ vào khối prompt.
Dùng đúng hàm của app (_dila_approved_in_source logic) qua pending_name_resolver + dila_name_prompt."""
import json
import sqlite3
import sys

WT = sys.argv[1]
DB = sys.argv[2]
sys.path.insert(0, WT)
from dila_name_prompt import candidate_hanzi, render_approved_block  # noqa: E402
from pending_name_resolver import approved_names  # noqa: E402

c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
c.row_factory = sqlite3.Row

data = json.load(open(sys.argv[3], encoding='utf-8-sig'))
# Nguồn: lấy bio Hán từ DB (people.bio) như luồng thật, không từ bản dịch
PID = sys.argv[4] if len(sys.argv) > 4 else 'A000114'
p = c.execute("SELECT name_zh, bio FROM people WHERE id=?", (PID,)).fetchone()
src = (p['name_zh'] or '') + ' ' + (p['bio'] or '')

known = [r[0] for r in c.execute(
    "SELECT DISTINCT name_zh FROM people WHERE name_zh IS NOT NULL AND name_vi IS NOT NULL "
    "AND name_vi != '' UNION SELECT DISTINCT name_zh FROM namevi_map_places "
    "WHERE vn_name_status='reviewed' AND name_zh IS NOT NULL AND name_vi IS NOT NULL "
    "AND name_vi != ''").fetchall()]
cands = candidate_hanzi(src, known)
approved, refs = approved_names(c, cands)
print('nguồn A000114 chars:', len(src))
print('known names in DB (approved-capable):', len(known))
print('candidates present in source:', len(cands))
print('approved (một nghĩa duy nhất):', len(approved))
for h, v in sorted(approved.items()):
    print('  ', h, '→', v, '|', refs[h])
print('\n--- Khối prompt sẽ thêm (trước loại trừ relations/địa danh đã có khối khác):')
print(render_approved_block(approved))

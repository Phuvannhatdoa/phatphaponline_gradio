"""CHỈ ĐỌC (mô phỏng dry-run P4 cho A000156): slot nào có tên đã duyệt, còn slot nào mở.
Không ghi DB. Logic bám pending_name_resolver.resolve_pending_names."""
import sqlite3
import sys

WT, DB, PID = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, WT)
from pending_name_resolver import approved_names  # noqa: E402

c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
c.row_factory = sqlite3.Row
rows = c.execute(
    "SELECT slot_id, person_id, source_hanzi, status FROM pending_name_slots"
    " WHERE person_id=? ORDER BY status, source_hanzi", (PID,)).fetchall()
open_h = sorted({r['source_hanzi'] for r in rows if r['status'] == 'open'})
approved, refs = approved_names(c, open_h)
print('slots của', PID, ':', len(rows), '| open hanzi:', len(open_h))
print('đã duyệt (sẽ được nạp):', {h: approved[h] for h in open_h if h in approved})
still = [h for h in open_h if h not in approved]
print('vẫn mở (chưa duyệt):', len(still), still)
print('P4 sẽ PROMOTE người này?', 'CÓ' if not still else 'KHÔNG — rơi vào kept_draft, không điền gì')
d = c.execute(
    "SELECT id, identity_status FROM translation_cache WHERE entity_id=? AND source_type='dila_card'"
    " AND status='auto' AND identity_status='review_required' ORDER BY id DESC LIMIT 1", (PID,)).fetchone()
print('bản nháp review_required:', dict(d) if d else None)

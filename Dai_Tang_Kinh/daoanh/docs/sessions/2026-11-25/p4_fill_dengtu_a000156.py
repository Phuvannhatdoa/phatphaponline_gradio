"""GHI (Admin duyệt cách 1): điền riêng cụm 等慈 → Đẳng Từ trong bản nháp của A000156.

- Sao lưu hàng translation_cache và slot TRƯỚC khi ghi (JSON, E:).
- Chỉ đổi translated_text (thay [[N:等慈]]) và đánh slot 等慈 = resolved.
- KHÔNG đổi identity_status (còn placeholder khác → vẫn review_required). Không gọi Codex.
- Kiểm tra lại sau ghi bằng truy vấn chỉ đọc trong cùng script.
"""
import datetime
import json
import sqlite3
import sys

WT, DB, BACKUP = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, WT)
from pending_name_resolver import approved_names, render_vi  # noqa: E402

PID, HAN, DRAFT_ID = 'A000156', '等慈', 2274

conn = sqlite3.connect(DB, timeout=10)
conn.row_factory = sqlite3.Row

draft = conn.execute(
    "SELECT * FROM translation_cache WHERE id=? AND entity_id=? AND source_type='dila_card'"
    " AND status='auto' AND identity_status='review_required'", (DRAFT_ID, PID)).fetchone()
assert draft is not None, 'bản nháp 2274 không còn ở trạng thái review_required'
slots = conn.execute(
    "SELECT * FROM pending_name_slots WHERE person_id=? AND source_hanzi=? AND status='open'",
    (PID, HAN)).fetchall()
assert len(slots) == 1, f'số slot mở của {HAN} = {len(slots)}, kỳ vọng 1'

approved, refs = approved_names(conn, [HAN])
assert approved.get(HAN) == 'Đẳng Từ', f'tên duyệt của {HAN} = {approved.get(HAN)!r}'

# 1) Sao lưu trước khi ghi
with open(BACKUP, 'w', encoding='utf-8') as f:
    json.dump({'translation_cache': dict(draft), 'pending_name_slots': [dict(s) for s in slots]},
              f, ensure_ascii=False, indent=2)
print('đã sao lưu:', BACKUP)

old_text = draft['translated_text']
ph_before = old_text.count('[[N:' + HAN + ']]')
rendered = render_vi(json.loads(old_text), {HAN: approved[HAN]})
new_text = json.dumps(rendered, ensure_ascii=False)
ph_after = new_text.count('[[N:' + HAN + ']]')
print(f'placeholder {HAN}: trước={ph_before} sau={ph_after}')
assert ph_before > 0 and ph_after == 0, 'thay thế không đúng kỳ vọng'

# 2) Ghi trong một giao dịch
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
conn.execute("UPDATE translation_cache SET translated_text=?, updated_at=? WHERE id=?",
             (new_text, now, DRAFT_ID))
conn.execute(
    "UPDATE pending_name_slots SET status='resolved', resolved_vi=?, resolved_ref=?, resolved_at=?"
    " WHERE person_id=? AND source_hanzi=? AND status='open'",
    (approved[HAN], refs[HAN], now, PID, HAN))
conn.commit()

# 3) Kiểm tra lại
chk = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
chk.row_factory = sqlite3.Row
d = chk.execute("SELECT identity_status, status, translated_text FROM translation_cache WHERE id=?",
                (DRAFT_ID,)).fetchone()
print('bản nháp sau ghi: identity_status =', d['identity_status'], '| status =', d['status'])
print('  còn [[N:等慈]]:', d['translated_text'].count('[[N:' + HAN + ']]'), '| có "Đẳng Từ":',
      'Đẳng Từ' in d['translated_text'])
print('  tổng placeholder còn lại:', d['translated_text'].count('[[N:'))
s = chk.execute("SELECT status, resolved_vi, resolved_ref FROM pending_name_slots"
                " WHERE person_id=? AND source_hanzi=?", (PID, HAN)).fetchall()
print('  slot', HAN, ':', [dict(x) for x in s])
open_left = chk.execute("SELECT COUNT(*) FROM pending_name_slots WHERE person_id=? AND status='open'",
                        (PID,)).fetchone()[0]
print('  slot open còn lại của A000156:', open_left)

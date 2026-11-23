"""P4 — sổ tên treo và nạp lại khi tên đã được xác nhận (KHÔNG gọi LLM).

Kế hoạch: docs/plans/pending-name-deferred-translation-plan.md §3.3–§3.4.

- open_slots: ghi sổ khi bản nháp có placeholder (P3 trước đây chưa ghi sổ).
- approved_names: tên đã duyệt cho từng cụm Hán, từ 2 nguồn Admin chỉ định:
    * people.name_vi (tab dila_person_index), và
    * namevi_map_places.name_vi với vn_name_status='reviewed' (tab dila_index).
  Một cụm Hán chỉ được coi là đã duyệt khi MỌI nguồn có giá trị đều cho cùng một tên Việt.
  Nguồn xung đột → bỏ qua, không chọn bừa.
- resolve_pending_names: thay placeholder bằng tên đã duyệt trong bản nháp; kiểm lại bằng
  cổng T166 (do app truyền vào); chỉ nâng lên 'pass' khi kiểm lại đạt. Có dry_run.

Module này KHÔNG import app. Hàm kiểm lại (recheck) và kết nối DB do app cung cấp.
"""
import json
import re
from datetime import datetime

from pending_name_placeholder import collect_placeholders
from pending_name_schema import ensure_pending_name_table

_PH_CHUNK = 500


def _now():
    return datetime.now().isoformat()


def open_slots(conn, person_id, hanzi_list, now=None):
    """Ghi sổ cho các cụm Hán còn treo của một người. Không trùng: bỏ qua nếu đã có slot open."""
    ensure_pending_name_table(conn)
    now = now or _now()
    added = 0
    for han in dict.fromkeys(hanzi_list or []):  # giữ thứ tự, bỏ trùng
        exists = conn.execute(
            "SELECT 1 FROM pending_name_slots WHERE person_id=? AND source_hanzi=? AND status='open'",
            (person_id, han)).fetchone()
        if exists:
            continue
        conn.execute(
            "INSERT INTO pending_name_slots (person_id, source_hanzi, status, created_at)"
            " VALUES (?, ?, 'open', ?)", (person_id, han, now))
        added += 1
    return added


def approved_names(conn, hanzi_list):
    """{hán: tên_việt} chỉ cho các cụm có đúng MỘT tên Việt trong mọi nguồn đã duyệt."""
    result, refs = {}, {}
    for han in dict.fromkeys(hanzi_list or []):
        if not han:
            continue
        candidates = {}
        for r in conn.execute(
                "SELECT id, name_vi FROM people WHERE name_zh=? AND name_vi IS NOT NULL AND name_vi != ''",
                (han,)):
            candidates.setdefault(r['name_vi'], f"people:{r['id']}")
        for r in conn.execute(
                "SELECT id, name_vi FROM namevi_map_places WHERE name_zh=? AND vn_name_status='reviewed'"
                " AND name_vi IS NOT NULL AND name_vi != ''", (han,)):
            candidates.setdefault(r['name_vi'], f"namevi_map_places:{r['id']}")
        if len(candidates) == 1:
            vi, ref = next(iter(candidates.items()))
            result[han] = vi
            refs[han] = ref
    return result, refs


def render_vi(node, resolved):
    """Thay placeholder [[N:Hán]] bằng tên đã duyệt trong resolved. Cụm chưa duyệt giữ nguyên."""
    pat = re.compile(r'\[\[N:([㐀-䶿一-鿿豈-﫿\U00020000-\U0002ebef]+)\]\]')

    def _sub(m):
        han = m.group(1)
        return resolved[han] if resolved.get(han) else m.group(0)

    if isinstance(node, str):
        return pat.sub(_sub, node)
    if isinstance(node, dict):
        return {k: render_vi(v, resolved) for k, v in node.items()}
    if isinstance(node, list):
        return [render_vi(v, resolved) for v in node]
    return node


def _draft_row(conn, person_id):
    return conn.execute(
        "SELECT id, translated_text FROM translation_cache"
        " WHERE entity_id=? AND source_type='dila_card' AND status='auto'"
        " AND identity_status='review_required' ORDER BY id DESC LIMIT 1",
        (person_id,)).fetchone()


def resolve_pending_names(conn, recheck, dry_run=True):
    """Nạp tên đã duyệt vào các bản nháp còn treo.

    recheck(person_id, vi_json) -> dict t166 (identity_status, identity_issues, identity_lock_hash).
    dry_run=True: chỉ báo cáo, không ghi gì. Trả dict báo cáo.
    """
    ensure_pending_name_table(conn)
    open_rows = conn.execute(
        "SELECT slot_id, person_id, source_hanzi FROM pending_name_slots WHERE status='open'").fetchall()
    hanzi = sorted({r['source_hanzi'] for r in open_rows})
    approved, refs = approved_names(conn, hanzi)
    report = {'open_slots': len(open_rows), 'approved_hanzi': approved,
              'promoted': [], 'kept_draft': [], 'recheck_failed': [], 'stale': [], 'dry_run': dry_run}

    persons = sorted({r['person_id'] for r in open_rows})
    now = _now()
    for pid in persons:
        # Các cụm của người này vừa được duyệt
        mine = [r['source_hanzi'] for r in open_rows if r['person_id'] == pid]
        newly = [h for h in mine if h in approved]
        if not newly:
            continue
        still_open = [h for h in mine if h not in approved]
        draft = _draft_row(conn, pid)
        if draft is None:
            report['stale'].append(pid)
            if not dry_run:
                conn.execute("UPDATE pending_name_slots SET status='stale', resolved_at=?"
                             " WHERE person_id=? AND status='open'", (now, pid))
            continue
        if still_open:
            # Chưa render: slot giữ 'open' để bản nháp và sổ luôn khớp nhau.
            report['kept_draft'].append({'person_id': pid, 'still_open': still_open})
            continue

        # Mọi cụm của người này đã duyệt → render lại và kiểm lại
        resolved_all = {r['source_hanzi']: r['resolved_vi'] for r in conn.execute(
            "SELECT source_hanzi, resolved_vi FROM pending_name_slots"
            " WHERE person_id=? AND status='resolved'", (pid,))}
        resolved_all.update({h: approved[h] for h in newly})
        try:
            vi = json.loads(draft['translated_text'])
        except Exception:
            report['recheck_failed'].append({'person_id': pid, 'reason': 'json'})
            continue
        rendered = render_vi(vi, resolved_all)
        rendered_json = json.dumps(rendered, ensure_ascii=False)
        t166 = recheck(pid, rendered_json)
        if t166.get('identity_status') != 'pass':
            # Kiểm lại không đạt: giữ nguyên bản nháp và slot 'open', báo để Admin xem.
            report['recheck_failed'].append({'person_id': pid, 'status': t166.get('identity_status')})
            continue
        report['promoted'].append(pid)
        if not dry_run:
            _mark_resolved(conn, pid, newly, approved, refs, now)
            conn.execute(
                "UPDATE translation_cache SET translated_text=?, identity_status='pass',"
                " identity_issues=?, identity_lock_hash=?, updated_at=? WHERE id=?",
                (rendered_json, json.dumps(t166.get('identity_issues') or [], ensure_ascii=False),
                 t166.get('identity_lock_hash'), now, draft['id']))
    if not dry_run:
        conn.commit()
    return report


def _mark_resolved(conn, pid, hanzi_list, approved, refs, now):
    for han in hanzi_list:
        conn.execute(
            "UPDATE pending_name_slots SET status='resolved', resolved_vi=?, resolved_ref=?, resolved_at=?"
            " WHERE person_id=? AND source_hanzi=? AND status='open'",
            (approved[han], refs[han], now, pid, han))


def list_pending_groups(conn):
    """P5 — gom slot 'open' theo cụm Hán để hiển thị cho Admin, kèm tên đã duyệt nếu đã có.
    Trả list dict, nhiều slot nhất lên đầu."""
    ensure_pending_name_table(conn)
    rows = conn.execute(
        "SELECT source_hanzi, person_id, created_at FROM pending_name_slots"
        " WHERE status='open' ORDER BY source_hanzi, created_at").fetchall()
    groups = {}
    for r in rows:
        g = groups.setdefault(r['source_hanzi'], {
            'source_hanzi': r['source_hanzi'], 'slot_count': 0,
            'person_ids': [], 'oldest': r['created_at']})
        g['slot_count'] += 1
        if r['person_id'] not in g['person_ids']:
            g['person_ids'].append(r['person_id'])
    approved, refs = approved_names(conn, list(groups))
    out = []
    for han, g in groups.items():
        g['approved_vi'] = approved.get(han)
        g['approved_ref'] = refs.get(han)
        out.append(g)
    out.sort(key=lambda g: (-g['slot_count'], g['source_hanzi']))
    return out


def backfill_slots(conn, dry_run=True, now=None):
    """Ghi sổ cho các bản nháp dila_card CŨ đang review_required mà còn placeholder trong bản dịch.
    Quét đúng nội dung đã lưu (translated_text), không đoán từ nguồn. Dry-run mặc định.
    Chạy lại nhiều lần an toàn: open_slots không tạo slot trùng."""
    # Dry-run không được ghi: chỉ tạo bảng khi thật sự ghi sổ.
    if not dry_run:
        ensure_pending_name_table(conn)
    rows = conn.execute(
        "SELECT id, entity_id, translated_text FROM translation_cache"
        " WHERE source_type='dila_card' AND status='auto' AND identity_status='review_required'"
        " ORDER BY id").fetchall()
    plan = []
    for r in rows:
        try:
            vi = json.loads(r['translated_text'] or '')
        except Exception:
            continue
        hanzi = list(dict.fromkeys(collect_placeholders(vi)))
        if hanzi:
            plan.append({'cache_id': r['id'], 'person_id': r['entity_id'], 'hanzi': hanzi})
    added = 0
    if not dry_run:
        now = now or _now()
        for item in plan:
            added += open_slots(conn, item['person_id'], item['hanzi'], now=now)
        conn.commit()
    return {'drafts_found': len(plan), 'slots_added': added, 'dry_run': dry_run,
            'plan': plan[:200]}

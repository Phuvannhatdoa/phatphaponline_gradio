"""Tra cứu CHỈ ĐỌC cho các chuỗi Hán đang chờ duyệt (pending_name_slots status=open).

Không ghi DB. Xuất báo cáo Markdown để Admin chọn từ ngữ.

Cách dùng:
  python -X utf8 lookup.py <lineage.db> <report.md>

Trạng thái mỗi chuỗi:
  READY      : đúng 1 đích Việt trong nguồn do người duyệt (tầng human) → Admin chỉ cần xác nhận
  CONFLICT   : ≥2 đích Việt khác nhau trong nguồn human → Admin chọn
  CANDIDATE  : chỉ có ứng viên tầng curated/auto → Admin phải chọn, KHÔNG tự coi là đúng
  NONE       : không có ứng viên trong DB → cần tra nguồn ngoài (DILA/CBETA)
"""
import sqlite3
import sys
from collections import defaultdict

# (bảng, cột Hán, cột Việt, điều kiện, tầng)
# tầng:
#   human   = do người duyệt khoá/xác minh → đủ căn cứ READY
#   curated = bảng tab đã rà nhưng CHƯA có dấu xác minh người (ZQ tự phiên âm có thể nằm đây)
#   auto    = tự động, chỉ làm gợi ý
# CLAUDE.md: mọi tên Việt trong DB do ZQ tạo (confidence 0.5) → KHÔNG coi là xác minh.
SOURCES = [
    ('translation_glossary', 'term_zh', 'term_vi',
     'is_locked=1', 'human'),
    ('vn_person_authority', 'name_zh', 'name_vi',
     "status='verified' AND name_vi IS NOT NULL AND name_vi!=''", 'human'),
    ('person_display_names', 'display_name_zh', 'display_name_vi',
     "display_name_vi IS NOT NULL AND display_name_vi!=''", 'human'),
    ('canonical_decision', 'entity_ref', 'canonical_name_vi',
     "canonical_name_vi IS NOT NULL AND canonical_name_vi!=''", 'human'),
    ('people', 'name_zh', 'name_vi',
     "name_vi IS NOT NULL AND name_vi!=''", 'curated'),
    # Điều kiện khớp export_glossary / glossary_resolver: reviewed HOẶC confidence>=0.8.
    # Ứng viên tự động vẫn được liệt kê để Admin thấy cái đang bị dùng.
    ('namevi_map_places', 'name_zh', 'name_vi',
     "(vn_name_status='reviewed' OR confidence>=0.8) AND name_vi IS NOT NULL AND name_vi!=''", 'curated'),
    ('marcus_reference', 'label', 'label_vi',
     "label_vi IS NOT NULL AND label_vi!='' AND label_vi!=label", 'auto'),
    ('name_vi_map', 'name_zh', 'name_vi_final',
     "name_vi_final IS NOT NULL AND name_vi_final!=''", 'auto'),
    ('doctrine_concept', 'name_zh', 'name_vi',
     "name_vi IS NOT NULL AND name_vi!=''", 'auto'),
    ('cbeta_catalog_vn', 'title_zh', 'title_vi',
     "title_vi IS NOT NULL AND title_vi!=''", 'auto'),
    ('term_glossaries', 'term_zh', 'term_vi',
     "term_vi IS NOT NULL AND term_vi!='' AND term_vi!=term_zh", 'auto'),
]


def lookup_term(c, term):
    """Trả list (bảng, vi, tầng) cho một chuỗi Hán."""
    found = []
    for tbl, zc, vc, cond, tier in SOURCES:
        try:
            rows = c.execute(
                f'SELECT {vc} FROM {tbl} WHERE {zc}=? AND ({cond})', (term,)).fetchall()
        except sqlite3.Error:
            continue  # bảng/cột không tồn tại trong DB này: bỏ qua, không đoán
        for (vi,) in rows:
            found.append((tbl, vi.strip(), tier))
    return found


def classify(found):
    human_vi = {vi for _, vi, t in found if t == 'human'}
    if len(human_vi) == 1:
        return 'READY'
    if len(human_vi) >= 2:
        return 'CONFLICT'
    if found:
        return 'CANDIDATE'   # chỉ có curated/auto: Admin phải chọn, không tự READY
    return 'NONE'


def main():
    db, out = sys.argv[1], sys.argv[2]
    c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)

    groups = c.execute(
        "SELECT source_hanzi, COALESCE(entity_type,''), COUNT(DISTINCT person_id) "
        "FROM pending_name_slots WHERE status='open' "
        "GROUP BY source_hanzi, entity_type ORDER BY 3 DESC, 1").fetchall()

    results = []
    for hz, etype, n_ids in groups:
        found = lookup_term(c, hz)
        results.append((hz, etype, n_ids, classify(found), found))

    counts = defaultdict(int)
    for r in results:
        counts[r[3]] += 1

    lines = ['# Báo cáo tra cứu chuỗi Hán chờ duyệt', '',
             f'- Nguồn: `{db}` (chỉ đọc)',
             f'- Số chuỗi (hàng đợi mở, theo hanzi + loại): {len(results)}',
             '- Phân loại: ' + ', '.join(f'{k}={v}' for k, v in sorted(counts.items())),
             '',
             '| Hán | Loại | Số ID | Trạng thái | Ứng viên (bảng → Việt, đã xác minh?) |',
             '|---|---|---|---|---|']
    for hz, etype, n_ids, status, found in results:
        seen = []
        for t, vi, tier in found:
            item = f'{t}[{tier}] → {vi}'
            if item not in seen:
                seen.append(item)
        cands = '; '.join(seen) or '—'
        lines.append(f'| {hz} | {etype or "—"} | {n_ids} | {status} | {cands} |')
    lines += ['', 'Ghi chú: [human] = người duyệt; [curated] = tab đã rà nhưng chưa có dấu xác minh; '
              '[auto] = tự động. Báo cáo chỉ đề xuất; Admin quyết định và lưu qua tab đã có.']

    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', out, dict(counts))


if __name__ == '__main__':
    main()

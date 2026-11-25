"""Kiểm tra CHỈ ĐỌC một rule đề xuất trước khi Admin phê chuẩn (dùng chung cho nút
"Check Hán Văn" trên admin/translation_rules.html, endpoint approve, và skill
han-van-phat-hoc-tra-cuu).

Mẫu rule có hiệu lực ép thuật ngữ (glossary_resolver Priority 13): "Việt (漢字) là ...".

Kết quả check_rule():
  status:
    PASS                 : đúng mẫu, không xung đột, đích trùng nguồn human (hoặc chưa có nguồn human)
    BAD_FORMAT           : không đúng mẫu → sẽ KHÔNG được ép dù đã duyệt  → CHẶN duyệt
    CONFLICT_ACTIVE      : đã có rule active cùng chuỗi Hán nhưng khác nghĩa → CHẶN duyệt
    CONFLICT_HUMAN       : nguồn human đã có đích khác (hoặc ≥2 đích) → CHẶN duyệt
    NO_HUMAN_EVIDENCE    : chưa có nguồn human nào cho chuỗi này → CẢNH BÁO, Admin quyết
  blocking: True nếu status thuộc nhóm CHẶN.
"""
import importlib.util
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
_LOOKUP_PATH = os.path.join(_HERE, '.claude', 'skills', 'han-van-phat-hoc-tra-cuu',
                            'scripts', 'lookup.py')

_spec = importlib.util.spec_from_file_location('han_van_lookup', _LOOKUP_PATH)
_lookup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_lookup)

_CJK = re.compile('[㐀-䶿一-鿿豈-﫿\U00020000-\U0002a6df]')
# "Việt (漢字) là ..." — vế Việt là chuỗi không có ngoặc, vế Hán nằm trong ngoặc tròn
_RULE_RE = re.compile(r'^\s*([^()（）]+?)\s*[(（]([^()（）]+)[)）]\s*là\b')

BLOCKING = {'BAD_FORMAT', 'CONFLICT_ACTIVE', 'CONFLICT_HUMAN'}


def parse_rule(rule_text):
    """Trả (vi, zh) nếu đúng mẫu, ngược lại None."""
    m = _RULE_RE.match(rule_text or '')
    if not m:
        return None
    vi, zh = m.group(1).strip(), m.group(2).strip()
    if not vi or not zh or not _CJK.search(zh):
        return None
    return vi, zh


def _norm(s):
    return re.sub(r'\s+', ' ', (s or '').strip()).casefold()


def check_rule(conn, rule_text, rule_id=None):
    parsed = parse_rule(rule_text)
    if parsed is None:
        return {'status': 'BAD_FORMAT', 'blocking': True, 'vi': None, 'zh': None,
                'reasons': ['Không đúng mẫu "Việt (漢字) là ..." — rule sẽ không được ép'],
                'candidates': []}
    vi, zh = parsed

    reasons = []
    status = 'PASS'

    # 1) Rule active khác cùng chuỗi Hán nhưng khác nghĩa
    try:
        rows = conn.execute(
            "SELECT id, rule_code, rule_text FROM translation_rules "
            "WHERE status='active' AND rule_text LIKE ? AND id IS NOT ?",
            (f'%({zh})%', rule_id)).fetchall()
    except Exception:
        rows = []
    for r in rows:
        p = parse_rule(r[2])
        if p and p[1] == zh and _norm(p[0]) != _norm(vi):
            status = 'CONFLICT_ACTIVE'
            reasons.append(f'Rule active [{r[1]}] đã ép {zh} → {p[0]}')

    # 2) Nguồn human cho cùng chuỗi Hán
    found = _lookup.lookup_term(conn, zh)
    candidates = [{'source': t, 'vi': v, 'tier': tier} for t, v, tier in found]
    human_vi = {_norm(v) for t, v, tier in found if tier == 'human'}
    if status == 'PASS':
        if len(human_vi) >= 2:
            status = 'CONFLICT_HUMAN'
            reasons.append(f'Nguồn human có ≥2 đích khác nhau cho {zh}')
        elif len(human_vi) == 1 and _norm(vi) not in human_vi:
            status = 'CONFLICT_HUMAN'
            human_v = next(v for t, v, tier in found if tier == 'human')
            reasons.append(f'Nguồn human ghi {zh} → {human_v}, khác đề xuất {vi}')
        elif not human_vi:
            status = 'NO_HUMAN_EVIDENCE'
            reasons.append(f'Chưa có nguồn human cho {zh}; chỉ có {len(found)} ứng viên tầng curated/auto')

    return {'status': status, 'blocking': status in BLOCKING, 'vi': vi, 'zh': zh,
            'reasons': reasons, 'candidates': candidates}

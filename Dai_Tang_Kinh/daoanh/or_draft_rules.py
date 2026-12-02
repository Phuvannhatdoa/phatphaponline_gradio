"""Luật THUẦN cho luồng OpenRouter dịch nháp (T531, bước 1). Không DB, không mạng.

Quy tắc (plan docs/plans/T531-openrouter-draft-flagged-terms.md):
- OpenRouter chỉ dịch nháp và đề xuất phiên âm. Nó không quyết tên riêng.
- Thuật ngữ có Hán KHỚP CHÍNH XÁC một dòng glossary ĐÃ XÁC MINH → dùng âm Việt đó, KHÔNG highlight.
- Hán chưa có trong glossary đã xác minh → đánh dấu 'flag' (Admin phải xác minh).
- Hán có ≥2 âm Việt đã xác minh khác nhau → 'ambiguous' (không tự chọn, Admin quyết).
- Chỉ dòng glossary có trạng thái đã xác minh mới được tính. Nguồn LLM (codex_*) không bao giờ là căn cứ.
"""

import hashlib
import json
import re
import unicodedata


VERIFIED = 'verified'
FLAG = 'flag'
AMBIGUOUS = 'ambiguous'


PROMPT_VERSION = 't531-draft-v1'

# R8: trạng thái neo lỗi vào nguồn
ANCHOR_VERIFIED = 'verified'
ANCHOR_UNVERIFIED = 'unverified'

# R9: trạng thái từng bước kiểm chứng
STEP_DONE = 'done'
STEP_FAILED = 'failed'
STEP_NOT_RUN = 'not_run'


_RARE_CHAR = None


def sha256_text(s):
    return hashlib.sha256((s or '').encode('utf-8')).hexdigest()


def provenance(prompt, requested_model, source_text, rules_text, glossary_rows):
    """Metadata của MỘT lượt gọi. Không tự suy đoán: provider và model trả về ghi 'unknown'
    khi adapter chưa trả các trường đó (openrouter_client.chat chỉ trả model yêu cầu)."""
    gloss = '\n'.join(sorted(f'{a}\x1f{b}' for a, b in (glossary_rows or [])))
    return {
        'prompt_version': PROMPT_VERSION,
        'prompt_sha256': sha256_text(prompt),
        'requested_model': requested_model,
        'returned_model': 'unknown',
        'provider': 'unknown',
        'reasoning_param': 'unset',
        'glossary_sha256': sha256_text(gloss),
        'rules_sha256': sha256_text(rules_text),
        'source_sha256': sha256_text(source_text),
        'term_scan': 'glossary_and_model_only',  # không phải quét độc lập toàn nguyên văn
    }


def _spans_all(text, needle):
    """Mọi vị trí khớp của needle trong text, CHO PHÉP chồng lấn (dùng để kiểm bao phủ R6)."""
    spans = []
    i = 0
    while True:
        idx = text.find(needle, i)
        if idx < 0:
            break
        spans.append((idx, idx + len(needle)))
        i = idx + 1
    return spans


def _longer_candidates_of(han, pool):
    """Các cụm dài hơn han và chứa han (trong pool all_terms_source)."""
    return [c for c in pool if c != han and len(c) > len(han) and han in c]


def _covered_by_longer(source_text, han, start, end, longer):
    """R6: lần xuất hiện [start, end) của han có nằm trong span của một cụm dài hơn xuất hiện
    trong nguồn không. Cụm không cần đã duyệt; chỉ cần khớp nguyên văn trong nguồn."""
    for cand in longer:
        for cs, ce in _spans_all(source_text, cand):
            if cs <= start and end <= ce:
                return True
    return False


def classify_terms(terms, verified_glossary, all_terms_source=None, source_text=None, unlocated=None):
    """Phân loại thuật ngữ Hán theo glossary đã xác minh.

    terms: iterable Hán (chuỗi).
    verified_glossary: {han: set(âm Việt đã xác minh)}.
    all_terms_source: LIST các Hán có thể là cụm dài hơn chứa thuật ngữ (không cần đã duyệt).
    source_text: nguồn Hán gốc (không bắt buộc). Khi có:
      - mỗi lần xuất hiện của Hán (quét bằng scan_source_han) được xét riêng: lần nằm trong span
        của một cụm dài hơn trong all_terms_source → status 'ambiguous'; lần đứng riêng → 'verified';
      - Hán một âm chỉ vào 'ambiguous' toàn cục khi KHÔNG còn lần đứng riêng nào;
        còn lần đứng riêng thì giữ 'verified' toàn cục;
      - Hán có ≥2 âm đã xác minh luôn vào 'ambiguous' toàn cục, mọi lần đều 'ambiguous'.
      - 'occurrences' chỉ liệt kê Hán có âm đã xác minh (status verified|ambiguous).
        Hán chưa có âm (flag) không có dòng occurrences.
    Khi KHÔNG có source_text: giữ hành vi cũ. Hán một âm mà có cụm dài hơn chứa nó trong
      all_terms_source → 'ambiguous' toàn cục (không kiểm được vị trí nên không xét từng lần).
    unlocated: danh sách âm không khớp đúng biên trong bản nháp (từ highlight_draft_detailed).
      Có phần tử thì not_clean = True. Mặc định None: không đổi hành vi cũ.

    Trả dict:
      'verified':    {han: vi}
      'ambiguous':   {han: [vi, ...]}     (không tự chọn, Admin quyết)
      'flag':        [han, ...]           (thứ tự xuất hiện, không trùng)
      'not_clean':   True khi còn flag, ambiguous hoặc unlocated
      'occurrences': [{han, start, end, occurrence, status}] (rỗng khi không có source_text)

    Hàm này KHÔNG gọi DB, không có mạng.
    """
    verified_glossary = verified_glossary or {}
    pool = [t.strip() for t in (all_terms_source or []) if t and t.strip()]
    out = {'verified': {}, 'ambiguous': {}, 'flag': [], 'not_clean': False, 'occurrences': []}
    seen = set()

    for raw in terms or []:
        han = (raw or '').strip()
        if not han or han in seen:
            continue
        seen.add(han)
        vis = sorted({(v or '').strip() for v in verified_glossary.get(han, set()) if (v or '').strip()})
        if not vis:
            out['flag'].append(han)
            continue

        longer = _longer_candidates_of(han, pool)
        if source_text:
            spans = scan_source_han(source_text, han)
            covered = []
            for s_start, s_end, _h, s_occ in spans:
                # Hán nhiều âm: mọi lần đều ambiguous. Hán một âm: xét theo từng lần.
                is_cov = len(vis) >= 2 or _covered_by_longer(source_text, han, s_start, s_end, longer)
                covered.append(is_cov)
                out['occurrences'].append({
                    'han': han,
                    'start': s_start,
                    'end': s_end,
                    'occurrence': s_occ,
                    'status': AMBIGUOUS if is_cov else VERIFIED,
                })
            if len(vis) >= 2:
                out['ambiguous'][han] = vis
            elif spans and all(covered):
                # Mọi lần đều nằm trong cụm dài hơn → không còn lần đứng riêng nào
                out['ambiguous'][han] = vis
            else:
                out['verified'][han] = vis[0]
        else:
            if len(vis) >= 2 or longer:
                out['ambiguous'][han] = vis
            else:
                out['verified'][han] = vis[0]

    # R4: not_clean khi còn flag, ambiguous, hoặc có unlocated (chỉ khi truyền tham số)
    # QA-2: BẤT KỲ lần xuất hiện ambiguous nào cũng làm not_clean, kể cả khi Hán vẫn verified
    # toàn cục nhờ một lần đứng riêng.
    mixed = any(o['status'] == AMBIGUOUS for o in out['occurrences'])
    out['not_clean'] = bool(out['flag'] or out['ambiguous'] or unlocated or mixed)
    return out


_MARK_RE = re.compile(r'\[\?.*?\]', re.S)


def _marker_overlap(text, idx, span_len):
    """QA-4: marker [?...] đã có trong text chồng lấn đoạn [idx, idx+span_len), hoặc None."""
    for m in _MARK_RE.finditer(text):
        if m.start() < idx + span_len and idx < m.end():
            return m
    return None


def _is_vietnamese_boundary(t, pos, span_len):
    """R11: True khi t[pos:pos+span_len] không dính liền chữ/số/dấu kề bên.

    Ký tự liền trước và liền sau không được thuộc nhóm L, N hoặc M (unicodedata.category).
    Chỉ dùng cho chữ Việt trong nháp; KHÔNG dùng cho Hán (xem scan_source_han).
    Không chuẩn hóa NFC, không đổi offset. Giới hạn NFD đã biết: vi NFC không tìm thấy
    trong bản NFD (coi là unlocated); dấu tổ hợp (Mn) kề biên làm khớp không đạt biên."""
    if span_len <= 0 or pos < 0 or pos + span_len > len(t):
        return False
    if pos > 0 and unicodedata.category(t[pos - 1])[0] in ('L', 'N', 'M'):
        return False
    after_pos = pos + span_len
    if after_pos < len(t) and unicodedata.category(t[after_pos])[0] in ('L', 'N', 'M'):
        return False
    return True


_CITATION_RE = re.compile(r'\([^()]*\)')


def _in_citation(text, idx, n):
    """Khớp nằm trong ngoặc trích dẫn có chữ số (số trang, số tờ, mã kinh) thì không đánh dấu."""
    for m in _CITATION_RE.finditer(text):
        if m.start() <= idx and idx + n <= m.end() and re.search(r'\d', m.group(0)):
            return True
    return False


def glossary_violations(draft_text, verified):
    """Glossary ĐÃ KHÓA mà bản nháp không dùng âm đã khóa: [{han, vi}]. Chỉ kiểm, không sửa."""
    text = (draft_text or '').lower()
    out = []
    for han, vi in (verified or {}).items():
        if not isinstance(vi, str):
            continue
        v = vi.strip()
        if v and v.lower() not in text:
            out.append({'han': han, 'vi': v})
    return out


def highlight_draft_detailed(draft_text, flagged_pairs):
    """Đánh dấu phiên âm chưa xác minh trong bản nháp - chi tiết.

    flagged_pairs: [(han, vi_đề_xuất), ...]. Thay MỖI lần xuất hiện ĐÚNG BIÊN của vi bằng
    '[?vi]' (để Admin thấy mọi chỗ cần kiểm). Trả (text_đã_đánh_dấu,
    số_chỗ_đánh_dấu, unlocated_flags).

    - Mỗi lần khớp vi phải qua _is_vietnamese_boundary (R11). Khớp không đạt biên bị bỏ qua.
    - vi không có lần khớp đạt biên nào → vào unlocated_flags (mỗi vi một lần).
    - Không tự thêm phiên âm nào.
    """
    text = draft_text or ''
    count = 0
    unlocated_flags = []
    seen_unlocated = set()

    for _han, vi in flagged_pairs or []:
        vi = (vi or '').strip()
        if not vi:
            continue
        vi_key = vi.lower()
        found_valid = False
        start = 0
        while True:
            idx = text.find(vi, start)
            if idx < 0:
                break
            if _in_citation(text, idx, len(vi)):
                start = idx + len(vi)
                continue
            overlap = _marker_overlap(text, idx, len(vi))
            if overlap is not None:
                # QA-4: không đánh dấu bên trong marker có sẵn. Nếu chính marker của vi này
                # đã bao đúng khớp (cặp trùng vi), coi là đã định vị; các trường hợp khác bỏ qua.
                if overlap.group(0) == '[?' + vi + ']' and overlap.start() == idx - 2:
                    found_valid = True
                start = idx + len(vi)
            elif _is_vietnamese_boundary(text, idx, len(vi)):
                marker = '[?' + vi + ']'
                text = text[:idx] + marker + text[idx + len(vi):]
                count += 1
                found_valid = True
                # Đặt start sau marker để không khớp lại vi bên trong [?vi]
                start = idx + len(marker)
            else:
                # Khớp dính liền chữ: không đánh dấu, tiếp tục tìm sau khớp này
                start = idx + len(vi)
        if not found_valid and vi_key not in seen_unlocated:
            unlocated_flags.append(vi)
            seen_unlocated.add(vi_key)
    return text, count, unlocated_flags


def highlight_draft(draft_text, flagged_pairs):
    """Đánh dấu phiên âm chưa xác minh trong bản nháp.

    flagged_pairs: [(han, vi_đề_xuất), ...]. Thay MỖI lần xuất hiện của vi bằng
    '[?vi]' (để Admin thấy mọi chỗ cần kiểm). Trả (text_đã_đánh_dấu,
    số_chỗ_đánh_dấu).

    Hàm này gọi highlight_draft_detailed và bỏ unlocated_flags để duy trì
    tương thích ngược với app.py (dòng 24542 unpack 2 phần tử)."""
    text, count, _ = highlight_draft_detailed(draft_text, flagged_pairs)
    return text, count


def source_rare_chars(source_text):
    """Ký tự hiếm trong NGUỒN có thể là dị thể/chữ khắc sai.

    Theo A12: CJK Extensions including U+3400 KHÔNG bị chặn (cho qua quét như mọi Hán khác).
    Chỉ chặn BMP PUA U+E000–F8FF (thiếu bảng ánh xạ) và gaiji.

    Trả list ký tự duy nhất, sắp xếp. Có ký tự nào thì KHÔNG gửi model (giữ cho Admin xác nhận)."""
    global _RARE_CHAR
    if _RARE_CHAR is None:
        # Chỉ chặn BMP PUA U+E000–F8FF, không chặn CJK Ext A (từ U+3400) hay các extension khác
        _RARE_CHAR = re.compile('[\\uE000-\\uF8FF]')
    return sorted(set(_RARE_CHAR.findall(source_text or '')))


def find_glossary_hits(source_text, glossary_rows):
    """Tìm các dòng glossary có Hán xuất hiện nguyên văn trong nguồn.

    glossary_rows: iterable (term_zh, term_vi) — CHÍ ONLY truyền dòng đã xác minh (is_locked=1).
    Trả {han: set(vi)}. Không khớp lỏng, không suy đoán."""
    text = source_text or ''
    hits = {}
    for zh, vi in glossary_rows or []:
        zh = (zh or '').strip()
        vi = (vi or '').strip()
        if zh and vi and zh in text:
            hits.setdefault(zh, set()).add(vi)
    return hits


def scan_source_han(source_text, han):
    """Quét Hán chính xác trên văn bản nguồn - thuần túy, không DB, không mạng.

    Trả danh sách span (start, end, han, occurrence) cho tất cả lần xuất hiện của han.

    - start: vị trí bắt đầu (index Unicode), bắt đầu từ 0
    - end: vị trí kết thúc (index Unicode, exclusivity)
    - han: bản chính Hán được tìm thấy
    - occurrence: thứ tự xuất hiện (1-based), đếm các lần khớp không chồng lấn

    R3: bước nhảy len(han) nên không đếm chồng lấn. han rỗng trả [] (tránh vòng lặp vô hạn).
    Không áp kiểm biên Việt (R11): Hán khớp mọi vị trí nguyên văn."""
    text = source_text or ''
    han = han or ''
    if not han:
        return []
    occurrences = []
    occ = 0
    start = 0
    while True:
        idx = text.find(han, start)
        if idx < 0:
            break
        occ += 1
        occurrences.append((idx, idx + len(han), han, occ))
        start = idx + len(han)
    return occurrences


def build_prompt(source_text, verified_hits, rules_text=''):
    """Prompt cho OpenRouter: DỊCH NHÁP + liệt kê thuật ngữ/tên riêng kèm phiên âm ĐỀ XUẤT.
    Phiên âm chỉ là đề xuất để Admin xác minh; model không được coi nó là đúng.

    R5: quy tắc bắt buộc dùng âm đã xác minh chỉ áp cho thuật ngữ có ĐÚNG MỘT âm.
    Thuật ngữ nhiều âm: không chọn âm nào, Admin quyết."""
    lines = [
        'VAI TRÒ: Bạn là phiên dịch viên Phật học Hán–Việt. Nhiệm vụ DUY NHẤT là dịch thuần túy '
        'nguyên văn Hán sang tiếng Việt, làm bản nháp cho người biên tập (Admin) xác minh.',
        'PHONG CÁCH DỊCH (bắt buộc):',
        '- Dịch sát nguyên văn, giữ đúng cấu trúc câu Hán và trật tự ý; không diễn giải, không thêm ý, không bớt ý.',
        '- Thuật ngữ Phật học dịch theo Hán-Việt chuẩn; không tự sáng tạo từ ngữ mới cho thuật ngữ.',
        '- Không dùng ngôn ngữ hiện đại hóa hay văn nói; không kết luận thay nguồn.',
        'QUY TẮC:',
        '1. Chỉ dịch nháp. Không viết chú thích, không giải thích ngoài JSON.',
        '2. Mọi thuật ngữ/tên riêng Hán trong nguồn, nêu trong "terms" với "han" đúng nguyên văn và "vi" là phiên âm ĐỀ XUẤT.',
        '3. Thuật ngữ có ĐÚNG MỘT âm đã xác minh trong danh sách bên dưới: dùng ĐÚNG âm đó trong bản nháp và ghi đúng âm đó trong "terms".',
        '4. Thuật ngữ có NHIỀU âm đã xác minh (ghi KHÔNG CHỌN): không ưu tiên âm nào; ghi phiên âm đề xuất của bạn trong "terms". Admin sẽ quyết.',
        '5. Không tự thêm thuật ngữ không có trong nguồn.',
        '6. Trả về DUY NHẤT một JSON: {"draft": "...", "terms": [{"han": "...", "vi": "..."}]}',
    ]
    if verified_hits:
        lines.append('=== THUẬT NGỮ ĐÃ XÁC MINH ===')
        for han in sorted(verified_hits):
            vi_list = verified_hits[han]
            if len(vi_list) == 1:
                lines.append(f'{han} = {list(vi_list)[0]}')
            else:
                lines.append(f'{han} = {" / ".join(sorted(vi_list))}  # KHÔNG CHỌN - Admin quyết')
    if rules_text:
        # Cùng bộ quy tắc đang bật mà luồng Codex dùng (translation_rules status='active').
        lines += ['=== QUY TẮC DỊCH BẮT BUỘC (áp dụng nguyên văn, cùng bộ với Codex) ===', rules_text]
    lines += ['=== NGUỒN ===', source_text or '']
    return '\n'.join(lines)


FIELD_KEYS = ('name', 'dynasty', 'alt_names', 'teachers', 'students', 'listbibl', 'works', 'bio')


def build_fields_prompt(fields_han, verified_hits, rules_text=''):
    """Prompt theo TRƯỜNG: model trả bản Việt cho từng trường Hán (cột phải S1 đối chiếu cột trái).

    fields_han: dict {key: chuỗi Hán/nguồn} chỉ gồm các trường CẦN model (trường đã có bản duyệt
    được app điền sẵn và không gửi model)."""
    lines = [
        'VAI TRÒ: Bạn là phiên dịch viên Phật học Hán–Việt. Dịch TỪNG TRƯỜNG nguồn sang tiếng Việt, '
        'làm bản nháp cho Admin xác minh.',
        'PHONG CÁCH: dịch sát nguyên văn, không diễn giải, không thêm ý, không bớt ý; thuật ngữ Phật học dịch '
        'Hán-Việt chuẩn; không viết chú thích ngoài JSON.',
        'QUY TẮC:',
        '1. Mỗi trường trong "fields" tương ứng đúng một khóa trong NGUỒN; giữ nguyên khóa.',
        '2. Thuật ngữ có ĐÚNG MỘT âm đã xác minh: dùng ĐÚNG âm đó. Nhiều âm: không chọn, ghi đề xuất vào "terms".',
        '3. Trả về DUY NHẤT một JSON: {"fields": {"<khóa>": "<bản Việt>"}, "draft": "<toàn bộ bản Việt của bio>", '
        '"terms": [{"han": "...", "vi": "..."}]}',
    ]
    if verified_hits:
        lines.append('=== THUẬT NGỮ ĐÃ XÁC MINH ===')
        for han in sorted(verified_hits):
            vi_list = verified_hits[han]
            if len(vi_list) == 1:
                lines.append(f'{han} = {list(vi_list)[0]}')
            else:
                lines.append(f'{han} = {" / ".join(sorted(vi_list))}  # KHÔNG CHỌN - Admin quyết')
    if rules_text:
        lines += ['=== QUY TẮC DỊCH BẮT BUỘC ===', rules_text]
    lines.append('=== NGUỒN (JSON theo trường) ===')
    lines.append(json.dumps({k: v for k, v in fields_han.items() if k in FIELD_KEYS and v},
                            ensure_ascii=False, indent=1))
    return '\n'.join(lines)


def parse_fields_output(text, fields_han):
    """Lấy {"fields": {...}} từ JSON model. Chỉ giữ khóa thuộc FIELD_KEYS đã gửi và có bản Việt không rỗng.
    Trả dict {key: vi}."""
    raw = (text or '').strip()
    obj = None
    try:
        obj = json.loads(raw)
    except ValueError:
        i, j = raw.find('{'), raw.rfind('}')
        if i >= 0 and j > i:
            try:
                obj = json.loads(raw[i:j + 1])
            except ValueError:
                obj = None
    if not isinstance(obj, dict) or not isinstance(obj.get('fields'), dict):
        return {}
    out = {}
    for k, v in obj['fields'].items():
        if k in fields_han and k in FIELD_KEYS and isinstance(v, (str, list)):
            s = ('; '.join(str(x) for x in v if x) if isinstance(v, list) else v).strip()
            if s:
                out[k] = s
    return out


def parse_model_output(text, source_text):
    """Phân tích JSON model trả về. Chỉ giữ thuật ngữ có Hán xuất hiện nguyên văn trong nguồn.

    Trả {'ok': True, 'draft': str, 'terms': [(han, vi), ...]} hoặc {'ok': False, 'error': mã}.
    Dedupe theo Hán, giữ lần xuất hiện đầu."""
    raw = (text or '').strip()
    obj = None
    try:
        obj = json.loads(raw)
    except ValueError:
        i, j = raw.find('{'), raw.rfind('}')
        if i >= 0 and j > i:
            try:
                obj = json.loads(raw[i:j + 1])
            except ValueError:
                obj = None
    if not isinstance(obj, dict):
        return {'ok': False, 'error': 'invalid_json'}
    draft = obj.get('draft')
    if not isinstance(draft, str) or not draft.strip():
        return {'ok': False, 'error': 'missing_draft'}
    src = source_text or ''
    terms, seen = [], set()
    for t in obj.get('terms') or []:
        if not isinstance(t, dict):
            continue
        han = (t.get('han') or '').strip() if isinstance(t.get('han'), str) else ''
        vi = (t.get('vi') or '').strip() if isinstance(t.get('vi'), str) else ''
        if not han or not vi or han in seen or han not in src:
            continue
        seen.add(han)
        terms.append((han, vi))
    return {'ok': True, 'draft': draft, 'terms': terms}


def codex_gate(draft_payload):
    """Cổng gọi Codex (Admin 2026-11-27): CHỈ gọi khi KHÔNG còn từ highlight chưa thông qua.

    draft_payload: dict có 'flags' (danh sách thuật ngữ còn chờ xác minh) và 'ambiguous'.
    Trả (True, '') nếu được gọi; (False, lý_do) nếu còn việc Admin phải làm."""
    flags = (draft_payload or {}).get('flags') or []
    ambiguous = (draft_payload or {}).get('ambiguous') or {}
    if flags:
        return False, f'còn {len(flags)} thuật ngữ highlight chưa xác minh'
    if ambiguous:
        return False, f'còn {len(ambiguous)} thuật ngữ nhiều âm đã xác minh, Admin chưa chọn'
    return True, ''


def build_codex_prompt(source_text, verified_hits, rules_text, or_draft_text):
    """Prompt cho Codex: bản dịch CÔNG BỐ cho đại chúng.

    - Gộp: nghĩa đã được bản nháp OpenRouter diễn đạt (giữ đầy đủ ý) + chú giải học thuật
      của Codex (chuyên gia Phật học Hán–Việt): thuật ngữ, cách hiểu chuẩn.
    - Không highlight, không dấu [?…], không chú thích kỹ thuật, không để lại Hán ngoài
      thuật ngữ đã xác minh (ghi kèm âm Việt)."""
    lines = [
        'VAI TRÒ: Bạn là chuyên gia Phật học Hán–Việt, dịch bản CHÍNH THỨC để đại chúng đọc.',
        'YÊU CẦU ĐẦU RA:',
        '- Dịch đầy đủ, đúng nguyên văn; không bỏ sót ý nào của nguồn.',
        '- Gộp nghĩa từ bản nháp tham khảo bên dưới (giữ đủ ý của bản nháp) với hiểu biết học thuật Phật học của bạn.',
        '- Văn phong rõ ràng, mạch lạc cho người đọc phổ thông; không ghi chú kỹ thuật, không dấu [?…], không "(Tạm dịch)".',
        '- Thuật ngữ đã xác minh phải dùng ĐÚNG âm Việt đã cho.',
        '- Trả về DUY NHẤT một JSON: {"translation": "..."}',
    ]
    if verified_hits:
        lines.append('=== THUẬT NGỮ ĐÃ XÁC MINH (dùng đúng âm này) ===')
        for han in sorted(verified_hits):
            lines.append(f'{han} = {" / ".join(sorted(verified_hits[han]))}')
    if rules_text:
        lines += ['=== QUY TẮC DỊCH BẮT BUỘC ===', rules_text]
    lines += ['=== BẢN NHÁP THAM KHẢO (đã được Admin xác minh thuật ngữ) ===', or_draft_text or '',
              '=== NGUỒN ===', source_text or '']
    return '\n'.join(lines)


def check_public_output(text):
    """Kiểm đầu ra Codex trước khi công bố. Trả list lỗi (rỗng = đạt).
    Chặn: còn highlight, còn placeholder/tạm dịch, còn Hán chưa xác minh (CJK)."""
    t = text or ''
    errs = []
    if '[?' in t:
        errs.append('con_highlight')
    if '[[N:' in t:
        errs.append('con_placeholder')
    if '(Tạm dịch)' in t:
        errs.append('tam_dich_marker')
    if re.search('[一-鿿]', t):
        errs.append('con_han')
    if not t.strip():
        errs.append('rong')
    return errs


# Pilot (plan T531 mục 6e): ERNIE dịch nháp, Ling kiểm nghĩa. Gemma bị loại khỏi pilot.
# Ghim ID, KHÔNG dùng fallback sang model khác để tránh lẫn nhiều model trong một kết quả.
DRAFT_MODEL = 'baidu/ernie-5.5-flash-preview:free'
REVIEW_MODELS = ['inclusionai/ling-3.2-flash:free']


def check_verified_used(draft_text, verified_hits):
    """Kiểm cơ học (không nhờ LLM): mỗi thuật ngữ ĐÃ XÁC MINH phải có đúng âm Việt trong bản nháp.
    verified_hits: {han: vi}. Trả list thông báo lỗi (rỗng = đạt)."""
    text = draft_text or ''
    missing = []
    for han, vi in sorted((verified_hits or {}).items()):
        if vi and vi not in text:
            missing.append(f'thiếu âm đã xác minh cho {han}: "{vi}"')
    return missing


def build_review_prompt(source_text, draft_text, rules_text='', verified_hits=None):
    """Prompt cho model đánh giá: chỉ CHẤM bản nháp, không dịch lại, không quyết gọi Codex.
    Đưa cả bộ quy tắc và thuật ngữ đã xác minh để chấm tuân thủ, không chỉ chấm văn phong."""
    lines = [
        'VAI TRÒ: Bạn là người thẩm định bản dịch Phật học Hán–Việt. Chỉ ĐÁNH GIÁ, không dịch lại.',
        'Kiểm tra bản NHÁP so với NGUỒN:',
        '1. Có bỏ sót ý nào của nguồn không?',
        '2. Có thêm ý nào không có trong nguồn không?',
        '3. Còn chữ Hán chưa dịch, dấu [?…], [[N:…]], hay ghi chú kỹ thuật không?',
        '4. Câu có rõ nghĩa cho người đọc phổ thông không?',
        '5. Có vi phạm QUY TẮC DỊCH bên dưới không?',
        '6. Thuật ngữ đã xác minh có dùng đúng âm Việt không?',
        'Trả về DUY NHẤT một JSON: {"ready": true|false, "issues": ["..."]}',
        'ready=true chỉ khi bản nháp đầy đủ ý và không vi phạm mục 1–6.',
    ]
    if verified_hits:
        lines.append('=== THUẬT NGỮ ĐÃ XÁC MINH (phải dùng đúng âm này) ===')
        for han in sorted(verified_hits):
            lines.append(f'{han} = {verified_hits[han]}')
    if rules_text:
        lines += ['=== QUY TẮC DỊCH ===', rules_text]
    lines += ['=== NGUỒN ===', source_text or '', '=== BẢN NHÁP ===', draft_text or '']
    return '\n'.join(lines)


def _anchor_fields(text, quote, anchored, declared_seg, declared_occ):
    """Khối khóa neo mặc định của một lỗi: CHƯA neo vào nguồn (anchor_status=unverified).
    declared_seg/declared_occ: giá trị reviewer tự khai (chưa được kiểm)."""
    return {'text': text, 'quote': quote, 'anchored': anchored,
            'anchor_status': ANCHOR_UNVERIFIED,
            'source_quote': None, 'source_segment_id': None, 'occurrence': None, 'offset': None,
            'declared_source_segment_id': declared_seg, 'declared_occurrence': declared_occ}


def _norm_issue(item, draft_text):
    """Chuẩn hóa một lỗi. 'anchored' chỉ cho biết quote có nguyên văn trong BẢN NHÁP (không phải
    bằng chứng neo vào nguồn). Việc neo vào nguồn do parse_review(source_text=...) thực hiện.
    Lỗi dạng chuỗi tự do không có quote. Các khóa source_* luôn bắt đầu từ None."""
    if isinstance(item, dict):
        text = str(item.get('text') or item.get('note') or '').strip()
        quote = str(item.get('quote') or '').strip()
        if not text:
            return None
        return _anchor_fields(text, quote, bool(quote) and quote in (draft_text or ''),
                              item.get('source_segment_id'), item.get('occurrence'))
    s = str(item).strip()
    return _anchor_fields(s, '', False, None, None) if s else None


def parse_review(text, draft_text='', source_text=None):
    """Phân tích kết quả đánh giá. Trả {'ok', 'ready', 'issues'} hoặc {'ok': False, 'error'}.
    ready chỉ True khi model trả đúng boolean True (không chấp nhận chuỗi 'true').

    QA-1: issues là list dict {'text','quote','anchored', 'anchor_status', 'source_quote',
    'source_segment_id', 'occurrence', 'offset', 'declared_*'}.
    - source_text=None (không có nguồn): KHÔNG neo gì cả; mọi issue giữ nguyên, anchor_status=unverified.
      Bản nháp KHÔNG được dùng làm nguồn.
    - Có source_text: neo từng issue vào nguồn qua split_segments + anchor_issue. Issue không khớp vẫn được giữ.
    Tham số source_text là tùy chọn, các caller cũ (2 tham số) không đổi."""
    raw = (text or '').strip()
    obj = None
    try:
        obj = json.loads(raw)
    except ValueError:
        i, j = raw.find('{'), raw.rfind('}')
        if i >= 0 and j > i:
            try:
                obj = json.loads(raw[i:j + 1])
            except ValueError:
                obj = None
    if not isinstance(obj, dict) or not isinstance(obj.get('ready'), bool):
        return {'ok': False, 'error': 'invalid_review'}
    issues = [i for i in (_norm_issue(x, draft_text) for x in (obj.get('issues') or [])) if i]
    if source_text is not None:
        segments = split_segments(source_text)
        issues = [anchor_issue(i, segments) for i in issues]
    return {'ok': True, 'ready': obj['ready'], 'issues': issues}


def review_gate(draft_payload, review):
    """Trạng thái đề xuất cho Admin.
    - 'not_ready_draft': bản nháp chưa hoàn chỉnh (lỗi tạo nháp).
    - 'needs_review':  nháp xong, chưa có đánh giá.
    - 'review_failed': model đánh giá báo chưa đạt, hoặc còn highlight/nhiều âm.
    - 'recommend_codex': nháp không còn highlight VÀ đánh giá ready=True → đề xuất nút Dịch Codex.
    Chỉ 'recommend_codex' mới cho phép Admin bấm Dịch Codex."""
    if (draft_payload or {}).get('status') != 'ok':
        return 'not_ready_draft'
    if review is None:
        return 'needs_review'
    if not review.get('ok') or not review.get('ready'):
        return 'review_failed'
    # Còn bất kỳ lỗi nào (kể cả unanchored) thì không được đề xuất Codex.
    if review.get('issues'):
        return 'review_failed'
    gate_ok, _why = codex_gate(draft_payload)
    return 'recommend_codex' if gate_ok else 'review_failed'


def pair_rows(source_lines, draft_lines):
    """Ghép song ngữ theo dòng (kiểu bảng dịch Hán văn): nguyên tác | bản dịch nháp.

    Dòng thiếu một bên được để trống, không làm lệch các dòng còn lại. Trả list dict
    {'n': số_dòng, 'source': ..., 'draft': ..., 'mismatch': bool}. mismatch=True khi
    một bên trống mà bên kia có chữ (để Admin xem)."""
    src = list(source_lines or [])
    dr = list(draft_lines or [])
    rows = []
    for i in range(max(len(src), len(dr))):
        s = src[i] if i < len(src) else ''
        d = dr[i] if i < len(dr) else ''
        rows.append({'n': i + 1, 'source': s, 'draft': d,
                     'mismatch': bool((s.strip() == '') != (d.strip() == ''))})
    return rows


def split_segments(source_text):
    """R8: tách nguồn thành đoạn theo ký tự xuống dòng, bỏ đoạn trống.

    Trả list (segment_id, text, offset):
      - segment_id: 'seg-0001', 'seg-0002', ... do code sinh theo thứ tự đoạn không trống
        (ổn định với cùng một nguồn);
      - text: nội dung đoạn (không gồm ký tự xuống dòng);
      - offset: vị trí bắt đầu của đoạn trong source_text (index Unicode)."""
    segments = []
    pos = 0
    n = 0
    for line in (source_text or '').split('\n'):
        if line.strip():
            n += 1
            segments.append((f'seg-{n:04d}', line, pos))
        pos += len(line) + 1
    return segments


def _as_int(v):
    """Số nguyên từ int hoặc chuỗi số; còn lại trả None (bool không tính là số)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def anchor_issue(issue, segments):
    """R8 + QA-3: neo một lỗi vào nguồn theo 'quote', có xác thực vị trí reviewer khai.

    issue: dict có 'quote'. Reviewer có thể khai vị trí qua 'declared_source_segment_id' và
    'declared_occurrence' (hoặc 'source_segment_id' và 'occurrence' khi gọi trực tiếp).
    segments: kết quả split_segments.

    Trả bản sao của issue, cập nhật các khóa:
      - source_quote: quote nếu có khớp trong nguồn, ngược lại None;
      - source_segment_id, occurrence (từ 1, không chồng lấn trong đoạn), offset (từ 0 trong đoạn);
      - anchor_status: 'verified' hoặc 'unverified'.

    Quy tắc:
    - Quote rỗng, không có nguồn, hoặc không khớp: unverified, vị trí None.
    - Reviewer KHÔNG khai vị trí: verified CHỈ khi quote khớp đúng một lần trong toàn nguồn.
      Quote lặp mà thiếu occurrence → unverified. Không bao giờ lấy khớp đầu tiên làm verified.
    - Reviewer CÓ khai: phải khai đủ segment và occurrence, và cặp đó phải trùng một khớp thật
      của quote. Sai hoặc thiếu một trong hai → unverified, vị trí None, issue vẫn được giữ.
      Giá trị khai được giữ ở declared_source_segment_id / declared_occurrence để tra cứu."""
    result = dict(issue) if isinstance(issue, dict) else {'text': str(issue or '').strip()}
    quote = str(result.get('quote') or '').strip()
    raw_seg = result.get('declared_source_segment_id', result.get('source_segment_id'))
    raw_occ = result.get('declared_occurrence', result.get('occurrence'))
    declared = (raw_seg not in (None, '')) or (raw_occ not in (None, ''))
    result.update({'source_quote': None, 'source_segment_id': None, 'occurrence': None, 'offset': None,
                   'anchor_status': ANCHOR_UNVERIFIED,
                   'declared_source_segment_id': (str(raw_seg).strip() if raw_seg not in (None, '') else None),
                   'declared_occurrence': _as_int(raw_occ)})
    if not quote:
        return result
    matches = []
    for seg_id, seg_text, _seg_offset in segments or []:
        for s_start, _s_end, _h, s_occ in scan_source_han(seg_text, quote):
            matches.append((seg_id, s_occ, s_start))
    if not matches:
        return result
    result['source_quote'] = quote
    if declared:
        d_seg = result['declared_source_segment_id']
        d_occ = result['declared_occurrence']
        hit = None
        if d_seg is not None and d_occ is not None:
            hit = next((m for m in matches if m[0] == d_seg and m[1] == d_occ), None)
    else:
        hit = matches[0] if len(matches) == 1 else None
    if hit is None:
        return result
    seg_id, s_occ, s_start = hit
    result.update({'source_segment_id': seg_id, 'occurrence': s_occ, 'offset': s_start,
                   'anchor_status': ANCHOR_VERIFIED})
    return result


def term_coverage(step_status):
    """R9: độ phủ kiểm chứng thuật ngữ theo từng bước.

    step_status: {tên_bước: 'done' | 'failed' | 'not_run'}.
    - 'partial': mọi bước đều done. Hàm KHÔNG BAO GIỜ trả 'full'.
    - 'unverified': có bước failed hoặc not_run, có trạng thái lạ, hoặc không có bước nào."""
    steps = step_status or {}
    if not steps:
        return 'unverified'
    if all(v == STEP_DONE for v in steps.values()):
        return 'partial'
    return 'unverified'

"""P2 — parser và kiểm cú pháp placeholder tên treo `[[N:<Hán>]]`.

Kế hoạch: docs/plans/pending-name-deferred-translation-plan.md §3.1.

Module này THUẦN (không DB, không LLM, không import app). Chưa gắn vào luồng dịch:
đổi quy tắc prompt (Q5) và gắn parser vào endpoint/worker thuộc phần sau, khi Admin duyệt.
"""
import re

# Cụm Hán: CJK Unified + Ext A/B..., compatibility ideographs.
_HAN = r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ebef]'
PLACEHOLDER_RE = re.compile(r'\[\[N:(' + _HAN + r'+)\]\]')

# Các dạng hỏng thường gặp: thiếu ngoặc, khoảng trắng thừa, mất tiền tố N, rỗng.
_BROKEN_PATTERNS = [
    (re.compile(r'\[N:' + _HAN + r'+\]'), 'thiếu cặp ngoặc [[ ]]'),
    (re.compile(r'\[\[\s*N\s*:\s*' + _HAN + r'+\s*\]\]'), 'khoảng trắng trong placeholder'),
    (re.compile(r'\[\[' + _HAN + r'+\]\]'), 'thiếu tiền tố N:'),
    (re.compile(r'\[\[N:\s*\]\]'), 'placeholder rỗng'),
]


def find_placeholders(text):
    """Danh sách cụm Hán trong các placeholder đúng cú pháp, theo thứ tự xuất hiện."""
    if not text:
        return []
    return PLACEHOLDER_RE.findall(text)


def validate_placeholders(text, source_text):
    """Kiểm một chuỗi dịch.

    Trả dict {ok, placeholders, errors}:
      - mọi `[[` phải thuộc một placeholder đúng cú pháp;
      - không có dạng hỏng đã biết;
      - mỗi cụm Hán trong placeholder phải có trong source_text (LLM không được bịa Hán khác);
      - Hán còn sót ngoài placeholder KHÔNG tính ở đây (việc đó do _post_edit / cổng khác).
    """
    errors = []
    text = text or ''
    source_text = source_text or ''
    placeholders = find_placeholders(text)

    open_count = text.count('[[')
    if open_count != len(placeholders):
        # 2026-11-25: ghi ĐOẠN VĂN BẢN sai vào lỗi (chẩn đoán), không chỉ đếm.
        frags = [text[m.start():m.start() + 40].replace('\n', ' ')
                 for m in re.finditer(r'\[\[', text)
                 if not PLACEHOLDER_RE.match(text, m.start())]
        errors.append(f'{open_count - len(placeholders)} placeholder sai cú pháp: '
                      + ' | '.join(frags[:3]))

    # Chỉ kiểm dạng hỏng trên phần KHÔNG phải placeholder hợp lệ, để "[[N:今辨]]" không bị
    # khớp nhầm bởi mẫu "[N:…]" ở giữa.
    remainder = PLACEHOLDER_RE.sub('\x00', text)
    for pat, label in _BROKEN_PATTERNS:
        m = pat.search(remainder)
        if m:
            errors.append(f'{label}: {m.group(0)[:40]}')

    for han in placeholders:
        if han not in source_text:
            errors.append(f'Hán trong placeholder không có trong nguồn: {han}')

    return {'ok': not errors, 'placeholders': placeholders, 'errors': errors}


def validate_vi_dict(vi_dict, source_text):
    """Kiểm mọi chuỗi trong dict/list đầu ra JSON. Trả cùng dạng với validate_placeholders,
    `placeholders` là toàn bộ cụm Hán tìm thấy, `errors` có thêm đường dẫn trường."""
    found = []
    errors = []

    def walk(node, path):
        if isinstance(node, str):
            res = validate_placeholders(node, source_text)
            found.extend(res['placeholders'])
            errors.extend(f'{path}: {e}' for e in res['errors'])
        elif isinstance(node, dict):
            for k, v in node.items():
                walk(v, f'{path}.{k}' if path else str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f'{path}[{i}]')

    walk(vi_dict, '')
    return {'ok': not errors, 'placeholders': found, 'errors': errors}


def render_placeholders(text, resolved, pending_label='{han} (chờ tên)'):
    """Thay placeholder bằng tên đã duyệt trong `resolved` {hán: tên_việt}.
    Cụm Hán chưa duyệt được hiển thị kèm nhãn `pending_label` (không lộ placeholder thô)."""
    resolved = resolved or {}

    def _sub(m):
        han = m.group(1)
        if han in resolved and resolved[han]:
            return resolved[han]
        return pending_label.format(han=han)

    return PLACEHOLDER_RE.sub(_sub, text or '')


def collect_placeholders(node):
    """Mọi cụm Hán trong placeholder đúng cú pháp, duyệt đệ quy dict/list/chuỗi."""
    out = []
    if isinstance(node, str):
        out.extend(find_placeholders(node))
    elif isinstance(node, dict):
        for v in node.values():
            out.extend(collect_placeholders(v))
    elif isinstance(node, list):
        for v in node:
            out.extend(collect_placeholders(v))
    return out


def pending_gate(t166, placeholders):
    """P3 — quyết định khi bản dịch có placeholder hợp lệ. Trả (blocked, t166_store).

    - Định danh FAILED (tên đã khóa bị đổi/bịa trùng LOCKED): blocked=True, giữ nguyên hành vi 422.
    - Ngược lại có placeholder: lưu nháp với identity_status='review_required' và mã PENDING_NAME.
    - Không có placeholder: trả nguyên t166.
    Bản nháp KHÔNG bao giờ là 'pass', nên không được coi là bản đã duyệt."""
    if not placeholders:
        return False, t166
    if t166.get('identity_status') == 'failed':
        return True, t166
    issues = list(t166.get('identity_issues') or [])
    issues.append({
        'code': 'PENDING_NAME',
        'severity': 'WARN',
        'placeholders': list(placeholders),
        'message': 'Tên riêng chưa xác nhận, giữ dạng placeholder: ' + ', '.join(placeholders),
    })
    return False, dict(t166, identity_status='review_required', identity_issues=issues)


# BẢN NHÁP quy tắc prompt thay cho quy tắc 1 và 7 hiện tại (app.py:22519, :22525).
# CHƯA GẮN VÀO APP. Chỉ áp dụng sau khi Admin duyệt Q5 trong kế hoạch.
DRAFT_PENDING_NAME_RULE = (
    "[TÊN RIÊNG CHƯA XÁC NHẬN] Với tên người hoặc địa danh Hán KHÔNG có trong bảng "
    "TÊN NHÂN VẬT ĐÃ XÁC NHẬN ở trên, KHÔNG phiên âm và KHÔNG tự đặt tên Việt. "
    "Thay bằng đúng cú pháp [[N:<cụm Hán>]], ví dụ [[N:今辨]]. "
    "Tên tác phẩm và kinh điển vẫn giữ theo quy tắc 2."
)

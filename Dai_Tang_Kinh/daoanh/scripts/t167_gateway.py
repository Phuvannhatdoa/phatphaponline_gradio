"""T167 — Cổng dịch chung (bước 1 của docs/plans/T167-cong-dich-chung-plan.md).

Nguyên tắc:
- Một hàm duy nhất `translate_unit()` cho mọi loại (person/place/passage/kinh_van).
- Đọc TOÀN BỘ rule active từ DB mỗi lần gọi (mode=ro), không cache.
- Đơn vị dịch = CẢ VĂN BẢN hoặc CỬA SỔ CÓ NGỮ CẢNH (D5), không dịch từng đoạn rời.
- Module này KHÔNG GHI DB. Nơi gọi quyết định ghi, và chỉ ghi khi `write_allowed` (D2).
- Mỗi kết quả có provenance đầy đủ (mục 5b): provider, model_id, rules_version, ...

Dùng:
    from t167_gateway import translate_unit, plan_units
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import urllib.error
import urllib.request
from collections import OrderedDict

GATEWAY_VERSION = 't167-gateway-v1'
PROMPT_VERSION = 't167-prompt-v1'

_HERE = os.path.dirname(os.path.abspath(__file__))
DAOANH_DIR = os.path.abspath(os.path.join(_HERE, '..'))
DB_PATH = os.environ.get('T167_DB_PATH') or os.path.join(DAOANH_DIR, 'data', 'lineage.db')

# D1 (2026-09-24): mặc định Groq cho passage; Codex/Gemini là dự phòng.
# 2026-11-14 (T167 Codex/Groq split): ĐÃ ĐỔI — dự án chuyển hẳn đường dịch sang
# Codex; Groq/Gemini bị CHẶN CỨNG dưới đây (FORBIDDEN_TRANSLATE_PROVIDERS),
# không còn là "dự phòng". Default đổi 'groq' → 'codex' cho khớp; nếu env
# T167_PROVIDER vẫn còn đặt 'groq'/'gemini' từ cấu hình cũ thì chặn cứng vẫn
# từ chối (xem translate_unit/translate_prompt).
DEFAULT_PROVIDER = os.environ.get('T167_PROVIDER', 'codex')

# Chặn cứng: đường dịch (translate_unit/translate_prompt) KHÔNG BAO GIỜ được
# gọi Groq/Gemini, bất kể cờ LEGACY_LLM_DISABLED hay LEGACY_GROQ_FEATURES
# (2 cờ đó chỉ áp cho "chức năng khác" ở app.py — tóm tắt/giải thích/dịch
# mượt/gợi ý AKA/hỏi đáp — KHÔNG phải đường dịch). Không có cách bật lại qua
# cờ; muốn đổi phải sửa code tại đây.
FORBIDDEN_TRANSLATE_PROVIDERS = {'groq', 'gemini'}

# 2026-11-14: dự án đã chuyển hẳn sang Codex (cổng dịch chung T167). Groq/Gemini
# TẮT theo mặc định ở tầng adapter (không xoá code). Đặt LEGACY_LLM_DISABLED=0
# trong env để bật lại khi cần rollback khẩn cấp. LƯU Ý: cờ này KHÔNG ảnh hưởng
# đường dịch — translate_unit/translate_prompt chặn Groq/Gemini cứng ở trên,
# độc lập với cờ này; cờ này chỉ còn tác dụng cho ai gọi _call_groq/_call_gemini
# TRỰC TIẾP ngoài translate_unit/translate_prompt (không có trong T167 hiện nay).
LEGACY_LLM_DISABLED = os.environ.get('LEGACY_LLM_DISABLED', '1') != '0'

# 2026-11-14: dự án đã chuyển hẳn sang Codex (cổng dịch chung T167). Groq/Gemini
# TẮT theo mặc định ở tầng adapter (không xoá code). Đặt LEGACY_LLM_DISABLED=0
# trong env để bật lại khi cần rollback khẩn cấp.
LEGACY_LLM_DISABLED = os.environ.get('LEGACY_LLM_DISABLED', '1') != '0'

# Giới hạn ký tự Hán mỗi cửa sổ (D5). Có thể đổi qua biến môi trường.
WINDOW_MAX_CHARS = int(os.environ.get('T167_WINDOW_MAX_CHARS', '1500'))
CONTEXT_TAIL_CHARS = 200

CJK_RE = re.compile(r'[一-鿿㐀-䶿豈-﫿]')
PINYIN_TONE_RE = re.compile(r'[āēīōūǖĀĒĪŌŪǕǎěǐǒǔǚǍĚǑǓǙ]')
SENTENCE_END = ('.', '!', '?', '…', '。', '！', '？', '”', '」', '』')
ELLIPSIS_END_RE = re.compile(r'(\.\.\.|…)\s*$')
# Dưới ngưỡng này nguyên văn được coi là tiêu đề (không bắt buộc dấu kết câu).
HEADING_MAX_CHARS = int(os.environ.get('T167_HEADING_MAX_CHARS', '20'))


# ── 1. Đọc rule (chỉ đọc) ─────────────────────────────────────────────────

def load_active_rules(db_path=None):
    """Đọc toàn bộ rule active từ DB. Kết nối chỉ đọc (mode=ro)."""
    path = os.path.abspath(db_path or DB_PATH)
    conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=10)
    try:
        rows = conn.execute(
            "SELECT rule_code, rule_type, description, rule_text FROM translation_rules "
            "WHERE status='active' ORDER BY priority, rule_code"
        ).fetchall()
    finally:
        conn.close()
    return [{'rule_code': r[0], 'rule_type': r[1], 'description': r[2], 'rule_text': r[3]}
            for r in rows]


def rules_block(rules):
    """Khối rule đưa vào prompt. Rule không có nội dung dùng mô tả thay thế."""
    lines = []
    for r in rules:
        text = (r.get('rule_text') or '').strip()
        if not text or text == '_keep_':
            text = (r.get('description') or '').strip()
        if text:
            lines.append(f"- [{r['rule_code']}] {text}")
    return '\n'.join(lines)


def rules_version(rules):
    """Hash ổn định của bộ rule. Đổi 1 rule thì hash đổi."""
    h = hashlib.sha256()
    for r in rules:
        h.update(f"{r['rule_code']}\x1f{r.get('rule_text') or ''}\x1e".encode('utf-8'))
    return h.hexdigest()[:16]


# ── 2. Lập đơn vị dịch (D5) ───────────────────────────────────────────────

def _split_nexus_id(nexus_id):
    """'Sách/1485daoAn.xml#2' -> ('Sách/1485daoAn.xml', 2)."""
    if '#' in nexus_id:
        unit, k = nexus_id.rsplit('#', 1)
        try:
            return unit, int(k)
        except ValueError:
            pass
    return nexus_id, 0


def plan_units(rows, max_chars=None):
    """Nhóm các đoạn nguồn thành đơn vị dịch.

    rows: iterable (nexus_id, seq, text_zh) theo thứ tự bất kỳ.
    Trả về list đơn vị, mỗi đơn vị:
      {unit_id, windows: [{chunk_range, source_text, context_tail, chunk_keys}]}
    - Văn bản ngắn (<= max_chars) -> 1 cửa sổ.
    - Văn bản dài -> nhiều cửa sổ liên tiếp; cửa sổ sau kèm đuôi của cửa sổ trước
      làm NGỮ CẢNH (chỉ để hiểu, không dịch lại).
    """
    limit = max_chars or WINDOW_MAX_CHARS
    grouped = OrderedDict()
    for nexus_id, seq, text in rows:
        unit, k = _split_nexus_id(nexus_id)
        grouped.setdefault(unit, []).append((k, seq, nexus_id, text or ''))

    units = []
    for unit_id, chunks in grouped.items():
        chunks.sort(key=lambda c: (c[0], c[1]))
        windows, cur = [], []
        cur_len = 0
        for c in chunks:
            if cur and cur_len + len(c[3]) > limit:
                windows.append(cur)
                cur, cur_len = [], 0
            cur.append(c)
            cur_len += len(c[3])
        if cur:
            windows.append(cur)

        out_windows = []
        prev_tail = ''
        for w in windows:
            ks = [c[0] for c in w]
            src = ''.join(c[3] for c in w)
            out_windows.append({
                'chunk_range': f'#{ks[0]}-#{ks[-1]}' if len(ks) > 1 else f'#{ks[0]}',
                'source_text': src,
                'context_tail': prev_tail,
                'chunk_keys': [c[2] for c in w],
            })
            prev_tail = src[-CONTEXT_TAIL_CHARS:]
        units.append({'unit_id': unit_id, 'windows': out_windows})
    return units


# ── 3. Prompt ─────────────────────────────────────────────────────────────

PROMPT_HEAD = (
    'Dịch đoạn Hán văn Phật giáo sau sang tiếng Việt học thuật, dùng phiên âm '
    'Hán-Việt chuẩn cho tên người, tên chùa, địa danh, niên hiệu; giữ nguyên năm, '
    'số liệu. CHỈ trả về bản dịch tiếng Việt, không giải thích, không ghi chú trong '
    'ngoặc vuông, không lặp lại chữ Hán, không dùng markdown.'
)


def build_prompt(kind, source_text, rules, context_tail=''):
    """Dựng prompt. `kind` cho biết loại đơn vị; ngữ cảnh chỉ để hiểu, không dịch lại."""
    parts = [PROMPT_HEAD, f'Loại: {kind}.',
             '=== QUY TẮC DỊCH BẮT BUỘC (áp dụng nguyên văn) ===',
             rules_block(rules) or '(không có quy tắc)']
    if context_tail:
        parts += ['=== NGỮ CẢNH (đoạn trước, CHỈ để hiểu, KHÔNG dịch lại) ===', context_tail]
    parts += ['=== ĐOẠN CẦN DỊCH ===', source_text]
    return '\n\n'.join(parts)


# ── 4. Nhà cung cấp (adapter) ─────────────────────────────────────────────
# Mỗi adapter trả (text, error). Không retry ở đây; pacing/retry do nơi gọi (D4).

def _codex_error_tail(proc, limit=300):
    """Đuôi thông báo lỗi của codex exec (stderr trước, rồi stdout), đã gộp khoảng trắng.
    Dùng để app.py nhận diện quota/rate-limit từ chính thông báo của Codex CLI."""
    for raw in (proc.stderr, proc.stdout):
        txt = (raw or b'').decode('utf-8', errors='replace').strip()
        if txt:
            return ' '.join(txt.split())[-limit:]
    return ''


def _call_codex(prompt, timeout, key=None):
    exe = shutil.which('codex') or 'codex'
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as tf:
        out_file = tf.name
    try:
        proc = subprocess.run(
            [exe, 'exec', '--sandbox', 'read-only', '-o', out_file, '-'],
            cwd=DAOANH_DIR, capture_output=True, timeout=timeout,
            input=prompt.encode('utf-8'))
        if proc.returncode != 0:
            # 2026-11-15: trước đây chỉ trả 'codex_exit_<n>' và bỏ stderr, nên lỗi hết
            # quota của Codex không bao giờ khớp từ khoá ở app.py (_t50_auto_is_quota_error)
            # và worker không chờ 5h. Giữ đuôi stderr/stdout (300 ký tự) trong thông báo lỗi.
            tail = _codex_error_tail(proc)
            return None, (f'codex_exit_{proc.returncode}: {tail}' if tail
                          else f'codex_exit_{proc.returncode}')
        if not os.path.isfile(out_file):
            return None, 'no_output_file'
        with open(out_file, 'r', encoding='utf-8') as f:
            text = f.read().strip()
        return (text, None) if text else (None, 'empty_output')
    except subprocess.TimeoutExpired:
        return None, 'timeout'
    except Exception as e:
        return None, f'exception: {type(e).__name__}'
    finally:
        try:
            os.unlink(out_file)
        except OSError:
            pass


def _http_json(url, payload, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'),
                                 headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _call_groq(prompt, timeout, key=None):
    if LEGACY_LLM_DISABLED:
        return None, 'legacy_llm_disabled: provider groq đã tắt, dùng codex'
    key = key or os.environ.get('GROQ_API_KEY') or os.environ.get('GROQ_KEY')
    if not key:
        return None, 'no_groq_key'
    model = groq_model_id()
    payload = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
               'temperature': 0.1, 'max_tokens': 2048}
    headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json',
               'User-Agent': 'Mozilla/5.0'}
    try:
        data = _http_json('https://api.groq.com/openai/v1/chat/completions',
                          payload, headers, timeout)
    except urllib.error.HTTPError as e:
        return None, f'http_{e.code}'
    except Exception as e:
        return None, f'exception: {type(e).__name__}'
    if data.get('choices'):
        text = (data['choices'][0]['message'].get('content') or '').strip()
        return (text, None) if text else (None, 'empty_output')
    return None, 'no_choices'


def _call_gemini(prompt, timeout, key=None):
    if LEGACY_LLM_DISABLED:
        return None, 'legacy_llm_disabled: provider gemini đã tắt, dùng codex'
    key = key or os.environ.get('GEMINI_API_KEY')
    if not key:
        return None, 'no_gemini_key'
    model = gemini_model_id()
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    payload = {'contents': [{'parts': [{'text': prompt}]}],
               'generationConfig': {'maxOutputTokens': 4096, 'temperature': 0.1}}
    headers = {'x-goog-api-key': key, 'Content-Type': 'application/json'}
    try:
        data = _http_json(url, payload, headers, timeout)
    except urllib.error.HTTPError as e:
        return None, f'http_{e.code}'
    except Exception as e:
        return None, f'exception: {type(e).__name__}'
    cands = data.get('candidates') or []
    parts = (cands[0].get('content') or {}).get('parts') or [] if cands else []
    text = ''.join(p.get('text', '') for p in parts).strip()
    return (text, None) if text else (None, 'no_candidates')


def groq_model_id():
    return os.environ.get('GROQ_MODEL') or 'qwen/qwen3.8-27b'


def gemini_model_id():
    # Tên model cần xác minh trên AI Studio trước khi dùng thật.
    return os.environ.get('GEMINI_MODEL') or 'gemini-3.8-flash'


PROVIDERS = {
    'codex': {'call': _call_codex, 'model_id': lambda: 'codex-cli'},
    'groq': {'call': _call_groq, 'model_id': groq_model_id},
    'gemini': {'call': _call_gemini, 'model_id': gemini_model_id},
}


# ── 5. Kiểm tra kết quả ───────────────────────────────────────────────────

def validate(source_text, text_vi):
    """Trả status PASS / REVIEW / FAIL.
    FAIL: rỗng, còn chữ Hán, có pinyin, có ngoặc vuông (thêm chú thích).
    REVIEW: tỉ lệ độ dài lạ, kết thúc bằng dấu lược, hoặc không kết thúc câu (D2, D5)."""
    text_vi = (text_vi or '').strip()
    source_text = (source_text or '').strip()
    checks = []

    def add(code, ok, level, note):
        checks.append({'check': code, 'ok': ok, 'level': level, 'note': note})

    empty = not text_vi
    add('EMPTY', not empty, 'FAIL', 'Bản dịch trống' if empty else 'Có nội dung')
    cjk = bool(CJK_RE.search(text_vi))
    add('CJK_LEFTOVER', not cjk, 'FAIL', 'Còn chữ Hán' if cjk else 'Không còn chữ Hán')
    pin = bool(PINYIN_TONE_RE.search(text_vi))
    add('NO_PINYIN', not pin, 'FAIL', 'Có pinyin' if pin else 'Không có pinyin')
    brk = ('[' in text_vi) or (']' in text_vi)
    add('NO_ADDITION', not brk, 'FAIL', 'Có ngoặc vuông' if brk else 'Không có ngoặc vuông')
    ratio_ok = True
    if source_text and not empty:
        ratio = len(text_vi) / max(len(source_text), 1)
        ratio_ok = 0.4 <= ratio <= 6.0
    add('LENGTH_RATIO', ratio_ok, 'REVIEW', 'Tỉ lệ độ dài lạ' if not ratio_ok else 'Hợp lý')
    dots = bool(ELLIPSIS_END_RE.search(text_vi))
    add('NO_TRAILING_ELLIPSIS', not dots, 'REVIEW',
        'Kết thúc bằng dấu lược (không có trong nguyên văn)' if dots else 'OK')
    # Tiêu đề ngắn (nguyên văn < HEADING_MAX_CHARS ký tự) không phải câu văn: không yêu cầu dấu kết câu.
    is_heading = (bool(source_text) and len(source_text) < HEADING_MAX_CHARS
                  and not re.search(r'[。！？]', source_text))
    if is_heading:
        add('ENDS_SENTENCE', True, 'REVIEW', 'Tiêu đề ngắn: không kiểm tra dấu kết câu')
    else:
        ends = text_vi.endswith(SENTENCE_END)
        add('ENDS_SENTENCE', ends, 'REVIEW', 'Không kết thúc câu' if not ends else 'OK')

    if any(not c['ok'] and c['level'] == 'FAIL' for c in checks):
        status = 'FAIL'
    elif any(not c['ok'] for c in checks):
        status = 'REVIEW'
    else:
        status = 'PASS'
    return {'status': status, 'checks': checks}


# ── 6. Hàm dịch chung ─────────────────────────────────────────────────────

def translate_unit(kind, source_text, ref, provider=None, *, context_tail='',
                   unit_id=None, chunk_range=None, rules=None, timeout=180, key=None):
    """Dịch MỘT đơn vị (cả văn bản hoặc một cửa sổ có ngữ cảnh). KHÔNG ghi DB.

    Trả dict:
      ok, text_vi, error, write_allowed,
      provenance: {provider, model_id, prompt_version, rules_version, rules_count,
                   gateway_version, unit_id, chunk_range, ref, kind},
      validation: {status, checks}
    write_allowed chỉ True khi status == PASS (D2).

    2026-11-14 (T167 Codex/Groq split): provider ∈ FORBIDDEN_TRANSLATE_PROVIDERS
    (groq/gemini) bị TỪ CHỐI CỨNG — raise PermissionError, không có cờ nào bật lại
    được qua tham số/env (đường dịch chỉ dùng codex).
    """
    provider = provider or DEFAULT_PROVIDER
    if provider in FORBIDDEN_TRANSLATE_PROVIDERS:
        raise PermissionError(
            f"Provider '{provider}' bị chặn cứng cho đường dịch T167 (2026-11-14) — "
            "chỉ dùng 'codex'. Xem FORBIDDEN_TRANSLATE_PROVIDERS trong t167_gateway.py.")
    if provider not in PROVIDERS:
        raise ValueError(f'Provider không hỗ trợ: {provider}')
    if rules is None:
        rules = load_active_rules()
    rv = rules_version(rules)
    spec = PROVIDERS[provider]
    model_id = spec['model_id']()
    prov = {'provider': provider, 'model_id': model_id, 'prompt_version': PROMPT_VERSION,
            'rules_version': rv, 'rules_count': len(rules), 'gateway_version': GATEWAY_VERSION,
            'unit_id': unit_id or ref, 'chunk_range': chunk_range, 'ref': ref, 'kind': kind}

    prompt = build_prompt(kind, source_text, rules, context_tail)
    text, err = spec['call'](prompt, timeout, key)
    if err:
        return {'ok': False, 'text_vi': None, 'error': err, 'write_allowed': False,
                'provenance': prov, 'validation': None}

    val = validate(source_text, text)
    return {'ok': True, 'text_vi': text, 'error': None,
            'write_allowed': val['status'] == 'PASS',
            'provenance': prov, 'validation': val}


def validate_json_card(text_vi):
    """Kiểm tra đầu ra dạng thẻ JSON (dùng cho dịch hồ sơ người). PASS khi là JSON object
    không rỗng; FAIL khi không parse được. Chữ Hán sót được xử lý ở bước hậu kiểm của app."""
    raw = (text_vi or '').strip()
    if raw.startswith('```'):
        raw = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw)
    try:
        obj = json.loads(raw)
    except Exception:
        return {'status': 'FAIL', 'checks': [{'check': 'JSON_PARSE', 'ok': False, 'level': 'FAIL',
                                              'note': 'Không parse được JSON'}]}
    ok = isinstance(obj, dict) and len(obj) > 0
    return {'status': 'PASS' if ok else 'FAIL',
            'checks': [{'check': 'JSON_OBJECT', 'ok': ok, 'level': 'FAIL',
                        'note': 'JSON object không rỗng' if ok else 'Không phải JSON object'}]}


def translate_prompt(kind, prompt, ref, provider=None, *, validator=None, timeout=180,
                     key=None, rules=None):
    """Dịch với PROMPT ĐÃ DỰNG SẴN (ví dụ thẻ hồ sơ người). Cùng hợp đồng với translate_unit:
    không ghi DB, write_allowed chỉ khi PASS. `validator(text) -> {status, checks}`;
    mặc định dùng validate_json_card.

    2026-11-14 (T167 Codex/Groq split): cùng chặn cứng provider groq/gemini như
    translate_unit — xem FORBIDDEN_TRANSLATE_PROVIDERS."""
    provider = provider or DEFAULT_PROVIDER
    if provider in FORBIDDEN_TRANSLATE_PROVIDERS:
        raise PermissionError(
            f"Provider '{provider}' bị chặn cứng cho đường dịch T167 (2026-11-14) — "
            "chỉ dùng 'codex'. Xem FORBIDDEN_TRANSLATE_PROVIDERS trong t167_gateway.py.")
    if provider not in PROVIDERS:
        raise ValueError(f'Provider không hỗ trợ: {provider}')
    if rules is None:
        rules = load_active_rules()
    spec = PROVIDERS[provider]
    prov = {'provider': provider, 'model_id': spec['model_id'](), 'prompt_version': PROMPT_VERSION,
            'rules_version': rules_version(rules), 'rules_count': len(rules),
            'gateway_version': GATEWAY_VERSION, 'unit_id': ref, 'chunk_range': None,
            'ref': ref, 'kind': kind}
    text, err = spec['call'](prompt, timeout, key)
    if err:
        return {'ok': False, 'text_vi': None, 'error': err, 'write_allowed': False,
                'provenance': prov, 'validation': None}
    val = (validator or validate_json_card)(text)
    return {'ok': True, 'text_vi': text, 'error': None,
            'write_allowed': val['status'] == 'PASS', 'provenance': prov, 'validation': val}


if __name__ == '__main__':
    # Chạy kiểm tra nhanh KHÔNG gọi nhà cung cấp: đọc rule và lập đơn vị.
    rules = load_active_rules()
    print(f'rules_active={len(rules)} rules_version={rules_version(rules)} '
          f'gateway={GATEWAY_VERSION} default_provider={DEFAULT_PROVIDER}')

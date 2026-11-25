"""Kiểm tra CHẤT LƯỢNG xác định (không dùng LLM) cho bản dịch DILA card.

Quyết định hiển thị không phụ thuộc prompt: nếu đầu ra vi phạm một kiểm tra dưới đây thì
caller coi như identity 'failed' (không lưu, không hiện). Các kiểm tra:

- HAN_LEAK        : Hán tự đứng ngoài ngoặc (trừ placeholder [[N:…]]), hoặc Hán 1 ký tự trong ngoặc
                    (vd "(是)" trong trường Tăng/Tục).
- GAIJI_LEAK      : ký tự gaiji còn nguyên dạng "[髟/未]".
- GLOSSARY_MISMATCH: thuật ngữ trong Glossary Lock có mặt trong nguồn nhưng bản dịch không dùng term_vi.
- PLACE_LOCK_MISMATCH: địa danh đã duyệt có mặt trong nguồn nhưng bản dịch không dùng đúng tên đã duyệt.
- NAME_LOCK_MISMATCH: tên người đã xác nhận có mặt trong nguồn nhưng bản dịch không dùng đúng tên.

Giới hạn (cố ý): không phát hiện được tên riêng bị TỰ PHIÊN ÂM khi tên đó chưa có trong bảng
đã duyệt — điều này cần bảng xác minh đầy đủ hơn và/hoặc duyệt của người.
"""
import re

_CJK = re.compile(
    '[㐀-䶿一-鿿豈-﫿\U00020000-\U0002a6df]')
_PLACEHOLDER = re.compile(r'\[\[N:[^\]]*\]\]')
_GAIJI = re.compile(r'\[[^\[\]]{1,12}/[^\[\]]{1,12}\]')
_PAREN = re.compile(r'[(（]([^()（）]*)[)）]')
_PAREN_INNER = re.compile(r'[(（][^()（）]*[)）]')  # cặp ngoặc trong cùng (để bóc lồng nhau)
_NUMERALS = set('一二三四五六七八九十')


def _issue(code, detected, message):
    return {'code': code, 'detected': detected, 'message': message, 'severity': 'HARD'}


def source_gaiji(source_text):
    """Gaiji [X/Y] có trong NGUỒN Hán. Có thì KHÔNG gửi LLM (cách b: chờ Admin duyệt)."""
    return sorted(set(_GAIJI.findall(source_text or '')))


def check_output(vi_text, source_text, glossary=None, place_lock=None, person_name_lock=None):
    """Trả list issue (rỗng = đạt). vi_text: chuỗi đầu ra (đã flatten); source_text: Hán nguồn."""
    issues = []
    src = source_text or ''
    text = vi_text or ''
    body = _PLACEHOLDER.sub('\x00', text)  # placeholder được phép chứa Hán

    # 1) Hán ngoài ngoặc (gaiji [X/Y] được tính riêng ở bước 2, không tính là Hán lọt).
    # Bóc ngoặc LỒNG từ trong ra ngoài: "(吳都法乘（塔銘）)" là 1 khối trong ngoặc.
    outside = _GAIJI.sub(' ', body)
    _prev = None
    while _prev != outside:
        _prev = outside
        outside = _PAREN_INNER.sub(' ', outside)
    for run in sorted(set(m.group(0) for m in re.finditer(
            '[㐀-䶿一-鿿豈-﫿\U00020000-\U0002a6df]+', outside))):
        issues.append(_issue('HAN_LEAK', run, f'Hán còn sót ngoài ngoặc: {run}'))
    # 1b) Hán 1 ký tự trong ngoặc (vd "(是)") — tên sách/niên hiệu luôn >= 2 ký tự
    for m in _PAREN.finditer(body):
        inner = m.group(1).strip()
        # Số thứ tự đề mục trong nguồn (（一）, （二）…) là hợp lệ, không phải Hán sót.
        if len(inner) == 1 and _CJK.fullmatch(inner) and inner not in _NUMERALS:
            issues.append(_issue('HAN_LEAK', m.group(0), f'Hán 1 ký tự trong ngoặc: {m.group(0)}'))

    # 2) Gaiji còn nguyên dạng
    for m in set(_GAIJI.findall(body)):
        issues.append(_issue('GAIJI_LEAK', m, f'Gaiji chưa xử lý: {m}'))

    low = text.casefold()

    # 3) Glossary Lock
    for g in (glossary or []):
        zh = (g.get('term_zh') or '').strip()
        vi = (g.get('term_vi') or '').strip()
        if zh and vi and zh in src and vi.casefold() not in low:
            issues.append(_issue('GLOSSARY_MISMATCH', zh,
                                 f'Thuật ngữ {zh} phải dịch là "{vi}"'))

    # 4) Địa danh đã duyệt
    for zh, vi in (place_lock or {}).items():
        if zh and vi and zh in src and vi.casefold() not in low:
            issues.append(_issue('PLACE_LOCK_MISMATCH', zh,
                                 f'Địa danh {zh} phải dùng "{vi}" (đã duyệt)'))

    # 5) Tên người đã xác nhận
    for zh, v in (person_name_lock or {}).items():
        nv = (v.get('name_vi') or '').strip()
        if zh and nv and zh in src and nv.casefold() not in low:
            issues.append(_issue('NAME_LOCK_MISMATCH', zh,
                                 f'Tên {zh} phải dùng "{nv}" (đã xác nhận)'))
    return issues

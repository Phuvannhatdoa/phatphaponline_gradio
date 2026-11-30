"""Hàm THUẦN (không DB) cho khối TÊN ĐÃ DUYỆT trong prompt dịch DILA Person.

Nguồn tra cứu (DB) do pending_name_resolver.approved_names đảm nhiệm; module này chỉ
lo: (1) chọn các chuỗi Hán ứng viên có mặt trong nguồn, (2) dựng khối prompt.
"""

MIN_LEN = 2  # như place_lock: tránh khớp ký tự đơn gây nhiễu


def candidate_hanzi(source_text, known_names, min_len=MIN_LEN):
    """Các tên Hán (từ known_names) xuất hiện trong source_text, khử trùng, giữ thứ tự xuất hiện."""
    src = source_text or ''
    seen = []
    for name in known_names or []:
        n = (name or '').strip()
        if len(n) >= min_len and n in src and n not in seen:
            seen.append(n)
    return seen


def render_approved_block(approved, exclude=None):
    """Khối prompt liệt kê tên đã duyệt. approved: {hán: tên_việt}; exclude: hán đã có khối khác.
    Trả '' nếu không có gì để liệt kê."""
    excl = set(exclude or ())
    items = sorted((h, v) for h, v in (approved or {}).items() if h not in excl and v)
    if not items:
        return ''
    lines = '\n'.join(f'  {h} → {v}' for h, v in items)
    return (
        '=== TÊN ĐÃ DUYỆT XUẤT HIỆN TRONG NGUỒN (BẮT BUỘC — dùng ĐÚNG tên này) ===\n'
        + lines + '\n'
        'Mọi cụm Hán trong nguồn KHÔNG có trong danh sách trên (và không có trong GLOSSARY, '
        'ĐỊA DANH hay TÊN NHÂN VẬT ở trên) là tên chưa xác nhận: viết [[N:<cụm Hán>]], '
        'KHÔNG phiên âm, KHÔNG dịch nghĩa thành tên.\n\n'
    )

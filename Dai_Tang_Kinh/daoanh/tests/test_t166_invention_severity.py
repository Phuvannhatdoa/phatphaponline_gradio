# -*- coding: utf-8 -*-
"""test_t166_invention_severity.py — T166 CANONICAL_INVENTION severity PHẢI
theo TỪNG tên bịa, không theo "lock có LOCKED nào không" (Admin chốt
2026-11-22). Xem canonical_lock._check_canonical_invention /
_invention_collides_with_locked.

Case chính (test_a000108_unrelated_locked_name_stays_warn) tái hiện ĐÚNG bug
thật bằng DB thật (data/lineage.db, chỉ đọc, mode=ro): A000108 (仁勇 →
Nhân Dũng, LOCKED qua name_vi_map.final+approved) có bio Hán nhắc tới
3 nhân vật không có authority (方會/白雲/保寧 → "Phương Hội"/"Bạch Vân"/
"Bảo Ninh"). Trước fix: CHỈ CẦN tên CHÍNH người A000108 đã LOCKED làm MỌI
tên bịa khác trong lock đó bị severity='HARD' → 422 identity_failed sai.
Sau fix: 3 tên này không đụng canonical_value nào đang LOCKED → WARN,
identity_status='review_required', KHÔNG chặn lưu (không 'failed').

Case fallback (test_invention_colliding_with_locked_stays_hard) xác nhận
HARD vẫn giữ khi tên bịa THẬT SỰ đụng 1 entry LOCKED (chung ít nhất 1 từ nội
dung với canonical_value đã khoá) — không làm mất khả năng chặn thật.
"""
import os
import sys
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from canonical_lock import (  # noqa: E402
    build_canonical_lock, post_assert, CanonicalLockEntry,
    _invention_collides_with_locked,
)

DB_PATH = os.path.join(BASE, 'data', 'lineage.db')
if not os.path.isfile(DB_PATH):
    # Worktree an toàn (AGENTS.md §21/dich-thuat-debug SKILL mục 6): file này
    # chạy trong 1 `git worktree` riêng cho task T166, mà `data/lineage.db`
    # bị `.gitignore` nên KHÔNG được checkout vào worktree mới (không copy
    # 1.4GB qua worktree). Fallback: đọc CHỈ-ĐỌC (mode=ro) thẳng từ DB thật
    # của cây chính — không ghi gì, không đụng cây chính. Đặt
    # T166_MAIN_TREE_DB nếu đường dẫn cây chính khác máy này.
    _MAIN_TREE_DB = os.environ.get('T166_MAIN_TREE_DB') or (
        'E:/Backup 2025/QuaiTieuTu/Anan Son/phatphaponline_gradio/truyenthua/'
        'visjs-app/Dai_Tang_Kinh/daoanh/data/lineage.db'
    )
    if os.path.isfile(_MAIN_TREE_DB):
        DB_PATH = _MAIN_TREE_DB


def _real_ro_conn():
    return sqlite3.connect(f'file:{DB_PATH}?mode=ro', uri=True, timeout=10)


# Bio Hán của A000108 — CHÍNH VĂN đọc từ `ttl_v2_source_records` (DILA_XML,
# qua app._t148_get_extra/_t148_dila_source_fields, đã verify bằng audit thủ
# công 2026-11-22: 34 Hán run, đúng 1 LOCKED ('仁勇'→'Nhân Dũng'), còn lại
# UNKNOWN_REVIEW — bao gồm 楊岐方會禪師/白雲端禪師/保寧, nguồn của 3 tên bịa
# test dưới dùng). Hardcode CHÍNH VĂN (không import app.py — load 49487 DILA
# XML record tốn ~15s) nhưng name_zh vẫn tra THẬT từ `people` (authority) để
# phát hiện sớm nếu dữ liệu A000108 đổi.
_A000108_BIO_ZH = (
    '生卒年不詳，楊岐方會禪師法嗣。四明人，俗姓竺。齠為大僧，通天台教，更衣謁雪竇'
    '明覺禪師。覺意其可任大法，誚之曰：央庠座主。師憤悱下山，望雪竇拜曰：我此生行'
    '脚參禪」道不過雪竇，誓不歸鄉。即往泐潭，踰紀疑情未泮。聞楊岐移雲蓋，能鈐鍵學'
    '者，直造其家。一語未及，頓明心印。岐沒，從同參白雲端禪師游，研極玄奧。後出世'
    '兩住保寧而終。法嗣有上方日益、景福日餘、月掌知淵等人。（《續傳燈錄》卷13、20）'
    ' 明州 江寧府保寧禪院 北宋'
)


def _a000108_res_src(conn):
    name_zh = conn.execute(
        "SELECT name_zh FROM people WHERE id='A000108'").fetchone()[0]
    assert name_zh == '仁勇', (
        f'A000108.name_zh đổi thành {name_zh!r} — cập nhật lại _A000108_BIO_ZH '
        'trước khi tin kết quả test này')
    return _A000108_BIO_ZH + ' ' + name_zh


def test_a000108_lock_has_exactly_one_unrelated_locked_entry():
    """Audit bước 1 (bắt buộc trước khi sửa) — xác nhận DB thật đúng như mô tả
    bug: lock của A000108 có ĐÚNG 1 entry LOCKED (chính người A000108), còn
    lại toàn UNKNOWN_REVIEW (không có authority cho 方會/白雲/保寧...)."""
    conn = _real_ro_conn()
    try:
        src = _a000108_res_src(conn)
        lock = build_canonical_lock(conn, src)
        locked = [e for e in lock if e.status == 'LOCKED']
        assert len(locked) == 1, f'Kỳ vọng đúng 1 entry LOCKED, thấy {len(locked)}'
        assert locked[0].source_form == '仁勇'
        assert locked[0].canonical_value == 'Nhân Dũng'
        unknown = [e for e in lock if e.status == 'UNKNOWN_REVIEW']
        assert len(unknown) >= 3, 'Phải còn nhiều Hán run UNKNOWN_REVIEW (không authority)'
    finally:
        conn.close()


def test_a000108_unrelated_locked_name_stays_warn():
    """Bug tái hiện + fix: 3 tên bịa không-có-authority (Phương Hội/Bạch Vân/
    Bảo Ninh — xuất phát từ 楊岐方會禪師/白雲端禪師/保寧 trong bio A000108)
    KHÔNG được báo HARD chỉ vì tên CHÍNH người A000108 (仁勇→Nhân Dũng) đang
    LOCKED trong cùng `lock`. Severity phải là WARN, identity_status phải là
    'review_required' (không phải 'failed') — tức KHÔNG chặn lưu/422."""
    conn = _real_ro_conn()
    try:
        src = _a000108_res_src(conn)
        lock = build_canonical_lock(conn, src)
        assert any(e.status == 'LOCKED' for e in lock), 'tiền đề: lock phải có 1 LOCKED'

        # Output giả định AI dịch bio, bịa thêm 3 tên không có authority (đúng
        # format "Thích X" để _extract_personlike_vi nhận diện — xem
        # canonical_lock._TITLE_PREFIX_RE).
        output = (
            'Nhân Dũng sinh năm không rõ, là pháp tự của Thiền Sư Thích Phương Hội. '
            'Người gặp Thích Bạch Vân rồi trụ trì chùa Thích Bảo Ninh.'
        )
        status, issues = post_assert(lock, output)
        inv = [i for i in issues if i['code'] == 'CANONICAL_INVENTION']
        assert len(inv) >= 1, 'Phải phát hiện ít nhất 1 tên bịa'
        for i in inv:
            assert i['severity'] == 'WARN', (
                f"{i['detected']!r} bị báo {i['severity']} — phải là WARN vì không "
                "đụng entry LOCKED nào (chỉ đụng tên KHÔNG liên quan của chính "
                "A000108)")
        assert status != 'failed', (
            f"identity_status={status!r} — không được 'failed' (422) khi mọi "
            "CANONICAL_INVENTION chỉ là WARN")
    finally:
        conn.close()


def test_invention_colliding_with_locked_stays_hard():
    """Fallback: tên bịa THẬT SỰ đụng 1 entry LOCKED (chung từ "Pháp" với tên
    đã khoá "Pháp Vân") vẫn phải HARD → identity_status='failed'. Không để
    fix WARN-hoá tất cả, mất khả năng chặn tên bịa giống/đổi tên đã khoá."""
    lock = [
        CanonicalLockEntry(
            source_form='法雲', normalized_form='法雲',
            entity_type='PERSON', canonical_id='A999999',
            canonical_value='Pháp Vân',
            authority_source='vn_person_authority.verified',
            authority_level=1.0, status='LOCKED', claims=[],
        ),
    ]
    # LLM bịa "Pháp Mây" (đổi "Vân" -> "Mây") — chia từ "Pháp" với tên đã khoá.
    assert _invention_collides_with_locked('Pháp Mây', lock) is True
    # Dùng title "Thiền Sư" (không nằm trong _AMBIGUOUS_TITLES) — "Thích Pháp
    # Mây" sẽ bị _COMMON_AFTER_TITLE lọc mất vì 'pháp' là từ thường sau danh
    # xưng mơ hồ "Thích" (xem canonical_lock._COMMON_AFTER_TITLE), không liên
    # quan tới logic đang test ở đây.
    status, issues = post_assert(lock, 'Thiền Sư Pháp Mây đến từ phương xa.')
    inv = [i for i in issues if i['code'] == 'CANONICAL_INVENTION']
    assert len(inv) >= 1
    assert all(i['severity'] == 'HARD' for i in inv)
    assert status == 'failed'


def test_invention_unrelated_to_locked_is_warn_not_hard():
    """Đối chứng trực tiếp cho `_invention_collides_with_locked`: tên bịa
    không chia từ nào với canonical_value đã khoá → False (WARN)."""
    lock = [
        CanonicalLockEntry(
            source_form='仁勇', normalized_form='仁勇',
            entity_type='PERSON', canonical_id='A000108',
            canonical_value='Nhân Dũng',
            authority_source='name_vi_map.final+approved',
            authority_level=1.0, status='LOCKED', claims=[],
        ),
    ]
    for invented in ('Phương Hội', 'Bạch Vân', 'Bảo Ninh'):
        assert _invention_collides_with_locked(invented, lock) is False, (
            f'{invented!r} không chia từ nào với "Nhân Dũng" — phải False (WARN)')

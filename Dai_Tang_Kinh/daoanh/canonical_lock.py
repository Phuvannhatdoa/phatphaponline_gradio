# ──────────────────────────────────────────────────────────────────────
# Canonical Lock Module (T166)
# SSOT identity guard for Vietnamese Buddhist person names
# ────────────────────────────────────────────────────────────────────

import re
import hashlib
import logging
import sqlite3
import unicodedata
from dataclasses import dataclass
from typing import Optional, List, Dict, Any, Tuple

# [T201] logger để _safe() KHÔNG nuốt lỗi im lặng
logger = logging.getLogger('canonical_lock')


# ---------------------------------------------------------------------------
# Dataclass for canonical lock entries
# ---------------------------------------------------------------------------

@dataclass
class CanonicalLockEntry:
    source_form: str
    normalized_form: str
    entity_type: str
    canonical_id: str
    canonical_value: str
    authority_source: str
    authority_level: float
    status: str
    claims: List[Any]


# ---------------------------------------------------------------------------
# Policy class for canonical lock rules
# ---------------------------------------------------------------------------

class Policy:
    """Policy rules for canonical lock validation."""
    MIN_TITLE_LENGTH = 1
    MAX_TITLE_LENGTH = 20
    ALLOWED_COMMON_WORDS = {'thích', 'trà', 'uống', 'tôi', 'bạn', 'người', 'thầy', 'cô', 'chú', 'bác'}
    INVENTION_SEVERITY = 'HARD'
    MOJIBAKE_SEVERITY = 'HARD'


# Policy unknown (SPEC §4) — cấu hình được, mặc định P-PARTIAL
POLICY_PARTIAL = 'P-PARTIAL'   # vẫn call LLM, chỉ gắn cờ
POLICY_STOP = 'P-STOP'         # KHÔNG call LLM → REVIEW_REQUIRED

# Giá trị cột `translation_rules.identity_lock_policy` (Phase 3 migration)
VALID_POLICIES = (POLICY_PARTIAL, POLICY_STOP)


# ---------------------------------------------------------------------------
# Title words to strip from VI names (honorific/buddhist titles as PREFIXES only)
# Compound titles like "Hòa Thượng", "Thiền Sư" are part of names, not stripped
# ---------------------------------------------------------------------------

_TITLE_WORDS = (
    'thích', 'thích ca', 'ca', 'ngài', 'trưởng lão', 'bhikkhu', 'bhikkhuni',
    'samanera', 'samaneri', 'đại sư', 'pháp', 'giác', 'huệ', 'trí', 'tuệ',
    'triết', 'đạo', 'nghệ', 'nghiệm', 'ứng', 'chứng', 'thần', 'thánh', 'hiền',
)

_PUNCT_RE = re.compile(r'[\s\W]+', re.UNICODE)
_HAN_RE = re.compile(r'[\u4e00-\u9fff]+')


# ---------------------------------------------------------------------------
# normalize_vi: strip honorific titles, NFC, casefold, strip punctuation
# ---------------------------------------------------------------------------

def normalize_vi(s: str) -> str:
    """Normalize VI for compare: strip honorific titles, NFC, casefold, strip punct."""
    if not s:
        return ''
    s = s.strip()
    # Repeatedly strip titles from start until no more matches
    # This handles "Thích Ca Đơn Hà" -> strip "Thích" -> "Ca Đơn Hà" -> strip "Ca" -> "Đơn Hà"
    changed = True
    while changed:
        changed = False
        for title in _TITLE_WORDS:
            pattern = rf'^{re.escape(title)}\s+'
            if re.match(pattern, s, re.IGNORECASE):
                s = re.sub(pattern, '', s, flags=re.IGNORECASE)
                changed = True
                break  # restart from first title
    # NFC normalize + casefold
    s = unicodedata.normalize('NFC', s).casefold()
    # Strip punctuation/space
    s = _PUNCT_RE.sub('', s)
    return s


# ---------------------------------------------------------------------------
# extract_maximal_han_runs: extract maximal Han runs ≥2 chars from text
# ---------------------------------------------------------------------------

def extract_maximal_han_runs(text: str) -> list[str]:
    """Extract maximal Han runs ≥2 chars from text.
    Không n-gram chồng lấp, chỉ chuỗi Hán liên tục dài nhất.
    Cap ~40 runs/prompt (SPEC §3.2).
    """
    if not text:
        return []
    runs = _HAN_RE.findall(text)
    # Filter ≥2 chars, unique, keep order of first appearance
    seen = set()
    maximal = []
    for run in runs:
        if len(run) >= 2 and run not in seen:
            seen.add(run)
            maximal.append(run)
    return maximal[:40]


# ---------------------------------------------------------------------------
# is_valid_vi: validate if text is proper Vietnamese
# ---------------------------------------------------------------------------

def is_valid_vi(text: str) -> bool:
    """Check if text is valid Vietnamese (contains VI chars after stripping titles)."""
    if not text:
        return False
    # Strip "Thích" title
    s = re.sub(r'(?:^|[，。；，\.!?])\s*([Tt]hích)\s+', '', text, flags=re.IGNORECASE)
    if not s.strip():
        return False
    # After stripping title, should have content
    normalized = normalize_vi(s)
    return len(normalized) > 0 and not normalized.isascii()


# ---------------------------------------------------------------------------
# can_lock_name_vi_map_row: điều kiện DUY NHẤT "dòng name_vi_map này
# canonical_lock có khoá được không" (T-person-approve QA lần 3, 2026-11-18)
# ---------------------------------------------------------------------------

def can_lock_name_vi_map_row(name_zh_row: Optional[str], name_vi_final: Optional[str],
                              people_name_zh: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """Điều kiện DUY NHẤT dùng ở MỌI nơi cần biết "dòng name_vi_map này có được
    `_query_all_sources` nguồn #6 (`name_vi_map.final+approved`, level 1.0 —
    xem `SOURCE_LEVELS` dưới) LOCK hay không" — tránh 3 nơi (endpoint ghi, badge
    resolver, script backfill) tự chép lại điều kiện rồi lệch nhau (bug QA3):

      1. `name_zh_row` phải là ĐÚNG 1 chuỗi Hán liên tục ≥2 ký tự. Kiểm bằng
         CHÍNH `extract_maximal_han_runs` ở trên (không chép regex tay): coi
         `name_zh_row` như một "văn bản" — nếu nó tự sinh ra đúng 1 run bằng
         chính nó thì đạt (toàn Hán, ≥2 ký tự); name_zh 1 chữ Hán (ví dụ
         '覺') hoặc có ký tự không phải Hán lẫn vào đều KHÔNG đạt, vì nguồn #6
         match SQL theo `name_zh IN (han_runs)` và `extract_maximal_han_runs`
         CHỈ giữ run ≥2 ký tự (`if len(run) >= 2` ở trên) — 1 chữ Hán không
         bao giờ nằm trong `han_runs`.
      2. `is_valid_vi(name_vi_final)` phải đúng (tên Việt có dấu thật — không
         phải ASCII thuần, và không phải chỉ còn từ danh hiệu sau khi
         `normalize_vi` bóc hết tiền tố như đạo/pháp/trí/huệ/giác).
      3. Khi gọi có `people_name_zh` (Hán gốc THẬT của người này trong bảng
         `people`): `name_zh_row` phải TRÙNG `people_name_zh`. Khác đi tức là
         dòng name_vi_map vừa ghi đã phải giữ/đặt name_zh của MỘT DÒNG KHÁC
         (hoặc để NULL) để tránh đụng UNIQUE(name_vi, name_zh) — nguồn #6 xây
         lock từ Hán gốc của NGƯỜI NÀY sẽ không bao giờ khớp name_zh lệch đó.
         Bỏ `people_name_zh=None` khi gọi nơi `name_zh_row` CHÍNH LÀ giá trị
         vừa dùng để ghi (đã chắc trùng, không cần so lại).

    Trả `(locked, reason)` — `reason=None` khi `locked=True`, ngược lại là
    câu giải thích tiếng Việt (dùng trực tiếp cho `warning` API / báo cáo).
    """
    name_zh_row = (name_zh_row or '').strip()
    name_vi_final = (name_vi_final or '').strip()

    # [Phương án A, Admin chốt 2026-11-18, QA4 mục 4 ca B06] Kiểm "name_zh đã
    # ghi lệch với name_zh GỐC của người này" TRƯỚC khi báo "chưa có name_zh".
    # Lý do: khi `people_name_zh` không rỗng nhưng `name_zh_row` rỗng/NULL (ví
    # dụ nhánh fallback UNIQUE phải ghi NULL để tránh đụng dòng khác), đây
    # KHÔNG phải "người này chưa có name_zh" (người này CÓ name_zh gốc, chỉ là
    # dòng name_vi_map vừa ghi không giữ được nó) — báo nhầm "chưa có name_zh"
    # khiến Admin tưởng người này thiếu dữ liệu nguồn, trong khi nguyên nhân
    # thật là UNIQUE conflict. Thứ tự cũ (kiểm "chưa có name_zh" trước) che
    # mất lý do thật trong đúng case này (ca B06).
    if people_name_zh is not None and name_zh_row != (people_name_zh or '').strip():
        return False, (
            f'name_zh đã ghi ({name_zh_row!r}) lệch với name_zh gốc của người này '
            f'({(people_name_zh or "(rỗng)")!r}) — do đụng ràng buộc UNIQUE(name_vi, '
            f'name_zh) phải giữ/đặt name_zh khác; canonical_lock KHÔNG khoá được.'
        )
    if not name_zh_row:
        return False, (
            'Người này chưa có name_zh (chữ Hán gốc) — canonical_lock không có '
            'gì để đối chiếu nên KHÔNG khoá được tên này.'
        )
    if not is_valid_vi(name_vi_final):
        return False, (
            f'Tên "{name_vi_final}" không hợp lệ theo canonical_lock.is_valid_vi '
            '(tên không dấu, hoặc chỉ còn từ danh hiệu sau khi bỏ tiền tố như '
            'đạo/pháp/trí/huệ/giác) — canonical_lock không nhận là tên Việt hợp lệ '
            'nên KHÔNG khoá được, dù đã lưu vào name_vi_map.'
        )
    if extract_maximal_han_runs(name_zh_row) != [name_zh_row]:
        return False, (
            f'name_zh "{name_zh_row}" không phải 1 chuỗi Hán liên tục ≥2 ký tự — '
            'extract_maximal_han_runs chỉ giữ chuỗi Hán ≥2 ký tự nên nguồn #6 '
            '(name_vi_map) không bao giờ khớp IN (han_runs), dù đã ghi approved_by.'
        )
    return True, None


# ---------------------------------------------------------------------------
# guard_locks_name: QUYẾT ĐỊNH CUỐI "guard thật có khoá đúng tên này không"
# (T-person-approve Phương án A, Admin chốt 2026-11-18)
# ---------------------------------------------------------------------------

def guard_locks_name(conn, name_zh: Optional[str], name_vi: Optional[str],
                      written_zh: Optional[str] = None
                      ) -> Tuple[bool, Optional[str], List[Dict[str, Any]]]:
    """Điều kiện DUY NHẤT quyết định `approved=true` + badge 🟢 "Đã duyệt"
    (Phương án A, Admin chốt 2026-11-18): gọi CHÍNH `build_canonical_lock`
    (guard thật — đúng hàm `translate_with_guard`/`post_check_translation`
    dùng khi dịch) với `source_text=name_zh`, rồi xem có entry nào
    `source_form == name_zh`, `entity_type == 'PERSON'`,
    `status == 'LOCKED'`, `canonical_value == name_vi` không.

    [QA4 ca C03/B05/B06/B08, Admin chốt 2026-11-18] `name_zh` PHẢI LUÔN LÀ
    Hán danh CHÍNH THỨC của người này (`people.name_zh`) — KHÔNG PHẢI name_zh
    thực tế đã ghi vào 1 dòng `name_vi_map` cụ thể (dòng đó có thể LỆCH, do
    nhánh fallback UNIQUE phải giữ/đặt name_zh của MỘT DÒNG KHÁC hoặc NULL).
    Lần sửa đầu (gọi build_canonical_lock bằng chính name_zh đã ghi, có thể
    LỆCH với người) đã SAI ở ca C03: dòng name_vi_map của A003 giữ name_zh CŨ
    "道信禪師" (khác hẳn `people.name_zh`="道信" của A003) — build_canonical_lock
    vô tình khoá ĐƯỢC chuỗi "道信禪師" với đúng name_vi, khiến hàm báo
    `locked=True` dù Hán danh THẬT "道信" của A003 KHÔNG hề được khoá. Ngược
    lại, ca B07/B08 (2 người CÙNG name_zh, CÙNG name_vi muốn lưu) cho thấy:
    nếu gọi build_canonical_lock bằng CHÍNH `people.name_zh` (dù dòng
    name_vi_map riêng của B08 phải ghi NULL vì đụng UNIQUE với B07) thì vẫn
    LOCKED đúng — vì B07 đã khoá sẵn CHÍNH chuỗi Hán đó với CHÍNH tên đó, và
    "guard có khoá đúng (name_zh, name_vi) này không" không quan tâm dòng DB
    nào đứng ra cung cấp lock, chỉ quan tâm text/tên có LOCKED hay không.
    Do đó hàm này KHÔNG còn so khớp `written_zh` với `name_zh` để quyết định
    — chỉ dùng CHÍNH `name_zh` (Hán danh gốc) để hỏi build_canonical_lock.

    Args:
        conn: sqlite3 connection (đọc DB thật hoặc DB test).
        name_zh: Hán danh CHÍNH THỨC của người này (`people.name_zh`) — ĐÂY
            là text được build_canonical_lock(conn, name_zh) kiểm.
        name_vi: tên Việt vừa lưu/đang kiểm (name_vi_final).
        written_zh: (tuỳ chọn) name_zh THỰC TẾ vừa ghi vào dòng name_vi_map
            riêng của người này (có thể khác `name_zh` nếu đụng UNIQUE phải
            giữ/đặt name_zh khác hoặc NULL) — CHỈ dùng để sinh "lý do nhanh"
            rõ hơn (qua `can_lock_name_vi_map_row`) khi không locked, KHÔNG
            ảnh hưởng quyết định `locked` cuối (luôn theo build_canonical_lock
            trên CHÍNH `name_zh`).

    Trả `(locked, reason, conflicts)`:
        locked    : True CHỈ khi build_canonical_lock khoá ĐÚNG name_zh này
                    với ĐÚNG name_vi này.
        reason    : None khi locked=True; câu giải thích tiếng Việt khi False.
        conflicts : [] khi không phải CONFLICT; khi entry khớp source_form
                    nhưng status=='CONFLICT', list các claim đang tranh chấp
                    [{'authority_source':..., 'canonical_value':...}, ...]
                    (gồm cả claim đang đứng đầu nhóm CONFLICT).
    """
    name_zh = (name_zh or '').strip()
    name_vi = (name_vi or '').strip()

    if not name_vi:
        return False, 'Tên Việt rỗng — không có gì để khoá.', []

    # "Lý do nhanh" — KHÔNG quyết định locked, chỉ dùng để trả reason cụ thể
    # hơn cho các case rõ ràng (thiếu name_zh / lệch gốc / name_zh 1 chữ /
    # name_vi không hợp lệ) mà không cần tự phân tích entries bên dưới.
    # So `written_zh` (name_zh THỰC TẾ của dòng riêng người này) với `name_zh`
    # (Hán danh gốc) — lệch sẽ sinh đúng câu "lệch gốc" dù không ảnh hưởng
    # quyết định `locked` cuối.
    _quick_locked, quick_reason = can_lock_name_vi_map_row(
        written_zh if written_zh is not None else name_zh, name_vi,
        people_name_zh=name_zh)

    entries = build_canonical_lock(conn, name_zh) if name_zh else []
    match = None
    for e in entries:
        if e.source_form == name_zh and e.entity_type == 'PERSON':
            match = e
            break

    if match is None:
        reason = quick_reason or (
            f'name_zh "{name_zh}" không sinh ra đúng 1 chuỗi Hán liên tục '
            '≥2 ký tự khớp build_canonical_lock (ví dụ name_zh rỗng, 1 chữ, '
            'hoặc lẫn ký tự không phải Hán) — canonical_lock KHÔNG khoá được.'
        )
        return False, reason, []

    if match.status == 'CONFLICT':
        conflicts = [{'authority_source': match.authority_source,
                      'canonical_value': match.canonical_value}]
        for c in (match.claims or []):
            item = {'authority_source': c.get('authority_source'),
                    'canonical_value': c.get('canonical_value')}
            if item not in conflicts:
                conflicts.append(item)
        names_str = '; '.join(
            f"{c['authority_source']}={c['canonical_value']!r}" for c in conflicts
        )
        return False, (
            f'name_zh "{name_zh}" đang CONFLICT giữa nhiều nguồn khác tên '
            f'({names_str}) — canonical_lock không tự chọn 1 tên, KHÔNG khoá được.'
        ), conflicts

    if match.status != 'LOCKED':
        return False, (
            quick_reason or
            f'name_zh "{name_zh}" chỉ ở mức {match.status} (authority_source='
            f'{match.authority_source!r}, level={match.authority_level}) — '
            'chưa đủ flag LOCK.'
        ), []

    if match.canonical_value != name_vi:
        return False, (
            f'canonical_lock đã LOCK name_zh "{name_zh}" với tên khác: '
            f'"{match.canonical_value}" (nguồn {match.authority_source}) — '
            f'không khớp tên "{name_vi}" vừa lưu.'
        ), []

    return True, None, []


# ---------------------------------------------------------------------------
# simulate_write_lock_impact: chặn ghi làm MẤT khoá của người khác
# (T-person-approve, Admin chốt 2026-11-18)
# ---------------------------------------------------------------------------

def simulate_write_lock_impact(conn, exclude_person_id: str,
                                candidate_name_zh: List[str],
                                write_fn) -> Dict[str, Any]:
    """Mô phỏng THẬT một lượt ghi trong SAVEPOINT rồi luôn ROLLBACK, để biết
    "việc ghi này có làm người KHÁC (khác `exclude_person_id`) đang LOCKED
    chuyển sang CONFLICT/không khoá được không" — KHÔNG để lại dấu vết nào
    trên `conn`/DB dù kết quả là gì (hàm tự dọn savepoint trong mọi trường hợp,
    kể cả khi `write_fn` raise exception).

    Vì sao không chỉ so `people.name_zh`: canonical_lock khoá theo VĂN BẢN
    Hán (`source_form`, xem `_query_all_sources` — khoá theo
    `name_zh IN (han_runs)`, KHÔNG theo `dila_id`). Nhiều người đồng âm
    (cùng name_zh) CHIA SẺ cùng 1 entry LOCK/CONFLICT. Do đó bài toán
    "ghi của A có làm B mất khoá không" phải đo bằng CHÍNH
    `build_canonical_lock(conn, V)` cho từng chuỗi Hán `V` có thể bị ảnh
    hưởng — TRƯỚC và SAU khi mô phỏng ghi — không suy đoán qua ID.

    Args:
        conn: sqlite3 connection đang mở (cùng transaction của endpoint gọi).
        exclude_person_id: id (dila_id) của người ĐANG được sửa — loại khỏi
            danh sách "người khác bị ảnh hưởng" khi liệt kê `peers`.
        candidate_name_zh: các chuỗi Hán danh CẦN theo dõi trước/sau — tối
            thiểu gồm Hán danh GỐC (`people.name_zh`) của người đang sửa, và
            (nếu có) name_zh HIỆN TẠI trên dòng `name_vi_map` riêng của người
            đó trước khi ghi (nhánh fallback UNIQUE có thể giữ nguyên giá trị
            này — một chuỗi Hán của MỘT NGƯỜI KHÁC còn sót lại từ một lần đụng
            UNIQUE trước đó — nhưng vẫn nâng `approved_by`/`name_vi_final` lên
            mức LOCK, vô tình tạo claim mới cho chuỗi đó).
        write_fn: callable(conn) -> Any — chạy ĐÚNG câu SQL ghi thật, KHÔNG tự
            commit/rollback. Giá trị trả về được giữ trong `write_result` để
            caller tái dùng (vd: locked/lock_warning/lock_conflicts của chính
            người đang sửa), tránh phải ghi + tính lại guard 2 lần cho cùng 1
            mục đích.

    Trả dict:
        {
          'blocked': bool,            # True khi có >=1 người KHÁC bị mất khoá
                                       # (peers non-empty) HOẶC khi mất 1 khoá
                                       # có chủ KHÔNG xác định được (owner rỗng
                                       # — [Admin chốt bổ sung 2026-11-19, QA9
                                       # ca 5a/5b/5c/5d; mở rộng QA10 ca
                                       # 2a/2d: ÁP DỤNG NGAY CẢ khi những chủ
                                       # THẬT còn lại chỉ là chính người đang
                                       # sửa — xem 'affected' dưới); tự đổi
                                       # khoá CỦA CHÍNH MÌNH mà KHÔNG có nguồn
                                       # owner rỗng nào khác cùng khoá giá trị
                                       # đó KHÔNG BAO GIỜ blocked (xem
                                       # 'self_locked').
          'affected': [                # [] khi blocked=False
            {'name_zh': str, 'locked_value': str,
             'peers': [{'id': str, 'name_vi': str}, ...]},  # luôn non-empty;
                                  # 1 peer có thể là {'id': '(không rõ chủ)',
                                  # 'name_vi': None} khi CÓ >=1 nguồn khoá
                                  # owner rỗng/không xác định bị mất theo —
                                  # peer này XUẤT HIỆN CÙNG LÚC với peer thật
                                  # khác nếu có (ca QA10 2a: '(không rõ chủ)'
                                  # + B thật trong CÙNG 1 entry `peers`,
                                  # không ưu tiên 1 trong 2 rồi bỏ cái còn
                                  # lại), và CŨNG xuất hiện khi những chủ
                                  # THẬT còn lại chỉ là chính exclude_person_id
                                  # (ca QA10 2d: owner rỗng + chính người sửa
                                  # cùng khoá 1 giá trị — vẫn 409, không rơi
                                  # vào 'self_locked').
            ...
          ],
          'self_locked': [             # broke=True nhưng peers=[] VÀ owner
                                       # xác định CHÍNH LÀ exclude_person_id
                                       # VÀ không có nguồn owner rỗng nào khác
                                       # cùng khoá giá trị đó (không chặn) —
                                       # để caller cảnh báo đúng khi khoá đến
                                       # từ 1 nguồn authority riêng của chính
                                       # người này. owner rỗng/không xác định
                                       # KHÔNG BAO GIỜ rơi vào đây, dù những
                                       # chủ THẬT còn lại là ai — đã chuyển
                                       # sang 'affected' (chặn), xem trên.
            {'name_zh': str, 'locked_value': str, 'authority_source': str,
             'owner': str},  # owner LUÔN = exclude_person_id (không còn None
                             # — [QA9] trường hợp owner rỗng đã bị chặn ở trên
                             # thay vì rơi vào đây). `authority_source` là
                             # nguồn ĐÚNG mà owner là exclude_person_id (qua
                             # `_own_source_for`), KHÔNG phải nguồn "đứng đầu"
                             # của nhóm (có thể là 1 nguồn owner rỗng khác —
                             # ca QA9 5d) — caller CHỈ dùng câu "chính người
                             # này" khi owner == exclude_person_id (luôn đúng
                             # ở đây).
            ...
          ],
          'write_result': <giá trị write_fn(conn) trả về>,
        }

    Lưu ý: hàm này LUÔN rollback savepoint của chính nó trước khi return —
    DB/connection sau khi gọi ở trạng thái Y HỆT trước khi gọi (0 thay đổi),
    bất kể `blocked` là gì. Caller (endpoint) tự quyết định có ghi THẬT
    (gọi lại `write_fn(conn)` lần 2, ngoài savepoint này, rồi `conn.commit()`)
    khi `blocked=False`.
    """
    values: List[str] = []
    seen = set()
    for v in candidate_name_zh:
        v = (v or '').strip()
        if v and v not in seen:
            seen.add(v)
            values.append(v)

    # [QA9 fix, 2026-11-19] So khớp "có phải chính người đang sửa không" PHẢI
    # chuẩn hoá (strip + không phân biệt hoa/thường) — canonical_id ghi trong
    # các bảng authority (vn_person_authority.dila_id, person_name_correction
    # .person_id, ...) có thể lệch case so với `exclude_person_id` (chính
    # dila_id/person_id truyền vào từ endpoint) dù CÙNG là 1 người (ca QA9
    # 4a: 'a4' vs 'A4') — so sánh y hệt (==) trước đây coi nhầm là "người
    # khác", khiến người tự sửa tên của chính mình tự chặn chính mình (409
    # sai). KHÔNG áp dụng chuẩn hoá này khi hiển thị `id` cho Admin (giữ
    # nguyên case gốc đọc từ `people`, xem vòng lặp `peer_owner_ids` dưới) —
    # chỉ dùng để QUYẾT ĐỊNH ai là "người khác".
    def _norm_id(s: Optional[str]) -> str:
        return (s or '').strip().casefold()

    norm_exclude = _norm_id(exclude_person_id)

    def _all_lock_owners(vv: str, locked_value: str):
        """[QA8 fix, 2026-11-19, Admin chốt — Lỗi 1] Trả TOÀN BỘ chủ khoá
        (canonical_id THẬT: dila_id/person_id) của giá trị `locked_value` đang
        LOCK cho chuỗi Hán `vv` — quét TẤT CẢ nguồn trong `_LOCK_FLAGS` qua
        `_query_all_sources`, KHÔNG chỉ nguồn "best" mà `build_canonical_lock`/
        `_apply_lock_threshold` giữ lại.

        Vì sao cần hàm riêng (Lỗi 1 QA8): khi 2+ nguồn LOCK CÙNG 1
        `canonical_value` văn bản (vd 2 người đồng âm cùng duyệt tên
        "Trí Thường", hoặc A tự khoá qua vn_person_authority trong khi B khoá
        CÙNG tên qua name_vi_map), `_apply_lock_threshold` nhóm theo
        (source_form, entity_type) và KHÔNG coi là CONFLICT vì chỉ có 1 giá
        trị VI duy nhất trong nhóm — nó chỉ giữ lại 1 `CanonicalLockEntry`
        "best" (theo SOURCE_PRIORITY/level) và BỎ SÓT canonical_id của (các)
        nguồn còn lại. `_snapshot` bản cũ lấy `match.canonical_id` của entry
        "best" này — nếu "best" tình cờ chính là người đang sửa, mọi chủ
        khoá KHÁC dùng chung giá trị đó biến mất khỏi snapshot (ca L1, L2,
        L2b, L8; ca thật 大慧: A008270 lưu phải thấy đủ A013280/A018083/
        A033811 và các chủ khác, không chỉ 1).

        Owner rỗng (cid NULL/'' trong DB — nguồn không ghi dila_id/person_id
        thật) bị loại khỏi tập `owners` trả về — không bịa ra 1 "người" không
        xác định bằng 1 canonical_id giả.

        [QA10 fix, 2026-11-19, Admin chốt bổ sung — Lỗi 2d] Trả THÊM cờ
        `has_empty_owner` (bool): True khi CÓ ÍT NHẤT 1 dòng khoá
        `locked_value` này mà owner rỗng/NULL — dù tập `owners` (chủ THẬT)
        không rỗng (ví dụ còn 1 nguồn khác owner=CHÍNH người đang sửa). Trước
        bản fix này, việc loại owner rỗng khỏi `owners` làm MẤT thông tin
        "còn 1 nguồn khoá không xác định được chủ cũng đang dựa vào giá trị
        này" — khi `owners` còn lại chỉ có đúng người đang sửa, caller
        (`_snapshot`/vòng lặp chính) tưởng nhầm đây là tự khoá thuần (an
        toàn, 200) và ghi đè mất luôn khoá chủ-rỗng đó mà không ai biết (ca
        2d, qa10/qa10_cases.py). Cờ này cho phép caller CHẶN (409) đúng ca
        này mà KHÔNG đổi hành vi của ca tự khoá thuần không có owner rỗng.
        """
        owners = set()
        has_empty_owner = False
        for sf, cvi, cid, etype, asrc, _alvl, _table in _query_all_sources(conn, [vv]):
            if sf != vv or etype != 'PERSON' or asrc not in _LOCK_FLAGS:
                continue
            if cvi != locked_value:
                continue
            cid = (cid or '').strip()
            if cid:
                owners.add(cid)
            else:
                has_empty_owner = True
        return owners, has_empty_owner

    def _own_source_for(vv: str, locked_value: str) -> Optional[str]:
        """[QA9 fix, 2026-11-19] Trả `authority_source` của ĐÚNG dòng mà chủ
        khoá (canonical_id, chuẩn hoá) là CHÍNH `exclude_person_id` — KHÔNG
        dùng `match.authority_source` của nguồn "đứng đầu" nhóm (nguồn
        `_apply_lock_threshold` chọn theo SOURCE_PRIORITY).

        Vì sao cần: khi 1 giá trị VI được NHIỀU nguồn cùng khoá (không
        CONFLICT vì cùng giá trị văn bản — ví dụ `vn_person_authority` có
        `dila_id` RỖNG/không xác định CÙNG khoá 1 giá trị với
        `person_name_correction` của CHÍNH người đang sửa), nguồn "đứng đầu"
        theo SOURCE_PRIORITY có thể là nguồn KHÔNG xác định được chủ (owner
        rỗng), trong khi nguồn THẬT thuộc về chính người đang sửa lại có
        priority thấp hơn. Dùng `match.authority_source` (nguồn đứng đầu) để
        báo "khoá bởi nguồn riêng của chính người này" sẽ trích dẫn SAI 1
        nguồn không hề thuộc về họ (ca QA9 5d: `vn_person_authority.verified`
        owner rỗng đứng đầu nhóm, `person_name_correction.applied` của chính
        A5 đứng sau nhưng mới là nguồn thật). Có nhiều dòng khớp → ưu tiên
        theo CÙNG thứ tự SOURCE_PRIORITY rồi authority_level như
        `_apply_lock_threshold`, để nhất quán với cách chọn "best" ở nơi khác.
        """
        best = None
        for sf, cvi, cid, etype, asrc, alvl, _table in _query_all_sources(conn, [vv]):
            if sf != vv or etype != 'PERSON' or asrc not in _LOCK_FLAGS:
                continue
            if cvi != locked_value:
                continue
            if _norm_id(cid) != norm_exclude:
                continue
            tbl = asrc.split('.')[0]
            pri = SOURCE_PRIORITY.index(tbl) if tbl in SOURCE_PRIORITY else 99
            key = (pri, -alvl)
            if best is None or key < best[0]:
                best = (key, asrc)
        return best[1] if best else None

    def _snapshot(vs):
        snap = {}
        for v in vs:
            entries = build_canonical_lock(conn, v)
            match = next(
                (e for e in entries if e.source_form == v and e.entity_type == 'PERSON'),
                None)
            if match is not None and match.status == 'LOCKED':
                # [QA8 fix, 2026-11-19, Admin chốt — Lỗi 1] owners = TOÀN BỘ
                # chủ khoá thật của match.canonical_value (không chỉ
                # canonical_id của entry "best" như bản QA7 — xem
                # _all_lock_owners ở trên). KHÔNG suy qua people.name_zh (một
                # người B có thể là chủ khoá dù B không có chữ Hán đó trong
                # people.name_zh, ví dụ B khoá qua vn_person_authority cho 1
                # alias/biến thể khác — ca E1).
                owners, has_empty_owner = _all_lock_owners(v, match.canonical_value)
                snap[v] = (True, match.canonical_value, match.authority_source, owners,
                           has_empty_owner)
            else:
                snap[v] = (False, None, None, frozenset(), False)
        return snap

    if not values:
        return {'blocked': False, 'affected': [], 'self_locked': [],
                'write_result': write_fn(conn)}

    before = _snapshot(values)

    conn.execute('SAVEPOINT t_wbol')
    try:
        write_result = write_fn(conn)
        after = _snapshot(values)
    finally:
        conn.execute('ROLLBACK TO t_wbol')
        conn.execute('RELEASE t_wbol')

    # [QA6 fix, 2026-11-18] "Mất khoá" chỉ có nghĩa khi khoá đó thuộc về
    # NGƯỜI KHÁC (peer khác dila_id dùng chung name_zh). Nếu danh sách
    # peers rỗng — khoá duy nhất liên quan tới chính người đang sửa (dù
    # đến từ name_vi_map của chính họ, hay từ nguồn authority riêng của
    # chính họ như vn_person_authority.verified / person_name_correction
    # .applied) — thì KHÔNG được coi là "mất khoá người khác": không chặn
    # (không 409). Trước đây `broke` tự nó quyết định `blocked` mà không
    # cần peers non-empty, nên mọi lần người tự sửa tên của chính mình (dù
    # không ai khác bị ảnh hưởng, affected toàn `peers: []`) đều bị 409 sai
    # (ca X1: A020 — duy nhất có name_zh đó; C10 của QA5).
    affected = []
    self_locked = []
    for v in values:
        was_locked, was_value, was_source, was_owners, was_has_empty = before[v]
        is_locked, is_value, _is_source, _is_owners, _is_has_empty = after[v]
        broke = was_locked and not (is_locked and is_value == was_value)
        if not broke:
            continue
        # [QA8 fix, 2026-11-19, Admin chốt — Lỗi 1+2+3] "Người khác" = TẤT CẢ
        # chủ khoá của chuỗi Hán đang khoá (mọi nguồn trong `_LOCK_FLAGS` có
        # canonical_value = giá trị đang khoá, xem `_all_lock_owners`), TRỪ
        # người đang sửa — KHÔNG chỉ chủ của nguồn "best"/đứng đầu (bug QA7:
        # `was_owner` cũ chỉ là canonical_id của 1 entry, bỏ sót chủ khác
        # dùng chung giá trị khoá — ca L1, L2, L2b, L8, và ca thật 大慧).
        # Chủ khoá không khớp ĐÚNG 1 dòng `people` (kể cả lệch hoa/thường —
        # ca L6: vn_person_authority.dila_id='b6' nhưng people.id='B6') VẪN
        # tính là người khác, không bao giờ bỏ qua (Lỗi 2) — dò lại không
        # phân biệt hoa/thường+khoảng trắng, nếu vẫn không khớp (ca L3:
        # 'B3_NOT_IN_PEOPLE' không tồn tại trong people) thì dùng owner thô.
        # `affected` liệt kê TOÀN BỘ người bị ảnh hưởng, không chỉ 1 (Lỗi 3).
        # [QA9 fix, 2026-11-19] So "người khác" dùng `_norm_id` (chuẩn hoá
        # strip+casefold) thay vì so y hệt (==) — canonical_id ghi trong các
        # nguồn authority có thể lệch case với `exclude_person_id` dù CÙNG 1
        # người (ca 4a: 'a4' vs 'A4' tự chặn chính mình). `id` hiển thị trong
        # `peers` cho NGƯỜI KHÁC thật vẫn giữ nguyên case gốc đọc từ DB/`people`
        # (xem tra `people` dưới) — chuẩn hoá chỉ dùng để QUYẾT ĐỊNH.
        peer_owner_ids = sorted(o for o in was_owners if o and _norm_id(o) != norm_exclude)
        # [QA10 fix, 2026-11-19, Admin chốt bổ sung — Lỗi 2d, phương án 1]
        # Khoá có chủ RỖNG/không xác định (`was_has_empty`) mà việc ghi làm
        # MẤT khoá đó PHẢI luôn chặn (409) — KỂ CẢ khi những chủ THẬT còn lại
        # (`was_owners`) chỉ là chính người đang sửa (`peer_owner_ids` rỗng).
        # Lý do: `_all_lock_owners` loại owner rỗng khỏi `was_owners` nên khi
        # was_owners chỉ còn đúng exclude_person_id, bản cũ coi đây là "tự
        # khoá thuần" (an toàn, 200) — nhưng thực ra CÒN 1 nguồn khoá khác,
        # không xác định được chủ, CŨNG đang dựa vào đúng giá trị `was_value`
        # này và cũng bị ghi đè/mất theo (ca 2d, qa10/qa10_cases.py: owner
        # rỗng của vn_person_authority + person_name_correction của chính
        # người sửa, cùng khoá 1 giá trị). "Không xác định được ai bị hại"
        # KHÔNG có nghĩa "không ai bị hại" — xem ca 5a/5b/5c/5d (QA9) áp dụng
        # cùng nguyên tắc khi was_owners hoàn toàn rỗng; ca 2d/2a mở rộng
        # nguyên tắc này sang cả khi was_owners không rỗng nhưng toàn là
        # chính người đang sửa, hoặc có CẢ owner rỗng VÀ peer thật khác.
        # [QA11 phòng thủ, 2026-11-19] Thêm `or not was_owners`: nếu khoá bị
        # phá mà KHÔNG tìm được chủ nào (không peer, không owner rỗng) thì
        # không được rơi vào self_locked/200 (sẽ ghi owner = người sửa sai).
        # Hiện không kích hoạt được với SOURCE_LEVELS/LOCK_THRESHOLD hiện tại.
        if peer_owner_ids or was_has_empty or not was_owners:
            peers = []
            for owner in peer_owner_ids:
                prow = conn.execute(
                    "SELECT id, name_vi FROM people WHERE id = ?", (owner,)
                ).fetchone()
                if not prow:
                    # So khớp an toàn, không phân biệt hoa/thường + khoảng
                    # trắng — dữ liệu authority có thể lưu dila_id/person_id
                    # lệch case so với people.id thật (ca L6).
                    prow = conn.execute(
                        "SELECT id, name_vi FROM people "
                        "WHERE upper(trim(id)) = upper(trim(?))", (owner,)
                    ).fetchone()
                if prow:
                    peers.append({'id': prow['id'], 'name_vi': prow['name_vi']})
                else:
                    # [Lỗi 2] Không khớp bất kỳ dòng `people` nào — VẪN tính
                    # là người khác, KHÔNG rơi về self_locked/200. Không có
                    # record thật nên name_vi=None; id giữ owner thô (ca L3)
                    # để caller/Admin biết chính xác chủ khoá đang ghi gì.
                    peers.append({'id': owner, 'name_vi': None})
            if was_has_empty:
                # [QA10 fix — ca 2a/2c tái khẳng định] `affected` phải liệt
                # kê ĐỦ mọi người/nguồn thật sự mất khoá — kể cả khi đã có
                # peer thật khác (ca 2a: B1 THẬT + '(không rõ chủ)' CÙNG lúc),
                # không ưu tiên 1 trong 2 rồi bỏ cái còn lại.
                peers.append({'id': '(không rõ chủ)', 'name_vi': None})
            affected.append({
                'name_zh': v,
                'locked_value': was_value,
                'peers': peers,
            })
        else:
            # Chủ khoá là CHÍNH người đang sửa (mọi owner trong `was_owners`
            # chuẩn hoá khớp `exclude_person_id`) VÀ không có nguồn owner rỗng
            # nào khác cùng khoá giá trị này (`was_has_empty=False`) — không
            # ai khác bị ảnh hưởng, không chặn. `authority_source` lấy từ
            # `_own_source_for` (ĐÚNG dòng owner=chính mình), KHÔNG lấy
            # `was_source` (nguồn "đứng đầu" nhóm theo SOURCE_PRIORITY — có
            # thể là 1 nguồn KHÁC owner rỗng/không xác định đứng cao hơn
            # trong CÙNG nhóm giá trị, ca QA9 5d) — app.py CHỈ dùng câu
            # "nguồn riêng của chính người này" khi `owner == exclude_person_id`,
            # và nguồn nêu ra phải là nguồn THẬT của chính người đó.
            self_locked.append({
                'name_zh': v,
                'locked_value': was_value,
                'authority_source': _own_source_for(v, was_value) or was_source,
                'owner': exclude_person_id,
            })

    return {
        'blocked': bool(affected),
        'affected': affected,
        'self_locked': self_locked,
        'write_result': write_result,
    }


# ---------------------------------------------------------------------------
# _check_canonical_invention: detect invented person-like VI names
# ---------------------------------------------------------------------------

def _check_canonical_invention(output: str, lock: list[CanonicalLockEntry],
                                allowed_by_entity: dict) -> list[dict]:
    """CANONICAL_INVENTION (SPEC §6) — tên người hóa-dạng-VI trong output
    KHÔNG thuộc allowed_vi_set của bất kỳ entity nào trong lock.
    Dùng chung _extract_personlike_vi (case-sensitive + vị trí title + allowlist).
    """
    issues: list[dict] = []
    rendered = _extract_personlike_vi(output)
    if not rendered:
        return issues

    # Gom toàn bộ biến thể VI hợp lệ (mọi entity trong lock)
    all_allowed: set[str] = set()
    for vi_set in (allowed_by_entity or {}).values():
        for a in vi_set:
            if a:
                all_allowed.add(a)
    for e in (lock or []):
        if e.canonical_value:
            all_allowed.add(normalize_vi(e.canonical_value))
        for c in (e.claims or []):
            v = c.get('canonical_value') if isinstance(c, dict) else None
            if v:
                all_allowed.add(normalize_vi(v))
    # Title suffix ("Đại sư", "Hòa Thượng") là từ chức vị, không phải tên
    for t in ('đạisư', 'hòathượng', 'thiềnsư', 'trưởnglão', 'ngài', 'thích'):
        all_allowed.add(t)

    # [Admin chốt 2026-11-22, T166 cổng danh tính] Severity PHẢI theo TỪNG tên
    # bịa, KHÔNG theo "lock (toàn bộ source_text) có LOCKED nào không" như bản
    # cũ dưới đây (bug đã xác minh bằng DB thật — xem
    # tests/test_t166_invention_severity.py ca A000108): `lock` được build từ
    # CẢ bio dài (build_canonical_lock(conn, _res_src) — app.py:23110), nên
    # chỉ cần CHÍNH người đang dịch có tên (`people.name_zh`) đã LOCKED (rất
    # thường gặp — ví dụ A000108 '仁勇'→'Nhân Dũng' LOCKED) thì MỌI tên bịa
    # KHÁC trong bio (nhân vật được bio nhắc tới, không có authority — ví dụ
    # 'Phương Hội'/'Bạch Vân'/'Bảo Ninh' tách từ 方會/白雲/保寧 trong bio
    # A000108, cả 3 đều chỉ UNKNOWN_REVIEW, không hề liên quan tới entry
    # LOCKED của chính A000108) đều bị gắn severity='HARD' — chặn lưu (422
    # identity_failed) sai, không phải lỗi thật.
    #
    # Fix: HARD CHỈ khi tên bịa THẬT SỰ "đụng" 1 entry LOCKED — có chung ít
    # nhất 1 từ nội dung (bỏ từ chức vị _TITLE_TOKENS) với canonical_value của
    # entry đó (rủi ro LLM đổi/viết sai 1 tên ĐÃ khoá, ví dụ tên khoá "Pháp
    # Vân" bị LLM bịa thành "Pháp Mây" — share từ "Pháp" → vẫn HARD). Không
    # đụng entry LOCKED nào → WARN (vào hàng đợi review, KHÔNG 422) — đúng ý
    # SPEC §6.3 "cảnh báo" cho tên hoàn toàn không liên quan tới authority.
    for name in rendered:
        if _phrase_matches_any_allowed(name, all_allowed):
            continue
        norm = normalize_vi(name)
        if not norm:
            continue
        severity = 'HARD' if _invention_collides_with_locked(name, lock) else 'WARN'
        issues.append({
            'code': 'CANONICAL_INVENTION',
            'severity': severity,
            'detected': name,
            'message': f'Tên người tự sáng tạo không có trong authority: {name}',
        })
    return issues


def _invention_collides_with_locked(name: str, lock: list[CanonicalLockEntry]) -> bool:
    """True nếu tên bịa `name` (đã chắc KHÔNG khớp allowed_vi_set — nếu khớp
    thì `_phrase_matches_any_allowed` đã lọc trước khi hàm này được gọi) có
    chung ÍT NHẤT 1 từ nội dung (bỏ từ chức vị `_TITLE_TOKENS`) với
    `canonical_value` của MỘT entry đang `status == 'LOCKED'` trong `lock`.
    Đây là tiêu chí "tên đụng mục LOCKED" theo quyết định Admin 2026-11-22 —
    không dùng so khớp đầy đủ như `_phrase_matches_any_allowed` (tên đã chắc
    không khớp đầy đủ rồi) mà chỉ cần trùng 1 từ nội dung là đủ nghi vấn giữ
    HARD (tên bịa gần giống/đổi 1 chữ của tên đã khoá); không trùng từ nào
    thì không có gì để "đụng" → WARN."""
    name_words = {w.lower() for w in name.split() if w.lower() not in _TITLE_TOKENS}
    if not name_words:
        return False
    for e in (lock or []):
        if e.status != 'LOCKED' or not e.canonical_value:
            continue
        locked_words = {w.lower() for w in e.canonical_value.split()
                         if w.lower() not in _TITLE_TOKENS}
        if name_words & locked_words:
            return True
    return False


# ---------------------------------------------------------------------------
# _check_canonical_mismatch: CANONICAL_IDENTITY_MISMATCH (SPEC §6)
# ---------------------------------------------------------------------------

# Entity type nào HARD_FAIL khi mismatch; BUDDHIST_TERM 1-char chỉ WARN
_HARD_MISMATCH_TYPES = frozenset({'PERSON', 'PLACE', 'DHARMA_NAME', 'TEMPLE',
                                  'DYNASTY', 'ERA', 'LINEAGE'})

# Bảng chữ cái Việt — dựng character-class TỰ ĐỘNG theo case thật.
#
# ⚠️ KHÔNG dùng range thô:
#   - `À-Ỹ` (U+00C0–U+1EF9) chứa CẢ chữ thường (đ=U+0111, ă=U+0103) → nuốt
#     hết lowercase ("Hòa Thượng An Lẫm đến đây" bị parse thành tên dài).
#   - Liệt kê tay thì THIẾU chữ có dấu (à á ả ã ạ ầ ế ử …).
# ⇒ Sinh class từ 2 khối Unicode tiếng Việt + lọc `.isupper()`/`.islower()`.
_VN_BASE = 'AĂÂBCDĐEÊGHIKLMNOÔƠPQRSTUƯVXY'


def _build_vn_class(upper: bool) -> str:
    """Character-class chữ cái Việt (đủ dấu) theo case yêu cầu.
    ⚠️ Phải cover TỚI U+01FF vì Ơ = U+01A0, Ư = U+01AF (nằm ngoài
    Latin Extended-A U+017F) — thiếu chúng thì "Đơn" chỉ match "Đơ".
    ⚠️ Phải BẮT ĐẦU từ U+0041 để có chữ ASCII n/a/y/... — bắt đầu ở U+00C0
    thì "Đơn" chỉ match "Đơ" (thiếu 'n').
    """
    chars: list[str] = []
    for lo, hi in ((0x0041, 0x024F),   # ASCII + Latin-1 + Ext-A + Ext-B (Ơ Ư)
                   (0x1EA0, 0x1EF8)):  # Latin Extended Additional (dấu VI)
        for cp in range(lo, hi + 1):
            ch = chr(cp)
            if ch.isalpha() and ch.isupper() == upper:
                chars.append(ch)
    for ch in _VN_BASE:
        if (ch.isupper() == upper) and ch not in chars:
            chars.append(ch)
    return ''.join(re.escape(c) for c in chars)


_VN_UP = _build_vn_class(True)
_VN_LO = _build_vn_class(False)


# Honorific VI — CASE-SENSITIVE (title-case) để "tôi thích trà" không khớp
# ("thích" viết thường ≠ "Thích" danh xưng). SPEC §20.2 #12.
#
# ⚠️ Vị trí: KHÔNG bắt buộc đầu câu — trong văn dịch "Thích X" thường đứng
# sau giới từ ("là Thích X", "do Thích X"). Bộ lọc thật sự là:
#   (1) honorific đúng case  +  (2) tên phía sau viết HOA (proper noun)
#   +  (3) tên đó không phải từ thường.
_TITLE_PREFIX_RE = re.compile(
    r'\b(Thích Ca|Thích|ngài|Ngài|Hòa Thượng|Thiền Sư|Đại sư|Trưởng lão)'
    r'\s+'
    r'((?:[' + _VN_UP + r'][' + _VN_LO + r']*)'
    r'(?:\s+[' + _VN_UP + r'][' + _VN_LO + r']*)*)'
)
# Honorific mơ hồ — sau nó có thể là từ thường ("tôi thích ăn", "thích trà")
# ⇒ cần lọc từ thường. Còn "Đại sư / Thiền Sư / Hòa Thượng / Trưởng lão"
# gần như LUÔN đi kèm tên riêng ("Đại sư Pháp Vân") ⇒ không lọc.
_AMBIGUOUS_TITLES = frozenset({'Thích', 'Thích Ca', 'ngài', 'Ngài'})
# Từ thường có thể đứng sau title trong câu đời thường (SPEC §20.2 #12)
_COMMON_AFTER_TITLE = frozenset({
    'trà', 'uống', 'ăn', 'làm', 'nói', 'xem', 'nghe', 'đi', 'lại', 'thế',
    'vậy', 'rất', 'nhiều', 'ít', 'thật', 'rồi', 'chưa', 'được', 'phải',
    'tôi', 'bạn', 'chúng', 'tăng', 'pháp', 'mà', 'và', 'hoặc', 'nhưng',
    'học', 'tu', 'giảng', 'dạy', 'thọ', 'sống', 'chết', 'làm', 'hiện',
})
# Từ chức vị đứng TRONG tên (bỏ khi so subsequence) — không phải tên riêng
_TITLE_TOKENS = frozenset({
    'hòa', 'thượng', 'thiền', 'sư', 'đại', 'trưởng', 'lão', 'ngài',
    'thích', 'ca', 'tôn', 'đại', 'đạo',
})


# 2026-11-16 (phương án A, Admin đồng ý): từ đứng ĐẦU một tên tác phẩm/thể loại thư tịch
# Phật giáo. Khi cụm viết hoa đi sau honorific mà bắt đầu bằng các từ này thì đó là TÊN
# SÁCH, không phải tên người. Ví dụ: "Thiền Sư Ngữ Lục" (語錄 — tên tác phẩm), không phải
# người tên "Ngữ Lục". Chỉ kiểm từ ĐẦU cụm (không loại mọi lần xuất hiện) để không bỏ
# sót tên người thật có chữ như "Pháp Tập" hay "Pháp Kinh".
# KHÔNG đưa 'lục' (Lục Tổ) hay 'văn' (Văn Thù) vào: đó là tên người thật.
_WORK_TITLE_HEAD = frozenset({'ngữ', 'kinh', 'luận', 'truyện'})


def _extract_personlike_vi(output: str) -> list[str]:
    """Trích các cụm tên-người-hóa-dạng-VI trong output.
    Case-sensitive honorific + proper-noun viết HOA + loại từ thường.
    Trả về list[str] (giữ nguyên honorific trong cụm, vd "Hòa Thượng An Lẫm").
    Bỏ qua cụm có từ đầu thuộc _WORK_TITLE_HEAD (tên tác phẩm, không phải người).
    """
    found: list[str] = []
    for m in _TITLE_PREFIX_RE.finditer(output or ''):
        title = m.group(1) or ''
        name = (m.group(2) or '').strip()
        if not name:
            continue
        if name.split()[0].lower() in _WORK_TITLE_HEAD:
            continue
        # (3) Chỉ lọc từ thường cho honorific mơ hồ ("Thích ăn", "thích trà")
        if title in _AMBIGUOUS_TITLES:
            words = name.split()
            if words[0].lower() in _COMMON_AFTER_TITLE:
                continue
            if len(words) == 1 and words[0].lower() in _COMMON_AFTER_TITLE:
                continue
        found.append(name)
    return found


def _phrase_matches_any_allowed(phrase: str, allowed: set[str]) -> bool:
    """True nếu BẤT KỲ subsequence liên tiếp của `phrase` (sau khi bỏ từ
    chức vị) khớp một giá trị trong `allowed`.
    Xử lý "Hòa Thượng An Lẫm" vs canonical "An Lẫm" (tên chức vị đứng trong tên).
    """
    if not phrase:
        return False
    # Bỏ từ chức vị, giữ lại các từ còn lại
    core = [w for w in phrase.split() if w.lower() not in _TITLE_TOKENS]
    if not core:
        core = phrase.split()
    n = len(core)
    for i in range(n):
        for j in range(i + 1, n + 1):
            sub = ' '.join(core[i:j])
            norm = normalize_vi(sub)
            if norm and norm in allowed:
                return True
    # So cả cụm (trường hợp không có từ chức vị nào bị lọc)
    if normalize_vi(phrase) in allowed:
        return True
    return False


def _allowed_vi_by_source_form(lock: list[CanonicalLockEntry]) -> dict[str, set[str]]:
    """Gom MỌI biến thể VI đã biết theo `source_form` (bỏ entity_type).
    Fix false HARD_FAIL khi cùng 1 Hán có nhiều entity class:
    `少林寺` → term "chùa Thiếu Lâm" (LOCKED) + place "Thiếu Lâm Tự".
    SPEC §3.4: allowed_vi_set = mọi biến thể VI đã biết của entity đó.
    """
    out: dict[str, set[str]] = {}
    for e in lock:
        if not e.source_form:
            continue
        bucket = out.setdefault(e.source_form, set())
        if e.canonical_value:
            bucket.add(normalize_vi(e.canonical_value))
        for c in (e.claims or []):
            v = c.get('canonical_value') if isinstance(c, dict) else None
            if v:
                bucket.add(normalize_vi(v))
    return out


def _check_canonical_mismatch(output: str, lock: list[CanonicalLockEntry]) -> list[dict]:
    """CANONICAL_IDENTITY_MISMATCH (SPEC §6).

    ⚠️ Trigger đúng (sửa mâu thuẫn §6 vs §6.3):
      §6 ghi "match_by_maximal_han_run(output, entry.source_form)" nhưng §6.3
      lại đòi output THUẦN TIẾNG VIỆT ("Thích Đơn Hà Mật") → HARD_FAIL.
      Output dịch không chứa Hán ⇒ trigger theo Han-run trong output VÔ DỤNG.
      ⇒ Trigger đúng: Hán CÓ trong **source** (lock build từ source ⇒ chắc chắn),
        và output có render tên (person-like VI) — thì tên đó PHẢI là biến thể
        hợp lệ của entry. Không render gì ⇒ không có gì để so ⇒ không flag
        (tránh false fail khi dịch đoạn văn bỏ qua tên).
    """
    issues: list[dict] = []
    if not output or not lock:
        return issues

    rendered = _extract_personlike_vi(output)
    allowed_by_sf = _allowed_vi_by_source_form(lock)
    out_norm = normalize_vi(output)

    for e in lock:
        if e.status != 'LOCKED' or not e.source_form or not e.canonical_value:
            continue
        variants = allowed_by_sf.get(e.source_form) or set()
        # Đã chứa 1 biến thể hợp lệ (kể cả alias của entity khác cùng Hán) → PASS
        if any(v and v in out_norm for v in variants):
            continue

        term_len1 = (e.entity_type == 'BUDDHIST_TERM' and len(e.source_form) < 2)

        if not rendered:
            # Output KHÔNG render tên nào. Không chứng minh được tên sai, nhưng
            # cũng không xác nhận được tên đúng ⇒ WARN (không HARD) để admin
            # duyệt, thay vì im lặng coi là pass/trusted.
            # (R4: unknown an toàn hơn invented "trông như đúng")
            if term_len1:
                continue
            issues.append({
                'code': 'LOCKED_NAME_NOT_RENDERED',
                'severity': 'WARN',
                'detected': e.source_form,
                'canonical_id': e.canonical_id,
                'entity_type': e.entity_type,
                'expected': e.canonical_value,
                'message': (f'{e.source_form} → canonical "{e.canonical_value}" '
                            f'({e.canonical_id}) không xuất hiện trong output'),
            })
            continue

        # Output CÓ render tên nhưng KHÔNG phải biến thể hợp lệ → LLM đã bịa
        # / đổi tên ⇒ HARD (trừ term 1-char chỉ WARN — SPEC §20.2 #11)
        hard = (e.entity_type in _HARD_MISMATCH_TYPES) or \
               (e.entity_type == 'BUDDHIST_TERM' and not term_len1)
        issues.append({
            'code': 'CANONICAL_IDENTITY_MISMATCH',
            'severity': 'HARD' if hard else 'WARN',
            'detected': e.source_form,
            'canonical_id': e.canonical_id,
            'entity_type': e.entity_type,
            'expected': e.canonical_value,
            'rendered': rendered,
            'message': (f'{e.source_form} → canonical bắt buộc "{e.canonical_value}" '
                        f'({e.canonical_id}) không xuất hiện trong output'),
        })
    return issues

def build_canonical_lock_candidate_person(source_text: str) -> CanonicalLockEntry:
    """Build a candidate person entry from source text."""
    # Extract name after "Thích"
    pattern = r'(?:^|[，。；，\.!?])\s*([Tt]hích)\s+([A-Za-zÀ-ÿ\u00c0-\u024f][A-Za-zÀ-ÿ\u00c9\u00cb-\u024f\'-]*)'
    name = ''
    for m in re.finditer(pattern, source_text, re.IGNORECASE):
        name = m.group(2).strip()
        if name:
            break
    # Compute normalized forms
    normalized_form = normalize_vi(source_text)
    # Derive canonical_value as the full name after "Thích"
    canonical_value = name if name else source_text
    # Entity type default to PERSON
    entity_type = 'PERSON'
    canonical_id = hashlib.sha256(normalized_form.encode('utf-8')).hexdigest()[:8]
    authority_source = 'name_vi_map.name_vi_final'
    authority_level = 0.7
    status = 'CANDIDATE'
    claims = []
    return CanonicalLockEntry(
        source_form=source_text,
        normalized_form=normalized_form,
        entity_type=entity_type,
        canonical_id=canonical_id,
        canonical_value=canonical_value,
        authority_source=authority_source,
        authority_level=authority_level,
        status=status,
        claims=claims,
    )


# ---------------------------------------------------------------------------
# build_canonical_lock_conflict: build conflict entries
# ---------------------------------------------------------------------------

def build_canonical_lock_conflict(entries: list[CanonicalLockEntry]) -> CanonicalLockEntry:
    """Build a conflict entry from existing entries."""
    # Find entries with same normalized_form but different canonical_value
    groups: dict[str, list[CanonicalLockEntry]] = {}
    for e in entries:
        groups.setdefault(e.normalized_form, []).append(e)
    conflicts = [g for g in groups.values() if len(g) > 1]
    if not conflicts:
        # Return first entry as-is if no conflict
        return entries[0] if entries else CanonicalLockEntry(
            source_form='', normalized_form='', entity_type='',
            canonical_id='', canonical_value='',
            authority_source='', authority_level=0.0, status='',
            claims=[]
        )
    # Return the first conflicting group's first entry as representative
    return conflicts[0][0]


# ---------------------------------------------------------------------------
# build_canonical_lock_glossary_term: build glossary term entry
# ---------------------------------------------------------------------------

def build_canonical_lock_glossary_term(term: str, definition: str) -> CanonicalLockEntry:
    """Build a glossary term entry."""
    normalized = normalize_vi(term)
    canonical_id = hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:8]
    return CanonicalLockEntry(
        source_form=term,
        normalized_form=normalized,
        entity_type='GLOSSARY',
        canonical_id=canonical_id,
        canonical_value=term,
        authority_source='glossary',
        authority_level=1.0,
        status='LOCKED',
        claims=[],
    )


# ---------------------------------------------------------------------------
# build_canonical_lock_locked_person: build locked person entry
# ---------------------------------------------------------------------------

def build_canonical_lock_locked_person(canonical_value: str, authority_level: float = 1.0) -> CanonicalLockEntry:
    """Build a locked person entry."""
    normalized = normalize_vi(canonical_value)
    canonical_id = hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:8]
    return CanonicalLockEntry(
        source_form=canonical_value,
        normalized_form=normalized,
        entity_type='PERSON',
        canonical_id=canonical_id,
        canonical_value=canonical_value,
        authority_source='name_vi_map.name_vi_final',
        authority_level=authority_level,
        status='LOCKED',
        claims=[],
    )


# ---------------------------------------------------------------------------
# build_canonical_lock_locked_place: build locked place entry
# ---------------------------------------------------------------------------

def build_canonical_lock_locked_place(canonical_value: str) -> CanonicalLockEntry:
    """Build a locked place entry."""
    normalized = normalize_vi(canonical_value)
    canonical_id = hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:8]
    return CanonicalLockEntry(
        source_form=canonical_value,
        normalized_form=normalized,
        entity_type='PLACE',
        canonical_id=canonical_id,
        canonical_value=canonical_value,
        authority_source='place_vi_map',
        authority_level=1.0,
        status='LOCKED',
        claims=[],
    )


# ---------------------------------------------------------------------------
# build_canonical_lock_mojibake_rejected: detect and reject mojibake
# ---------------------------------------------------------------------------

def build_canonical_lock_mojibake_rejected(text: str) -> bool:
    """Detect if text contains mojibake (double-encoded UTF-8)."""
    # Simple heuristic: if text contains replacement char or invalid sequences
    if '\ufffd' in text:  # Unicode replacement character
        return True
    # Check for double-encoded patterns (e.g., %C3%A9 instead of é)
    try:
        text.encode('utf-8').decode('utf-8')
    except (UnicodeDecodeError, UnicodeEncodeError):
        return True
    return False


# ---------------------------------------------------------------------------
# build_lock_prompt_section: build the prompt lock section for T165
# ---------------------------------------------------------------------------

def build_lock_prompt_section(lock: list[CanonicalLockEntry]) -> str:
    """Build prompt lock section (SPEC T166 §5).
    Wording = CONSTRAINT, không phải "suggestion/hint/example".
    """
    if not lock:
        return ''
    locked = [e for e in lock if e.status == 'LOCKED']
    candidates = [e for e in lock if e.status == 'CANDIDATE']
    conflicts = [e for e in lock if e.status == 'CONFLICT']
    unknowns = [e for e in lock if e.status == 'UNKNOWN_REVIEW']

    L: list[str] = []
    L.append('=== LOCKED CANONICAL CONTEXT (BẮT BUỘC, KHÔNG ĐỔI) ===')
    if locked:
        for e in sorted(locked, key=lambda x: (x.entity_type, x.canonical_value)):
            L.append(f'{e.source_form} → {e.canonical_value}  '
                     f'[{e.entity_type} {e.canonical_id}]  authority={e.authority_source}')
    else:
        L.append('(không có mục nào)')
    L.append('')

    L.append('=== CANDIDATE (đề xuất máy, CHỈ ĐỀ XUẤT — không bắt buộc) ===')
    if candidates:
        for e in sorted(candidates, key=lambda x: (x.entity_type, x.canonical_value)):
            L.append(f'{e.source_form} → {e.canonical_value}  '
                     f'[{e.entity_type} {e.canonical_id}]  '
                     f'({e.authority_source}, level={e.authority_level})')
    else:
        L.append('(không có mục nào)')
    L.append('')

    L.append('=== CONFLICT (NGUỒN XUNG ĐỘT — KHÔNG tự chọn, giữ nguyên Hán) ===')
    if conflicts:
        for e in sorted(conflicts, key=lambda x: x.source_form):
            vals = ' | '.join(sorted({
                (c.get('canonical_value') or '') for c in (e.claims or [])
                if isinstance(c, dict) and c.get('canonical_value')
            }))
            L.append(f'{e.source_form}  [{e.entity_type} {e.canonical_id}]  '
                     f'claims: {vals or e.canonical_value}')
    else:
        L.append('(không có mục nào)')
    L.append('')

    L.append('=== UNKNOWN / REVIEW (GIỮ HÁN, KHÔNG SÁNG TÁC) ===')
    if unknowns:
        for e in sorted(unknowns, key=lambda x: x.source_form):
            L.append(e.source_form)
        L.append('→ Giữ nguyên Hán cho các tên ở mục này. KHÔNG tự đặt tên Việt.')
    else:
        L.append('(không có mục nào)')
    return '\n'.join(L)


# ---------------------------------------------------------------------------
# t166_lock_fingerprint: generate fingerprint for constitution_hash
# ---------------------------------------------------------------------------

def t166_lock_fingerprint(lock: list[CanonicalLockEntry]) -> str:
    """Generate fingerprint for constitution_hash.
    Only LOCKED entries contribute (sorted).
    Returns sha256[:16] or '' if no LOCKED.
    """
    locked = [e for e in lock if e.status == 'LOCKED']
    if not locked:
        return ''
    parts = []
    for e in sorted(locked, key=lambda x: x.normalized_form):
        parts.append(f"{e.normalized_form}:{e.canonical_value}:{e.entity_type}:{e.authority_source}")
    blob = '|'.join(parts).encode('utf-8')
    return hashlib.sha256(blob).hexdigest()[:16]


# ---------------------------------------------------------------------------
# pre_assert: pre-assertion check before adding to lock
# ---------------------------------------------------------------------------

def pre_assert(lock: list[CanonicalLockEntry], output: str = '',
               allowed_by_entity: Optional[dict] = None,
               policy: str = POLICY_PARTIAL) -> Tuple[str, list[dict]]:
    """Pre-assertion TRƯỚC khi gọi LLM (SPEC §5 bước 3).

    Trả về ('pass'|'review_required'|'failed', issues[]).

    Policy P-PARTIAL (mặc định): unknown/CONFLICT vẫn CHO gọi LLM, chỉ gắn cờ.
    Policy P-STOP (Admin flag)   : KHÔNG gọi LLM → REVIEW_REQUIRED.

    ⚠️ `UNCONTROLLED_PROPER_NAME` = token khớp authority nhưng CHƯA gán status
       (bug phân loại) → STOP Ở CẢ 2 policy (§4.1).
    """
    if allowed_by_entity is None:
        allowed_by_entity = _build_allowed_by_entity(lock)

    issues: list[dict] = []

    # §4.1 UNCONTROLLED_PROPER_NAME — có canonical_value nhưng status rỗng/lạ
    for e in (lock or []):
        if e.canonical_value and e.status not in (
                'LOCKED', 'CANDIDATE', 'CONFLICT', 'UNKNOWN_REVIEW'):
            issues.append({
                'code': 'UNCONTROLLED_PROPER_NAME',
                'severity': 'HARD',
                'detected': e.source_form,
                'message': (f'{e.source_form} khớp authority nhưng chưa phân loại '
                            f'(status={e.status!r}) — lỗi build lock'),
            })
    if issues:
        return 'failed', issues

    # Mojibake trong chính source/entry
    if build_canonical_lock_mojibake_rejected(output or ''):
        issues.append({'code': 'MOJIBAKE', 'severity': 'HARD',
                       'message': 'Phát hiện mojibake trong đầu vào'})
        return 'failed', issues

    # CONFLICT / UNKNOWN_REVIEW → gắn cờ (không chặn ở P-PARTIAL)
    n_conflict = sum(1 for e in (lock or []) if e.status == 'CONFLICT')
    n_unknown = sum(1 for e in (lock or []) if e.status == 'UNKNOWN_REVIEW')
    if n_conflict:
        issues.append({'code': 'CONFLICT', 'severity': 'WARN',
                       'message': f'{n_conflict} nguồn xung đột — không tự chọn, giữ Hán'})
    if n_unknown:
        issues.append({'code': 'UNKNOWN_REVIEW', 'severity': 'WARN',
                       'message': (f'{n_unknown} maximal Hán run chưa có authority '
                                   f'— giữ nguyên Hán, không sáng tác tên VI')})
    if issues and policy == POLICY_STOP:
        return 'failed', issues
    return ('review_required' if issues else 'pass'), issues


# ---------------------------------------------------------------------------
# post_assert: post-assertion check after adding to lock
# ---------------------------------------------------------------------------

def post_assert(lock: list[CanonicalLockEntry], output: str,
                 allowed_by_entity: Optional[dict] = None,
                 entity_assertions: Optional[list] = None) -> Tuple[str, list[dict]]:
    """Post-assertion: check if output should be accepted or rejected.
    Trả về (identity_status, identity_issues[]) — SPEC §6:
      HARD (CANONICAL_IDENTITY_MISMATCH / CANONICAL_INVENTION / MOJIBAKE) → 'failed'
      WARN (TERM_LEN1_MISMATCH)                                          → 'review_required'
      không có issue                                                      → 'pass'
    """
    if allowed_by_entity is None:
        allowed_by_entity = _build_allowed_by_entity(lock)

    # 1. LOCKED mismatch (CANONICAL_IDENTITY_MISMATCH) — SPEC §6
    issues = _check_canonical_mismatch(output, lock)

    # 2. Invented person-like VI (CANONICAL_INVENTION) — SPEC §6
    issues += _check_canonical_invention(output, lock, allowed_by_entity)

    # 3. Mang cờ UNKNOWN_REVIEW / CONFLICT từ lock sang response (SPEC §4.1
    #    "P-PARTIAL: vẫn dịch + giữ Hán + flag"; §3.3 conflict → HITL).
    #    ⇒ identity_status='review_required' ⇒ cache KHÔNG trusted, serve DRAFT.
    n_unknown = sum(1 for e in (lock or []) if e.status == 'UNKNOWN_REVIEW')
    n_conflict = sum(1 for e in (lock or []) if e.status == 'CONFLICT')
    if n_unknown:
        issues.append({
            'code': 'UNKNOWN_REVIEW', 'severity': 'WARN',
            'message': (f'{n_unknown} maximal Hán run chưa có authority — '
                        f'giữ nguyên Hán, không sáng tác tên Việt'),
        })
    if n_conflict:
        issues.append({
            'code': 'CONFLICT', 'severity': 'WARN',
            'message': f'{n_conflict} nguồn xung đột — không tự chọn, route HITL',
        })

    # 4. Mojibake
    if build_canonical_lock_mojibake_rejected(output):
        issues.append({'code': 'MOJIBAKE', 'severity': 'HARD',
                       'message': 'Phát hiện mojibake trong output'})

    # P8.1 extension: merge entity assertion results (backward compat: skip if None)
    if entity_assertions is not None:
        _P8_HARD = {'mismatch', 'repeated_fail', 'type_error_hard'}
        _P8_WARN = {'missing', 'unknown_key', 'overlap', 'multi_candidate', 'type_error_review'}
        for _a in entity_assertions:
            if _a.assertion_status in _P8_HARD:
                issues.append({
                    'code': f'P8_{_a.assertion_status.upper()}',
                    'severity': 'HARD',
                    'key': _a.key,
                    'target_surface': _a.target_surface,
                    'message': (
                        f"P8 entity {_a.key}: assertion_status={_a.assertion_status}, "
                        f"surface='{_a.target_surface}', canonical='{_a.canonical_value}'"
                    ),
                })
            elif _a.assertion_status in _P8_WARN:
                issues.append({
                    'code': f'P8_{_a.assertion_status.upper()}',
                    'severity': 'WARN',
                    'key': _a.key,
                    'message': f"P8 entity {_a.key}: assertion_status={_a.assertion_status}",
                })

    if not issues:
        return 'pass', []
    if any(i['severity'] == 'HARD' for i in issues):
        return 'failed', issues
    return 'review_required', issues


# ---------------------------------------------------------------------------
# t165_constitution_hash: generate constitution_hash for T165
# ---------------------------------------------------------------------------

def t165_constitution_hash(lock: list[CanonicalLockEntry]) -> str:
    """Generate constitution_hash for T165 from lock entries.
    Only LOCKED entries contribute, sorted by normalized_form.
    Returns sha256[:16] or '' if no LOCKED.
    """
    locked = [e for e in lock if e.status == 'LOCKED']
    if not locked:
        return ''
    parts = []
    for e in sorted(locked, key=lambda x: x.normalized_form):
        parts.append(f"{e.normalized_form}:{e.canonical_value}")
    blob = '|'.join(parts).encode('utf-8')
    return hashlib.sha256(blob).hexdigest()[:16]


# ---------------------------------------------------------------------------
# SOURCE_PRIORITY — SSOT duy nhất, dùng chung với _glossary_resolver
# (SPEC T166 §3.1 — sau review §20.2 #1/#2/#3/#4/#9/#16)
#
# Mức 1.0  = LOCKED  (chỉ khi có FLAG hợp lệ + is_valid_vi)
# Mức 0.95 = LOCKED  (vn_person_authority verified)
# Mức 0.9  = LOCKED  (namevi_map_places reviewed — chỉ 2 row thật)
# Mức 0.7  = CANDIDATE (auto confidence — KHÔNG bao giờ LOCK, bất kể entity)
# ---------------------------------------------------------------------------

SOURCE_LEVELS = {
    'canonical_decision.admin_approved': 1.0,
    'person_display_names.verified': 1.0,
    'person_name_correction.applied': 1.0,
    'translation_glossary.is_locked': 1.0,
    'name_vi_map.final+approved': 1.0,
    'name_vi_map.final': 0.9,
    'vn_person_authority.verified': 0.95,
    'namevi_map_places.reviewed': 0.9,
    # Auto / machine-chấm → CANDIDATE (SPEC §3.1 nguyên tắc lock)
    'name_vi_map.auto': 0.7,
    'namevi_map_places.auto': 0.7,
    'vn_person_authority.auto': 0.7,
    'canonical_decision.auto_transliterate': 0.7,
    'people.name_vi': 0.7,
}

LOCK_THRESHOLD = 1.0          # >= → LOCKED (fallback khi không có flag)
CANDIDATE_THRESHOLD = 0.0     # < LOCK_THRESHOLD nhưng có VI → CANDIDATE

# SPEC §3.1 "Nguyên tắc lock": LOCKED chỉ khi có FLAG hợp lệ —
# `verified / reviewed / applied / final+approved / admin_approved`.
# `authority_level` chỉ là RANK, KHÔNG phải điều kiện LOCK.
# (Nếu dùng level>=1.0 để LOCK thì vn_person_authority.verified=0.95
#  sẽ rơi xuống CANDIDATE → sai fixture A009460 §6.3/§14.)
_LOCK_FLAGS = frozenset({
    'canonical_decision.admin_approved',
    'person_display_names.verified',
    'vn_person_authority.verified',
    'person_name_correction.applied',
    'translation_glossary.is_locked',
    'name_vi_map.final+approved',
    'namevi_map_places.reviewed',
})


def is_lock_flagged(authority_source: str, authority_level: float) -> bool:
    """Quyết định LOCKED: ưu tiên FLAG, fallback level (config đổi được)."""
    if authority_source in _LOCK_FLAGS:
        return True
    return authority_level >= LOCK_THRESHOLD

# Thứ tự ưu tiên nguồn (cao → thấo). Cùng hằng này phải được _glossary_resolver đọc.
SOURCE_PRIORITY = (
    'canonical_decision',
    'person_display_names',
    'vn_person_authority',
    'person_name_correction',
    'translation_glossary',
    'name_vi_map',
    'namevi_map_places',
    'people',
)

_ENTITY_TYPE_BY_SOURCE = {
    'canonical_decision': 'PLACE',
    'person_display_names': 'PERSON',
    'vn_person_authority': 'PERSON',
    'person_name_correction': 'PERSON',
    'translation_glossary': 'BUDDHIST_TERM',
    'name_vi_map': 'PERSON',
    'namevi_map_places': 'PLACE',
    'people': 'PERSON',
}

_MAX_HAN_RUNS = 40           # SPEC §3.2 cap ~40 run/prompt

# [T201] lỗi schema bị _safe() nuốt — lưu lại để audit + test phát hiện
_SAFE_ERRORS: list[dict] = []


def safe_errors() -> list[dict]:
    """[T201] Trả về (và reset) danh sách lỗi schema đã bị _safe() nuốt.

    Dùng cho test + `scripts/t166_identity_audit.py`: trước T201, nguồn #1
    `canonical_decision` chạy rỗng **im lặng** nên audit vẫn PASS.
    """
    global _SAFE_ERRORS
    out = list(_SAFE_ERRORS)
    _SAFE_ERRORS = []
    return out


def _in_clause(n: int) -> str:
    """Sinh placeholder '?,?,?' cho SQL IN (n) — chống SQL injection."""
    return ','.join('?' * n)


def _query_all_sources(conn, han_runs: list[str]) -> list[tuple]:
    """Single batch query, UNION ALL 8 nguồn theo SOURCE_PRIORITY.
    Zero-RAM: chỉ truy vấn theo IN (han_runs), không load bảng lớn.
    Returns list of (source_form, canonical_value, canonical_id, entity_type,
                    authority_source, authority_level, source_table).
    """
    if not han_runs:
        return []
    n = len(han_runs)
    ph = _in_clause(n)
    params = list(han_runs)
    rows: list[tuple] = []

    def _safe(sql: str, args: list) -> list[tuple]:
        """Chạy query, nuốt lỗi schema (bảng/cột chưa tồn tại) → trả [].
        Zero-RAM + an toàn: thiếu bảng = nguồn chết, KHÔNG làm hỏng cả build.

        [T201] KHÔNG nuốt im lặng: log warning + đếm lỗi để lộ bug schema.
          Lý do: bug `pd.dila_id` (đúng ra `pd.id`) đã làm nguồn #1 `canonical_decision`
          chạy rỗng **im lặng suốt 2 năm**, khiến mọi canonical_decision row
          (kể cả admin_approved level 1.0) bị bỏ qua. `_safe` trả `[]` khiến
          `audit:t166` vẫn PASS vì 0 dòng = "không có sai lệch".
        """
        try:
            cur = conn.execute(sql, args)
            return cur.fetchall()
        except sqlite3.Error as exc:
            _SAFE_ERRORS.append({
                'sql_head': ' '.join(sql.split())[:120],
                'error': '%s: %s' % (type(exc).__name__, exc),
            })
            try:
                logger.warning(
                    '[canonical_lock] nguon chet do loi schema: %s | sql=%s',
                    exc, ' '.join(sql.split())[:120])
            except Exception:
                pass
            return []

# #1 canonical_decision — join places_dila/people lấy name_zh làm source_form
    #     (entity_ref là ID PL…, không phải Hán — không join = nguồn chết)
    # [T201] pd.dila_id -> pd.id: places_dila PK là `id`, KHÔNG có cột `dila_id`
    #     (verify PRAGMA table_info; `people` cũng PK=`id`). Sai tên cột khiến query
    #     LUÔN throw `no such column: pd.dila_id` ⇒ _safe() nuốt ⇒ nguồn #1 rỗng im lặng,
    #     tức là mọi canonical_decision row (kể cả admin_approved level 1.0) chưa từng
    #     được đọc. Đây là nguồn CAO NHẤT trong SOURCE_PRIORITY.
    for r in _safe(
            f"""SELECT COALESCE(pd.name_zh, pj.name_zh, cd.entity_ref) AS sf,
                       cd.canonical_name_vi, cd.entity_ref,
                       cd.authority_rank, cd.confidence
            FROM canonical_decision cd
            LEFT JOIN places_dila pd ON pd.id = cd.entity_ref
            LEFT JOIN people pj     ON pj.id = cd.entity_ref
            WHERE COALESCE(pd.name_zh, pj.name_zh) IN ({ph})
               OR cd.entity_ref IN ({ph})""",
            params + han_runs,
    ):
        sf, cvi, ref, rank, conf = r
        lvl = SOURCE_LEVELS.get(f'canonical_decision.{rank}', 0.7)
        if is_valid_vi(cvi or ''):
            rows.append((sf, cvi, ref or '', 'PLACE',
                         f'canonical_decision.{rank}', lvl, 'canonical_decision'))

    # #2 person_display_names — verification_status LIKE 'verified%' AND is_preferred=1
    for sf, cvi, pid in _safe(
        f"""SELECT COALESCE(display_name_zh, authority_name_zh) AS sf,
                   COALESCE(authority_name_vi, display_name_vi) AS cvi,
                   COALESCE(dila_person_id, person_id)
            FROM person_display_names
            WHERE verification_status LIKE 'verified%' AND is_preferred = 1
              AND COALESCE(display_name_zh, authority_name_zh) IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or ''):
            rows.append((sf, cvi, pid or '', 'PERSON',
                         'person_display_names.verified',
                         SOURCE_LEVELS['person_display_names.verified'],
                         'person_display_names'))

    # #3 vn_person_authority — status='verified'
    for sf, cvi, did in _safe(
        f"""SELECT name_zh, name_vi, dila_id FROM vn_person_authority
            WHERE status = 'verified' AND name_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or ''):
            rows.append((sf, cvi, did or '', 'PERSON',
                         'vn_person_authority.verified',
                         SOURCE_LEVELS['vn_person_authority.verified'],
                         'vn_person_authority'))

    # #4 person_name_correction — status='applied'  (KHÔNG phải 'approved')
    for sf, cvi, pid in _safe(
        f"""SELECT name_zh, current_vi, person_id FROM person_name_correction
            WHERE status = 'applied' AND name_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or ''):
            rows.append((sf, cvi, pid or '', 'PERSON',
                         'person_name_correction.applied',
                         SOURCE_LEVELS['person_name_correction.applied'],
                         'person_name_correction'))

    # #5 translation_glossary — is_locked=1 (term 1-char → CANDIDATE, không LOCK)
    for sf, cvi in _safe(
        f"""SELECT term_zh, term_vi FROM translation_glossary
            WHERE is_locked = 1 AND term_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or ''):
            # SPEC §20.2 #11: term 1-char → severity WARN ở post_assert
            # (giữ flag is_locked để vẫn LOCK; severity tách riêng)
            rows.append((sf, cvi, '', 'BUDDHIST_TERM',
                         'translation_glossary.is_locked',
                         SOURCE_LEVELS['translation_glossary.is_locked'],
                         'translation_glossary'))

    # #6 name_vi_map — name_vi_final IS NOT NULL (authority) · approved_by = boost
    for sf, cvi, did, appr in _safe(
        f"""SELECT name_zh, name_vi_final, dila_id, approved_by FROM name_vi_map
            WHERE name_vi_final IS NOT NULL AND name_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or ''):
            key = 'name_vi_map.final+approved' if appr else 'name_vi_map.final'
            rows.append((sf, cvi, did or '', 'PERSON', key,
                         SOURCE_LEVELS[key], 'name_vi_map'))

    # #6b name_vi_map — auto (name_vi_auto) → CANDIDATE, KHÔNG bao giờ LOCK
    for sf, cav in _safe(
        f"""SELECT name_zh, name_vi_auto FROM name_vi_map
            WHERE name_vi_auto IS NOT NULL AND name_vi_final IS NULL
              AND name_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cav or ''):
            rows.append((sf, cav, '', 'PERSON',
                         'name_vi_map.auto',
                         SOURCE_LEVELS['name_vi_map.auto'], 'name_vi_map'))

    # #7 namevi_map_places — vn_name_status='reviewed' (chỉ 2 row thật)
    for sf, cvi, did, conf in _safe(
        f"""SELECT name_zh, name_vi, dila_id, confidence FROM namevi_map_places
            WHERE vn_name_status = 'reviewed' AND name_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or ''):
            rows.append((sf, cvi, did or '', 'PLACE',
                         'namevi_map_places.reviewed',
                         SOURCE_LEVELS['namevi_map_places.reviewed'],
                         'namevi_map_places'))

    # #8 people.name_vi — CHỈ provenance approved (default: KHÔNG lock)
    for sf, cvi, pid, origin in _safe(
        f"""SELECT name_zh, name_vi, id, source_origin FROM people
            WHERE name_vi IS NOT NULL AND name_zh IN ({ph})""",
        list(han_runs),
    ):
        if is_valid_vi(cvi or '') and (origin and 'approved' in str(origin).lower()):
            rows.append((sf, cvi, pid or '', 'PERSON',
                         'people.name_vi', SOURCE_LEVELS['people.name_vi'], 'people'))

    return rows


def _stable_id(entity_type: str, source_form: str) -> str:
    """canonical_id ổn định: DILA/PL id nếu có, ngược lại hash8 từ (type, source_form)."""
    if entity_type and source_form:
        return hashlib.sha256(
            f'{entity_type}:{source_form}'.encode('utf-8')
        ).hexdigest()[:8]
    return ''


def _apply_lock_threshold(entries: list[CanonicalLockEntry]) -> list[CanonicalLockEntry]:
    """Gán status theo SOURCE_LEVELS + flag LOCK_THRESHOLD.
    - level >= LOCK_THRESHOLD  → LOCKED
    - level <  LOCK_THRESHOLD  → CANDIDATE
    - CONFLICT nếu cùng (source_form, entity_type) mà >1 canonical_value khác nhau
    """
    if not entries:
        return []

    # Gom theo (source_form, entity_type)
    groups: dict[tuple, list[CanonicalLockEntry]] = {}
    for e in entries:
        groups.setdefault((e.source_form, e.entity_type), []).append(e)

    result: list[CanonicalLockEntry] = []
    for (sf, et), grp in groups.items():
        vi_values = {g.canonical_value for g in grp if g.canonical_value}
        if len(vi_values) > 1:
            # CONFLICT — giữ TẤT CẢ claims, KHÔNG auto-pick (SPEC §3.3)
            grp.sort(key=lambda x: (-x.authority_level,
                                     SOURCE_PRIORITY.index(x.authority_source.split('.')[0])
                                     if x.authority_source.split('.')[0] in SOURCE_PRIORITY
                                     else 99))
            top = grp[0]
            claims = [
                {'source_form': g.source_form,
                 'canonical_value': g.canonical_value,
                 'canonical_id': g.canonical_id,
                 'authority_source': g.authority_source,
                 'authority_level': g.authority_level}
                for g in grp
            ]
            result.append(CanonicalLockEntry(
                source_form=sf, normalized_form=unicodedata.normalize('NFC', sf or '').replace(' ', ''),
                entity_type=et, canonical_id=top.canonical_id or _stable_id(et, sf),
                canonical_value=top.canonical_value,
                authority_source=top.authority_source,
                authority_level=top.authority_level,
                status='CONFLICT', claims=claims,
            ))
            continue

        # Không conflict → sort theo priority rồi level, chọn best
        def _key(g: CanonicalLockEntry):
            tbl = g.authority_source.split('.')[0]
            pri = SOURCE_PRIORITY.index(tbl) if tbl in SOURCE_PRIORITY else 99
            return (pri, -g.authority_level)

        grp.sort(key=_key)
        best = grp[0]
        status = 'LOCKED' if is_lock_flagged(best.authority_source,
                                             best.authority_level) else 'CANDIDATE'
        # claims = các biến thể VI khác (alias) của cùng entity (SPEC §3.4)
        claims = [
            {'canonical_value': g.canonical_value,
             'authority_source': g.authority_source,
             'authority_level': g.authority_level}
            for g in grp if g.canonical_value and g.canonical_value != best.canonical_value
        ]
        result.append(CanonicalLockEntry(
            source_form=sf,
            normalized_form=unicodedata.normalize('NFC', sf or '').replace(' ', ''),
            entity_type=et,
            canonical_id=best.canonical_id or _stable_id(et, sf),
            canonical_value=best.canonical_value,
            authority_source=best.authority_source,
            authority_level=best.authority_level,
            status=status,
            claims=claims,
        ))
    return result


def build_canonical_lock(conn, source_text: str) -> list[CanonicalLockEntry]:
    """Build canonical lock per-request từ authority thật (SPEC T166 §3).

    Zero-RAM: chỉ query theo IN (maximal Han run ≤40), không load bảng lớn.
    Returns list[CanonicalLockEntry] (LOCKED / CANDIDATE / CONFLICT).
    """
    if not source_text:
        return []
    han_runs = extract_maximal_han_runs(source_text)[:_MAX_HAN_RUNS]
    if not han_runs:
        return []
    rows = _query_all_sources(conn, han_runs)

    entries: list[CanonicalLockEntry] = []
    matched: set[str] = set()
    for sf, cvi, cid, et, auth, lvl, _tbl in rows:
        if not sf or not cvi:
            continue
        matched.add(sf)
        entries.append(CanonicalLockEntry(
            source_form=sf,
            normalized_form=unicodedata.normalize('NFC', sf).replace(' ', ''),
            entity_type=et,
            canonical_id=cid or _stable_id(et, sf),
            canonical_value=cvi,
            authority_source=auth,
            authority_level=lvl,
            status='CANDIDATE',
            claims=[],
        ))
    resolved = _apply_lock_threshold(entries)

    # §3.2 UNMATCHED_CJK — maximal Han run ≥2 KHÔNG khớp authority nào.
    # → UNKNOWN_REVIEW: P-PARTIAL vẫn dịch nhưng GIỮ HÁN, KHÔNG bịa tên VI.
    #   (không n-gram chồng lấp, đã cap ~40 ở extract_maximal_han_runs)
    for run in han_runs:
        if run in matched:
            continue
        # run có chứa 1 source_form đã match không? (run dài hơn tên trong nó)
        if any(run.startswith(m) or m in run for m in matched):
            continue
        resolved.append(CanonicalLockEntry(
            source_form=run,
            normalized_form=unicodedata.normalize('NFC', run).replace(' ', ''),
            entity_type='UNKNOWN',
            canonical_id=_stable_id('UNKNOWN', run),
            canonical_value='',          # KHÔNG đề xuất tên VI (SPEC §3.2)
            authority_source='(no authority match)',
            authority_level=0.0,
            status='UNKNOWN_REVIEW',
            claims=[],
        ))
    return resolved


def _build_allowed_by_entity(lock: list[CanonicalLockEntry]) -> dict:
    """Build allowed_by_entity dict from lock entries for invention detection."""
    allowed: dict[str, set[str]] = {}
    for e in lock:
        if e.canonical_value and e.canonical_id:
            full_norm = normalize_vi(e.canonical_value)
            allowed.setdefault(e.canonical_id, set()).add(full_norm)
    return allowed


# ---------------------------------------------------------------------------
# translate_with_guard: wrapper dùng chung cho CẢ 3 đường dịch
# (SPEC §17 Coverage: app.py interactive · cbeta worker batch · admin/app.py mirror)
# ---------------------------------------------------------------------------

def translate_with_guard(conn, source_text: str, call_llm_fn,
                         policy: str = POLICY_PARTIAL) -> dict:
    """Bọc 1 lần gọi LLM bằng CanonicalLock hard-guard (pre + post assert).

    Args:
        conn:          sqlite3 connection (read-only dùng cho lookup authority)
        source_text:   text Hán gốc (chứa maximal Han run)
        call_llm_fn:   callable(prompt: str) -> str  — nhận prompt ĐÃ ghép lock section
        policy:        POLICY_PARTIAL (mặc định) | POLICY_STOP

    Returns dict:
        ok               : bool  — False khi bị chặn trước khi gọi LLM (P-STOP)
        output           : str   — text LLM trả về ('' nếu bị chặn)
        error_code       : str   — 'REVIEW_REQUIRED' khi bị chặn
        identity_status  : 'pass'|'review_required'|'failed'
        identity_issues  : list[dict]
        identity_lock_hash : str  — fingerprint (đưa vào constitution_hash)
        lock             : list[CanonicalLockEntry]  (debug/log)
    """
    if policy not in VALID_POLICIES:
        policy = POLICY_PARTIAL

    # 1) Build lock (Zero-RAM: SQL batch theo maximal Han run ≤40)
    lock = build_canonical_lock(conn, source_text)
    lock_hash = t166_lock_fingerprint(lock)

    # 2) Pre-assert + inject prompt section
    pre_status, pre_issues = pre_assert(lock, source_text, policy=policy)
    if pre_status == 'failed':
        return {
            'ok': False,
            'output': '',
            'error_code': 'REVIEW_REQUIRED',
            'identity_status': 'failed',
            'identity_issues': pre_issues,
            'identity_lock_hash': lock_hash,
            'lock': lock,
        }

    lock_section = build_lock_prompt_section(lock)
    prompt = f'{lock_section}\n\n{source_text}' if lock_section else source_text

    # 3) Call LLM (P-PARTIAL vẫn gọi; P-STOP đã return ở bước 2)
    try:
        output = call_llm_fn(prompt)
    except Exception as exc:                       # noqa: BLE001
        # Không để job batch chết vì lỗi LLM (SPEC §17 coverage ②)
        return {
            'ok': False,
            'output': '',
            'error_code': 'LLM_ERROR',
            'identity_status': 'failed',
            'identity_issues': [{'code': 'LLM_ERROR', 'severity': 'WARN',
                                 'message': f'{type(exc).__name__}: {exc}'}],
            'identity_lock_hash': lock_hash,
            'lock': lock,
        }
    output = output or ''

    # 4) Post-assert
    allowed = _build_allowed_by_entity(lock)
    identity_status, identity_issues = post_assert(lock, output, allowed)

    return {
        'ok': True,
        'output': output,
        'identity_status': identity_status,
        'identity_issues': identity_issues,
        'identity_lock_hash': lock_hash,
        'lock': lock,
    }


def post_check_translation(conn, source_text: str, output: str,
                           policy: str = POLICY_PARTIAL) -> dict:
    """Post-check 1 bản dịch ĐÃ sinh bởi prompt Style Constitution (T166 §6.3).

    Dùng cho integration với app.py: build_style_prompt đã nhúng identity block
    vào prompt (qua style_lock.t166_identity_lock), nên luồng này CHỈ cần
    post_assert trên output — không dựng prompt lại.

    Vẫn pre_assert nhẹ để bắt trường hợp P-STOP mà prompt chưa kịp chặn
    (VD source chỉ toàn UNKNOWN, model vẫn bịa tên — SPEC §6.4 #9).

    Args:
        conn:        sqlite3 connection (read-only lookup authority)
        source_text: text Hán gốc (chứa maximal Han run)
        output:      bản dịch LLM trả về
        policy:      POLICY_PARTIAL | POLICY_STOP

    Returns dict (giống translate_with_guard, không có 'lock'):
        ok                : bool  — False khi output bị chặn (pre hoặc post)
        output            : str
        error_code        : 'REVIEW_REQUIRED' khi bị chặn, None nếu ok
        identity_status   : 'pass'|'review_required'|'failed'
        identity_issues   : list[dict]
        identity_lock_hash: str
    """
    lock = build_canonical_lock(conn, source_text)
    lock_hash = t166_lock_fingerprint(lock)

    # Pre-assert còn sót (P-STOP nặng → chặn dù LLM đã chạy, tránh ghi non-lock)
    pre_status, pre_issues = pre_assert(lock, source_text, policy=policy)
    if pre_status == 'failed':
        return {
            'ok': False,
            'output': '',
            'error_code': 'REVIEW_REQUIRED',
            'identity_status': 'failed',
            'identity_issues': pre_issues,
            'identity_lock_hash': lock_hash,
        }

    allowed = _build_allowed_by_entity(lock)
    identity_status, identity_issues = post_assert(lock, output or '', allowed)
    blocked = identity_status == 'failed'

    return {
        'ok': not blocked,
        'output': output if not blocked else '',
        'error_code': 'REVIEW_REQUIRED' if blocked else None,
        'identity_status': identity_status,
        'identity_issues': identity_issues,
        'identity_lock_hash': lock_hash,
    }


# ===========================================================================
# T165 Phase 8.1 — Entity Alignment Core Contract
# Parser / key-map / assertion checker — NO DB, NO LLM, NO migration.
# ===========================================================================

@dataclass
class EntityAssertion:
    """Kết quả alignment của 1 entity occurrence trong LLM output (T165-P8.1).

    Fields lấy từ CanonicalLockEntry (server authority — KHÔNG từ LLM):
        source_form, entity_type, canonical_id, canonical_value, authority_source

    Field từ LLM output (candidate, verify bởi check_entity_assertions):
        target_surface

    Runtime-only (không persist trong P8.1):
        source_span, target_span

    alignment_method: 'xml' | 'none'
    assertion_status: 'pass' | 'mismatch' | 'missing' | 'unknown_key' |
                      'type_error_hard' | 'type_error_review' |
                      'multi_candidate' | 'repeated_pass' | 'repeated_fail' |
                      'overlap' | '_pending'
    """
    key: str
    source_form: str
    entity_type: str
    canonical_id: str
    canonical_value: str
    authority_source: str
    target_surface: str
    source_span: Optional[Tuple[int, int]]
    target_span: Optional[Tuple[int, int]]
    alignment_method: str
    assertion_status: str


# P8 regex patterns — compiled once at module load
_P8_RESULT_RE = re.compile(r'<result>(.*?)</result>', re.DOTALL | re.IGNORECASE)
_P8_ENTITY_RE = re.compile(
    r'<[Ee]ntity\s+key=["\']?(E\d+)["\']?>(.*?)</[Ee]ntity>',
    re.DOTALL,
)
_P8_ANY_TAG_RE = re.compile(r'<[^>]+>')
_P8_OPENTAG_RE = re.compile(r'<(/?)[Ee]ntity')


def _p8_has_nested_entities(inner: str) -> bool:
    """Phát hiện entity tags thực sự lồng nhau (nested).
    Sequential entities (E1...E1 liên tiếp) KHÔNG phải nested.
    Dùng depth counter: nếu depth > 0 khi gặp opening tag → nested.
    """
    depth = 0
    for m in _P8_OPENTAG_RE.finditer(inner):
        if m.group(1) == '/':
            depth -= 1
        else:
            if depth > 0:
                return True
            depth += 1
    return False

# OD-4: max entity keys per request
P8_MAX_ENTITY_KEYS = 10


def _p8_normalize_surface(s: str) -> str:
    """OD-3: strip whitespace + lowercase. KHÔNG accent-fold (dấu = ngữ nghĩa VI)."""
    return s.strip().lower()


def _p8_decode_surface(s: str) -> str:
    """Decode HTML entities trong surface text từ LLM output."""
    try:
        import html as _html
        return _html.unescape(s)
    except Exception:
        return (s.replace('&amp;', '&').replace('&lt;', '<')
                 .replace('&gt;', '>').replace('&quot;', '"')
                 .replace('&#39;', "'").replace('&nbsp;', ' '))


def build_entity_key_map(lock: list[CanonicalLockEntry]) -> dict[str, CanonicalLockEntry]:
    """Gán opaque request-local key E1, E2, ... cho LOCKED entries.
    CANDIDATE / CONFLICT / UNKNOWN_REVIEW không được gán key.
    OD-4: tối đa P8_MAX_ENTITY_KEYS (10), sắp theo authority_level desc.
    Key là request-local — KHÔNG persist, KHÔNG phải canonical identity.
    """
    locked = [e for e in lock if e.status == 'LOCKED']
    locked.sort(key=lambda e: -e.authority_level)
    locked = locked[:P8_MAX_ENTITY_KEYS]
    return {f"E{i + 1}": e for i, e in enumerate(locked)}


def build_entity_prompt_instruction(key_map: dict[str, CanonicalLockEntry]) -> str:
    """Build XML prompt instruction cho P8 entity alignment.
    LLM KHÔNG thấy canonical_id — chỉ thấy E1, E2, ... + source_form + entity_type.
    Trả về '' nếu key_map trống (gate OFF hoặc không có LOCKED entry).
    """
    if not key_map:
        return ''
    lines = [
        f"{key}: {entry.source_form} [{entry.entity_type}]"
        for key, entry in sorted(key_map.items())
    ]
    return (
        '<entity_alignment_instruction>\n'
        'QUAN TRỌNG: Với mỗi thực thể được liệt kê dưới đây, hãy bọc bản dịch '
        'tương ứng bằng thẻ <entity key="Ei"> với đúng key đã cho. '
        'Chỉ dùng key trong danh sách, KHÔNG tự tạo key mới. '
        'Bọc toàn bộ bản dịch trong <result>...</result>.\n\n'
        'Danh sách thực thể:\n'
        + '\n'.join(lines)
        + '\n</entity_alignment_instruction>'
    )


def parse_entity_xml(
    output: str,
    key_map: dict[str, CanonicalLockEntry],
) -> tuple[str, list[EntityAssertion]]:
    """Parse XML entity alignment output từ LLM.

    Format mong đợi:
        <result>...text... <entity key="E1">Thiếu Lâm Tự</entity> ...text...</result>

    Trả về (plain_text, assertions):
        plain_text  = nội dung đã strip tags, serve được
        assertions  = list[EntityAssertion], mỗi occurrence 1 entry

    Malformed (không có <result> wrapper):
        → (output, []) — caller dùng fallback plain-string path.

    Tolerance rules:
        <entity key=E1>   (thiếu quote)  → accept
        <Entity key="E1"> (capital)       → accept (regex normalize)
        Nested entities                   → REVIEW (overlap)
        Unclosed tag                      → malformed → fallback
    """
    result_match = _P8_RESULT_RE.search(output)
    if not result_match:
        return output, []

    inner = result_match.group(1)

    # Nested entities → overlap / ambiguity (Admin Decision R)
    if _p8_has_nested_entities(inner):
        plain_text = _P8_ANY_TAG_RE.sub('', inner).strip()
        assertions: list[EntityAssertion] = []
        for m in _P8_ENTITY_RE.finditer(inner):
            key_raw = m.group(1)
            surface = _p8_decode_surface(m.group(2).strip())
            entry = key_map.get(key_raw)
            if entry:
                assertions.append(EntityAssertion(
                    key=key_raw,
                    source_form=entry.source_form,
                    entity_type=entry.entity_type,
                    canonical_id=entry.canonical_id,
                    canonical_value=entry.canonical_value,
                    authority_source=entry.authority_source,
                    target_surface=surface,
                    source_span=None, target_span=None,
                    alignment_method='xml', assertion_status='overlap',
                ))
            else:
                assertions.append(EntityAssertion(
                    key=key_raw, source_form='', entity_type='', canonical_id='',
                    canonical_value='', authority_source='', target_surface=surface,
                    source_span=None, target_span=None,
                    alignment_method='xml', assertion_status='unknown_key',
                ))
        return plain_text, assertions

    # Normal parse — track spans in reconstructed plain text
    plain_parts: list[str] = []
    assertions = []
    pos = 0
    plain_offset = 0

    for m in _P8_ENTITY_RE.finditer(inner):
        key_raw = m.group(1)
        surface = _p8_decode_surface(m.group(2).strip())

        before = inner[pos:m.start()]
        plain_parts.append(before)
        plain_offset += len(before)

        t_start = plain_offset
        plain_parts.append(surface)
        plain_offset += len(surface)
        t_end = plain_offset
        pos = m.end()

        entry = key_map.get(key_raw)
        if entry is None:
            assertions.append(EntityAssertion(
                key=key_raw, source_form='', entity_type='', canonical_id='',
                canonical_value='', authority_source='', target_surface=surface,
                source_span=None, target_span=(t_start, t_end),
                alignment_method='xml', assertion_status='unknown_key',
            ))
        else:
            assertions.append(EntityAssertion(
                key=key_raw,
                source_form=entry.source_form,
                entity_type=entry.entity_type,
                canonical_id=entry.canonical_id,
                canonical_value=entry.canonical_value,
                authority_source=entry.authority_source,
                target_surface=surface,
                source_span=None,
                target_span=(t_start, t_end),
                alignment_method='xml',
                assertion_status='_pending',
            ))

    plain_parts.append(inner[pos:])
    plain_text = ''.join(plain_parts).strip()
    return plain_text, assertions


def check_entity_assertions(
    assertions: list[EntityAssertion],
    key_map: dict[str, CanonicalLockEntry],
    lock: list[CanonicalLockEntry],
) -> list[dict]:
    """Verify assertion list theo failure matrix (T165-P8 plan §10).
    Trả về list[issue_dict] với severity HARD | WARN.
    Cập nhật assertion_status in-place trên mỗi EntityAssertion.
    Không gọi LLM, không đọc DB, không modify canonical tables.
    """
    issues: list[dict] = []

    # 1. Missing expected markers (LOCKED key có key_map nhưng không xuất hiện trong assertions)
    asserted_keys = {a.key for a in assertions}
    for key, entry in key_map.items():
        if key not in asserted_keys:
            issues.append({
                'code': 'P8_MISSING_MARKER',
                'severity': 'WARN',
                'key': key,
                'source_form': entry.source_form,
                'assertion_status': 'missing',
                'message': (
                    f"LOCKED entity {key} ({entry.source_form}) có trong key_map "
                    f"nhưng không xuất hiện trong output"
                ),
            })

    # 2. Per-key validation
    grouped: dict[str, list[EntityAssertion]] = {}
    for a in assertions:
        grouped.setdefault(a.key, []).append(a)

    for key, group in grouped.items():
        # Overlap (đã set bởi parser)
        if any(a.assertion_status == 'overlap' for a in group):
            issues.append({
                'code': 'P8_OVERLAP',
                'severity': 'WARN',
                'key': key,
                'assertion_status': 'overlap',
                'message': f"Overlapping entity markers cho key {key}",
            })
            continue

        # Unknown key
        if any(a.assertion_status == 'unknown_key' for a in group):
            for a in group:
                issues.append({
                    'code': 'P8_UNKNOWN_KEY',
                    'severity': 'WARN',
                    'key': key,
                    'target_surface': a.target_surface,
                    'assertion_status': 'unknown_key',
                    'message': f"LLM dùng key không hợp lệ: {key}",
                })
            continue

        entry = key_map.get(key)
        if entry is None:
            continue

        # Surface matching cho từng occurrence
        all_pass = True
        for a in group:
            norm_t = _p8_normalize_surface(a.target_surface)
            norm_c = _p8_normalize_surface(entry.canonical_value)
            if norm_t != norm_c:
                all_pass = False
                issues.append({
                    'code': 'P8_MISMATCH',
                    'severity': 'HARD',
                    'key': key,
                    'source_form': entry.source_form,
                    'target_surface': a.target_surface,
                    'canonical_value': entry.canonical_value,
                    'assertion_status': 'mismatch',
                    'message': (
                        f"Entity {key} ({entry.source_form}): "
                        f"'{a.target_surface}' != canonical '{entry.canonical_value}'"
                    ),
                })

        # Set assertion_status cho tất cả occurrences trong group
        if len(group) > 1:
            final_status = 'repeated_pass' if all_pass else 'repeated_fail'
            for a in group:
                if a.assertion_status == '_pending':
                    a.assertion_status = final_status
            if not all_pass:
                issues.append({
                    'code': 'P8_REPEATED_FAIL',
                    'severity': 'HARD',
                    'key': key,
                    'source_form': entry.source_form,
                    'assertion_status': 'repeated_fail',
                    'message': (
                        f"Repeated entity {key} ({entry.source_form}): "
                        f"ít nhất 1 occurrence không khớp canonical"
                    ),
                })
        else:
            for a in group:
                if a.assertion_status == '_pending':
                    a.assertion_status = 'pass' if all_pass else 'mismatch'

    # 3. CONFLICT entries trong lock → multi_candidate WARN (không auto-resolve)
    for entry in lock:
        if entry.status == 'CONFLICT':
            issues.append({
                'code': 'P8_MULTI_CANDIDATE',
                'severity': 'WARN',
                'source_form': entry.source_form,
                'assertion_status': 'multi_candidate',
                'candidates': list(entry.claims) if entry.claims else [],
                'message': (
                    f"CONFLICT entity {entry.source_form} — "
                    f"không auto-resolve, route REVIEW"
                ),
            })

    # Finalize remaining _pending (không có issue → pass)
    for a in assertions:
        if a.assertion_status == '_pending':
            a.assertion_status = 'pass'

    return issues
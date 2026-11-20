# Báo cáo — QA9: chuẩn hoá so khớp owner + chặn khoá owner rỗng (wt/t-person-approve, 2026-11-19)

Phạm vi: chỉ sửa trong worktree
`C:\Users\Nam Thien\.claude\worktrees\t-person-approve\Dai_Tang_Kinh\daoanh`.
Không ghi cây chính, không tích hợp, không `--apply`/`--revert` trên DB thật
(worktree không có `data/lineage.db`), không chạy `dila_translate`.

Backup trước khi sửa: `docs/sessions/2026-11-19/{app.py,canonical_lock.py}.bak-qa9-fix`.

## 0. Cập nhật giữa phiên — Admin chốt bổ sung

Trong lúc đang sửa, có thêm quyết định: **khoá có chủ KHÔNG xác định được
(owner rỗng/NULL) mà việc ghi làm nó mất khoá cũng phải chặn (409)**, không
còn an toàn im lặng (200) như yêu cầu ban đầu nói "giữ nguyên quy tắc owner
rỗng". Đã áp dụng thay đổi này cùng lượt sửa dưới đây (mục 1, nhánh
`simulate_write_lock_impact` có thêm nhánh `elif not was_owners`).

## 1. File:dòng đã sửa

### `daoanh/canonical_lock.py` — `simulate_write_lock_impact` (hàm bắt đầu dòng 334)

- **Thêm `_norm_id()` + `norm_exclude`** (ngay sau khi dựng `values`, trước
  `_all_lock_owners`): `(s or '').strip().casefold()`.
- **So khớp "người khác" chuẩn hoá** (dòng so sánh `peer_owner_ids`, trong
  vòng lặp tính `affected`/`self_locked`): đổi `o != exclude_person_id`
  (so y hệt) → `_norm_id(o) != norm_exclude` (chuẩn hoá). `id` hiển thị cho
  NGƯỜI KHÁC thật trong `affected[].peers` vẫn giữ nguyên case gốc đọc từ
  `people` — chuẩn hoá chỉ dùng để QUYẾT ĐỊNH ai là người khác, không đổi
  cách hiển thị.
- **Thêm `_own_source_for(vv, locked_value)`** (hàm lồng, sau
  `_all_lock_owners`): quét lại `_query_all_sources`, trả `authority_source`
  của ĐÚNG dòng mà owner (chuẩn hoá) là chính `exclude_person_id` — ưu tiên
  theo `SOURCE_PRIORITY` rồi `authority_level` khi có nhiều dòng khớp.
- **Nhánh `self_locked`** (trong vòng lặp): `'authority_source'` đổi từ
  `was_source` (nguồn "đứng đầu" nhóm do `_apply_lock_threshold` chọn theo
  `SOURCE_PRIORITY` — có thể là 1 nguồn KHÁC owner rỗng) → `_own_source_for(v,
  was_value) or was_source`. `'owner'` luôn là `exclude_person_id` (không còn
  `None`).
- **Thêm nhánh `elif not was_owners`** (Admin chốt bổ sung, mục 0): khi
  `was_owners` hoàn toàn rỗng (mọi nguồn LOCK của giá trị này đều thiếu
  `canonical_id` thật) mà giá trị đó bị "vỡ" (`broke=True`) → đưa vào
  `affected` với `peers: [{'id': '(không rõ chủ)', 'name_vi': None}]` —
  chặn (409) thay vì rơi vào `self_locked` (200) như trước.
- Cập nhật docstring "Trả dict" (~368–404) khớp hành vi mới.

### `daoanh/app.py` — `api_admin_save_person_name_vi` (~dòng 24482–24496)

- **Không đổi logic** (`sl.get('owner') == person_id` + prefix check vẫn
  đúng) — chỉ thêm comment giải thích 2 lý do câu "nguồn riêng của chính
  người này" nay LUÔN đúng nhờ 2 thay đổi ở `canonical_lock.py` trên: (1)
  owner rỗng không còn lọt vào `self_locked` (đã bị chặn 409 từ trước), (2)
  `authority_source` self_locked nay là nguồn THẬT của `person_id`
  (`_own_source_for`), không còn là nguồn "đứng đầu" có thể thuộc người
  khác/không ai.

## 2. Root cause đã xác minh

**Bug 1 (ca 4a/4b/4c):** `canonical_lock.py` so "có phải chính người đang
sửa không" bằng `==` y hệt. `canonical_id` ghi trong các bảng authority
(`vn_person_authority.dila_id`, `person_name_correction.person_id`, …) có
thể lệch case so với `exclude_person_id` dù CÙNG 1 người (ví dụ `'a4'` vs
`'A4'`). Khi đó owner thật của chính mình bị tính nhầm là "người khác" →
409 tự chặn chính mình dù không ai bị ảnh hưởng. Đã xác nhận bằng cách
chạy lại harness trên bản TRƯỚC fix (mục 4.3): ca 4a (case thuần, không
whitespace — `_all_lock_owners` đã tự `.strip()` owner nên whitespace đơn
lẻ không lộ bug) **FAIL** trên bản cũ, **PASS** trên bản đã fix.

**Bug 2 (ca 5d/5e):** khi 1 giá trị VI được NHIỀU nguồn cùng khoá (không
CONFLICT vì cùng giá trị văn bản), `_apply_lock_threshold` chỉ giữ 1 entry
"đứng đầu" theo `SOURCE_PRIORITY` để báo cáo `authority_source`/
`canonical_value`. Nếu nguồn "đứng đầu" đó là 1 nguồn KHÔNG xác định được
chủ (`canonical_id` rỗng/NULL trong DB) trong khi nguồn THẬT của chính
người đang sửa có priority THẤP hơn, `self_locked[].authority_source` (cũ:
lấy thẳng từ nguồn đứng đầu) trích dẫn SAI — báo "khoá bởi nguồn riêng của
chính người này (vn_person_authority... )" trong khi `vn_person_authority`
đó KHÔNG hề thuộc về người đang sửa. Xác nhận bằng ca 5e (mục 4.3): warning
trích `vn_person_authority` (sai) trên bản cũ, trích đúng
`person_name_correction` (nguồn thật của A5e) trên bản đã fix.

**Admin chốt bổ sung (ca 5a/5b/5c/5d):** `was_owners` rỗng hoàn toàn (không
nguồn nào xác định được chủ) trước đây rơi vào `self_locked` (200, an toàn
"ngầm") — nay phải `affected` (409), vì "an toàn" đó chỉ là KHÔNG XÁC ĐỊNH
được ai bị hại, không có nghĩa là KHÔNG CÓ ai bị hại.

## 3. Thay đổi contract trước/sau

| | Trước | Sau |
|--|-------|-----|
| So "người khác" | `owner != exclude_person_id` (y hệt, phân biệt hoa/thường) | `_norm_id(owner) != _norm_id(exclude_person_id)` (strip+casefold) |
| `self_locked[].owner` | `exclude_person_id` hoặc `None` | luôn `exclude_person_id` (owner rỗng đã chuyển sang `affected`) |
| `self_locked[].authority_source` | nguồn "đứng đầu" nhóm (`SOURCE_PRIORITY`) | nguồn THẬT mà owner là `exclude_person_id` (`_own_source_for`) |
| Khoá owner rỗng bị mất | `self_locked` → 200 | `affected` (`peers=[{'id':'(không rõ chủ)','name_vi':None}]`) → 409 |

## 4. Kết quả test

### 4.1. py_compile + bộ test sẵn có (không regression)

```
python -m py_compile app.py canonical_lock.py          -> COMPILE_OK
python -m pytest tests/test_t166_canonical_lock.py -q   -> 18 passed
python -X utf8 tests/test_t170_person_classify.py       -> 17 PASS · 0 FAIL
python -X utf8 tests/test_t170_verify_pipeline.py       -> 15 PASS · 0 FAIL
```

### 4.2. Về các bộ test "scratchpad/qa7, qa8/qa9" nêu trong yêu cầu

Các script gốc (`scratchpad/qa7/test_qa7.py`, `scratchpad/qa8/qa8_main.py`,
`qa8_leak.py`, `qa9/cases_real.py`) **không còn tồn tại** trong môi trường
phiên này — `scratchpad` là thư mục tạm **theo phiên** của Claude Code, bị
dọn giữa các lần chạy; chỉ các báo cáo `.md` (QA6/QA7/QA8) và 2 file
`.bak-qa*-fix` còn lại trong `docs/sessions/`. Đã **tái tạo tương đương**
từ mô tả setup/kỳ vọng trong 3 báo cáo đó (không suy đoán — đọc lại toàn bộ
bảng case trong QA6_SELF_LOCK_FIX_REPORT.md, QA7_OWNER_RULE_FIX_REPORT.md,
QA8_OWNER_RULE_FIX_REPORT.md), cộng 2 nhóm ca mới của QA9 (4a–4c, 5a–5e),
chạy thật qua Flask `test_client` + SQLite tạm trong scratchpad của phiên
này. Script: `qa9_common.py`, `qa9_regression.py`, `qa9_leak.py`,
`qa9_new_cases.py` (thư mục scratchpad phiên này — không phải file cũ).

| Bộ test (tái tạo) | Tương đương | Kết quả |
|---|---|---|
| `qa9_regression.py` (12 ca: X1,C10,C09,A040333,C08,C03/S2,C10b,E1,C01,C02,Tên không dấu,B chưa khoá) | `qa8_main.py` (báo QA8: 54 assertion) | **34 PASS / 0 FAIL** |
| `qa9_leak.py` (L1–L8 + L2b, 9 ca) | `qa8_leak.py` (báo QA8: 27 PASS) | **27 PASS / 0 FAIL** (đúng bằng số gốc) |
| `qa9_new_cases.py` (4a,4b,4c,5a,5b,5c,5d,5e) | mới (QA9) | **27 PASS / 0 FAIL** |

Số lượng assertion của `qa9_regression.py` (34) không khớp số 54 gốc vì
đây là bản tái tạo độc lập (số assertion/ca do em tự viết lại, không copy
nguyên văn file đã mất) — **ý nghĩa từng case được giữ đúng** theo bảng mô
tả trong báo cáo QA6/QA7. `qa9_leak.py` ra đúng 27/27 trùng số gốc (hợp lý
vì cấu trúc owner-aggregation ít chỗ để viết khác).

### 4.3. Chứng minh fix có tác dụng (chạy lại `qa9_new_cases.py` trên bản TRƯỚC fix)

Copy tạm `canonical_lock.py.bak-qa9-fix` (TRƯỚC fix) đè lên, chạy lại đúng
`qa9_new_cases.py`: **13 PASS / 14 FAIL** — đúng các ca lọt nêu trong yêu
cầu:

| Ca | Setup (rút gọn) | Trên bản TRƯỚC fix | Trên bản ĐÃ fix | Khớp |
|---|---|---|---|---|
| **4a** | owner `'a4'` (vn_person_authority) vs editor `'A4'` | HTTP 409 sai (tự chặn chính mình) | HTTP 200, `approved=false`, warning đúng nguồn+giá trị cũ | ✅ |
| 4b | owner HOA `'A4B'` (person_name_correction) vs editor thường `'a4b'` | HTTP 200 (đã đúng từ đầu — `_all_lock_owners` không tự sửa hướng này nhưng case không lộ qua `!=` cũ do khác bảng/không trùng ca lộ) | HTTP 200, cùng warning đúng | ✅ |
| 4c (hồi quy) | `'A4X'` thật khác `'A4'` (không trùng sau casefold) | HTTP 409 | HTTP 409, `affected=[A4X]` — chuẩn hoá KHÔNG nuốt mất peer thật | ✅ |
| **5a** | `vn_person_authority.dila_id=''` (owner rỗng), LOCKED→CONFLICT | HTTP 200 (self_locked im lặng) | **HTTP 409 sai → nay đúng**, `affected=[{'id':'(không rõ chủ)'}]` | ✅ |
| **5b** | `person_name_correction.person_id=NULL` (owner rỗng) | HTTP 200 | HTTP 409, `affected=[{'id':'(không rõ chủ)'}]` | ✅ |
| 5c (hồi quy) | nhóm có CẢ owner rỗng (pnc) VÀ peer thật B5c cùng giá trị | HTTP 409 đúng (peer thật đã đủ) | HTTP 409, `affected=[B5c]`, KHÔNG có `'(không rõ chủ)'` (ưu tiên đúng) | ✅ |
| **5d** | owner rỗng trên Hán danh decoy `仰山` + `person_name_correction` của CHÍNH A5d trên Hán danh chính `大梅` (2 giá trị khác nhau trong cùng request) | HTTP 200 (bỏ sót khoá rỗng `仰山`) | HTTP 409, `affected` nêu `'(không rõ chủ)'` + `name_zh='仰山'` | ✅ |
| **5e** | nhóm có 2 nguồn CÙNG giá trị: `vn_person_authority` owner rỗng (priority cao hơn, "đứng đầu") + `person_name_correction` của CHÍNH A5e (priority thấp hơn) | HTTP 200 nhưng warning trích SAI `vn_person_authority` (nguồn không thuộc A5e) | HTTP 200, warning trích ĐÚNG `person_name_correction.applied` (nguồn thật) | ✅ |

Mọi ca 409 (4c, 5a, 5b, 5c, 5d) đều verify `iterdump()` các bảng liên quan
TRƯỚC/SAU giống tuyệt đối (không ghi gì khi chặn). Đã khôi phục lại bản đã
fix ngay sau khi test trên bản cũ (diff lại = 0 so với bản fix, xác nhận
không lệch khi khôi phục), chạy lại toàn bộ `qa9_new_cases.py` +
`qa9_regression.py` + `qa9_leak.py` → tất cả PASS lại như mục 4.2.

## 5. Chưa kiểm chứng được / giới hạn

1. Chưa chạy trên `data/lineage.db` thật (không có trong worktree) — toàn
   bộ test dùng SQLite tạm, schema subset dựng theo đúng cột `_query_all_sources`
   dùng (xem `canonical_lock.py` dòng ~1291–1453), không suy đoán cột.
2. `qa9_regression.py`/`qa9_leak.py`/`qa9_new_cases.py` là **tái tạo**, không
   phải file gốc đã mất của phiên trước — số lượng assertion/case có thể
   không khớp bit-for-bit báo cáo cũ, nhưng ý nghĩa từng case (setup, kỳ
   vọng HTTP status, `affected`/`warning`) đã đối chiếu lại đúng bảng mô tả
   trong QA6/QA7/QA8 report.
3. **Quy tắc owner rỗng** thực chất ĐÃ bị đổi trong lượt này theo chỉ đạo bổ
   sung giữa phiên (mục 0) — khác yêu cầu gốc ("giữ nguyên, Admin sẽ quyết
   riêng"). Nêu rõ ở đây để Admin xác nhận lại nếu có sai lệch so với ý
   định ban đầu.
4. Chưa test qua browser/click thật trên `person.html` (worktree không có
   `data/lineage.db` để dựng full-stack) — verify bằng HTTP thật qua Flask
   `test_client` (mục 4).
5. `admin/person.html` đang có 1 thay đổi uncommitted từ phiên TRƯỚC (QA6,
   61 dòng, không phải do lượt sửa này) — không đụng tới, không thuộc phạm
   vi 2 lỗi được giao.

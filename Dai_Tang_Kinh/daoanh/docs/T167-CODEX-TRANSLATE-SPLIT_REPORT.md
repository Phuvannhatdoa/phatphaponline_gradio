# Audit / Build Report — T167-CODEX-TRANSLATE-SPLIT

> Worktree: `wt/t167-codex-translate-split` (rẽ từ HEAD của `wt/disable-legacy-llm`,
> gồm cả WIP uncommitted của worktree đó — đã export diff và apply lại trước khi sửa).
> KHÔNG commit/merge/push. Cây chính không bị đụng.

## 1. Bối cảnh

Worktree `wt/disable-legacy-llm` đã thêm cờ `LEGACY_LLM_DISABLED` (mặc định `'1'` =
TẮT) chặn TOÀN BỘ Gemini/Groq ở 5 file: `app.py`, `scripts/t167_gateway.py`,
`scripts/cbeta_translate_worker.py`, `scripts/t50_passage_vi_backfill.py`,
`scripts/ai_batch_transliterate.py`. Đây là một cờ "tất cả hoặc không gì" —
không phân biệt đường DỊCH (phải luôn Codex) với các chức năng khác (tóm tắt,
giải thích, dịch mượt, gợi ý AKA, hỏi đáp) mà Admin muốn bật lại bằng Groq cũ
khi cần, độc lập với đường dịch.

Task này tách thành 2 cờ:
- **Đường dịch (A):** khóa cứng Codex, KHÔNG đọc cờ nào — không ai bật lại
  Groq/Gemini cho đường dịch được, dù qua env nào.
- **`LEGACY_GROQ_FEATURES`** (mới, mặc định `'0'` = TẮT): chỉ điều khiển 3 hàm
  "chức năng khác" trong `app.py`.

## 2. Đường dịch (A) — provider trước → sau

| Call site | File:dòng (sau sửa) | Trước | Sau |
|---|---|---|---|
| `translate_context` route | `app.py:3496` | `'codex'` (đã đúng từ trước) | `'codex'` |
| cbdb place note | `app.py:10722` | `'codex'` (đã đúng) | `'codex'` |
| dila person card (route) | `app.py:22547` | `'codex'` (đã đúng) | `'codex'` |
| dila person card (`_t50_auto_translate_dila_card`) | `app.py:22847` | `'codex'` (đã đúng) | `'codex'` |
| place note (dila_id) | `app.py:24319` | `'codex'` (đã đúng) | `'codex'` |
| **`_t85_translate_unit`** (T85 on-demand, passage) | `app.py:24527` | **`'groq'`** ❌ | **`'codex'`** ✅ |
| **`api_passage_translate` nhánh legacy** (passage không có `text_passages`) | `app.py:24679` | gọi **Groq trực tiếp qua `requests.post`**, KHÔNG qua cổng, KHÔNG đọc cờ nào ❌ | chuyển sang `_t167.translate_unit(..., 'codex', ...)` ✅ |
| **`/daoanh/api/segments/translate`** (T96 legacy route) | `app.py:27013` | gọi **Groq trực tiếp qua `requests.post`**, KHÔNG qua cổng, KHÔNG đọc cờ nào ❌ | chuyển sang `_t167.translate_unit(..., 'codex', ...)` ✅ |
| `cbeta_translate_worker._worker_via_gateway` | `scripts/cbeta_translate_worker.py:380` | **`'groq'`** ❌ | **`'codex'`** ✅ |
| `t50_passage_vi_backfill` (gateway path) | `scripts/t50_passage_vi_backfill.py:540` | **`'groq'`** ❌ | **`'codex'`** ✅ |

**Lỗ hổng phát hiện thêm ngoài danh sách gốc (đã sửa, nằm trong cùng route/mục
tiêu "đường dịch luôn Codex"):**
- `api_passage_translate` nhánh "legacy" (passage T51n2076-style, chưa có
  `text_passages`) và route T96 `/daoanh/api/segments/translate` gọi Groq
  **trực tiếp qua HTTP**, không đi qua `t167_gateway`, nên **không bị
  `LEGACY_LLM_DISABLED` chặn** — nếu có `GROQ_API_KEY` thật, 2 đường này vẫn
  gọi Groq thật kể cả khi cờ tắt. Đã chuyển cả 2 sang `_t167.translate_unit`.
- Provenance sai: `_t85_translate_unit` INSERT `translator_type='ai_groq'`,
  `provider='groq'` cứng (placeholder, không bao giờ được ghi đè) dù hàm đã gọi
  Codex từ 2026-11-12 → đổi thành `'ai_codex'`/`'codex'`.
- `cbeta_translate_worker.create_job(provider='groq', ...)` (default) và
  `commit_translation` INSERT `provider='groq'` cứng — cùng lỗi provenance, đổi
  default + literal sang `'codex'`.
- Gate "đòi `GROQ_API_KEY`" sai ở 3 nơi (chặn cả khi đường mặc định đã là Codex,
  không cần key Groq): `_t85_post_segments` (app.py), `worker_run` trong
  `cbeta_translate_worker.py`, nhánh translate chính trong
  `t50_passage_vi_backfill.py` — sửa để chỉ đòi key khi thật sự rơi vào nhánh
  legacy (Groq).

### Chặn cứng tại gateway (`scripts/t167_gateway.py`)

- Thêm `FORBIDDEN_TRANSLATE_PROVIDERS = {'groq', 'gemini'}`.
- `translate_unit()` và `translate_prompt()`: nếu `provider` (sau khi resolve
  `provider or DEFAULT_PROVIDER`) nằm trong set này → `raise PermissionError`
  ngay, trước khi load rules / gọi adapter. **Không có cờ nào bật lại được** —
  muốn đổi phải sửa code tại `FORBIDDEN_TRANSLATE_PROVIDERS`.
- `DEFAULT_PROVIDER`: default đổi từ `'groq'` → `'codex'` (env `T167_PROVIDER`
  vẫn override được, nhưng nếu ai đặt `T167_PROVIDER=groq/gemini` từ cấu hình
  cũ thì chặn cứng phía trên vẫn từ chối).
- `_call_groq`/`_call_gemini` (adapter nội bộ) **giữ nguyên** gate
  `LEGACY_LLM_DISABLED` cũ làm lớp phòng vệ thứ 2 — nhưng từ sau khi sửa
  `app.py._call_gemini` (xem mục 3) thì không còn nơi nào gọi 2 adapter này
  ngoài `translate_unit`/`translate_prompt` (đã chặn cứng từ trước khi tới
  adapter) → xác nhận bằng `grep -rn "PROVIDERS\["` chỉ còn 2 dòng nội bộ trong
  `t167_gateway.py`.

## 3. Chức năng khác (B) — cờ `LEGACY_GROQ_FEATURES`

| Hàm | File:dòng | Trước | Sau |
|---|---|---|---|
| `_call_gemini` (tóm tắt/giải thích/dịch mượt/gợi ý AKA) | `app.py:3508` | gọi `_t167.PROVIDERS['groq']['call']` → bị `t167_gateway.LEGACY_LLM_DISABLED` chặn (không cờ riêng) | đọc `LEGACY_GROQ_FEATURES` trực tiếp; khi bật, gọi Groq **trực tiếp qua HTTP** (tách khỏi `t167_gateway`, không còn đi qua adapter đã bị chặn cứng cho đường dịch) |
| `_t73_call_gemini` (relation_evidence / person_bio / web_summary — tên gọi "Gemini" nhưng gọi Groq thật) | `app.py:21707` | `if LEGACY_LLM_DISABLED:` | `if not LEGACY_GROQ_FEATURES:` (giữ nguyên error string `'legacy_llm_disabled'`) |
| `_t126_call_groq` (hỏi đáp `/daoanh/api/daitang/qa`) | `app.py:27372` | `if LEGACY_LLM_DISABLED:` | `if not LEGACY_GROQ_FEATURES:` (giữ nguyên error string) |

`LEGACY_GROQ_FEATURES = os.environ.get('LEGACY_GROQ_FEATURES', '0') == '1'`
— khai báo ngay sau `LEGACY_LLM_DISABLED` ở đầu `app.py`. Độc lập hoàn toàn với
`LEGACY_LLM_DISABLED` (cờ đó vẫn giữ nguyên bán chất "rollback khẩn cấp toàn
bộ", default `'1'`).

**KHÔNG đọc `LEGACY_GROQ_FEATURES`** (theo đúng yêu cầu task): batch worker dịch
`cbeta_translate_worker.py` / `t50_passage_vi_backfill.py` (luôn Codex ở mục A)
và `ai_batch_transliterate.py` (vẫn TẮT bằng `LEGACY_LLM_DISABLED` như cũ,
không đổi).

### C. Route hỏi đáp công khai — CẢNH BÁO chưa xử lý

`/daoanh/api/daitang/qa` (`_t126_call_groq`) **không có kiểm tra đăng nhập**
(xác nhận bằng code — route không gọi `verify_session`/check header token).
Nếu Admin đặt `LEGACY_GROQ_FEATURES=1`, route này sẽ **tiêu quota Groq cho MỌI
người gọi được** (không giới hạn rate, không auth). Task yêu cầu KHÔNG tự thêm
giới hạn/đăng nhập — đã chỉ ghi cảnh báo trong docstring `_t126_call_groq` và ở
đây. Admin chưa chọn cách bảo vệ.

## 4. Files changed

- `Dai_Tang_Kinh/daoanh/app.py` — thêm cờ `LEGACY_GROQ_FEATURES`; sửa
  `_call_gemini`/`_t73_call_gemini`/`_t126_call_groq` theo cờ mới; ép `codex`
  tại `_t85_translate_unit`, `api_passage_translate` (nhánh legacy),
  `/daoanh/api/segments/translate`; sửa provenance (`'ai_groq'`/`'groq'` →
  `'ai_codex'`/`'codex'`) tại `_t85_translate_unit`; sửa gate đòi
  `GROQ_API_KEY` sai tại `_t85_post_segments`.
- `Dai_Tang_Kinh/daoanh/scripts/t167_gateway.py` — `FORBIDDEN_TRANSLATE_PROVIDERS`
  + chặn cứng trong `translate_unit`/`translate_prompt`; `DEFAULT_PROVIDER`
  default `'groq'`→`'codex'`.
- `Dai_Tang_Kinh/daoanh/scripts/cbeta_translate_worker.py` — ép `'codex'` tại
  `_worker_via_gateway`; `create_job` default provider + `commit_translation`
  INSERT provenance `'groq'`→`'codex'`; sửa gate đòi GROQ key trong
  `worker_run` (chỉ đòi khi thật sự dùng nhánh legacy).
- `Dai_Tang_Kinh/daoanh/scripts/t50_passage_vi_backfill.py` — ép `'codex'` tại
  nhánh gateway; sửa gate đòi GROQ key (chỉ đòi khi `use_gateway=False`); sửa
  dòng log provider.
- `Dai_Tang_Kinh/daoanh/scripts/ai_batch_transliterate.py` — KHÔNG đổi (giữ
  nguyên `LEGACY_LLM_DISABLED` từ worktree gốc, đúng yêu cầu mục B).
- Backup trước sửa: `Dai_Tang_Kinh/daoanh/docs/sessions/2026-11-14/
  {app.py,t167_gateway.py,cbeta_translate_worker.py,t50_passage_vi_backfill.py,
  ai_batch_transliterate.py}.before-t167-codex-split.bak`.

## 5. Migration / DB

Không có migration schema. Chỉ sửa code (literal/cờ/gate). Không ghi DB thật
trong quá trình audit (DB test = placeholder `data/lineage.db` trống tạo riêng
trong worktree để `import app` không crash, nằm trong `.gitignore`, không phải
DB thật).

## 6. Test cases & kết quả

### 6.1 grep provider trước/sau (xác nhận không còn `'groq'`/`'gemini'` làm provider dịch)

Trước (trên bản backup, 3 call site còn `'groq'` trực tiếp làm provider của
`translate_unit`):
```
app.py.before-t167-codex-split.bak:24488:  _t167.translate_unit('passage', zh, ..., 'groq', ...)
cbeta_translate_worker.py.before-t167-codex-split.bak:376: 'passage', p['original_zh'], str(pid), 'groq', ...
t50_passage_vi_backfill.py.before-t167-codex-split.bak:534: 'passage', raw, ref, 'groq', ...
```
Sau — `grep -n "translate_unit(\|translate_prompt(" app.py scripts/*.py` cho
toàn bộ call site còn lại: **100% `'codex'`** (9 call site trong `app.py`, 1
trong `cbeta_translate_worker.py`, 1 trong `t50_passage_vi_backfill.py`).

Các `'groq'`/`'gemini'` còn sót trong 5 file sau khi sửa **không phải** provider
của đường dịch:
- `app.py` dòng 1540/1554 — tên cột đọc file JSONL đã dịch sẵn (T514 so sánh
  kết quả cũ), không gọi API.
- `app.py` dòng 2757/2769 — `chosen: 'dict'|'groq'|'manual'` trong route admin
  duyệt tên địa danh, đọc giá trị `groq_trans_vi` **đã có sẵn trong DB** (không
  gọi Groq sống).
- `t167_gateway.py` — định nghĩa `FORBIDDEN_TRANSLATE_PROVIDERS`/`PROVIDERS`
  dict (đích chặn, không phải nơi gọi).
- `cbeta_translate_worker.py` dòng 324 (comment) — đã đổi literal INSERT thật
  sang `'codex'`, chỉ còn chữ "Groq" trong comment giải thích lịch sử.

### 6.2 Test giả lập (không gọi API thật) — 4 case yêu cầu

| Case | Lệnh | Kết quả |
|---|---|---|
| (1) Cờ B tắt (default) | `app_module._t73_call_gemini(...)`, `_t126_call_groq(...)` | cả 2 trả `(None, None, 'legacy_llm_disabled')`; `_call_gemini(...)` trả `None` |
| (2) Cờ B bật (`LEGACY_GROQ_FEATURES=True`), mock `requests.post` (không gọi mạng thật) | `_call_gemini('test prompt')` | gọi đúng 1 lần `requests.post` (mock), trả text mock `'ban dich gia lap'` |
| (3) `translate_unit`/`translate_prompt` với provider `'groq'`/`'gemini'` | `g.translate_unit('passage', '道安。', 'ref1', 'groq', rules=[])` / `g.translate_prompt('person', 'x', 'ref2', 'gemini', rules=[])` | cả 2 **`raise PermissionError`** đúng như thiết kế |
| (4) Đường dịch luôn gọi provider codex | `g.DEFAULT_PROVIDER` | `== 'codex'` |

(Script tạm `tests/_t167_codex_split_manual_check.py` dùng để chạy 4 case trên,
đã **xóa sau khi xác nhận PASS** — không phải bộ test chính thức của repo.)

### 6.3 pytest thật (output thật, không bịa)

```
$ python -m pytest tests/test_t167_gateway.py tests/test_t50_auto_translate_person.py -v
...
====================== 41 passed, 172 warnings in 20.22s ======================
```
41/41 PASS (25 trong `test_t167_gateway.py` + 16 trong
`test_t50_auto_translate_person.py`). 172 warning đều là
`DeprecationWarning: datetime.datetime.utcnow()` có từ trước (không liên quan
tới sửa đổi của task này).

Ghi chú môi trường: `app.py` cần `data/lineage.db` tồn tại để import được (mở
connection khi `ensure_cbeta_ref_table()` chạy ở top-level) — đã tạo file
SQLite trống tại `Dai_Tang_Kinh/daoanh/data/lineage.db` trong worktree này
(nằm trong `.gitignore`, không phải DB thật, không ảnh hưởng `data/lineage.db`
thật ở cây chính hay worktree khác).

### 6.4 py_compile

```
$ python -m py_compile app.py scripts/t167_gateway.py scripts/cbeta_translate_worker.py \
    scripts/t50_passage_vi_backfill.py scripts/ai_batch_transliterate.py
PY_COMPILE OK (không lỗi)
```

## 7. Limitation / điểm chưa xác nhận

- **Route QA không auth (mục C):** chưa có giới hạn/đăng nhập — nếu bật
  `LEGACY_GROQ_FEATURES=1`, `/daoanh/api/daitang/qa` tiêu quota Groq cho mọi
  người gọi được route công khai. Admin cần quyết cách bảo vệ (rate-limit theo
  IP, require session, CAPTCHA, ...) trước khi bật cờ trên production.
  **BLOCKER cho việc bật cờ, không phải blocker cho đường dịch.**
- 2 lỗ hổng phát hiện thêm (`api_passage_translate` nhánh legacy,
  `/daoanh/api/segments/translate`) nằm **ngoài** danh sách hàm named gốc của
  task (`_t85_translate_unit`/`_t85_post_segments`) nhưng cùng route T85/T96 và
  cùng mục tiêu "đường dịch luôn Codex" — đã sửa, nhưng Admin nên biết đây là
  thay đổi vượt phạm vi liệt kê ban đầu (ghi rõ lý do ở mục 2).
- Chưa test tích hợp thật với Codex CLI thật (theo đúng ràng buộc "không gọi
  API thật" của task) — hành vi `_call_codex` (subprocess `codex exec`) không
  đổi, không nằm trong phạm vi sửa.
- Chưa merge/tích hợp vào `wt/disable-legacy-llm` hay nhánh chính — chờ Admin
  duyệt theo `docs/process/HARNESS_WORKFLOW.md`.

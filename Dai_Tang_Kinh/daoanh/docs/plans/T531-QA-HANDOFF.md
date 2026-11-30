# T531 — Gói bàn giao QA (cho Claude trong Orca và Codex)

Ngày lập: 2026-11-27. Nguồn: phiên Claude Desktop. File này chỉ tổng hợp; nguồn sự thật là đặc tả và checklist ghi bên dưới.
Không chứa khóa API, token hay bí mật.

---

## 1. Mục tiêu, phạm vi và vai trò

**Mục tiêu:** OpenRouter tạo **bản nháp** dịch Hán→Việt (Phật học) để Admin đọc và xác minh thuật ngữ. Nháp không phải bản dịch chính thức, không tự quyết tên riêng.

**Phạm vi T531:** tạo nháp, kiểm nghĩa, đánh dấu thuật ngữ chưa xác minh (`[?…]`), ghi `openrouter_draft`. **Ngoài phạm vi:** Codex (giai đoạn sau), Pass, ghi `translation_cache` hay `translation_glossary`.

| Bên | Làm | Không làm |
|---|---|---|
| ERNIE `baidu/ernie-5.5-flash-preview:free` (ghim ID) | Dịch nháp | Quyết thuật ngữ; ghi glossary; Pass |
| Ling `inclusionai/ling-3.2-flash:free` (ghim ID, không fallback) | Kiểm nghĩa độc lập, lỗi có đoạn trích | Dịch lại; Pass; làm căn cứ duy nhất |
| Code (không dùng model) | Kiểm nguồn, đóng băng glossary/quy tắc, tra thuật ngữ, quét thuật ngữ (chưa có), neo lỗi, ghi nháp | Dùng `codex_*` hay bản do LLM sinh làm căn cứ |
| Admin | Xác minh thuật ngữ; quyết định trên bản nháp | — |

Gemma, Nemotron và `openrouter/free` không dùng trong pilot.

---

## 2. Quyết định: đã xác nhận, khuyến nghị QA, và đề xuất chưa duyệt

Tách rõ ba loại. **Không suy phê duyệt từ lời AI.**

### 2a. Người dùng đã nói rõ trong chat (không chứng minh được đó là Admin)
- "phê chuẩn đề xuất này, nếu đang làm trên task hiện tại thì tiếp tục…" — phê chuẩn đề xuất ban đầu (mục tiêu, luồng, UI).
- Yêu cầu: chỉ gọi Codex khi không còn từ nào highlight; bản Codex phải gộp nghĩa OpenRouter và chú giải học thuật; dùng được cho đại chúng.
- Yêu cầu UI: dịch tuần tự từng ID; trang song ngữ như bảng dịch Hán văn.
- Trả lời "phương án 1" cho B8, sau khi được hỏi và được giải thích hai phương án. Lời trả lời này là **lựa chọn của người dùng trong chat**, chưa được xác nhận là quyết định Admin.

**Lưu ý:** trong đặc tả cũ có dòng "Admin đã phê chuẩn mục 1–6e" do AI ghi. Dòng đó không có bằng chứng và đã được thay bằng cách ghi trên. Không dùng dòng cũ làm căn cứ.

### 2b. Khuyến nghị QA (chưa phải quyết định)
- **B8:** QA khuyến nghị phương án 1: thuật ngữ chỉ hết highlight khi có bản ghi duyệt của Admin, kèm chứng cứ, phạm vi và thời điểm. Dữ liệu từ điển chỉ là chứng cứ hỗ trợ. **Trạng thái: chờ Admin xác nhận.**
- **B7:** QA khuyến nghị bảng sự kiện `openrouter_draft_decision` (chỉ thêm dòng, gắn `draft_id`, hash, quyết định, người duyệt, thời điểm, lý do). **Trạng thái: chờ Admin chấp thuận.**
- **B9:** QA đề xuất 4 quy tắc (xem mục 3). **Trạng thái: chưa thiết kế xong.**

### 2c. Đề xuất chưa duyệt trong đặc tả v2
Toàn bộ đặc tả `T531-openrouter-draft-flagged-terms.md` (bản hợp nhất v2, ngày 2026-11-27) **chưa được Admin duyệt**. Mục 15a ghi điều kiện trước khi giao triển khai.

---

## 3. Trạng thái B5, B7, B8, B9

| Mục | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| **B5** Nguồn chứng minh duyệt glossary | Trong phần đã kiểm: **chưa tìm thấy cơ chế chứng minh duyệt** | Schema trong `scripts/seed_style_constitution.py:191-199`: `translation_glossary(id, term_zh, term_vi, source_label DEFAULT 'tu_dien_danh_tac', is_locked INTEGER DEFAULT 1, created_at, UNIQUE(term_zh, term_vi))`. Không có cột người duyệt, thời điểm, phạm vi. Seed ghi cứng `is_locked=1` (`seed_style_constitution.py:304-306`). Đường đọc: `app.py:22730`, `app.py:24516`, `app.py:27084`, `core.py:11797`, `canonical_lock.py:1561`. **Chưa đọc schema DB thật.** Schema trong script có thể không khớp DB. |
| **B7** Bảng duyệt bản nháp | QA khuyến nghị; **chưa Admin chấp thuận** | Không thay thế B9. |
| **B8** Cách xử lý thuật ngữ | QA khuyến nghị phương án 1; người dùng chọn phương án 1 trong chat; **chờ Admin xác nhận** | Mục 2a, 2b. |
| **B9** Bản ghi duyệt thuật ngữ | **Chưa thiết kế xong** | Đã có 4 quy tắc (mục 3 dưới). Chưa chốt tên bảng, khóa, quan hệ với `translation_glossary`, cách đóng băng cho lượt chạy. Cần đọc schema thật trước. |

**Bốn quy tắc đề xuất cho B9:**
1. Mỗi lần duyệt có ID riêng; liên kết đúng thuật ngữ, nghĩa, thực thể và phạm vi.
2. Rút duyệt bằng **sự kiện mới tham chiếu bản duyệt cũ**, không sửa dòng cũ.
3. Mỗi lượt dịch đóng băng danh sách ID và phiên bản duyệt cùng hash. Duyệt hoặc rút sau đó không đổi bằng chứng của lượt đã chạy.
4. Quyết định mâu thuẫn hoặc không khớp ngữ cảnh thì giữ highlight để Admin xử lý.

---

## 4. Đường dẫn, HEAD, thay đổi, và kiểm tra

### Đường dẫn tuyệt đối
- Đặc tả: `E:\claude-worktrees\t531-openrouter-draft-flagged\Dai_Tang_Kinh\daoanh\docs\plans\T531-openrouter-draft-flagged-terms.md`
- Checklist: `E:\claude-worktrees\t531-openrouter-draft-flagged\Dai_Tang_Kinh\daoanh\docs\plans\T531-qa-checklist.md`
- File này: `E:\claude-worktrees\t531-openrouter-draft-flagged\Dai_Tang_Kinh\daoanh\docs\plans\T531-QA-HANDOFF.md`
- Code chính: `E:\claude-worktrees\t531-openrouter-draft-flagged\Dai_Tang_Kinh\daoanh\app.py`
- Module thuần: `E:\claude-worktrees\t531-openrouter-draft-flagged\Dai_Tang_Kinh\daoanh\or_draft_rules.py`
- Test: `E:\claude-worktrees\t531-openrouter-draft-flagged\Dai_Tang_Kinh\daoanh\tests\test_or_draft_rules.py`, `test_or_trial_person.py`, `test_or_review_person.py`
- Bằng chứng tự kiểm hiện hành (r3): `E:\claude-worktrees\t531-qa-evidence-r3\` (gồm `pytest.log`, `tracked.patch`, `diffstat.txt`, `sha256.txt`, `head.txt`, `status.txt`)
- Bằng chứng đã thay thế (r2): `E:\claude-worktrees\t531-qa-evidence-r2\`. Không dùng để kết luận.

### HEAD và thay đổi
- HEAD: `5124e98abe82871109c7486be29d01d554dde5ba` (theo `head.txt` r3).
- Thay đổi chưa commit tại thời điểm r3 (theo `status.txt`):
  - ` M app.py`
  - ` M docs/plans/T531-openrouter-draft-flagged-terms.md`
  - `?? docs/plans/T531-qa-checklist.md`
  - `?? or_draft_rules.py`
  - `?? tests/test_or_draft_rules.py`, `tests/test_or_review_person.py`, `tests/test_or_trial_person.py`
- `diffstat.txt` r3: `app.py` +213/-2 (đã tính cả phần ở trên). Đặc tả: 40 dòng thêm.
- **Lưu ý:** bằng chứng r3 chụp trước các lần sửa đặc tả và checklist sau đó. Trạng thái git hiện tại cần chạy lại trước khi QA.

### Tự kiểm và QA độc lập
- **Tự kiểm (người viết code):** `pytest.log` r3: **54 passed, `PYTEST_EXIT=0`**. Lệnh: `python -X utf8 -m pytest -v tests/test_or_draft_rules.py tests/test_or_trial_person.py tests/test_or_review_person.py` trong `Dai_Tang_Kinh/daoanh`.
- **QA độc lập:** **chưa làm.** Không dùng tự kiểm làm bằng chứng đạt.
- Con số "50 passed" và "12/35 test" trong tài liệu cũ đã thay thế, không dùng.

---

## 5. Điểm code đang lệch đặc tả

Lấy từ checklist, nhóm A (mục theo số trong checklist):

| # | Lệch | Vị trí | Ghi chú |
|---|---|---|---|
| 6 | Glossary `is_locked=1` được coi là đã xác minh | `app.py:24516` | Không có bằng chứng duyệt (B5). |
| 9 | Luật tên người chưa áp theo từng thực thể | `_t530_dila_altname_4char` / `pick_alt_form` | Chưa có phân loại thực thể. |
| 12 | Ký tự CJK Ext bị chặn | `or_draft_rules.source_rare_chars` | Đặc tả: CJK Ext hợp lệ không bị chặn. |
| 14 | Chưa có trạng thái `blocked` / `error` / `awaiting_admin` tách khỏi `decision` | Chưa có | |
| 15 | Chưa có `pending_review` / `approved_draft` / `rejected_draft` gắn `draft_id` + hash | Chưa có | |
| 16 | Neo lỗi theo nháp, chưa theo nguyên văn | `_norm_issue` | Đặc tả: `source_quote`, `source_segment_id`, `occurrence`, `anchor_status`. |
| 17 | Chưa có `anchor_status=unverified` | Chưa có | |
| 19 | `codex_recommended` còn trong code | `review_gate`, `_or_review_person` | Không còn là hợp đồng đầu ra T531. |
| 20 | Provenance thiếu: `provider`, `returned_model` ghi `unknown`; reasoning ghi `unset` cố định | `openrouter_client.chat`, `or_draft_rules.provenance` | Pilot chưa chạy được tới khi sửa. |
| 22 | Chưa có bảng `openrouter_draft_decision` | Chưa có | Chờ B7. |
| 24 | Vòng hai chưa tạo `draft_id` mới, `decision=pending_review` | Chưa có | |

Nhóm B (chưa có code): `term_coverage` (B1), quét thuật ngữ độc lập toàn nguyên văn (B2), điều kiện `full` (B4), luật Person theo thực thể (B6), bản ghi duyệt thuật ngữ (B9).

**Ngoài T531:** cổng Codex (B3) không thuộc điều kiện hoàn thành T531.

---

## 6. Điều tra hook

**Cấu hình:** `C:\Users\Nam Thien\.claude\settings.json`. Mục `hooks.PreToolUse` có hai lệnh chạy trước Write, Edit, Bash và PowerShell:
- `python -X utf8 "C:/Users/Nam Thien/.claude/hooks/guard_main_tree.py"`
- `python -X utf8 "C:/Users/Nam Thien/.claude/hooks/guard_c_drive.py"`

**Script:**
- `C:\Users\Nam Thien\.claude\hooks\guard_main_tree.py`: chặn ghi vào cây chính `visjs-app` và lệnh git phá hủy. Với Bash hoặc PowerShell, lệnh bị coi là ghi nếu có từ/mẫu như `>`, `>>`, `cp`, `mv`, `tee`, `mkdir`, hoặc Python có `open(...,'w')`. Chặn khi lệnh đó còn nhắc đường dẫn có chữ `visjs-app`, hoặc khi git ghi nhắm cây chính.
- `C:\Users\Nam Thien\.claude\hooks\guard_c_drive.py`: chặn lệnh có đường dẫn ổ C **và** mẫu ghi như `>`, `open(`, `.write(`, `Set-Content`, `curl -o`, `npm install`.

**Đã quan sát (trong phiên):** nhiều truy vấn chỉ đọc vào DB bị hook chặn với thông báo "lệnh ghi/git nhắm vào cây chính". Lần đổi cú pháp để thử lại bị người dùng phản đối. Không có log các lệnh bị chặn.

**Giả thuyết (suy luận từ mã, chưa kiểm chứng):**
- Truy vấn có `>` (kể cả so sánh trong SQL) bị coi là ghi.
- Lệnh có chữ `visjs-app` trong đường dẫn DB bị coi là nhắm cây chính khi cờ ghi đã bật.
- Đây là heuristic, không phải phân tích SQL.

**Chưa xác minh:**
- Lệnh chính xác nào đã bị chặn; nguyên văn từng lệnh không còn trong phiên.
- Hook có cho phép lệnh đọc-only không `>` hay không. Chưa thử lại.
- Log hook thật (nếu có) chưa đọc.

**Không làm:** không tắt hook, không sửa `settings.json`, không sửa script hook, không lách bằng cách đổi cú pháp.

**Lệnh đọc schema đã soạn, chưa chạy (chờ Admin duyệt):** mở `lineage.db` ở chế độ `mode=ro`, chỉ lấy `sqlite_master` của `translation_glossary`, `openrouter_draft`, `translation_rules`. Nếu bị chặn, dừng và lưu nguyên văn lỗi.

---

## 7. Việc tiếp theo và điều kiện dừng

**Thứ tự:**
1. **Admin xác nhận:** B8 (phương án 1), chấp thuận hoặc từ chối B7, và chốt cách làm B9.
2. **Duyệt lệnh đọc schema** (mục 6) và chạy đúng một lần. Nếu bị chặn, dừng và báo nguyên văn lỗi, không đổi cú pháp.
3. **Hoàn thiện B9** dựa trên schema thật: tên bảng, khóa, quan hệ với `translation_glossary`.
4. **Trình gói B7, B8, B9** cho Admin quyết một lần.
5. **Admin duyệt đặc tả hoàn chỉnh** (mục 15a của đặc tả).
6. **QA độc lập** đối chiếu code với đặc tả, lập danh sách lệch (mục 5 trên).
7. **Mới giao coder** sửa phần lệch.

**Điều kiện dừng:**
- Hook chặn lệnh đọc schema: dừng, báo nguyên văn lỗi.
- Schema thật khác giả định trong đặc tả: dừng, cập nhật đặc tả trước khi làm tiếp.
- Chưa có Admin xác nhận B8, B7, B9: không giao coder, không tạo bảng.
- Yêu cầu chạy model, chạy pilot, ghi DB, commit, merge, push: **không làm** khi chưa có phê duyệt rõ ràng.

**Không được làm trong giai đoạn này:** gọi model; chạy pilot; commit; merge; push; ghi `translation_cache` hay `translation_glossary`; sửa hook; sửa code T531 chưa qua QA.

---

## 8. Câu hỏi cụ thể cho Claude trong Orca và Codex

Nhờ phản biện các điểm sau (không cần sửa code trong lượt này):

1. **B9:** thiết kế bảng duyệt thuật ngữ nên là bảng riêng hay thêm cột vào `translation_glossary`? Quan hệ khóa với `translation_glossary` và `openrouter_draft` ra sao? Cách đóng băng lượt chạy để bằng chứng không đổi khi duyệt sau đó?
2. **`is_locked`:** trong schema thật có cột nào ghi người duyệt hoặc thời điểm không? Nếu không, có cách nào chứng minh duyệt mà không dùng `is_locked` không?
3. **Phân loại ký tự nguồn:** làm sao tách Hán hợp lệ (kể cả CJK Ext A–G) khỏi gaiji `[X/Y]` chưa giải mã và PUA chưa ánh xạ, để chỉ chặn đúng loại cần chặn?
4. **Neo lỗi:** tính `occurrence` hoặc offset như thế nào khi `source_quote` lặp? Xử lý ra sao khi Ling trả trích dẫn không khớp?
5. **`term_coverage=full`:** có thể đo độc lập bằng code như thế nào, và phạm vi nào được tính là "đã quét"?
6. **Provenance:** `openrouter_client.chat` trả `provider` và `model` thật từ phản hồi API như thế nào? Tham số reasoning gửi đi lấy từ đâu?
7. **`codex_recommended`:** nên giữ như thông tin tạm, đổi tên, hay xóa khỏi T531?
8. **Hook:** có cách nào để truy vấn chỉ đọc không bị nhận là ghi, mà không cần sửa hook? Nếu không, đề xuất nào để Admin quyết (tách task riêng)?

---

## 9. Thiếu sót chưa bàn giao được

- **Schema DB thật:** chưa đọc. Lệnh đã soạn, chờ duyệt.
- **Log hook:** chưa có. Không xác định được lệnh cụ thể nào đã bị chặn.
- **Trạng thái git hiện tại:** bằng chứng r3 là ảnh chụp cũ. Chưa chạy lại `git status` trong phiên này.
- **Nguyên văn các lệnh đã bị chặn:** không còn trong phiên.
- **Quota OpenRouter:** UNKNOWN.
- **Gold set cấp đoạn:** chưa tìm thấy trong các nguồn đã kiểm.
- **Quét thuật ngữ độc lập:** chưa làm.
- **QA độc lập:** chưa làm.
- **Ghi nhận phê duyệt Admin:** chưa có bản ghi chính thức nào. Chỉ có lời người dùng trong chat, mục 2a.

# Audit / Bug Fix Report — BUG-059: A003666 (行思) hiển thị 2 tên khác nhau (Hàng Tư / Hành Tư)

> Bug verify: BUG-059. Case: `A003666` (Thanh Nguyên Hành Tư / 青原行思).
> **Chỉ audit + đề xuất. KHÔNG sửa code, KHÔNG ghi DB** trong phiên này — xem mục 8 "Vì sao chưa sửa".

## 0. Cổng đã dùng để kiểm (ghi rõ theo yêu cầu Admin)

| Cổng | Process | Vai trò | Kết quả `name_vi` qua `/daoanh/api/persons/A003666` |
|------|---------|---------|------------------------------------------------------|
| 8081 | `gateway_8081.py` | Frontend cây chính (local) | `"Hàng Tư"`, `source_of_name_vi="TTL (auto_ttl)"`, `confidence=0.8` |
| 8082 | `gateway_wt_8082.py` | Frontend worktree `wt/bugs` | `"Hàng Tư"`, `source_of_name_vi="TTL (auto_ttl)"`, `confidence=0.8` (giống 8081 — cùng DB thật) |
| 5010 | `run_main_app_5010.py` | Backend thật (DB `data/lineage.db`, 1.8GB, WAL đang active) | Backend chung cho cả 8081 và 8082 |
| 8080 | `local_gateway.py` | **CŨ** — đúng như Admin cảnh báo, proxy sang phiên khác | `"Hàng Tư"` nhưng `source_of_name_vi="Đã duyệt"` — **khác** badge của 8081/8082 → xác nhận 8080 chạy code `_t360_resolve_person_name_vi_source` phiên bản cũ, không phản ánh code hiện tại. Không dùng 8080 làm bằng chứng cho báo cáo này. |

Toàn bộ số liệu dưới đây lấy từ cổng **8081** và **8082** (kết quả giống nhau, cùng đọc DB thật `E:\...\Dai_Tang_Kinh\daoanh\data\lineage.db`). Đọc bằng `curl`/`urllib` (API response thật), **không dùng JS inject**.

## 1. Vị trí audit — MỌI nơi hiển thị tên A003666 và nguồn thực tế

| # | Màn hình / API | Tên hiển thị | Nguồn đọc thực tế (file:line) |
|---|------|------|------|
| 1 | `admin/person.html?id=A003666` (header `#hdr-name`) | **Hàng Tư** | `app.py:22082 api_person_by_id()` → `SELECT name_vi FROM people WHERE id=?` (dòng 22090-22097). Badge bên cạnh (`renderNameViBadge`) lấy từ `_t360_resolve_person_name_vi_source()` (app.py:7129) → báo "TTL (auto_ttl)" conf 0.8, **nhưng badge KHÔNG đổi chữ hiển thị** — chữ vẫn là `people.name_vi` thô. |
| 2 | Home `places.html` — panel trái "Pháp hệ" (`#lineage-sidebar-title`, tab mặc định/Marcus/Chồng cây, KHÔNG phải tab Cây DILA) | **Hành Tư** (hoặc "Thanh Nguyên Hành Tư" nếu tab đang xem có TTL formal name) | `places.html:6229 _t86NodeLabel()` → ưu tiên `node.display_name.primary` (nếu `is_formal_name`) → nếu không, `_fmtPersonName(name_zh, node.name_vi)`. `node.name_vi` do server gắn trong `_t86_person_info()` (app.py:6441-6490): ưu tiên `marcus_reference.label_vi` (="Hành Tư", nếu khác `name_zh`) **trước** `people.name_vi`. |
| 3 | Tab **Cây DILA** (`lineage-tree?trees=dila`), đời 34 | **Hàng Tư** (vd "Thanh Nguyên Hàng Tư" nếu ghép thêm tiền tố nhánh) | `app.py:6981 _t506_dila_only_display_name()` — **CHỦ Ý** (T506, Admin chốt 2026-11-01) chỉ đọc `people.name_vi` trực tiếp, không tra TTL/Marcus. Đây **đúng theo thiết kế đã duyệt**, không phải lỗi mới. |
| 4 | Tab **Cây TTL** / **Chồng cây** (`lineage-tree` không `trees=dila`) | **Thanh Nguyên Hành Tư** (`display_name.primary`, `is_formal_name:true`) | `app.py:6940 _t412_resolve_display_name()` → đọc trực tiếp `rdfs:label "Thanh Nguyên Hành Tư"@vi` từ file `data/ttl/TS-Thanh-Nguyen-Hanh-Tu.ttl` (8KB đầu file, regex `_T412_LABEL_RE`), map qua `vn_person_authority.ttl_filename` ↔ `dila_id`. |
| 5 | Panel "Truyền Thừa · Đời thứ N" (admin/places-generation-v2.js, dùng chung data từ `/generation/calculate/<id>`) | Không hiển thị tên riêng A003666 trực tiếp (chỉ số đời) — không liên quan BUG-059. | — |
| 6 | API `GET /daoanh/api/persons/<id>` | `name_vi="Hàng Tư"` (field gốc) + `source_of_name_vi="TTL (auto_ttl)"` (field badge, metadata KHÔNG khớp giá trị) | app.py:22082-22171 |
| 7 | API `GET /daoanh/api/monk/<id>/lineage-tree` (mặc định, không `trees=dila`) | node top-level `name_vi="Hành Tư"`; `display_name.primary="Thanh Nguyên Hành Tư"` | `_t86_person_info` (6441) + `_t412_resolve_display_name` (6940) |
| 8 | API `GET /daoanh/api/monk/<id>/lineage-tree?trees=dila` | node top-level `name_vi="Hành Tư"` (vẫn từ `_t86_person_info`, KHÔNG đổi theo `trees=dila`); `display_name.primary="Hàng Tư"` (chỉ field lồng trong `display_name` mới theo logic DILA-only) | Xác nhận bằng response thật — xem mục 9. |
| 9 | API `GET /daoanh/api/monk/<id>/ancestor-path` (dùng cho quicklist Pháp hệ) | Theo cùng `_t412_resolve_display_name`/`_t86_resolve_display_name` như lineage-tree (không trees=dila) → "Hành Tư"/"Thanh Nguyên Hành Tư" | app.py quanh dòng 7887-7980 |

## 2. Root cause (đã xác minh) — vì sao có 2 (thực ra ≥3) giá trị

**Lớp gây lỗi: resolver (và data quality bên dưới resolver).**

Có **3 hàm resolver tên độc lập, không dùng chung một nguồn ưu tiên**, mỗi hàm tự truy vấn DB theo thứ tự khác nhau:

1. `app.py:22082 api_person_by_id()` (phục vụ `admin/person.html`) — đọc **trực tiếp** cột `people.name_vi`, không qua resolver nào cả. Badge (`_t360_resolve_person_name_vi_source`) được tính **riêng**, chỉ để tô màu/nhãn độ tin cậy, không ảnh hưởng chữ hiển thị → Admin thấy badge "TTL (auto_ttl) 0.8" đứng cạnh chữ "Hàng Tư" dù chính nguồn TTL đó ghi "Hành Tư" — đây là lỗi **tách rời giữa chữ hiển thị và nguồn mà badge mô tả**.
2. `app.py:6441 _t86_person_info()` (phục vụ `/lineage-tree`, `/ancestor-path`, node top-level `name_vi`) — ưu tiên `marcus_reference.label_vi` **trước** `people.name_vi`. Với A003666: `marcus_reference.label_vi="Hành Tư"` khác `label(zh)="行思"` → thắng, trả "Hành Tư".
3. `app.py:6940 _t412_resolve_display_name()` + `app.py:6981 _t506_dila_only_display_name()` (field `display_name` lồng trong node, phục vụ 3 tab cây) — đọc `rdfs:label@vi` trực tiếp từ file TTL (`data/ttl/TS-Thanh-Nguyen-Hanh-Tu.ttl` = "Thanh Nguyên Hành Tư") cho mọi tab trừ tab Cây DILA; tab Cây DILA cố ý ép đọc lại `people.name_vi` thô ("Hàng Tư") — **theo đúng quyết định T506 đã được Admin chốt 2026-11-01**, không phải lỗi phát sinh mới.

**Vì sao "Hành Tư" và "Hàng Tư" khác nhau ở tầng data:** cột `people.name_vi` (bảng `people`, `source_id=1`, `source_origin='DILA'`) chứa **"Hàng Tư"**, trong khi **CẢ 3 nguồn độc lập khác** đều đồng thuận "Hành Tư":
   - `marcus_reference.label_vi="Hành Tư"` (label_vi_source=`auto_hanviet_T51f`, confidence 0.5 — pipeline phiên âm Hán-Việt tự động T51f)
   - `vn_person_authority.name_vi="Hành Tư"` (từ TTL `TS-Thanh-Nguyen-Hanh-Tu.ttl`, status=`auto_ttl`) — nội dung tiểu sử trong chính file TTL này dùng "Hành Tư" nhất quán xuyên suốt (một vị tổ Thiền tông nổi tiếng, tên quen dùng trong học giới Việt Nam là "Thanh Nguyên Hành Tư")
   - `ai_person_name.name_vi_ai="Hành Tư"` (gợi ý LLM, bảng cache riêng — KHÔNG phải nguồn chính thức theo CLAUDE.md, chỉ nêu để đối chiếu)

   `行` là chữ đa âm (hành/hàng/hạnh…); "Hàng Tư" nhiều khả năng là kết quả một lượt phiên âm tự động chọn sai âm đọc cho `行` trong ngữ cảnh này. **Quan trọng:** cột `people.name_vi` được gắn `source_origin='DILA'`, nhưng theo đúng quy tắc đã ghi trong `CLAUDE.md` §"ZQ — nguồn tên tiếng Việt": *"Mọi tên Việt trong DB đều do ZQ tạo (phiên âm tự động, confidence 0.5), không phải từ DILA"* — nên nhãn `source_origin='DILA'` trên cột này tự nó đã sai lệch (gán nhãn DILA cho một giá trị auto-transliterate), khiến admin/person.html hiển thị "Hàng Tư" như thể là dữ liệu có thẩm quyền.

Bảng tổng hợp nguồn/giá trị thật (đọc trực tiếp SQLite, cổng DB thật qua backend 5010):

| Bảng.cột | Giá trị | source/status | confidence |
|---|---|---|---|
| `people.name_vi` | **Hàng Tư** | `source_origin='DILA'`, `source_id=1` (nhãn này không đúng theo CLAUDE.md ZQ rule) | — |
| `marcus_reference.label_vi` | Hành Tư | `label_vi_source='auto_hanviet_T51f'` | 0.5 |
| `vn_person_authority.name_vi` | Hành Tư | `status='auto_ttl'`, `ttl_filename='TS-Thanh-Nguyen-Hanh-Tu'` | — |
| TTL file `rdfs:label@vi` | Thanh Nguyên Hành Tư | nội dung file gốc (curated) | — |
| `ai_person_name.name_vi_ai` | Hành Tư | LLM gợi ý (gemini-3.1-flash-lite), chỉ tham khảo | — |
| `person_display_names` | (không có row cho A003666) | — | — |
| `person_name_correction` | (không có row) | — | — |
| `people_name_vi_history` | (không có row — chưa từng có audit trail sửa tên) | — | — |

## 3. Data/API contract trước → sau

Chưa đổi contract nào trong phiên này (chỉ audit). Bảng dưới liệt kê trạng thái HIỆN TẠI cho rõ:

| | Hiện tại |
|--|-------|
| `GET /daoanh/api/persons/A003666` | `name_vi:"Hàng Tư"`, `source_of_name_vi:"TTL (auto_ttl)"` — **2 field không khớp nhau** |
| `GET /daoanh/api/monk/A003666/lineage-tree` (mặc định) | node.`name_vi:"Hành Tư"`, node.`display_name.primary:"Thanh Nguyên Hành Tư"` |
| `GET /daoanh/api/monk/A003666/lineage-tree?trees=dila` | node.`name_vi:"Hành Tư"` (không đổi theo `trees=dila` — chỉ ảnh hưởng `display_name`), `display_name.primary:"Hàng Tư"` |

## 4. Files changed

**Không có file nào bị sửa trong phiên này.** Đây là audit/đề xuất theo đúng yêu cầu — xem mục 8.

## 5. Migration / DB

Không chạm DB. Không có migration.

## 6. Test cases & kết quả (đọc API thật, 2 cổng)

| Case | Input | Kết quả 8081 | Kết quả 8082 | Khớp nhau? |
|------|-------|------|------|------|
| `admin/person.html` qua API | `/daoanh/api/persons/A003666` | `name_vi="Hàng Tư"`, badge `"TTL (auto_ttl)"/0.8/yellow` | giống | ✅ (2 cổng cùng DB thật, đúng hành vi hiện tại — dù SAI theo kỳ vọng SSOT) |
| Home Pháp hệ (lineage-tree mặc định) | `/daoanh/api/monk/A003666/lineage-tree?up=1&down=1` | `name_vi="Hành Tư"`, `display_name.primary="Thanh Nguyên Hành Tư"` | giống | ✅ |
| Tab Cây DILA | `/daoanh/api/monk/A003666/lineage-tree?trees=dila&up=1&down=1` | `display_name.primary="Hàng Tư"` (đúng thiết kế T506) | giống | ✅ |
| Fallback: cổng cũ 8080 (không dùng làm bằng chứng chính) | `/daoanh/api/persons/A003666` | `name_vi="Hàng Tư"`, `source_of_name_vi="Đã duyệt"` | — | ⚠️ khác 8081/8082 → xác nhận cảnh báo Admin đúng, 8080 chạy code cũ |

## 7. Limitation / data gap còn lại

- Chưa sửa gì — chờ quyết định Admin (mục 9).
- `person_display_names` (bảng được thiết kế làm nguồn ưu tiên cao nhất theo comment T360 trong code) **chưa có record nào cho A003666** (và theo code comment, "hiện có rất ít record" nói chung) — nếu chọn SSOT là bảng này thì cần backfill trước.
- Chưa rà toàn bộ các entity khác có cùng pattern (marcus/TTL/ai_person_name đồng thuận một giá trị, `people.name_vi` lệch) — phạm vi BUG-059 chỉ giới hạn A003666 theo yêu cầu Admin; nếu muốn biết quy mô ảnh hưởng toàn hệ thống cần một audit riêng (không làm trong phiên này).

## 8. Vì sao CHƯA sửa code

Theo đúng ràng buộc Admin giao cho task này:
- "Việc sửa `people.name_vi` từ 'Hàng Tư' thành 'Hành Tư' hay ngược lại **CẦN ADMIN DUYỆT**, không tự làm."
- "Không ghi DB."
- Nếu chỉ sửa resolver mà **không** sửa/không biết `people.name_vi` nào là đúng, bất kỳ hợp nhất resolver nào cũng đang ngầm chọn một phe (ví dụ ưu tiên marcus/TTL hơn `people.name_vi`) — đó chính là quyết định nội dung ("tên nào đúng") trá hình thành quyết định kỹ thuật, nên cũng cần Admin chốt trước.
- Thêm nữa: `_t86_person_info`, `_t412_resolve_display_name`, `_t506_dila_only_display_name` được dùng bởi RẤT nhiều route khác (`lineage-tree`, `ancestor-path`, `ancestor-spine`, 3 tab cây, quicklist Pháp hệ...) — sửa thứ tự ưu tiên ở đây có blast radius lớn, rủi ro hồi quy cho các node khác nếu làm vội trong 1 phiên audit, trái với ràng buộc "Không làm regression tab/route khác".
- `app.py` đang có thay đổi uncommitted của BUG-057 (đã kiểm `git status` trước khi đọc — xác nhận các dòng mình đọc ở trên nằm NGOÀI đoạn BUG-057 đang sửa, không bị đụng, nhưng để an toàn và tránh đè lên patch đang dở, không tự sửa `app.py` trong phiên BUG-059 này).

## 9. Đề xuất nguồn thống nhất (SSOT) — xin Admin chọn 1 trong các phương án

**Phương án A (khuyến nghị):** Chọn **1 cột duy nhất** làm SSOT hiển thị tên Việt cho mọi UI (ví dụ `people.name_vi`, SAU KHI sửa giá trị sai), rồi viết **1 hàm resolver duy nhất** dùng ở cả 4 nơi (`api_person_by_id`, `_t86_person_info`, `_t412_resolve_display_name` nhánh non-TTL, badge T360) thay cho 3 hàm độc lập hiện tại. Ưu điểm: sửa 1 chỗ → tất cả nơi khác tự động đồng bộ (đúng yêu cầu gốc của Admin). Nhược điểm: cần sửa dữ liệu `people.name_vi` (cần Admin duyệt từng trường hợp hoặc duyệt quy tắc "marcus+TTL đồng thuận thì ưu tiên hơn auto DILA-table"), và cần sửa nhiều hàm trong `app.py` (rủi ro hồi quy nếu không test kỹ từng route).

**Phương án B (ít rủi ro hơn, không cần sửa `people.name_vi` ngay):** Giữ `people.name_vi` làm dữ liệu "DILA raw auto-transliterate" như hiện tại (đổi nhãn `source_origin` từ `'DILA'` thành `'ZQLOCAL'`/tương đương cho đúng CLAUDE.md), nhưng **admin/person.html đổi sang hiển thị theo cùng resolver `_t360_resolve_person_name_vi_source` đang dùng cho badge** — nghĩa là khi có `vn_person_authority`/`person_display_names` xác nhận một tên khác, hiển thị tên đó làm chữ chính, kèm "(DILA raw: Hàng Tư)" bên dưới dạng phụ. Ưu điểm: không cần sửa DB ngay, không cần Admin duyệt đổi "Hàng Tư"→"Hành Tư" ngay lập tức — chỉ cần Admin duyệt *cách hiển thị*. Nhược điểm: `people.name_vi` vẫn chứa giá trị khả nghi, chưa giải quyết gốc.

**Khuyến nghị của agent:** làm Phương án B trước (an toàn, nhanh, không đụng DB) để admin/person.html và Home đồng bộ ngay; sau đó làm Phương án A như một task riêng (ví dụ T-tên-SSOT) để dọn dứt điểm `people.name_vi` toàn hệ thống, có audit quy mô + rollback.

## 10. Câu hỏi cần Admin quyết

1. **A003666 nên hiển thị "Hành Tư" hay giữ "Hàng Tư"?** (3 nguồn độc lập — Marcus auto-hanviet, TTL curated, LLM gợi ý — đều đồng thuận "Hành Tư"; chỉ `people.name_vi` một mình giữ "Hàng Tư". Đây là vị tổ Thiền tông quen gọi "Thanh Nguyên Hành Tư" trong tài liệu Việt ngữ.)
2. Nếu đổi: cho phép agent khác (có quyền ghi DB, qua quy trình `wt_integrate.py`) sửa `people.name_vi` cho riêng A003666, hay cần một đợt rà soát/sửa theo lô cho các trường hợp tương tự (marcus+TTL đồng thuận ≠ people.name_vi)?
3. Chọn Phương án A hay B ở mục 9 cho việc thống nhất resolver? Hay Admin muốn một phương án khác?
4. Badge "nguồn/độ tin cậy" hiện tại (`_t360_resolve_person_name_vi_source`) có nên được dùng để **ẩn/cảnh báo rõ hơn** trên admin/person.html khi badge và chữ hiển thị lệch nhau (như case này), thay vì chỉ hiện màu nhãn nhỏ?

---

## 11. Phiên 2 (2026-11-21) — Panel "Pháp hệ" trên Home chưa đồng bộ 4 chữ; kiểm alt_names A003666/A001719

> Bổ sung theo yêu cầu Admin (ưu tiên trên việc đang làm): panel "Pháp hệ" trên Home, A003666, tab mặc định (= Cây DILA), hiện "Pháp hệ · 行思 (Hành Tư) A003666", quicklist "Đời thứ 33 - Huệ Năng" / "Đời thứ 34 - Hành Tư" — đều 2 chữ, cần 4 chữ: "Đại Giám Huệ Năng" (đời 33) / "Thanh Nguyên Hành Tư" (đời 34), đúng cách tab Cây DILA đã làm ở BUG-057. Mục này **không xoá nội dung mục 1-10** (phiên 1), chỉ bổ sung.

### 11.1 Root cause thứ 2 (bên cạnh root cause mục 2 — 3 resolver không dùng chung SSOT)

Panel "Pháp hệ" trên Home có 2 phần, lấy dữ liệu từ 2 route khác nhau:

| Phần UI | Route | Hàm resolver (trước phiên 2) | Vì sao sai |
|---|---|---|---|
| Tiêu đề `#lineage-sidebar-title` | `/daoanh/api/monk/<id>/lineage-tree?trees=dila` → field `center` (`api_monk_lineage_tree`) | `_t506_dila_only_display_name()` — không ép `is_formal_name=True`, không nâng alt_name 4 chữ | `display_name.is_formal_name=False` → `_t86NodeLabel()` (places.html:6229) rơi về `_fmtPersonName(n.name_zh, n.name_vi)`; `n.name_vi` do `_t86_person_info()` gắn, ưu tiên `marcus_reference.label_vi` (xem mục 2) |
| Quicklist (`#lineage-quicklist`) | `/daoanh/api/monk/<id>/ancestor-path?trees=dila` (`api_monk_ancestor_path`) | `_t506_dila_only_display_name()` + ép `is_formal_name=True` + `_t530_dila_altname_4char()` (BUG-057 vòng 5, đã vá đúng) | Đúng về code worktree, nhưng server thật đang chạy (mục 11.2) là app.py CÂY CHÍNH, chưa có nhánh này |

**Kết luận:** BUG-057 (2026-11-20) chỉ vá route quicklist (`api_monk_ancestor_path`), bỏ sót route canvas/tiêu đề (`api_monk_lineage_tree`) — 2 route lẽ ra phải đồng bộ vì cùng phục vụ 1 tab.

### 11.2 Xác nhận cổng 8081/8082/5010 đang chạy app.py CÂY CHÍNH, không phải worktree

- `data/lineage.db` trong worktree `wt/bugs` chỉ là file stub 60KB (DB thật 1.8GB nằm ở cây chính); `data/ttl/` không tồn tại trong worktree → app.py worktree không thể là code đang phục vụ API thật.
- Tiến trình backend cổng 5010 (`run_main_app_5010.py`) start lúc **2026-11-20 16:00:02** (`Get-Process -StartTime`); app.py cây chính hiện có mtime 2026-11-21 10:38 nhưng đọc trực tiếp dòng 7858-7958 cây chính cho thấy `api_monk_ancestor_path` **không có nhánh `view_name=='dila'`** cho display_name — khớp với `curl` thật qua cổng 8082 (`trees=dila` vẫn trả `name_source="TTL"`, hành vi của `_t412_resolve_display_name`, không phải `_t506_dila_only_display_name`).
- Theo AGENTS.md §17 ("dự án song song — 4 cổng chia sẻ") + tiền lệ BUG-057 mục 8.4: không khởi động lại / không đụng 8080/8081/8082/5010. Browser-verify code worktree mới cần dựng gateway+API tạm ở cổng khác (như 8096/5011 BUG-057 đã dùng) — **phiên này CHƯA dựng** (xem 11.5).

### 11.3 Kiểm alt_names (script Python độc lập, đọc trực tiếp DB thật read-only, chạy đúng thuật toán `_t530_dila_altname_4char`, không qua HTTP)

**A003666** — `people.name_zh="行思"`, `people.name_vi="Hành Tư"` (xem 11.4 về giá trị này). alt_names 4-ký-tự-Hán: `弘濟禪師`, `青原行思`, `靖居和尚`. Qua lọc hậu tố hành chính/thứ bậc: cả 3 đều pass. So khớp chính xác 2 ký tự cuối = `name_zh`: chỉ `青原行思` khớp (1 ứng viên duy nhất). `place_zh="青原"` → `hanviet_fallback`: `青`=thanh, `原`=nguyên → `place_vi="Thanh Nguyên"`. **`full_vi="Thanh Nguyên Hành Tư"` — khớp đúng đề xuất Admin, thuật toán + dữ liệu hiện có đã đủ, không cần sửa alt_names/DB.**

**A001719** — `people.name_zh="惠能"`, `people.name_vi="Huệ Năng"`. alt_names 4-ký-tự-Hán: `大鑑慧能`, `六祖慧能`, `六祖惠能`, `大鑑禪師`, `曹溪六祖`, `真宗禪師`, `普覺禪師`, `圓明禪師`. Lọc: `六祖慧能`/`六祖惠能` bị loại bởi guard thứ bậc (`六祖`=Lục Tổ=ordinal+祖 — đúng như comment trong code đã dự đoán sẵn case A001719 khi viết rule này). Còn lại không ứng viên nào khớp chính xác 2 ký tự cuối=`"惠能"` (`大鑑慧能` cuối là `慧能`, khác ký tự đầu `慧`≠`惠`). Fallback phiên âm: `hanviet_fallback` tra `慧`→**"Tuệ"** (không phải "Huệ"), `能`→"năng" → "Tuệ Năng" ≠ `name_vi="Huệ Năng"` → không khớp. 4 ứng viên còn lại đều là danh hiệu (`禪師`/`六祖`) → không liên quan. **Kết quả: hàm trả `None` — "Đại Giám Huệ Năng" KHÔNG tự sinh được từ thuật toán + dữ liệu hiện có**, vì 2 lý do: (1) `大鑑` (Đại Giám) là **thụy hiệu do vua ban, không phải địa danh/núi/đạo tràng** như quy tắc giả định — đúng như Admin lo ngại ở câu hỏi gốc; (2) `hanviet_fallback` không có mục cho `鑑` (NULL) nên dù bỏ qua (1), bước tính `place_vi` vẫn fail; thêm nữa âm `慧`→"Tuệ" trong bảng khác "Huệ" nên phép so khớp phiên âm cũng không qua được dù đã bỏ qua (1)-(2). Hàm **không trả nhầm** tên sai (không có false positive), chỉ đơn giản không tạo được tên 4 chữ cho đời 33.

### 11.4 Lưu ý — `people.name_vi` A003666 đã khác báo cáo phiên 1

Phiên 1 ghi `people.name_vi="Hàng Tư"`. Kiểm lại ngay bây giờ (read-only, cây chính): `people.name_vi="Hành Tư"` — đã khớp 3 nguồn độc lập nêu ở mục 2. Agent phiên 2 **không ghi DB** (không chạy UPDATE nào) — giá trị đã đổi bởi hành động khác (Admin duyệt qua UI, hoặc 1 session khác) giữa phiên 1 và phiên 2. Cần Admin xác nhận đây là thay đổi có chủ đích.

### 11.5 Đã sửa (code, KHÔNG ghi DB)

File `daoanh/app.py`, backup `docs/sessions/2026-11-21/app.py.before_bug059_dila_tree_4char`:
- Hàm chung mới `_t530_dila_altname_upgrade(conn, person_id, display_name)` (sau `_t506_dila_only_display_name`).
- `api_monk_lineage_tree()` nhánh `view_name=='dila'`: bọc thêm `_t530_dila_altname_upgrade()` — áp cho mọi node canvas + node `center` (nguồn tiêu đề panel Home).
- `api_monk_ancestor_path()` nhánh `view_name=='dila'`: refactor 15 dòng inline thành 1 lời gọi hàm chung — hành vi không đổi (đã so khớp logic trước khi sửa).
- `py_compile` OK. **Chưa browser-verify** (xem 11.2 — cần server tạm). Chưa commit, chưa Admin xác nhận DONE.
- A001719 (đời 33): **chưa có cách sửa** — xem 11.6 câu hỏi Admin.

### 11.6 Câu hỏi Admin cần quyết (bổ sung)

1. A003666 "Thanh Nguyên Hành Tư": chấp nhận patch 11.5, hay cần browser-verify qua server tạm (cổng khác, không đụng 8080/8081/8082/5010) trước?
2. A001719 "Đại Giám Huệ Năng": thuật toán hiện tại không tạo ra được (11.3). Chọn hướng nào — (a) nới quy tắc cho phép thụy hiệu/danh hiệu làm 2 ký tự đầu (cần audit quy mô ảnh hưởng người khác trước khi nới), (b) bổ sung âm `鑑`→"Giám" + chấp nhận so khớp `慧`≈`惠` cho riêng case này (vẫn cần quyết (a) vì bản chất vẫn là thụy hiệu), hay (c) giữ "Huệ Năng" 2 chữ cho đời 33, chỉ sửa case có alt_name địa danh+pháp hiệu thật như A003666?
3. `people.name_vi="Hành Tư"` hiện tại (11.4) — xác nhận là thay đổi có chủ đích, không cần điều tra thêm?
4. Có cần dựng server tạm để browser-verify patch 11.5 trước khi quyết câu 1, hay chấp nhận bằng chứng tính toán trực tiếp ở 11.3 là đủ?

**Trạng thái phiên 2:** 🔧 ĐÃ CODE PHẦN A003666 — CHƯA browser-verify, CHƯA commit, CHƯA Admin xác nhận DONE. A001719 CHƯA có cách sửa, chờ Admin quyết 11.6 câu 2.

---

## 12. Phiên 3 (2026-11-21, tiếp theo) — Admin chốt quy tắc mới, A001719 xong, xác nhận KHÔNG cần ghi DB

> Chi tiết đầy đủ (bảng kết quả, code diff, lý do kỹ thuật, câu hỏi còn lại) đã ghi ở
> `docs/bugs.md` mục **"BUG-059 — Phiên 3"** — mục này chỉ tóm tắt để không trùng lặp.

- Admin chốt: 2 ký tự đầu biến thể 4 chữ có thể là **danh hiệu/hiệu thụy**, không bắt
  buộc địa danh (nới từ quy tắc phiên 2). Đã sửa `app.py`: thêm `_T530_CHAR_OVERRIDE`
  cục bộ (`鑑`→Giám, `慧`→Huệ) chỉ dùng trong hàm tính alt-name 4 chữ của tab Cây DILA
  — không đổi `CUSTOM_HANVIET`/`hanviet_fallback` toàn cục.
- Kiểm bằng script Python độc lập chạy đúng thuật toán đã patch, đọc DB thật read-only:
  **A003666 → "Thanh Nguyên Hành Tư"**, **A001719 → "Đại Giám Huệ Năng"** — cả 2 khớp
  đúng đề xuất Admin.
- Đã thử dựng server tạm để browser-verify (theo đúng cách BUG-057 đã làm ở 8096/5011)
  nhưng bước trỏ `data/` sang dữ liệu thật cây chính bị hook bảo vệ dự án chặn — agent
  không lách hook, dừng ở bằng chứng script độc lập (xem bugs.md mục 8.3).
- `people.name_vi` A003666: kiểm NGAY TRƯỚC KHI ghi theo đúng yêu cầu Admin → giá trị
  **đã là "Hành Tư"** (không còn "Hàng Tư"); `people_name_vi_history` id=796 cho thấy
  thay đổi này đã được thực hiện qua đường ghi hợp lệ, actor `nhatdoaphuvan@gmail.com`,
  lúc `2026-11-21T10:38:20`, TRƯỚC khi agent nhận lệnh ghi → **KHÔNG ghi DB** trong
  phiên này.
- Còn lại: chưa commit/tích hợp/Admin xác nhận DONE; 3 câu hỏi Admin ở bugs.md mục 8.6.

# T531 — Đề xuất GUI MVP: "Dịch Trường Ngọc Hoa" cho ID DILA đầu tiên

**Trạng thái: ĐỀ XUẤT (PROPOSAL), chưa được Admin phê duyệt triển khai.**
Tài liệu này không thay đổi mã nguồn, không chạy model, không ghi DB, không commit.

## 0. Danh tính (phải đọc trước)

| Mục | Giá trị |
|---|---|
| Tên hiển thị cho người dùng | **Dịch Trường Ngọc Hoa** (tên Admin đặt; tên gọi tiếng Anh dùng trong tài liệu: Dich Truong Ngoc Hoa) |
| Ghi nguồn đề xuất | Dự án do **ZQ** đề xuất. Đây là chỉ dẫn rõ ràng của người dùng, không phải phê duyệt đặt tên mới. ZQ **không** là nguồn sự thật về dữ liệu DILA. |
| Nguồn sự thật dữ liệu | Raw XML DILA (bất biến), ID DILA hiện có, namespace Turtle hiện có |
| Worktree | `E:/claude-worktrees/t531-openrouter-draft-flagged` |
| Nhánh | `wt/t531-openrouter-draft-flagged` |
| HEAD tại thời điểm viết | `5124e98a` (có thay đổi chưa commit, không đổi trong tài liệu này) |
| Server nghiệp vụ (theo AGENTS.md mục 10) | `app.py`, cổng 5000. `server.py`, cổng 5001 (đăng nhập). |
| Gateway local (theo CLAUDE.md) | `local_gateway.py`, cổng 8080, chỉ dùng local dev. |
| Xung đột đã ghi trong repo | Server Node.js khác (ZenQ Premium) bind `[::]:8080` (CLAUDE.md dòng 41). Trạng thái chạy hiện tại chưa kiểm. |

Cách chọn cổng và định tuyến là việc **khám phá khi triển khai**: xác minh process đang phục vụ, worktree và PID; sau đó chọn đường định tuyến hiện có phù hợp. Không cần Admin chọn cổng trước.

Tên "ZenQ" trong repo còn có nghĩa khác (hiến pháp dữ liệu `docs/SCHEMA_DESIGN.md`). Tài liệu này dùng tên **Dịch Trường Ngọc Hoa** để tránh nhầm lẫn.

> **Wireframe UX (đề xuất, chờ Codex UI QA):** xem `T531-DICH-TRUONG-NGOC-HOA-UI-WIREFRAME.md` (cùng thư mục). Tài liệu đó là đặc tả trải nghiệm, không phải HTML/CSS, và không có màn hình nào đang chạy.

## 1. Mục tiêu MVP

- Một GUI web (mặc định Flask hiện có) để xem và chạy **một ID DILA Person** đầu tiên.
- Luồng: chọn ID → xem trước nguồn (chỉ đọc) → kiểm tra sẵn sàng (model, quota, ngân sách) → **Chạy nháp** và **Chạy đánh giá** bấm rõ ràng → tiến trình và lỗi → song ngữ có đánh dấu → lịch sử artifact.
- Không làm trong MVP: chín agent, batch nhiều ID, framework mới (LangGraph, thay dashboard bằng FastAPI), xuất bản công khai, bản dịch Codex cuối, PASS tự động.

## 2. Phân biệt bốn loại dữ liệu (bắt buộc)

| Loại | Nguồn | Quy tắc |
|---|---|---|
| **Nguồn gốc (source text)** | Raw XML DILA | Chỉ đọc. Không sửa. Hash để đối chiếu. |
| **Xác thực nguồn (source validation)** | Code kiểm: gaiji, ký tự PUA, lỗi giải mã | Chặn khi không đọc được (T531 mục 4). Không gọi model. |
| **Định danh (identity resolution)** | ID DILA hiện có, namespace Turtle, `owl:sameAs` đã có | Giữ nguyên. Chưa có yêu cầu bảo toàn được kiểm chứng là đang sai; đây là yêu cầu bổ sung phải có trong triển khai. Không suy ra cạnh lineage mới. |
| **Văn bản do model sinh** | ERNIE (nháp), Nemotron `nvidia/nemotron-3.5-lightning:free` qua OpenRouter (kiểm nghĩa, theo spec v5) | Luôn có provenance. Trạng thái nháp cho đến khi có quyết định duyệt. |

Liên kết bản dịch sinh ra với ID DILA là hợp lệ, miễn là phân biệt rõ với dữ liệu nguồn. Bản đã duyệt có thể không giữ nhãn nháp vĩnh viễn, nhưng vẫn giữ provenance và lịch sử duyệt.

## 3. Luồng GUI

1. **Chọn ID qua Person Index có sẵn.** Dùng trang `admin/dila_person_index.html` và các API hiện có: `GET /daoanh/api/dila/persons` (tìm kiếm), `GET /daoanh/api/dila/persons/adjacent?id=` (ID trước/sau), `GET /daoanh/api/dila/persons/stats` (thống kê). Không xây lại index, không parse lại XML. Đây là điểm vào của MVP.
2. **Xem trước nguồn (chỉ đọc) qua nguồn chuẩn có sẵn.** Nguồn được ghép theo đường đã có: `_t148_get_extra(pid)` (dữ liệu XML đã parse từ `ttl_v2_source_records.raw_text`, nạp vào bộ nhớ tiến trình) và `_dila_person_source(...)` (ghép tên và tiểu sử trong `people` với phần XML). Hiển thị nguyên văn Hán, nguồn gốc, hash. Không gọi model. Không giả định `people.bio` đơn thuần là toàn bộ thẻ DILA. Phải truy vết nguồn từng trường và độ đầy đủ của từng ID trước khi triển khai.
3. **Kiểm tra sẵn sàng (preflight).** Với mỗi model đã ghim:
   - kiểm có trong catalog OpenRouter lúc chạy: có, không có, hoặc không kiểm được;
   - quota: có bằng chứng số còn lại, hoặc **UNKNOWN**;
   - ngân sách: có ước lượng, hoặc **UNKNOWN**.
   Kết quả preflight là **không sẵn sàng** (BLOCKED) khi model không kiểm được, không có trong catalog, hoặc quota/ngân sách UNKNOWN. Khi đó nút chạy bị vô hiệu hóa, hoặc Admin ghi rõ lý do và cơ chế ghi đè theo chính sách đã tài liệu hóa (xem mục 6). **Không tự động thay model.** Vắng mặt trong catalog không chứng minh model không tồn tại trên toàn hệ thống.
4. **Chạy nháp.** Nút bấm rõ ràng. Tiến trình theo bước và lỗi cụ thể hiển thị.
5. **Chạy đánh giá.** Nút bấm rõ ràng, chỉ sau khi có nháp hợp lệ.
6. **Xem song ngữ.** Cột nguyên văn và cột nháp. Ghép theo dòng chỉ là **căn chỉnh hiển thị**, không phải bằng chứng ngữ nghĩa. Hiển thị:
   - mọi lần xuất hiện được **phát hiện** của thuật ngữ, kèm span nguồn (từ `scan_source_han`);
   - `[?...]` cho thuật ngữ cần xác minh;
   - `unlocated` cho lần phát hiện mà không định vị được trong nháp, hiện ở đầu trang;
   - vấn đề do đánh giá nêu, kèm trạng thái neo nguồn;
   - độ phủ `partial` hoặc `unverified`. Không hiển thị `full`.
   Không hứa rằng mọi thuật ngữ đều được phát hiện. Thuật ngữ không có trong glossary đã xác minh thì không được gắn nhãn đã xác minh.
7. **Lịch sử artifact.** Liệt kê các lượt chạy, nháp và đánh giá theo `draft_id` và hash. Không sửa bản cũ.

**Nút duyệt** (`approved_draft`, `rejected_draft`, duyệt thuật ngữ B9) có thể để **vô hiệu hóa trong demo kỹ thuật đầu tiên**. Việc xem một nháp chưa duyệt **không** đòi hỏi giao diện B7/B9 hoàn chỉnh. Nhưng nếu không có bằng chứng glossary đã duyệt thì không được ghi là đã xác minh.

## 4. Nguyên tắc model

- Model được ghim ID đầy đủ, chỉ qua OpenRouter Free. Không dùng OpenAI API. Cấm `openrouter/free` trong đường pilot và production (spec v5). Không fallback tự động (T531 mục 2).
- Hai model đã ghim trong code: `baidu/ernie-5.5-flash-preview:free` (nháp) và `inclusionai/ling-3.2-flash:free` (đánh giá, trong `or_draft_rules.py`). Đây là **chênh lệch spec–code**: spec v5 chọn Nemotron `nvidia/nemotron-3.5-lightning:free` cho vai trò kiểm nghĩa; code chưa đổi.
- Báo cáo kiểm catalog do Codex cung cấp không thấy đúng ID Ling trong một lần truy vấn (ID này nay không còn là model kiểm nghĩa theo spec v5). Đây là bằng chứng chưa tái xác minh. Trường hợp này là **model không kiểm được ở preflight**, không phải chỉ dẫn tự động thay model. Admin chọn model khác nếu cần.
- Mỗi lượt ghi provenance: model yêu cầu, model trả về (nếu adapter cung cấp), tham số, hash prompt, hash nguồn, hash quy tắc, hash glossary (T531 mục 10). Hiện adapter chưa trả provider và model thật.

## 5. Đánh giá chất lượng và kỹ thuật tách biệt

- **Smoke kỹ thuật** (không có gold set): kiểm luồng chạy, lưu artifact, hiển thị đúng. Không được ghi là đánh giá chất lượng.
- **Pilot đánh giá chất lượng** (cần gold set do người chuyên môn duyệt): thao tác riêng, cần phê duyệt riêng.

Phân tách này là **đề xuất làm rõ phạm vi, Codex đã đồng ý; chờ Admin xác nhận chính thức**.

AI chấm điểm (kể cả tự tin ≥ 0.95) chỉ là thông tin phân loại ưu tiên, không cấp PASS.

## 6. Lưu trữ, quota và ghi DB

- **Tái sử dụng, không làm lại:** dữ liệu đã parse từ XML DILA và trang Person Index hiện có. Không reimport, không ETL, không ghi schema, không sửa raw XML. Lớp agent trích XML là hạ tầng đã có, không phải công việc model mới.
- **Phạm vi còn thiếu (bổ sung):** chỉ có luồng Chạy nháp, Chạy đánh giá, hiển thị kết quả, và backend an toàn để nối các phần này. Không xây lại index hay parser.
- **Không suy ra từ sự hiện diện trong DB:** có dữ liệu trong DB không phải là duyệt B9 và không phải định danh đã xác minh.
- **Số đếm cache bản dịch không phải độ đầy đủ nguồn.** Chỉ số `dila_card_cached` của `/stats` đếm số entity_id DISTINCT trong `translation_cache` có `source_type=dila_card`. Đây là độ phủ cache bản dịch, không phải số ID có XML nguồn đầy đủ. Không gọi ID thiếu cache là thiếu XML.
- **Đo độ đầy đủ nguồn riêng cho từng ID:** đối chiếu `people` và `ttl_v2_source_records` (qua `_t148_get_extra`), ghi rõ nguồn từng trường và các trường thiếu. Đây là việc chưa làm.
- **Bộ nhớ cache tiến trình:** `_t148_load_dila_extra` giữ toàn bộ dữ liệu đã parse trong bộ nhớ tiến trình. Cần đánh giá giới hạn bộ nhớ trước khi chạy hàng loạt. Chưa thiết kế lại ở đây.
- Dùng đúng hợp đồng T531 đã phê chuẩn: `openrouter_draft` (thêm dòng mới, không sửa) và `openrouter_draft_decision` (append-only, B7, chờ DB thật).
- **Không** tạo SSOT mới. Không ghi `translation_cache` hay `translation_glossary`.
- **Quota và ngân sách UNKNOWN:** không chỉ hiển thị. Phải hoặc (a) vô hiệu hóa nút chạy, hoặc (b) cho phép Admin ghi đè có lý do, có chính sách được tài liệu hóa phù hợp T531 mục 13. Không có ghi đè ngầm.
- Ghi DB chỉ xảy ra khi Admin bấm chạy sau khi preflight đạt hoặc có ghi đè được ghi nhận.
- `app.py` khi import hiện ghi vào `lineage.db` (đã xác minh tĩnh). Việc GUI được phục vụ qua `app.py` cần **đường khởi động an toàn đã xác minh** trước. Route chỉ đọc (S0) không làm cho việc import `app.py` trở nên an toàn.

## 7. Điều kiện trước khi chạy thật lần đầu (không phải chỉ là nút duyệt)

Lần chạy nháp và đánh giá thật đầu tiên cần đủ các điều kiện sau. Nút duyệt không phải điều kiện duy nhất.

| Điều kiện | Trạng thái |
|---|---|
| Đường khởi động an toàn cho `app.py` (không ghi DB ngoài ý muốn khi import) | Chưa có. Route chỉ đọc không làm cho import an toàn. |
| Xác minh runtime đang phục vụ (process, cổng, worktree, PID) và tương đương với worktree này | Chưa xác minh. Đọc tĩnh file local không chứng minh là bản đang phục vụ. |
| Độ đầy đủ nguồn theo từng ID (không giả định toàn bộ XML đã được phủ) | Chưa xác minh |
| Cảnh báo đã biết về `has_bio_zh` trong API Person Index (comment tại `app.py` dòng khoảng 23544) | Cần đọc lại trạng thái hiện tại trước khi tin số liệu thống kê |
| Sửa xong GĐ1 T531 và các lỗi GĐ2 (caller: `draft_id`, `hash`, snapshot quy tắc, ghim model) | Đang làm; GĐ2 chưa bắt đầu |
| Adapter provenance trả provider và model thật | Chưa có |
| Schema DB đã đọc và kiểm (H1), lưu trữ có kiểm toán | Chưa kiểm |
| Xác thực cho **cả** endpoint chạy model và endpoint nút duyệt (không chỉ nút duyệt) | Chưa xác minh (H2) |
| Preflight model và quota (mục 3) | Chưa có |
| Kiểm tra UI bằng luồng giả lập (mock) | Chưa có |
| Phê duyệt riêng cho lượt chạy thật | Chưa có |

**Hai loại phê duyệt tách biệt:**
- **Phê duyệt triển khai code** cho S2 trở đi: cho phép viết và kiểm thử trong test cô lập với model giả lập và DB giả lập.
- **Phê duyệt chạy thật**: cho phép gọi model thật và ghi DB thật. Không suy ra từ phê duyệt triển khai.

## 8. Các bước code tối thiểu (chưa giao)

| Bước | Nội dung | File dự kiến | Chấp nhận | Phụ thuộc |
|---|---|---|---|---|
| S0 | Xem trước nguồn (chỉ đọc) cho ID chọn từ Person Index có sẵn; không tạo trang chọn ID mới | Route xem nguồn đăng ký vào server đã xác minh (đã đọc tĩnh: `_t148_get_extra`, `_dila_person_source`) | ID thật hiển thị nguyên văn và truy vết nguồn từng trường; ID không tồn tại báo lỗi; không gọi model; hash nguồn hiển thị; độ đầy đủ của ID được ghi rõ | Đường khởi động an toàn (mục 6); H1; xác minh runtime đang phục vụ |
| S1 | Preflight: trạng thái model, quota, ngân sách | Module preflight thuần + endpoint chỉ đọc | Model thiếu hoặc không kiểm được: BLOCKED; không fallback; quota UNKNOWN: nút chạy bị vô hiệu hóa hoặc có ghi đè có lý do | Catalog truy vấn được; không cần ghi DB |
| S2 | Nút chạy nháp, tiến trình, lỗi (kiểm thử cô lập, mock model và DB) | Endpoint POST hiện có (`api_admin_openrouter_trial`) + UI | Chạy đúng một ID; lỗi hiển thị; một dòng `openrouter_draft` mới trong test | GĐ1 xong; GĐ2 caller; adapter provenance; xác thực endpoint |
| S3 | Nút chạy đánh giá | Endpoint review hiện có + UI | Gắn theo `draft_id` và hash; không ghi đè; snapshot quy tắc đúng | S2; C3, C6 của T531 (GĐ2) |
| S4 | Song ngữ: span, unlocated, issue, coverage | UI + `pair_rows` (chỉ căn chỉnh hiển thị) | Mọi lần xuất hiện được phát hiện có span; unlocated hiện đầu trang; không nói là mọi thuật ngữ đều được phát hiện; không hiển thị `full` | GĐ1 xong |
| S5 | Lịch sử artifact | Danh sách theo ID | Không sửa bản cũ; trạng thái thu hồi hiển thị ở hiện tại | S2 |
| S6 | Nút duyệt (tùy chọn cho demo kỹ thuật đầu tiên) | Endpoint quyết định B7/B9 + UI | Chỉ bật khi có DB và xác thực danh tính; không bật trong demo đầu nếu chưa đủ | H1, H2 |

Mỗi bước có kiểm thử thuần (không DB, không mạng). Kiểm tra UI bằng luồng giả lập trước; luồng thật chỉ khi có phê duyệt chạy thật. Quy định dự án yêu cầu click thật, ảnh chụp và log mạng khi báo hoàn thành UI.

## 9. Ngoài phạm vi MVP

- Chín agent, batch nhiều ID, LangGraph, thay dashboard bằng FastAPI.
- Xuất bản công khai và người duyệt xuất bản (không thuộc MVP này).
- Bản dịch Codex cuối.
- PASS tự động, tự chấm bằng điểm tin cậy.
- Phiên âm Sanskrit suy đoán từ Hán. Chỉ chuẩn hóa nguồn đã chứng thực.
- Mục tiêu tự động hóa 90% (chưa kiểm chứng; không phải cam kết).

## 10. Quyết định Admin còn lại

1. Chấp nhận tách smoke kỹ thuật và pilot chất lượng (mục 5) như phạm vi làm rõ.
2. Phê duyệt triển khai code S2 trở đi trong test cô lập (khác với phê duyệt chạy thật).
3. Chính sách quota UNKNOWN: vô hiệu hóa nút chạy, hay cho phép ghi đè có lý do (mục 6).
4. Phê duyệt lượt chạy thật đầu tiên (một ID), chỉ sau khi đủ điều kiện mục 7.

## 11. Bằng chứng và điều chưa biết

- Đã xác minh (đọc tĩnh): `app.py` ghi DB khi import (năm hàm `ensure_*`); cổng 5000 và 5001 theo AGENTS.md; hợp đồng `openrouter_draft` và `openrouter_draft_decision` trong T531.
- Chưa xác minh: process và cổng đang phục vụ hiện tại; quota; catalog model hôm nay; schema DB thật; dịch vụ xác thực 5001 có trả role hay không; adapter có trả provider và model thật hay không.
- Số liệu catalog và LangGraph do Codex báo, chưa được tái kiểm trong tài liệu này.

## 12. Điều chỉnh theo Admin: tái sử dụng nền tảng có sẵn (không làm từ đầu)

Admin xác nhận đã import XML DILA vào DB và đã làm bộ lexicon. Đây là **tuyên bố hoàn thành của Admin, chưa được kiểm lại theo từng ID** trong tài liệu này. Lộ trình ZQ được tái khung: không phải xây mới. Không có Agent XML parser mới, không có Agent lexicon mới, không ETL, không reimport, không cơ sở lexicon mới.

### 12.1. Ma trận tái sử dụng

| Thành phần có sẵn | Đường dẫn / định nghĩa | Giao diện tái sử dụng | Đã xác minh | Chưa xác minh |
|---|---|---|---|---|
| Nạp XML DILA vào kho nguồn | `src_python/ttl_db_sources.py` (DDL `ttl_v2_source_records`, hàm `import_sources`) | Đọc bảng `ttl_v2_source_records` (kind `DILA_XML`) | DDL và hàm chèn nguồn mới: đọc tĩnh | Bảng có trong DB đang phục vụ; độ đầy đủ từng ID |
| Parse XML thành dữ liệu tra cứu theo ID | `app.py` `_t148_load_dila_extra` (dòng khoảng 6230) và `_t148_get_extra(pid)` (dòng khoảng 6459) | `_t148_get_extra(pid)` trả dict nguồn mở rộng | Đọc tĩnh: nạp một lần vào cache tiến trình | Cache có đủ ID; mức dùng bộ nhớ (cần đánh giá trước khi chạy hàng loạt) |
| Ghép nguồn cho một ID | `app.py` `_dila_person_source` (dòng khoảng 23801), `_t148_dila_source_fields` | Trả (source_data, hash, văn bản nguồn, khóa tên) | Đọc tĩnh: ghép `people` (tên, bio) với phần XML | Khớp với thẻ DILA đầy đủ; truy vết nguồn từng trường |
| Tiểu sử ngắn từ XML | `scripts/import_person_bio.py` (ghi `people.bio` từ `note type='concise'`) | Cột `people.bio` | Đọc header script | Đã chạy trên DB này |
| Authority người (T253) | `scripts/person_import_etl.py` (vào `vn_person_authority`) | Bảng `vn_person_authority` | Đọc header script | Đã chạy; số dòng |
| Chỉ mục Person (UI và API) | `admin/dila_person_index.html`; `app.py` `/daoanh/api/dila/persons` (10445), `/adjacent` (10647), `/stats` (10663) | Điểm vào chọn ID | Đọc tĩnh; Codex đọc HTML và `/stats` trực tiếp | Ánh xạ runtime đang phục vụ với worktree này |
| Lexicon (thuật ngữ Hán-Việt, định nghĩa, nguồn) | Bảng `lexicon`; hàm `_load_lexicon_mem` (465), `_lexicon_han_lookup` (483); các truy vấn ở dòng 283, 1816, 3417, 5185, 17118, 22082 | Tra theo term, definition (LIKE), key_norm | Đọc tĩnh: nhiều truy vấn trong app | **Schema không thống nhất** (xem 12.2) |
| Luật bản dịch active | Bảng `translation_rules` (status `active`), `t167_gateway.rules_block` | Khối quy tắc cho prompt | Đọc tĩnh trong `_or_trial_person` | Dữ liệu hiện tại |
| Glossary đã khóa | Bảng `translation_glossary` (`is_locked`) | `find_glossary_hits` | Đọc tĩnh | Không phải bằng chứng duyệt B9 (đã chốt trong T531) |
| Luồng nháp T531 | `app.py` `_or_trial_person` (24492), `_or_review_person` (24582), `_or_draft_queue` (24630) | Bảng `openrouter_draft` | Đọc tĩnh | GĐ1, GĐ2 chưa xong |
| Luồng dịch DILA hiện có | `app.py` `api_person_dila_translate` (24049), `api_person_dila_full` (26082) | Giữ nguyên, không sửa | Đọc tĩnh | Hành vi runtime |

### 12.2. Điểm chưa được xác minh (không được coi là đã có)

- **Schema lexicon không thống nhất giữa các nguồn mã.** `src_python/db/create_schema.py` (dòng khoảng 150) định nghĩa `term, definition, priority, source, language`. `src_python/etl/comprehensive_schema.py` (dòng khoảng 231) định nghĩa `term, normalized, definition, source, priority (1–3), entity_type, lang`. Mã `app.py` truy vấn cột `key_norm` và `definition LIKE`, và `scripts/probe_t208*.py` nhắc `key_norm`. Schema thật trong DB phải được đọc **chỉ đọc** (H1) trước khi ánh xạ. Không được suy ra từ mã.
- **Ghi chú cũ trong repo:** `docs/ADMIN_PERSON_BIO_EMPTY_FIX_REPORT.md` ghi bảng `ttl_v2_source_records` không tồn tại trong DB local vào thời điểm báo cáo, và `_t148_get_extra` trả rỗng cho mọi ID. Thời điểm báo cáo chưa rõ. Lời Admin xác nhận đã import phải được kiểm lại qua bằng chứng hiện hành trước khi dựa vào.
- **Độ đầy đủ theo ID:** chưa đo. Số đếm cache bản dịch không phải độ đầy đủ nguồn (đã ghi ở mục 6).
- **Bằng chứng từ lexicon không phải duyệt B9.** Mục nhập lexicon có nguồn, nhưng không được gắn đã duyệt hàng loạt. Không bịa danh tính nguồn.

### 12.3. Thiếu tối thiểu cần thêm (chỉ tích hợp, không xây mới)

1. Hợp đồng nguồn: một hàm chỉ đọc nhận ID và trả trường nguồn, nguồn từng trường, và các trường thiếu. Dựa trên `_t148_get_extra` và `_dila_person_source`.
2. Giao diện lexicon chỉ đọc: nhận thuật ngữ Hán, trả các mục khớp kèm nguồn, không gắn trạng thái duyệt B9.
3. Kiểm schema lexicon và bảng nguồn bằng đọc chỉ đọc (H1), và xác minh runtime đang phục vụ.
4. Sửa GĐ2 của T531 (draft_id, hash, snapshot, ghim model), adapter provenance, preflight model và quota.
5. Giao diện GUI bổ sung: chọn ID từ Person Index, xem nguồn, chạy nháp và đánh giá, song ngữ có đánh dấu.

### 12.4. Việc bị loại khỏi kế hoạch (dư thừa)

- Agent XML parser mới (đã có parser).
- Agent lexicon hoặc từ điển động mới (đã có lexicon).
- ETL, reimport, cơ sở lexicon mới, lưu trữ JSON-LD mới cho nguồn.
- Batch chín agent trước khi có ID đầu tiên.

### 12.5. Mốc còn lại (theo thứ tự)

1. Hoàn tất GĐ1 T531 (`or_draft_rules.py`, `tests/test_or_draft_rules.py`). Coder đang dừng ở trạng thái đã báo một phần; việc gửi chỉ dẫn lại bị từ chối.
2. Tích hợp an toàn và hợp đồng nguồn/provenance (mục 12.3, 1–2) sau khi xác minh schema và runtime.
3. Preflight model và quota.
4. Hiển thị nguồn và nháp (GUI bổ sung).
5. Chạy kỹ thuật cho một ID đầu tiên, theo quyền thực thi đã có. Không suy ra quyền chạy từ tài liệu này.

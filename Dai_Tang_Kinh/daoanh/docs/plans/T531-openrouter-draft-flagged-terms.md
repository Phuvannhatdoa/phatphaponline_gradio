# T531 — OpenRouter dịch nháp + đánh dấu thuật ngữ chưa xác minh

Task: `tasks/T531-openrouter-draft-flagged-terms.md`.

**Trạng thái đặc tả: BẢN v5 (2026-11-28; v4 bị thay thế bởi bản ghi v5; v3 gốc 2026-11-27 giữ nguyên các mục khác). THIẾT KẾ ĐÃ ĐƯỢC ADMIN PHÊ CHUẨN; CHƯA TRIỂN KHAI.**
Admin đã phê chuẩn đề xuất ban đầu (mục tiêu, Codex chỉ sau khi không còn highlight, UI dịch tuần tự và song ngữ). Bản v3 thay thế mọi mục trước nếu mâu thuẫn. Không có mục nào trong file này là bằng chứng code đạt.

### Bản ghi phê chuẩn thiết kế (2026-11-27)
- **Nguồn:** Admin trả lời "phe chuan de xuat nay" sau khi được giải thích gói thiết kế. Codex coordinator chuyển lời qua Orca, tin `msg_29bdf85bdfe2`, kèm yêu cầu "chuyen cho claude tich hop report di va de xuat buoc code". Claude ghi nhận lời chuyển này; Claude không trực tiếp thấy Admin gõ.
- **Phạm vi được phê chuẩn:**
  1. **B8 phương án 1:** thuật ngữ chỉ hết highlight khi có bản ghi duyệt của Admin, kèm chứng cứ, phạm vi và thời điểm. Từ điển, `is_locked` và nguồn gốc LLM chỉ là chứng cứ hỗ trợ.
  2. **B7:** lịch sử quyết định bản nháp chỉ thêm dòng (append-only), gắn `draft_id` và hash nháp.
  3. **B9 (về nguyên tắc):** cơ chế duyệt thuật ngữ **riêng**, tách khỏi duyệt bản nháp. Schema cụ thể còn chờ đọc schema DB thật (H1).
  4. **Phạm vi pilot:** bước kiểm giới hạn chạy xong thì `partial`; bước kiểm lỗi hoặc không chạy thì `unverified`. **Không** dùng `full`.
- **Ngoài phạm vi phê chuẩn:** chạy pilot, ghi DB, migrate, gọi model, triển khai code. Mỗi việc này cần phê duyệt riêng.

### Bản ghi v5 (2026-11-28): chính sách runtime OpenRouter Free-only (thay thế bản v4)
- **Nguồn:** Admin chỉ đạo qua Orca (tin dispatch "T531: chính sách OpenRouter Free-only cho runtime"). Chỉ cập nhật tài liệu; không đổi code, cấu hình runtime, DB, test, lệnh gọi model hay phiên OpenCode.
- **Bản v4 bị thay thế.** Đề xuất `gpt-5.4-mini-2026-03-17` và mức suy luận `medium`/`high` không còn hiệu lực. **T531 không dùng OpenAI API.** Mọi lệnh gọi model trong ứng dụng đi qua OpenRouter, chỉ dùng model miễn phí đã ghim.
- **Codex và Claude Code** là công cụ trả phí, mỗi bên 20 đơn vị đặt lại sau 5 giờ (theo người dùng cung cấp, chưa xác minh). Chúng dùng cho QA mã và đặc tả, **không** dùng cho suy luận runtime của ứng dụng.
- **Model kiểm nghĩa (QA nghĩa, thay Ling):** `nvidia/nemotron-3.5-lightning:free`, qua OpenRouter, ghim ID đầy đủ, không fallback. Vai trò: chỉ nêu lỗi có bằng chứng neo vào đoạn nguồn. **Không** xác minh thuật ngữ, **không** gỡ highlight, **không** cấp PASS.
- **Model nháp:** giữ `baidu/ernie-5.5-flash-preview:free` (ghim ID, không fallback). Không có quyết định Admin khác về model nháp trong spec.
- **Cấm `openrouter/free` trong đường pilot và production.** Lý do: nó chọn ngẫu nhiên giữa các model miễn phí thay đổi, nên không có provenance cố định. Chỉ cho phép dùng như công cụ thăm dò thủ công, gắn nhãn rõ "thăm dò", và đầu ra không bao giờ mang provenance của T531.
- **Preflight chỉ đọc, bắt buộc trước mỗi lượt chạy thật:** kiểm model có trong catalog OpenRouter và còn miễn phí; kiểm hạn mức của tài khoản OpenRouter. Model vắng mặt, hoặc không kiểm được, thì trạng thái là **BLOCKED**. **Không tự động thay model.**
- **Hạn mức OpenRouter tách biệt** với đơn vị Codex và Claude Code. Không ghi con số hạn mức OpenRouter là sự thật nếu chưa có bằng chứng từ tài khoản.
- **Mức suy luận:** không được quy định trong spec v5. Nếu adapter gửi tham số này, giá trị gửi đi phải ghi trong provenance.
- **Ràng buộc không đổi:** model kiểm nghĩa chỉ nêu lỗi có bằng chứng neo vào đoạn nguồn. Chất lượng vẫn phải đánh giá bằng gold set độc lập và người duyệt có thẩm quyền.
- **Chênh lệch spec–code còn lại:** `REVIEW_MODELS` vẫn ghim Ling; endpoint vẫn nhận tên model từ request (xem checklist mục 3 và C4). Chưa sửa.

### Bản ghi v6 (2026-11-28): pool OpenRouter Free và cổng quota trước pilot
- **Nguồn:** Admin chỉ đạo qua Orca (tin dispatch "T531: pool OpenRouter Free và cổng quota 1000 trước pilot"). Chỉ cập nhật tài liệu. Không gọi API tài khoản, không gọi model, không lộ khóa; không đổi phạm vi GĐ1 đang chạy.
- **Pool là registry ứng viên đã duyệt, không phải định tuyến hay fallback tự động.** Mỗi lượt được lưu chỉ ghim đúng một model ID yêu cầu.
- **Ứng viên ban đầu:**
  - Nháp: `baidu/ernie-5.5-flash-preview:free`.
  - Kiểm nghĩa chính: `nvidia/nemotron-3.5-lightning:free`.
  - Leo thang / nghiên cứu: `nvidia/nemotron-3-ultra:free`, chỉ được dùng sau khi một benchmark có kiểm soát duyệt prompt và vai trò của nó.
- **`openrouter/free` bị cấm trong pilot và production.**
- **Cổng quota trước pilot (bắt buộc, chỉ đọc):** một yêu cầu metadata khóa API có xác thực, chỉ đọc. Chỉ ghi các trường an toàn: `free_model_daily_requests.limit`, `used`, `remaining`, và thời điểm reset/chính sách UTC nếu API trả về. **Không bao giờ ghi hay hiển thị khóa API.**
  - Con số 1000 request/ngày là **chưa xác minh** cho đến khi `limit` trả về đúng 1000.
  - Thiếu, lỗi, hoặc không rõ kết quả: **BLOCKED**.
  - Ngân sách pilot cấu hình phải ≤ `remaining` đã xác minh, trừ phần dự trữ cho retry. **Không hard-code 1000.** Nếu trả về 50 hoặc số khác, phải hiển thị đúng số đó.
- **Khả dụng của model miễn phí** phải được kiểm tra cho từng model ghim tại thời điểm mỗi lượt chạy. **Không thay model khác một cách im lặng.**
- **Ranh giới bằng chứng cho ERNIE:** khả năng tiếng Trung khiến ERNIE là ứng viên nháp hợp lý. Tuy nhiên hiện chưa có bằng chứng nào xác lập độ chính xác với Hán văn cổ điển và Phật học. Mọi tuyên bố về chất lượng dịch phải dựa trên một bộ gold set nhỏ do chuyên gia duyệt.
- **Chỉ dẫn GĐ2 được bổ sung (bản nháp, chưa gửi):** xem mục 19, GĐ2, phần "Bổ sung v6".

### Bản ghi v7 (2026-11-28): hai chế độ runtime pilot_free và production_paid
- **Nguồn:** Admin chỉ đạo qua Orca (tin dispatch "T531: ghi hai chế độ pilot_free và production_paid"). Chỉ cập nhật tài liệu. Không đổi code, DB, test, cấu hình runtime, quota, lệnh gọi OpenRouter hay tác vụ OpenCode.

**Chế độ `pilot_free`** (mặc định cho đến khi có phê duyệt khác):
- Kiểm: hợp đồng nguồn, giao diện, provenance, các model OpenRouter Free đã ghim, xử lý lỗi và trạng thái BLOCKED, và một bộ gold set nhỏ.
- **Không** phát sinh chi phí model trả phí. **Không** chạy batch.
- **Không** được coi kết quả smoke là bằng chứng chất lượng dịch thương mại.

**Chế độ `production_paid`** (chỉ là kế hoạch; cần phê duyệt riêng, sau này):
- Dịch lại thương mại bằng khóa API trả phí và một model đã chọn sau benchmark.
- Tạo **artifact và lượt chạy mới, bất biến**. **Không bao giờ ghi đè** artifact của pilot.
- Mọi lượt ghi: provider, model và phiên bản, hash prompt, quy tắc, glossary và nguồn, usage và chi phí nếu có, và liên kết phê duyệt.

**Bản ghi v8 (đính chính v7, theo chỉ đạo Admin "T531: đính chính Codex là dịch chính vòng 2/3"):** bản v7 mô tả Codex chỉ là QA ngoại tuyến là **quá rộng** và được thay bằng ba cấu phần tách biệt dưới đây. Thiết kế đã duyệt giữ Codex là bước dịch/tinh chỉnh chính ở **vòng 2/3**, sau nháp vòng 1 của OpenRouter và sau khi Admin quyết định thuật ngữ.

1. **`pilot_free` (tự động ở runtime):** chỉ OpenRouter Free. Nháp vòng 1 bằng ERNIE đã ghim; kiểm nghĩa bằng Nemotron đã ghim. **Không được** gọi Codex tự động từ GUI hoặc backend.
2. **Codex vòng 2/3 (bước do người vận hành kích hoạt, theo từng ID):**
   - Chỉ chạy **sau khi** các quyết định thuật ngữ liên quan đã có.
   - **Không** là endpoint GUI tự động và **không** là batch worker trong pilot này.
   - Tạo một **bản nháp/phiên bản mới, bất biến**, lưu hash nguồn, nháp, quy tắc và glossary, cùng tham chiếu người vận hành, phiên và lượt chạy.
   - Kết quả ở trạng thái **chờ Admin duyệt**. Codex **không** tự PASS, **không** xóa highlight B9, và **không** thay quy trình duyệt đã được phê duyệt.
   - Dùng hạn mức đăng ký của Codex, không phải OpenRouter, không phải khóa API.
3. **`production_paid` (profile riêng, sau này):** luồng dịch lại trả phí bằng khóa API và batch, được phê duyệt riêng. **Không** được nhầm với luồng Codex đăng ký ở mục 2.

**Vai trò Claude Code và Codex trong `pilot_free` (QA ngoại tuyến, không thay thế mục 2):**
- Là tác nhân kỹ thuật và QA ngoại tuyến, dùng hạn mức đăng ký của chính họ. **Không** phải endpoint dịch lúc chạy và **không** phải nguồn xác minh thuật ngữ hay PASS.
- **Được phép:** rà soát độc lập mã và diff, bằng chứng; rà soát đối nghịch ca kiểm thử và prompt; so sánh một tập mẫu nhỏ với rubric hoặc gold set do chuyên gia duyệt; phân loại cờ và soạn câu hỏi có bằng chứng gửi Admin.
- **Không được:** xóa highlight, duyệt B7/B9, hay tự chọn model runtime.
- **Không được** gọi hai bên này từ GUI hoặc backend, và **không** lưu lời của họ như bản nháp chính thức nếu chưa có hợp đồng provenance riêng.
- **Khoảng cách hiện tại:** chưa có hợp đồng thao tác an toàn, giao diện hay provenance cho bước Codex vòng 2/3 (mục 2). Không mã hóa, không gọi Codex, không thay đổi tác vụ OpenCode hay cấu hình model lúc này.

## 1. Mục tiêu
- OpenRouter tạo **bản nháp** để Admin đọc và xác minh. Nháp không phải bản dịch chính thức và không tự quyết tên riêng.
- Mọi thuật ngữ chưa xác minh phải **hiển thị rõ** trong nháp (`[?…]`). Không che, không tự sinh phiên âm làm như đã đúng.
- Không đặt mục tiêu "giảm số highlight". Số highlight là thông tin để Admin biết cần xác minh bao nhiêu, không phải chỉ số để tối ưu.
- Lượt sau dùng được thuật ngữ có **bản ghi duyệt B9 còn hiệu lực** (§15b), nhưng phải tạo bản nháp mới (xem §8). Ghi glossary hay `is_locked=1` không đủ để coi là đã xác minh.

## 2. Vai trò
| Bên | Làm | Không làm |
|---|---|---|
| ERNIE (`baidu/ernie-5.5-flash-preview:free`, ghim ID) | Dịch nháp từ nguyên văn Hán, kèm danh sách thuật ngữ model nhận thấy | Quyết định thuật ngữ; ghi glossary; Pass |
| QA kiểm nghĩa `nvidia/nemotron-3.5-lightning:free` qua OpenRouter (ghim ID, không fallback, không `openrouter/free`) | Đối chiếu nguyên văn với nháp, nêu lỗi có neo vào đoạn nguồn kèm đoạn trích | Xác minh thuật ngữ; gỡ highlight; cấp PASS; dịch lại; là căn cứ duy nhất |
| Code (không dùng model) | Kiểm nguồn, đóng băng glossary và quy tắc, tra thuật ngữ đã xác minh, quét thuật ngữ độc lập (§7), neo lỗi (§6), ghi `openrouter_draft` | Dùng `codex_*` hay bản do LLM sinh làm căn cứ |
| Admin | Xác minh từng thuật ngữ highlight bằng cách tạo bản ghi duyệt B9 (§15b); quyết định trên bản nháp (§5, B7) | — |

Gemma không dùng. Nemotron (`nvidia/nemotron-3.5-lightning:free`) là người kiểm nghĩa theo bản v5, do Admin quyết định; quyết định này thay thế nguyên tắc cũ loại Nemotron khỏi pilot. `openrouter/free` bị cấm trong đường pilot và production (xem bản ghi v5 ở đầu file). Ling không còn là người kiểm nghĩa từ bản v4.

## 3. Chính sách phiên âm và thuật ngữ
- **Đã xác minh** cần bằng chứng duyệt cho đúng thực thể (Hán, loại thực thể, ngữ cảnh). Khớp theo **Hán chính xác**, không khớp lỏng.
- **Trong phần đã kiểm, chưa tìm thấy cơ chế chứng minh duyệt glossary** (xem B5). `translation_glossary` trong script seed không có cột người duyệt, thời điểm duyệt hay phạm vi duyệt. `is_locked` có `DEFAULT 1`, và script seed `scripts/seed_style_constitution.py` ghi cứng `is_locked=1` cho danh sách thuật ngữ lấy từ từ điển (`source_label='tu_dien_danh_tac'`). Đây là cờ khóa, không phải bằng chứng Admin duyệt. Schema trong script có thể không khớp DB hiện tại; cần đọc schema thật.
- Vì vậy dòng glossary hiện có được coi là **chưa chứng minh đã duyệt**, không tự nâng cấp. Hệ quả: mọi thuật ngữ được phát hiện mà chưa có bằng chứng duyệt hợp lệ phải được highlight, kể cả dòng seed. Khả năng bỏ sót thuật ngữ vẫn còn. Lần dịch 2 không giảm highlight chừng nào chưa bổ sung và dùng cơ chế duyệt thuật ngữ.
- **B8: Admin đã phê chuẩn phương án 1 (2026-11-27, xem bản ghi phê chuẩn ở đầu file).** Thuật ngữ chỉ hết highlight khi có bản ghi duyệt của Admin, kèm chứng cứ, phạm vi (đúng thực thể, ngữ cảnh) và thời điểm. Dữ liệu từ điển là chứng cứ hỗ trợ, không tự thành đã duyệt. Phương án 2 không được chọn. Schema hiện chưa có cơ chế ghi nhận duyệt thuật ngữ (B5). Cơ chế này là B9 (§15b); schema cụ thể chờ H1.
- **Duyệt thuật ngữ (B9) khác duyệt bản nháp (B7).** Duyệt một bản nháp không làm thuật ngữ trong đó thành đã duyệt. Duyệt một thuật ngữ cũng không duyệt bản nháp nào.
- Dòng `codex_*`, dòng do LLM sinh, hoặc dòng không khóa **không** được tính là đã xác minh, trừ khi Admin đã duyệt. Ứng viên do model đề xuất mà Admin xác minh **có thể dùng** nếu có chứng cứ và quyết định duyệt gắn đúng phạm vi. Nguồn gốc LLM vẫn được giữ trong lịch sử.
- Thuật ngữ có đúng một âm đã xác minh: đưa âm đó vào nháp, không highlight.
- Thuật ngữ có nhiều âm đã xác minh cho cùng Hán: **không tự chọn**, highlight để Admin quyết. Prompt không được yêu cầu model chọn một âm trong số đó (QA C2).
- **Cụm chồng lấn (QA C5):** khi một thuật ngữ ngắn đã duyệt nằm trong một cụm dài hơn **có sẵn làm ứng viên** (do model liệt kê, có trong lexicon, hoặc là fixture khai báo), thì không tự coi thuật ngữ ngắn là đã xác minh tại vị trí đó và không tự loại cụm nào. Cả hai cụm được giữ làm chứng cứ và xếp vào nhóm nhiều nghĩa (ambiguous). Ứng viên do model đề xuất **không** phải phát hiện độc lập với model: nó chỉ cho phép xử lý chồng lấn, không chứng minh danh tính hay độ đầy đủ. Cụm dài không có ứng viên nào thì không phát hiện được; đây là giới hạn đã khai báo của `partial` (§7).
- Thuật ngữ chưa có âm đã xác minh: model đề xuất phiên âm, nhưng phiên âm đó **luôn được highlight** `[?phiên âm]`. Phiên âm của model không phải căn cứ.
- **Cách đánh dấu (QA C1, G3):** phía Hán đánh dấu **mọi** lần xuất hiện bằng khớp Hán chính xác. Phía Việt chỉ đánh dấu chỗ định vị được, không tuyên bố là đầy đủ, và không thay mù mọi chuỗi Việt giống nhau. Thuật ngữ cần highlight mà không định vị được trong nháp Việt thì đếm vào `unlocated_flags`, hiển thị đầu trang và làm nháp không sạch.
- Code có thể gắn thêm chứng cứ cho phiên âm đề xuất (Hán khớp `alt_names` DILA; âm Việt có ≥2 nguồn độc lập trong `lexicon` theo `confirm_vi_form`). Chứng cứ này giúp Admin xác minh nhanh, **không** bỏ highlight.
- **Luật tên người** (`alt_names` DILA, `_t530_dila_altname_4char` / `pick_alt_form`) áp theo **từng thực thể** được nhắc trong nguyên văn, không theo ID. Một tiểu sử Person có thể chứa địa danh và tên kinh; chỉ thực thể được xác định là người mới dùng luật này.
- Glossary phải khớp đúng loại thực thể (người, địa danh, kinh, thuật ngữ) và ngữ cảnh. Một âm duy nhất không đủ để bảo đảm đúng thực thể.

## 4. Nguồn và ký tự
Phân loại ký tự nguồn (thay cho quy tắc cũ "chặn mọi CJK Ext"):
- Ký tự Unicode Hán hợp lệ, kể cả CJK Extension A–G: **không chặn, không tự coi là lỗi**. Đi qua quét thuật ngữ như mọi Hán khác.
- Gaiji `[X/Y]` chưa giải mã: **chặn** (trạng thái `blocked`, không gọi model).
- PUA U+E000–F8FF thiếu bảng ánh xạ: **chặn**.
- Mã không gán được hoặc lỗi giải mã: **chặn**, ghi lý do "nguồn không đọc được".

Chặn nghĩa là không gọi model và không tạo nháp.

## 5. Trạng thái: tách xử lý và quyết định
Hai trục độc lập:

**A. Trạng thái xử lý** (của một lượt chạy):
- `blocked`: nguồn bị chặn theo §4. Không gọi model.
- `error`: lỗi kỹ thuật (lỗi provider, nháp không parse được, QA kiểm nghĩa không trả kết quả hợp lệ). Không có nháp hợp lệ để Admin duyệt.
- `awaiting_admin`: đã có nháp hợp lệ và các bước kiểm (§6–§8) đã chạy xong. Đây là đích duy nhất của lượt chạy thành công, kể cả khi còn lỗi hay thuật ngữ highlight.

**B. Quyết định Admin** (gắn với một bản nháp, `draft_id` + hash nội dung nháp):
- `pending_review`: mặc định khi `awaiting_admin` được tạo.
- `approved_draft` hoặc `rejected_draft`: chỉ do Admin tạo, kèm lý do. Chỉ áp dụng cho đúng `draft_id` và hash đó.
- **Nơi lưu quyết định (B7, Admin đã phê chuẩn 2026-11-27):** lịch sử quyết định chỉ thêm dòng (append-only), gắn `draft_id` và `draft_hash`. Tên đề xuất là `openrouter_draft_decision`, gồm `decision_id`, `draft_id`, `draft_hash`, `decision`, `reason`, `decided_by`, `decided_at`. DDL cụ thể chốt sau H1. Nội dung `openrouter_draft` **bất biến**. Trạng thái hiện tại của một bản nháp = sự kiện mới nhất theo `draft_id`.
- **`decided_by` do server cấp (QA G1):** lấy từ phiên đăng nhập đã xác thực phía server. Không nhận từ client. Chưa xác minh dịch vụ đăng nhập (`127.0.0.1:5001`) có trả danh tính và role hay không (H2). Hiện `verify_session` chỉ trả đúng/sai. Chưa có H2 thì không triển khai endpoint ghi quyết định.

Quy tắc:
- Chỉ bản ở `awaiting_admin` mới nhận quyết định.
- `blocked` và `error` **không** vào `awaiting_admin` và không nhận quyết định duyệt.
- Mọi thay đổi nội dung nháp tạo `draft_id` mới, không sửa bản cũ.
- Không có nhãn "Pass" trong T531. Pass thuộc luồng chính thức phía sau.

## 6. Neo lỗi
Mỗi lỗi do QA kiểm nghĩa nêu gồm:
- `source_quote`: đoạn Hán trích từ nguyên văn (bắt buộc).
- `source_segment_id` và `occurrence`: ID đoạn nguồn và chỉ số lần xuất hiện của `source_quote` trong đoạn đó (hoặc offset ký tự). Bắt buộc vì một trích dẫn có thể lặp.
- `draft_quote`: đoạn Việt trong nháp, tùy chọn. Lỗi bỏ sót có thể không có `draft_quote`.
- `anchor_status`: `verified` nếu `source_quote` khớp đúng vị trí đã chỉ trong nguồn; `unverified` nếu không khớp.

Quy tắc:
- Trích dẫn không khớp nguồn **không bị loại âm thầm**. Giữ dưới dạng nhận xét với `anchor_status=unverified`, Admin thấy đầy đủ.
- Lỗi bỏ sót không có `draft_quote` vẫn được giữ.
- Bất kỳ lỗi nào, kể cả `unverified`, đều làm bản nháp không được coi là sạch.

**Đoạn nguồn và độ phủ review (QA G2, K7):**
- Code tách nguồn thành đoạn có ID ổn định **trước** bước dịch, và gửi kèm ID cho cả ERNIE lẫn QA kiểm nghĩa.
- QA kiểm nghĩa trả kết quả cho từng đoạn. Thiếu đoạn nào thì ghi `reported_review_coverage=partial` và hiển thị đoạn thiếu.
- Đây chỉ là bằng chứng cấu trúc (QA kiểm nghĩa có báo về đoạn đó), không chứng minh QA đã kiểm thật về nghĩa. Chất lượng phải đánh giá bằng gold set độc lập.
- `source_quote` xuất hiện đúng 1 lần trong đoạn thì code tự suy ra `occurrence`. Xuất hiện nhiều lần mà thiếu hoặc sai `occurrence` thì gán `anchor_status=unverified`.

## 7. Mức kiểm thuật ngữ: `term_coverage`
**Phạm vi pilot (Admin phê chuẩn 2026-11-27): chỉ dùng hai giá trị `partial` và `unverified`. Không gán `full`.**

- **`partial`**: bước tra cứu giới hạn đã chạy xong (glossary và bản ghi duyệt B9, lexicon, `alt_names`, danh sách thuật ngữ model trả về). Đây là mặc định cho lượt chạy thành công, dù đã kiểm bao nhiêu mục đã biết.
- **`unverified`**: bước tra hoặc quét bị lỗi, hoặc không chạy.
- Phần dư hoặc unknown (Hán không thuộc span đã duyệt hay đã flag) có thể được **hiển thị** để Admin xem. Đây không phải bằng chứng nhận diện thuật ngữ: một tên lạ có thể chỉ gồm toàn chữ thường gặp (QA K6).
- `full` **không được định nghĩa** cho T531. Nếu giai đoạn sau cần, phải định nghĩa và duyệt riêng.

## 8. Quy trình lượt chạy
1. Kiểm nguồn (§4). Nếu bị chặn → `blocked`, dừng. Lượt bị chặn vẫn có bản ghi kiểm toán (QA C7/G4; dạng lưu là phương án thiết kế).
2. Đóng băng cho lượt chạy, kèm hash:
   - danh sách ID và phiên bản các bản ghi duyệt B9 còn hiệu lực (đây là căn cứ "đã xác minh");
   - snapshot glossary (chỉ là chứng cứ hỗ trợ, không phải căn cứ);
   - **snapshot nội dung** quy tắc `active`, không chỉ hash (QA C6).
3. ERNIE dịch nháp, trả JSON; parse, kiểm tra thuật ngữ theo §3.
4. QA kiểm nghĩa (`nvidia/nemotron-3.5-lightning:free` qua OpenRouter, ghim ID), đối chiếu nguyên văn độc lập, trả lỗi có neo (§6). **Review dùng snapshot quy tắc bất biến của đúng bản nháp được tham chiếu (QA C6).** Quy tắc hiện hành thay đổi thì tự nó không phải lỗi. Thiếu snapshot hoặc snapshot sai hash thì ghi `error`. Không dựng lại snapshot thiếu từ quy tắc hiện hành rồi coi là lịch sử: phải xác minh nguồn và hash lúc tạo nháp, hoặc tạo lượt mới. Chấm theo quy tắc mới là một lượt đánh giá riêng, có ID riêng, không ghi đè lượt cũ. Bản ghi review mang `draft_id` và `draft_hash`, và chỉ được ghép với nháp khớp cả hai (QA C3).
5. Code tra thuật ngữ giới hạn (§7), ghi `term_coverage` (`partial` hoặc `unverified`).
6. Tổng hợp: lỗi có neo, thuật ngữ highlight, `unlocated_flags`, `term_coverage`, `reported_review_coverage`, điểm chưa rõ, provenance (§10).
7. Trạng thái `awaiting_admin` với `decision=pending_review`, hoặc `error`/`blocked` nếu không hoàn tất.

**Vòng hai:** sau khi Admin tạo bản ghi duyệt B9, chạy lại từ bước 1 để tạo **bản nháp mới** (`round=2`, `draft_id` mới, hash tập bản duyệt mới). Bản cũ được giữ nguyên. Bản mới bắt đầu ở `decision=pending_review`, **không kế thừa** quyết định duyệt của vòng trước. Không tự Pass. Đồng thuận giữa model và danh sách lỗi rỗng **không** là bằng chứng chất lượng.

## 9. Ranh giới với Codex
- Codex nằm ngoài T531. T531 không gọi Codex và không có nút Dịch Codex.
- Cờ `codex_recommended` không còn là phần của hợp đồng đầu ra T531. Nếu còn trong code, nó chỉ là thông tin tạm, không được dùng làm kết luận đạt.
- **Cổng Codex không thuộc điều kiện hoàn thành T531.** Đây là giai đoạn sau (mục 17). Thiếu cổng này không làm T531 chưa đạt.
- **Đính chính v8:** Codex là bước dịch/tinh chỉnh chính ở vòng 2/3 (mục 17), do người vận hành kích hoạt theo từng ID, không là endpoint tự động trong `pilot_free`. Câu "Codex nằm ngoài T531" ở trên chỉ có nghĩa là Codex không nằm trong điều kiện hoàn thành GĐ1/pilot tự động.
- Điều kiện cổng của giai đoạn sau sẽ do giai đoạn đó định nghĩa và duyệt riêng. T531 không xuất `full` (§7). Mọi nhắc đến `full` hay giai đoạn sau trong tài liệu cũ **không** có nghĩa Codex là điều kiện hoàn thành T531.
- Review model chỉ được chọn trong `REVIEW_MODELS` đã ghim. Endpoint không nhận model tùy ý từ request (QA C4).

## 10. Provenance và ghi DB
**Provenance mỗi lượt gọi:** provider thực tế, model trả về, tham số reasoning gửi đi (không phải giá trị cố định), phiên bản prompt, hash glossary, hash quy tắc, hash nguyên văn, hash nháp, kết quả thô, thời điểm. Hiện `provider` và `returned_model` ghi `unknown` vì adapter chưa trả các trường này. Pilot không chạy cho tới khi sửa xong.

**Ghi DB:** T531 chỉ thêm dòng mới vào `openrouter_draft`. Quyết định Admin ghi vào `openrouter_draft_decision` (append-only), không sửa `openrouter_draft`. Không ghi `translation_cache`, `translation_glossary`.
- Bằng chứng không ghi chính: so sánh **nội dung** (hash toàn bộ bảng, không chỉ đếm dòng) của `translation_cache` và `translation_glossary` trước và sau lượt chạy, cộng với kiểm tra tĩnh mọi lệnh ghi trong đường T531.
- Đếm dòng chỉ là kiểm phụ.

## 11. Điều kiện chấp nhận
- Test thuần (không DB, không mạng) cho: khớp glossary theo Hán chính xác; nhiều âm đã xác minh không tự chọn; highlight luôn áp cho thuật ngữ chưa xác minh; `term_coverage` mặc định `partial`; neo lỗi theo `occurrence`; trích dẫn không khớp giữ `unverified`; vòng hai không kế thừa quyết định; chặn nguồn không gọi model.
- Ca chấp nhận tối thiểu theo sổ QA (§18): C1–C7, S1. Ví dụ: dòng glossary `is_locked=1` không có bản ghi B9 thì vẫn bị flag.
- Chạy A003623 lượt 1 (sau sao lưu, dry-run và **phê duyệt pilot riêng**): ghi đúng 1 dòng `openrouter_draft` mới; hash `translation_cache` và `translation_glossary` không đổi.
- Admin tạo một bản ghi duyệt B9 cho một thuật ngữ, rồi chạy vòng hai: bản mới tạo `pending_review`; thuật ngữ đó không còn highlight trong phạm vi đã duyệt.
- Rút bản duyệt đó bằng sự kiện rút: lượt chạy cũ vẫn giữ snapshot như cũ, UI hiển thị "đã rút" kèm thời điểm và lý do; lượt mới highlight lại thuật ngữ đó.

## 12. Trạng thái bằng chứng
- Bằng chứng hiện hành: worktree `E:/claude-worktrees/t531-openrouter-draft-flagged` (HEAD `5124e98a`, có thay đổi chưa commit); bundle **r3** `E:/claude-worktrees/t531-qa-evidence-r3/`; `pytest.log`: **54 passed**, `PYTEST_EXIT=0`.
- Lịch sử, đã thay thế: bundle r2; con số "50 passed"; con số 12, 35 test theo từng bước cũ.
- Đây là **tự kiểm** của người viết code. Chưa QA độc lập.
- Các mục "đạt tự kiểm" trong checklist cũ không được dùng làm kết luận nếu checklist không chỉ rõ artifact hiện hành. Xem `T531-qa-checklist.md`.

## 13. Pilot và quota (không đổi so với đặc tả trước)
- Số lượt cơ sở: 3 ID × 2 vòng × 2 model = 12 lượt. Retry tính riêng.
- Quota OpenRouter: **CHƯA XÁC MINH** (cổng trước pilot theo bản v6). Con số 1000 request/ngày là lời khai chưa được kiểm, chỉ được coi là đúng khi metadata trả về `limit` = 1000. Hạn mức này tách biệt với đơn vị Codex và Claude Code.
- Preflight chỉ đọc trước mỗi lượt chạy thật: model có trong catalog và còn miễn phí; hạn mức tài khoản. Vắng mặt hoặc không kiểm được thì BLOCKED, không tự thay model (bản v5).
- Điều kiện dừng: hết quota, lỗi lặp lại từ provider, hoặc kết quả không parse quá ngưỡng định sẵn.
- Đánh giá chỉ trên tập đã duyệt riêng, không dùng tập chỉnh prompt. Pilot chạy xong chưa đồng nghĩa dịch đạt.
- **Trạng thái: WAITING.** Chưa có phê duyệt chạy model, chưa có quota, chưa tìm thấy gold set cấp đoạn trong các nguồn đã kiểm, provenance chưa đủ.

## 14. Dữ liệu tham chiếu đã kiểm
Số liệu dưới đây là **kết quả kiểm trước đây, chưa tái xác minh**.
- `dila_catalog_works`: 5.747 dòng, 0 dòng có `fulltext`, nên không dùng làm nguồn gold set cấp đoạn. 2.874 dòng có `vi_approved_by`, nhưng `vi_json` có `title_status: unreviewed`, nên approval không chứng minh từng trường đã duyệt.
- `person_bio_vi_draft`: 40 dòng `exact_term`, 39 từ cùng một nguồn từ điển. Không dùng làm gold set dịch đoạn. Có thể dùng làm bộ kiểm thuật ngữ sau khi gắn nguyên văn, nghĩa và phạm vi duyệt.
- `gemini_approval_log`: 0 dòng.
- Gold set cấp đoạn: **chưa tìm thấy trong các nguồn đã kiểm**. Cần người chuyên môn Hán–Việt Phật học viết hoặc duyệt. Không lấy bản do model dịch làm đáp án.

## 15b. Bản ghi duyệt thuật ngữ (B9: Admin phê chuẩn về nguyên tắc 2026-11-27; schema chờ H1)
Bảng duyệt bản nháp (`openrouter_draft_decision`, B7) **không thay thế** phần này. Mỗi bản ghi duyệt thuật ngữ, chỉ thêm, gồm:
- thuật ngữ và nghĩa được duyệt (Hán chính xác, âm/nghĩa Việt);
- thực thể và ngữ cảnh áp dụng (loại thực thể, ID hoặc phạm vi văn bản);
- chứng cứ (nguồn từ điển, lexicon, tham chiếu, ghi chú);
- người duyệt, thời điểm duyệt;
- phiên bản bản ghi và trạng thái (hiệu lực hoặc đã rút), kèm lý do rút.

**Quy tắc đã đề xuất:**
1. Mỗi lần duyệt có ID riêng; bản ghi liên kết đúng thuật ngữ, nghĩa, thực thể và phạm vi áp dụng.
2. Rút duyệt bằng **sự kiện mới tham chiếu bản duyệt cũ**; không sửa trạng thái trên dòng cũ.
3. Mỗi lượt dịch đóng băng danh sách ID và phiên bản duyệt, kèm hash. Duyệt hoặc rút sau đó không làm thay đổi bằng chứng của lượt đã chạy.
4. Nếu các quyết định còn hiệu lực mâu thuẫn hoặc không khớp ngữ cảnh, giữ highlight để Admin xử lý.
5. **Hiển thị khi rút duyệt:** snapshot của lượt cũ giữ nguyên làm bằng chứng lịch sử. Khi xem lượt cũ, UI phải cho thấy **trạng thái hiện tại** là đã rút, kèm thời điểm và lý do, lấy từ sự kiện rút. Không viết lại snapshot hay lịch sử.
6. Chứng cứ từ điển, `is_locked` hay nguồn gốc LLM được ghi kèm bản duyệt, nhưng không thay được việc Admin duyệt.

Chưa chốt: tên bảng, khóa, quan hệ với `translation_glossary`. QA khuyến nghị bảng riêng, chỉ thêm dòng, có thể tham chiếu `translation_glossary.id`; không thêm cột vào `translation_glossary`, vì `is_locked` đang được các luồng khác đọc. Chốt sau khi đọc schema thật (H1).

## 15a. Điều kiện trước khi giao triển khai
1. B8 phương án 1: **Admin đã phê chuẩn** (2026-11-27).
2. B7 lịch sử quyết định bản nháp append-only: **Admin đã phê chuẩn** (2026-11-27). B7 **không** chứng minh thuật ngữ đã duyệt; hai việc này tách biệt.
3. B9 cơ chế duyệt thuật ngữ riêng: **Admin đã phê chuẩn về nguyên tắc**. Schema cụ thể chờ H1.
4. Phạm vi pilot `partial`/`unverified`, không `full`: **Admin đã phê chuẩn**.
5. QA thiết kế 5 vòng (Claude và Codex) đã xong; sổ đăng ký ở §18. Các phát hiện **còn mở, chưa sửa**.
6. Còn thiếu trước khi giao coder: kế hoạch code (§19) được Admin chọn giai đoạn và phê duyệt giao việc. Giai đoạn cần DB hoặc auth còn chờ H1/H2.

## 15. Chưa chốt và rủi ro
- Provenance thực (provider, model trả về, tham số reasoning).
- Quét thuật ngữ độc lập toàn nguyên văn (§7).
- Gold set cấp đoạn và quota.
- Bảng `openrouter_trial` cũ dùng luồng "dịch cả thẻ + QC"; cần quyết có giữ làm tham chiếu không.
- Thuật ngữ 1 chữ có thể bị over-match; cần ngưỡng độ dài.
- Hook bảo vệ cây chính đã chặn truy vấn chỉ đọc vào DB; chưa điều tra.
- Ổ C bị khóa cho session; worktree dùng bản E.

## 16. Giao diện (đề xuất, không đổi từ trước)
- **Dịch tuần tự từng ID:** Admin bấm dịch một ID; trang hiển thị rõ ID đang dịch để đối chiếu với XML gốc. Không dịch hàng loạt ở bước này.
- **Trang song ngữ:** cột nguyên tác (Hán) và cột nháp (Việt), ghép theo dòng (`pair_rows`). Thuật ngữ `[?…]` hiển thị ngay trong cột nháp. Phía Hán đánh dấu mọi lần xuất hiện (§3, QA C1).
- Đầu trang hiển thị: số thuật ngữ còn highlight, `unlocated_flags`, `term_coverage`, `reported_review_coverage`.
- Bản duyệt B9 đã rút thì hiển thị "đã rút" ngay cả khi xem lượt cũ (§15b quy tắc 5).
- Nút quyết định (`approved_draft` / `rejected_draft`) chỉ hiện ở trạng thái `awaiting_admin`.

## 17. Giai đoạn sau: Codex dựa trên nháp (đề xuất, ngoài T531)
- **Thiết kế chi tiết (đề xuất, chờ Codex QA):** `docs/plans/T531-CODEX-ROUND23-DESIGN.md`.
- **Bản v8 (đính chính):** đây là bước Codex vòng 2/3, do người vận hành kích hoạt theo từng ID sau khi các quyết định thuật ngữ đã có. Không phải endpoint tự động và không phải batch worker trong `pilot_free`. Đầu ra là bản mới bất biến, ở trạng thái chờ Admin duyệt. Không tự PASS, không xóa highlight B9, không thay quy trình duyệt. Hiện **chưa có** hợp đồng thao tác an toàn, giao diện hay provenance cho bước này.
- Admin xác minh các thuật ngữ đang highlight (tạo bản ghi duyệt B9 qua tab xác minh), rồi bấm dịch bằng Codex.
- Codex là bộ dịch chính thức (CLAUDE.md §22). Nháp chỉ là ngữ cảnh; Codex không nhận phiên âm chưa xác minh như sự thật.
- Đầu vào: nguồn Hán, quy tắc active, các thuật ngữ có bản ghi duyệt B9 còn hiệu lực (không dùng `is_locked=1` làm căn cứ), nháp chỉ để tham khảo cấu trúc câu.
- Cổng: do giai đoạn sau định nghĩa và duyệt riêng. Tối thiểu cần: không còn thuật ngữ highlight chưa chọn, không còn lỗi mở, `decision=approved_draft`. Không thuộc điều kiện hoàn thành T531 (§9).
- Bản Codex gộp đầy đủ nghĩa của nháp và chú giải học thuật của Codex, dùng được cho đại chúng. `check_public_output` chặn còn `[?`, `[[N:`, `(Tạm dịch)`, Hán chưa xác minh.
- Ghi translation_cache đi qua cổng T167 và validator, cần sao lưu và Admin duyệt.
- Chưa làm: gọi Codex thật, ghi translation_cache, nút trên giao diện.

## 18. Sổ đăng ký QA thiết kế (Claude và Codex, 5 vòng, đóng 2026-11-27)
Nguồn: trao đổi qua Orca, các tin `msg_ddeb78c24fad`, `msg_0697eb916fba`, `msg_30dcd661d621`, `msg_bd5f3a851489`, `msg_be83e4ebf19f`. **Mọi mục đều đang MỞ, chưa sửa.** Sổ này bổ sung cho các mục lệch đã có trong checklist (Nhóm A #6, 9, 12, 14–17, 19, 20, 22, 24 và Nhóm B), không thay thế chúng.

| Mã | Phát hiện | Cách sửa / ca chấp nhận tối thiểu | Trạng thái |
|---|---|---|---|
| C1 | `highlight_draft` chỉ đánh lần xuất hiện đầu; bỏ qua mà không báo khi không định vị được (`or_draft_rules.py:69-86`; `app.py:24542-24545`) | Theo §3: phía Hán đánh mọi lần; phía Việt đánh chỗ định vị được; `unlocated_flags` hiển thị và làm nháp không sạch. Ca: 3 lần xuất hiện cho ra 3 dấu phía Hán; âm Việt không có trong nháp cho `unlocated=1` | Đã xác nhận trong code |
| C2 | Thuật ngữ nhiều âm không được đánh dấu; prompt liệt kê "A / B" và yêu cầu dùng ĐÚNG âm, nên model tự chọn (`or_draft_rules.py:130-137`; `app.py:24541`) | Đánh dấu thuật ngữ nhiều âm; prompt không yêu cầu chọn; gate không sạch. Ca: hit `{X: {A, B}}` | Đã xác nhận trong code |
| C3 | Queue ghép review theo row id, không theo `draft_id`/hash (`app.py:24588`, `24638-24640`) | Review mang `draft_id` và `draft_hash`; chỉ ghép khi khớp cả hai. Ca: chèn A, B, rồi review A thì B là `needs_review` | Đã xác nhận trong code |
| C4 | Model lấy từ request đi thẳng tới `chat` (`app.py:24662`, `24598`) | Model ngoài `REVIEW_MODELS` bị trả 400, không có dòng mới | Đã xác nhận trong code |
| C5 | Glossary khớp substring (`or_draft_rules.py:102-114`) | Theo §3 (cụm chồng lấn). Ca phải có **ứng viên dài có sẵn** hoặc fixture chồng lấn. Ví dụ: 如來 đã duyệt và 如來藏 là ứng viên thì không tự tính 如來 là verified, giữ cả hai làm chứng cứ | Đã xác nhận trong code; giới hạn phát hiện thuộc `partial` |
| C6 | Review dùng quy tắc hiện hành (`app.py:24594`, `24620`). Đường code đã đọc chỉ lưu hash quy tắc trong payload nháp (`app.py:24546`) | Theo §8 bước 4. Ca: thiếu snapshot thì `error`; quy tắc hiện hành đổi mà snapshot còn nguyên thì không phải lỗi. **Chưa kiểm** mọi bản nháp trong DB hay nơi lưu provenance khác, nên không khẳng định mọi bản nháp đều thiếu snapshot | Đã xác nhận trong code |
| C7 | Lượt `blocked` và `error` không có bản ghi (`app.py:24503`, `24509`, `24513`, `24527`) | Có bản ghi kiểm toán; dạng lưu là phương án thiết kế (G4) | Lỗ hổng thiết kế |
| S1 | Đặc tả v2 dòng 12, 20, 93, 118, 179, 181 coi việc ghi glossary hoặc `is_locked=1` là đã xác minh | **Đã sửa trong văn bản v3** (§1, §2, §8, §11, §17). Code vẫn lệch (checklist A#6). Ca: `is_locked=1` không có B9 thì vẫn flag | Văn bản đã sửa; code còn mở |
| S2 | Đặc tả v2 có `full` và cổng dùng `full` (§7, §9) | **Đã sửa trong văn bản v3**: pilot chỉ `partial`/`unverified`. Cổng Codex vốn đã nằm ngoài điều kiện hoàn thành T531 | Văn bản đã sửa |
| G1 | `decided_by` và người duyệt B9 phải do server cấp | Hợp đồng xác thực; phụ thuộc H2 | Lỗ hổng thiết kế |
| G2 | ID đoạn do code sinh; kết quả review theo đoạn; quote lặp mà thiếu `occurrence` thì unverified | Theo §6 | Lỗ hổng thiết kế |
| G3 | Căn chỉnh Hán–Việt cho highlight | Ràng buộc tối thiểu như C1 | Lỗ hổng thiết kế |
| G4 | Dạng bản ghi kiểm toán cho C7 | Chốt sau H1 | Lỗ hổng thiết kế |
| H1 | Schema DB thật có khớp seed không | Đọc qua đường chỉ đọc đã được duyệt. Bị từ chối thì tôn trọng, ghi nguyên văn, chẩn đoán; không lách | Chưa kiểm |
| H2 | Dịch vụ `127.0.0.1:5001` có trả danh tính và role không | Đọc mã dịch vụ (chỉ đọc) | Chưa kiểm |
| H3 | Nguyên nhân hook chặn lệnh đọc | Cần nguyên văn lỗi và log; không sửa hook trong T531 | Chưa kiểm |
| H4 | 54 test là tự kiểm, chưa ai chạy lại độc lập | Chạy lại trong môi trường cô lập | Chưa kiểm |
| P1–P4 | B8 PA1, B7, B9 nguyên tắc, pilot `partial`/`unverified` | Admin phê chuẩn 2026-11-27 (đầu file) | Đã quyết |
| P5 | Quyền đọc schema | Xác minh quyền truy cập kỹ thuật, không phải chính sách dịch | Kỹ thuật, chưa làm |

## 19. Kế hoạch code theo giai đoạn (ĐỀ XUẤT cho OpenCode, chưa giao, chưa duyệt giao)
Ranh giới chung:
- **Chỉ đọc:** đọc file, đọc schema bằng `mode=ro`.
- **Test cô lập:** pytest với SQLite tạm trong bộ nhớ hoặc thư mục tạm; mock `openrouter_client.chat`; không mạng, không chạm `lineage.db`.
- **Live:** ghi `lineage.db`, migrate, gọi model, pilot. **Không giai đoạn nào dưới đây được làm live** nếu chưa có phê duyệt riêng.
- Mọi sửa đổi làm trong worktree `t531-openrouter-draft-flagged`. Không commit, merge hay push khi chưa có lệnh.

**Giai đoạn 0. Xác minh tiền đề (chỉ đọc; không code)**
- Việc: H1 (đọc schema `translation_glossary`, `openrouter_draft`, `translation_rules`); H2 (đọc mã dịch vụ login 5001); H4 (chạy lại 54 test trong worktree).
- Đầu ra: báo cáo nguyên văn. Lệnh bị từ chối thì ghi nguyên văn lỗi, dừng mục đó.
- Phụ thuộc: P5. Riêng chạy test cần Admin cho phép.

**Giai đoạn 1. Quy tắc thuần, không DB (test cô lập)**
- File: `or_draft_rules.py`, `tests/test_or_draft_rules.py`.
- Việc:
  - C1: đánh dấu mọi lần ở phía Hán, thêm `unlocated_flags`;
  - C2: prompt không bắt chọn âm, thuật ngữ nhiều âm vào danh sách đánh dấu;
  - C5: xử lý chồng lấn khi có ứng viên;
  - A#12: CJK Ext hợp lệ không bị chặn; PUA và gaiji vẫn chặn;
  - A#16, A#17: neo lỗi theo nguồn (`source_quote`, `source_segment_id`, `occurrence`, `anchor_status`) và hàm tách đoạn có ID ổn định (G2);
  - `term_coverage` chỉ `partial`/`unverified`;
  - bỏ `codex_recommended` khỏi đầu ra (A#19).
- Chấp nhận: các ca ở §18 cho C1, C2, C5; CJK Ext A không bị chặn, PUA bị chặn; quote lặp thiếu occurrence thì unverified; không có giá trị `full`.
- Phụ thuộc: không cần H1 hay H2. **Đề xuất làm trước.**

**Giai đoạn 2. Luồng app không đổi schema (test cô lập, mock model)**
- File: `app.py` (`_or_trial_person`, `_or_review_person`, `_or_draft_queue`, endpoint review), `tests/test_or_trial_person.py`, `tests/test_or_review_person.py`.
- Việc:
  - C3: review nhận `draft_id` bắt buộc, ghép theo `draft_id` + hash;
  - C4: từ chối model ngoài `REVIEW_MODELS`;
  - C6: lưu snapshot nội dung quy tắc trong payload nháp mới (JSON trong cột `draft` hiện có); review dùng snapshot đó; thiếu hoặc sai hash thì `error`;
  - A#14: tách `processing_status` (`blocked`/`error`/`awaiting_admin`) trong payload.
- Chấp nhận: ca C3, C4, C6 ở §18; nguồn gaiji cho `blocked` và không gọi mock; hash nội dung `translation_cache`/`translation_glossary` không đổi trong DB test.
- Bổ sung v6 (preflight mock, không gọi live; chỉ chỉ dẫn, chưa gửi cho coder):
  - Preflight đọc metadata quota được nhập qua hàm thuần (dữ liệu giả, không gọi API).
  - Chấp nhận mock: `limit` = 1000 được chấp nhận như metadata quan sát được; `limit` = 50 hoặc số khác được hiển thị đúng; thiếu, lỗi, hoặc không rõ → BLOCKED; ngân sách pilot > `remaining` → BLOCKED; không có khóa API trong báo cáo hay log (kiểm tra bằng test quét đầu ra).
  - Model không nằm trong pool ghim hoặc là `openrouter/free` → 400 trước khi tạo dòng nháp/đánh giá.
  - Không gọi catalog/tài khoản thật trong GĐ2.
- Phụ thuộc: H1 nếu cần biết kiểu cột thật; nếu chưa có H1 thì chỉ dùng cột hiện có trong DDL của `app.py`.

**Giai đoạn 3. Provenance thật (test cô lập)**
- File: `openrouter_client.py`, `or_draft_rules.provenance`.
- Việc: trả `provider` và `returned_model` từ phản hồi API; ghi tham số reasoning thực gửi đi (A#20); thêm hash nháp (A#21).
- Chấp nhận: mock phản hồi có `provider`/`model` thì giá trị được ghi đúng; thiếu thì ghi `unknown` kèm cờ, và pilot bị chặn.
- Phụ thuộc: tài liệu API OpenRouter (đọc ngoài). Không gọi API thật.

**Giai đoạn 4. Bảng mới: B7, B9, bản ghi kiểm toán (thiết kế DDL trước, migrate sau)**
- File: DDL trong `app.py` hoặc module riêng (chốt khi giao), test tương ứng.
- Việc:
  - B7 `openrouter_draft_decision` append-only;
  - B9 bảng duyệt thuật ngữ riêng, append-only, có sự kiện rút;
  - đóng băng ID/phiên bản bản duyệt B9 theo lượt chạy;
  - bản ghi kiểm toán cho blocked/error (C7/G4);
  - chuyển căn cứ "đã xác minh" từ `is_locked` sang B9 (A#6).
- Chấp nhận: dòng `is_locked=1` không có B9 thì vẫn flag; sự kiện rút cho lượt mới highlight lại, lượt cũ vẫn giữ snapshot nhưng hiển thị "đã rút"; không có lệnh UPDATE hay DELETE trên các bảng append-only.
- Phụ thuộc: **H1 bắt buộc** để chốt DDL. Migrate trên DB thật là live: cần sao lưu và phê duyệt riêng.

**Giai đoạn 5. Endpoint quyết định và UI (sau khi có H2)**
- File: `app.py` (endpoint), file UI của tab T531 (xác định khi giao; hiện chưa có trang nào gọi các endpoint `openrouter-review`/`openrouter-draft-queue`).
- Việc: endpoint quyết định B7 và duyệt/rút B9 với `decided_by` do server cấp (G1); trang song ngữ hiển thị các trường ở §16.
- Chấp nhận: token không phải admin bị 403; client không gửi được `decided_by`; nút quyết định chỉ hiện ở `awaiting_admin`.
- Phụ thuộc: **H2 bắt buộc**. Bằng chứng UI theo quy định dự án: click thật, ảnh chụp và log mạng.

**Giai đoạn 6. Pilot (live; ngoài kế hoạch code)**
- Chỉ sau khi giai đoạn 1–5 qua QA độc lập, có quota (§13), sao lưu và phê duyệt pilot riêng.

Còn mở, ngoài các giai đoạn trên: B6 (phân loại thực thể cho luật tên người, A#9), gold set cấp đoạn, H3 (hook; không sửa trong T531).

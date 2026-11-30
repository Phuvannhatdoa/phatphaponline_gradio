# Dịch Trường Ngọc Hoa — Đặc tả wireframe giao diện người dùng (UX, không phải HTML/CSS)

**Trạng thái: ĐỀ XUẤT (PROPOSAL), chờ Codex UI QA. Không phải triển khai. Không có màn hình nào trong tài liệu này đang chạy trong hệ thống.**

Đây là đặc tả trải nghiệm, độc lập triển khai. Không chứa HTML, CSS hay mã. Liên quan:
- `T531-ZQ-DICH-TRUONG-NGOC-HOA-GUI-MVP.md` (kế hoạch GUI MVP, liên kết tới đây).
- `T531-CODEX-ROUND23-DESIGN.md` (v5: hợp đồng gói, nhập kết quả, cờ, quyết định B9).
- `T531-openrouter-draft-flagged-terms.md` (v8: B7/B9, pilot_free, Codex vòng 2/3).

Không thay đổi: mã nguồn, DB, test, cấu hình runtime, lệnh gọi OpenRouter hoặc model, tác vụ OpenCode, và QA hợp đồng Codex đang diễn ra.

---

## 1. Phân loại trạng thái của mọi phần tử

Mọi phần tử trong wireframe được gắn đúng một nhãn:

| Nhãn | Ý nghĩa |
|---|---|
| **VIEW** | Chỉ đọc. Hiển thị dữ liệu có sẵn, không ghi gì. |
| **MOCK** | Chỉ có trong đặc tả và bản xem trước giả lập. Không gọi hệ thống thật. |
| **BLOCKED** | Không được phép trong hiện trạng. Hiển thị kèm lý do và điều kiện mở. |
| **OPERATOR-EXTERNAL** | Người vận hành làm bên ngoài hệ thống (ví dụ chạy Codex). Giao diện chỉ sao chép, xuất, nhập lại. |
| **FUTURE** | Dự kiến, phụ thuộc quyết định hoặc triển khai chưa có. |

Không hành động nào trong giao diện:
- chạy CLI `codex` hoặc bất kỳ shell nào;
- thay đổi nguồn (XML, `people`, bảng DILA);
- xóa hoặc gỡ cờ B9;
- tự chọn model (không fallback, không thay model);
- tự PASS;
- hiển thị trường audit nội bộ, lý do quyết định, định danh người duyệt nội bộ, khóa, token hay transcript.

---

## 2. Vai trò (persona)

| Vai trò | Mục tiêu | Quyền trên giao diện |
|---|---|---|
| **Admin / người vận hành** | Chọn ID, chạy nháp/đánh giá (khi được phép), chuẩn bị gói, chạy Codex ngoài hệ thống, nhập kết quả, quyết định B7/B9 | Mọi hành động có điều kiện máy chủ. Quyết định B7/B9 **chỉ** khi có danh tính xác thực phía máy chủ (H2). |
| **Người rà soát / biên tập** | Đọc nguồn, so sánh bản nháp, xem cờ và lịch sử, ghi nhận nhận xét | Chỉ đọc và ghi nhận. **Không** có nút chấp nhận, từ chối, gỡ cờ hay duyệt B9/B7. |

Quy tắc: không có hành động duyệt ẩn danh. Mọi quyết định ghi rõ người thực hiện bằng danh tính máy chủ. Trước H2, mọi nút duyệt bị khóa và hiện "Cần xác thực máy chủ (H2)".

---

## 3. Luồng chính

```
[1] Chỉ mục Person (VIEW, có sẵn)
   ▼
[2] Xem nguồn và nguồn gốc dữ liệu (VIEW, read-only)
   ▼
[3] Nháp và đánh giá pilot_free (BLOCKED đến khi preflight đạt và lượt chạy được phê duyệt; FUTURE)
   ▼
[4] Trạng thái thuật ngữ và cờ (VIEW; cờ hiển thị, không gỡ)
   ▼
[5] Chuẩn bị gói Codex vòng 2/3 và xuất (MOCK đến khi GĐ2/H1; OPERATOR-EXTERNAL khi xuất)
   ▼
[6] Chạy Codex ngoài hệ thống (OPERATOR-EXTERNAL)
   ▼
[7] Nhập kết quả an toàn (FUTURE; từ chối nếu lỗi)
   ▼
[8] So sánh D1 / D2 / D3 và lịch sử (VIEW)
   ▼
[9] Quyết định Admin: B7, B9 revalidation (BLOCKED đến H2 và B7/B9 có DB)
```

---

## 4. Wireframe desktop (ASCII, độ trung thực thấp)

Quy ước: `[ ]` nút; `(•)` trạng thái; `⚠` cảnh báo; `🔒` bị khóa; `[VIEW]`, `[MOCK]`, `[BLOCKED]`, `[OPER-EXT]`, `[FUTURE]` là nhãn trên mỗi vùng.

### 4.1 Màn hình chính: chọn ID và xem nguồn (S1)

```
+--------------------------------------------------------------------------------+
| Dịch Trường Ngọc Hoa            [VIEW]   Người dùng: (xác thực H2 — chưa có) ⚠  |
+--------------------------------------------------------------------------------+
| ◀ Person Index   ID: [ A003623  ]  Trước/Sau: [◀] [▶]     Trạng thái: VIEW    |
+--------------------------------------------------------------------------------+
| NGUỒN (chỉ đọc)                          | NGUỒN GỐC & ĐỦ TRƯỜNG    [VIEW]        |
| 馬祖道一示眾，行思在焉。                  | ✔ name_zh       bắt buộc               |
| (Noto Serif TC, không sửa)               | ✔ văn bản Hán   bắt buộc (2 segment)   |
|                                          | ✔ không gaiji / PUA / lỗi giải mã      |
| Segment: seg-0001 ... seg-0002           | ⚠ alt_names     tùy chọn — thiếu      |
| hash nguồn: [ sha256 … ] (sao chép)      | ⚠ listbibl      tùy chọn — thiếu      |
|                                          | Nguồn từng trường: people / XML (VIEW) |
+------------------------------------------+-----------------------------------------+
| Phạm vi quét thuật ngữ:  partial  ⓘ      | Chính sách xuất Codex: 🔒 BLOCKED       |
| "Đã quét có giới hạn: [danh sách]. Không |  "Chưa có bản ghi cho phép xử lý bên    |
|  đảm bảo đã phát hiện mọi thuật ngữ."    |   ngoài cho nguồn này (D8)."           |
+--------------------------------------------------------------------------------+
| [ Xem nháp và đánh giá → ]  (pilot_free)  🔒 Chưa phê duyệt lượt chạy          |
+--------------------------------------------------------------------------------+
```

Ghi chú: "Chính sách xuất" là ô BLOCKED ở ví dụ này để minh họa; nó không phải hành động. Trạng thái thật sẽ đến từ máy chủ.

### 4.2 Trạng thái thuật ngữ và cờ (S3)

```
+--------------------------------------------------------------------------------+
| THUẬT NGỮ VÀ CỜ — D1 (nháp vòng 1)                                 [VIEW]       |
+--------------------------------------------------------------------------------+
| Hán     | Lần xuất hiện | Quyết định B9             | Trạng thái              |
|---------|---------------|---------------------------|-------------------------|
| 馬祖道一 | 1 (seg-0001)  | approved_rendering ✔      | Đã duyệt — phạm vi ok   |
| 行思     | 1 (seg-0002)  | (không có)                | ⚠ THIẾU B9 — cần duyệt  |
| 示眾     | 1 (seg-0001)  | keep_flag (Admin)         | ⚠ GIỮ CỜ — chặn gói     |
+--------------------------------------------------------------------------------+
| Lưu ý: "keep_flag" không phải nghĩa đã duyệt. Gói Codex mặc định bị chặn.       |
| Phạm vi: partial. Không hiển thị "đầy đủ" (full) ở bất kỳ đâu.                  |
+--------------------------------------------------------------------------------+
```

### 4.3 Chuẩn bị gói Codex vòng 2/3 và xuất (S4)

```
+--------------------------------------------------------------------------------+
| CHUẨN BỊ GÓI CODEX VÒNG 2/3 — từ D1 (round 1)               [MOCK / BLOCKED]    |
+--------------------------------------------------------------------------------+
| Điều kiện (U1):                                                                |
|  ✔ Hồ sơ nguồn đạt                                                             |
|  ✔ Phạm vi thuật ngữ: partial, quét hoàn tất                                  |
|  ✖ 1 lần xuất hiện chưa có B9 bao phủ (行思 seg-0002)  → BLOCKED               |
|  ✖ 1 keep_flag (示眾) — chặn mặc định (KEEP_FLAG_UNRESOLVED)                   |
|  ✖ Chính sách xuất: chưa có bản ghi                       → BLOCKED             |
|  ✖ Xác thực người vận hành (H2)                          → BLOCKED             |
+--------------------------------------------------------------------------------+
| [ Tạo gói ]  🔒  "Chưa đủ điều kiện: 3 mục chưa đạt. Xem chi tiết ở trên."     |
|                                                                                |
| Xem trước outbound (chỉ allowlist):                             [VIEW/MOCK]    |
|  schema, canonical_profile, package_id, source.segments, base_draft.segments,  |
|  approved_renderings, preserve_flags, rules (đã đóng băng), prompt_template,  |
|  labels.client_kind                                                            |
|  KHÔNG hiển thị: operator/approver ref, lý do, thời điểm duyệt nội bộ,         |
|  khóa, token, hash nội bộ.                                                     |
+--------------------------------------------------------------------------------+
```

### 4.4 Nhập kết quả và so sánh D1/D2/D3 (S6, S7)

```
+--------------------------------------------------------------------------------+
| NHẬP KẾT QUẢ CODEX (OPER-EXT → nhập an toàn)                       [FUTURE]    |
+--------------------------------------------------------------------------------+
| Tham chiếu phiên:  [ ______________ ]  (chỉ kiểm định dạng)                   |
| [ ] Tôi đã chạy Codex NGOÀI hệ thống với đúng nội dung đã xuất.               |
|     (bắt buộc; nút Nộp vô hiệu khi chưa tick)                                  |
| Dán kết quả JSON:  [ ..................................................... ]   |
|                                                                                |
| [ Nộp ]  →  Kết quả: ✖ FLAG_RESOLUTION_INVALID — quyết định không có trong gói |
|             (không tạo bản nháp; chi tiết mã lỗi và trường)                    |
+--------------------------------------------------------------------------------+

+--------------------------------------------------------------------------------+
| SO SÁNH VÀ LỊCH SỬ — lineage gốc: D1                               [VIEW]      |
+--------------------------------------------------------------------------------+
| Nguồn (Noto Serif TC) | D1 (cha)            | D2 (con, round 2) | Cờ / Ghi chú   |
|-----------------------|---------------------|-------------------|----------------|
| 馬祖道一示眾…         | [Mã Tổ Đạo Nhất…]   | [Mã Tổ Đạo Nhất…] | ⚠ 行思 chưa B9 |
| 行思在焉              | [???]               | [Hành Tư…]        | ⚠ THIẾU RENDERING |
+--------------------------------------------------------------------------------+
| Lịch sử: D1 awaiting_admin (A) → D2 gói #P12 (S) → D2 awaiting_admin (A)       |
| ⚠ TERM_DECISION_WITHDRAWN_AFTER_CREATION (B9 #17 rút ngày …) — xem revalidation|
+--------------------------------------------------------------------------------+
```

### 4.5 Quyết định Admin (S8)

```
+--------------------------------------------------------------------------------+
| QUYẾT ĐỊNH — D2 (round 2), awaiting_admin                         [BLOCKED]    |
+--------------------------------------------------------------------------------+
| [ Chấp nhận ]  🔒 "Chưa thể duyệt: còn 2 cờ chưa giải quyết."                  |
| [ Từ chối ]    🔒 "Cần xác thực máy chủ (H2) để ghi quyết định."              |
| [ Xác nhận lại (revalidation) ] 🔒 "Chỉ hiện khi có B9 bị rút sau khi tạo D2." |
|                                                                                |
| Không có nút PASS. Không có duyệt tự động.                                     |
+--------------------------------------------------------------------------------+
```

---

## 5. Wireframe narrow / mobile (đường dẫn dự phòng)

Nguyên tắc: một cột, các panel thành thẻ xếp dọc, bảng thành thẻ theo hàng, lề 16px, không cuộn ngang trang.

```
+------------------------------+
| Dịch Trường Ngọc Hoa  [VIEW] |
| ⚠ Chưa xác thực (H2)         |
+------------------------------+
| [ID: A003623 ] [◀][▶]         |
+------------------------------+
| ▸ Nguồn (Serif)               |
|   馬祖道一示眾，行思在焉。       |
|   hash [sao chép]              |
+------------------------------+
| ▸ Nguồn gốc & đủ trường  ✔/⚠  |
+------------------------------+
| ▸ Phạm vi: partial ⓘ          |
+------------------------------+
| ▸ Thuật ngữ & cờ (3)          |
|   行思 ⚠ THIẾU B9              |
|   示眾 ⚠ GIỮ CỜ                |
+------------------------------+
| ▸ Gói Codex  🔒 (3 mục)       |
+------------------------------+
| ▸ Lịch sử D1 → D2             |
+------------------------------+
```

Bảng so sánh D1/D2/D3 trên màn hình hẹp: một cặp (cha, con) mỗi lượt, có nút chuyển cặp; không bảng nhiều cột.

---

## 6. Hành động, điều kiện máy chủ, kết quả, và thông báo

Mỗi hành động có: điều kiện máy chủ (precondition), kết quả, và thông báo khi bị khóa/lỗi.

| # | Hành động | Điều kiện máy chủ | Kết quả | Thông báo khi khóa/lỗi | Nhãn |
|---|---|---|---|---|---|
| A1 | Chọn ID từ Person Index | ID tồn tại trong Person Index | Mở S1 (đọc) | "ID không tồn tại." | VIEW |
| A2 | Xem nguồn và hash | Đọc được nguồn; không có lệnh ghi | Hiện segment, hash | "Không đọc được nguồn: [mã lỗi]." | VIEW |
| A3 | Xem nguồn gốc từng trường | Truy vết được people / XML | Hiện nguồn từng trường | "Không truy vết được trường X." | VIEW |
| A4 | Chạy nháp (pilot_free) | Preflight đạt (model ghim có trong catalog, quota xác minh, ngân sách ≤ remaining trừ dự trữ), lượt chạy được phê duyệt | Tạo nháp D1 | "BLOCKED: quota chưa xác minh" / "BLOCKED: model không có trong catalog — không thay thế tự động." | FUTURE, BLOCKED |
| A5 | Chạy đánh giá (Nemotron) | Có nháp hợp lệ; model ghim đúng | Ghi nhận lỗi có neo | "Không có nháp để đánh giá." | FUTURE |
| A6 | Xem cờ và trạng thái B9 | Đọc | Hiện cờ | — | VIEW |
| A7 | Xem phạm vi thuật ngữ | Đọc scan_snapshot | Hiện partial/unverified và giới hạn | "Chưa xác minh phạm vi" nếu unverified | VIEW |
| A8 | Tạo gói Codex vòng 2/3 | Eligibility đạt (1.2 trong v5), chính sách xuất, H2 | Gói `prepared` | Liệt kê từng điều kiện chưa đạt | MOCK → FUTURE, BLOCKED |
| A9 | Xem trước outbound | Gói đã tạo, hoặc bản mô phỏng | Chỉ allowlist | — | MOCK |
| A10 | Sao chép / xuất outbound | Gói `prepared` | Tải file hoặc sao chép | "Gói đã hủy/đã cũ — không xuất." | OPER-EXT |
| A11 | Nhập tham chiếu phiên | Định dạng hợp lệ | Lưu tham chiếu | "Tham chiếu sai định dạng." | OPER-EXT |
| A12 | Tick xác nhận đã chạy ngoài hệ thống | — | Cho phép nộp | "Phải xác nhận trước khi nộp." | OPER-EXT |
| A13 | Nộp kết quả | Khớp package_id/hash, mục 4 của v5 | D2 hoặc từ chối có mã | Mã lỗi cụ thể (xem mục 7) | FUTURE |
| A14 | Hủy gói | Gói chưa nộp | Trạng thái `cancelled` | "Không hủy được: gói đã nộp." | FUTURE |
| A15 | Chấp nhận D2 (B7) | H2, không cờ chưa giải quyết, không cờ rút B9 chưa xác nhận | Quyết định ghi | "Chưa thể duyệt: …" | BLOCKED |
| A16 | Từ chối D2 (B7) | H2 | Quyết định ghi | "Cần xác thực máy chủ (H2)." | BLOCKED |
| A17 | Xác nhận lại (revalidation) | H2, có B9 rút sau khi tạo D | Sự kiện revalidation | Chỉ hiện khi có cờ rút B9 | BLOCKED |
| A18 | Gỡ cờ B9 hoặc chỉnh nguồn | **Không có** | — | Không có nút | — |
| A19 | Chạy CLI codex / shell | **Không có** | — | Không có nút | — |

---

## 7. Trạng thái và thông báo (bảng tra cứu)

| Trạng thái | Hiển thị | Thông báo chính (copy) | Nhãn |
|---|---|---|---|
| Coverage `partial` | Nhãn trung tính + ⓘ | "Đã quét có giới hạn: [danh sách]. Không đảm bảo đã phát hiện mọi thuật ngữ." | VIEW |
| Coverage `unverified` | Nhãn cảnh báo + biểu tượng | "Chưa xác minh phạm vi thuật ngữ: không thể coi là sẵn sàng." | VIEW |
| Thiếu B9 | Cờ "THIẾU B9" | "Cần quyết định B9 trước khi tạo gói." | VIEW/BLOCKED |
| `keep_flag` | Cờ "GIỮ CỜ" | "Giữ cờ là quyết định không phải nghĩa đã duyệt. Gói bị chặn mặc định." | VIEW/BLOCKED |
| Chặn chính sách xuất | Khóa | "Chưa có bản ghi cho phép xử lý bên ngoài cho nguồn này." | BLOCKED |
| Thiếu H2 | Khóa + ⚠ | "Cần xác thực máy chủ (H2) để thực hiện." | BLOCKED |
| Gói `prepared` | Trạng thái xanh-trung tính | "Gói đã chuẩn bị. Nội dung khóa theo hash." | MOCK/FUTURE |
| Gói `cancelled` | Xám | "Gói đã hủy. Không xuất được." | FUTURE |
| Gói `rejected_*` | Đỏ + biểu tượng + chữ | "Từ chối: [mã lỗi]. [Mô tả ngắn]." | FUTURE |
| Nhập lỗi cấu trúc | Đỏ, nêu trường | "Lỗi định dạng ở trường [X]: [lý do]. Không tạo bản nháp." | FUTURE |
| Cờ chưa giải quyết | Cờ vàng | "N cờ chưa giải quyết. Không thể chấp nhận cho đến khi giải quyết." | FUTURE |
| Cờ kế thừa (remediation) | Cờ vàng + nhãn "kế thừa" | "Cờ này được mang từ vòng trước. Kết quả phải ghi rõ đã giải quyết, giữ, hay gắn cờ lại." | FUTURE (chờ D9) |
| B9 rút sau D2 | Banner đỏ-cam | "Quyết định thuật ngữ đã rút sau khi tạo bản này. Bản này không bị thay đổi. Cần xác nhận lại trước khi chấp nhận." | FUTURE |
| `awaiting_admin` | Trạng thái chờ | "Chờ Admin quyết định. Không có duyệt tự động." | VIEW |
| `approved` | Xanh-trung tính | "Đã chấp nhận bởi [người duyệt, nếu xác thực H2] vào [thời điểm]." | FUTURE |
| `rejected` | Đỏ | "Đã từ chối bởi [người duyệt] vào [thời điểm]. Lý do hiển thị cho Admin." | FUTURE |

Quy tắc: mọi trạng thái có **chữ và biểu tượng**, không chỉ màu.

---

## 8. Ghi chú về lịch sử, tải và lỗi

- **Tải (loading):** từng bước có nhãn ("Đang đọc nguồn…", "Đang kiểm preflight…"). Không dùng vòng xoay một mình. Vùng trạng thái dùng `aria-live=polite`, lỗi dùng `assertive`.
- **Lỗi:** hiện mã lỗi và thông điệp ngắn; không hiện stack trace, đường dẫn, khóa hay chi tiết hạ tầng.
- **Lịch sử kiểm toán (view):** danh sách sự kiện theo thời gian, chỉ đọc, không sửa, không xóa. Mỗi dòng: loại sự kiện, thời điểm, người thực hiện (hiển thị theo mức xác thực hiện có; trước H2 ghi "chưa xác thực"). **Không** hiển thị trường audit nội bộ hay lý do nội bộ.
- **Bản cũ:** không ghi đè. Mọi phiên bản có nhãn và liên kết.

---

## 9. Hiển thị văn bản ngoài, văn bản model và an toàn hiển thị

- Mọi văn bản đến từ Codex, model, người vận hành hay nguồn được **escape**. Không render HTML. Không thực thi script.
- Nội dung không tin cậy (kết quả trả về) hiển thị trong khối văn bản thuần, có nhãn "chưa tin cậy".
- Hán-Việt của nguồn dùng font serif (Noto Serif TC); văn bản giao diện dùng Inter.

---

## 10. Token thiết kế (theo quy ước dự án)

| Token | Giá trị | Dùng cho |
|---|---|---|
| Nền | Dark Slate `#020617` | Nền toàn trang |
| Nhấn | Amber Gold `#d97706` | Nút chính, viền focus, cờ |
| Chữ chính | Trắng xám sáng (chọn khi triển khai, cần đo độ tương phản) | Văn bản giao diện |
| Font giao diện | Inter | Mọi nhãn và điều khiển |
| Font Hán-Việt | Noto Serif TC | Nguồn Hán, bản dịch |

Độ tương phản (ước tính tay, cần đo lại khi triển khai): Amber `#d97706` trên `#020617` khoảng 6:1, đạt AA cho chữ thường. Chữ chính phải đạt ít nhất 4.5:1 trên nền. Trạng thái không dùng riêng màu.

---

## 11. Truy cập (accessibility)

- Điều hướng bàn phím đầy đủ theo thứ tự panel; mọi nút có nhãn văn bản.
- Viền focus rõ: 2px Amber Gold, cách mép 2px, không bị che.
- Vùng trạng thái: `aria-live` như mục 8.
- Nút bị khóa: `aria-disabled` kèm lý do đọc được bằng trình đọc màn hình (không chỉ màu xám).
- Hỗ trợ giảm chuyển động (reduced motion): không có hoạt ảnh bắt buộc.
- Bảng: có tiêu đề cột; trên màn hình hẹp chuyển thành thẻ có nhãn trường.
- Cỡ chữ tối thiểu cho nội dung đọc: không nhỏ hơn mức đọc được; cho phép phóng to không vỡ bố cục.

---

## 12. Kịch bản duyệt (walkthrough)

### W1. Đọc nguồn chỉ đọc thành công
1. Admin mở chỉ mục Person → chọn A003623 (A1, VIEW).
2. Xem nguồn Hán và hash (A2, VIEW).
3. Xem nguồn gốc từng trường: đủ bắt buộc, cảnh báo tùy chọn (A3, VIEW).
4. Kết quả: không có nút ghi, không có nút chạy. Phạm vi partial được hiển thị với giới hạn.

### W2. Preflight bị chặn
1. Admin chọn "Chạy nháp".
2. Hệ thống kiểm model và quota. Quota chưa xác minh (FUTURE).
3. Nút khóa, thông báo: "BLOCKED: quota chưa xác minh." Không tự thay model.
4. Kết quả: không lượt chạy nào được tạo.

### W3. Chuẩn bị và xuất gói (mock đến khi có điều kiện)
1. Admin mở S4. U1 liệt kê điều kiện, đánh dấu cái chưa đạt.
2. Nút "Tạo gói" khóa, liệt kê lý do.
3. Khi đủ điều kiện (FUTURE): xem trước outbound chỉ có allowlist; xuất file; ghi nhận chạy ngoài hệ thống (OPER-EXT).

### W4. Nhập kết quả bị từ chối
1. Người vận hành dán kết quả có `package_id` khớp nhưng một `resolved` tham chiếu quyết định không có trong gói.
2. Nộp → `FLAG_RESOLUTION_INVALID`. Không có D nào được tạo. Thông báo chỉ rõ trường lỗi.

### W5. D2 hợp lệ có cờ
1. Kết quả hợp lệ có `preserved` cho cờ còn lại.
2. D2 được tạo ở `awaiting_admin`, mang cờ.
3. Nút "Chấp nhận" khóa: "Chưa thể duyệt: 1 cờ chưa giải quyết."

### W6. Remediation vòng 3 (chờ D9)
1. Từ D2 có cờ, gói vòng 3 được hiển thị ở trạng thái **FUTURE / chờ D9**, không có hành vi runtime.
2. Nếu D9 chọn remediation: outbound có `preserve_flags`; kết quả phải có disposition cho mọi cờ; thiếu một cờ → từ chối `FLAG_DROPPED`.

### W7. Revalidation và quyết định Admin
1. B9 dùng trong D2 bị rút sau khi tạo D2. D2 không đổi. Banner hiện.
2. Nút B7 khóa đến khi có sự kiện xác nhận lại (cần H2 và chính sách D6).
3. Admin xác nhận lại (BLOCKED đến H2) hoặc từ chối. Mọi quyết định ghi lịch sử.

---

## 13. Phần tử bị chặn bởi quyết định và phụ thuộc

| Phần tử / hành động | Bị chặn bởi | Trạng thái giao diện |
|---|---|---|
| Hiển thị danh tính người duyệt | H2 | BLOCKED, hiện "chưa xác thực" |
| Nút chấp nhận / từ chối / xác nhận lại | H2, B7 (DB/UI), D6 | BLOCKED |
| Lưu gói, sự kiện, lịch sử thật | H1 (schema) | FUTURE |
| Nút xuất outbound | D5 (profile hash), GĐ2 | MOCK/FUTURE |
| Hiển thị tóm tắt hash | D5 | FUTURE |
| Vòng 3 và cờ kế thừa | D9 | FUTURE; không có hành vi runtime |
| Chặn xuất theo chính sách | D8 (ai ghi bản ghi) | BLOCKED |
| Mang keep_flag vào gói | D7 | Mặc định chặn |
| Nháp và đánh giá pilot_free | GĐ1 (interface ổn định), GĐ2, quota xác minh, phê duyệt lượt chạy | FUTURE/BLOCKED |
| Đọc nguồn chỉ đọc | Chưa bị chặn bởi quyết định, nhưng phụ thuộc cổng an toàn khởi động (tránh import ghi DB) | VIEW, chờ triển khai an toàn |
| Phạm vi thuật ngữ đầy đủ | Không có (không tồn tại trong T531) | Không bao giờ hiển thị "đầy đủ" |
| Độ đầy đủ nguồn theo ID | U-5 (chưa đo) | Hiển thị theo từng ID khi đo được; hiện tại chưa khẳng định |
| Quy tắc tự động kiểm | U-6 | Ghi "chưa kiểm tự động" |

---

## 14. Giả định, mâu thuẫn và tự kiểm

**Giả định**
- A1: Chỉ mục Person và API hiện có là điểm vào (đã đọc tĩnh, chưa đối chiếu runtime).
- A2: Người dùng có vai trò được xác thực bởi máy chủ sau H2; trước đó mọi thao tác ghi bị khóa.
- A3: Font Inter và Noto Serif TC có sẵn ở nền giao diện.

**Mâu thuẫn hoặc rủi ro phát hiện**
- M1: Mục "Chạy nháp" trong GUI MVP có thể bị hiểu là hành động có sẵn. Wireframe ghi rõ là FUTURE/BLOCKED.
- M2: Cảnh báo "không thể coi là sẵn sàng" với coverage unverified phải được giữ ở mọi màn hình, kể cả so sánh D1/D2.
- M3: Tên ZenQ dễ nhầm với hệ thống khác; giao diện dùng "Dịch Trường Ngọc Hoa".
- M4: Đường dẫn mobile có nguy cơ ẩn cảnh báo; đặc tả yêu cầu cảnh báo luôn hiển thị ở đầu thẻ.

**Tự kiểm (self-review)**
- [x] Có personas và không có hành động ẩn danh.
- [x] Luồng chính đủ 9 bước, nhãn VIEW/MOCK/BLOCKED/OPER-EXT/FUTURE.
- [x] Có wireframe desktop cho S1, S3, S4, S6/S7, S8 và bản narrow.
- [x] Có đủ trạng thái yêu cầu: partial/unverified, B9 thiếu, keep_flag, chặn xuất, H2, gói prepared/cancelled/rejected, nhập lỗi cấu trúc, cờ chưa giải quyết, B9 rút và revalidation, awaiting_admin, approved/rejected.
- [x] Mỗi hành động có điều kiện máy chủ, kết quả, thông báo.
- [x] Không có hành động chạy CLI, sửa nguồn, gỡ cờ, tự chọn model, tự PASS, hay lộ trường audit.
- [x] Hiển thị escape; outbound theo allowlist.
- [x] Token: Dark Slate, Amber Gold, Inter, Noto Serif TC; có ghi độ tương phản (cần đo lại).
- [x] Accessibility, loading, error, lịch sử được mô tả.
- [x] Phần tử bị chặn được liệt kê, không trình bày như đã triển khai.
- [x] Walkthrough: đọc nguồn, preflight bị chặn, gói/xuất, nhập bị từ chối, D2 có cờ, remediation vòng 3, revalidation và quyết định Admin.
- [ ] Chờ Codex UI QA. Chưa QA-approved.

**Trạng thái:** ĐỀ XUẤT wireframe UX, chờ Codex UI QA. Không triển khai.

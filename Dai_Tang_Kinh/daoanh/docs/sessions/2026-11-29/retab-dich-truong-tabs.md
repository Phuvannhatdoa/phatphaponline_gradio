# Session 2026-11-29 — Đổi thanh tab Dịch Trường theo wireframe

## Phạm vi
- File sửa: `admin/translation_progress.html` (worktree `t50-merge-catalog-tab`).
- Không sửa sandbox, không sửa `app.py`, không đổi `DT_RUN_APPROVED` (vẫn `false`), không gọi model/API ghi.
- Sao lưu trước khi sửa: `E:/qa-tmp/coord/build/translation_progress.before-retab.html`.
- Script patch: `E:/qa-tmp/coord/build/retab.py` (anchor-based, assert từng dòng neo).

## Ánh xạ nhãn
| Cũ | Mới |
|---|---|
| S0 — Tra cứu ID (khối trên thanh tab) | Bỏ. Khối tra cứu thật nằm trong S1 |
| S1 Preflight | S1 Nguồn |
| S2 Chạy nháp | S2 Chạy & lỗi |
| S3 Đánh giá | S3 Thuật ngữ & cờ |
| S4 Song ngữ/thuật ngữ | S4 Gói & outbound |
| S5 Lịch sử bản nháp | S5 Lịch sử artifact |
| S6 Duyệt thuật ngữ + S7 Duyệt bản nháp | S6/S7 Nhập & so sánh |
| S8 Trạng thái 16 mục | S8 Quyết định Admin |
| S9 Xuất/chia sẻ | Bỏ |

## Nội dung từng pane
- S1: khối tra cứu (`dt-lookup-*`) và preflight (`dt-s1`) giữ nguyên; thêm placeholder "chưa triển khai theo wireframe" cho khối nguồn. Iframe mockup bị bỏ.
- S2: khối `dt-s2` (nút Chạy nháp, `dt-run-reason`, `dt-draft-view`) chuyển nguyên từ S1 cũ; thêm placeholder tiến trình và bảng lỗi.
- S3: placeholder; thuật ngữ chưa xác minh/mơ hồ hiện đang nằm trong khối bản nháp của S2.
- S4, S5, S6/S7: placeholder "chưa triển khai theo wireframe".
- S8: khối `dt-approve` (duyệt/từ chối bản nháp, duyệt/rút thuật ngữ, danh sách bản duyệt) chuyển nguyên từ S1 cũ; thêm placeholder cho banner ack và Xác nhận lại.

## Kiểm
- Inline script trích ra và `node --check`: OK.
- Thẻ `<script>` thật: 1 mở, 1 đóng. Chuỗi `<script>` thứ 2 nằm trong comment JS (dòng ~577), có sẵn trước khi sửa.
- Các id/hàm giữ nguyên: dtSwitch, dtRunDraft, dtRevokeById, dtLoadApprovalBlock, dtLoadDraft, dtUpdateRunButton, dt-run-btn, dt-approve, DT_RUN_APPROVED=false.
- Không còn tham chiếu `dt-s0`, `dt-pane-s9`, `iframe` trong file.
- Diff so với bản sao lưu: 27 dòng bỏ, 23 dòng thêm (1498 → 1494 dòng). CRLF giữ nguyên.
- Chưa kiểm trên trình duyệt (không có phiên đăng nhập admin). Cần QA click thật các tab.

## Việc còn lại
- Triển khai thật S3, S4, S5, S6/S7 theo wireframe khi có yêu cầu.
- Banner ack và nút Xác nhận lại (S8) chưa có backend tương ứng trong file này.

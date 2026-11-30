# T531 — Trạng thái GĐ1: PASS ở cấp module

Ngày ghi nhận: 2026-11-28. Admin đồng ý ghi PASS cấp module.

## Phạm vi
- `or_draft_rules.py` (sha256 382ffe06…)
- `tests/test_or_draft_rules.py` (sha256 4bf84353…)
- `app.py` (sha256 6a80064b…) KHÔNG đổi trong GĐ1.

## Bằng chứng
- Tier A (chốt: file test thuần, không import app): `tests/test_or_draft_rules.py` — 73/73 OK, exit 0.
  - Log QA độc lập: `E:\claude-worktrees\t531-qa-evidence-gd1-recheck\tier_a_unittest.log`.
  - Log coordinator: `E:\claude-worktrees\t531-tierA-evidence\pytest.log`.
- QA tĩnh độc lập (worker Quản Sự) xác nhận QA-1..QA-4 đạt ở cấp module.

## Chưa đạt (không thuộc GĐ1)
- **QA-1 runtime**: `app.py:24609` còn gọi `parse_review(text, draft_raw)`, chưa truyền `source_text`. Việc này thuộc GĐ2 và cần Admin cho phép sửa `app.py`.
- **Tier B**: `test_or_trial_person.py`, `test_or_review_person.py` import `app`; chưa có runner cô lập được Admin duyệt.
- **Mockup tĩnh** `admin/dich-truong-ngoc-hoa-wireframe.html`: QA trình duyệt đang chờ phiên Trâu 2; chưa xác định link local.

## Quyết định Admin
- Phê chuẩn các mục "Chưa đạt" ở trên là việc hoãn lại. Chưa sửa `app.py` cho GĐ2 cho đến khi Admin cho phép riêng.
- Mockup tĩnh: QA trình duyệt của phiên Trâu 2 đã xong, 36/36 PASS (không tràn ngang, không lỗi console, không request ra ngoài). Còn mở: file thiếu S2 và S5, S6/S7 gộp chung trong `s67`.
- **Admin chọn cách 2**: chấp nhận mockup là bản tĩnh S1, S3, S4, S6–S8. S2 (chạy nháp) và S5 (lịch sử artifact) để giai đoạn sau, sau khi có GĐ2. Không bổ sung hai màn này bây giờ.
- Chưa xác minh tuyệt đối việc Edge không ghi ổ C.

## Ghi chú
- Chưa commit. Commit chỉ khi Admin yêu cầu.

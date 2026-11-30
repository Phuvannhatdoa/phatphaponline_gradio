# Báo cáo: Di chuyển khối "Điều khiển chạy dịch" lên ngay dưới khối thống kê — tab Dịch ID Person

- Trang: `admin/translation_progress.html`
- Tab: `#tab-person` ("Dịch ID Person")
- Nhánh: `wt/t50-control-block-after-stats` (tạo từ HEAD `truyen-dang-the-pho-clean`,
  commit gốc `9132600f`)
- Worktree: `C:/Users/Nam Thien/.claude/worktrees/t50-control-block-after-stats`
- Lưu ý: KHÔNG dùng nhánh cũ `wt/t50-control-block-reorder` (đặt khối điều khiển lên
  TRÊN thống kê — sai yêu cầu Admin).

## 1. Phạm vi HTML đã xác định (trước khi sửa, theo HEAD `9132600f`)

| Khối | file:dòng (trước khi sửa) |
|---|---|
| `<div id="tab-person">` mở | `admin/translation_progress.html:391` |
| Khối thống kê (`.tiles#person-tiles` + `.bar#ps-bar`) | `admin/translation_progress.html:392-406` |
| Thanh lọc + checkbox (`.toolbar`, `#ps-hide-done`) | `admin/translation_progress.html:408-419` |
| Bảng (`.tbl-wrap table`, `tbody#ps-body`) | `admin/translation_progress.html:421-436` |
| Phân trang (`.pager#ps-pager`) | `admin/translation_progress.html:437` |
| `#ps-job-panel` (trạng thái job đang chạy) | `admin/translation_progress.html:439-456` |
| Khối điều khiển (`.t50-section`, `#ps-limit`/`#ps-skip-done`/`#ps-only-zh`, `psStartTranslation()`/`psLoadStats()`) | `admin/translation_progress.html:458-477` |
| `</div><!-- /tab-person -->` | `admin/translation_progress.html:478` |

## 2. Thay đổi đã thực hiện

Chỉ **cắt-dán nguyên văn** khối điều khiển (dòng 458-477 cũ) lên ngay sau khối
thống kê (ngay sau dòng 406 cũ — sau `.bar#ps-bar`, trước `.toolbar`).

- Không đổi id/class/onclick/text bên trong khối điều khiển.
- Không đụng `#ps-job-panel` — khối này giữ nguyên vị trí tương đối (sau phân trang),
  chỉ còn ngay trước `</div><!-- /tab-person -->` vì khối điều khiển đã rời khỏi chỗ đó.
- Không đụng thanh lọc/checkbox `#ps-hide-done` (phần nhánh `wt/person-card-check-button`
  đang sửa — không động vào).
- Không đụng `#tab-place`.

Thứ tự HTML sau khi sửa (file:dòng mới, cùng file):

| Khối | file:dòng (sau khi sửa) |
|---|---|
| Khối thống kê | 392-406 |
| **Khối điều khiển** (di chuyển tới đây) | **408-427** |
| Thanh lọc + checkbox | 429-440 |
| Bảng | 442-457 |
| Phân trang | 458 |
| `#ps-job-panel` | 460-477 |
| đóng `tab-person` | 478 |

Diff: 1 file, 21 insertions(+), 21 deletions(-) — đúng bằng kích thước khối điều
khiển bị di chuyển (không có dòng thừa/thiếu).

## 3. Kiểm chứng UI thật

- **BEFORE**: mở `http://127.0.0.1:8080/daoanh/admin/translation_progress.html`
  (server `app.py` cây chính đang chạy sẵn), click tab "Dịch ID Person".
  Thứ tự quan sát được: thống kê → thanh lọc "Tất cả/Chờ dịch/…" + checkbox
  "Ẩn ID đã Đủ Trường" → bảng ngay — khối "Điều khiển chạy dịch" không xuất hiện
  trong khung nhìn đầu (nằm ở cuối tab, phải cuộn hết bảng + phân trang + job-panel
  mới thấy).
- **AFTER**: dựng static server tạm (`python -m http.server 8099` trong
  `admin/` của worktree, chỉ phục vụ file tĩnh — không chạm cổng 5000/5001/8080
  đang chạy của cây chính), mở `http://127.0.0.1:8099/translation_progress.html`,
  click tab "Dịch ID Person". Quan sát (accessibility tree + screenshot):
  thống kê → **"Điều khiển chạy dịch"** (Giới hạn số ID / 2 checkbox / nút
  "▶ Bắt đầu dịch" / "Làm mới thống kê") → thanh lọc + checkbox "Ẩn ID đã Đủ Trường"
  → bảng. Đúng thứ tự Admin yêu cầu.
- Tương tác thật: click checkbox `#ps-skip-done` (không phải nút chạy) — xác nhận
  bằng `document.getElementById('ps-skip-done').checked` chuyển `true → false`,
  rồi click lại để trả về `true`. Checkbox/nút vẫn hiện đúng và phản hồi click thật
  (không inject JS để giả lập done).
- KHÔNG bấm "▶ Bắt đầu dịch" / "Dịch lại" / "Check Bản Dịch". KHÔNG gọi model thật.
- Lỗi JSON hiển thị trên trang AFTER ("Lỗi tải thống kê… not valid JSON") là do
  server tĩnh tạm không có API backend — không liên quan đến thay đổi vị trí HTML,
  chỉ xảy ra vì môi trường kiểm layout không chạy Flask đầy đủ.
- Tab `#tab-place` không bị đụng tới (không có trong diff).

## 4. File đã đổi

- `admin/translation_progress.html` (trong worktree
  `C:/Users/Nam Thien/.claude/worktrees/t50-control-block-after-stats/Dai_Tang_Kinh/daoanh/admin/translation_progress.html`)

## 5. Trạng thái commit — BLOCKER

Thay đổi đã **stage** (`git add`) trong worktree nhưng **chưa commit được**:
lệnh `git commit` trong phiên subagent này bị hệ thống permission từ chối
("Permission to use Bash with command … has been denied") — không phải lỗi git.
`git status` xác nhận thay đổi vẫn còn nguyên trong worktree (`M admin/translation_progress.html`),
chưa mất dữ liệu. Cần Admin hoặc phiên có quyền tương tác chạy:

```powershell
cd "C:/Users/Nam Thien/.claude/worktrees/t50-control-block-after-stats/Dai_Tang_Kinh/daoanh"
git commit -m "fix(translation_progress): di chuyen khoi Dieu khien chay dich len ngay duoi thong ke (tab Person)"
```

rồi tích hợp qua `scripts/wt_integrate.py` sau khi Admin đồng ý — Claude không tự merge.

# Headroom — nén ngữ cảnh khi chạy Claude Code

Tài liệu này hướng dẫn dùng [Headroom](https://github.com/headroomlabs-ai/headroom) (Apache-2.0, bản quyền Headroom Contributors) cùng với Claude Code trên máy dev của Đạo Ảnh.

Headroom không thay đổi code của app. Nó là công cụ chạy bên ngoài, bọc lệnh `claude` và nén nội dung (kết quả lệnh, log, file, lịch sử hội thoại) trước khi gửi tới Claude để giảm số token dùng.

## Cài đặt (một lần)

Yêu cầu Python 3.11 trở lên. Chạy trong PowerShell:

```powershell
pip install "headroom-ai[all]"
```

Gói npm `headroom-ai` chỉ là thư viện, không cung cấp lệnh `headroom`. Không dùng cho mục đích này.

## Tắt telemetry trước khi dùng (khuyến nghị cho dự án này)

Headroom bật sẵn một beacon ẩn danh (gửi tỷ lệ nén, bộ đếm, tên provider/model, OS/kiến trúc) và kiểm tra cập nhật trên PyPI mỗi ngày. Nội dung prompt, file, code và đường dẫn không được gửi đi, nhưng để chắc chắn với dữ liệu kinh văn và dự án nội bộ, nên tắt các mục này trong phiên PowerShell:

```powershell
$env:HEADROOM_BEACON = "off"
$env:HEADROOM_TELEMETRY = "off"
$env:HEADROOM_UPDATE_CHECK = "off"
```

Muốn cấm hẳn mọi kết nối mạng không cần thiết, dùng thêm:

```powershell
$env:HEADROOM_OFFLINE = "1"
```

Lưu ý: lần đầu dùng tính năng nén có thể tải model Kompress-v2-base từ huggingface.co. Tắt `HEADROOM_OFFLINE` nếu cần tải model.

## Chạy cùng Claude Code

Từ thư mục dự án (`daoanh`), sau khi đã đặt các biến ở trên:

```powershell
headroom wrap claude
```

Lệnh này khởi động một proxy cục bộ chỉ tồn tại trong phiên, rồi mở Claude Code đi qua proxy đó. Khi thoát Claude Code, proxy tự dừng.

Gỡ bọc khi cần: `headroom unwrap claude`.

## Các tùy chọn không bật mặc định

- `--memory`, `--code-graph`, `--tool-search`: bật thêm tính năng bộ nhớ và đồ thị mã. Chưa dùng trong dự án này.
- `--code-memory serena`: đăng ký MCP server Serena vào `~/.claude.json` (phạm vi local). Không dùng trừ khi có duyệt riêng.
- `--1m`: đặt cửa sổ ngữ cảnh 1M token. Chỉ bật khi model hỗ trợ.
- `HEADROOM_OUTPUT_SHAPER=1`: điều chỉnh độ dài đầu ra. Mặc định tắt.

## Lưu trữ trên máy

- CCR lưu nội dung gốc đã nén trong bộ nhớ cục bộ, có TTL. Không đồng bộ lên dịch vụ nào.
- `headroom learn` có thể ghi `CLAUDE.local.md` hoặc `AGENTS.md`. Chỉ chạy khi bạn chủ động gọi lệnh.
- Không đưa API key vào file trong repo. Headroom không cần key riêng; nó dùng chính phiên Claude Code bạn đăng nhập hoặc cấu hình sẵn.

## Kiểm tra sau khi cài

1. `headroom --help` chạy được.
2. Mở `headroom wrap claude`, gõ `/status` trong Claude Code. Phải thấy base URL trỏ tới proxy cục bộ, không phải dịch vụ bên ngoài.
3. Thoát và chạy `headroom unwrap claude` nếu cần.

## Nguồn

- README: https://github.com/headroomlabs-ai/headroom
- Giấy phép: Apache-2.0 (file LICENSE trong repo)

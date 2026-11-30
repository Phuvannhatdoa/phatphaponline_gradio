#!/usr/bin/env bash
# Áp đổi slug Liễu Quán trong nguồn TTL (cây chính, data/ttl KHÔNG nằm trong git).
# Chạy bằng tay từ cây chính, hoặc Admin duyệt để điều phối áp dụng.
# Tạo sau khi hook chặn ghi cây chính từ worktree (2026-11-12).
set -e
cd "E:/Backup 2025/QuaiTieuTu/Anan Son/phatphaponline_gradio/truyenthua/visjs-app/Dai_Tang_Kinh/daoanh"
SRC="data/ttl/TS-Lieu-Quan-Thiet-Duyet.ttl"
# 1) Kiểm tra nội dung gốc khớp bản sao lưu trong worktree
diff -q "$SRC" "C:/Users/Nam Thien/.claude/worktrees/lineage-22-layout2/Dai_Tang_Kinh/daoanh/docs/sessions/2026-11-12/TS-Lieu-Quan-Thiet-Duyet.before.ttl" \
  || { echo "DỪNG: file TTL đã khác bản sao lưu"; exit 1; }
# 2) Đổi URI (kể cả birth/death event) và nhãn
sed -i 's/thiet_duyet_lieu_quan/thiet_dieu_lieu_quan/g; s/Thiệt Duyệt Liễu Quán/Thiệt Diệu Liễu Quán/g' "$SRC"
# 3) Kiểm tra: không còn slug/nhãn cũ
if grep -q "thiet_duyet\|Thiệt Duyệt" "$SRC"; then echo "LỖI: còn slug cũ"; exit 1; fi
grep -n "thiet_dieu\|Thiệt Diệu" "$SRC"
echo "OK: đã đổi slug TTL"

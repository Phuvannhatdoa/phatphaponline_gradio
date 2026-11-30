#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BUG-059 Phien 6 (2026-11-21, Admin duyet) -- doi slug noi bo trong
lineage_founders.khai_to_id sang ID DILA thuc (A-number), CHI cho cac dong
da xac minh RO RANG qua Han tu (name_zh/alt_names mot nguoi duy nhat khop).
KHONG tu suy theo ten Viet (da gap nhieu truong hop trung ten Viet nhung Han
tu khac han, xem bao cao).

14/18 dong da xac minh (xem docs/bugs.md muc "BUG-059 - Phien 6" de biet full
alt_name/Han tu dung lam bang chung cho tung dong). 4 dong con lai (va rieng
dong "thich_ca_mau_ni_phat" ngoai pham vi 18) KHONG sua, liet ket o AMBIGUOUS
de Admin quyet.

Usage:
  python -X utf8 scripts/t059_fix_lineage_founders_khai_to_id.py --dry-run
  python -X utf8 scripts/t059_fix_lineage_founders_khai_to_id.py --apply
  python -X utf8 scripts/t059_fix_lineage_founders_khai_to_id.py --revert
"""
import argparse, datetime, os, shutil, sqlite3, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"E:\Backup 2025\QuaiTieuTu\Anan Son\phatphaponline_gradio\truyenthua\visjs-app"
DAO = os.path.join(BASE, "Dai_Tang_Kinh", "daoanh")
DB = os.path.join(DAO, "data", "lineage.db")
BACKUP_DIR = os.path.join(DAO, "data", "backups")
BATCH_ID = "T059-BUG059-lineage-founders-20261121"

# (lineage_founders.id, slug_old, dila_id_new, han_tu_khop, nguon_xac_minh)
CONFIRMED = [
    (36, "ma_ha_ca_diep", "A002188", "摩訶迦葉", "name_zh KHỚP ĐÚNG 4 chữ (Ma Ha Ca Diếp)"),
    (37, "dao_xuoc", "A001547", "道綽", "name_zh KHỚP ĐÚNG (Đạo Xước); A017416 cùng name_vi nhưng name_zh=僧衍 KHÔNG liên quan — loại"),
    (39, "bo_tat_long_tho", "A001482", "龍樹", "name_zh KHỚP ĐÚNG (Long Thọ = Nagarjuna); A046539 name_zh=隆壽 khác hẳn — loại"),
    (40, "cuu_ma_la_da", "A002857", "鳩摩羅多", "name_zh KHỚP ĐÚNG 4 chữ (Kumaralata, khác A001583 鳩摩羅什=Kumarajiva — người khác, khác tên)"),
    (41, "bo_de_dat_ma", "A001361", "菩提達磨", "name_vi='Bồ Đề Đạt Ma' khớp đúng full; alt_names có 菩提達摩/達摩祖師/禪宗初祖 (Sơ Tổ Thiền) xác nhận đây là Bồ Đề Đạt Ma"),
    (42, "dai_giam_hue_nang", "A001719", "惠能", "đã xác minh kỹ ở BUG-059 Phiên 1-5 (alt_name 大鑑慧能 → Đại Giám Huệ Năng)"),
    (43, "ngoc_tuyen_than_tu", "A009582", "神秀", "name_zh KHỚP ĐÚNG, duy nhất 1 ứng viên"),
    (44, "ha_trach_than_hoi", "A005612", "神會", "alt_names có 荷澤神會/荷澤大師/荷澤會 (Hà Trạch) xác nhận; A010304 alt=淨眾神會 (Tịnh Chúng, người khác) — loại"),
    (45, "quy_son_linh_huu", "A001984", "靈祐", "people.name_vi đã là full 'Quy Sơn Linh Hựu'; alt_names có 溈山靈祐/潙山靈祐 xác nhận"),
    (46, "lam_te_nghia_huyen", "A003627", "義玄", "alt_names có 臨濟義玄/臨濟玄 (Lâm Tế) xác nhận — ĐÂY LÀ ID ĐÚNG, KHÁC A032162 (alt_names rỗng, nghi vấn BUG-038 cũ)"),
    (47, "duong_ky_phuong_hoi", "A004146", "方會", "alt_names có 楊岐方會/楊岐/楊岐會 (Dương Kỳ) xác nhận; A033936 alt=眉山方會 (Mi Sơn, người khác) — loại"),
    (48, "hoang_long_hue_nam", "A003921", "慧南", "Admin xác nhận trực tiếp (task BUG-059 mục 4); alt_names có 黃龍慧南/黃龍南/黃龍 (Hoàng Long) xác nhận"),
    (55, "van_mon_van_yen", "A003703", "文偃", "alt_names có 雲門文偃/雲門 (Vân Môn) xác nhận"),
    (56, "phap_nhan_van_ich", "A000174", "文益", "alt_names có 法眼文益/大法眼/法眼禪師 (Pháp Nhãn) xác nhận; A008986 alt=栯堂文益 (Dữu Đường, người khác) — loại"),
]

# Khong sua — thieu bang chung Han tu ro rang (bao cao chi tiet trong bugs.md)
AMBIGUOUS = [
    (35, "thich_ca_mau_ni_phat", "Thích Ca Mâu Ni Phật là Đức Phật lịch sử — ngoài phạm vi 18 dòng Admin nêu, DILA (tư liệu tăng sử Chan/Thiền) nhiều khả năng không có hồ sơ riêng cho chính Đức Phật — cần Admin xác nhận có tồn tại ID DILA hay giữ slug."),
    (38, "nguu_dau_tri_nham", "2 ứng viên cùng name_zh=智巖ự (A026070 alt=天台智巖 Thiên Thai; A030497 alt=光顯智巖 Quang Hiển) — KHÔNG ứng viên nào có alt_name '牛頭'(Ngưu Đầu) để xác nhận — mơ hồ, không đoán."),
    (50, "minh_hai_phap_bao", "Chỉ tìm được 6 người cùng name_zh=法寶 (Pháp Bảo — tên pháp danh rất phổ biến), không ai có bối cảnh Việt Nam/alt_name liên quan 'Minh Hải' — khả năng cao vị tổ Lâm Tế Chúc Thánh Việt Nam này KHÔNG có hồ sơ trong DILA (dữ liệu DILA chủ yếu Hoa lục/Đài Loan)."),
    (51, "thiet_dieu_lieu_quan", "3 ứng viên gần giống (A006781/A031012/A042256, đều '實妙'=Thực/Thiệt Diệu) nhưng KHÔNG ai có phần '了觀'(Liễu Quán) trong name_zh/alt_names — khả năng cao vị tổ Lâm Tế Liễu Quán Việt Nam này KHÔNG có hồ sơ trong DILA."),
    (54, "dong_son_luong_gioi", "Chỉ 1 ứng viên A043800 (name_zh=良玠, core 'Lương Giới' khớp) nhưng alt_names CHỈ có '伐石良玠' (Phạt Thạch), KHÔNG có '洞山'(Động Sơn) để xác nhận chắc chắn — ứng viên duy nhất nhưng CHƯA xác minh đủ, cần Admin quyết có chấp nhận hay không."),
]


def open_db(readonly=False):
    if readonly:
        return sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    return sqlite3.connect(DB)


def dry_run():
    conn = open_db(True)
    print("=== DRY-RUN T059 (BUG-059) — lineage_founders.khai_to_id ===")
    print()
    print("--- 14 dòng SẼ ĐỔI (đã xác minh Hán tự) ---")
    for row_id, slug, new_id, han, note in CONFIRMED:
        cur = conn.execute("SELECT khai_to_id, khai_to_name_vi FROM lineage_founders WHERE id=?", (row_id,)).fetchone()
        prow = conn.execute("SELECT name_zh, name_vi FROM people WHERE id=?", (new_id,)).fetchone()
        print(f"  id={row_id:>3} {slug:<22} '{cur[0] if cur else '?'}' -> '{new_id}' "
              f"(people: {prow}) | mốc: {note[:60]}...")
    print()
    print("--- 4 dòng KHÔNG đổi (mơ hồ / không đủ bằng chứng) ---")
    for row_id, slug, note in AMBIGUOUS:
        cur = conn.execute("SELECT khai_to_id FROM lineage_founders WHERE id=?", (row_id,)).fetchone()
        print(f"  id={row_id:>3} {slug:<22} giữ '{cur[0] if cur else '?'}' — {note}")
    conn.close()
    print()
    print("DRY-RUN xong. Chưa ghi DB.")


def apply():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = os.path.join(BACKUP_DIR, "lineage_t059_founders_%s.db" % ts)
    print("BACKUP:", bkp)
    shutil.copy2(DB, bkp)
    print("  size:", os.path.getsize(bkp))

    conn = open_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS lineage_founders_khai_to_id_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lineage_founders_id INTEGER NOT NULL,
        slug_old TEXT,
        dila_id_new TEXT,
        reason TEXT,
        batch_id TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")

    changed = 0
    for row_id, slug, new_id, han, note in CONFIRMED:
        cur = conn.execute(
            "UPDATE lineage_founders SET khai_to_id=? WHERE id=? AND khai_to_id=?",
            (new_id, row_id, slug))
        if cur.rowcount:
            changed += 1
            conn.execute(
                "INSERT INTO lineage_founders_khai_to_id_history "
                "(lineage_founders_id, slug_old, dila_id_new, reason, batch_id) VALUES (?,?,?,?,?)",
                (row_id, slug, new_id, note, BATCH_ID))
        else:
            got = conn.execute("SELECT khai_to_id FROM lineage_founders WHERE id=?", (row_id,)).fetchone()
            print(f"  BỎ QUA id={row_id} ({slug}): khai_to_id hiện tại={got} khác slug dự kiến — không ghi đè.")
    print("UPDATE lineage_founders:", changed, "/", len(CONFIRMED))

    conn.commit()
    conn.close()
    print()
    print("APPLY xong. Batch:", BATCH_ID)
    print("Rollback: python -X utf8 scripts/t059_fix_lineage_founders_khai_to_id.py --revert")
    print("Backup:", bkp)


def revert():
    conn = open_db()
    rows = conn.execute(
        "SELECT lineage_founders_id, slug_old, dila_id_new FROM lineage_founders_khai_to_id_history WHERE batch_id=?",
        (BATCH_ID,)).fetchall()
    print("=== REVERT batch", BATCH_ID, "===")
    print("số dòng lịch sử:", len(rows))
    for row_id, slug, new_id in rows:
        cur = conn.execute(
            "UPDATE lineage_founders SET khai_to_id=? WHERE id=? AND khai_to_id=?",
            (slug, row_id, new_id))
        print("  khôi phục id=", row_id, ":", cur.rowcount, "dòng")
    conn.execute("DELETE FROM lineage_founders_khai_to_id_history WHERE batch_id=?", (BATCH_ID,))
    conn.commit()
    conn.close()
    print("REVERT xong.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()
    if a.dry_run:
        dry_run()
    elif a.apply:
        apply()
    elif a.revert:
        revert()
    else:
        ap.print_help()

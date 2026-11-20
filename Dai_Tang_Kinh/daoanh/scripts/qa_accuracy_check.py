"""QA độ chính xác: đối chiếu MỘT nhân vật DILA giữa DB hệ thống, API website và trang DILA gốc.

Usage (chạy từ thư mục daoanh/):
  python -X utf8 scripts/qa_accuracy_check.py                # chọn ngẫu nhiên ID chưa kiểm
  python -X utf8 scripts/qa_accuracy_check.py --id A000294   # kiểm đúng ID này

Nguồn so sánh:
  1. DB  : data/lineage.db, bảng `people` (mở chế độ chỉ đọc, mode=ro)
  2. Web : API website  {API}/api/person/<ID>/profile  (đây là dữ liệu trang web hiển thị)
  3. DILA: https://authority.dila.edu.tw/person/search.php?aid=<ID>  (nguồn gốc)

Kết quả: DONE / SAI / CẦN XÁC NHẬN / CHƯA KIỂM ĐƯỢC
  - DONE: mọi trường đối chiếu được đều khớp DB, web và DILA.
  - SAI: có ít nhất một trường lệch (kèm link hệ thống và link DILA để sửa).
  - CẦN XÁC NHẬN: không có lỗi nhưng có trường DILA không cung cấp (ví dụ phái) hoặc quan hệ thừa.
  - CHƯA KIỂM ĐƯỢC: không tải được DILA. Không bao giờ ghi DONE trong trường hợp này.

Đầu ra:
  docs/qa_reports/accuracy/<YYYY-MM-DD>_<ID>.md và .json
  docs/qa_reports/accuracy/accuracy_check_log.jsonl (thêm một dòng mỗi lần chạy)
Script KHÔNG ghi DB, KHÔNG sửa code.
"""
import argparse
import html
import json
import os
import random
import re
import sqlite3
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
DAOANH = HERE.parent
# Worktree không có thư mục data/ (gitignore). Dùng DB của cây chính nếu không có ở đây.
MAIN_DAOANH = Path(os.environ.get(
    "DAOANH_MAIN",
    "E:/Backup 2025/QuaiTieuTu/Anan Son/phatphaponline_gradio/truyenthua/visjs-app/Dai_Tang_Kinh/daoanh"))
API = os.environ.get("DAOANH_API", "http://127.0.0.1:8080/daoanh")
DILA_URL = "https://authority.dila.edu.tw/person/search.php?aid={}"
REPORT_DIR = DAOANH / "docs" / "qa_reports" / "accuracy"
LOG_FILE = REPORT_DIR / "accuracy_check_log.jsonl"
UA = "Mozilla/5.0 (QA accuracy check; read-only)"


# ---------- Tải dữ liệu ----------

def find_db():
    for p in (DAOANH / "data" / "lineage.db", MAIN_DAOANH / "data" / "lineage.db"):
        if p.exists():
            return p
    raise SystemExit("Không tìm thấy data/lineage.db (ở worktree lẫn cây chính).")


def fetch_text(url):
    """Tải trang. Thử urllib trước, lỗi thì dùng curl. Trả None nếu không tải được."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception:
        pass
    try:
        out = subprocess.run(["curl", "-s", "-m", "30", "-A", UA, url],
                             capture_output=True, timeout=60)
        text = out.stdout.decode("utf-8", errors="replace")
        return text if text.strip() else None
    except Exception:
        return None


def fetch_json(url):
    txt = fetch_text(url)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except ValueError:
        return None


def db_person(con, pid):
    con.row_factory = sqlite3.Row
    r = con.execute("SELECT * FROM people WHERE id = ?", (pid,)).fetchone()
    return dict(r) if r else None


def pick_id(con, pid_arg):
    if pid_arg:
        return pid_arg.strip()
    ids = [r[0] for r in con.execute(
        "SELECT id FROM people WHERE source_origin = 'DILA' AND id LIKE 'A%'")]
    checked = set()
    if LOG_FILE.exists():
        for line in LOG_FILE.read_text(encoding="utf-8").splitlines():
            try:
                checked.add(json.loads(line)["id"])
            except (ValueError, KeyError):
                continue
    pool = [i for i in ids if i not in checked] or ids  # hết vòng thì bắt đầu lại
    return random.choice(pool)


# ---------- Phân tích trang DILA ----------

def html_lines(s):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", "\n", s))
    return [l.strip() for l in s.split("\n") if l.strip()]


def value_after(lines, label):
    """Trả dòng ngay sau dòng chứa nhãn (ví dụ '生年 Birth')."""
    for i, l in enumerate(lines):
        if label in l and i + 1 < len(lines):
            return lines[i + 1]
    return None


def ce_year(s):
    m = re.search(r"([+-])(\d{4})", s or "")
    if not m:
        return None
    y = int(m.group(2))
    return y if m.group(1) == "+" else -y


def section(lines, start_label, stop_labels):
    """Các dòng nằm giữa nhãn bắt đầu và một trong các nhãn kết thúc."""
    out, on = [], False
    for l in lines:
        if not on:
            if start_label in l:
                on = True
            continue
        if any(s in l for s in stop_labels):
            break
        out.append(l)
    return out


def parse_dila(text):
    lines = html_lines(text)
    d = {}
    # Tên nằm ngay sau nhãn "說明". Có năm thì in "玄奘(", không có thì in tên trơn.
    d["name_zh"] = None
    if "說明" in lines:
        cand = lines[lines.index("說明") + 1].rstrip("(").strip()
        if re.fullmatch(r"[一-鿿·]{1,8}", cand):
            d["name_zh"] = cand
    if d["name_zh"] is None:
        d["name_zh"] = next((l.rstrip("(") for l in lines if re.fullmatch(r"[\u4e00-\u9fff·]{1,8}\(", l)), None)
    d["birth_year"] = ce_year(value_after(lines, "生年 Birth"))
    d["death_year"] = ce_year(value_after(lines, "卒年 Death"))
    dyn = value_after(lines, "朝代 Dynasty")
    d["dynasty"] = dyn.split(";")[0].strip() if dyn else None
    notes = value_after(lines, "註解(精簡)")
    d["bio_head"] = notes or ""
    pl = value_after(lines, "籍貫 From")
    m = re.search(r"PL\d+", pl or "")
    d["place_id"] = m.group(0) if m else None
    stop = ["[弟子]", "消歧義", "SameAs"]
    d["teachers"] = [l for l in section(lines, "[老師]", stop)
                     if re.fullmatch(r"[\u4e00-\u9fff]{2,6}", l)]
    d["students"] = [l for l in section(lines, "[弟子]", ["消歧義", "SameAs"])
                     if re.fullmatch(r"[\u4e00-\u9fff]{2,6}", l)]
    return d


# ---------- So sánh ----------

def cmp_field(items, field, db, api, dila, label_dila=""):
    """Trường có trên DILA: khớp khi DB = DILA và web = DB."""
    if dila is None:
        # DILA không ghi trường này. Nếu hệ thống cũng trống thì khớp, còn có dữ liệu thì cần xem.
        empty = lambda v: v in (None, "", [])
        if empty(db) and empty(api):
            items.append(dict(field=field, db=db, api=api, dila=None,
                              status="ĐÚNG", note="DILA không ghi; hệ thống cũng trống"))
        else:
            items.append(dict(field=field, db=db, api=api, dila=None,
                              status="CẦN XÁC NHẬN", note="DILA không ghi nhưng hệ thống có giá trị"))
        return
    ok = str(db) == str(dila) and (api is None or str(api) == str(db))
    note = ""
    if str(db) != str(dila):
        note = "DB lệch DILA"
    elif api is not None and str(api) != str(db):
        note = "Website lệch DB"
    items.append(dict(field=field, db=db, api=api, dila=dila,
                      status="ĐÚNG" if ok else "SAI", note=note))


def compare(pid, row, api, d):
    items = []
    api_p = (api or {}).get("profile") or {}
    cmp_field(items, "Tên Hán (name_zh)", row.get("name_zh") if row else None,
              api_p.get("name_zh"), d.get("name_zh"))
    cmp_field(items, "Triều đại (dynasty)", row.get("dynasty") if row else None,
              api_p.get("dynasty"), d.get("dynasty"))
    cmp_field(items, "Năm sinh (birth_year)",
              _int(row.get("birth_year")) if row else None,
              _int(api_p.get("birth_year")), d.get("birth_year"))
    cmp_field(items, "Năm mất (death_year)",
              _int(row.get("death_year")) if row else None,
              _int(api_p.get("death_year")), d.get("death_year"))

    # Nơi sinh/quán: mã PL của DILA phải có trong danh sách địa điểm của website
    api_places = {p.get("place_id") for p in (api or {}).get("places", [])}
    if d.get("place_id") is None:
        has_web = bool(api_places - {None})
        items.append(dict(field="Quán/nơi sinh (PL)", db=None,
                          api=sorted(p for p in api_places if p) or None, dila=None,
                          status="CẦN XÁC NHẬN" if has_web else "ĐÚNG",
                          note="DILA không ghi mã PL; hệ thống có địa điểm" if has_web
                          else "DILA và hệ thống đều không có địa điểm"))
    else:
        ok = d["place_id"] in api_places
        items.append(dict(field="Quán/nơi sinh (PL)", db=None,
                          api=sorted(p for p in api_places if p)[:5], dila=d["place_id"],
                          status="ĐÚNG" if ok else "SAI",
                          note="" if ok else "Website không có địa điểm này"))

    # Thầy và học trò
    lin = (api or {}).get("lineage") or {}
    api_t = [t.get("label") for t in lin.get("teachers", [])]
    api_s = [s.get("label") for s in lin.get("students", [])]
    for kind, dl, al in (("Thầy (teachers)", d.get("teachers", []), api_t),
                         ("Học trò (students)", d.get("students", []), api_s)):
        # Bỏ tiền tố 釋 (tăng sĩ) khi so sánh: 釋順璟 và 順璟 là cùng một người
        def norm(x):
            return x[1:] if x and x.startswith("釋") else x
        al = [x for x in al if x]
        dl_n = [norm(x) for x in dl]
        al_n = [norm(x) for x in al]
        missing = [x for x, n in zip(dl, dl_n) if n not in al_n]   # DILA có, hệ thống thiếu → SAI
        extra = [x for x, n in zip(al, al_n) if n not in dl_n]     # hệ thống có, DILA không có → cần xác nhận
        if missing:
            status, note = "SAI", f"Thiếu so với DILA: {', '.join(missing)}"
        elif extra:
            status, note = "CẦN XÁC NHẬN", f"Thừa so với DILA: {', '.join(extra)}"
        else:
            status, note = "ĐÚNG", ""
        if extra and missing:
            note += f" | Thừa so với DILA: {', '.join(extra)}"
        items.append(dict(field=kind, db=None, api=al, dila=dl, status=status, note=note))

    # Tiểu sử: đầu ghi chú DILA phải có trong bio của hệ thống
    db_bio = (row or {}).get("bio") or ""
    api_bio = api_p.get("bio") or ""
    head = d.get("bio_head", "")[:12]
    if not head:
        items.append(dict(field="Tiểu sử (bio)", db=db_bio[:30], api=api_bio[:30] or None,
                          dila=None, status="CHƯA KIỂM ĐƯỢC", note="DILA không có ghi chú"))
    else:
        db_ok = db_bio.startswith(head)
        api_ok = api_bio.startswith(head)
        ok = db_ok and api_ok
        if ok:
            note = ""
        elif not db_ok:
            note = "DB: mở đầu tiểu sử không khớp DILA"
        else:
            note = "Website: mở đầu tiểu sử không khớp DILA"
        items.append(dict(field="Tiểu sử (bio, 12 ký tự đầu)", db=db_bio[:30],
                          api=api_bio[:30] or None, dila=head,
                          status="ĐÚNG" if ok else "SAI", note=note))

    # Phái: DILA không ghi trường này → không tự kết luận đúng/sai
    items.append(dict(field="Phái (sect)", db=(row or {}).get("sect"),
                      api=api_p.get("sect"), dila=None, status="KHÔNG CÓ TRÊN DILA",
                      note="DILA không có trường phái, cần admin xác nhận"))
    return items


def _int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def verdict_of(items):
    st = {i["status"] for i in items}
    if "SAI" in st:
        return "SAI"
    if "CHƯA KIỂM ĐƯỢC" in st:
        return "CHƯA KIỂM ĐƯỢC"
    if st & {"CẦN XÁC NHẬN", "KHÔNG CÓ TRÊN DILA"}:
        return "CẦN XÁC NHẬN"
    return "DONE"


# ---------- Báo cáo ----------

def fmt(v):
    if v is None:
        return "—"
    if isinstance(v, list):
        return ", ".join(map(str, v)) if v else "(rỗng)"
    return str(v).replace("|", "\\|")


def write_report(pid, verdict, items, row, api_ok, dila_ok, today):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"{today}_{pid}"
    site_api = f"{API}/api/person/{pid}/profile"
    site_page = f"http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus={pid}"
    dila_page = DILA_URL.format(pid)
    lines = [
        f"# Kiểm độ chính xác: {pid} ({(row or {}).get('name_vi') or 'không có trong DB'})",
        "",
        f"**Ngày:** {today}  ",
        f"**Kết luận:** {verdict}  ",
        f"**Nguồn:** DB `people` (chỉ đọc) · API website · DILA `{dila_page}`  ",
        f"**Trang hệ thống:** {site_page}  ",
        f"**API hệ thống:** {site_api}  ",
        f"**DILA `api` đọc được:** {api_ok} · **DILA đọc được:** {dila_ok}",
        "",
        "| Trường | DB | Website (API) | DILA | Trạng thái | Ghi chú |",
        "|---|---|---|---|---|---|",
    ]
    for i in items:
        lines.append(f"| {i['field']} | {fmt(i['db'])} | {fmt(i['api'])} | {fmt(i['dila'])} | "
                     f"{i['status']} | {i['note'] or ''} |")
    bad = [i for i in items if i["status"] in ("SAI", "CẦN XÁC NHẬN", "CHƯA KIỂM ĐƯỢC")]
    if bad:
        lines += ["", "## Chỗ hệ thống trả về sai / cần xem"]
        for n, i in enumerate(bad, 1):
            lines.append(f"{n}. **{i['field']}** — {i['status']}. {i['note']}  ")
            lines.append(f"   - Web: {site_page}  ")
            lines.append(f"   - API: {site_api}  ")
            lines.append(f"   - Đối chiếu DILA: {dila_page}")
    (REPORT_DIR / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = {"id": pid, "date": today, "verdict": verdict,
               "items": items, "site_api": site_api, "site_page": site_page, "dila": dila_page}
    (REPORT_DIR / f"{stem}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": pid, "date": today, "verdict": verdict,
                            "sai": sum(1 for i in items if i["status"] == "SAI")},
                           ensure_ascii=False) + "\n")
    return REPORT_DIR / f"{stem}.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", help="ID DILA cần kiểm, ví dụ A000294")
    args = ap.parse_args()

    db = find_db()
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    pid = pick_id(con, args.id)
    print(f"ID được kiểm: {pid}")

    row = db_person(con, pid)
    api = fetch_json(f"{API}/api/person/{pid}/profile")
    dila_text = fetch_text(DILA_URL.format(pid))
    today = date.today().isoformat()

    if row is None:
        items = [dict(field="Có trong DB", db="không", api=None, dila=None,
                      status="SAI", note="ID không có trong bảng people")]
        verdict = "SAI"
        d = None
    elif not dila_text:
        items = []
        verdict = "CHƯA KIỂM ĐƯỢC"
        d = None
    else:
        d = parse_dila(dila_text)
        items = compare(pid, row, api, d)
        verdict = verdict_of(items)

    path = write_report(pid, verdict, items, row, api is not None,
                        d is not None, today)
    print(f"KẾT LUẬN: {verdict}")
    print(f"Báo cáo: {path}")
    for i in items:
        if i["status"] != "ĐÚNG":
            print(f"  - {i['field']}: {i['status']} | {i['note']}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # thông báo lỗi tiếng Việt, không để traceback thô
        print(f"Lỗi khi chạy kiểm tra: {e}")
        sys.exit(1)

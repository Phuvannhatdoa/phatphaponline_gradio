# BUG-060 — 🔱 + tên đậm cho Khai Tổ trong quicklist "Pháp hệ"

**Ngày:** 2026-11-21
**Worktree:** `wt/bugs` (`C:\Users\Nam Thien\.claude\worktrees\bugs\Dai_Tang_Kinh\daoanh`)
**Môi trường kiểm:** cổng 8083 (frontend worktree, `local_gateway.py` trỏ API 5012) + API 5012
(`app.py` worktree trỏ `DB_PATH` sang DB thật của cây chính — xem launcher
`run_wt_app_5012.py`/`gateway_wt_8083.py` trong scratchpad phiên trước).
**Trạng thái:** 🔧 ĐÃ CODE PHẦN FRONTEND (places.html) — **BỊ CHẶN bởi 1 API thiếu field**
(xem mục 3). **CHƯA browser-verify được hiệu ứng hình ảnh đầy đủ** (vì field còn thiếu),
đã verify KHÔNG REGRESSION. **CHƯA commit, CHƯA tích hợp, CHƯA ghi DB, CHƯA Admin xác nhận DONE.**

---

## 1. Yêu cầu Admin

Case: `places.html?mode=lineage&focus=A020585&lm=tree` — panel "Truyền Thừa Thiền Tông ·
Đời thứ 47" / "Truyền Thừa Lâm Tế Tông · Đời thứ 10", quicklist "Pháp hệ" bên trái hiện
chuỗi "🔱" (dòng riêng) → "Đời thứ 33 - Huệ Năng" → "Đời thứ 34 - Hoài Nhượng" → …

Admin muốn: vị là **Khai Tổ của một dòng thiền** phải có 🔱 + tên in đậm, theo đúng định
dạng dòng "Đời thứ 33 - Huệ Năng" hiện tại. Admin nêu 2 ví dụ cụ thể: "Đời thứ 38 - Nghĩa
Huyền" (Khai Tổ Lâm Tế) và "Đời thứ 45 - Huệ Nam" (Khai Tổ dòng khác — Hoàng Long). Cũng
hỏi vì sao 2 tên này chưa đủ 4 chữ.

---

## 2. Nguồn danh sách Khai Tổ trong hệ thống

Bảng **`lineage_founders`** trong `data/lineage.db` (DB PTDA, không phải raw DILA/Marcus/TTL).
Schema (`PRAGMA table_info`):

| cột | kiểu | ghi chú |
|---|---|---|
| `id` | INTEGER PK | |
| `lineage_name` | TEXT | tên tông/dòng (vd "Tông Lâm Tế Trung Hoa") |
| `lineage_key` | TEXT | slug không dấu của `lineage_name` |
| `khai_to_id` | TEXT | **khoá người Khai Tổ — XEM MỤC 3, không đồng nhất** |
| `khai_to_name_vi` | TEXT | tên hiển thị sẵn (đã dịch) |
| `khai_to_gen` | INTEGER | đời của Khai Tổ trong hệ |
| `created_at` | TEXT | |

Cách đọc hiện có: `GET /daoanh/api/admin/lineages` (app.py dòng ~28721-28736,
`admin_list_lineages()`), hoặc đọc trực tiếp SQL
`SELECT * FROM lineage_founders ORDER BY khai_to_gen`.

Toàn bộ 22 dòng (đọc trực tiếp DB thật, read-only):

| khai_to_gen | lineage_key | lineage_name | khai_to_id | khai_to_name_vi |
|---|---|---|---|---|
| 0 | đại_thừa | Đại thừa | `thich_ca_mau_ni_phat` (slug) | Thích Ca Mâu Ni Phật |
| 1 | thiền_tông_ấn_độ | Thiền Tông Ấn Độ | `ma_ha_ca_diep` (slug) | Tôn Giả Ma Ha Ca Diếp |
| 2 | tịnh_độ_tông | Tịnh Độ Tông | `dao_xuoc` (slug) | Đạo Xước |
| 2 | ngưu_đầu_tông_trung_hoa | Ngưu Đầu Tông Trung Hoa | `nguu_dau_tri_nham` (slug) | Ngưu Đầu Trí Nham |
| 14 | bát_tông | Bát Tông | `bo_tat_long_tho` (slug) | Bồ Tát Long Thọ |
| 19 | kinh_lượng_bộ | Kinh Lượng Bộ | `cuu_ma_la_da` (slug) | Tôn Giả Cưu Ma La Đa |
| 28 | thiền_tông_trung_hoa | Thiền Tông Trung Hoa | `bo_de_dat_ma` (slug) | Bồ Đề Đạt Ma |
| 33 | thiền_tông_trung_hoa_nam_tông | ...Nam Tông | `dai_giam_hue_nang` (slug) | Tôn Giả Đại Giám Huệ Năng |
| 33 | thiền_tông_trung_hoa_bắc_tông | ...Bắc Tông | `ngoc_tuyen_than_tu` (slug) | Ngọc Tuyền Thần Tú |
| 34 | thiền_tông_trung_hoa_hà_trạch_tông | ...Hà Trạch Tông | `ha_trach_than_hoi` (slug) | Hà Trạch Thần Hội |
| 35 | tông_hồng_châu | Tông Hồng Châu | **`A003623`** (canonical) | Mã Tổ Đạo Nhất |
| 35 | tông_thạch_đầu | Tông Thạch Đầu | **`A010291`** (canonical) | Thạch Đầu Hy Thiên |
| 37 | tông_quy_ngưỡng_trung_hoa | Tông Quy Ngưỡng Trung Hoa | `quy_son_linh_huu` (slug) | Quy Sơn Linh Hựu |
| 38 | tông_lâm_tế_trung_hoa | Tông Lâm Tế Trung Hoa | `lam_te_nghia_huyen` (slug) | **Lâm Tế Nghĩa Huyền** |
| 38 | tông_tào_động | Tông Tào Động | `dong_son_luong_gioi` (slug) | Động Sơn Lương Giới |
| 39 | tông_vân_môn | Tông Vân Môn | `van_mon_van_yen` (slug) | Vân Môn Văn Yển |
| 40 | tông_pháp_nhãn | Tông Pháp Nhãn | `phap_nhan_van_ich` (slug) | Pháp Nhãn Văn Ích |
| 45 | dòng_lâm_tế_dương_kỳ | Dòng Lâm Tế Dương Kỳ | `duong_ky_phuong_hoi` (slug) | Dương Kỳ Phương Hội |
| 45 | dòng_lâm_tế_hoàng_long | Dòng Lâm Tế Hoàng Long | `hoang_long_hue_nam` (slug) | **Hoàng Long Huệ Nam** |
| 68 | dòng_lâm_tế_gia_phổ_việt_nam | ...Gia Phổ VN | **`A001513`** (canonical) | Đạo Mân Mộc Trần |
| 71 | dòng_lâm_tế_chúc_thánh_việt_nam | ...Chúc Thánh VN | `minh_hai_phap_bao` (slug) | Minh Hải Pháp Bảo |
| 72 | dòng_lâm_tế_liễu_quán_việt_nam | ...Liễu Quán VN | `thiet_dieu_lieu_quan` (slug) | Thiệt Diệu Liễu Quán |

---

## 3. Vấn đề chặn fix (xác minh bằng curl + browser fetch, không đoán)

### 3a. `khai_to_id` không đồng nhất — vi phạm quy tắc stable-identity nếu join bằng tên

18/22 dòng dùng **slug nội bộ** (vd `lam_te_nghia_huyen`, `hoang_long_hue_nam`) — slug này
KHÔNG tồn tại trong `people`/`vn_person_authority`/`marcus_reference` làm join key, chỉ 4
dòng dùng **canonical ID thật** (`A003623`, `A010291`, `A001513`). Theo quy tắc "Canonical
internal ID = join key duy nhất (không dùng tên)" và "không merge record chỉ bằng matching
tên" (CLAUDE.md), code KHÔNG được tự suy "lam_te_nghia_huyen" ↔ A003627 chỉ bằng đọc tên.

Tôi xác nhận ĐỘC LẬP bằng BFS đồ thị thật (không suy theo tên) rằng node A003627 trong
chuỗi tổ sư từ root A001719 chính là người có alt_name DILA `臨濟義玄` (臨濟=Lâm Tế), và
A003921 là người có alt_name `黃龍慧南` VÀ `普覺慧南` (xem 3b) — nhưng việc này chỉ dùng để
BÁO CÁO cho Admin, KHÔNG được code cứng vào app.py/places.html như một phép join theo tên.

### 3b. API hiện tại CHƯA trả `khai_to_id`

`GET /daoanh/api/admin/lineages` (app.py:28721-28736) chỉ SELECT:
```sql
SELECT lineage_name, khai_to_name_vi, khai_to_gen, lineage_key
FROM lineage_founders ORDER BY khai_to_gen ASC
```
Xác nhận bằng browser fetch thật (cổng 8083, console):
```js
fetch('/daoanh/api/admin/lineages').then(r=>r.json()).then(d=>Object.keys(d.lineages[0]))
// → ["khai_to_gen","khai_to_name_vi","lineage_key","lineage_name"]  — KHÔNG có khai_to_id
```
→ Dù `lineage_founders` CÓ cột `khai_to_id`, route hiện tại không trả field này. Đây là
**sửa 1 dòng trong `app.py`** (thêm `khai_to_id` vào SELECT) — nhưng theo ràng buộc nhiệm vụ
BUG-060 (worktree đang có patch dở của BUG-057/058/059 trong `app.py`), tôi **KHÔNG tự sửa
app.py**, dừng lại và báo mục này cho Admin quyết thứ tự ưu tiên với agent đang giữ file.

### 3c. Vì sao Huệ Nam (A003921) thiếu 4 chữ — khác nguyên nhân với Nghĩa Huyền

Đọc `alt_names` DILA thật qua `GET /daoanh/api/person/<id>/dila_full` (route đọc, không
dịch/không ghi):

- **A003627 (Nghĩa Huyền)**: `alt_names = ['臨濟義玄', '臨濟玄', '慧照玄', '慧照禪師', '真常惠幽禪師']`.
  Ứng viên 4 chữ duy nhất khớp đúng quy tắc: `臨濟義玄` (2 ký tự cuối `義玄` == `name_zh`
  chính xác) → ra **"Lâm Tế Nghĩa Huyền"**. Tôi đã kiểm bằng `ancestor-path?trees=dila` thật
  (xem mục 4) — **node này ĐÃ hiện đúng "Lâm Tế Nghĩa Huyền" (4 chữ, `is_formal_name=true`,
  `name_source=DILA_ALTNAME`) trong code hiện tại của worktree `wt/bugs`** — tức phần
  "Nghĩa Huyền chưa đủ 4 chữ" Admin nêu đã được BUG-057/059 (đang chạy song song trong cùng
  worktree) giải quyết; không phải lỗi còn tồn tại trong nhánh `trees=dila`.
- **A003921 (Huệ Nam)**: `alt_names = ['黃龍慧南','惠南','黃龍南','積翠南','普覺禪師','普覺慧南','南','黃龍','黃檗南','積翠','匾頭道人']`.
  Có **2 ứng viên 4 chữ cùng khớp chính xác** 2 ký tự cuối `慧南`:
  - `黃龍慧南` = "Hoàng Long Huệ Nam" (黃龍 = núi Hoàng Long — khớp đúng tên dòng "Dòng Lâm Tế
    Hoàng Long" trong `lineage_founders`)
  - `普覺慧南` = "Phổ Giác Huệ Nam" (普覺 = thụy hiệu, không phải địa danh)

  Theo quy tắc Admin đã chốt cho `_t530_dila_altname_4char()` (BUG-057, điểm 3): *"Nếu có
  nhiều hơn 1 biến thể khớp đồng hạng → KHÔNG đoán, bỏ qua (giữ tên 2 chữ cũ)"* — hàm đúng
  thiết kế trả `None` ở đây, nên Huệ Nam **vẫn giữ "Tuệ Nam"/"Huệ Nam" (2 chữ)**. Đây KHÔNG
  phải lỗi của BUG-060 hay BUG-057/059 — là giới hạn dữ liệu nguồn DILA có 2 alt-name 4 chữ
  hợp lệ như nhau, cần Admin quyết (vd ưu tiên biến thể địa danh/núi hơn biến thể thụy hiệu
  khi cả hai cùng khớp 2 ký tự cuối) chứ không tự đoán.

**Kết luận mục 3c:** Nghĩa Huyền ĐÃ đủ 4 chữ trong code hiện tại (tab Cây DILA). Huệ Nam
CHƯA đủ 4 chữ do ỨNG VIÊN ĐỒNG HẠNG (ambiguity thật trong dữ liệu DILA), không phải lỗi
code — cần Admin quyết luật ưu tiên trước khi có thể tự động chọn.

---

## 4. Dữ liệu xác minh (ancestor-path thật, `trees=dila`, DB cây chính qua API 5012)

Chuỗi A001719 → … → A020585 (14 đời) và A001719 → … → A014491 (13 đời) — cả 2 đi qua
**A003623 (Mã Tổ Đạo Nhất)**, **A003627 (Nghĩa Huyền)**, **A003921 (Huệ Nam)**:

| id | name_vi (DB) | display_name.primary (tab Cây DILA) | formal | nguồn |
|---|---|---|---|---|
| A001719 | Huệ Năng | Đại Giám Huệ Năng | true | DILA_ALTNAME |
| A004015 | Hoài Nhượng | Nam Nhạc Hoài Nhường | true | DILA_ALTNAME |
| **A003623** | Mã Tổ Đạo Nhất | Mã Tổ Đạo Nhất | true | DILA_ALTNAME |
| A001897 | Bách Trượng Hoài Hải | Bách Trượng Hoài Hải | true | DILA |
| A000490 | Hi Vận | Hơi Vận | true | DILA |
| **A003627** | Nghĩa Huyền | **Lâm Tế Nghĩa Huyền** | true | DILA_ALTNAME |
| A004980 | Tồn Tưởng | Hưng Hoá Tồn Tưởng | true | DILA_ALTNAME |
| A004981 | Huệ Ngung | Tuệ Ngung | true | DILA |
| A004982 | Duyên Chiểu | Phong Huyệt Duyên Chiểu | true | DILA_ALTNAME |
| A004983 | Tỉnh Niệm | Thủ Sơn Tỉnh Niệm | true | DILA_ALTNAME |
| A004984 | Thiện Chiêu | Phần Dương Thiện Chiêu | true | DILA_ALTNAME |
| A001439 | Sở Viên | Sở Viên | true | DILA |
| **A003921** | Huệ Nam | **Tuệ Nam** (CHƯA 4 chữ — xem 3c) | true | DILA |
| A014491 | Khánh Nhàn | Long Khánh Khánh Nhàn | true | DILA_ALTNAME |
| A020585 | Văn Nhất | An Hoá Văn Nhất | true | DILA_ALTNAME |

→ Trong chuỗi quicklist thật, **A003623 (Mã Tổ Đạo Nhất)** là Khai Tổ có canonical ID thật
trong `lineage_founders` (`tông_hồng_châu`, đời 35) — đây là case tôi dùng để kiểm chứng
logic 🔱 mới (xem mục 6), vì Nghĩa Huyền/Huệ Nam trong `lineage_founders` hiện dùng slug
(mục 3a) nên không join được bằng ID dù đã đủ bằng chứng xác định bằng BFS.

---

## 5. File đã sửa — `places.html`

**Backup trước khi sửa:** `docs/sessions/2026-11-21/places.html.before_bug060` (copy nguyên
file trước mọi thay đổi BUG-060).

**Thay đổi (patch có anchor, không ghi đè toàn file):**

1. Thêm hàm `_ptdaGetFounderIdSet()` ngay sau khai báo `_LINEAGE_ROOT_ID` (gần dòng 6563) —
   fetch 1 lần `GET /daoanh/api/admin/lineages`, cache Promise, lọc CHỈ `khai_to_id` dạng
   canonical ID (`/^[A-Z]\d{5,}$/`) vào 1 `Set`. Slug bị bỏ qua — không suy đoán theo tên
   (xem mục 3a). Có comment giải thích rõ: Set này **hiện luôn rỗng** vì API chưa trả field
   `khai_to_id` (mục 3b) — code chỉ là phần cắm sẵn, an toàn, không regression, sẽ tự chạy
   đúng khi `app.py` được bổ sung field (ngoài phạm vi sửa của BUG-060 lúc này).
2. Trong `_renderLineageAncestorChain()` (gần dòng 6655-6755):
   - `buttonsByPid[n.id]` giờ lưu thêm `icon` (tham chiếu span icon) và `isRoot`.
   - Thêm 1 khối async mới sau khối gắn "Đời thứ N" hiện có: gọi
     `_ptdaGetFounderIdSet()`, với mỗi node KHÔNG phải root mà `id` nằm trong Set → đổi icon
     thành 🔱 và `button.style.fontWeight = '700'`. Root (idx===0, Huệ Năng) giữ nguyên hành
     vi cũ (đã có 🔱 sẵn, không đổi). Dùng cùng cơ chế token (`_qlGenSerial`) như khối "Đời
     thứ N" để bỏ qua kết quả về chậm/cũ khi render khác đã chạy sau.
   - Dòng khác (không phải root, không phải Khai Tổ) giữ nguyên y hệt code cũ.

**Không đụng `_renderLineageQuicklistFlat()` (fallback chip ngang) và không đụng app.py.**

`node --check` trên script inline của `places.html`: **OK** (cả trước và sau khi sửa comment).

---

## 6. Kết quả test

### 6a. Không regression (browser thật, cổng 8083)

- `places.html?mode=lineage&focus=A020585&lm=tree` và `...&focus=A014491&lm=tree`: trang
  tải bình thường, panel "Truyền Thừa Thiền Tông · Đời thứ 47/46" và "Truyền Thừa Lâm Tế
  Tông · Đời thứ 10/9" hiện đúng như trước khi sửa. Quicklist "Pháp hệ" hiện đủ 14/13 dòng,
  root Huệ Năng vẫn có 🔱, không dòng nào vỡ layout.
- Console: không có lỗi JS mới (`read_console_messages(onlyErrors=true)` → "No console
  logs." ở cả 2 case).
- Network: `GET /daoanh/api/admin/lineages` → 200 OK (gọi thành công, không timeout/exception
  phía client dù Set trả về rỗng).
- Không có thay đổi hình ảnh nào khác ngoài phạm vi quicklist — các tab Cây Marcus/Cây
  TTL/Chồng cây, Nexus, nút "Mở thêm đời" không bị ảnh hưởng (không đụng code của chúng).

### 6b. Case fallback/edge đã xét trong code

- API lỗi/timeout khi fetch `/daoanh/api/admin/lineages` → `.catch()` trả `Set` rỗng, không
  chặn UI, giữ icon `·`/`◈` cũ.
- `d.lineages` rỗng hoặc thiếu field `ok` → code kiểm `d && d.ok && Array.isArray(...)`
  trước khi duyệt, không throw.
- Node vừa là root vừa (giả sử) vừa có `khai_to_id` khớp → giữ nguyên hành vi root (không
  bị ghi đè bởi khối Khai Tổ, có `if (entry.isRoot) return;`).
- Nhiều lần đổi tâm (center) liên tiếp → token `_qlGenSerial` đã tăng ở khối "Đời thứ N"
  trước đó, khối Khai Tổ tăng tiếp 1 lần riêng — kết quả cũ luôn bị bỏ qua đúng như cơ chế
  chống-race đã có (BUG-056).

### 6c. CHƯA kiểm được hình ảnh 🔱 xuất hiện thêm cho Mã Tổ Đạo Nhất

Vì mục 3b (`khai_to_id` chưa có trong response API), Set phía frontend **luôn rỗng** ở
trạng thái hiện tại của `app.py` — nên dù A003623 (Mã Tổ Đạo Nhất) có mặt trong chuỗi và
có canonical ID thật trong `lineage_founders`, icon 🔱 **chưa xuất hiện thêm** cho node này
cho tới khi API được bổ sung field. Đã xác nhận bằng console: `canonicalIds: []` khi lọc
response thật theo đúng regex dùng trong code.

---

## 7. Câu hỏi/việc cần Admin quyết

1. **Thứ tự ưu tiên app.py**: BUG-060 cần thêm `khai_to_id` vào SELECT của
   `admin_list_lineages()` (app.py dòng ~28726-28729) — 1 dòng, rủi ro thấp — nhưng worktree
   đang có patch dở BUG-057/058/059 trong cùng file. Ai sửa, khi nào (sau khi BUG-059 xong,
   hay Admin duyệt cho BUG-060 chèn 1 dòng không đụng vùng code BUG-059 đang sửa)?
2. **Chuẩn hoá `khai_to_id`**: 18/22 dòng `lineage_founders` dùng slug thay vì canonical ID
   — kể cả Huệ Năng (`dai_giam_hue_nang` thay vì `A001719`!). Có cần ghi lại toàn bộ cột này
   bằng canonical ID thật (DB write, cần Admin duyệt, ngoài phạm vi BUG-060 hiện tại) để
   mọi Khai Tổ — gồm Nghĩa Huyền, Huệ Nam — join được bằng ID thay vì không join được?
3. **Huệ Nam 2 ứng viên đồng hạng** (`黃龍慧南` vs `普覺慧南`): giữ nguyên quy tắc "không đoán
   khi đồng hạng" (tên vẫn 2 chữ), hay bổ sung quy tắc ưu tiên biến thể núi/địa danh (黃龍)
   hơn biến thể thụy hiệu (普覺) khi cả hai cùng khớp đúng 2 ký tự cuối? Đây là thay đổi quy
   tắc `_t530_dila_altname_4char()`, thuộc phạm vi BUG-057/059, không phải BUG-060.

---

## 8. Tổng kết

- **Đã làm:** xác định đúng nguồn Khai Tổ (`lineage_founders`), phát hiện 2 lỗi chặn thật
  (API thiếu field + `khai_to_id` không đồng nhất), code phần frontend an toàn/forward-
  compatible trong `places.html`, xác nhận KHÔNG regression bằng browser thật (không dùng
  JS inject làm bằng chứng — mọi screenshot/console/network đều qua thao tác điều hướng
  trang thật trên cổng 8083).
- **Chưa làm (đúng ràng buộc nhiệm vụ):** không sửa `app.py`, không ghi DB
  `lineage_founders`, không commit, không tích hợp, không tự quyết quy tắc ưu tiên alt-name
  cho Huệ Nam.
- **Không tự đánh Done** — chờ Admin trả lời mục 7 trước khi có thể hoàn thiện hiệu ứng
  hình ảnh đầy đủ (🔱 cho Mã Tổ Đạo Nhất chỉ cần Admin duyệt câu hỏi 1; 🔱 cho Nghĩa Huyền/
  Huệ Nam cần thêm câu hỏi 2).

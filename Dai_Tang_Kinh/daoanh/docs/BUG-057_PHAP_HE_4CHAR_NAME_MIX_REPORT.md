# Audit / Bug Fix Report — BUG-057: Pháp hệ · 黃龍 (A020304) tên 4 chữ lẫn tên 2 chữ

> Case: `places.html?mode=lineage&focus=A020304&lm=tree` · panel "Pháp hệ" (quicklist Huệ Năng → tâm).
> Admin báo: đời 34/35 hiện tên 4 chữ ("Thanh Nguyên Hành Tư", "Thạch Đầu Hy Thiên"), đời 41/42 chỉ 2 chữ
> ("Hối Cơ", "Kế Đạt"). Hỏi vì sao khác nhau; yêu cầu thống nhất tên 4 chữ.

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `people.name_zh` / `people.name_vi` (DILA raw, `source_id=1`) — bảng chỉ có cột 1 "tên pháp danh" ngắn, KHÔNG có cột "tên núi/chùa" riêng |
| TTL override | `data/ttl/TS-<Slug>.ttl` — chỉ tồn tại cho 4/10 vị trong chuỗi này (Thanh-Nguyen-Hanh-Tu, Thach-Dau-Hy-Thien, Long-Dam-Sung-Tin, Duc-Son-Tuyen-Giam); 0 file cho Toàn Khoát/Huyền Tuyền/Hối Cơ/Kế Đạt/Hoàng Long (đã `find` toàn repo, không có `TS-Toan-Khoat*`, `TS-Huyen-Tuyen*`, `TS-Hoi-Co*`, `TS-Ke-Dat*`; có 7 file `TS-Hoang-Long-<tên khác>.ttl` cho các vị "Hoàng Long X" KHÁC, không file nào khớp A020304) |
| API endpoint | `GET /daoanh/api/monk/<id>/ancestor-path?root=A001719[&trees=dila]` — trả `path[]`, mỗi node có `name_vi`, `name_zh`, `display_name{primary, secondary, is_formal_name, name_source, source_file, ttl_candidates}` |
| Resolver / logic | `places.html:6565` `_qlNodeLabel(n)`: `return (dn.is_formal_name && dn.primary) || n.name_vi || n.name_zh || n.id || '';` |
| Component / renderer | `places.html:6616` `_renderLineageAncestorChain()` — gọi `_qlNodeLabel()` cho từng node, không đổi gì về nguồn tên |

> **CẬP NHẬT 2026-11-20 (sau phản hồi Admin) — sửa kết luận mục 2:** bản đầu của báo cáo này kết luận
> "data gap, DILA không có pháp danh núi cho 4/5 người" chỉ dựa trên cột `people.name_zh/name_vi` và
> `alt_names` của riêng A020304. Admin chỉ ra trang Person **A015581 (Nguyên Tĩnh)** có `alt_names` chứa
> biến thể 4 chữ kiểu "núi/đạo tràng + pháp hiệu" (`天鏡原瀞` = Thiên Kính + Nguyên Tĩnh) dù `name_zh` chỉ
> có 2 chữ — tức là cột `alt_names` CÓ THỂ chứa đúng biến thể 4 chữ cần tìm mà báo cáo đầu chưa kiểm cho
> 4 người còn lại. Đã kiểm lại đầy đủ `alt_names` của cả 5 người + đối chứng A015581 — xem mục 2b. Kết
> luận ĐÃ ĐỔI: 3/5 người (Toàn Khoát, Hối Cơ, Kế Đạt) **CÓ SẴN** biến thể 4 chữ "núi+pháp hiệu" ngay trong
> `alt_names` của chính DILA (không cần TTL mới, không cần suy luận) — đây gần với lỗi
> **"chưa surface dữ liệu đã có"** hơn là "data gap" thuần. Chỉ còn Huyền Tuyền (lệch cấu trúc) và Hoàng
> Long (không có pháp hiệu) là giới hạn sử liệu thật.

## 2. Root cause (đã xác minh)

**Lớp gây lỗi: DATA (thiếu bản ghi TTL "tên đầy đủ") — nhưng xem mục 2b: với 3/5 người, dữ liệu 4 chữ**
**ĐÃ CÓ SẴN trong `alt_names` của DILA, chỉ chưa được resolver/renderer đọc tới. KHÔNG PHẢI bug logic sai**
**(ưu tiên TTL → DILA fallback vẫn đúng), mà là bug PHẠM VI nguồn: fallback DILA mới chỉ đọc `name_zh`,**
**chưa đọc `alt_names` khi `name_zh` không đủ 4 âm tiết.**

Logic hiển thị (`_qlNodeLabel`) đã đúng theo đúng thứ tự ưu tiên của dự án: nếu có bản ghi TTL đã duyệt
(`is_formal_name=true`) thì dùng tên đầy đủ "núi/chùa + pháp danh" của TTL; nếu KHÔNG có TTL thì fallback
về tên thô DILA (`people.name_zh/name_vi`) — vốn DILA chỉ lưu đúng **pháp danh 2 chữ**, không có trường
"tên núi" riêng.

Bằng chứng từng người trong chuỗi (query trực tiếp `people` qua SQLite **read-only** trên DB thật của cây
chính, + response thật của `/ancestor-path`):

| Đời | person_id | Tên hiển thị | name_source | is_formal_name | Vì sao |
|----|-----------|--------------|-------------|------|--------|
| 33 | A001719 | Huệ Năng | DILA | false | Lục Tổ chỉ có pháp danh 2 chữ, KHÔNG có quy ước thêm tên núi (đây là đúng, không phải thiếu dữ liệu) |
| 34 | A003666 | **Thanh Nguyên Hành Tư** | TTL | true | có `TS-Thanh-Nguyen-Hanh-Tu.ttl` — DILA gốc chỉ có `name_zh=行思` (Hành Tư) |
| 35 | A010291 | **Thạch Đầu Hy Thiên** | TTL | true | có `TS-Thach-Dau-Hy-Thien.ttl` — DILA gốc chỉ có `name_zh=希遷` (Hy Thiên) |
| 36 | A010299 | Thích Đạo Ngộ | DILA | false | DILA đã lưu sẵn 4 chữ (姓Thích + pháp danh Đạo Ngộ) — khác quy ước "núi+pháp danh", không liên quan TTL |
| 37 | A010427 | **Long Đàm Sùng Tín** | TTL | true | có `TS-Long-Dam-Sung-Tin.ttl` — DILA gốc `name_zh=崇信` (Sùng Tín) |
| 38 | A003868 | **Đức Sơn Tuyên Giám** | TTL | true | có `TS-Duc-Son-Tuyen-Giam.ttl` — DILA gốc `name_zh=宣鑑` (Tuyên Giám) |
| 39 | A008167 | Toàn Khoát | DILA | false | **Không có TTL.** `people.name_zh='全豁'` (2 chữ). Chính bio DILA của A008167 ghi rõ "故又稱**巖頭全豁**" (Nham Đầu Toàn Khoát) — tên núi có trong văn bia nhưng chưa có bản ghi TTL/cột riêng để hệ thống lấy |
| 40 | A020172 | Huyền Tuyền | DILA | false | Không có TTL. `name_zh='玄泉'` (2 chữ, chính là tên núi — DILA không ghi thêm pháp danh riêng cho vị này) |
| 41 | A009468 | Hối Cơ | DILA | false | Không có TTL. `name_zh='晦機'` (2 chữ). Bio ghi ngài trụ trì tại "鄂州**黃龍**山" nhưng DILA không gán tên núi vào `name_zh` |
| 42 | A009467 | Kế Đạt | DILA | false | Không có TTL. `name_zh='繼達'` (2 chữ). Bio ghi "出住**眉州黃龍**" — cùng mạch núi "Hoàng Long" với đời 41/43, DILA cũng không gán vào `name_zh` |
| 43 | A020304 | Hoàng Long | DILA | false | Không có TTL khớp. `name_zh='黃龍'` — đây CHÍNH LÀ tên núi, DILA **không có pháp danh riêng** cho vị này (xem mục dưới) |

## 2b. `alt_names` (DILA) — kiểm lại đầy đủ theo quy tắc Admin chốt

**Quy tắc Admin chốt (2026-11-20):** tên 4 chữ cho panel Pháp hệ = **[địa danh/núi/đạo tràng] + [pháp hiệu]**
(ví dụ mẫu: Quy Sơn Linh Hựu; Nam Viện Huệ Ngung; đối chứng A015581: 天鏡原瀞 = Thiên Kính [núi/am] +
Nguyên Tĩnh [pháp hiệu]).

**Nguồn tra cứu (không tự suy diễn âm Hán-Việt):**
- `alt_names` qua `GET /daoanh/api/person/<id>/dila_full` (DILA gốc, liệt kê KHÔNG lọc trước — nguyên văn
  dưới đây).
- Âm Hán-Việt từng chữ: bảng `hanviet_fallback` (8.650 dòng, đọc **read-only** trực tiếp DB cây chính qua
  SQLite `mode=ro`) — cùng dict mà `core.py::_hanviet_charwise_translit()` (T172/T372, dùng cho
  `/daoanh/api/admin/person/<id>/revalidate-hv`) dùng. KHÔNG tự phiên âm bằng kiến thức riêng.
- `people.bio` (DILA gốc) dùng để xác nhận địa danh có thật trong văn bia, không phải suy diễn.

**Đối chứng — A015581 (Nguyên Tĩnh), ví dụ Admin nêu:**

| | |
|---|---|
| `alt_names` (đầy đủ, không lọc) | `天鏡原瀞`, `元瀞`, `樸隱`, `樸隱元瀞`, `天鏡`, `天鏡瀞`, `靈隱天鏡`, `天鏡元瀞` |
| `name_zh` / `name_vi` (DILA) | `原瀞` / `Nguyên Tĩnh` |
| `bio` (DILA) | "會稽人，姓倪，**靈隱**僧人。" → xác nhận đạo tràng **靈隱** (Linh Ẩn) có trong `bio`, không suy diễn |
| Biến thể khớp quy tắc | `天鏡原瀞` = 天鏡 (Thiên Kính — hiệu/am, có trích trong `alt_names` + `listbibl` "天鏡瀞傳") + 原瀞 (Nguyên Tĩnh, pháp hiệu) = **Thiên Kính Nguyên Tĩnh** (ví dụ Admin nêu, xác nhận đúng). Biến thể khác cũng khớp: `靈隱天鏡` = 靈隱 (đạo tràng, nguồn `bio`) + 天鏡 (hiệu) = **Linh Ẩn Thiên Kính** |

**5 người trong chuỗi BUG-057:**

| person_id | `alt_names` đầy đủ (DILA, không lọc) | Pháp hiệu + nguồn | Địa danh/đạo tràng + nguồn | Biến thể 4 chữ khớp quy tắc | Hán-Việt từng chữ (`hanviet_fallback`) |
|---|---|---|---|---|---|
| **A008167** Toàn Khoát | `釋全豁`, `巖頭奯`, `巖頭全奯`, `巖頭全豁`, `清嚴禪師`, `巖頭`, `清儼`, `巖頭法道` | 全豁 (`name_zh/name_vi`, Toàn Khoát) | 巖頭 — Nham Đầu (nguồn kép: `bio` "故又稱巖頭全豁" VÀ `alt_names`) | **巖頭全豁 → Nham Đầu Toàn Khoát** — nguyên văn trong `alt_names`, không ghép tay | 巖=nham, 頭=đầu, 全=toàn (豁=Khoát đã có sẵn trong `name_vi` curated) |
| **A020172** Huyền Tuyền | `玄泉山彥`, `懷州玄泉彥`, `玄泉彥` | **彥 — Ngạn (CHỈ 1 âm)**, nguồn `alt_names` ("玄泉彥") | 玄泉(山) — Huyền Tuyền (Sơn) = chính tên hiện tại | `玄泉山彥 → Huyền Tuyền Sơn Ngạn` — đủ 4 âm nhưng cấu trúc núi(3)+tên(1), **KHÔNG phải núi(2)+pháp hiệu(2)** như quy tắc | 玄=huyền, 泉=tuyền, 山=sơn, 彥=Ngạn |
| **A009468** Hối Cơ | `黃龍誨璣`, `誨機`, `超慧大師`, `黃龍誨機`, `鄂州黃龍誨機大師`, `黃龍機` | 晦機 (`name_zh/name_vi`, Hối Cơ) | 黃龍 — Hoàng Long (nguồn kép: `bio` "遊化至鄂州黃龍山，弘法創寺" VÀ `alt_names`) | **黃龍誨機 → Hoàng Long Hối Cơ** — nguyên văn trong `alt_names` (chữ dị thể 誨=晦, cùng âm "hối" theo dict) | 黃=Hoàng, 龍=long, 誨=hối, 機=cơ |
| **A009467** Kế Đạt | `黃龍繼達`, `繼達` | 繼達 (`name_zh/name_vi`, Kế Đạt) | 黃龍 — Hoàng Long (nguồn kép: `bio` "出住眉州黃龍" VÀ `alt_names` VÀ trích dẫn `listbibl` "g049p0204(峨眉山志){黃龍繼達}") | **黃龍繼達 → Hoàng Long Kế Đạt** — nguyên văn trong `alt_names`, có trích dẫn địa chí | 黃=Hoàng, 龍=long, 繼=kế, 達=đạt |
| **A020304** Hoàng Long | `眉州黃龍`, `黃龍第二世和尚` | **KHÔNG CÓ** — không biến thể nào trong `alt_names`/`bio` là pháp hiệu riêng | 黃龍 chính là tên hiện tại (không phải núi gắn thêm vào 1 pháp hiệu khác) | **KHÔNG CÓ** — `眉州黃龍` = hành chính(2)+núi(2), không phải núi+pháp hiệu; `黃龍第二世和尚` = núi+danh hiệu thứ tự trụ trì, không phải tên riêng | — |

**Kết luận mục 2b:**
1. **3/5 người (Toàn Khoát, Hối Cơ, Kế Đạt)** — biến thể 4 chữ đúng quy tắc **đã có sẵn nguyên văn trong
   `alt_names` của chính DILA** (không phải suy diễn từ `bio`, không phải TTL mới) — `_qlNodeLabel()`
   (`places.html:6565`) hiện chỉ đọc `display_name.primary` (TTL) hoặc `name_zh/name_vi` (`people`),
   **chưa bao giờ đọc `alt_names`** nên bỏ sót các biến thể này. Đây là lỗi **phạm vi nguồn ở resolver**
   (API `dila_full`/`alt_names` tồn tại, nhưng API `ancestor-path` dùng cho quicklist không trả field này
   và component không đọc nó) — gần với lỗi mapping/API-contract hơn là thuần "data gap" như kết luận cũ.
2. **A020172 (Huyền Tuyền)** — có biến thể 4 âm (`玄泉山彥`) nhưng SAI cấu trúc quy tắc (núi 3 âm + tên 1
   âm, không phải núi 2 + pháp hiệu 2) vì pháp hiệu gốc của vị này chỉ có 1 chữ (`彥`/Ngạn) theo chính
   `alt_names` của DILA — không phải lỗi thiếu dữ liệu, mà là **bản chất tên gốc ngắn hơn quy ước 2+2**.
   Cần Admin quyết có chấp nhận "Huyền Tuyền Sơn Ngạn" (4 âm, lệch cấu trúc) hay giữ 2 chữ.
3. **A020304 (Hoàng Long)** — xác nhận lại KHÔNG đổi: không có pháp hiệu riêng trong bất kỳ nguồn DILA nào
   (`name_zh`, `alt_names`, `bio`), nên không thể tạo biến thể 4 chữ đúng quy tắc. Đây là giới hạn sử liệu
   thật, không phải lỗi hệ thống.

Việc tự động ghép "tên núi" rút ra từ **câu văn `bio` dạng tự do** (không phải `alt_names` đã có sẵn
nguyên văn) vẫn PHẢI tránh — ví dụ không được tự cắt-ghép chữ từ câu "故又稱巖頭全豁" nếu DILA chưa liệt kê
sẵn cụm đó trong `alt_names`. Ở đây may mắn cả 3 trường hợp khớp quy tắc đều đã có sẵn **nguyên văn, trọn
cụm** trong `alt_names` — không phải do agent tự cắt ghép — nên dùng được mà không vi phạm "không tự suy
từ Hán văn thô". Việc **chọn đúng 1 biến thể trong nhiều biến thể nhiễu** (vd A008167 có 8 biến thể, phải
chọn đúng `巖頭全豁` chứ không phải `清嚴禪師`/`巖頭法道`) vẫn cần con người (Admin) duyệt từng trường hợp —
KHÔNG nên để code tự động "đoán" biến thể nào là đúng trong danh sách `alt_names` thô.

## 3. Data/API contract trước → sau

Không đổi — đây là audit xác định nguyên nhân, **chưa có thay đổi code/data nào được áp dụng** (xem mục 4).
Đề xuất contract SAU (chờ Admin duyệt phương án ở mục 7, CHƯA làm):

| | Hiện trạng (trước) | Đề xuất (sau, chờ duyệt) |
|--|-----------|------|
| Data | `people.name_zh/name_vi` (DILA raw, 2 chữ) cho 5/11 người; `TTL display_name.primary` (4 chữ) cho 4/11 người | Thêm TTL/override cho 3 người đã có biến thể đúng trong `alt_names` (Toàn Khoát, Hối Cơ, Kế Đạt) — nội dung LẤY NGUYÊN VĂN từ `alt_names`, không bịa; giữ nguyên 2 người còn lại (Huyền Tuyền lệch cấu trúc, Hoàng Long không có pháp hiệu) |
| API response (`ancestor-path`) | Node không có field `alt_names` | Nếu Admin chọn phương án "đọc trực tiếp `alt_names`" (phương án 2 ở mục 7) thay vì TTL, cần bổ sung field này vào response node |

## 4. Files changed

**Không có file nào bị sửa.** Đây vẫn là audit (đã bổ sung mục 2b sau phản hồi Admin), không phải lỗi logic
frontend/resolver có thể vá bằng patch nhỏ mà không cần Admin chọn nguồn/phương án trước. Điểm khác so với
kết luận ban đầu: với 3/5 người, nội dung 4 chữ cần dùng **đã có sẵn nguyên văn trong `alt_names`** (không
cần bịa/suy luận mới) — nhưng vẫn cần Admin chọn PHƯƠNG ÁN đưa dữ liệu đó vào UI (TTL hoá để có kiểm duyệt
tường minh, hay đọc thẳng `alt_names` trong resolver) trước khi code bất kỳ thay đổi nào, vì `alt_names`
còn chứa nhiều biến thể nhiễu (danh hiệu, chữ dị thể) mà việc "tự động chọn đúng 1 biến thể" không nên để
code tự quyết.

## 5. Migration / import / dry-run / rollback

Không áp dụng (chưa có thay đổi DB/TTL nào được thực hiện trong lần audit này).

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case Admin nêu | `places.html?mode=lineage&focus=A020304&lm=tree`, cổng 8081 (cây chính) | Panel Pháp hệ hiện đúng 11 dòng, đời 34/35 tên 4 chữ (TTL), đời 41/42/43 tên 2 chữ (DILA, không có TTL) | Khớp — chụp ảnh xác nhận, xem mục Bước 1 | ✅ (xác nhận đúng mô tả Admin, tái hiện được) |
| Đối chiếu cổng wt/bugs | `places.html?...`, cổng 8082 (API vẫn 5010 — cùng backend/DB) | Cùng 11 dòng, cùng tên, không lệch | Khớp 1:1 với 8081, 0 lỗi console | ✅ |
| Fallback — người không có TTL lẫn không có pháp danh riêng (đời 43, Hoàng Long) | `/daoanh/api/person/A020304/dila_full` | `alt_names` không chứa pháp danh 4 chữ dạng núi+danh, chỉ có định danh hành chính/thứ tự trụ trì | Đúng — `眉州黃龍`, `黃龍第二世和尚`, không có ứng viên an toàn để tự ghép | ✅ (xác nhận giới hạn dữ liệu gốc, không phải lỗi) |

## 7. Phương án đề xuất & Limitation còn lại

**Phương án (chờ Admin chọn, CHƯA làm):**

1. **(Khuyến nghị) TTL hoá 3 biến thể đã xác nhận** — tạo `TS-<Slug>.ttl` cho Toàn Khoát (`巖頭全豁` → Nham
   Đầu Toàn Khoát), Hối Cơ (`黃龍誨機` → Hoàng Long Hối Cơ), Kế Đạt (`黃龍繼達` → Hoàng Long Kế Đạt) — đúng
   khuôn mẫu 4 file TTL hiện có, nội dung lấy nguyên văn từ `alt_names` (đã trích dẫn ở mục 2b, có
   `listbibl`/gazetteer cho Kế Đạt). Ưu: nhất quán cơ chế hiện có (TTL = nguồn đã duyệt, có audit trail),
   tái dùng được ở chuỗi khác có cùng 3 vị này. Nhược: cần Admin xác nhận từng nội dung trước khi tạo file
   (dù dữ liệu đã có sẵn, vẫn là bước duyệt thủ công, không tự động).
2. **Đọc thẳng `alt_names` trong resolver khi không có TTL** — sửa backend (endpoint build `path[]` cho
   `/ancestor-path`) để khi `name_zh` DILA chỉ có 2 âm, tìm trong `alt_names` một biến thể 4 âm có cấu trúc
   "2+2" và ưu tiên hiển thị. Ưu: tự động hơn, không cần tạo file TTL cho từng người. Nhược: `alt_names`
   có nhiều biến thể nhiễu (danh hiệu, chữ dị thể, 3/5/8 âm) — thuật toán chọn "biến thể đúng" trong danh
   sách không rõ ràng, dễ chọn sai cho người khác ngoài 5 vị đã kiểm tay ở đây; rủi ro cao hơn phương án 1,
   không có bước duyệt tường minh từng trường hợp.
3. **Không làm gì cho 2 trường hợp còn lại** (Huyền Tuyền, Hoàng Long) — chấp nhận giữ 2 chữ vì lệch cấu
   trúc/thiếu pháp hiệu, không ép đủ 4 chữ.

**Limitation còn lại:**
- Huyền Tuyền (A020172): pháp hiệu gốc trong `alt_names` chỉ có 1 âm (`彥`/Ngạn) — biến thể 4 âm duy nhất
  (`玄泉山彥` → Huyền Tuyền Sơn Ngạn) lệch cấu trúc "núi(2)+pháp hiệu(2)" mà Admin chốt. Cần Admin quyết
  chấp nhận cấu trúc lệch hay giữ 2 chữ.
- Hoàng Long (A020304): xác nhận lại không có pháp hiệu riêng trong bất kỳ nguồn DILA nào — không thể tạo
  biến thể 4 chữ đúng quy tắc dù đã kiểm đầy đủ `alt_names`/`bio`/`name_zh`. Giới hạn sử liệu thật.
- Đời 41/42 (Hối Cơ, Kế Đạt) nếu TTL hoá theo phương án 1 sẽ đều mang tiền tố "Hoàng Long" (cùng núi/đạo
  tràng với đời 43) — 2 người liền kề cùng tiền tố núi là đúng sử liệu (nhiều đời trụ trì cùng 1 núi, quy
  ước Thiền tông) nhưng cần Admin lưu ý khi duyệt để không nhầm là lỗi lặp tên.
- Việc chọn "đúng 1 biến thể" trong `alt_names` (khi có nhiều biến thể, ví dụ Toàn Khoát có 8 biến thể) đã
  làm thủ công cho 5 người trong báo cáo này — KHÔNG có quy tắc tự động tổng quát cho toàn bộ ~48.000
  người trong DB; nếu Admin muốn mở rộng ra ngoài 5 người này cần quy trình riêng (có thể bán tự động: lọc
  biến thể đủ 4 âm Hán, Admin duyệt từng dòng trước khi ghi TTL).

---

## 8. CẬP NHẬT 2026-11-20 (vòng 3) — Đã code phương án 2, phạm vi hẹp "Cây DILA"

**Quyết định Admin:** không tạo TTL (phương án 1 bị loại). Làm phương án 2 — đọc thẳng `alt_names` trong
resolver — nhưng **thu hẹp phạm vi còn đúng 1 trường hợp cụ thể**: khi user chọn tab **"Cây DILA"** trên
panel Pháp hệ/Truyền Thừa (tức `ancestor-path?...&trees=dila`), nâng tên 2 chữ lên 4 chữ bằng alt_names
đúng quy tắc đã chốt. KHÔNG đổi tab TTL trên Home, KHÔNG đổi Cây Marcus/TTL/Chồng cây/consensus mặc định,
KHÔNG dùng tên TTL gán cứng cho case này (TTL hiện có của đời 34/35/37/38 vẫn giữ nguyên vì không đi qua
nhánh code mới — xem mục 8.2).

### 8.1 Files changed

| File | Dòng | Thay đổi |
|---|---|---|
| `daoanh/app.py` | ~7755–7860 (thêm mới trước `api_monk_ancestor_path`) | Thêm `_t530_hv_lookup_readonly()`, `_t530_charwise_readonly()`, `_T530_ADMIN_SUFFIX`, `_t530_dila_altname_4char()` |
| `daoanh/app.py` | trong `api_monk_ancestor_path()`, vòng lặp build `path_nodes` | Thêm khối `if view_name == 'dila' and info['display_name'].get('name_source') == 'DILA': ...` gọi `_t530_dila_altname_4char()` và override `display_name` khi có kết quả |

Backup trước khi sửa: `daoanh/docs/sessions/2026-11-20/app.py.before_bug057` (toàn bộ file gốc, 1.372.349
bytes, trước mọi thay đổi BUG-057). Sửa bằng `Edit` có anchor (chèn thêm hàm mới + 1 khối `if` trong vòng
lặp có sẵn), không ghi đè file, không xoá/đổi logic cũ nào khác (`_t412_resolve_display_name`,
`_t506_dila_only_display_name`, route `/lineage-tree` không đổi).

### 8.2 Thuật toán chọn biến thể (đã code đúng quy tắc Admin chốt, không suy diễn)

Hàm `_t530_dila_altname_4char(person_id, name_zh, name_vi)`, gọi khi `view_name=='dila'` VÀ node đó
`display_name.name_source == 'DILA'` (tức KHÔNG có hồ sơ TTL — nếu có TTL thì nhánh `if idx and not
idx['ambiguous']` trong `_t412_resolve_display_name` đã trả về trước, code mới không chạm tới, giữ nguyên
đúng yêu cầu "không dùng tên gán cứng TTL cho case này / TTL hiện có không đổi"):

1. `name_zh` phải đúng 2 ký tự Hán — nếu không, bỏ qua (giữ tên cũ).
2. **Guard mới (phát hiện khi test với A015581 — A001897 Bách Trượng Hoài Hải):** nếu `name_vi` hiện tại
   đã có số từ KHÁC số ký tự `name_zh` (vd `name_zh='懷海'` 2 chữ nhưng `name_vi` đã là `'Bách Trượng Hoài
   Hải'` 4 từ, do `marcus_reference` gán sẵn) → bỏ qua, không ghép thêm địa danh (tránh trùng lặp "Bách
   Trượng Bách Trượng Hoài Hải").
3. Lấy `alt_names` qua `_t148_get_extra(person_id)` (đã load sẵn trong RAM từ `ttl_v2_source_records`,
   KHÔNG gọi HTTP nội bộ, KHÔNG đụng DB ghi).
4. Lọc còn alt_name có ĐÚNG 4 ký tự Hán, **và 2 ký tự đầu KHÔNG kết thúc bằng hậu tố hành chính chuẩn
   (州/郡/府/縣/道/路/省)** — guard mới thứ 2, phát hiện khi test A020304: `眉州黃龍` khớp "chính xác" 2 ký
   tự cuối == `name_zh='黃龍'` (vì chính `name_zh` của Hoàng Long LÀ tên núi, không phải pháp hiệu riêng —
   xem mục 2b) nhưng `眉州` (Mi/My Châu) là đơn vị hành chính, không phải núi/đạo tràng như quy tắc đòi
   hỏi — phải loại để Hoàng Long giữ nguyên đúng yêu cầu Admin.
5. Trong các ứng viên còn lại: ưu tiên khớp CHÍNH XÁC 2 ký tự cuối == `name_zh`; nếu không có, thử khớp
   phiên âm charwise (tra `CUSTOM_HANVIET`/`hanviet_fallback` đã nạp sẵn trong process, **không** gọi
   `_hanviet_charwise_translit()` trực tiếp để tránh side-effect ghi bảng `missing_hanzi` khi gặp chữ lạ —
   tự viết `_t530_charwise_readonly()` thuần đọc, chữ lạ thì coi là không khớp) == `name_vi` hiện tại.
6. Nếu có ĐÚNG 1 ứng viên khớp (ở cấp chính xác hoặc cấp phiên âm) → chọn; nếu 0 hoặc ≥2 ứng viên đồng
   hạng → không đoán, giữ tên cũ.
7. 2 ký tự đầu (địa danh) của ứng viên đã chọn phải tra được âm Hán-Việt đầy đủ (không ký tự lạ) — nếu
   không, bỏ qua toàn bộ, giữ tên cũ.
8. Kết quả: `primary = <âm Hán-Việt 2 ký tự đầu> + ' ' + name_vi`; gắn `name_source='DILA_ALTNAME'`,
   `alt_name_han=<biến thể Hán đã chọn>`, `is_formal_name=True` (để `_qlNodeLabel()` trong `places.html`
   dùng đúng field này mà không cần sửa frontend).

### 8.3 Kết quả — bảng trước/sau (đúng dữ liệu thật, qua browser)

**A020304 (Hoàng Long), tab Cây DILA — `ancestor-path?root=A001719&trees=dila`:**

| Đời | person_id | TRƯỚC (2 chữ, name_source) | SAU (name_source) |
|----|-----------|------|------|
| 33 | A001719 | Huệ Năng (DILA) | Huệ Năng (DILA, không đổi — đúng, không phải thiếu dữ liệu) |
| 34 | A003666 | Thanh Nguyên Hành Tư (TTL) | Thanh Nguyên Hành Tư (TTL, **không đổi**) |
| 35 | A010291 | Thạch Đầu Hy Thiên (TTL) | Thạch Đầu Hy Thiên (TTL, **không đổi**) |
| 36 | A010299 | Thích Đạo Ngộ (DILA) | Thích Đạo Ngộ (DILA, không đổi — tên gốc đã 4 chữ kiểu họ+pháp danh, khác cấu trúc núi+pháp hiệu) |
| 37 | A010427 | Long Đàm Sùng Tín (TTL) | Long Đàm Sùng Tín (TTL, **không đổi**) |
| 38 | A003868 | Đức Sơn Tuyên Giám (TTL) | Đức Sơn Tuyên Giám (TTL, **không đổi**) |
| 39 | A008167 | Toàn Khoát (DILA) | **Nham Đầu Toàn Khoát** (DILA_ALTNAME, `alt_name_han=巖頭全豁`) |
| 40 | A020172 | Huyền Tuyền (DILA) | Huyền Tuyền (DILA, không đổi — pháp hiệu gốc chỉ 1 âm `彥`, không có biến thể 2+2 khớp quy tắc) |
| 41 | A009468 | Hối Cơ (DILA) | **Hoàng Long Hối Cơ** (DILA_ALTNAME, `alt_name_han=黃龍誨機`) |
| 42 | A009467 | Kế Đạt (DILA) | **Hoàng Long Kế Đạt** (DILA_ALTNAME, `alt_name_han=黃龍繼達`) |
| 43 | A020304 | Hoàng Long (DILA) | Hoàng Long (DILA, **không đổi** — không có pháp hiệu riêng; ứng viên duy nhất `眉州黃龍` bị loại vì `州` là hậu tố hành chính) |

**A015581 (Nguyên Tịnh/Nguyên Tĩnh — đối chứng Admin nêu), tab Cây DILA, chuỗi dài hơn (22 nút):** kết quả
cuối `primary='Thiên Kính Nguyên Tịnh'`, `alt_name_han='天鏡原瀞'` — đúng ví dụ Admin đưa ra (ghi chú: chữ
đệm "Tịnh" ở đây là theo `marcus_reference.label_vi` đã có sẵn cho người này — khác `people.name_vi='Nguyên
Tĩnh'` — đây là hành vi CÓ SẴN của `_t86_person_info()` ưu tiên Marcus khi khác DILA, không liên quan
patch BUG-057, không sửa ở đây). Cùng chuỗi còn phát sinh thêm các nâng cấp hợp lệ khác (không được Admin
yêu cầu riêng nhưng đúng quy tắc, liệt kê để minh bạch): A003627 Nghĩa Huyền → "Lâm Tế Nghĩa Huyền"
(`臨濟義玄`), A004982 Duyên Chiểu → "Phong Huyệt Duyên Chiểu" (`風穴延沼`), A003723 Thủ Đoan → "Bạch Vân Thủ
Đoan" (`白雲守端`), A001032 Hành Đoan → "Nguyên Tẩu Hành Đoan" (`元叟行端`).

**Tab khác (Cây Marcus, Cây TTL, Chồng cây, consensus mặc định) — hồi quy, xác nhận KHÔNG đổi:** click tab
"Cây Marcus" cho A020304 → quicklist trả về đúng 2 chữ cũ cho đời 39–42 (Toàn Khoát/Huyền Tuyền/Hối Cơ/Kế
Đạt), không có `alt_name_han`; gọi API không kèm `trees=dila` (consensus) cũng xác nhận y hệt TRƯỚC khi
sửa (`name_source='DILA'` cho cả 5 người) — đúng yêu cầu "chỉ áp dụng tab Cây DILA".

### 8.4 Kiểm chứng trên trình duyệt thật (cổng 8096 — gateway tạm riêng cho BUG-057)

Không dùng cổng 8081/8082/5010 có sẵn (đang phục vụ các bug khác, không được đụng) — dựng tạm 1 cặp
app+gateway MỚI, KHÔNG sửa file nào ngoài worktree: `app.py` (đã patch, từ worktree) chạy ở cổng 5011, trỏ
`DB_PATH`/`_T412_TTL_DIR` sang đúng dữ liệu thật của cây chính (worktree không có bản đầy đủ `data/` —
cùng giới hạn đã nêu ở các bug trước); `local_gateway.py` (từ worktree, không đổi) chạy ở cổng 8096, phục
vụ frontend worktree + API → 5011. Không khởi động/dừng 5000/5001/8080/8081/8082/5010.

- `http://127.0.0.1:8096/daoanh/places.html?mode=lineage&focus=A020304&lm=tree` (tab "Cây DILA" mặc định)
  → ảnh chụp đúng 11 dòng như bảng mục 8.3 ("Đời thứ 39 - Nham Đầu Toàn Khoát", "Đời thứ 41 - Hoàng Long
  Hối Cơ", "Đời thứ 42 - Hoàng Long Kế Đạt", "Đời thứ 43 - Hoàng Long" không đổi).
- Click tab "Cây Marcus" → quicklist trả về 2 chữ cũ (hồi quy đúng, xem mục 8.3).
- `http://127.0.0.1:8096/daoanh/places.html?mode=lineage&focus=A015581&lm=tree` → dòng cuối (đang xem)
  "Thiên Kính Nguyên Tịnh", khớp alt_name_han `天鏡原瀞`.
- `read_console_messages(onlyErrors)` → không có lỗi JS ở cả 3 lần tải trên (A020304 tab DILA, tab Marcus,
  A015581). Lưu ý: dòng chữ "results is not defined" xuất hiện trong panel bên trái CẢ TRƯỚC VÀ SAU (đã
  đối chiếu với cổng 8082 — cây đang chạy KHÔNG có patch BUG-057 — cũng lỗi y hệt) → xác nhận đây là lỗi
  **có sẵn từ trước**, không do patch này gây ra, không sửa trong phạm vi BUG-057.
- `read_network_requests` xác nhận `GET /daoanh/api/monk/A020304/ancestor-path?root=A001719&trees=dila` và
  biến thể không kèm `trees=` (consensus) đều trả 200 OK với nội dung đúng như mục 8.3.

### 8.5 Trường hợp không khớp quy tắc (giữ nguyên, không suy đoán)

| person_id | Lý do không khớp |
|---|---|
| A020172 Huyền Tuyền | Pháp hiệu gốc trong `alt_names` chỉ có 1 ký tự (`彥`/Ngạn) — không có ứng viên 4 chữ cấu trúc "2+2" nào khớp `name_zh`/`name_vi` chính xác |
| A020304 Hoàng Long | Ứng viên duy nhất đủ 4 ký tự (`眉州黃龍`) bị loại vì `州` là hậu tố hành chính, không phải núi/đạo tràng — người này không có pháp hiệu riêng trong bất kỳ nguồn DILA nào |
| A001897 Bách Trượng Hoài Hải (phát sinh khi test đối chứng A015581) | `name_vi` đã có sẵn 4 từ (khác số ký tự `name_zh` 2 chữ) — guard chặn để không trùng lặp |

### 8.6 Còn lại / câu hỏi cho Admin

- Code đã chạy đúng trên dữ liệu thật qua browser, nhưng **CHƯA commit, CHƯA tích hợp `wt_integrate.py`,
  CHƯA đánh Done** — đúng yêu cầu.
- Vòng kiểm tra này tình cờ phát hiện thêm các nâng cấp hợp lệ khác trong chuỗi A015581 (Nghĩa Huyền, Duyên
  Chiểu, Thủ Đoan, Hành Đoan — mục 8.3) không nằm trong 5 người Admin nêu ban đầu — đúng theo đúng quy tắc
  chung đã chốt, không phải lỗi, nhưng Admin nên biết phạm vi ảnh hưởng rộng hơn 5 người ban đầu (mọi
  person không có TTL, tên 2 chữ, tab Cây DILA, có alt_name khớp quy tắc đều sẽ được nâng — đây CHÍNH LÀ
  mục đích của phương án 2, không phải side-effect ngoài ý muốn).
- Lỗi "results is not defined" trong panel bên trái là lỗi có sẵn, ngoài phạm vi BUG-057 — nêu ra để Admin
  biết, không tự sửa khi chưa có chỉ đạo riêng.
- Nếu Admin đồng ý giữ nguyên code này, bước tiếp theo là: QA độc lập (`daoanh-qa`) → Admin xác nhận DONE
  → tích hợp vào cây chính qua `wt_integrate.py`.

---

## 9. CẬP NHẬT 2026-11-20 (vòng 4+5) — Admin quyết 2 điểm, SIÊU THAY ĐỔI phạm vi

**Quyết định Admin:**
1. Pháp hiệu tiếng Việt dùng để ghép/so khớp PHẢI lấy từ `people.name_vi`, KHÔNG lấy từ
   `marcus_reference.label_vi`. A015581 phải hiện "Thiên Kính Nguyên **Tĩnh**" (không phải "Tịnh").
2. Áp dụng cho **TOÀN BỘ node của cây DILA** — bỏ hẳn mọi đường đọc tên từ TTL file cho `trees=dila` (kể cả
   đời 34/35/37/38 đang có TTL) — tên hiển thị PHẢI tính từ SQLite (`people` + `alt_names`), không phải
   "giữ TTL nếu không có kết quả khớp" như vòng 3 đã làm.

### 9.1 Thay đổi code (tiếp tục trong `daoanh/app.py`, cùng backup `app.py.before_bug057`)

1. `_t530_dila_altname_4char(person_id, name_zh, name_vi)` → đổi chữ ký thành
   `_t530_dila_altname_4char(conn, person_id)` — tự truy vấn `SELECT name_zh, name_vi FROM people WHERE
   id=?` bên trong, KHÔNG nhận name_zh/name_vi từ caller nữa (caller trước đó truyền `info.get('name_vi')`
   — giá trị này có thể đã bị `_t86_person_info()` ưu tiên `marcus_reference.label_vi` đè lên).
2. Trong `api_monk_ancestor_path()`, nhánh `view_name=='dila'`: đổi từ `_t412_resolve_display_name()` (tra
   TTL file trước) sang **`_t506_dila_only_display_name()`** — hàm đã có sẵn, được Admin duyệt T506
   (2026-11-01) cho đúng mục đích "Tab Cây DILA CHỈ hiện tên nguồn DILA, không bao giờ TTL/Marcus", hiện
   đang dùng cho `/lineage-tree?trees=dila` (đồ thị). Tái dùng nguyên hàm này cho ancestor-path (quicklist)
   → tên gốc của MỌI node giờ luôn từ `people.name_vi/name_zh`, không còn đường nào đọc TTL file trong
   nhánh `trees=dila` nữa. Các tab khác (Marcus/TTL/Chồng cây/consensus mặc định) vẫn dùng
   `_t412_resolve_display_name()` như cũ, không đổi.
3. **Bug phát hiện khi test (đã sửa):** `_t506_dila_only_display_name()` luôn trả `is_formal_name=False`
   (thiết kế gốc cho node đồ thị, không phải cho quicklist). `_qlNodeLabel()` (`places.html:6565`) chỉ tin
   `display_name.primary` khi `is_formal_name=true`; nếu False, UI rơi về field `name_vi` Ở CẤP NODE (do
   `_t86_person_info()` gắn — field này VẪN có thể bị `marcus_reference.label_vi` đè, vd A010291 node-level
   `name_vi='Hi Thiên'` trong khi `display_name.primary` đã đúng `'Thạch Đầu Hy Thiên'` từ
   `people.name_vi`). Sửa: ép `info['display_name']['is_formal_name'] = True` ngay sau khi lấy base từ
   `_t506_dila_only_display_name()`, để UI luôn tin `display_name.primary` (nguồn SQLite đã chọn đúng),
   không rơi về field cấp node có thể lẫn Marcus.
4. **Guard mới phát hiện khi mở rộng cho TOÀN BỘ node:** số thứ tự + "祖" (Tổ) = danh hiệu thứ bậc kế thừa
   (vd "六祖"=Lục Tổ="Tổ thứ 6"), KHÔNG phải núi/đạo tràng. A001719 Huệ Năng có alt_name "六祖惠能" khớp
   "chính xác" `last2==name_zh`, nếu không loại sẽ ra "Lục Tổ Huệ Năng" — SAI. Thêm tập
   `_T530_ORDINAL_CHARS = {'一','二',...,'十','初','末'}`, loại ứng viên có địa danh (2 ký tự đầu) kết thúc
   bằng "祖" VÀ bắt đầu bằng 1 trong các ký tự số thứ tự này. Phân biệt với "馬祖道一" (Mã Tổ Đạo Nhất) —
   "馬祖" là danh xưng riêng của 1 người cụ thể (không phải số+Tổ), vẫn hợp lệ, không bị loại.

### 9.2 Bảng đời 34/35/37/38 — kết quả SQLite (yêu cầu Admin mục 2)

| Đời | person_id | `people.name_zh/name_vi` | Tên TTL hiện tại (các tab khác, không đổi) | Kết quả SQLite (tab Cây DILA, SAU) | Khác nhau? |
|---|---|---|---|---|---|
| 34 | A003666 | `行思` / `Hàng Tư` | Thanh Nguyên **Hành** Tư (`TS-Thanh-Nguyen-Hanh-Tu.ttl`) | Thanh Nguyên **Hàng** Tư (`alt_name_han=青原行思`) | **KHÁC** — lệch chính tả "Hàng" (SQLite, từ `people.name_vi` gốc) vs "Hành" (TTL đã duyệt). `people.name_vi` của A003666 hiện đang lưu "Hàng Tư", không phải "Hành Tư" |
| 35 | A010291 | `希遷` / `Thạch Đầu Hy Thiên` | Thạch Đầu **Hy** Thiên (`TS-Thach-Dau-Hy-Thien.ttl`) | Thạch Đầu **Hy** Thiên (giá trị lấy thẳng từ `people.name_vi` — đã sẵn 4 từ trong DB, không cần qua `alt_names`) | **GIỐNG HỆT** — `people.name_vi` đã tự chứa đúng dạng đầy đủ |
| 37 | A010427 | `崇信` / `Sùng Tín` | Long Đàm Sùng Tín (`TS-Long-Dam-Sung-Tin.ttl`) | Long Đàm Sùng Tín (`alt_name_han=龍潭崇信`) | **GIỐNG HỆT** |
| 38 | A003868 | `宣鑑` / `Tuyên Giám` | Đức Sơn Tuyên Giám (`TS-Duc-Son-Tuyen-Giam.ttl`) | Đức Sơn Tuyên Giám (`alt_name_han=德山宣鑑`) | **GIỐNG HỆT** |

→ Chỉ đời 34 có khác biệt thật (lệch chính tả "Hàng"/"Hành" do chính `people.name_vi` lưu khác với bản TTL
đã duyệt trước đây) — **không tự sửa `people.name_vi` hay giữ lại "Hành Tư" từ TTL**, hiển thị đúng những gì
SQLite cho ra ("Hàng Tư") theo đúng chỉ đạo, và báo rõ sự khác biệt này ở đây để Admin quyết (có thể là lỗi
chính tả cần sửa trong chính `people.name_vi`, nằm ngoài phạm vi code của BUG-057 — BUG-057 chỉ đọc, không
ghi DB).

### 9.3 Danh sách người có `people.name_vi` KHÁC `marcus_reference.label_vi` (yêu cầu Admin mục 1)

Kiểm trong 2 chuỗi đã test (A020304: 11 người, A015581: 22 người, tổng 32 người không trùng) — tìm được
8 người có 2 nguồn khác nhau; với patch này cả 8 đều hiển thị đúng theo `people.name_vi` (không còn lấy từ
Marcus):

| person_id | `people.name_vi` (dùng) | `marcus_reference.label_vi` (KHÔNG dùng nữa) |
|---|---|---|
| A003666 (đời 34) | Hàng Tư | Hành Tư |
| A010291 (đời 35) | Thạch Đầu Hy Thiên | Hi Thiên |
| A004015 (Hoài Nhường/Nhượng, chuỗi A015581) | Hoài Nhường | Hoài Nhượng |
| A003623 (Mã Tổ Đạo Nhất, chuỗi A015581) | Đạo Nhất | Mã Tổ Đạo Nhất |
| A000490 (Hơi/Hi Vận, chuỗi A015581) | Hơi Vận | Hi Vận |
| A004981 (Tuệ/Huệ Ngung, chuỗi A015581) | Tuệ Ngung | Huệ Ngung |
| A001032 (Hành/Hàng Đoan, chuỗi A015581) | Hàng Đoan | Hành Đoan |
| A015581 (Nguyên Tĩnh/Tịnh — case Admin nêu) | Nguyên Tĩnh | Nguyên Tịnh |

Đây chỉ là danh sách trong phạm vi 2 chuỗi đã test qua browser thật (32 người), KHÔNG phải toàn bộ DB —
nếu Admin muốn biết đầy đủ trên ~48.000 người cần 1 lượt quét riêng (không nằm trong phạm vi UI panel này).

### 9.4 Kết quả cuối — bảng trước/sau đầy đủ A020304 (tab Cây DILA)

| Đời | person_id | SAU (vòng 5, cuối cùng) |
|---|---|---|
| 33 | A001719 | Huệ Năng (không đổi — ứng viên `六祖惠能` bị loại vì "六祖" là thứ bậc, không phải núi) |
| 34 | A003666 | **Thanh Nguyên Hàng Tư** (khác TTL "Hành Tư" — xem mục 9.2) |
| 35 | A010291 | Thạch Đầu Hy Thiên (giống TTL, từ `people.name_vi` trực tiếp) |
| 36 | A010299 | Thích Đạo Ngộ (không đổi) |
| 37 | A010427 | Long Đàm Sùng Tín (giống TTL) |
| 38 | A003868 | Đức Sơn Tuyên Giám (giống TTL) |
| 39 | A008167 | **Nham Đầu Toàn Khoát** |
| 40 | A020172 | Huyền Tuyền (không đổi, không khớp quy tắc) |
| 41 | A009468 | **Hoàng Long Hối Cơ** |
| 42 | A009467 | **Hoàng Long Kế Đạt** |
| 43 | A020304 | Hoàng Long (không đổi) |

A015581 (đối chứng): **"Thiên Kính Nguyên Tĩnh"** — xác nhận bằng `fetch()` trực tiếp trong console trình
duyệt, `display_name.primary` = chuỗi UTF-8 chính xác "Thiên Kính Nguyên Tĩnh" (ĩ tilde, không phải ị dấu
nặng) — đúng yêu cầu Admin mục 1.

### 9.5 Kiểm chứng trình duyệt (cổng 8096/5011, đã dừng sau khi xong)

- Ảnh A020304 tab "Cây DILA": đúng bảng 9.4, đời 34 hiện "Thanh Nguyên Hàng Tư" (khác TTL, đúng kỳ vọng).
- Ảnh A020304 tab "Cây Marcus" (hồi quy): đời 34/35/37/38 vẫn đúng TTL ("Thanh Nguyên **Hành** Tư"...), đời
  39-42 vẫn 2 chữ cũ — xác nhận các tab khác không bị ảnh hưởng.
- Ảnh A015581 tab "Cây DILA": dòng cuối "Thiên Kính Nguyên Tĩnh"; xác nhận lại bằng `fetch()` console.
- `read_console_messages(onlyErrors)` → không có lỗi JS mới ở mọi lần tải trên.
- `read_network_requests` xác nhận toàn bộ request `ancestor-path?...&trees=dila` trả 200 OK, nội dung
  đúng như bảng 9.4/9.2.
- **Đã dừng server tạm cổng 5011 (app vá) và 8096 (gateway)** sau khi kiểm xong — xác nhận lại bằng
  `Get-NetTCPConnection` không còn tiến trình lắng nghe 2 cổng này. KHÔNG đụng 8080/8081/8082/5010 (đã kiểm
  tra vẫn đúng PID như trước, không bị khởi động lại).

### 9.6 Còn lại / câu hỏi cho Admin

- Đời 34 (A003666) là trường hợp duy nhất SQLite cho kết quả KHÁC TTL hiện tại — do `people.name_vi` đang
  lưu "Hàng Tư" thay vì "Hành Tư". Cần Admin quyết: (a) chấp nhận hiển thị "Hàng Tư" ở tab Cây DILA (đúng
  chỉ đạo "mọi tên từ SQLite, không đọc TTL"), hay (b) coi đây là lỗi chính tả trong `people.name_vi` cần
  sửa riêng (ngoài phạm vi code BUG-057 — sẽ là 1 thay đổi DATA, cần Admin duyệt riêng, không tự ý sửa).
- Phạm vi ảnh hưởng thực tế: TOÀN BỘ node hiển thị trong tab Cây DILA (không giới hạn 11/22 người đã test)
  — đúng theo yêu cầu "áp dụng cho TOÀN BỘ node", nhưng cũng đồng nghĩa nhiều người khác ngoài phạm vi test
  trực tiếp của báo cáo này cũng sẽ đổi theo cùng quy tắc — Admin nên yêu cầu QA (`daoanh-qa`) quét rộng hơn
  trước khi tích hợp nếu muốn chắc chắn không có trường hợp lạ khác (vd thêm 1 guard loại-trừ nào đó chưa
  lường tới, giống 2 guard "hành chính" và "số thứ tự+Tổ" đã phát hiện qua testing lần này).
- Lỗi "results is not defined" vẫn còn, có sẵn từ trước, ngoài phạm vi BUG-057.

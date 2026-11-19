# Audit / Bug Fix Report — BUG-053: Panel "Pháp hệ" thứ tự dòng truyền thừa + kiểm số đời trùng

> Lưu tại `docs/BUG-053_PHAP_HE_ORDER_AND_GENERATION_CHECK_REPORT.md`.
> Worktree: `wt/bugs`. Chưa tích hợp vào cây chính, chưa Admin xác nhận DONE.

## 0. Yêu cầu gốc

Route/case: `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A013813`
(Pháp hệ · 天童如淨 Thiên Đồng Như Tịnh, DILA ID `A013813`).

Hiện trạng (trước fix) — panel trái hiển thị:
1. Truyền Thừa Tào Động · Đời thứ 14
2. Truyền Thừa Thiền Tông · Đời thứ 51
3. Truyền Thừa Lâm Tế Tông · Đời thứ 14

Yêu cầu:
1. Sắp lại thứ tự: Thiền Tông(51) → Tào Động(14) → Lâm Tế Tông(14).
2. Kiểm tra nguồn dữ liệu: một vị không thể vừa là đời 14 Tào Động vừa là đời 14 Lâm Tế — số đời có đúng không?

## 1. Vị trí audit (thực tế, không đoán)

| Hạng mục | File / Schema / Endpoint thực tế |
|----------|----------------------------------|
| Data source | `data/lineage_edge_assertions` (cạnh `dila:teacher_of`, DILA) + `generation_v2_scheme_revisions` (mốc/hệ đếm) — đọc qua `data/lineage.db` thật (cây chính, read-only) |
| API endpoint | `GET /daoanh/api/admin/ttl_v2/generation/calculate/<aid>` — đăng ký trong `api_generation_v2.py:34` |
| Resolver / logic | `src_python/generation_engine_v2.py` — `schemes()` (dòng 172, order), `parents()` (dòng 197, duyệt cạnh), `compute()` (dòng 235, tính số đời theo DAG), `calculate_all()` (dòng 340) |
| Component / renderer | `admin/places-generation-v2.js` — IIFE, hàm `renderInto()` (dòng 11) |
| Schema contract | API trả `{ok, report:{person_id, results:[{scheme_id, label, number, status, provenance.witnesses, ...}]}}` — không đổi |

## 2. Root cause (đã xác minh)

### 2a. Thứ tự hiển thị — lớp **renderer**

`renderInto()` trước đây KHÔNG sort — render thẳng theo thứ tự mảng `results` API trả. Mảng đó đến từ `calculate_all()` → `schemes(conn)`:

```python
# src_python/generation_engine_v2.py:172-181
def schemes(conn):
    ...
    for row in conn.execute('''SELECT s.* FROM generation_v2_scheme_revisions s
      JOIN (SELECT scheme_id,max(revision) revision FROM generation_v2_scheme_revisions GROUP BY scheme_id) x
      ON s.scheme_id=x.scheme_id AND s.revision=x.revision ORDER BY s.scheme_id'''):
```

`ORDER BY s.scheme_id` = alphabet theo **mã hệ đếm**, không phải số đời:

```
caodong | Tào Động | ...
chan_ca_diep_1 | Thiền Tông · Ca Diếp 1 | ...
linji | Lâm Tế Tông | ...
```

→ "Tào Động" (caodong) luôn đứng trước "Thiền Tông" (chan_ca_diep_1) vì `c` < `c`... thực ra "caodong" < "chan_ca_diep_1" theo alphabet (`ca` < `ch`), hoàn toàn ngẫu nhiên, không phản ánh ý nghĩa "hệ tổng quát đứng trước hệ nhánh". Đây đúng là lớp **renderer** (UI), không phải data sai.

### 2b. Nghi vấn trùng "đời 14" — lớp **data/resolver** (đã điều tra, chưa sửa)

Gọi API thật (server cây chính đang chạy, đọc DB thật):

```
GET /daoanh/api/admin/ttl_v2/generation/calculate/A013813 → 200 OK
caodong (Tào Động)          number=14  status=candidate
chan_ca_diep_1 (Thiền Tông) number=51  status=candidate
chan_phat_1 (Thích Ca 1)    number=52  status=candidate  (bị UI ẩn — quy ước "Thích Ca 1 = Ca Diếp 1 + 1")
fayan / guiyang             number=null status=unreachable
linji (Lâm Tế Tông)         number=14  status=candidate
linji_chucthanh/yangqi, yunmen  number=null  status=missing_anchor/unreachable
```

So `provenance.witnesses` của 2 hệ `caodong` và `linji` — cả 2 đường chứng minh (person_ids, từ mốc gốc tới A013813) đều đi qua **cùng 7 người cuối, theo đúng cùng thứ tự**:

```
caodong: A009489(Lương Giá,1) → A010588 → A020826 → A020827 → A003665 → A004661(Cảnh Huyền)
         → A004017(Pháp Viễn) → A001466(Nghĩa Thanh) → A001539(Đạo Khải) → A000084(Tử Thuần)
         → A006941(Thanh Liễu) → A014330(Tông Giác) → A014688(Trí Giám) → A013813(Như Tịnh)   [14 nút, 13 cạnh ⇒ 1+13=14]

linji:   A003627(Nghĩa Huyền,1) → A004980 → A004981 → A004982 → A004983 → A010933(Quy Tỉnh)
         → A004017(Pháp Viễn) → A001466(Nghĩa Thanh) → A001539(Đạo Khải) → A000084(Tử Thuần)
         → A006941(Thanh Liễu) → A014330(Tông Giác) → A014688(Trí Giám) → A013813(Như Tịnh)   [14 nút, 13 cạnh ⇒ 1+13=14]
```

Cả 2 đường hội tụ tại `A004017` (法遠 Pháp Viễn) và **từ đó về sau là cùng một chuỗi 7 người y hệt**. Tra `people.name_zh/name_vi` xác nhận 7 người này — Nghĩa Thanh, Đạo Khải, Tử Thuần, Thanh Liễu, Tông Giác, Trí Giám, Như Tịnh — đều là các vị được công nhận trong sử Thiền tông thuộc dòng **TÀO ĐỘNG** (không phải Lâm Tế).

**Nguyên nhân kỹ thuật:** `parents()` (`generation_engine_v2.py:197-233`) duyệt mọi cạnh `lineage_edge_assertions` có `source_code='DILA'`, `relation_type='da:isTeacherOf'`, `raw_relation_type='dila:teacher_of'`, `status='active'`, `mapping_verified=1` — một loại cạnh chung cho **mọi kiểu quan hệ thầy-trò**, không phân biệt "bổn sư thế độ/ấn chứng" với "truyền pháp hộ" (代付).

Pháp Viễn (A004017, Phù Sơn Pháp Viễn 浮山法遠) có bổn sư là Diệp Huyền Quy Tỉnh (葉縣歸省, `A010933`) — đúng là dòng Lâm Tế (khớp với phần trên của đường `linji`). Nhưng Pháp Viễn còn được biết đến qua một sự kiện nổi tiếng trong sử Thiền tông: Đại Dương Cảnh Huyền (大陽警玄, `A004661`) — Tổ Tào Động đời cuối không có người nối pháp đủ điều kiện — đã nhờ Pháp Viễn (dù thuộc dòng khác) **truyền pháp thay** (代付) giáo pháp Tào Động cho Đầu Tử Nghĩa Thanh (投子義青, `A001466`). Vì DB chỉ có 1 loại cạnh `teacher_of` cho cả hai việc, thuật toán duyệt-ngược từ Như Tịnh lên tới Pháp Viễn, rồi **tiếp tục ngược lên theo nhánh bổn sư cá nhân của Pháp Viễn** (vốn là Lâm Tế) — khiến toàn bộ 7 Tổ Tào Động phía dưới cũng có một con đường hợp lệ tới mốc gốc Lâm Tế, nên được gán luôn 1 số đời "Lâm Tế Tông".

**Đây KHÔNG phải lỗi tính toán sai** (số 14/14 tính đúng theo đúng số cạnh trong đồ thị hiện có), mà là **artefact từ một cạnh truyền-pháp-hộ dùng chung loại quan hệ generic** — khiến một chuỗi người thực tế thuộc Tào Động bị đếm trùng thêm vào hệ Lâm Tế. Bản thân engine đã tự đánh dấu cả 3 kết quả `status: "candidate"` (chưa `derived_reviewable`) kèm message "còn mốc/teacher nguồn cần duyệt truyền pháp" — tức **hệ thống đã biết số này chưa được duyệt**, chỉ là UI hiện "Đời thứ N" đồng nhất, không phân biệt trực quan candidate vs đã duyệt.

File `generation_engine_v2.py` dòng 2-6 (docstring) đã tự nêu rõ giới hạn thiết kế này: *"Teacher chung của DILA cho ứng viên; không tự nâng thành truyền pháp verified."*

**Cơ chế loại trừ đã có sẵn, dùng cho ca tương tự (T270):** `dharma_excluded_edge_ids()` + `data/dharma_edges.json` — loại cạnh có nhãn `tham_hoc` đã được TTL xác nhận không phải truyền pháp, khỏi `parents()`. Cơ chế này **về nguyên tắc có thể mở rộng** để loại cạnh Pháp Viễn→Nghĩa Thanh khỏi đồ thị đếm của hệ `linji` (giữ nguyên cho hệ `caodong`, vì đó đúng là đường thật) — nhưng đây là quyết định học thuật (cần đối chiếu nguồn sử liệu, không tự suy diễn bằng LLM, đúng theo `docs/rules/data-integrity.md` "Không tự dịch/suy hành động từ raw Hán bằng LLM"), **nằm ngoài phạm vi bug này**.

## 3. Data/API contract trước → sau

| | Trước | Sau |
|--|-------|-----|
| Data (`generation_v2_scheme_revisions`, `lineage_edge_assertions`) | không đổi | không đổi |
| API response (`/generation/calculate/<aid>`) | không đổi (results order vẫn `ORDER BY scheme_id`) | không đổi — fix chỉ ở renderer, API giữ nguyên hợp đồng |
| UI render order | thứ tự `results` thô (alphabet scheme_id) | `results` lọc rồi **sort theo `number` giảm dần**, ổn định (stable sort) |

## 4. Files changed

- `admin/places-generation-v2.js` — hàm `renderInto()`: thêm 1 dòng sort + comment giải thích, ngay sau bước filter `visible` hiện có. Không đổi filter "ẩn Thích Ca 1", không đổi nhánh `results` rỗng (giữ nguyên fix BUG-027).

```js
visible=visible.slice().sort(function(a,b){return b.number-a.number;});
```

## 5. Migration / import / dry-run / rollback

Không chạm DB, không migration. Revert: bỏ 2 dòng vừa thêm (comment + sort) trong `renderInto()`, khôi phục hành vi cũ (không sort).

## 6. Test cases & kết quả

| Case | Input | Expected | Actual | PASS/FAIL |
|------|-------|----------|--------|-----------|
| Case yêu cầu (A013813, 3 kết quả hợp lệ) | `focus=A013813` | Thiền Tông(51) → Tào Động(14) → Lâm Tế Tông(14) | DOM thật (harness, dữ liệu thật): đúng thứ tự trên | ✅ |
| Fallback — 1 kết quả | `visible.length===1` | sort no-op, hiện 1 dòng như cũ | đọc code: `sort` trên mảng 1 phần tử không đổi gì | ✅ (suy luận từ code, không có case thật 1-kết-quả để click) |
| Fallback — 0 kết quả hợp lệ nhưng có `results` (BUG-027) | `visible.length===0 && results.length>0` | giữ `wrap` hiện, container trống (không đổi) | code path không đụng tới (nằm sau dòng sort, vẫn chạy `if(!visible.length)` như cũ) | ✅ (đọc code xác nhận không đổi nhánh này) |
| Fallback — 0 `results` (API lỗi/không data) | `results.length===0` | ẩn `wrap` như cũ | không đổi | ✅ (đọc code xác nhận) |

Chi tiết phương pháp verify (BEFORE/AFTER) — xem mục 8.

## 7. Limitation / data gap còn lại

- **Chưa click qua `places.html` thật dựng từ chính worktree `wt/bugs`** — worktree không có `data/lineage.db` (gitignored, 1,8GB; thư mục `data/` cây chính nặng 33GB không copy được trong phạm vi bug UI nhỏ này). Bằng chứng AFTER dùng harness QA tĩnh (xem mục 8) thay vì toàn bộ `places.html` thật. **Cần re-verify bằng click `places.html` thật ngay sau khi tích hợp vào cây chính** (qua `scripts/wt_integrate.py`, có Admin duyệt).
- **Nghi vấn "đời 14 trùng 2 tông" đã điều tra xong root cause, KHÔNG sửa.** Cần Admin quyết: (a) mở việc riêng loại cạnh Pháp Viễn→Nghĩa Thanh khỏi đồ thị đếm `linji` bằng cơ chế `dharma_edges.json` có sẵn (T270), (b) chỉ thêm badge UI phân biệt `candidate` (chưa duyệt) vs số đã duyệt, hoặc (c) giữ nguyên + chỉ ghi chú. Không tự chọn phương án vì đây là quyết định học thuật/nghiệp vụ.
- Chưa kiểm tra tác động của fix sort tới các entity khác có ≥2 kết quả hợp lệ với `number` khác nhau không trùng (chỉ kiểm bằng đọc code, chưa chạy thêm case thật khác A013813, vì không có DB thật trong worktree để tự truy vấn danh sách entity phù hợp).

## 8. Phương pháp verify — bằng chứng chi tiết

### 8a. BEFORE — click thật trên server cây chính (chỉ đọc)

- Điều hướng (Claude Browser pane) tới `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A013813` — server đang chạy sẵn từ cây chính (`local_gateway.py` cổng 8080 → `app.py` 5000), **không ghi gì vào cây chính**, chỉ load trang.
- Screenshot panel: đúng thứ tự lỗi Admin mô tả — "Truyền Thừa Tào Động · Đời thứ 14" / "Truyền Thừa Thiền Tông · Đời thứ 51" / "Truyền Thừa Lâm Tế Tông · Đời thứ 14".
- Network log thật (`read_network_requests`): `GET http://127.0.0.1:8080/daoanh/api/admin/ttl_v2/generation/calculate/A013813 → 200 OK`.

### 8b. Vì sao không test trực tiếp AFTER trên cây chính

Hệ thống có hook chặn mọi lệnh ghi/git nhắm vào cây chính (xác nhận bằng thử nghiệm thật — lệnh `cp` backup vào `docs/sessions/.../` ở cây chính bị chặn với thông báo *"CHẶN: lệnh ghi/git nhắm vào cây chính. Chạy trong worktree riêng; tích hợp vào cây chính chỉ qua scripts/wt_integrate.py."*). Vì vậy **không thể** tạm sửa file ở cây chính để test qua server 8080 dù có ý định revert lại sau.

### 8c. AFTER — harness QA tĩnh (nằm ngoài cả worktree lẫn cây chính, trong scratchpad phiên làm việc)

Vì worktree `wt/bugs` không có `data/lineage.db` (không boot được `app.py` thật — cần 33GB `data/`), dựng 1 server tĩnh tối giản (Python `http.server`, không phải Flask/app.py thật) chỉ phục vụ đúng 3 thứ, không tính toán hay bịa gì:

1. `GET /` → trang harness HTML tối giản, có đúng khung DOM `#lineage-gen-v2-inline` / `#lineage-gen-v2-body` mà `places.html` thật dùng.
2. `GET /admin/places-generation-v2.js` → **đọc trực tiếp file đã sửa trong `wt/bugs`** (không copy tay, luôn phản ánh đúng code hiện tại).
3. `GET /daoanh/api/admin/ttl_v2/generation/calculate/A013813` → **JSON fixture = response THẬT đã `curl` từ API đang chạy ở cây chính** trước khi sửa code (lưu nguyên văn tại `docs/sessions/2026-11-19/BUG-053_A013813_generation_calculate_response.json`, 403.409 byte, không chỉnh sửa).

Trang harness gọi đúng hook public `window._ptdaLoadGenerationV2('A013813')` — đúng hàm mà `places.html` thật gọi khi người dùng chọn 1 node (xem comment trong chính file: *"Expose load() để places.html gọi thẳng"*). Không có bất kỳ dòng nào override `innerHTML`/state để giả kết quả — toàn bộ thứ tự hiển thị là do `renderInto()` thật trong file thật tính ra từ dữ liệu thật.

- Screenshot: panel hiện đúng 3 dòng theo thứ tự `Truyền Thừa Thiền Tông · Đời thứ 51` → `Truyền Thừa Tào Động · Đời thứ 14` → `Truyền Thừa Lâm Tế Tông · Đời thứ 14`.
- Network log thật: `GET http://127.0.0.1:8099/daoanh/api/admin/ttl_v2/generation/calculate/A013813 → 200 OK`.
- Server tạm đã dừng sau khi test xong (`Stop-Process`), không để lại tiến trình chạy nền.

**Khác biệt so với "click thật trên `places.html` integrated":** harness chỉ tải đúng panel cần kiểm (không tải toàn bộ bản đồ/search/nexus của `places.html`), dùng fixture JSON tĩnh thay vì SQLite thật trả về trực tiếp. Đây là giới hạn đã nêu rõ ở mục 7, cần re-verify đầy đủ sau khi tích hợp.

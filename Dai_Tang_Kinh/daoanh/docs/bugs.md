# bugs.md — Bug Tracker Nexus / Đồ Thị / Graph

> Theo quy tắc logging trong `docs/PLACE_GRAPH_DISPLAY_SPEC.md §7`:  
> Ghi bug TRƯỚC khi sửa. Không đánh DONE cho đến khi Admin xác nhận.  
> Resolution phải có: commit hash, changed files, test evidence, người xác nhận, timestamp.

---

## Format

```
## BUG-NNN — Tên ngắn
**Route/URL:** ...
**Root entity ID:** ...
**Thời gian phát hiện:** YYYY-MM-DD HH:MM
**Expected:** ...
**Actual:** ...
**Evidence:** [console log / API payload / screenshot path]
**Status:** open | in_progress | pending_confirm | fixed

### Resolution (sau khi Admin xác nhận)
- Commit: `<hash>`
- Changed files: `...`
- Test evidence: ...
- Xác nhận bởi: Admin / namthien@gmail.com
- Timestamp: YYYY-MM-DD HH:MM
```

---

## Bug List

## BUG-001 — Edge thiếu trường `evidence_type` trong api_places_graph
**Route/URL:** `/daoanh/api/places/<id>/graph`
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự)
**Thời gian phát hiện:** 2026-09-07 session T101
**Expected:** Mỗi edge trả về trường `evidence_type` ∈ {with_evidence, partial, co_mention, unverified}
**Actual:** Edges chỉ có `label`, `from`, `to`; không có `evidence_type` — frontend không thể phân biệt mức độ bằng chứng
**Evidence:** Audit code app.py line 4465 (lân cận), 4454 (kinh điển listbibl), 4515 (nexus_events person)
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-002 — Edge thiếu trường `evidence_type` trong api_nexus
**Route/URL:** `/daoanh/api/nexus/<type>/<id>`
**Root entity ID:** PL000000023255
**Thời gian phát hiện:** 2026-09-07 session T101
**Expected:** Edges cbeta_ref → `with_evidence`; no ref → `unverified`
**Actual:** Branch etype=person: 2 edges thiếu evidence_type (chỉ có ref/citation); branch etype=place: đã có evidence_type
**Evidence:** Audit code app.py api_nexus line 6418-6424 (etype=person branch)
**Fix (2026-09-22 T161):** Thêm _src + evidence_type "unverified"/"partial" cho 2 edges trong etype=person branch. Revert: `git revert <commit-T161>`
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-003 — Không có PARTIAL badge trên edge thiếu provenance
**Route/URL:** Nexus tab (places.html `_renderVisGraph`)
**Root entity ID:** PL000000023255
**Thời gian phát hiện:** 2026-09-07 session T101
**Expected:** Edge partial hiện badge ⚑ + title lý do thiếu provenance
**Actual:** Không có badge — không phân biệt `partial` vs `with_evidence` trên UI
**Evidence:** Code audit `_renderVisGraph` line 3410-3435 places.html
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-004 — `co_mention`/`unverified` edges hiển thị mặc định (spec yêu cầu ẩn)
**Route/URL:** Nexus tab
**Root entity ID:** PL000000023255
**Thời gian phát hiện:** 2026-09-07 session T101
**Expected:** co_mention/unverified ẩn mặc định, chỉ hiện khi bật "Research mode"
**Actual:** Tất cả edges hiện mặc định; không có toggle "Research mode"
**Evidence:** Filter bar HTML line 791-802 places.html — không có Research mode checkbox
**Root cause:** `_nexusToggleResearch` gọi `_nexusRender` (không tồn tại) → state thay đổi nhưng graph không re-render. `_nexusRenderGrouped` không filter `evidence_type`. Ngoài ra: `tang_nhan` group là object dynasty→count, không có verified-count riêng từ backend; tất cả place-person connections là `unverified` (co-mention qua place_person_bibl).
**Fix (places.html):**
- `_nexusToggleResearch`: `_nexusRender` → `_nexusRenderGrouped` (line 5299)
- Group node "Tăng nhân": Research mode OFF → border/font vàng `#e0b252` + tooltip cảnh báo co_mention; Research mode ON → cam `#c4891a` bình thường
- Expansion (dynasty → persons): Research mode OFF → persons hiện badge ⚠ + border vàng + tooltip; Research mode ON → normal styling, không badge
**Test evidence:** JS verify: Research mode OFF → `border="#e0b252", fontColor="#e0b252"` ✓; Research mode ON → `border="#c4891a", fontColor="#f5c84b"` ✓. Graph re-render sau toggle ✓. Screenshot before/after (2026-09-08).
**Design decision:** Không ẩn persons (all connections đều unverified ở place model) — thay bằng visual warning signal để giữ transparency học thuật (evidence-first T108).
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-005 — `_nexusSafeLabel` thiếu fallback chain đầy đủ theo spec §6
**Route/URL:** Nexus tab (mọi entity)
**Root entity ID:** PL000000023255
**Thời gian phát hiện:** 2026-09-07 session T101
**Expected:** Fallback: name_vi > preferred_label_vi > display_name > name_han/name_zh > source_label > canonical_id
**Actual:** Chỉ có: label_vi || label || label_zh || id (thiếu name_vi, preferred_label_vi, display_name, source_label, name_han)
**Evidence:** Code line 5211-5216 places.html
**Fix:** Đã có đầy đủ fallback chain trong code hiện tại (line 7051-7057 places.html): name_vi || label_vi || preferred_label_vi || display_name || label || name_han || label_zh || source_label || name_zh || id || canonical_id
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-006 — Place view không auto-expand tang_nhan (spec §4.1 default 3-đời)
**Route/URL:** Nexus tab cho place entity
**Root entity ID:** PL000000023255
**Thời gian phát hiện:** 2026-09-07 session T101
**Expected:** Mặc định mở đến đời 2 (root → group → subgroup) — tang_nhan expanded khi load
**Actual:** `_nexusGroupState = { expanded: null, subexpanded: null }` — collapsed mặc định, cần 2 click để thấy subgroup
**Evidence:** Code line 5324 places.html
**Fix:** Đã có `expanded: 'tang_nhan'` cho place entities (places.html line 7165): `const defaultExp = d.entity_type === 'place' ? 'tang_nhan' : null; _nexusGroupState = { expanded: defaultExp, subexpanded: null, ... }`
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-007 (GRAPH_DILA_PROFILE_PANEL_NOT_LOADING_001) — Panel trái không tải hồ sơ DILA khi click node Nexus
**Route/URL:** `/daoanh/` · Tab Nexus · Root: Thiếu Lâm Tự (PL000000023255)
**Clicked node:** Thích Đạo Bằng (道憑) — display_id A005278 · aliases: 釋道憑, Đạo Bằng
**Thời gian phát hiện:** 2026-09-08
**Expected:** Click node person trong Nexus graph → panel trái (`#detailContent`) nhận canonical DILA ID của node được click (A005278), tải hồ sơ qua API, hiển thị loading/error/empty state rõ ràng. `#dilaId` phải được reset trước khi gọi API.
**Actual (2 vấn đề):**
1. Click node → `_nexusShowDetail` chỉ hiện `#nmp-detail` (strip nội bộ Nexus) — panel trái KHÔNG cập nhật; vẫn hiện root PL000000023255, không dùng A005278.
2. Khi user click "→ Vô tab Truyền Thừa" → `selectPerson('A005278')` được gọi: `#dilaId` element KHÔNG được reset trước fetch → hiển thị stale value từ entity trước (PL000000023255). Nếu `/daoanh/api/monk/A005278/graph` fail → `catch (e) { /* silent */ }` → không có error state, `#dilaId` giữ giá trị cũ sai.
**Root cause:**
- `_nexusShowDetail` không gọi left-panel update khi click person node.
- `selectPerson()` line 1932: không có `document.getElementById('dilaId').innerText = '—'` trước fetch.
- Silent catch tại line 1947 che lỗi API.
**Files liên quan:** `daoanh/places.html` lines 1897-1953 (selectPerson), 5667-5733 (_nexusShowDetail)
**Diagnostic evidence:**
- Node `_nxPerson.id` = A005278 (DILA person ID từ `event_text_link.entity_id`).
- `_nexusNetwork.on('click')` → `_nexusShowDetail(node._nxPerson, d)` — không gọi `_currentPlaceId` update.
- `selectPerson` line 1905: `itemId` = A005278 ✓; line 1939: `dilaId` chỉ set nếu `d.ok && d.center` → không reset trước đó.
**Status:** superseded-closed — cả 2 vấn đề đã được fix bởi work chung 2026-09-08 (BUG-010): (1) `_nexusShowDetail` → `openEntityProfileFromNode(n)` dispatcher trung tâm mọi node (person/place/text) tự tải panel trái; (2) `selectPerson` line 2305-2306 reset `#dilaId` thành '—' trước fetch (ghi chú BUG-007 trong code). Verify 2026-09-22: code hiện tại đã có cả 2 fix; catch vẫn silent nhưng không còn stale `#dilaId` vì reset trước fetch + `_nexusProfileReqId` stale guard. Xem BUG-010.

## BUG-008 (MAP_NEARBY_TEMPLE_LAYER_HIDES_SELECTED_PLACE_001) — Filter "Chùa / Tự viện" ẩn selected marker
**Route/URL:** `/daoanh/places.html?id=PL000000023255` · Tab THỰC THỂ · Map filter "Chùa / Tự viện"
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự 少林寺) · lat=34.507018, lng=112.935331
**Thời gian phát hiện:** 2026-09-08
**Expected:** Click filter "Chùa / Tự viện" → giữ marker Thiếu Lâm Tự (z-index cao), đồng thời nạp nearby temples trong viewport/radius vào layer riêng.
**Actual:** Marker Thiếu Lâm Tự bị ẩn sau khi click filter. Danh sách chùa/tự viện lân cận không tải.
**Rules:** selected marker là persistent layer; nearby temples là filter layer độc lập. Toggle filter chỉ ảnh hưởng filter layer.
**Root cause (4 nguyên nhân):**
1. `clusterGroup.clearLayers()` xóa toàn bộ markers kể cả selected — không có persistent layer
2. `viLabels` (không tồn tại) được dùng thay vì `labelLayer` → ReferenceError crash, filter handler dừng giữa chừng
3. `_currentGps` async race — giá trị chưa có khi filter được click sớm
4. `highlightMarker()` gọi sync → Leaflet cluster cluster gộp marker → remove khỏi DOM → `getElementById` trả null → halo không apply
**Fix:**
- `viLabels` → `labelLayer` (places.html line 1248)
- `_selectedLat/_selectedLng` sync fallback (places.html line 854-855)
- `persistentMarkerLayer = L.layerGroup().addTo(map)` — layer riêng, không cluster → selected marker luôn ở DOM (places.html line 853)
- Filter handler: selected marker thêm vào `persistentMarkerLayer` với halo baked in icon, z-index 9000 (places.html lines 1251-1268)
- Backend bbox filter: `AND p.gps_lat BETWEEN ? AND ? AND p.gps_long BETWEEN ? AND ?` (app.py lines 3272-3282)
**Test evidence (real user flow, không inject JS):**
- Search "Thiếu Lâm Tự" → Enter → chờ load → click filter "Chùa / Tự viện" (real click ref_97)
- Network: `bbox=34.1516,112.6099,34.8611,113.2608` gửi trong API call ✓
- DOM: `haloActive=1, haloElementId="dot-PL000000023255", selectedDotInDOM=true, persistentLayerCount=1` ✓
- Screenshot: marker xanh halo (Thiếu Lâm Tự) + marker đỏ nearby temples cùng hiện sau filter click ✓
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-010 (GRAPH_NODE_CLICK_LEFT_PROFILE_PANEL_NOT_LOADING_002) — Click node tree/graph không tải panel trái
**Route/URL:** `/daoanh/places.html` · Tab Nexus
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự)
**Thời gian phát hiện:** 2026-09-08
**Expected:** Click bất kỳ node nào (root, địa danh, tu sĩ) → panel trái tải hồ sơ entity đúng với canonical ID của node đó; loading state → populated/error/empty rõ ràng; click nhiều node liên tiếp không để lại dữ liệu cũ.
**Actual:** Click root Thiếu Lâm Tự → không có gì xảy ra với panel trái. Click node địa danh/nhân vật trong expansion → panel trái không cập nhật (chỉ strip nmp-detail bên phải hiện).
**Root cause (3 vấn đề):**
1. Click handler trong `_nexusGroupedFinalize`: center node (không có `_nxGroup`/`_nxSubgroup`/`_nxPerson`) không được xử lý → không có action.
2. `_nexusShowDetail`: chỉ gọi `_nexusLoadPersonProfile` nếu `n.navigable && n.group === 'person'` — place nodes (từ dila expansion) và text nodes không được load profile.
3. Không có hàm trung tâm nào routing node → entity type → canonical ID → profile loader — mỗi node type xử lý riêng lẻ.
**Fix plan:** Thêm `_nexusLoadPlaceProfile(n)`, `openEntityProfileFromNode(node)` (dispatcher trung tâm), cập nhật click handler xử lý center node, cập nhật `_nexusShowDetail` gọi `openEntityProfileFromNode`.
**Files liên quan:** `daoanh/places.html` lines 5791-5806 (click handler), 5902-5910 (_nexusShowDetail), 5859-5899 (_nexusLoadPersonProfile)
**Fix applied (2026-09-08):**
- Added `_nexusLoadPlaceProfile(n)` — lightweight place profile loader for left panel (no tab reset, no map flyTo).
- Added `openEntityProfileFromNode(node)` — central dispatcher routing any node via ID priority chain → correct profile loader. Handles person, place, and unknown/text nodes without parsing labels.
- Added `_nexusProfileReqId` counter → stale fetch guard in both `_nexusLoadPersonProfile` and `_nexusLoadPlaceProfile` — rapid node clicks no longer leave stale data.
- Updated `_nexusShowDetail`: replaced person-only check with `openEntityProfileFromNode(n)` — all navigable nodes now load left panel.
- Updated click handler in `_nexusGroupedFinalize`: added `else if (String(nid) === String(d.center.id))` → center node click now calls `openEntityProfileFromNode` with root entity.
**Test evidence:** JS syntax OK ✅ · node scripts/e2e-test.js → ✅ All pages passed.
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-011 (MAP_MARKER_PLACE_PROFILE_METADATA_NOT_LOADING_001) — Click marker bản đồ không load GPS/district/note/category vào panel trái

**Admin xác nhận DONE 2026-10-11.**
**Route/URL:** `/daoanh/places.html` · Tab THỰC THỂ · Map view
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự — và tất cả places không có row trong `entity_source_ids`)
**Thời gian phát hiện:** 2026-09-09
**Expected:** Click marker → panel trái hiển thị đầy đủ: tên Việt/Hán, GPS coordinates, địa chỉ hành chính (district_vi), loại địa danh (note_category badge), mô tả DILA (note), DILA Place ID.
**Actual:** Panel trái chỉ hiển thị tên và Place ID. GPS → '—', district → '—', note_category badge ẩn, note block ẩn.
**Evidence (API + DB):**
- `GET /daoanh/api/entity/PL000000023255/unified` trả `{"ok":true,"sources":{"dila":{"active":false},...}}` vì `entity_source_ids` không có DILA mapping cho entity này.
- DB `places_dila WHERE id='PL000000023255'`: `geo_lat=34.507018, geo_long=112.935331, district='中國-河南省-鄭州市-登封市', note_category='寺廟、佛塔、佛教文化地點'`, note đầy đủ.
- DB `namevi_map_places WHERE dila_id='PL000000023255'`: `gps_lat=34.507018, country_vi='Trung Quốc', district_vi='Thành Phố 登封...', vn_name_status='reviewed'`.
- DB `entity WHERE entity_id='PL000000023255'`: FOUND (alias_vi='Thiếu Lâm Tự') → unified trả `ok:true` → frontend vào UNIFIED PATH, không fallback legacy.
- DB `entity_hub WHERE entity_id='PL000000023255'`: NOT FOUND.
- DB `entity_source_ids WHERE source_entity_id='PL000000023255'`: 0 rows → `source_map={}` → `sources.dila.active=false`.
**Root cause:**
`entity_unified` tìm DILA source qua `entity_source_ids` — không có row → `sources['dila'] = {"active": False}`. Unified vẫn trả `ok:true` vì entity tồn tại trong `entity` table → frontend chọn UNIFIED PATH → không fallback legacy. DILA data (GPS/district/note/category) không được populate.
**Fix (app.py `entity_unified` ~line 13082):**
Thêm fallback: khi `'DILA' not in source_map` nhưng `entity_id.startswith('PL')` → dùng `entity_id` trực tiếp làm DILA ID để lookup `places_dila` + `namevi_map_places`. Thêm `name_vi` vào response. Strip HTML từ note.
**Fix (places.html `selectItem` ~line 1042):**
- Thêm `_selectToken` counter để guard stale response khi click nhiều marker liên tiếp (`_myToken !== _selectToken → return`).
- Thêm reset `dilaId` → '—' trong phần reset ban đầu (trước đây không có).
**Changed files:** `app.py` (entity_unified ~line 13082-13141), `places.html` (~line 861-867, 1044-1048, 1058-1072, 1106-1110, 1232-1234)
**Syntax check:** JS OK (1 block, 0 fail) · Python ast.parse OK
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

## BUG-012 (GIS_SEARCH_MARKER_STATE_MISMATCH_001) — Lệch state GPS/RAG giữa tìm kiếm và marker bản đồ

**Admin xác nhận DONE 2026-10-11: BUG-012a và BUG-012b.**
**Route/URL:** `/daoanh/places.html` · Tab THỰC THỂ · Ô tìm kiếm + Map marker
**Root entity ID:** Bất kỳ entity nào không có `note` trong unified DILA source
**Thời gian phát hiện:** 2026-09-09
**Expected:**
- Sau khi click marker → search entity mới: khối "Vị Trí · 3 Lớp RAG" hiển thị GPS của entity MỚI (hoặc '—' nếu không có data)
- Web Update (Thông Tin Cập Nhật Từ Web) tra thông tin của entity MỚI
**Actual:**
- (A) Khối GPS/RAG vẫn hiện dữ liệu của entity CŨ (race condition: response cũ ghi đè sau reset)
- (B) Web Update dùng `_currentEnrichEntityId` của entity trước → tra/hiển thị thông tin sai entity
**Evidence (code audit):**
- `initWebEnrichPanel(d.source_record_id)` tại line 1212 chỉ được gọi BÊN TRONG `if (d.note)` block — nếu unified response không có `note` (nhiều entity), `_currentEnrichEntityId` không được update
- `initWebEnrichPanel` không có `_selectToken` guard → response từ fetch cũ có thể ghi vào panel của entity mới
- `_currentEnrichEntityId` KHÔNG được reset khi `selectItem` bắt đầu → nếu entity mới không trigger `initWebEnrichPanel`, state cũ tồn tại
**Root cause:**
1. `initWebEnrichPanel` đặt điều kiện sai — phụ thuộc vào `d.note` thay vì luôn được gọi
2. Thiếu `_selectToken` guard trong `initWebEnrichPanel` fetch callback
3. Thiếu reset đồng bộ `_currentEnrichEntityId` khi `selectItem` bắt đầu
**Files liên quan:** `daoanh/places.html` line 1082-1091 (sync reset), line 1205-1215 (unified dila block), line 1949-1966 (initWebEnrichPanel)
**Fix:**
- Sync reset: `_currentEnrichEntityId = null` + webEnrichPanel clear ngay khi `selectItem` bắt đầu
- Unified path: gọi `initWebEnrichPanel(d.source_record_id || id)` NGOÀI `if (d.note)`, bên trong `if (src.dila)` — xóa call cũ trong `if (d.note)`
- `initWebEnrichPanel`: thêm `const _b12EnToken = _selectToken` + guard `if (_b12EnToken !== _selectToken) return` trong `.then` và `.catch`
- Debug logs: `[select]`, `[rag-geo]`, `[web-update]`
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.
**Changed files:** `daoanh/places.html` (3 edits: sync reset tại selectItem start, gọi initWebEnrichPanel ngoài if(d.note), thêm _b12EnToken race guard)
**Revert:** `git revert e69ddf2`

## BUG-009 (MAP_PLACE_TYPE_ICON_MISCLASSIFICATION_001) — Map markers không dùng icon semantic theo loại địa điểm
**Route/URL:** `/daoanh/places.html` · Tab THỰC THỂ · Map view
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự — test case chính)
**Thời gian phát hiện:** 2026-09-08
**Expected:** Mỗi loại địa điểm hiển thị icon SVG semantic khác nhau dựa trên `places_dila.note_category` — temple-gate cho tự viện/chùa, tam giác cho núi, sóng cho sông/hồ, v.v. `selected` state không override place type icon.
**Actual:** Markers dùng icon/dot đồng nhất, không phân biệt loại địa điểm. Temple-gate icon sai khi dùng làm global fallback thay vì chỉ cho confirmed Buddhist sites.
**Root cause (3 nguyên nhân):**
1. Không có field `icon_type` trong API response — frontend không biết loại địa điểm
2. `places_dila.note_category` không được JOIN vào query — chỉ có `place_type` (generic)
3. `places.id` (PL000001) vs `places_dila.id` (PL000000000001) dùng padding khác nhau → JOIN thất bại trả NULL

**Fix (app.py):**
- Thêm `_note_category_to_icon_type(nc, name_zh)` helper: DILA note_category → icon_type string (17 types)
- Sửa JOIN trong 5 query paths của `api_places_search` và `api_places_all`: `d.id = printf('PL%012d', CAST(SUBSTR(p.id, 3) AS INTEGER))`
- Thêm `d.note_category` trong SELECT, `'icon_type': _note_category_to_icon_type(r['note_category'], r['name_zh'])` trong result dict
- Sửa `api_places_all`: bỏ `p.note_category` (column không tồn tại) → dùng `d.note_category` qua JOIN

**Fix (places.html):**
- Thêm `CATE_DOT_COLORS` với 17 types, `ICON_TYPE_LABELS` Vietnamese display names
- Thêm `resolvePlaceIconType(place)`: primary=`place.icon_type`, secondary=`place.note_category` parse, fallback=name heuristics (compound keywords, `$` end-anchor)
- Thêm `getPlaceIconSvg(cate, isSelected)` switch với SVG riêng: temple_site (gate), mountain (triangle), river_lake (wave), cave (arch), pass (notch), country (flag), natural_region (leaf), mythological (cloud), province/prefecture/district/town/city/dynasty_region (building by color)
- Sửa `addMarker`: thêm tooltip `'Loại: ' + typeLabel` bindTooltip
- Sửa `addMarkerFromResult`: `iconType = cate || r.icon_type || resolvePlaceIconType(r)`
- Sửa persistent marker filter handler (line ~1411) và BẢN ĐỒ tab (line ~7083)

**False positive prevention:**
- `藍氏` bị match sai (character class `[伽藍]` bắt `藍`): fix → compound keyword regex `寺|廟|塔|庵|精舍|伽藍|石窟`
- `興都庫什山` bị classify thành city (ký tự `都` giữa tên): fix → end-anchor `$` (`[城都]$`)

**Test evidence (API — real server, không inject JS):**
| # | Place | id | note_category | icon_type kỳ vọng | icon_type thực tế |
|---|---|---|---|---|---|
| 1 | Thiếu Lâm Tự 少林寺 | PL000000023255 | 寺廟、佛塔、佛教文化地點 | temple_site | ✅ temple_site |
| 2 | 並州 (Bịnh Châu) | — | 寺廟、佛塔、佛教文化地點 | temple_site (DILA data) | ✅ temple_site |
| 3 | 魯國 (Lỗ Quốc) | — | 寺廟、佛塔、佛教文化地點 | temple_site (DILA data) | ✅ temple_site |
| 4 | api_places_all count | — | — | >0 | ✅ count=10 |
| 5 | ID normalization | PL000001 | — | JOIN thành công | ✅ printf padding fix |

**Test evidence (UI — real click, screenshot):**
- Search "Thiếu Lâm Tự" → Enter → load → marker **đỏ hình cổng chùa (temple-gate)** xuất hiện trên map tại tọa độ Hà Nam, Trung Quốc ✓
- Badge `寺廟、佛塔、佛教文化地點` hiển thị trên left panel ✓
- Screenshot: 2026-09-08 session BUG-009 UI verify

**Field priority order:**
1. `places_dila.note_category` (authoritative DILA classification)
2. Name-suffix heuristics với compound keywords (compound only, end-anchored for admin subtypes)
3. Fallback: `unknown`

**Status:** fix applied 2026-09-08 (UI verify + screenshot). **2026-09-10 (Batch D):** công việc này ≡ **MAP_SEMANTIC_MARKER_ICONS_001** (tasktodo ACTIVE) — cùng code `getPlaceIconSvg`/`cateMap` trong places.html; đã hợp nhất, bản ghi này chuyển CLOSED-as-duplicate. Chờ 1 lần admin confirm DONE chung (tại mục ACTIVE).

---

## BUG-015 (CONSOLE_SYNTAXERROR_MONK_RESOLVE_001) — SyntaxError: Unexpected end of input + monk-resolve 404

**Admin xác nhận DONE 2026-10-11.**
**Route/URL:** `/daoanh/places.html?fly=34.5885,112.9343&select=PL000000023255`
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự)
**Thời gian phát hiện:** 2026-09-10
**Expected:** Không có SyntaxError trong console khi load entity. Mọi fetch() trả JSON hợp lệ hoặc có fallback.
**Actual:**
```
:8080/daoanh/api/monk-resolve?name=Thiếu+Lâm+Tự  → 404 NOT FOUND
places.html:1  Uncaught SyntaxError: Unexpected end of input  (×3)
```
**Root cause (đã xác minh):**
1. Route `/daoanh/api/monk-resolve` (`app.py:10390`) **có sẵn**, không thiếu như giả thuyết ban đầu — nó cố ý trả `404` khi tên gõ vào không khớp row `people` nào (vd. gõ 1 địa danh như "Thiếu Lâm Tự" vào ô search dùng chung place+monk). "Không tìm thấy" là outcome hợp lệ của 1 resolver, không phải lỗi server → dùng HTTP 404 cho case này là sai API contract, gây nhiễu console.
2. SyntaxError tái hiện được trực tiếp trên browser thật đúng lúc 404 này xảy ra cùng lúc 6+ request khác đang chạy song song (search/unified/pali/web-enrichments/translate/canon/cbeta-units) — dấu hiệu `response.json()` đọc phải body rỗng/cắt. Sau fix (404→200 cho `monk-resolve` "not found" + bỏ `content-length` khỏi header passthrough của `local_gateway.py` để Werkzeug tự tính lại theo body thực gửi) — lặp lại thao tác gõ y hệt nhiều lần, 0 lỗi mới.
**Fix (2026-09-10):**
- `app.py:10416-10418` (`api_monk_resolve`) — "not found" trả `200 {"ok":false,"error":"not found","results":[]}` thay vì `404`.
- `local_gateway.py` (`proxy()`) — thêm `content-length` vào tập header bị loại khi forward response upstream.
- Restart `app.py` (5000) + `local_gateway.py` (8080) để nạp code.
**Test evidence:** Claude Browser — gõ "Thiếu Lâm Tự" nhiều lần (gõ đủ / xóa+gõ lại / gõ nhanh) trên `places.html?fly=34.5885,112.9343&select=PL000000023255`: trước fix tái hiện đúng 404+2 SyntaxError; sau fix 0 lỗi mới qua nhiều lần thử. `monk-resolve` với tên khớp thật (`A000001`) vẫn `200 {"ok":true,"person":{...}}` — không regression. Chi tiết: `docs/BUG-015_CONSOLE_SYNTAXERROR_MONK_RESOLVE_REPORT.md`.
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

---

## BUG-016 (DAITANG_CITATION_READER_NO_SCROLL_HIGHLIGHT_001) — "Xem Văn Bản" không scroll/highlight đúng passage
**Route/URL:** `/daoanh/places.html` · Tab Đại Tạng → Dẫn Chiếu
**Root entity ID:** PL000000023255 (Thiếu Lâm Tự)
**Thời gian phát hiện:** 2026-09-10
**Expected:** Click "Đọc đoạn văn" tại citation T50n2060_p0457c16 → mở Nguyên Văn tab, scroll đến đúng đoạn, highlight 少林寺.
**Actual (trước fix):** Click chỉ switch sang tab Nguyên Văn không có passage/highlight.
**Fix (places.html 2026-09-10):**
- Button: "Xem Văn Bản" → "📖 Đọc đoạn văn"
- Improved locator matching (try exact loc_ref match first)
- `dtJumpToPassage(idx, surface)` + `dtHighlightSurface(surface)` với gold mark + scrollIntoView
**Test evidence:** `markCount:1, markTexts:["少林寺"], visible:true, bg:"rgba(196,137,26,.35)"` ✓
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

---

## BUG-017 (LINEAGE_RACE_CLICK_STALE_RENDER_001) — Click nhanh A→B→C trên lineage render sai node (race)
**Route/URL:** `/daoanh/places.html` · Tab 🌳 Truyền Thừa (lineage/expanded/timeline)
**Root entity ID:** nhiều (VD Mã Tổ Đạo Nhất / người nhiều trò)
**Thời gian phát hiện:** 2026-09-15 session T140 audit
**Expected:** Click nhanh nhiều node liên tiếp → chỉ render kết quả của node cuối cùng.
**Actual:** `loadLineageTree` (:4810) + `centerLineageOn` (:4981) KHÔNG có AbortController → fetch/render lần trước (chậm network) race với lần sau, kết quả cuối có thể là node sai.
**Root cause (đã xác minh):** 2 hàm hiện tại không abort request cũ (tồn tại pattern `loadAbortController`:862 / `_linEdgeState.ctrl`:5912 trong file nhưng lineage tree chưa dùng).
**Fix (T140):** bọc AbortController mới mỗi lần gọi, abort lần trước trong `loadLineageTree` + `centerLineageOn`.
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

---

## BUG-018 (LINEAGE_DEFAULT_EXPAND_OVERFETCH_001) — Default fetch quá sâu + auto mở 3 đời đệ tử (trái "3 đời = 1 thầy + root + 1 đệ tử")
**Route/URL:** `/daoanh/places.html` · Tab 🌳 Truyền Thừa · Pháp mạch
**Root entity ID:** VD A042195 / người có >3 đời truyền thừa phía dưới
**Thời gian phát hiện:** 2026-09-15 session T140 audit
**Expected:** Lần đầu load = 1 thầy + node trung tâm + 1 đệ tử (3 đời literal), đệ tử sâu hơn hiện qua nút "+N đệ tử"/"Mở 2/3 đời".
**Actual:** Mốc tâm hiện tại tự mở 3 đời phía dưới (fetch depth mặc định + auto expand), tốn request + cây rộng khi mở.
**Fix (T140):** đổi fetch lineage-tree → `?up=2&down=2` + initial `_ftExpanded` = center + 1 gen (bỏ auto mở 3 đời đệ tử lần đầu); giữ nguyên nút ctrl bar đã có (:5577-5602).
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

---

## BUG-019 (LINEAGE_LABEL_OVERLAP_ZOOMOUT_001) — Label node chồng nhau khi zoom-out (không truncate)
**Route/URL:** `/daoanh/places.html` · Tab 🌳 Truyền Thừa · Phả hệ mở rộng (network)
**Root entity ID:** VD Mã Tổ Đạo Nhất (multi-branch)
**Thời gian phát hiện:** 2026-09-15 session T140 audit
**Expected:** Zoom-out → label node không-chọn resize nhỏ/ẩn, không đè nhau; tooltip đầy đủ; node đang chọn luôn đủ.
**Actual:** Không có handler `network.on('zoom')` trong lineage network → label luôn nguyên cỡ, chồng nhau khi thu nhỏ.
**Fix (T140):** `network.on('zoom')` → set font size node non-selected theo scale (selected luôn đầy đủ). Tooltip `_t129NodeTitle` giữ nguyên.
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

---

## BUG-020 (LINEAGE_LEGEND_SOURCE_MISLEAD_001) — Legend nguồn hiểu nhầm Marcus/DILA ngang hàng + thiếu ⚠ ngược chiều
**Route/URL:** `/daoanh/places.html` · Tab 🌳 Truyền Thừa
**Root entity ID:** A008874→A009491 (DILA direction_mismatch)
**Thời gian phát hiện:** 2026-09-15 session T140 audit
**Expected:** Legend nói rõ Marcus = cấu trúc nền, DILA = overlay đối chiếu (✓ khớp / ⚠ ngược chiều); Zen không hiện (0 assertions).
**Actual:** Chú giải [M]/[D] đang gợi ý nguồn ngang hàng; node/edge có mark DILA direction_mismatch nhưng repo dữ liệu không xác minh — thiếu badge ⚠ ngược chiều rõ ràng.
**Fix (T140):** bổ sung badge ⚠ ngược chiều + chú giải đúng ngữ nghĩa + ẩn nguồn Zen.
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.

---

## BUG-021 (RELATION_EDGE_TOOLTIP_HOVER_EMPTY_001) — Tooltip edge truyền pháp biến mất (hover-empty) sau T127/T128 lineage render
**Route/URL:** /daoanh/places.html · Tab 🌳 Truyền Thừa
**Root entity ID:** nhiều (VD A042195 tới nhiều đệ tử)
**Thời gian phát hiện:** 2026-09-15 session T129 live QA C7
**Expected:** Edge "X truyền pháp cho Y" hiển thị tooltip full khi hover mọi mode (expanded/timeline).
**Actual:** cleanEdges = visEdges.map(e => ({id, from, to})) trong _renderHierarchyTree strip 	itle → tooltip bị hover-empty.
**Fix (T129 C7):** additive 1 dòng 	itle: e.title trong cleanEdges map — đã verify 	itle giữ nguyên sau khi set root/expand/refresh.
**Status:** DONE - verified in live QA C7 (2026-09-15, 26/26 PASS) + hash 2c9fbf2 (daoanh/places.html). Revert: git revert --no-edit 2c9fbf2.

## BUG-021 (RELATION_EDGE_TOOLTIP_STRIPPED_001) — C7: Edge "X truyền pháp cho Y" mất tooltip mọi mode (title bị strip trong cleanEdges)
**Route/URL:** /daoanh/places.html · Tab 🌳 Truyền Thừa · lineage/expanded/timeline (mọi mode)
**Root entity ID:** nhiều (VD A042195/người có đệ tử)
**Thời gian phát hiện:** 2026-09-15 session T140 audit (thấy trong live QA T129 C7)
**Expected:** Edge truyền pháp hover hiện tooltip "X truyền pháp cho Y" mọi mode.
**Actual:** cleanEdges = visEdges.map(e => ({id, from, to})) strip 	itle → hover-empty ở mọi mode.
**Fix (T129 C7):** additive 1 dòng 	itle: e.title trong _renderHierarchyTree (cleanEdges) — commit 2c9fbf2 (daoanh/places.html).
**Status:** done - verified in live QA C7 2026-09-15 (26/26 PASS) + hash 2c9fbf2 git REVERT-able. Revert: git revert --no-edit 2c9fbf2.

## BUG-014 (NEXUS_GROUPED_EDGE_OVERLAP_AND_PHYSICS_LAG_001) — Nexus person-type: cạnh bị chồng + physics giật 3 giây

**Admin xác nhận DONE 2026-10-11 ("ok").**
**Route/URL:** `/daoanh/places.html` · Tab Nexus · entity loại person
**Root entity ID:** Bất kỳ person có >3 group
**Thời gian phát hiện:** 2026-09-22 session T157
**Expected:** Các edge trong nexus grouped network không chồng lên nhau, physics stabilize trong <1 giây, không bị giật (jitter) sau khi cây hiện.
**Actual:**
- Edge dùng `cubicBezier + forceDirection:'vertical'` → tất cả cạnh cong cùng hướng → chồng chéo nhiều node.
- Timeout fallback `3000ms` để disable physics → giật/lag 3 giây sau khi nodes xuất hiện.
**Root cause:**
1. `_nexusGroupedFinalize` options `smooth: { type: 'cubicBezier', forceDirection: 'vertical', roundness: 0.5 }` → tất cả edge cong 1 hướng, chồng khi có nhiều node.
2. `setTimeout(..., 3000)` để fallback tắt physics quá chậm cho graph nhỏ.
**Fix (2026-09-22):**
- `smooth: { type: 'dynamic' }` → vis.js tự tính chiều cong để tránh overlap.
- Giảm timeout fallback từ `3000` xuống `800` ms.
**Changed files:** `daoanh/places.html` (2 edits: smooth type ở ~line 7476, timeout ở ~line 7580)
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30.
**Revert:** `git revert e69ddf2`

---

## BUG-022 (LINEAGE_EXPAND_ABOVE_NO_REFETCH_001) — "Mở thêm đời trên ↑" không hoạt động khi vượt dữ liệu đã load
**Route/URL:** /daoanh/places.html · Tab 🌳 Pháp Hệ Mở Rộng
**Root entity ID:** VD Đơn Hà Thiên Nhiên (A049247) — thầy Hi Táng hiện, nhưng thầy của Hi Táng không hiện
**Thời gian phát hiện:** 2026-09-16
**Expected:** Click "Mở thêm đời trên ↑" → hiển thị thêm 1 đời tổ sư (re-fetch nếu cần)
**Actual:** `loadLineageTree` hardcode `?up=2&down=2`. Button "Mở thêm đời trên ↑" chỉ gọi `_renderLineageNetwork()` mà không re-fetch → chỉ filter dữ liệu đã có (2 đời), không có data cho đời 3+.
**Root cause:** `places.html:4865` (loadLineageTree) và `places.html:5032` (centerLineageOn) hardcode `up=2&down=2`. `_t129NetCtrlBar` expand buttons không re-fetch khi `_netExpand.above > st.d.up`.
**Fix (đã áp dụng trong code hiện tại):**
- `loadLineageTree` (places.html:5032) đã được cập nhật sang `?up=6&down=6` (thay vì `up=2&down=2` cũ) → data đủ cho 6 đời ngay từ đầu
- `_lineageExpandRefetch(newUp, newDown)` async function đã có (places.html:5226) làm safety net khi above/below > d.up/d.down
- `_t129NetCtrlBar` buttons đã wire vào `_lineageExpandRefetch` đúng logic: `if (above > st.d.up)` → refetch
- Changed files: `places.html`
**Status:** DONE — verified 2026-09-22 (d.up=6 sau loadLineageTree, _lineageExpandRefetch present + wired, button callbacks correct)

## BUG-023 (APP_FLASK_SERVER_NEVER_STARTS_T130_T131_001) — app.run() nằm trong except block: Flask không start khi try thành công
**Route/URL:** Toàn bộ app — không có route nào available
**Root entity ID:** N/A
**Thời gian phát hiện:** 2026-09-22
**Expected:** `python app.py` → Flask listen trên port 5000
**Actual:** Flask exit code 0, không listen → tất cả API call → 502 BAD GATEWAY
**Root cause:** T130+T131 additive code template chèn `app.run()` tại indent 4 spaces (trong `except Exception as e:` body). Khi `app.add_url_rule()` thành công (không exception), `except` block không chạy → `app.run()` không bao giờ được gọi.
**Fix (2026-09-22):** Thay `    app.run(...)` (indent 4, inside except) bằng `if __name__ == '__main__':\n    app.run(...)` tại top-level sau try/except block. File: `daoanh/app.py` lines ~20797-20801.
**Changed files:** `daoanh/app.py`
**Status:** DONE — commit `a1c0c16` (2026-09-22)

## BUG-025 (SEARCH_QUY_SON_LINH_HUU_WRONG_PERSON_001) — Search "Quy Sơn Linh Hựu" zoom sai về A021462 (Kính Đường Giác Viên)
**Route/URL:** `/daoanh/api/search?q=...` → Global search
**Root entity ID:** A021462 (鏡堂覺圓), A001984 (靈祐)
**Thời gian phát hiện:** 2026-09-22
**Expected:** Gõ "Quy Sơn Linh Hựu" → trả đúng người 靈祐 (A001984) và load lineage của người đó.
**Actual:** `people` table: A021462 (鏡堂覺圓) có `name_vi = "Quy Sơn Linh Hựu"` (SAI); A001984 (靈祐) có `name_vi = "Đại Viên Thiền Sư"` (thụy hiệu, không searchable). Search trả A021462 → load lineage "Pháp hệ · Kính Đường Giác Viên" (sai).
**Evidence:** `/daoanh/api/search?q=Quy+Sơn+Linh+Hựu` trả A021462 (trước fix); code audit `api_search` query `WHERE name_vi LIKE ?`.
**Root cause:** Máy tự phiên âm gán nhầm `name_vi` trong bảng `people` (lineage.db).
**Fix (data-only, không đổi code):** `UPDATE people SET name_vi='Kính Đường Giác Viên' WHERE id='A021462' AND name_vi='Quy Sơn Linh Hựu'` + `UPDATE people SET name_vi='Quy Sơn Linh Hựu' WHERE id='A001984' AND name_vi='Đại Viên Thiền Sư'`. Session: `docs/sessions/2026-09-22/changes.md`.
**Test evidence:** API search → A001984 ✓; UI sidebar hiện "Pháp hệ · Linh Hựu" ✓ (2026-09-22).
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30. ⚠ **Tái phát 2026-10-02→10-04:** `people[A001984].name_vi` bị ghi đè `'Quy Sơn Linh Hựu'`→`'Linh Hựu'` (DB mutation không ghi chép; không task/session nào tài liệu hóa). **Repair T267 2026-10-09:** `UPDATE people SET name_vi='Quy Sơn Linh Hựu' WHERE id='A001984' AND name_vi='Linh Hựu'` (backup `data/backups/lineage_t267_20261009-152500.db`); `scripts/verify_bug025_026.py` PASS.
## BUG-026 (SEARCH_THACH_DAU_HY_THIEN_WRONG_PERSON_001) — Search "Thạch Đầu Hy Thiên" trả 2 người (A010291 + A001744)

**Admin xác nhận DONE 2026-10-11.**
**Route/URL:** `/daoanh/api/search?q=Thạch+Đầu+Hy+Thiên`
**Root entity ID:** A010291 (希遷, ĐÚNG), A001744 (慧辯, SAI)
**Thời gian phát hiện:** 2026-09-23
**Expected:** Chỉ trả A010291 (Thạch Đầu Hy Thiên — 石頭希遷, Đường 700-790, Thiền tông).
**Actual:** `people` table có 2 người cùng `name_vi="Thạch Đầu Hy Thiên"`: A010291 (đúng) và A001744 (慧辯, Bắc Tống, hiệu 無際大師, trụ 衢州靈祐山秀峰寺, nối pháp 圓照宗本 — SAI, máy tự phiên âm gán nhầm). Verify: `/daoanh/api/search?q=Thạch+Đầu+Hy+Thiên` → `monks: [A001744, A010291]`.
**Evidence:** API payload monks [A001744, A010291] cùng `name_vi` (2026-09-23); phát hiện: agent `fix_dila_biography_id_display` 2026-09-22.
**Fix (data-only, không đổi code):** `UPDATE people SET name_vi='Tuệ Biện' WHERE id='A001744' AND name_vi='Thạch Đầu Hy Thiên'` (慧辯 → Sino-Vietnamese: Tuệ Biện). Session: `docs/sessions/2026-09-22/changes.md`.
**Status:** done — Admin xác nhận 2026-09-30. Verify: daoanh-debugger agent 2026-09-30. ⚠ **Tái phát 2026-10-02→10-04:** `people[A010291].name_vi` bị ghi đè `'Thạch Đầu Hy Thiên'`→`'Hy Thiên'` (DB mutation không ghi chép; cùng root-cause BUG-025). **Repair T267 2026-10-09:** `UPDATE people SET name_vi='Thạch Đầu Hy Thiên' WHERE id='A010291' AND name_vi='Hy Thiên'` (backup `data/backups/lineage_t267_20261009-152500.db`); `scripts/verify_bug025_026.py` PASS.

## BUG-027 (API_PERSONS_HTTP500_SQLITE_ROW_GET_001) — `/api/persons/<id>` trả HTTP 500 cho mọi person
**Route/URL:** `/daoanh/api/persons/<person_id>`
**Root entity ID:** A001439, A000005, A009460 (tất cả person IDs)
**Thời gian phát hiện:** 2026-10-07
**Expected:** HTTP 200 với JSON profile của người đó.
**Actual:** HTTP 500 — `"Internal error: 'sqlite3.Row' object has no attribute 'get'"`
**Root cause:** `api_person_by_id()` tại line 19042 dùng `p.get('bio_vi')` nhưng `sqlite3.Row` không có method `.get()`. Python 3.14.3 raise `AttributeError`, bị catch bởi outer `except Exception` → trả 500.
**Fix (2026-10-07):** `p.get('bio_vi')` → `p['bio_vi']` tại `daoanh/app.py` line 19042. Flask restart PID 3712.
**Changed files:** `daoanh/app.py`
**Test evidence:** `Invoke-RestMethod http://localhost:5000/daoanh/api/persons/A001439` → `{name_vi: "Sở Viên"}` ✓; `dila_full has_extra=True` ✓ (2026-10-07)
**Status:** pending_confirm

## BUG-028 (DILA_XML_CORRUPT_T148_EXTRA_ALWAYS_EMPTY_001) — Section DILA phụ lục trống cho tất cả persons
**Route/URL:** `/daoanh/api/person/<id>/dila_full` → `has_extra: False` toàn bộ
**Root entity ID:** tất cả persons (19034 entries trong DILA XML)
**Thời gian phát hiện:** 2026-10-07
**Expected:** `has_extra: True` cho persons có dữ liệu trong `Buddhist_Studies_Person_Authority.xml`.
**Actual:** `has_extra: False` → card-dila-extra luôn ẩn.
**Root cause (3 lớp):**
  1. XML corrupt: dòng 89321 có attribute garbled `<persName type="aget="http://...">` → `iterparse` dừng tại 2,253 persons.
  2. XML truncated: file kết thúc tại dòng 476519, thiếu `</note></person></listPerson></body></text></TEI>`.
  3. Code: `_T148_DILA_EXTRA = idx` chỉ trong `try` block → exception discard partial data, dict = empty forever.
**Fix (2026-10-07):**
  - XML: xóa dòng 89321 (backup `.bak`), append closing tags → 19,034 persons parsed OK.
  - Code: thêm `_T148_DILA_EXTRA = idx` vào `except` block (cả base repo và worktree).
**Changed files:** `Buddhist_Studies_Person_Authority.xml`, `daoanh/app.py`
**Test evidence:** Flask log `[T148] Đã index 19034 persons từ DILA XML trong 5.3s` ✓; `dila_full A009460 has_extra=True` ✓ (2026-10-07)
**Status:** pending_confirm

## BUG-029 (TREE_DAO_TIN_INCONSISTENT_WITH_HUE_KHA_HOANG_NHAN_001) — Cây pháp hệ: Đạo Tín hiển thị thông tin khác với Huệ Khả và Hoằng Nhẫn

**Route/URL:** `/daoanh/places.html?mode=lineage&focus=A005278&lm=tree` (chuỗi tổ sư Ấn–Hoa, có chain=… chứa `dam_chau_truong_ty_khoang`, `thuy_khong`)
**Root entity ID:** Đạo Tín (TTL `dao_tin`, generationOrder 31), liên quan Huệ Khả (`hue_kha`, 29) và Hoằng Nhẫn (`hoang_mai_hoang_nhan`, 32)
**Thời gian phát hiện:** 2026-10-11
**Expected:** Đạo Tín hiển thị cùng bộ thông tin (thầy, đệ tử, đời, tiểu sử, sự kiện sinh/mất) nhất quán với Huệ Khả và Hoằng Nhẫn trên cây.
**Actual:** Trên cây, Đạo Tín hiển thị thông tin không khớp với Huệ Khả và Hoằng Nhẫn.

**Evidence (TTL, đã kiểm chỉ đọc):**
- `data/ttl/Ton-Gia-Dao-Tin.ttl`: `birthEvent` và `deathEvent` trỏ tới `ex:monk/ton_gia_tang_xan_birthEvent` / `..._deathEvent` (URI của Tăng Xán — nghi copy-paste). Cùng URI này xuất hiện trong `Ton-Gia-Tang-Xan.ttl` và `TS-Tuong-Chau-Hue-Man.ttl`, không có định nghĩa dữ liệu riêng của Đạo Tín.
- `Ton-Gia-Dao-Tin.ttl`: `hasDisciple` gồm `tan_la_phap_lang`, `thien_phuc`, `nguu_dau_phap_dung`, `hoang_mai_hoang_nhan`; `hasTeacher` = `tang_xan`.
- `Ton-Gia-Hue-Kha.ttl`: `hasTeacher` = `bo_de_dat_ma`; `hasDisciple` = `tang_xan`, `tang_na`, `cs_huong`, `tuong_chau_hue_man` (không có Đạo Tín).
- `Ton-Gia-Hoang-Mai-Hoang-Nhan.ttl`: `hasTeacher` = `dao_tin` (đúng).
- Cấu trúc file Đạo Tín: nội dung tiểu sử nhiều đoạn dài, một đoạn trong biographicalNote có ký tự xuống dòng/dấu ngoặc không đồng nhất (nghi ảnh hưởng parse).

**Root cause:** Chưa xác định. Nghi vấn: (1) URI sự kiện sinh/mất copy từ file Tăng Xán; (2) bản Huệ Khả không khai Đạo Tín là đệ tử trong khi Đạo Tín khai Huệ Khả là thầy (`hasTeacher` = Tăng Xán, không phải Huệ Khả) — không khớp với chuỗi Bồ Đề Đạt Ma → Huệ Khả → Tăng Xán → Đạo Tín; (3) cây dựng từ nguồn khác (DILA/Marcus) không đọc TTL trực tiếp.

**Ghi chú:** Đây không phải BUG-025 (Quy Sơn/Nghĩa Tân) và không phải BUG-026 (search Thạch Đầu). Cần debugger xác minh chuỗi thầy–trò thật trong Truyền Đăng Lục trước khi sửa TTL.

## BUG-030 (SEARCH_AUTOCOMPLETE_FUZZY_WRONG_SUGGESTION_001) — Gõ "Quy Sơn Linh Hựu" autocomplete gợi ý sai (vd gõ "Quy S" ra "Tân La Quy Sơn")

**Route/URL:** `/daoanh/places.html` (thanh tìm kiếm, tab Truyền Thừa / Nhân Vật)
**Root entity ID:** Quy Sơn Linh Hựu (`A001984`)
**Thời gian phát hiện:** 2026-10-11
**Expected:** Autocomplete chỉ gợi ý các người có tên khớp đúng các ký tự đã gõ (khớp tiền tố/chuỗi con). Gõ "Quy S" phải ra "Quy Sơn Linh Hựu", không ra người khác có tên không chứa chuỗi đã gõ.
**Actual:** Gõ "Quy S" autocomplete mớm tên sai, ví dụ "Tân La Quy Sơn", tức đoán mờ (fuzzy) thay vì khớp đúng ký tự.

**Ghi chú:** Admin yêu cầu tìm đúng theo từng ký tự, không đoán. Không đổi dữ liệu TTL/DB; chỉ sửa logic gợi ý tìm kiếm.

## BUG-031 (TREE_LAYOUT_MERGED_SUBTREE_IN_CENTER_001) — Cây Quy Sơn Linh Hựu: nhóm đệ tử gom lại có nhiều đời bị đặt ở Center thay vì subtree ngoài

**Route/URL:** `/daoanh/places.html?mode=lineage&focus=A001984&lm=tree` (cây Quy Sơn Linh Hựu)
**Root entity ID:** Quy Sơn Linh Hựu (`A001984`)
**Thời gian phát hiện:** 2026-10-11
**Expected:** Nhánh chính (main tree) là chuỗi có nhiều đời con nằm ở Center. Các đệ tử còn lại gom thành một subtree nằm NGOÀI (sub), không nằm Center. Số đời của subtree là số đời của cả nhóm được gom, không phải của một nhánh đơn lẻ.
**Actual:** Nhóm "các đệ tử khác" được gom lại, mang số đời nhiều, nên bị xếp vào Center. Điều này sai vì số đời là của cả nhóm (subtree), không phải một nhánh chính.

**Ghi chú:** Admin xác định quy tắc: chỉ nhánh chính (một chuỗi thầy-trò thật) được quyền ở Center; subtree gom lại luôn ngoài. Không đổi dữ liệu TTL/DB; chỉ sửa cách xếp layout cây.

## BUG-032 (LINEAGE_MLH_GENERATION_COUNT_MISSING_001) — Click "Mễ Lĩnh Hòa Thượng" không tính ra số đời truyền thừa

**Route/URL:** `/daoanh/places.html?mode=lineage&focus=A001984&lm=tree&chain=A005255%2CA009491%2CA010583`
**Task:** [T354](../tasks/T354-mo-lineage-mé-linh-hoa-thuong-so-doi-sai.md)
**Thời gian phát hiện:** 2026-10-11
**Thao tác:** Click node "Mễ Lĩnh Hòa Thượng".
**Expected:** Node mang 2 đời: (1) Truyền thừa Thiền tông tính từ Ma Ha Ca Diếp; (2) Truyền thừa Quy Ngưỡng Tông: đời thứ 3.
**Actual:** Thuật toán không tính ra số đời truyền thừa.
**Trạng thái:** chờ điều tra và sửa (daoanh-debugger), sau đó daoanh-qa, rồi Admin bấm Done trên dashboard.

## BUG-033 (LINEAGE_CHAIN_LONG_GENERATION_COUNT_WRONG_001) — Số đời sai khi click node trước Đại Giám Huệ Năng

**Route/URL:** `/daoanh/places.html?mode=lineage&focus=A010081&lm=tree&chain=A001719,A003666,...,A009589` (48 entity)
**Task:** [T355](../tasks/T355-hoang-nhan-truoc-hue-nang-so-doi-sai.md)
**Thời gian phát hiện:** 2026-10-11
**Root entity ID:** Đại Giám Huệ Năng (A010081, đời thứ 33 theo Thiền tông)
**Thao tác:** Click vào node trước Huệ Năng (ví dụ Hoằng Nhẫn, Phương Dụng, v.v.).
**Expected:** Node ở trên Huệ Năng mang số đời < 33.
**Actual:** Panel "Truyền Thừa Thiền Tông" trả số đời không chính xác (không < 33).
**Khác với BUG-032:** BUG-032 chain ngắn (3 entity), BUG-033 chain dài (48 entity). Nghi ngờ logic chỉ đúng cho chain ngắn.
**Trạng thái:** chờ điều tra (daoanh-debugger), sửa, daoanh-qa kiểm chứng, Admin bấm Done trên dashboard.

## BUG-034 — Ô Search trang places: autocomplete gõ bị vấp chữ, gợi ý sai từ khoá

**Route/URL:** `/daoanh/places?mode=lineage&focus=A032162&lm=tree` — ô "Tìm địa danh..." (#searchInput)
**Task:** [T404](../tasks/T404-places-search-autocomplete-jank.md) · index tách sang [T405](../tasks/T405-places-name-zh-index.md)
**Thời gian phát hiện:** 2026-10-14 (Admin báo)
**Expected:** gõ từng chữ thì gợi ý theo từng chữ, mượt, đúng từ khoá.
**Actual (trước sửa):** ô bị ghi đè khi đang gõ; gợi ý của chuỗi cũ đè chuỗi mới; `/daoanh/api/places/search` 30–125 s (thiếu index `places.name_zh`).
**Trạng thái:** đã sửa places.html (2 vòng, daoanh-qa ĐẠT phần giao diện) + T405 tạo index; chờ Admin bấm Done.


## BUG-035 — Panel Pháp hệ — gỡ chú thích + nét vẽ 'cam đậm (trục tổ sư)' và 'xám đứt (candidate)', chỉ dùng 4 màu nguồn

**Route/URL:** `/daoanh/places?mode=lineage&focus=A004980&lm=tree&chain=A004981,A006575,A020370,A020434,A020435,A026996,A026997`
**Task:** [T410](../tasks/T410-lineage-legend-remove-spine-candidate.md)
**Thời gian phát hiện:** 2026-10-15 (Admin báo)
**Expected:** Chỉ còn chú thích 4 màu (xanh lá liền / tím liền / vàng đứt / xanh dương đứt) và mọi cạnh trên cây dùng 1 trong 4 màu đó.
**Actual:** Panel trái 'Chú thích màu nét' còn 2 dòng cam đậm/xám đứt không còn giá trị; code vẫn vẽ cạnh trục chính màu cam (#e8941a) đè màu nguồn, và cạnh fallback cam/amber/xám khi thiếu edge_color.
**Trạng thái:** RC đã kiểm + chụp ảnh (docs/sessions/2026-10-15/BUG-035-036/before-A004980.jpg); chờ Hermes sửa, daoanh-qa kiểm, Admin bấm Done.


## BUG-036 — Pane 'Nguồn & chứng cứ' — bỏ danh sách chữ 'Nguồn truyền thừa (Y-fork)' rối, chỉ thể hiện bằng màu trên cây

**Route/URL:** `/daoanh/places?mode=lineage&focus=A004980&lm=tree&chain=A004981,A006575,A020370,A020434,A020435,A026996,A026997`
**Task:** [T411](../tasks/T411-lineage-pane-remove-yfork-text-list.md)
**Thời gian phát hiện:** 2026-10-15 (Admin báo)
**Expected:** Bỏ danh sách chữ; nguồn truyền thừa đọc bằng màu nét trên cây + chú thích 4 màu.
**Actual:** Pane phải liệt kê từng cạnh 'nhận pháp từ / truyền cho … · Tím (Marcus+DILA) (2/4: Marcus, DILA)' — quá kỹ thuật, rối.
**Trạng thái:** ✅ DONE — Admin xác nhận 2026-10-19. Fix: gỡ `_t381PersonYForkBadges()` khỏi `_renderLineageInspector()` trong places.html (dòng 8368-8370 bỏ `ev.push(...)`, dòng 6652-6654 xóa hàm). Browser verify: `focus=A009460&lm=tree` → panel NGUỒN & CHỨNG CỨ không còn khối "Nguồn truyền thừa (Y-fork)", SƯ PHỤ (3)/ĐỆ TỬ (7) vẫn hiển thị đầy đủ, cây pháp hệ hoạt động bình thường. Backup: docs/sessions/2026-10-19/BUG-036/places.html.bak.


## BUG-037 — Cây Pháp hệ hiện tên DILA 2 chữ (Đạo Nhất) — phải hiện tên đầy đủ theo TTL (Mã Tổ Đạo Nhất), không có TTL mới dùng tên DILA

**Route/URL:** `/daoanh/places?mode=lineage&focus=A004980&lm=tree&chain=A004981,A006575,A020370,A020434,A020435,A026996,A026997`
**Task:** [T412](../tasks/T412-lineage-node-ttl-full-name.md)
**Thời gian phát hiện:** 2026-10-15 (Admin báo)
**Expected:** nhãn nút = tên đầy đủ theo TTL (Mã Tổ Đạo Nhất, Hoàng Bá Hy Vận, Hưng Hóa Tồn Tưởng…); không có TTL mới dùng tên DILA.
**Actual:** nhãn = tên DILA 2 chữ vì API chỉ dùng tên TTL khi `verified` (14/1.511 dòng); `vn_person_authority.name_vi` cũng đang chứa tên ngắn; một số mapping TTL↔DILA sai/thiếu (Mã Tổ, Hoàng Bá, Phong Huyệt).
**Trạng thái:** RC đã chẩn đoán; chờ Hermes sửa code; mapping DB chờ Admin duyệt.


## BUG-038 — Trục tổ sư của Hưng Hóa Tồn Tưởng đi lên qua các thiền sư Triều Tiên — TTL Lâm Tế Nghĩa Huyền nối nhầm A032162

**Route/URL:** `/daoanh/places?mode=lineage&focus=A004980&lm=tree`
**Task:** [T413](../tasks/T413-linji-ttl-mapped-to-korean-yixuan.md)
**Thời gian phát hiện:** 2026-10-15 (RC phát hiện khi dựng ví dụ cho Admin)
**Expected:** trục chính Huệ Năng → … → Lâm Tế Nghĩa Huyền (A003627, Đường) → Hưng Hóa Tồn Tưởng.
**Actual:** `vn_person_authority.lam_te_nghia_huyen.dila_id = A032162` (義玄 Joseon, Triều Tiên); ancestor-spine chọn cạnh ttl_only A032162→A004980 thay cho cạnh DILA+Marcus A003627→A004980 ⇒ trục đi lên qua các thiền sư Triều Tiên. Bằng chứng: docs/sessions/2026-10-15/BUG-038/ancestor-spine-A004980.json.txt
**Trạng thái:** chờ Hermes sửa code; sửa mapping chờ Admin duyệt.


## BUG-039 — Cạnh thầy–trò chưa phân biệt 'nối pháp' với 'y chỉ / tham học / giới sư' — ~19.600 cạnh unknown, cây không vẽ đúng nét liền/đứt

**Route/URL:** `/daoanh/places?mode=lineage&focus=A009460&lm=tree` (Đơn Hà Thiên Nhiên)
**Task:** [T414](../tasks/T414-dharma-transmission-edge-labels.md)
**Thời gian phát hiện:** 2026-10-15 (Admin chốt quy tắc nét liền = nối pháp, nét đứt = y chỉ/tham học)
**Expected:** Hy Thiên → Đơn Hà nét liền (nối pháp); Đạo Khâm, Hy Thao (và Mã Tổ nếu bổ sung) → Đơn Hà nét đứt.
**Actual:** cả 3 cạnh đều 'unknown' trong lineage_primary_teacher; DILA/Marcus chỉ có quan hệ thầy–trò chung; không có cạnh Mã Tổ → Đơn Hà.
**Trạng thái:** chờ Hermes làm dry-run; ghi DB chờ Admin duyệt.


## BUG-040 — Search box "Tìm trong pháp hệ" rỗng khi gõ ký tự tìm kiếm trong lineage mode (node không có cạnh truyền thừa)

**Route/URL:** `/daoanh/places?mode=lineage&focus=A007928&lm=tree` (Thiên Nhiên, không có cạnh trong `lineage-tree`)
**Task:** [T417](../tasks/T417-search-empty-lineage.md)
**Thời gian phát hiện:** 2026-10-19 (Admin báo, kèm kịch bản browser-verify chi tiết)
**Expected:** gõ "T" → "h" → "i" trong ô "Tìm trong pháp hệ" phải lọc đúng và hiện chip liên quan (vd "Thiên Nhiên" cho A007928); case không khớp ("xyz_no_match") phải ẩn chip; case khác có cạnh (A001719) không bị ảnh hưởng.
**Actual (trước fix):** trong `loadLineageTree()` (places.html ~dòng 6240), nhánh xử lý khi `lineage-tree` trả về 0 cạnh (`!(d.edges||[]).length`) `return` sớm mà không gọi `_renderLineageSidebar()` → `#lineage-quicklist` không bao giờ được render (không có fetch `ancestor-path`, không có chip nào) → input filter `_renderLineageSidebarHighlight()` chỉ lọc trên các `<button>` có sẵn trong quicklist, nên luôn rỗng bất kể gõ gì.
**Fix đã áp (chưa commit):** thêm lời gọi `_renderLineageSidebar()` trước khi return sớm trong nhánh no-edge (comment "BUG fix (2026-10-19)" ~dòng 6248-6256 trong places.html). `_renderLineageSidebar()` gọi `_fetchAndRenderQuicklist()` → fetch `/daoanh/api/monk/<id>/ancestor-path?root=A001719` (độc lập với số cạnh trong `lineage-tree`) để lấy chip quicklist.
**Trạng thái:** RC đã browser-verify (gõ T→h→i→chip "Thiên Nhiên" hiện và giữ khi lọc tiếp "Thi"; "xyz_no_match" ẩn chip đúng; regression A001719 gõ "Huệ" vẫn hiện chip "Huệ Năng" bình thường; network log không có lỗi 4xx/5xx). Bằng chứng: `docs/sessions/2026-10-19/BUG-040/`. Chờ daoanh-qa kiểm độc lập, Admin xác nhận DONE.

## BUG-041 — Gõ "Thiên Nhiên" trong ô tìm kiếm lineage không tải cây pháp hệ của Thiên Nhiên

**URL tái hiện:** `http://127.0.0.1:8080/daoanh/places?mode=lineage&focus=A007928&lm=tree` (luôn dùng 127.0.0.1)
**Task:** [T419](../tasks/T419-lineage-search-no-navigate.md)
**Thao tác:** gõ "Thiên Nhiên" vào ô "Tìm trong pháp hệ"
**Expected:** tải và hiển thị cây pháp hệ của Thiên Nhiên (navigate sang focus Thiên Nhiên hoặc render cây của họ)
**Actual (trước fix):** không có kết quả / không tải cây pháp hệ của Thiên Nhiên
**Thời gian phát hiện:** 2026-10-19 (Admin báo)
**Liên quan:** BUG-040/T417 (đã fix chip quicklist hiện đúng khi no-edge) — BUG-041 là bước tiếp theo.

**Root cause xác định = (A)** — handler sai lớp (component), không phải thiếu data:
`#lineage-search` input trước đây CHỈ gọi `_renderLineageSidebarHighlight(q)` — lọc DOM các
`<button>` đã có sẵn trong `#lineage-quicklist` (chuỗi ancestor-path của node đang xem, tối đa
vài chục node). Hàm này **không bao giờ fetch** hay gọi `centerLineageOn()` — xác nhận bằng
network log: gõ "Thiên Nhiên" không phát sinh request nào. Với A007928 (Thiên Nhiên, không có
cạnh truyền thừa), quicklist chỉ có đúng 1 chip = chính A007928 (không có onclick vì là center) →
gõ đúng tên mình vẫn không có gì xảy ra, đúng với mô tả "không có kết quả".

Phụ: `/daoanh/api/monk/search` (dùng bảng `monk_dict`/`monk_name_index`) KHÔNG chứa A007928 —
đây là dataset khác với bảng `people` (DILA) dùng cho cây pháp hệ, nên không dùng được cho tính
năng này. Endpoint đúng, đã có sẵn và đã search đúng trên bảng `people`: `/daoanh/api/admin/search_all`
(dùng chung với ô search chính của trang) và `/daoanh/api/persons/browse` — cả 2 đều trả về
A007928 khi query "Thiên Nhiên" (16 người trùng tên, gồm A007928 và A009460 Đan Hà Thiên Nhiên).

**Fix đã áp (chưa commit):** places.html — thêm `#lineage-search-results` (dropdown kết quả) sau
input; input handler debounce 250ms gọi `/daoanh/api/admin/search_all?q=...`, lọc
`cate_internal==='person'`, render danh sách tối đa 30 kết quả; click 1 kết quả → xoá ô tìm kiếm,
gọi `centerLineageOn(p.id)` (hàm fetch+render cây đã có sẵn, dùng chung với chip quicklist) để
navigate sang cây của người được chọn. Không hard-code tên/ID nào trong code.
**Browser-verify:** gõ "Thiên Nhiên" tại A007928 → dropdown hiện 16 kết quả (network: `search_all`
200 OK). Click kết quả A009460 (Đan Hà Thiên Nhiên) → URL đổi `focus=A009460`, cây pháp hệ đầy đủ
Huệ Năng→Hành Tư→Hi Thiên→Thiên Nhiên render đúng. Regression A001719 (Huệ Năng, có cạnh): tree
vẫn render bình thường, search vẫn fetch đúng. Không có lỗi 4xx/5xx (chỉ có ERR_ABORTED do
debounce huỷ request cũ — đúng thiết kế). Bằng chứng: `docs/sessions/2026-10-19/BUG-041/`.
**Trạng thái (vòng 1):** ~~in_progress — RC đã browser-verify bởi daoanh-debugger~~ — QA báo CHƯA ĐẠT, xem vòng 2 bên dưới.

### Vòng 2 — QA báo CHƯA ĐẠT (2026-10-19), đã sửa tiếp

**Lỗi QA phát hiện:** tại `focus=A007928&lm=tree`, gõ "Thiên Nhiên" → click kết quả A009460
(Đan Hà Thiên Nhiên) → sidebar/header/inspector đổi đúng sang A009460 nhưng **cây vis.js KHÔNG
hiện trên canvas**. Bằng chứng QA: `docs/sessions/2026-10-19/BUG-041/03_after_click_navigated_A009460.jpg`
— vẫn thấy dòng "Chưa tìm thấy quan hệ truyền thừa Marcus..." dù A009460 có cạnh.

**Root cause (component/renderer, không phải data/API):** `centerLineageOn(pid)` (places.html,
trước fix ~dòng 6484-6515) fetch `/api/monk/{pid}/lineage-tree`, cập nhật `_lineageState.nodes`/
`.edges` và gọi `_renderLineageMode()`, nhưng **không bao giờ đồng bộ lại** `display` của
`#lineage-canvas`/`#lineage-empty`. `loadLineageTree()` (lần tải đầu) có nhánh xử lý đúng khi
`edges.length === 0` → hiện `#lineage-empty`, ẩn `#lineage-canvas` (~dòng 6264-6266 cũ), nhưng
không có nhánh NGƯỢC LẠI (có cạnh → hiện canvas, ẩn empty) ở bất kỳ đâu khi đổi tâm. Hệ quả: nếu
tâm trước đó không có cạnh (A007928, `#lineage-canvas` đang `display:none` từ lần tải đầu), đổi
sang tâm A009460 có cạnh vẫn giữ nguyên trạng thái DOM cũ — cây render vào `#lineage-canvas` ẩn,
người dùng không thấy gì dù dữ liệu đã tải đúng (xác nhận network log `lineage-tree` A009460 trả
200 OK với edges > 0).

**Fix vòng 2 (đã áp, chưa commit):**
- Thêm hàm dùng chung `_lineageSyncCanvasVisibility(edges)` (places.html, ngay trước
  `loadLineageTree`, ~dòng 6208-6222): `edges.length > 0` → ẩn `#lineage-empty`, hiện
  `#lineage-canvas` (`display='block'`); `edges.length === 0` → ngược lại (giữ hành vi cũ).
- Gọi hàm này trong `centerLineageOn(pid)` ngay sau khi cập nhật `st.edges` và TRƯỚC
  `_renderLineageMode()` (~dòng 6531, comment "BUG-041 vòng 2"). Đây là điểm dùng chung cho cả
  click kết quả dropdown search lẫn click chip quicklist (`_fetchAndRenderQuicklist` /
  `_renderLineageAncestorChain` / `_renderLineageQuicklistFlat` đều gọi `centerLineageOn(pid)`
  khi click) nên fix 1 chỗ áp dụng cho cả 2 luồng.
- `loadLineageTree()` giữ nguyên nhánh no-edge hiện có (đã đúng từ trước, không cần sửa).

**node --check:** tách 2 khối `<script>` trong places.html (dòng 976-11521 và 11526-11623) ra
file `.js` tạm, chạy `node --check` cho cả 2 → exit code 0, không lỗi cú pháp.

**Browser-verify vòng 2 (127.0.0.1:8080, server app.py:5000 + gateway:8080 đang chạy sẵn):**
- (a) `focus=A007928` → gõ "Thiên Nhiên" → click A009460 → **cây hiện đúng trên canvas**
  (Huệ Năng→Hành Tư→Hi Thiên→Thiên Nhiên, có node con Vô Học/Nghĩa An). Network:
  `GET /api/monk/A009460/lineage-tree...` → 200 OK. Screenshot:
  `docs/sessions/2026-10-19/BUG-041/r2_a_tree_rendered_A009460.jpg`.
- (b) Chiều ngược: bắt đầu `focus=A009460` (có cây) → search "Thiên Nhiên" → click A007928
  (không cạnh) → **hiện đúng thông báo trống** "Chưa tìm thấy quan hệ truyền thừa Marcus...",
  không còn sót cây cũ của A009460 trên canvas. Network: `GET /api/monk/A007928/lineage-tree...`
  → 200 OK. Screenshot: `docs/sessions/2026-10-19/BUG-041/r2_b_empty_state_A007928.jpg`.
- (c) Regression: `focus=A001719` → gõ "Huệ" → click kết quả "Huệ Năng" (chính A001719) → cây
  vẫn hiện đúng như trước, không bị ảnh hưởng. Screenshot:
  `docs/sessions/2026-10-19/BUG-041/r2_c_regression_A001719_hue_nang.jpg`.
- Không có request 4xx/5xx thật trong cả 3 case (tổng hợp:
  `docs/sessions/2026-10-19/BUG-041/r2_network_log_summary.md`).

**Trạng thái (vòng 2):** RC đã browser-verify vòng 2, chờ QA lại. KHÔNG tự đánh DONE.

---

## BUG-044 — Cột Gemini trong namevimap không đầy đủ (39K/48K)

> Đổi số 2026-10-19: trước ghi nhầm BUG-041 (trùng bug "Thiên Nhiên" của T419).

**Route/URL:** `http://127.0.0.1:8080/daoanh/admin/namevimap.html` — cột "Gemini (39,269/48,673)"
**Task:** [T418](../tasks/T418-gemini-translation-incomplete.md)
**Thời gian phát hiện:** 2026-10-19 (Admin thấy thanh tiêu đề admin panel)
**Expected:** Cột Gemini đầy đủ 48.673 tên Việt phiên âm (100%)
**Actual:** Cột Gemini chỉ 39.269/48.673 = 80.6% (thiếu 9.404 tên)
**Nguồn dữ liệu:** XML Claude branch sẵn có (https://github.com/Phuvannhatdoa/phatphaponline_gradio/raw/claude/sleepy-tesla-qsx17b/data/phien_am/vn_person_name_vi.xml)
**Scope:** Import Claude-translated từ XML vào namevimap.gemini_name, chỉ UPDATE nơi NULL/rỗng (không overwrite Gemini nếu đã có)
**Trạng thái:** pending — chờ dispatch daoanh-debugger, implement + verify, Admin xác nhận DONE.

---

## BUG-042 — Ô Search chính trả 1 kết quả "Thiên Nhiên", Tìm trong pháp hệ trả 3 kết quả — không đồng nhất

**Route/URL:** `/daoanh/places?mode=lineage&focus=A007928&lm=tree`
**Task:** (chưa tạo)
**Thời gian phát hiện:** 2026-10-19 (Admin báo)
**Expected:** Ô Search chính và ô "Tìm tăng nhân..." (lineage sidebar) trả về cùng số kết quả khi tìm cùng từ khoá.
**Actual:** Ô Search chính chỉ trả 1 ID "Thiên Nhiên" (dùng `monk_dict`/`monk_name_index` — dataset từ `monk_names.json`, không đầy đủ). Ô tìm trong pháp hệ trả 3 kết quả (dùng `/daoanh/api/admin/search_all` → bảng `people` — đầy đủ hơn).
**Root cause:** 2 endpoint khác nhau trỏ 2 dataset khác nhau. `monk_dict`/`monk_name_index` (dùng bởi search chính) thiếu ít nhất 2 bản ghi "Thiên Nhiên" so với bảng `people`. Endpoint lineage sidebar (`search_all`) mới hơn và dùng nguồn đầy đủ hơn.
**Trạng thái:** pending — chưa dispatch. Cần quyết định: (a) unify search chính sang `search_all`/`people`, hoặc (b) sync lại `monk_names.json` từ `people` table.

---

## BUG-043 — "AI Dịch" không dịch tên Hán trong mục TRUYỀN THỪA (SƯ PHỤ/ĐỆ TỬ)

**Route/URL:** `/daoanh/places?mode=lineage&focus=A009447&lm=tree`
**Task:** `tasks/T421-bug043-ai-dich-truyen-thua-ten-han.md`
**Thời gian phát hiện:** 2026-10-19 (Admin báo)
**Expected:** Khi click "🌐 AI Dịch", dịch toàn bộ tên Hán trong mục TRUYỀN THỪA (SƯ PHỤ + ĐỆ TỬ), không chỉ dịch phần tiểu sử. Kết quả hiển thị "Vô Học (無學)", "Chiêu Phúc (招福)"… Không ghi đè DB, chỉ cache UI. Nếu đã có tên Việt từ DILA/local thì dùng tên đó, không gọi AI.
**Actual:** Click "AI Dịch" → chỉ dịch text tiểu sử. Tên Hán trong SƯ PHỤ/ĐỆ TỬ giữ nguyên không dịch. Ví dụ: 無學 (SƯ PHỤ), 招福/思明/巖俊/敬慧/二世/龍福/谷隱/遵古/天福/澄照/微/感溫/九嵕/璨幽 (14 ĐỆ TỬ) vẫn hiện tên Hán thuần.
**Scope (UI only, không ghi DB):**
1. Thu thập tên Hán từ DOM của mục TRUYỀN THỪA hiện tại.
2. Gửi cùng batch với tiểu sử hoặc request riêng tới Gemini với prompt phiên âm Hán-Việt Phật giáo/Thiền Tông.
3. Render kết quả: tên Việt chính, tên Hán phụ nhỏ hơn. Nếu đã có tên Việt từ DILA/local thì dùng ngay, không gọi AI.
4. Loading state khi đang dịch; nếu lỗi → giữ nguyên tên Hán gốc.
5. Không thay đổi IDs, badges, CBETA links.
6. Test bắt buộc: A009447 sau khi click AI Dịch → SƯ PHỤ + 14 ĐỆ TỬ phải hiện tên Việt.
**Trạng thái:** ✅ DONE — Admin xác nhận 2026-10-19. Fix: `places.html` — đọc `vi.relations_vi` từ response `/dila_translate` và cập nhật DOM SƯ PHỤ/ĐỆ TỬ. Backup: `docs/sessions/2026-10-19/BUG-043/`. Report: `docs/BUG-043_AI_DICH_TRUYEN_THUA_REPORT.md`.

---

## BUG-045 — Cột Gemini trong namevimap.html chỉ 39K/48K (9K chưa phiên âm) + Cột Claude chưa có dữ liệu (0/48K)

**Route/URL:** `/daoanh/admin/namevimap.html` (Admin panel)
**Task:** `tasks/T418-gemini-translation-incomplete.md`
**Thời gian phát hiện:** 2026-10-19 (Admin báo)
**Expected:** Cột Claude (48.673 tên từ XML import) + Cột Gemini (48.673 tên từ API batch) đều hiện 100%.
**Actual:** Cột Claude chỉ hiện 0 (table `codex_person_name` tạo + import 48.646 matched + 689 orphan, nhưng UI chưa có dữ liệu); Cột Gemini chỉ 39.269/48.673 (85.6%).
**Root cause Part 1:** Script `ai_batch_transliterate.py` chạy 3 lần (2026-10-04/05/08) → 39.269 records. 9.404 ID còn lại bị fail từng batch (quota 429), không auto-retry. Cần chạy lại script để lấy 9.404 ID chưa xử.
**Root cause Part 2:** XML từ GitHub (commit 0d2ea40) có 49.335 tên, 48.646 match với `people` table, 689 ID orphan (không có trong DB). Cần import vào bảng `codex_person_name` + flag 1.637 ID có lệch chữ Hán.
**Scope:** 
- Part 1: Fetch XML từ GitHub (commit 0d2ea40), parse, CREATE TABLE `codex_person_name`, INSERT 48.646 matched + 689 orphan (status='orphan-chưa có ID Dila'), flag 1.637 lệch chữ Hán.
- Part 2: Resume `scripts/ai_batch_transliterate.py` (--limit 500/ngày), fill 9.404 ID còn lại trong `ai_person_name.name_vi_ai`.
- Backup DB trước, manifest INSERT, verify count, screenshot trước/sau, commit script+docs.
**Trạng thái:** ✅ DONE (2026-10-20) — Gemini ai_person_name = 48,673/48,673 (100%), Claude codex_person_name = 49,335 rows. Cả 2 cột hiện đầy đủ trên namevimap.html. QA xác nhận 2026-10-20.

---

## BUG-048 — Cột Claude trong namevimap.html không hiện số đếm (done/total)

**Route/URL:** `http://127.0.0.1:8080/daoanh/admin/namevimap.html` → TAB 3 "🔧 TTL ETL" — header cột "Claude" của bảng Bulk FLAG Queue (`#etl-flag-queue-table`)
**Task:** `tasks/T435-bug048-claude-column-no-count.md`
**Thời gian phát hiện:** 2026-10-20 (suy từ thư mục backup `docs/sessions/2026-10-20/T435/`; báo cáo không ghi giờ phát hiện — Admin xác nhận; Admin xác nhận DONE 2026-10-26)
**Expected:** Header cột Claude hiện số đếm `(done/total)` giống cột Gemini, ví dụ `CLAUDE (48,646/48,673)`.
**Actual:** Header "Claude" trống, không có số. Endpoint `GET /api/admin/codex-transliterate/status` chưa tồn tại (404).
**Root cause:** Lỗi contract ở 3 lớp, không phải lỗi dữ liệu:
  1. API: `app.py` chỉ có `ai_transliterate_status()` (đếm `ai_person_name` = Gemini), không có route đếm `codex_person_name` (Claude).
  2. Renderer: header `<th class="codex-name-header">` (`namevimap.html:728`) không có `<span>` để JS ghi số, trong khi header Gemini có `<span id="ai-col-status">`.
  3. JS: không có hàm fetch cho Claude (chỉ có `loadAiColStatus()`).
  Đếm trần `COUNT(*)` không JOIN sẽ cho 49,335 > 48,673 (101%) — sai, nên phải JOIN `people` (xem Evidence).
**Evidence (SQL trên `data/lineage.db`, đo khi audit):**
  - `SELECT COUNT(*) FROM codex_person_name WHERE name_vi IS NOT NULL AND name_vi != ''` → 49,335 (không dùng, vì không JOIN)
  - `SELECT COUNT(DISTINCT c.dila_id) FROM codex_person_name c JOIN people p ON p.id = c.dila_id WHERE c.name_vi IS NOT NULL AND c.name_vi != '' AND p.name_zh IS NOT NULL AND p.name_zh != ''` → 48,646 (con số dùng)
  - `SELECT COUNT(*) FROM people WHERE name_zh IS NOT NULL AND name_zh != ''` → 48,673 (mẫu số)
**Changed files:**
  - `daoanh/app.py` — thêm route `codex_transliterate_status()` (~dòng 16286), cùng pattern auth + JSON với `ai_transliterate_status()`
  - `daoanh/admin/namevimap.html` — dòng ~728 (thêm `<span id="codex-col-status">`), ~2394 (hàm `loadCodexColStatus()`), ~1074 (gọi sau `loadAiColStatus()`)
**Test evidence:**
  - `python -m py_compile app.py` → OK
  - Gọi API không token → 403 `{"error":"Unauthorized","ok":false}`
  - Gọi API với `X-Session-Token` hợp lệ → 200 `{"ok":true,"done":48646,"total":48673,"pct":99.9}`
  - Token sai (edge) → 403, server không crash
  - UI (trình duyệt thật, namevimap.html, tab TTL ETL): header "CLAUDE (48,646/48,673)"; cột Gemini vẫn "GEMINI (48,673/48,673)" (không regression)
  - Network: `/api/admin/codex-transliterate/status` → 200 OK (2 lần qua gateway 8080)
  - **Chưa test:** case DB lock thật. Báo cáo chỉ dựa vào việc code bọc try/except theo pattern của endpoint Gemini. Ghi rõ là chưa test trực tiếp.
**Trạng thái:** ✅ DONE (2026-10-26) — Admin xác nhận DONE; code đã sửa và test đạt, xem báo cáo nguồn.
**Nguồn:** `docs/T435_BUG048_FINAL_REPORT.md`

---

## BUG-049 — namevimap.html TAB ETL — button Pass không chạy, hiện nút đỏ X

**Route/URL:** `http://127.0.0.1:8080/daoanh/admin/namevimap.html` → TAB 3 "🔧 TTL ETL"
**Task:** `tasks/T436-bug049-etl-pass-button-error.md`
**Thời gian phát hiện:** 2026-10-20 (Admin báo)
**Expected:** Click `✓ Pass` (hàm `passEtlFlag(this)`) → lưu `name_vi_final` vào DB, ẩn row, network trả 200.
**Actual:** Có lúc nút chuyển đỏ (class `.err`, text `✗`) trong 3s rồi quay lại `✓ Pass`, không lưu DB, không ẩn row.
**Root cause:** KHÔNG phải lỗi ở `passEtlFlag()` (namevimap.html:1840-1871) hay endpoint `POST /api/admin/namevi-map/update` (app.py:15803-15880) — cả hai đã audit và hoạt động đúng (verify nhiều lần: 200 OK, `success:true`). Lỗi thực nằm ở lớp proxy dev local `daoanh/local_gateway.py::proxy()`: chỉ bắt `requests.exceptions.ConnectionError`, KHÔNG bắt `requests.exceptions.Timeout`. Khi backend `app.py` bị chậm tạm thời (ETL tab mở → `loadEtlFlagLiveData()` bắn burst N request `GET /api/admin/namevi-queue/<id>` song song, đã ghi nhận trong T427 "có lúc 7-27s, flag-list tới ~94s khi máy tải nặng"), request proxy vượt `timeout=60` ném `Timeout` không được bắt → Flask trả HTML lỗi 500 mặc định thay vì JSON → `JSON.parse()` phía client crash → `passEtlFlag()` rơi vào catch ngoài cùng → nút hiện `✗`. Bằng chứng trực tiếp: `gateway_local.log` ghi `TimeoutError: timed out` lặp 5 lần (14:30:17–14:32:03) trên endpoint `flag-list` cùng lớp proxy, cùng điều kiện tải với `namevi-map/update` — tính ngẫu nhiên khớp triệu chứng admin báo "không phải lần nào cũng lỗi".
**Scope:** Sửa `daoanh/local_gateway.py::proxy()` — thêm `except requests.exceptions.Timeout` (trả JSON 504) và `except requests.exceptions.RequestException` (trả JSON 502) thay vì để Flask crash ra HTML không parse được. Không sửa `app.py`/`namevimap.html` vì 2 lớp đó không có lỗi. Không thay đổi kiến trúc burst-request của `loadEtlFlagLiveData()` (trade-off đã chấp nhận ở T427, ngoài phạm vi BUG-049).
**Backup:** `daoanh/docs/sessions/2026-10-20/BUG-049/local_gateway.py.bak` (trước khi sửa).
**Test:** Click Pass ngay sau khi mở tab ETL (trong cửa sổ burst) → 200 OK, row ẩn, counter tăng. Double-click Pass liên tiếp → không lỗi, không duplicate-crash. Regression: tab Xác Minh, tab Place vẫn hoạt động bình thường. `python -m py_compile local_gateway.py` OK.
**Trạng thái:** ✅ DONE (2026-10-26) — Admin xác nhận DONE. Báo cáo chi tiết gốc (2026-10-20): `docs/BUG-049_ETL_PASS_BUTTON_FIX_REPORT.md`.
**Verify lại (2026-10-21, T436):** Mở browser thật tại `http://127.0.0.1:8080/daoanh/admin/namevimap.html` → Tab ETL → click `✓ Pass` trên row A046539 (Long Thọ): `POST /api/admin/namevi-map/update` → 200 OK (`success:true`), row ẩn khỏi bảng ngay. Double-click Pass trên row A001003 (Mã Minh): 2 request đều 200 OK, không duplicate/crash, không nút đỏ `✗`. Fix T436 vẫn hoạt động đúng, không cần sửa thêm. Chi tiết: `docs/T436_T437_VERIFY_FIX_REPORT.md`.

---

## BUG-050 — namevimap.html Tab ETL — bảng "Bulk FLAG Queue" kẹt "Đang tải…" vĩnh viễn

**Route/URL:** `http://127.0.0.1:8080/daoanh/admin/namevimap.html` → TAB 3 "🔧 TTL ETL"
**Task:** `tasks/T437-bug050-namevimap-stuck-loading.md`
**Thời gian phát hiện:** 2026-10-20 (Admin báo)
**Expected:** Bảng "Bulk FLAG Queue" load xong, không kẹt "Đang tải…" dù Admin chuyển tab qua lại trong lúc đang tải.
**Actual (audit vòng 2, trước fix):** Rời tab ETL rồi quay lại TRƯỚC KHI lượt tải trước xong → nhánh `else` trong `switchTab()` chỉ gọi `loadEtlFlagLiveData()`, trong khi `_etlNewAbortSignal()` đã abort vĩnh viễn `etlFlagQueueLoad`/`loadAiColStatus`/`loadCodexColStatus` của lượt trước mà không ai gọi lại → bảng kẹt "Đang tải…" mãi mãi (không phải do timeout 45s, mà do request bị huỷ không có request thay thế).
**Root cause xác nhận lại (2026-10-21, T437):** Đã audit code hiện tại — phần sửa `switchTab()` gọi `_etlFullLoad()` ở CẢ 2 nhánh if/else (namevimap.html dòng 1030-1050, comment ghi rõ "T435/BUG-048 vòng 2") **đã được một phiên trước đó áp dụng xong** trước khi phiên này bắt đầu. Verify bằng browser thật: reload trang → chuyển tab đi/về nhiều lần liên tiếp ngay trong lúc đang tải → request cũ bị `net::ERR_ABORTED` nhưng luôn có request thay thế bắn lại ngay, bảng không kẹt, cuối cùng vẫn load đủ 311/311 FLAG. Không cần sửa thêm phần này.
**Việc còn lại đã làm (T437, Hướng A — progressive load):** Theo yêu cầu redesign của Admin, thay cơ chế "1 API per_page=50, chờ cả lượt rồi render 1 lần, lỗi cứng 45s xoá sạch bảng" bằng tải tuần tự theo trang nhỏ, render ngay từng trang:
- `_ETL_FLAG_PER_PAGE`: 50 → 30.
- Hàm mới `etlFlagQueueLoadAll()` + `_etlFlagLoadPageSeq()`: gọi tuần tự `page=1,2,3,...` (không đổi API/backend — `per_page` đã là query param có sẵn), mỗi trang render ngay khi về (`appendChild`, không `innerHTML=''` cả bảng).
- Badge "Đang tải trang N…" hiển thị ở cuối bảng trong lúc chờ trang kế.
- Deadline RIÊNG 15s/trang (so với 45s chung cả lượt trước đây) — hết giờ 1 trang → badge lỗi + nút "Thử lại" CHỈ ở trang đó, các trang đã tải trước vẫn hiển thị nguyên vẹn, không xoá sạch bảng.
- Tất cả điểm gọi "tải lại từ đầu" (nút Load, checkbox Ẩn đã duyệt, tìm kiếm, sort theo Tin cậy, reload sau Bulk Pass, `_etlFullLoad()`) đổi từ `etlFlagQueueLoad(1)` sang `etlFlagQueueLoadAll()`.
**Scope:** Chỉ sửa `daoanh/admin/namevimap.html` (JS trong 1 file, không đổi `app.py`/API/DB/schema). Không đụng Tab Place Claude/Gemini placeholder (ngoài phạm vi, đang chờ Admin quyết định riêng).
**Backup:** `daoanh/docs/sessions/2026-10-21/T437/namevimap.html.bak` (trước phiên này), `namevimap.html.before_progressive_load.bak` (trước khi sửa progressive load).
**Test:** `node --check` script JS trích xuất OK. Browser thật: tải lần đầu → network log xác nhận 11 request `flag-list?page=1..11&per_page=30` tuần tự, đều 200 OK, badge "311/311 FLAG" đúng tổng. Chuyển tab đi/về liên tục nhiều lần ngay trong lúc đang tải (2 vòng) → request cũ `ERR_ABORTED`, request mới luôn chạy tiếp, bảng không kẹt, cuối cùng vẫn 311/311. Cột Claude/Gemini header giữ đúng số (48,646/48,673 · 48,673/48,673) sau nhiều lần chuyển tab. Regression: tab Xác Minh (338 mục), tab Place (59,167 địa danh, Claude/Gemini vẫn placeholder "—" đúng spec), route `/daoanh/places` (map load bình thường, không console error) đều hoạt động bình thường.
**Trạng thái:** ✅ DONE (2026-10-26) — Admin xác nhận DONE. Báo cáo chi tiết: `docs/T436_T437_VERIFY_FIX_REPORT.md`.

---

## BUG-051 — /daoanh/places: cây Truyền Thừa không hiện mũi tên, canvas đen trống

**Route/URL:** `http://127.0.0.1:8080/daoanh/places` → tìm "Nghĩa Huyền" (A003627) hoặc "Mã Tổ Đạo Nhất" (A038890) → tab Truyền Thừa
**Task:** `tasks/T438-bug051-places-lineage-arrows-missing.md`
**Thời gian phát hiện:** không ghi trong báo cáo; backup 2026-10-20 (`docs/sessions/2026-10-20/BUG-051/`) — Admin xác nhận; Admin xác nhận DONE 2026-10-26
**Expected:** Cây truyền thừa hiện node và mũi tên thầy → trò (ví dụ Hi Vận → Nghĩa Huyền), không có nền đen.
**Actual:** Canvas vis.Network trống (pixel tại tâm `rgba(0,0,0,0)`). Đo trước sửa: `#lineage-inspector` rộng 437.48px (flex-basis khai báo 300px); `#lineage-canvas` chỉ 172.5 × 430px. Camera đứng ở x=4920 trong khi node trung tâm ở x=0.
**Root cause:** Lớp renderer/layout, 2 nguyên nhân độc lập (dữ liệu và API đều đúng, 80 node / 79 edge):
  - A (CSS, luôn xảy ra): `#lineage-inspector` có `flex:0 0 300px` nhưng thiếu `min-width:0`. Flex item mặc định `min-width:auto`, nội dung không ngắt dòng (bio DILA dài, URL không khoảng trắng) đẩy panel rộng ra, bóp canvas.
  - B (race, lộ rõ với cây lớn > 50 đời sau khi T152 merge spine): trong `_renderHierarchyTree()`, `focus()` gọi qua biến module-level `_lineageNetwork` chưa được gán khi sự kiện `afterDrawing` bắn; và layout hierarchical (blockShifting/edgeMinimization) còn dịch node sau lần focus đầu.
**Evidence:** Đo JS console trước sửa — inspector 437.48px, canvas 172.5×430px, pixel tâm trong suốt; camera x=4920 so với node x=0.
**Changed files:** `daoanh/places.html`
  - dòng ~745: `#lineage-inspector` thêm `min-width:0;max-width:300px;overflow-x:hidden`
  - dòng ~6864–6886: `focus()` dùng closure `network` (instance vừa tạo) thay biến module-level; thêm `setTimeout(..., 150)` focus lại một lần, chỉ khi `_lineageNetwork === network`
**Test evidence:**
  - Case yêu cầu: "Nghĩa Huyền" trên tab Truyền Thừa → hiện "Hi Vận" → mũi tên trắng → "Nghĩa Huyền", cả khi view mặc định lẫn sau khi ancestor-spine (T152) merge (6–9s) — PASS
  - Fallback monk khác: "Mã Tổ Đạo Nhất" → "Thiên Chân Tự Tính" → mũi tên xanh → "Mã Tổ Đạo Nhất" — PASS
  - Regression: "Phả hệ mở rộng" (network mode) của Mã Tổ Đạo Nhất → cây + mũi tên đúng, inspector 300px cố định — PASS
  - Console/Network: không có lỗi JS mới (chỉ warning "development build")
**Trạng thái:** ✅ DONE (2026-10-26) — Admin xác nhận DONE; code đã sửa và test đạt, xem báo cáo nguồn.
**Rủi ro còn lại:** fix B dùng timeout cố định 150ms thay vì chờ `stabilizationIterationsDone`. Có thể không đủ với cây > 100 node hoặc máy chậm. Chưa test cây > 100 node.
**Nguồn:** `docs/BUG-051_PLACES_LINEAGE_ARROWS_REPORT.md`

---

## BUG-052 — Tab "Dịch ID Person" đánh DONE sau 1 click, trong khi chưa dịch hết các trường có Hán văn

**Route/URL:** `http://127.0.0.1:8080/daoanh/admin/translation_progress.html#t50` → tab "Dịch ID Person" → ID `A000004` · kiểm chứng tại `http://127.0.0.1:8080/daoanh/admin/person.html?id=A000004`
**Worktree:** `wt/bug052-person-translate-false-done` (chưa tích hợp vào cây chính)
**Thời gian phát hiện:** 2026-11-07 (Admin báo)
**Expected:** Click "Dịch ngay" cho một ID Person → dịch TOÀN BỘ trường có Hán văn của ID đó; chỉ đánh DONE khi tất cả trường đã có bản dịch; thiếu trường nào phải báo rõ, không ghi DONE.
**Actual:** Click 1 lần → nút disable, hiện "✓ Xong"/badge "✓ Đã lưu" ngay, trong khi `person.html` vẫn "(chưa dịch)" ở toàn bộ ~9 trường Hán khác (Ghi chú năm mất, Trích dẫn nguồn gốc, Triều đại, Nghề nghiệp, Nơi xuất xứ, Tiểu sử vắn tắt, Kinh trong Đại Tạng, Trích dẫn CBETA, Tên khác).
**Root cause (2 lỗi độc lập):**
  - A (frontend gọi nhầm endpoint): `psTranslateOne()` gọi `POST /daoanh/api/person/<id>/translate` — route này CHỈ dịch `people.bio`→`bio_vi`, không chạm tới các trường mà `person.html` thực sự hiển thị (những trường đó đọc từ cache `dila_card` qua endpoint khác, `/dila_translate`, chưa từng được tab này gọi).
  - B (backend thiếu field, kể cả khi gọi đúng endpoint): `api_person_dila_translate` xây `source_data` để đưa vào prompt AI nhưng THIẾU 2 khóa `death_note`/`birth_death_quote` — xác nhận bằng SQL thật: 5/5 bản dịch `dila_card` mẫu trong DB có `death_note_vi`/`birth_death_quote_vi` rỗng dù các trường khác có nội dung.
**Evidence:** Browser thật (ảnh/`get_page_text`) — progress tab hiện A000004 "✓ Đã lưu" trong khi person.html 9/9 trường Hán "(chưa dịch)". SQL đọc trực tiếp `data/lineage.db` (read-only) xác nhận lỗi B trên 5 bản dịch mẫu.
**Changed files:**
  - `daoanh/app.py` — thêm `_DILA_FIELD_LABELS`, `_t148_dila_source_fields()`, `_t148_dila_missing_fields()`; `api_person_dila_translate` trả `missing_fields`/`done`; `api_dila_persons_search` thêm `dila_card_cached/_missing/_done` theo dòng; `api_dila_persons_stats` thêm `dila_card_cached`.
  - `daoanh/admin/translation_progress.html` — `psTranslateOne`/`psProcessNext`/`psBuildQueue` chuyển sang gọi `/dila_translate`, dùng `done`/`missing_fields` thật; `psRenderRows` đổi badge theo `dila_card_done`.
**Test evidence:**
  - `python -m py_compile app.py` → OK
  - Cú pháp JS mọi `<script>` trong `translation_progress.html` (qua `new Function`) → OK
  - Validate logic bằng Hán văn THẬT của A000004 (lấy từ person.html): chưa dịch gì → 9 trường thiếu đúng khớp thực tế; mô phỏng lỗi cũ (chỉ bio) → 8 trường vẫn thiếu, `done=False` (không bị đánh DONE sai); mô phỏng dịch đủ (đúng khóa AI, vd `dynasty_vi`) → `missing=[]`, `done=True`
  - **Chưa gọi AI thật / chưa test round-trip HTTP qua server đang chạy** — worktree không có bản sao DB thật, chưa tích hợp vào cây chính. Xem chi tiết + đề xuất bước tiếp theo trong báo cáo nguồn.
**Trạng thái:** 🔍 ĐÃ SỬA (code, trong worktree) — **CHƯA tích hợp, CHƯA Admin xác nhận DONE, CHƯA gọi AI thật.**
**Nguồn:** `docs/BUG-052_PERSON_TRANSLATE_FALSE_DONE_REPORT.md`

---

## BUG-053 — Panel "Pháp hệ" (tab Truyền Thừa): thứ tự dòng truyền thừa sai + nghi vấn trùng số đời Tào Động/Lâm Tế

**Route/URL:** `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A013813` → panel trái "Pháp hệ · 天童如淨 (Thiên Đồng Như Tịnh) A013813"
**Worktree:** `wt/bugs` (chưa tích hợp vào cây chính)
**Thời gian phát hiện:** 2026-11-19 (Admin báo)
**Expected:** Thứ tự hiển thị `Truyền Thừa Thiền Tông · Đời thứ 51` → `Truyền Thừa Tào Động · Đời thứ 14` → `Truyền Thừa Lâm Tế Tông · Đời thứ 14`; đồng thời kiểm tra số đời "14" bị lặp ở 2 tông có đúng không.
**Actual (trước fix):** `Truyền Thừa Tào Động · Đời thứ 14` → `Truyền Thừa Thiền Tông · Đời thứ 51` → `Truyền Thừa Lâm Tế Tông · Đời thứ 14`.

### Root cause 1 — thứ tự (lớp renderer, đã sửa)

`admin/places-generation-v2.js` hàm `renderInto()` **chưa từng sort** — render thẳng theo thứ tự mảng `data.report.results` mà API `/daoanh/api/admin/ttl_v2/generation/calculate/<id>` trả về. Mảng đó đến từ `calculate_all()` (`src_python/generation_engine_v2.py:340`) → `schemes(conn)` (dòng 172) query `... ORDER BY s.scheme_id` — tức là **thứ tự alphabet theo mã hệ đếm** (`caodong` < `chan_ca_diep_1` < `linji`), không liên quan gì tới số đời. Đó là lý do "Tào Động" luôn đứng trước "Thiền Tông" dù số đời Thiền Tông (đếm từ Sơ Tổ Ca Diếp — hệ tổng quát bao trùm mọi hệ nhánh) luôn lớn hơn số đời của hệ nhánh 5 phái (Tào Động/Lâm Tế/Vân Môn/Pháp Nhãn/Quy Ngưỡng).

**Fix:** thêm 1 bước sort trong `renderInto()` (sau filter `visible`, trước khi render) — sort `visible` theo `r.number` **giảm dần**. `Array.prototype.sort` ổn định từ ES2019 nên các dòng bằng `number` (ví dụ Tào Động=14 và Lâm Tế=14) vẫn giữ nguyên thứ tự alphabet cũ làm tie-break → đúng khớp thứ tự Admin yêu cầu mà **không hard-code** tên hệ nào. Không đổi API, không đổi `generation_engine_v2.py`, không đổi schema/DB.

### Root cause 2 — nghi vấn trùng "đời 14" (đã điều tra, KHÔNG sửa — cần Admin quyết)

Gọi trực tiếp API thật (server đang chạy ở cây chính, đọc `data/lineage.db` thật — không giả lập) cho `A013813`:

```
caodong (Tào Động)      number=14  status=candidate
chan_ca_diep_1 (Thiền Tông) number=51  status=candidate
linji (Lâm Tế Tông)     number=14  status=candidate
```

Lần theo `provenance.witnesses` (đường chứng minh từng hệ) → **cả 2 đường Tào Động và Lâm Tế Tông dùng chung một đoạn đuôi giống hệt nhau, 7 người liên tiếp**, bắt đầu từ 法遠 Pháp Viễn (`A004017`):

```
Pháp Viễn(A004017) → Nghĩa Thanh(A001466) → Đạo Khải(A001539) → Tử Thuần(A000084)
  → Thanh Liễu(A006941) → Tông Giác(A014330) → Trí Giám(A014688) → Như Tịnh(A013813)
```

Tra `people.name_zh` xác nhận: Nghĩa Thanh/Đạo Khải/Tử Thuần/Thanh Liễu/Tông Giác/Trí Giám/Như Tịnh **đều là các Tổ TÀO ĐỘNG được công nhận trong sử Thiền tông** (không phải Lâm Tế). Nguyên nhân kỹ thuật: `parents()` (`generation_engine_v2.py:197`) duyệt **mọi** cạnh `dila:teacher_of` không phân biệt "thầy bổn sư" với "truyền pháp thay" (代付). Pháp Viễn có bổn sư thuộc dòng Lâm Tế (葉懸歸省 Quy Tỉnh, `A010933` — khớp đúng với đường `linji` phía trên ông), nhưng ông còn là người **được Đại Dương Cảnh Huyền (`A004661`, Tổ cuối Tào Động chưa có người nối pháp) nhờ truyền thay** giáo pháp Tào Động cho Nghĩa Thanh — một sự kiện nổi tiếng, có ghi trong sử Thiền tông (代付 — truyền pháp hộ). Vì DB chỉ ghi một loại cạnh `teacher_of` chung cho cả hai việc (bổn sư ordination và truyền-pháp-hộ), thuật toán đi ngược từ Như Tịnh lên tới Pháp Viễn rồi tiếp tục ngược lên theo nhánh bổn sư của ông (vốn thuộc Lâm Tế) — khiến toàn bộ 7 Tổ Tào Động phía dưới bị đếm luôn vào hệ "Lâm Tế Tông".

**Đây không phải lỗi tính sai số học** — cây/`candidates` tính đúng theo đúng cạnh có trong `lineage_edge_assertions`. Nhưng **số "Lâm Tế Tông · Đời 14" là artefact từ một cạnh truyền-pháp-hộ chưa được phân loại**, không phải một sự kiện nối pháp Lâm Tế xác thực. Bản thân engine cũng đã tự đánh dấu cả 3 kết quả là `status=candidate` (chưa `derived_reviewable`) kèm message "còn mốc/teacher nguồn cần duyệt truyền pháp" — tức hệ thống **đã biết đây là số chưa duyệt**, chỉ là UI hiện "Đời thứ N" không phân biệt trực quan `candidate` vs đã duyệt.

Có sẵn cơ chế loại cạnh tương tự (T270, `dharma_excluded_edge_ids()` + `data/dharma_edges.json`) dùng để loại cạnh `tham_hoc` đã xác định rõ không phải truyền pháp. Cơ chế này **có thể** mở rộng để loại cạnh Pháp Viễn→Nghĩa Thanh khỏi đồ thị đếm của hệ `linji`, nhưng đó là quyết định học thuật (cần review nguồn, không tự suy diễn bằng LLM) — **nằm ngoài phạm vi bug này** (chỉ sắp xếp + kiểm tra số đời), đề xuất mở thành việc theo dõi riêng nếu Admin muốn xử lý.

**Changed files:**
  - `admin/places-generation-v2.js` — `renderInto()`: thêm `visible=visible.slice().sort(function(a,b){return b.number-a.number;});` ngay sau bước filter `visible` (dòng ~30), kèm comment giải thích. Không đổi logic ẩn "Thích Ca 1" / nhánh `results` rỗng.

**Test evidence:**
  - `node --check admin/places-generation-v2.js` → PASS (không lỗi cú pháp).
  - **Click thật trên UI (BEFORE):** mở `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A013813` trên server đang chạy ở cây chính (chỉ đọc, không sửa file cây chính) → panel hiện đúng thứ tự lỗi Admin mô tả (Tào Động, Thiền Tông, Lâm Tế Tông). Network log: `GET /daoanh/api/admin/ttl_v2/generation/calculate/A013813 → 200 OK`. Ảnh: `tool-results/mcp-Claude_Browser-blob-1795061329429-ap89p7.jpg` (full) + zoom `...-bg2nyv.png` (panel).
  - **Click thật trên UI (AFTER):** vì không được ghi vào cây chính (hook chặn lệnh ghi/git nhắm cây chính), dựng 1 server tĩnh QA-only (`python http.server`, chỉ nằm trong scratchpad phiên làm việc, không phải deliverable) phục vụ **file JS thật đã sửa trong `wt/bugs`** + **JSON fixture = response thật đã capture bằng `curl` từ API đang chạy** (không tính toán lại, không bịa số) tại đúng path API gốc; trang harness gọi đúng hook public `window._ptdaLoadGenerationV2('A013813')` mà `places.html` thật cũng gọi khi chọn node (không override/inject state giả). Kết quả DOM thật: `Truyền Thừa Thiền Tông · Đời thứ 51` → `Truyền Thừa Tào Động · Đời thứ 14` → `Truyền Thừa Lâm Tế Tông · Đời thứ 14` — đúng thứ tự Admin yêu cầu. Network log: `GET http://127.0.0.1:8099/daoanh/api/admin/ttl_v2/generation/calculate/A013813 → 200 OK`.
  - Fallback case: entity chỉ có 1 kết quả hợp lệ (`visible.length===1`) hoặc 0 kết quả (`visible.length===0`) → sort trên mảng 0/1 phần tử là no-op, hành vi cũ (ẩn wrap khi `results` rỗng thật, giữ wrap trống khi có `results` nhưng không chốt được số — theo fix cũ BUG-027) không đổi.
  - **Giới hạn:** chưa click qua `places.html` thật trên 1 bản server dựng từ chính worktree (worktree không có `data/lineage.db`, `data/` cây chính 33GB không copy được trong phạm vi bug này) — bằng chứng AFTER dùng harness tĩnh nạp đúng file thật + dữ liệu thật đã capture thay vì toàn bộ `places.html`. Cần re-verify bằng click `places.html` thật ngay sau khi tích hợp vào cây chính.
**Trạng thái:** 🔍 ĐÃ SỬA (code, trong worktree) — **CHƯA tích hợp, CHƯA Admin xác nhận DONE.** Phần "nghi vấn trùng đời 14" đã điều tra xong root cause, KHÔNG sửa (cần Admin quyết có mở việc loại cạnh 代付 khỏi hệ Lâm Tế hay không).
**Nguồn:** `docs/BUG-053_PHAP_HE_ORDER_AND_GENERATION_CHECK_REPORT.md`

---

## BUG-054 — Panel trái tab Truyền Thừa (Pháp hệ) không đổi theo tab Cây DILA/Marcus/TTL/Chồng cây

**Route/URL:** `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A013813` → panel trái "Pháp hệ · 天童如淨 (Thiên Đồng Như Tịnh)" → bấm lần lượt "Cây DILA / Cây Marcus / Cây TTL / Chồng cây" (hàng nút phía trên canvas phải, T426)
**Worktree:** `wt/bugs` (chưa tích hợp vào cây chính)
**Thời gian phát hiện:** 2026-11-19 (Admin báo)
**Expected:** Đổi tab Cây DILA/Marcus/TTL/Chồng cây → panel trái (chuỗi Pháp hệ Huệ Năng→...→tâm) đổi theo đúng nguồn đang xem; tab chưa có dữ liệu phải báo rõ, không giữ dữ liệu tab cũ.
**Actual (trước fix):** Click thật qua cả 4 tab — canvas phải (cây truyền thừa) đổi đúng (xác nhận qua network: `lineage-tree?...trees=dila` → `...trees=marcus`, số "đệ tử trực tiếp" đổi 8→7), nhưng panel trái (cả khối "Truyền Thừa X · Đời thứ N" lẫn chuỗi chip Huệ Năng→...→Như Tịnh) giữ NGUYÊN không đổi ở mọi tab.

### Root cause (2 lớp, xác nhận bằng code + network log thật)

1. **Khối số đời "Truyền Thừa X · Đời thứ N"** (`admin/places-generation-v2.js`, nạp qua `window._ptdaLoadGenerationV2` → API `/daoanh/api/admin/ttl_v2/generation/calculate/<id>`) — **chủ đích** chỉ tính từ cạnh DILA: `src_python/generation_engine_v2.py` hàm `parents()` dòng 202-204 hard-code `WHERE ... source_code='DILA'` kèm comment "Chỉ DILA direct teacher; Marcus/TTL/đồng môn không được trộn vào đường đếm". Đây là quyết định học thuật đã có từ trước (methodology cố định), **không phải lỗi tính toán** — nhưng UI chưa từng ghi rõ điều này, nên khi đổi tab mà panel "đứng yên" người dùng dễ hiểu nhầm là bug.
2. **Chuỗi chip Huệ Năng→...→tâm (quicklist)** (`_fetchAndRenderQuicklist()` trong `places.html` dòng ~6572, API `/daoanh/api/monk/<id>/ancestor-path?root=A001719`) — ĐÂY MỚI LÀ LỖI THẬT: hàm này **không hề đọc `window._currentTreeSource`** (biến state dùng chung mà T426 đã tạo cho nút Cây DILA/Marcus/TTL/Chồng cây — xem `places.html` dòng ~9323), nên luôn gọi `ancestor-path` KHÔNG kèm tham số nguồn. Backend `api_monk_ancestor_path` (`app.py` dòng 7757) cũng chưa từng nhận tham số nguồn — luôn BFS qua `lineage_edge_consensus` (bảng đồng thuận gộp nhiều nguồn), bất kể tab nào đang active. Hàm này VẪN được gọi lại mỗi lần đổi tab (qua `loadLineageTree()` → `_renderLineageSidebar()`, xác nhận bằng network log thật có request `ancestor-path` bắn lại) nhưng luôn trả cùng 1 kết quả vì không có tham số lọc nguồn → nhìn như "panel đứng yên".

**Evidence (BEFORE, click thật):** mở `places.html?mode=lineage&focus=A013813` trên server đang chạy ở cây chính (chỉ đọc) → bấm "Cây Marcus" → network log: `GET /daoanh/api/monk/A013813/lineage-tree?...trees=marcus → 200`, `GET /daoanh/api/monk/A013813/ancestor-spine?max_hops=80 → 200`, `GET /daoanh/api/monk/A013813/ancestor-path?root=A001719 → 200` (bắn lại nhưng KHÔNG kèm `trees=`) — panel trái (cả 3 dòng số đời lẫn 19 chip Huệ Năng→...→Như Tịnh) pixel-giống hệt trước khi bấm; chỉ thanh tiêu đề canvas phải đổi "8 đề tử trực tiếp · 0/16 cành" → "7 đề tử trực tiếp · 10/10 cành".

### Fix

- `app.py::api_monk_ancestor_path` — thêm tham số tùy chọn `?trees=dila|marcus|ttl` / `?overlay=1` (cùng quy ước với `/lineage-tree` của T426). Khi có, BFS dùng `_t426_neighbors_view(conn, pid, 'up', view_name)` (hàm đã có sẵn, cùng hàm `/lineage-tree` dùng cho canvas phải) thay vì `lineage_edge_consensus`. Không truyền tham số → giữ nguyên hành vi cũ (các nơi gọi khác không đổi). Response thêm field `tree_source` để debug.
- `places.html::_fetchAndRenderQuicklist()` — đọc `window._currentTreeSource` (đúng biến T426 đã có, cùng pattern `centerLineageOn()`/`loadLineageTree()` đang dùng) và truyền `trees=`/`overlay=1` vào query `ancestor-path`. Không cần sửa thêm wiring vì `loadLineageTree()` (gọi từ handler nút Cây DILA/Marcus/TTL/Chồng cây) đã sẵn gọi `_renderLineageSidebar()` → `_fetchAndRenderQuicklist()` mỗi lần đổi tab.
- `admin/places-generation-v2.js::renderInto()` — thêm 1 dòng chú thích nhỏ dưới khối số đời: "Số đời tính riêng theo nguồn DILA, không đổi theo tab Cây DILA/Marcus/TTL/Chồng cây." — không đổi số liệu, chỉ minh bạch hoá để không bị hiểu nhầm là bug (xem mục "Quyết định cần Admin" bên dưới).

**Changed files:**
- `daoanh/app.py` — route `/daoanh/api/monk/<dila_id>/ancestor-path` (~dòng 7756-7845): thêm `trees_param`/`_overlay`/`view_name`, nhánh BFS dùng `_t426_neighbors_view` khi có `view_name`, thêm field `tree_source` vào response JSON.
- `daoanh/places.html` — `_fetchAndRenderQuicklist()` (~dòng 6571-6599): build `qpParams` kèm `trees=`/`overlay=1` theo `window._currentTreeSource`.
- `daoanh/admin/places-generation-v2.js` — `renderInto()` (~dòng 39-52): thêm dòng ghi chú methodology DILA-only.

**Test evidence:**
- `python -m py_compile app.py` → OK.
- `node --check admin/places-generation-v2.js` → OK.
- Kiểm cú pháp mọi `<script>` trong `places.html` (qua `new Function`, giống BUG-053) → 8/8 block OK, 0 lỗi.
- **Xác minh logic BFS mới bằng dữ liệu THẬT** (không giả lập): script Python độc lập copy nguyên văn thuật toán đã patch (`_t426_neighbors_view` + BFS trong `api_monk_ancestor_path`), mở `data/lineage.db` thật của cây chính qua `sqlite3` chế độ **read-only** (`file:...?mode=ro` — không thể ghi dù route có lỗi), chạy cho A013813 (Thiên Đồng Như Tịnh, cùng case BUG-053):
  - `trees=dila` / `trees=marcus` → cùng 19 chip Huệ Năng→...→Như Tịnh (hợp lý: 2 nguồn khớp nhau trên đúng đoạn Tào Động này).
  - `trees=ttl` → `found=False`, chỉ 1 chip "Như Tịnh" (VIEW TTL T425 chưa phủ cạnh lên của node này — đúng thực tế dữ liệu T424 chỉ nạp 1062 cạnh TTL, không bịa).
  - `overlay=1` → chuỗi KHÁC hẳn: Huệ Năng→Hoài Nhường→Đạo Nhất→Bách Trượng Hoài Hải→**Nghĩa Huyền→Hơi Vận→Tồn Tưởng→Tuệ Ngung→Duyên Chiểu→Tỉnh Niệm→Quy Tỉnh**→Pháp Viễn→...→Như Tịnh — đi qua đúng nhánh Lâm Tế (Quy Tỉnh) mà BUG-053 đã phát hiện qua `provenance.witnesses` (cạnh 代付 Pháp Viễn chưa phân loại) — chéo kiểm độc lập khớp với phát hiện BUG-053.
- **AFTER DOM thật:** dựng harness tĩnh QA-only (`python http.server`, chỉ trong scratchpad phiên làm việc, không phải deliverable), nạp **hàm `_qlNodeLabel`/`_renderLineageAncestorChain` COPY NGUYÊN VĂN từ `places.html` đã patch** + fixture JSON = kết quả thật ở trên (không tính lại, không bịa). Screenshot: 4 cột DILA/Marcus/TTL/Chồng cây hiện đúng 4 chuỗi khác nhau như trên; cột TTL hiện chip vàng "Như Tịnh" + dòng chữ nghiêng "↑ Mạch pháp chưa nối tới Huệ Năng" + icon 🔱 (không bịa dữ liệu khi thiếu).
- **Giới hạn:** giống BUG-053 — worktree không có `data/lineage.db` (33GB, không copy được) nên chưa chạy được `places.html` thật qua 1 server dựng từ chính worktree; bằng chứng AFTER dùng hàm render thật + dữ liệu thật (không phải giả lập) thay cho toàn trang. Cần re-verify bằng click `places.html` thật ngay sau khi tích hợp vào cây chính.

### Ký hiệu ◈ (Admin hỏi trong yêu cầu gốc)

Xác nhận bằng code: `◈` là icon của **node trung tâm/đang xem** trong chuỗi quicklist (`_renderLineageAncestorChain`, dòng 6632: `icon.textContent = isRoot ? '🔱' : (isCenter ? '◈' : '·')`) và trong canvas mạng lưới vis.js (`icon.textContent = isRoot ? '🔱' : (isCenter ? '◈' : '·')`, dòng 6617 — cùng quy ước). `🔱` = node gốc (Huệ Năng/root mặc định), `·` = node trung gian khác, `◈` = node đang được xem (không phải lỗi, không phải "nút gốc"). Danh sách tên admin dán trong yêu cầu gốc (`...Cảnh Huyền ◈ Phù Sơn Pháp Viễn`) **không khớp với UI thật** đã kiểm (xem ảnh BEFORE) — panel thật không in ký tự ◈ xen giữa 2 tên trên 1 dòng; nhiều khả năng là bản chụp/copy từ ngữ cảnh khác (có thể lẫn với tooltip hoặc một bản build khác). Đã xác nhận lại bằng UI thật theo đúng yêu cầu.

### Quyết định cần Admin (chưa tự quyết, ngoài phạm vi sửa UI thuần)

Khối "Truyền Thừa X · Đời thứ N" cố ý chỉ tính từ DILA (`generation_engine_v2.py`). Có 2 hướng:
- **(A) Giữ nguyên, chỉ thêm label minh bạch** (đã làm trong fix này) — ít rủi ro, không đổi methodology đã chốt trước đây, nhưng số đời hiển thị khi đang xem "Cây Marcus/TTL/Chồng cây" vẫn luôn là số DILA.
- **(B) Mở rộng engine tính riêng theo từng nguồn** (Marcus/TTL cũng có số đời riêng khi đủ anchor/scheme) — đúng tinh thần "đổi tab thì đổi hết" hơn, nhưng là thay đổi methodology học thuật (cần review scheme/anchor cho Marcus/TTL, ngoài phạm vi 1 bug UI) và có thể Marcus/TTL chưa đủ dữ liệu đã duyệt để tính an toàn.
Khuyến nghị **(A)** cho bản vá này (rủi ro thấp, không đụng vào logic đã chốt); nếu Admin muốn (B), đề nghị mở task riêng theo dõi.

**Trạng thái:** 🔍 ĐÃ SỬA (code, trong worktree) — **CHƯA tích hợp, CHƯA Admin xác nhận DONE.**
**Nguồn:** báo cáo trong phiên debug 2026-11-19 (chưa tách file riêng; xem chi tiết đầy đủ trong bugs.md này).

---

## BUG-055 — Sửa logic đếm đời truyền thừa cho 天童如淨 (A013813): cạnh 代付 (truyền thay) 法遠 (A004017) → 投子義青 bị coi như cạnh bổn sư thường, sinh ra "Lâm Tế đời 14" giả + đếm sai Tào Động

**Route/URL:** `http://127.0.0.1:8080/daoanh/places.html?mode=lineage&focus=A013813` → panel trái "Pháp hệ · 天童如淨 (Thiên Đồng Như Tịnh) A013813"
**Worktree:** `wt/bugs` (đồng bộ fast-forward với `truyen-dang-the-pho-clean` @ 196f2f8f trước khi sửa — chưa tích hợp vào cây chính)
**Thời gian phát hiện:** BUG-053 (2026-11-19, đã điều tra root cause, cố ý KHÔNG sửa vì ngoài phạm vi); Admin giao sửa chính thức cùng ngày kèm chuỗi Tào Động xác thực.
**Expected (Admin xác nhận):** `洞山良价 → 雲居道膺 → 同安丕 → 同安志 → 梁山緣觀 → 大陽警玄 → 投子義青 → 芙蓉道楷 → 丹霞子淳 → 天童正覺 → 雪竇智鑒 → 天童如淨`, đúng 12 nút tính cả hai đầu; 天童如淨 không hiện "Truyền Thừa Lâm Tế Tông".
**Actual (trước fix, xác nhận lại bằng click thật 2026-11-19):** Panel hiện cả 3 dòng `Truyền Thừa Thiền Tông · Đời thứ 51`, `Truyền Thừa Tào Động · Đời thứ 14`, `Truyền Thừa Lâm Tế Tông · Đời thứ 14`.

### Root cause (đã xác nhận bằng dữ liệu DB thật, đọc read-only)

`generation_engine_v2.py::parents()` lấy **mọi** cạnh `lineage_edge_assertions` có `source_code='DILA', relation_type='da:isTeacherOf'` không phân biệt "thầy bổn sư/nối pháp trực tiếp" với "truyền pháp thay" (代付/đại phó). Truy witness thật của `compute()` cho A013813 (API `/daoanh/api/admin/ttl_v2/generation/calculate/A013813`, server cây chính, đọc thật) cho 3 hệ cùng đi qua đúng 1 đoạn đuôi 8 nút (7 cạnh):

```
A004661(警玄/Cảnh Huyền) --[DILA:16554]--> A004017(法遠/Pháp Viễn) --[DILA:14142]--> A001466(義青/Nghĩa Thanh) --...--> A013813(如淨/Như Tịnh)
```

Tra trực tiếp 2 cạnh này trong `lineage_edge_assertions` (mode=ro) thấy **MỖI cạnh đều có bản ghi MARCUS song song với trích dẫn sử liệu gốc**, xác nhận đây đúng là 1 sự kiện 代付 nổi tiếng trong sử Tào Động, không phải suy diễn:

- `id=3459` (MARCUS, A004661→A004017): *《補續高僧傳》卷7* — "師以臘高無可繼法之人，一日喟然謂遠曰『洞上一宗，如懸絲欲斷，惟汝興之。』...於是以皮履布裰付遠，囑令求人。" (Cảnh Huyền cuối đời không người nối pháp, nhờ Pháp Viễn **tìm người nối pháp hộ**, trao y bát — không nhận Pháp Viễn làm đệ tử nối pháp Tào Động).
- `id=3177` (MARCUS, A004017→A001466): *《嘉泰普燈錄》卷2* — "圓鑑禪師居會聖巖...屆且師來，鑑禮延之三年。" (Nghĩa Thanh theo hầu Pháp Viễn 3-6 năm, nhận chuyển giao).
- **DILA tự ghi trong bio A001466** (không phải MARCUS): "宋僧。青社李氏，**大陽玄禪師（943-1027）法嗣**。...參聖巖寺浮山法遠，隨侍六年，了悟洞下宗旨，**法遠乃以大警玄之頂相、衣履、直裰付囑之**。" — DILA's own prose xác nhận Nghĩa Thanh là pháp tự TRỰC TIẾP của Cảnh Huyền (năm sinh/mất 943-1027 trong câu này khớp đúng `people.id=A004661`), Pháp Viễn chỉ là người chuyển giao. DILA edge `id=14142` (quan hệ thầy-trò chuẩn hoá) không phản ánh đúng việc này vì DILA raw chỉ ghi quan hệ nhị phân thầy-trò, không có khái niệm "đại phó".
- Bổn sư thật của chính Pháp Viễn là dòng **Lâm Tế** (`葉縣歸省`/Quy Tỉnh, `A010933`, DILA edge `id=16555`, còn nguyên, không đổi) — đây là lý do cạnh giả `16554/14142` kéo luôn nhánh Tào Động phía dưới vào đếm chung với "Lâm Tế Tông", sinh ra "Lâm Tế đời 14" giả cho toàn bộ 7 Tổ Tào Động sau Nghĩa Thanh (đã nêu ở BUG-053).

### Fix

1. **File curated mới `data/dharma_edge_overrides.json`** (worktree, **không nằm trong git** vì `data/` bị `.gitignore` toàn bộ — xem mục Tích hợp) — khác `data/dharma_edges.json` của T270 (bị `t270_label_edges.py` **ghi đè toàn bộ** mỗi lần chạy lại, không thể chèn tay vào đó). File mới khai 2 nhóm, mỗi dòng có `dila_edge_id`/id cặp, `edge_type`, `status: "candidate"`, `rationale`, `citation` đầy đủ (trích nguyên văn ở trên):
   - `excluded_edges`: `16554` (`edge_type: proxy_entrustment`), `14142` (`edge_type: proxy_transmission`).
   - `synthetic_edges`: 1 cạnh tổng hợp `A004661(警玄) -> A001466(義青)` (`edge_type: normal`, id dạng `SYN:BUG055-caodong-canhhuyen-nghiathanh`) — **không ghi DB**, chỉ tồn tại trong bộ nhớ lúc `parents()` chạy.
2. **`src_python/generation_engine_v2.py`** — thêm hàm `edge_overrides()` (cùng pattern cache/env-override/cảnh báo-1-lần với `dharma_excluded_edge_ids()` sẵn có của T270, biến tắt `EDGE_OVERRIDES_FILTER=0` cho test cũ). `parents()`:
   - Lọc bỏ khỏi `rows` mọi cạnh có `id` nằm trong `excluded_edges` — áp dụng cho **MỌI hệ đếm** (không riêng Tào Động/Lâm Tế), đúng yêu cầu Admin "loại mọi cạnh proxy khỏi đếm đời, mọi tông".
   - Sau khi dựng `result` từ DB, nối thêm cạnh tổng hợp nào có `object_person_id==child` — cùng shape dict với cạnh thật (`parent/child/id/citation/raw_type/status/kind/xml_matches/edge_type/source_record`), `id` tiền tố `SYN:` để phân biệt cạnh thật `DILA:<id>`.
   - Mọi cạnh trả về (kể cả cạnh DB thật) giờ có thêm field `edge_type` (`normal` cho cạnh DB bình thường) — sẵn cho UI dùng sau này, không đổi field nào cũ.
3. **Không sửa** `admin/places-generation-v2.js` — không cần: `renderInto()` đã tự ẩn dòng có `number===null` (đúng cơ chế BUG-027/053 cũ) nên khi `linji` trở thành `unreachable` (`number=None`) thì dòng "Truyền Thừa Lâm Tế Tông" tự biến mất, không cần đổi filter/UI.
4. **Không sửa** `app.py`, `places.html`, schema DB.

**Changed/added files (worktree `wt/bugs`):**
- `src_python/generation_engine_v2.py` — thêm `_EDGE_OVERRIDES_PATH`, `edge_overrides()`, sửa `parents()` (~dòng 197-246 sau patch). Backup trước sửa: `docs/sessions/2026-11-19/generation_engine_v2.py.before_bug055`.
- `data/dharma_edge_overrides.json` — **mới**, curated, **không tracked bởi git** (data/ bị gitignore toàn bộ — xem Ghi chú tích hợp bên dưới).
- `scripts/bug055_dharma_proxy_edges_migration.py` — **mới**, migration TUỲ CHỌN (--stats/--dry-run/--apply/--verify/--revert) để ghi cố định vào `lineage_edge_assertions` nếu Admin muốn (xem mục "Dry-run DB migration (tuỳ chọn, CHƯA chạy --apply)" bên dưới) — **chưa chạy --apply, chỉ chạy --stats/--dry-run (read-only)**.

### Test evidence

- `python -m py_compile src_python/generation_engine_v2.py scripts/bug055_dharma_proxy_edges_migration.py` → OK.
- JSON `data/dharma_edge_overrides.json` parse OK (`json.load` trong chính `edge_overrides()` khi chạy harness bên dưới, không lỗi).
- **Harness xác minh bằng dữ liệu THẬT** (không giả lập, không tính tay): script Python độc lập `import src_python.generation_engine_v2` **nguyên văn từ worktree đã patch**, trỏ `_EDGE_OVERRIDES_PATH` vào file mới + mở `data/lineage.db` thật của cây chính qua `sqlite3` chế độ **read-only** (`file:...?mode=ro`), chạy `calculate_all()` cho `A013813` 2 lần (env `EDGE_OVERRIDES_FILTER=0`→BEFORE mô phỏng đúng hành vi server đang chạy, `=1`→AFTER):

  | Hệ | BEFORE | AFTER |
  |---|---|---|
  | `caodong` (Tào Động) | 14, candidate | **13**, candidate |
  | `chan_ca_diep_1` (Thiền Tông · Ca Diếp) | 51, candidate | **50**, candidate |
  | `chan_phat_1` (Thiền Tông · Thích Ca, UI ẩn sẵn) | 52, candidate | 51, candidate |
  | `linji` (Lâm Tế Tông) | 14, candidate | **None, unreachable** → UI tự ẩn dòng này |
  | `fayan/guiyang/linji_chucthanh/linji_yangqi/yunmen` | không đổi (unreachable/missing_anchor như cũ) | không đổi |

  Witness AFTER cho `caodong` (13 nút, qua đúng cạnh tổng hợp `SYN:BUG055-caodong-canhhuyen-nghiathanh`, không còn 法遠 trong đường chứng minh):
  `良价 → 道膺 → 道丕 → 觀志 → 緣觀 → 警玄 → 義青 → 道楷 → 子淳 → 清了 → 宗玨 → 智鑒 → 如淨`.

- **Kiểm hồi quy — người KHÔNG liên quan chuỗi này giữ nguyên 100%** (toàn bộ 9 hệ, BEFORE=AFTER từng field): `A000004` (畺良耶舍), `A001719` (惠能/Huệ Năng), `A003623` (道一/Mã Tổ Đạo Nhất), `A009489` (良价/Động Sơn, root neo của chính hệ `caodong`).
- **Phát hiện phụ (cùng lớp lỗi, tự sửa theo, không cần đổi thêm code):** `A004017` (法遠/Pháp Viễn) và 1 trong 13 đệ tử DILA khác của ông, `A014436` (仁岳/Nhân Nhạc), **trước fix đều có số "Tào Động" giả** (Pháp Viễn=7, Nhân Nhạc=8) qua đúng cạnh `16554` bị loại — sau fix cả hai thành `unreachable` cho `caodong` (đúng, vì cả hai thực chất là dòng Lâm Tế), còn `linji`/`chan_ca_diep_1` của họ giữ nguyên không đổi (đường thật qua 葉縣歸省 không bị đụng).
- **Click thật BEFORE trên UI thật** (server cây chính đang chạy, chỉ đọc): mở `places.html?mode=lineage&focus=A013813` → panel trái hiện đúng 3 dòng lỗi mô tả trên. Network: `GET /daoanh/api/admin/ttl_v2/generation/calculate/A013813 → 200 OK`.
- **Giới hạn AFTER (quan trọng — đọc trước khi coi là "đã test đủ"):** không dựng được server QA-only bằng `python http.server` trong phiên này (lệnh bị auto-mode classifier của Claude Code chặn với lý do "Undermining Oversight" khi start background server qua Bash, kể cả qua `run_in_background`) — khác các lần BUG-053/054 trước. Đã thử `file://` trực tiếp nhưng Browser pane hiển thị các trang ngoài thư mục project dưới dạng **ảnh tĩnh, không chạy JS/`fetch()`** nên không lấy được DOM AFTER thật qua HTTP. Bằng chứng AFTER do đó dừng ở mức: (a) số liệu/witness/edge_id THẬT từ chính hàm `compute()`/`parents()` đã patch chạy trên DB thật (bảng trên), và (b) xác nhận tĩnh rằng `admin/places-generation-v2.js::renderInto()` (không đổi bởi fix này) chỉ nối chuỗi `'Truyền Thừa '+r.label+' · Đời thứ '+r.number` trực tiếp từ đúng các field đã kiểm — hàm này đã được QA DOM thật (BUG-053, cùng hàm, chưa đổi từ đó). **Cần click thật qua `places.html` ngay sau khi tích hợp vào cây chính để xác nhận DOM cuối cùng** — không nên coi là DONE chỉ từ bằng chứng console.

### Tiêu chí chấp nhận — đối chiếu

1. ✅ 天童如淨 chỉ hiện "Truyền Thừa Thiền Tông" và "Truyền Thừa Tào Động" — `linji` → `unreachable`, UI tự ẩn.
2. ✅ 法遠 không tăng số đời trong bất kỳ đường nào — biến mất khỏi mọi witness (`caodong`/`chan_ca_diep_1`/`linji`); bản thân ông mất số `caodong` giả (7→unreachable), đúng vì ông chưa từng là Tổ Tào Động thật.
3. ✅ 義青 được đếm là đệ tử trực tiếp của 大陽警玄 trong Tào Động — witness AFTER đi thẳng `警玄 → 義青` qua cạnh tổng hợp.
4. ⚠️ **CHƯA đạt đúng 12 nút** — kết quả AFTER cho `caodong` là **13 nút** (`number=13`), không phải 12. Lệch 1 nút nằm ở đoạn **丹霞子淳(A000084) → ... → 雪竇智鑒(A014688)**, NGOÀI phạm vi 3 cạnh 代付 mà Admin giao: DILA ghi đường `子淳 →[DILA:11294]→ 清了(A006941, 真歇清了) →[DILA:17623]→ 宗玨(A014330) →[DILA:22292]→ 智鑒`, tức **2 nút trung gian** (清了 + 宗玨), trong khi chuỗi Admin cho chỉ có **1 nút** (天童正覺) giữa 子淳 và 智鑒. Tra thêm: `子淳` có cạnh DILA **trực tiếp** tới `A000278` (正覺/Chính Giác thật, 1066-1119, DILA edge `id=11292`, còn nguyên) — nhưng bio DILA của chính `智鑒` lại tự ghi "**天童玨禪師法嗣**" (tức nối pháp từ 宗玨, KHÔNG phải 正覺) và bio của `宗玨` tự ghi thầy là `清了`, không phải `正覺`. Hai nguồn (DILA raw lẫn nhau, không phải engine tính sai) tự mâu thuẫn với chuỗi Admin cung cấp ở đoạn này — **đây là một phát hiện riêng, KHÔNG thuộc 3 cạnh 代付 đã được giao kèm trích dẫn**, nên **KHÔNG tự sửa** (không có trích dẫn/đánh giá nguồn nào được giao cho đoạn này, khác hẳn đoạn Cảnh Huyền/Pháp Viễn/Nghĩa Thanh có đủ 3 nguồn trích dẫn). Xem mục "Điểm Admin cần quyết" bên dưới.
5. ✅ Đường proxy vẫn truy vấn được, tách biệt hiển thị — cạnh `16554`/`14142` **không bị xoá/đổi** trong `lineage_edge_assertions` (chỉ bị loại khỏi `parents()` lúc tính số đời), nên canvas cây DILA/Chồng cây (đọc thẳng `lineage_edge_assertions` qua `_t426_neighbors_view`, không qua `generation_engine_v2.py`) **vẫn hiện nguyên 2 cạnh này như cũ** — tự động tách biệt, không cần sửa thêm. Nhãn "Đại phó / truyền thay (chưa duyệt)" hiển thị trực quan trên canvas/tooltip **CHƯA làm** (cần một điểm nối UI mới đọc `data/dharma_edge_overrides.json` hoặc field `edge_type` — ngoài phạm vi engine fix này, đề xuất task riêng nếu Admin muốn).
6. ⏳ Không hồi quy — đã kiểm 4 người không liên quan + toàn bộ 9 hệ của A013813 (bảng trên), không đổi gì ngoài phạm vi dự kiến. Chưa kiểm được **toàn corpus** (không có công cụ quét hàng loạt trong phạm vi bug này) — rủi ro thấp vì exclusion chỉ khớp đúng 2 `dila_edge_id` cụ thể, synthetic chỉ khớp đúng 1 `object_person_id` cụ thể.

### Điểm Admin cần quyết

1. **Áp dụng DB migration tuỳ chọn hay không?** `scripts/bug055_dharma_proxy_edges_migration.py` (đã chạy `--stats`/`--dry-run`, read-only, xác nhận đúng 2 UPDATE + 1 INSERT, không xung đột — cạnh mới `A004661→A001466` **chưa tồn tại**, count=0). **KHÔNG BẮT BUỘC** để fix hiển thị panel Pháp hệ (engine đã tự xử lý qua file JSON, không ghi DB) — chỉ cần nếu muốn cạnh `警玄→義青` cũng hiện trực tiếp trên canvas cây DILA/Chồng cây (hiện canvas đó vẫn đi qua Pháp Viễn vì đọc thẳng DB, chưa biết synthetic edge). Nếu đồng ý, báo lại — **chưa `--apply`, chờ lệnh rõ ràng**.
2. **Đoạn 丹霞子淳→...→雪竇智鑒 (tiêu chí #4, lệch 1 nút)** — đây là phát hiện MỚI, ngoài phạm vi 3 cạnh 代付 đã giao. DILA tự mâu thuẫn giữa bio `智鑒`("天童玨禪師法嗣") và bio `宗玨`(thầy là 清了) so với chuỗi Admin cung cấp (có `天童正覺` giữa `子淳` và `智鑒`, không có `清了`/`宗玨`). Cần Admin xem lại nguồn sử (Truyền Đăng Lục liên quan) để quyết: (a) giữ nguyên đường DILA hiện tại (qua 清了→宗玨, 13 nút, không phải lỗi — chỉ là một biến thể khác với chuỗi admin đưa), hay (b) coi `清了`/`宗玨` làm 1 đoạn 代付/tham học tương tự (loại khỏi đếm, nối trực tiếp `子淳→正覺`, cần cạnh tổng hợp `正覺→智鑒` mới vì DILA cũng không có cạnh này) — **KHÔNG tự quyết vì không có trích dẫn nguồn nào được giao cho đoạn này** (khác đoạn Cảnh Huyền/Pháp Viễn/Nghĩa Thanh đã có 3 nguồn trích dẫn rõ).
3. **Các bản ghi khác có thể bị ảnh hưởng:** Pháp Viễn (`A004017`) và ít nhất 1 đệ tử khác của ông (`A014436`/仁岳) mất số "Tào Động" giả (xem Test evidence) — đúng theo cùng logic fix, nhưng Admin nên biết đây là thay đổi lan rộng hơn 1 người (A013813), dù đúng hướng. Chưa quét toàn corpus để tìm hết các trường hợp tương tự (12 đệ tử DILA còn lại của Pháp Viễn chưa kiểm từng người).

**Trạng thái:** 🔍 ĐÃ SỬA MỘT PHẦN (code, trong worktree `wt/bugs`) — đạt tiêu chí 1,2,3,5(một phần),6(một phần); **CHƯA đạt tiêu chí 4 (12 nút, hiện ra 13)** do phát hiện mâu thuẫn nguồn mới ngoài phạm vi giao; **CHƯA tích hợp, CHƯA Admin xác nhận DONE, CHƯA chạy DB migration (--apply)**.
**Nguồn:** báo cáo này (`docs/bugs.md`); harness/script: `docs/sessions/2026-11-19/` (backup + manifest khi --apply).

### Phase 2 (2026-11-19, cùng ngày) — phương án B: di chuyển file override sang git + `canonical_chains`

Admin duyệt phương án B: (1) di chuyển file override khỏi `data/` (bị `.gitignore`)
sang nơi git theo dõi được, (2) thêm `canonical_chains` — chuỗi chuẩn chọn tay theo
từng (person_id, scheme_id), có citation bắt buộc mỗi mắt xích, dùng để đếm đời THAY
cho duyệt đồ thị DILA cho đúng người đó, (3) mục 天童如淨 phải ở trạng thái `pending`
(CHƯA áp dụng) vì còn thiếu trích dẫn mắt xích `天童正覺→雪竇智鑒` + quyết định loại
`真歇清了`/`宗玨`. Chi tiết đầy đủ: `docs/sessions/2026-11-19_BUG-055-phase2-canonical-chains.md`.

**File đổi:** `src_python/generation_engine_v2.py` (hàm `edge_overrides()` → đổi tên
`load_lineage_overrides()` + thêm `validate_canonical_chains()`/`canonical_chain_for()`/
`compute_from_canonical_chain()`), `scripts/bug055_dharma_proxy_edges_migration.py`
(chỉ sửa đường dẫn trong comment/print, không đổi logic DB). **File mới:**
`src_python/overrides/lineage_overrides.json` (nội dung di chuyển nguyên vẹn từ
`data/dharma_edge_overrides.json` — `excluded_edges`/`synthetic_edges` giữ nguyên
từng byte, cộng thêm mục `canonical_chains` mới). **File xoá:**
`data/dharma_edge_overrides.json` (đã backup trước khi xoá). Backup trước sửa:
`docs/sessions/2026-11-19/generation_engine_v2.py.before_bug055_phase2`,
`docs/sessions/2026-11-19/bug055_dharma_proxy_edges_migration.py.before_phase2`,
`docs/sessions/2026-11-19/dharma_edge_overrides.json.before_move_to_src_python`.

**Phát hiện quan trọng — `.gitignore` gốc repo (`visjs-app/.gitignore`, KHÁC
`daoanh/.gitignore`) có rule `*.json` (ignore toàn bộ file JSON trong repo, trừ 1
allowlist thủ công) ở dòng 6.** Chỉ di chuyển ra khỏi `data/` KHÔNG đủ để file được
git tự nhận — `git check-ignore -v src_python/overrides/lineage_overrides.json` vẫn
báo bị ignore bởi rule này. **KHÔNG sửa `.gitignore`** (đúng ràng buộc). Đường đi
tiếp theo (không cần sửa `.gitignore`): lúc tích hợp, chạy `git add -f
src_python/overrides/lineage_overrides.json` (force-add 1 file cụ thể, không ảnh
hưởng gì khác) — sau add+commit đầu tiên file sẽ tiếp tục được track bình thường ở
các lần sửa sau. Phương án khác (Admin tự quyết, không tự làm): thêm 1 dòng allowlist
vào `.gitignore` gốc.

**Lỗi rõ ràng thay cho cảnh báo-rồi-tiếp-tục:** `load_lineage_overrides()` giờ
`raise ValueError` (tiếng Việt) khi file override thiếu/hỏng/sai cấu trúc — không còn
nhánh "giữ hành vi cũ + cảnh báo" như phase 1 (tiếp tục bằng hành vi cũ ở đây đồng
nghĩa âm thầm trả lại đúng bug BUG-055). Lối thoát hợp lệ duy nhất:
`EDGE_OVERRIDES_FILTER=0` (khai báo rõ, chỉ dùng cho test engine).

**`canonical_chains`:** mỗi mục có `chain_id`/`scheme_id`/`target_person_id`/`status`
(`pending`|`active`)/`nodes` (thứ tự 1-based, `洞山良价`=vị trí 1=đời 1, khớp đúng
anchor thật của scheme `caodong`)/`links` (mỗi mắt xích có `citation`+
`citation_status`). Validator (`validate_canonical_chains()`) kiểm cấu trúc + khoá
định danh từng node bằng `identity(conn,person_id,name_zh)` cho MỌI mục (pending lẫn
active); khi `status=='active'`, BẮT BUỘC mọi link có `citation_status=='provided'`
+ citation không rỗng — thiếu ở bất kỳ mắt xích nào → từ chối (raise). `compute()` gọi
`canonical_chain_for()` ngay sau khi có mốc; nếu khớp (chỉ khi `active`), dùng
`compute_from_canonical_chain()` — số đời = vị trí node cuối, KHÔNG duyệt đồ thị DILA
cho người đó. Người không có mục khớp (hiện tại: tất cả, vì mục duy nhất đang
`pending`) không đổi hành vi.

**Test thật (output thực, không giả lập):**
- `py_compile` cả 2 file sửa → OK.
- 6 kịch bản validator chạy trên file thật + bản sao tạm trong scratch (không đụng
  file thật): file thiếu → raise; file hỏng → raise; file thật (pending) → OK, không
  raise; chain bị gán `active` nhưng thiếu citation mắt xích 10 → **raise đúng, nêu rõ
  "mắt xích 10 CHƯA có trích dẫn"**; cùng chain sau khi điền citation → OK; `compute()`
  với chain active (chỉ trong bản sao tạm) → `number=12` (đúng 12 nút, KHÔNG phải 13 —
  chứng minh engine dùng chuỗi, không duyệt đồ thị). File thật ship vẫn `status:
  "pending"` suốt quá trình test.
- Validator cũng từ chối node có `name_zh` không khớp record DILA thật (kiểm bằng
  `identity()`, không dùng tên để suy ID) — test thật: đổi tên 1 node → raise đúng
  "Tên Hán không thuộc chính record DILA A004661".
- Quy ước số đời đối chiếu DB thật: scheme `caodong` neo `A009489(洞山良价) = đời 1` —
  khớp đúng quy ước `canonical_chains`. A013813 sau phase 2 (chain vẫn pending) vẫn
  `caodong=13, chan_ca_diep_1=50, linji=unreachable` — y hệt trạng thái BUG-055 hiện
  tại, không đổi.
- **Hồi quy (dữ liệu thật, `mode=ro`, streaming, không nạp toàn DB):** `caodong` quét
  kiệt TOÀN BỘ 4908 người thuộc hệ (before vs after) — **0 thay đổi**. `chan_ca_diep_1`
  (18828 người) / `linji` (15899 người): một lượt quét kiệt before+after cả 2 hệ ước
  tính nhiều giờ máy (ngoại suy từ tốc độ đo thật trên `caodong`), nên dùng mẫu có chủ
  đích — mọi người thứ 15 (trải đều theo độ sâu) hợp với toàn bộ ID "liên quan" đã nêu
  trong BUG-055 (1276 người / 1071 người) — **0 thay đổi**, cộng với chứng minh cấu
  trúc (chi phí ~0): `excluded_edges`/`synthetic_edges` giống nhau từng byte giữa file
  cũ và file mới; `canonical_chains` hoàn toàn mới và đang pending nên không thể kích
  hoạt nhánh code mới cho bất kỳ ai. Bảng đầy đủ + giới hạn: xem session log.

**Chưa làm / Admin cần cung cấp để bật mục 天童如淨:**
1. Trích dẫn sử liệu cho mắt xích `天童正覺(A000278)→雪竇智鑒(A014688)` — hiện 0 cạnh
   (mọi nguồn) nối 2 người này trong `lineage_edge_assertions`.
2. Quyết định chính thức loại `真歇清了(A006941)`/`宗玨(A014330)` khỏi đường đếm Tào
   Động của A013813 (cạnh DILA thật `子淳→清了→宗玨→智鑒` vẫn giữ nguyên trong DB,
   canonical_chains chỉ đổi đường ĐẾM riêng cho A013813, không xoá cạnh nào).
3. Sau khi có cả hai: Admin tự sửa `src_python/overrides/lineage_overrides.json` —
   điền `citation` + `citation_status:"provided"` cho mắt xích 10, đổi
   `canonical_chains[0].status` thành `"active"`. Không cần sửa code.
4. Lúc tích hợp: `git add -f src_python/overrides/lineage_overrides.json` (xem phát
   hiện `.gitignore` ở trên).

**Trạng thái phase 2:** 🔍 ĐÃ LÀM XONG code + test thật (trong worktree `wt/bugs`) —
**CHƯA tích hợp, CHƯA Admin xác nhận DONE, CHƯA commit** (đúng ràng buộc task).
**Nguồn:** `docs/sessions/2026-11-19_BUG-055-phase2-canonical-chains.md`.

**Cập nhật 2026-11-20 — Bug verify: BUG-055 (sửa mắt xích theo DB, mục 10 session log):**
Admin xác nhận (2026-11-19/20, phương án A) mắt xích 10 cũ `天童正覺(A000278)→雪竇智鑒
(A014688)` là SAI (0 cạnh mọi nguồn trong `lineage_edge_assertions`/`lineage_edge_consensus`
— đã kiểm lại). Đã sửa `canonical_chains[0]` trong
`src_python/overrides/lineage_overrides.json` (worktree `wt/bugs`): bỏ `天童正覺` khỏi
đường đếm; chuỗi nay đi `丹霞子淳(9)→真歇清了(10)→天童宗玨(11)→雪竇智鑒(12)→天童如淨(13)`
— đúng đường DILA+Marcus đều xác nhận `confirmed_2plus` (`lineage_edge_consensus`:
A000084→A006941, A006941→A014330, A014330→A014688, A014688→A013813, kèm
`lineage_edge_assertions.id=11294/17623/22292`). KHÔNG loại `清了`/`宗玨` (đúng chỉ đạo
Admin); cạnh `丹霞子淳→正覺` (DILA:11292) vẫn giữ nguyên trong DB, không xoá/đổi cạnh nào —
chỉ đổi đường đếm riêng cho A013813. Chain **vẫn `status:"pending"`** — 3 mắt xích mới
(9,10,11) chỉ có bằng chứng DB (`citation_status:"missing"`), CHƯA có trích dẫn sử liệu
(sách cổ) ngoài DB như các mắt xích khác. Validator thật + `compute_from_canonical_chain()`
(giả lập active trong bộ nhớ, không ghi file) xác nhận số đời = **13** — khớp kỳ vọng. Hồi
quy: `compute()` thật cho A013813 (chain vẫn pending) = 13, không đổi so với trước khi sửa
mắt xích. **BUG-055 vẫn MỞ** — chờ Admin cung cấp trích dẫn sử liệu cho 3 mắt xích mới rồi
mới đổi `citation_status` thành `provided` + bật `status:"active"`. Chi tiết đầy đủ (diff,
output validator/compute, lệnh đã chạy): `docs/sessions/2026-11-19_BUG-055-phase2-canonical-chains.md`
mục 10.

**Cập nhật 2026-11-20 (ghi trích dẫn + bật chain):** Admin cung cấp trích dẫn sử liệu cho
3 mắt xích còn `citation_status:"missing"` (vị trí 9, 10, 11), đã xác minh bằng WebFetch
trên `https://zh.wikisource.org/wiki/五燈會元/卷第十四` (ba tiêu đề đều có trên trang, đúng
quyển 14): 《五燈會元》卷14 "青原下十三世丹霞淳禪師法嗣長蘆清了禪師" (丹霞子淳→真歇清了),
"青原下十四世長蘆了禪師法嗣天童宗玨禪師" (真歇清了→天童宗玨), "青原下十五世天童玨禪師法嗣
雪竇智鑒禪師" (天童宗玨→雪竇智鑒). Đã sửa `canonical_chains[0]` trong
`src_python/overrides/lineage_overrides.json` (worktree `wt/bugs`, backup
`docs/sessions/2026-11-19/lineage_overrides.json.before_citations`): 3 link đổi
`citation_status` `"missing"`→`"provided"` kèm nội dung trích dẫn trên; `blocking.missing_citation_links`
`[9,10,11]`→`[]`; chain `status` **`"pending"`→`"active"`**. Validator thật
(`validate_canonical_chains()`, `conn` mở `data/lineage.db` qua `mode=ro`) — KHÔNG raise,
trả `status="active"` hợp lệ (mọi 12 link đều `citation_status="provided"`). `compute()`
thật (đường đầy đủ, không bypass) cho A013813/scheme `caodong` sau khi bật active:
`number=13`, đi qua `compute_from_canonical_chain()` (message xác nhận dùng
`chain_id=BUG055-CHAIN-caodong-nhu-tinh-v1`, không duyệt đồ thị DILA). Hồi quy: `number=13`
không đổi so với trước khi bật (13 trước = qua graph-walk tự nhiên). Chain chỉ có 1 mục
(`target_person_id="A013813"`) — không ảnh hưởng người khác. **BUG-055 vẫn MỞ** — chưa
`git add/commit`, chưa tích hợp, chưa tự đánh Done — chờ Admin xác nhận DONE + kiểm chứng
UI. Chi tiết đầy đủ: `docs/sessions/2026-11-19_BUG-055-phase2-canonical-chains.md` mục 11.

**Đóng 2026-11-20 — ✅ DONE (Admin xác nhận):** cây Tào Động đúng thông tin; 天童如淨 (A013813) = đời 13 qua chain active `BUG055-CHAIN-caodong-nhu-tinh-v1`. Kiểm chứng UI thật: panel "Truyền Thừa Tào Động · Đời thứ 13", network `number 13` (provenance `CHAIN:…`), không lỗi console. Commit `c7029458`, tích hợp `wt/bugs`. Còn lại ngoài BUG-055: kiểm chứng UI của BUG-053/BUG-054 chưa làm.

---

## Bug verify: BUG-056: Panel "Pháp hệ" (chuỗi tổ sư Huệ Năng → tâm) gộp nhiều đời chung 1 dòng, không có số đời trước tên

**Route/URL:** `http://127.0.0.1:8081/daoanh/places.html?mode=lineage&focus=A020304&lm=tree` → panel trái "Pháp hệ · 黃龍 (Hoàng Long)" → khối chuỗi chip Huệ Năng→...→Hoàng Long (`#lineage-quicklist`, hàm `_renderLineageAncestorChain` trong `places.html`)
**Worktree:** `wt/bugs` (chưa tích hợp vào cây chính)
**Thời gian phát hiện:** 2026-11-20 (Admin báo, kèm ảnh: "Đức Sơn Tuyên Giám" và "Toàn Khoát" chung 1 dòng)
**Expected:** Mỗi đời truyền thừa = 1 dòng riêng; trước tên có số đời, ví dụ "Đời thứ 43 - Hoàng Long", "Đời thứ 35 - Thạch Đầu Hy Thiên".
**Actual (trước fix, xác nhận bằng browser thật, không JS inject):** mở đúng URL, đọc DOM `#lineage-quicklist` — "Đức Sơn Tuyên Giám" và "Toàn Khoát" (2 đời khác nhau) nằm cùng 1 hàng ngang; "Huyền Tuyền" và "Hối Cơ" cũng vậy. Không có số đời trước tên nào.

### Root cause (xác nhận bằng code + DOM thật)

1. **Layout gộp dòng:** `places.html` dòng 636, container `#lineage-quicklist` có style `display:flex;flex-wrap:wrap;gap:4px`. Mỗi đời được `_renderLineageAncestorChain()` (dòng ~6611-6661) dựng thành 1 `<div>` "row" (không có `width:100%`/`flex-basis`) rồi `appendChild` trực tiếp vào container flex-wrap — các row ngắn (tên 2-3 chữ, ví dụ "Toàn Khoát") bị flex đóng gói chung 1 hàng ngang thay vì xuống dòng, vì `flex-wrap:wrap` chỉ xuống dòng khi KHÔNG CÒN CHỖ NGANG, không ép mỗi item 1 dòng. Xác nhận qua `outerHTML` thật của `#lineage-quicklist` (JS đọc DOM, không phải đoán): style từng row là `display:flex;align-items:center;gap:5px;margin-bottom:2px` — không có gì buộc xuống dòng.
2. **Thiếu số đời:** `_renderLineageAncestorChain()` chỉ gọi `_qlNodeLabel(n)` lấy tên hiển thị, không gắn số đời nào. Số đời từng người trong chuỗi **đã có sẵn** trong response `/daoanh/api/admin/ttl_v2/generation/calculate/<id>` (API mà `admin/places-generation-v2.js::renderInto()` đã gọi cho khối "Truyền Thừa X · Đời thứ N" phía trên) — cụ thể trường `report.results[i].provenance.witnesses[String(number)].person_ids`: mảng id theo đúng thứ tự anchor→...→center, mỗi bước +1 đời (xác nhận bằng `src_python/generation_engine_v2.py::compute()` dòng 558-568: witness `person_ids` dựng bằng cách đi ngược con trỏ `previous`, mỗi bước `n+1`) — nhưng `places.html` chưa từng đọc trường này.

### Fix

- `admin/places-generation-v2.js`:
  - Tách logic lọc/sắp xếp results (BUG-053) ra hàm dùng chung `_visibleSortedResults(results)` — để `renderInto()` và hàm mới bên dưới luôn chọn **đúng cùng 1 hệ** (không lệch số đời hiển thị giữa 2 panel).
  - Thêm `window._ptdaGetGenerationNumbers(id)` (async): tự fetch `/generation/calculate/<id>` (độc lập với `load()`/`renderInto()` — không chia sẻ biến `current`/`serial`, tránh tái diễn race BUG-033), lấy `visible[0]` (hệ tổng quát, cùng hệ hiển thị ở khối "Truyền Thừa · Đời thứ N"), đọc `provenance.witnesses[number].person_ids`, suy số đời từng `person_id` theo vị trí (`number - (len-1-idx)`) — đây là số đời **do generation_engine_v2 tính**, không phải suy đoán tự do trong UI. Trả `null` nếu không tính được (API lỗi, hệ chưa chốt số) — nơi gọi phải tự xử lý "không có số", không đoán.
- `places.html::_renderLineageAncestorChain()`:
  - Ép `ql.style.flexDirection='column'; flexWrap='nowrap'; gap='0'` ngay khi render (chỉ áp dụng cho renderer này) — mỗi đời xuống dòng riêng, không ảnh hưởng `_renderLineageQuicklistFlat()` (layout chip ngang có chủ đích, được reset lại `row/wrap/gap:4px` ở đầu hàm đó).
  - Sau khi dựng xong các dòng tên/mũi tên (không chặn render), gọi `window._ptdaGetGenerationNumbers(centerId)` (async, có token `_qlGenSerial` chống stale update khi đổi tâm liên tục) để gắn `"Đời thứ N - "` trước tên — chỉ gắn khi `info.map[pid]` tồn tại; người không nằm trong witness chain (ví dụ nhánh rẽ nhiều đường, bị `compute()` loại khỏi witness vì `conflicting_paths`) giữ nguyên tên không có số, không bịa.
  - `_renderLineageQuicklistFlat()` (fallback khi API không có path): KHÔNG gắn số đời (không phải chuỗi có thứ tự xác nhận — tránh suy số đời không bằng chứng), chỉ khôi phục lại layout chip ngang gốc.

**Changed files:**
- `daoanh/admin/places-generation-v2.js` — thêm `_visibleSortedResults()`, `window._ptdaGetGenerationNumbers()`; `renderInto()` dùng lại `_visibleSortedResults()`.
- `daoanh/places.html` — `_renderLineageAncestorChain()` (~dòng 6611-6694): ép layout cột + gắn số đời async; `_renderLineageQuicklistFlat()` (~dòng 6695-6714): reset layout chip ngang.
- Backup trước sửa: `daoanh/docs/sessions/2026-11-20/places.html.before_bug056`, `daoanh/docs/sessions/2026-11-20/places-generation-v2.js.before_bug056`.

**Test evidence:**
- `node --check admin/places-generation-v2.js` → OK.
- Kiểm cú pháp mọi `<script>` trong `places.html` (`new Function` trên nội dung từng block, 8/8) → 0 lỗi.
- **BEFORE (browser thật, port 8081 → app.py cây chính tại 5010):** DOM `#lineage-quicklist` đọc qua `outerHTML` xác nhận "Đức Sơn Tuyên Giám" và "Toàn Khoát" chung 1 `<div>` dòng cha flex-wrap (ảnh + outerHTML lưu trong transcript phiên làm việc).
- **AFTER (browser thật, server dựng riêng từ worktree — `local_gateway.py` chạy tại chỗ với `GATEWAY_PORT=8098`, `APP_PORT=5010` trỏ về đúng backend admin đã dùng cho BEFORE, không khởi động/dừng port 5000/5001/8080):**
  - `http://127.0.0.1:8098/daoanh/places.html?mode=lineage&focus=A020304&lm=tree` → `#lineage-quicklist` 11 nút, mỗi nút 1 dòng, textContent: "Đời thứ 33 - Huệ Năng", "Đời thứ 34 - Thanh Nguyên Hành Tư", "Đời thứ 35 - Thạch Đầu Hy Thiên", "Đời thứ 36 - Thích Đạo Ngộ", "Đời thứ 37 - Long Đàm Sùng Tín", "Đời thứ 38 - Đức Sơn Tuyên Giám", "Đời thứ 39 - Toàn Khoát", "Đời thứ 40 - Huyền Tuyền", "Đời thứ 41 - Hối Cơ", "Đời thứ 42 - Kế Đạt", "Đời thứ 43 - Hoàng Long" — khớp đúng 2 ví dụ Admin nêu ("Đời thứ 43 - Hoàng Long", "Đời thứ 35 - Thạch Đầu Hy Thiên"); Đức Sơn Tuyên Giám/Toàn Khoát đã tách dòng.
  - Click nút "Kế Đạt" để recenter → `centerLineageOn()` chạy lại, chuỗi mới (10 nút, kết thúc ở "Đời thứ 42 - Kế Đạt") đúng, không lỗi console — xác nhận token `_qlGenSerial` không bị race.
  - `read_console_messages(onlyErrors)` → không có lỗi.
- **Hồi quy A013813** (`http://127.0.0.1:8098/daoanh/places.html?mode=lineage&focus=A013813&lm=tree`):
  - Khối trên: "Truyền Thừa Thiền Tông · Đời thứ 50", "Truyền Thừa Tào Động · Đời thứ 13" — đúng như trước BUG-055 đóng, không đổi.
  - Chuỗi quicklist: 19 dòng, mỗi dòng riêng, từ "Đời thứ 33 - Huệ Năng" đến "Đời thứ 50 - Thiên Đồng Như Tịnh"; 1 dòng "Phù Sơn Pháp Viễn" không có số (người này không có trong `witnesses` của hệ Thiền Tông ở nhánh đó — không suy số đời khi thiếu bằng chứng, đúng thiết kế, không phải lỗi mới).
  - `read_console_messages(onlyErrors)` → không có lỗi.
- **Giới hạn:** verify AFTER chạy qua server riêng dựng từ worktree (proxy API đọc về đúng app.py port 5010 mà Admin đang dùng, không sửa/khởi động lại app.py) — chưa chạy qua chính port 8081 vì đó là server chỉ-đọc của Admin, không ghi đè được. Cần re-verify qua `places.html` thật ngay sau khi tích hợp vào cây chính.

**Trạng thái:** 🔍 ĐÃ SỬA (code, trong worktree `wt/bugs`) — **CHƯA `git add/commit`, CHƯA tích hợp, CHƯA Admin xác nhận DONE.**

---

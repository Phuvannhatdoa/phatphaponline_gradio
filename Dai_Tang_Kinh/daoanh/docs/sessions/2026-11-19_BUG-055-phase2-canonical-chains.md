# BUG-055 phase 2 (2026-11-19) — override file di chuyển sang git + canonical_chains

**Worktree:** `wt/bugs` — xây tiếp lên phase 1 (chưa commit, chưa tích hợp).
**Nhiệm vụ:** phương án B cho BUG-055 — di chuyển file override sang vị trí được git
theo dõi, thêm cơ chế `canonical_chains` ("chuỗi chuẩn theo từng người") để Admin có
thể chốt số đời của 天童如淨 (A013813) bằng một chuỗi tường minh có trích dẫn, thay cho
việc duyệt đồ thị DILA. Mục 天童如淨 phải ở trạng thái **pending — CHƯA áp dụng** vì còn
thiếu trích dẫn cho mắt xích 天童正覺→雪竇智鑒 và quyết định của Admin về việc loại
真歇清了(A006941)/宗玨(A014330).

## 1. Files changed + backup

| File | Loại | Backup |
|---|---|---|
| `src_python/generation_engine_v2.py` | sửa | `docs/sessions/2026-11-19/generation_engine_v2.py.before_bug055_phase2` |
| `scripts/bug055_dharma_proxy_edges_migration.py` | sửa (chỉ đường dẫn comment/print) | `docs/sessions/2026-11-19/bug055_dharma_proxy_edges_migration.py.before_phase2` |
| `src_python/overrides/lineage_overrides.json` | **mới** (di chuyển nội dung từ `data/dharma_edge_overrides.json`) | nội dung gốc: `docs/sessions/2026-11-19/dharma_edge_overrides.json.before_move_to_src_python` |
| `data/dharma_edge_overrides.json` | **xoá** (đã di chuyển, nội dung giữ ở backup trên) | — |
| `docs/bugs.md` | sửa (thêm phụ lục phase 2 vào mục BUG-055) | theo dõi bởi git, không cần backup riêng |
| `docs/tasktodo.md` | sửa (cập nhật dòng BUG-055) | theo dõi bởi git |

Không sửa `app.py`, `places.html`, `admin/places-generation-v2.js`, không ghi DB,
không `--apply` migration, không `git add/commit`.

## 2. PHÁT HIỆN QUAN TRỌNG — `src_python/` vẫn KHÔNG tự động git-track file `.json`

Yêu cầu gốc: "Di chuyển file override... sang thư mục được git theo dõi... KHÔNG sửa
`.gitignore`." Đã làm đúng bước di chuyển, nhưng kiểm bằng `git check-ignore -v` phát
hiện: **gốc repo thật** (`git rev-parse --show-toplevel` = `visjs-app`, theo đúng
AGENTS.md §13, KHÔNG phải `daoanh/`) có `.gitignore` CỦA RIÊNG NÓ (khác
`daoanh/.gitignore` — file đó chỉ có rule `data/`), và dòng 6 của `.gitignore` gốc là:

```
*.json
!Dai_Tang_Kinh/daoanh/package.json
!Dai_Tang_Kinh/.mcp.json
!Dai_Tang_Kinh/.claude/settings.json
!AGENTS.md
!data/processed/monk_names.json
!data/master_db.json
!data/indexed/master_index.json
!data/indexed/fuzzy_matches.json
```

Đây là rule **ignore TOÀN BỘ file `.json` trong cả repo**, có allowlist thủ công từng
file. `src_python/overrides/lineage_overrides.json` **không có trong allowlist**, nên
dù đã rời khỏi `data/` (rule riêng của `daoanh/.gitignore`), nó **vẫn bị ignore** bởi
rule `*.json` ở gốc:

```
$ git check-ignore -v src_python/overrides/lineage_overrides.json
.gitignore:6:*.json    src_python/overrides/lineage_overrides.json
```

**Đã KHÔNG sửa file `.gitignore` nào** (đúng ràng buộc #1 của Admin). Thay vào đó, đây
là phát hiện cần báo lại: để file này thực sự được git track khi tích hợp, cần MỘT
trong hai cách sau — **cả hai đều không cần sửa `.gitignore`**:

- **(a) khuyến nghị:** lúc tích hợp (qua `scripts/wt_integrate.py` hoặc thủ công),
  chạy `git add -f src_python/overrides/lineage_overrides.json` (force-add một file cụ
  thể — không đụng `.gitignore`, không ảnh hưởng file khác). Sau lần add+commit đầu
  tiên, git tiếp tục track file này ở các lần sửa/commit sau mà không cần `-f` nữa
  (rule ignore chỉ chặn file **chưa được track**).
- **(b) nếu Admin muốn `git add .`/`git add -A` thường cũng tự nhận ra file này):**
  thêm 1 dòng allowlist `!Dai_Tang_Kinh/daoanh/src_python/overrides/lineage_overrides.json`
  vào `.gitignore` gốc — **đây LÀ sửa `.gitignore`, nên KHÔNG tự làm**, chỉ đề xuất,
  chờ Admin quyết.

Hiện tại file vẫn nằm đúng vị trí mới trên đĩa (worktree), nội dung đúng, engine đọc
đúng — chỉ riêng bước "thành file được git theo dõi" cần (a) hoặc (b) ở bước tích hợp,
chưa làm trong phạm vi task này (đúng ràng buộc "không commit, không tích hợp").

## 3. Lỗi rõ ràng khi file override thiếu/hỏng (thay cho cảnh báo-rồi-tiếp-tục)

`load_lineage_overrides()` (đổi tên từ `edge_overrides()` phase 1) giờ **raise
`ValueError`** tiếng Việt khi:
- file không tồn tại ở `_EDGE_OVERRIDES_PATH`, hoặc
- file đọc lỗi/JSON hỏng, hoặc
- `canonical_chains` có mục sai cấu trúc (xem `validate_canonical_chains()`).

Không còn nhánh "cảnh báo rồi tiếp tục bằng hành vi cũ" như phase 1 — vì tiếp tục ở
đây nghĩa là âm thầm KHÔNG loại 2 cạnh đại phó + KHÔNG thêm cạnh tổng hợp, tức âm thầm
trả lại đúng cái bug BUG-055 đang sửa. Lối thoát hợp lệ duy nhất là biến môi trường
`EDGE_OVERRIDES_FILTER=0` (khai báo rõ ràng, chỉ dùng khi test engine muốn hành vi
gốc).

Khi file hợp lệ: luồng tính số đời chạy như phase 1 (không đổi hành vi cho người
không liên quan) — xác nhận bằng harness hồi quy ở mục 6.

## 4. `canonical_chains` — thiết kế + validator

Mỗi mục trong `canonical_chains` (list) có:
- `chain_id`, `scheme_id`, `target_person_id`, `target_name_zh`, `status`
  (`pending`|`active`).
- `nodes`: danh sách `{position, person_id, name_zh}`, đánh số 1-based liên tục, node
  cuối PHẢI là `target_person_id`.
- `links`: đúng `len(nodes)-1` mục, mỗi mục `{from_position, to_position,
  from_person_id, to_person_id, citation, citation_status, source_edge_id}` —
  `citation_status` là `provided` hoặc `missing`.

`validate_canonical_chains(conn, chains)` (gọi từ `load_lineage_overrides()`):
- Kiểm cấu trúc đầy đủ cho MỌI mục (pending lẫn active) — kể cả khoá định danh từng
  node bằng `identity(conn, person_id, name_zh)` (xác nhận record DILA đúng tên, cùng
  cách `validate_scheme()` làm với anchors — không dùng tên để suy ID, chỉ dùng để xác
  nhận ID đã cho đúng người).
- Nếu `status=='active'`: BẮT BUỘC mọi link có `citation_status=='provided'` kèm
  `citation` không rỗng — thiếu ở BẤT KỲ mắt xích nào → `raise ValueError` nêu rõ số
  mắt xích thiếu, từ chối áp dụng.
- `status=='pending'`: không bắt buộc đủ citation (citation để trống + đánh dấu
  `citation_status:"missing"` hợp lệ) — cho phép lưu trước, chờ Admin điền sau.

`canonical_chain_for(conn, person_id, scheme_id)`: trả về mục khớp **CHỈ KHI
`status=='active'`**. `compute()` gọi hàm này ngay sau khi xác nhận hệ có mốc; nếu có
kết quả, nhảy sang `compute_from_canonical_chain()` — **không duyệt đồ thị DILA cho
người đó**, số đời = vị trí (1-based) của node cuối trong chuỗi. Người không có mục
khớp (tất cả mọi người hiện tại, vì mục duy nhất đang `pending`) đi qua
`parents()`/graph-walk như cũ — không đổi hành vi.

**Không cần sửa `app.py`/`places-generation-v2.js`:** cạnh do
`compute_from_canonical_chain()` sinh ra (`id` dạng `CHAIN:<chain_id>:<pos>-<pos+1>`)
có CÙNG shape dict với cạnh `DILA:`/`SYN:` hiện có (`parent/child/id/citation/
raw_type/status/kind/xml_matches/edge_type/source_record`) — đã grep `app.py` +
`places-generation-v2.js`, không nơi nào switch theo tiền tố id hay giá trị `kind` cụ
thể, chỉ nối `'Truyền Thừa '+r.label+' · Đời thứ '+r.number`. Khi Admin điền citation
+ đổi `status` sang `active`, không cần sửa code gì thêm (đúng yêu cầu #6).

## 5. Test evidence (chạy thật, đọc `data/lineage.db` thật qua `mode=ro`)

```
python -X utf8 -m py_compile src_python/generation_engine_v2.py scripts/bug055_dharma_proxy_edges_migration.py
→ PY_COMPILE_OK_BOTH_FILES
```

Validator — 6 kịch bản chạy thật (script tạm trong scratchpad, không sửa file thật
ngoài việc tạm trỏ `ge._EDGE_OVERRIDES_PATH` vào bản sao trong RAM/scratch, luôn phục
hồi lại đường dẫn thật ở cuối):

```
TEST1 missing_file -> RAISED ValueError: Thiếu file override truyền thừa (BUG-055): ...
                       — dừng tính số đời để tránh âm thầm trả kết quả sai...
TEST2 corrupt_json -> RAISED ValueError: File override truyền thừa hỏng hoặc đọc lỗi
                       (BUG-055): ... (Expecting property name enclosed in double
                       quotes...) — dừng tính số đời để tránh âm thầm trả kết quả sai.
TEST3 real_shipped_file_pending -> OK, no exception. canonical_chains count= 1
TEST4 active_but_missing_citation -> RAISED ValueError: canonical_chains[BUG055-CHAIN-
                       caodong-nhu-tinh-v1]: status=active nhưng mắt xích 10 CHƯA có
                       trích dẫn (citation_status khác provided) — từ chối áp dụng...
TEST5 active_all_citations_provided -> OK, no exception. canonical_chains count= 1
TEST6 compute_with_active_chain -> status= candidate number= 12 candidates= [12]
```

TEST6 chứng minh engine dùng đúng chuỗi để đếm (12 nút → số đời 12), KHÔNG duyệt đồ
thị DILA (nếu duyệt đồ thị sẽ ra 13 như hiện tại, vì DILA đi qua 清了/宗玨). File thật
đã ship (`src_python/overrides/lineage_overrides.json`) **vẫn giữ `status: "pending"`
— KHÔNG hề bị đổi thành active trong khi test** (TEST4/5/6 chỉ dùng bản sao tạm trong
scratchpad).

Validator cũng từ chối node có `name_zh` không khớp record DILA thật (kiểm định danh,
không dùng tên để suy ID):

```
bad['canonical_chains'][0]['nodes'][5]['name_zh'] = 'TEN_SAI_KHONG_KHOP'
→ RAISED as expected: Tên Hán không thuộc chính record DILA A004661
```

## 6. Quy ước số đời — đối chiếu với engine hiện tại

Đọc trực tiếp `generation_v2_scheme_revisions` (mode=ro):

```
SCHEME caodong root_id=A009489 policy=dila_candidate
  anchor A009489 洞山良价 number=1 status=source_asserted
SCHEME chan_ca_diep_1 root_id=A001361 policy=dila_candidate
  anchor A001361 菩提達磨 number=28
  anchor A001719 惠能 number=33
SCHEME linji root_id=A003627 policy=dila_candidate
  anchor A003627 臨濟義玄 number=1
  anchor A004980 興化存獎 number=2
```

→ Scheme `caodong` đã tự neo 洞山良价(A009489) = đời 1, đúng khớp quy ước
`canonical_chains`: "vị trí 1 trong chuỗi = đời 1". Chạy lại A013813 với engine đã
patch (file mới, chain vẫn pending) cho đúng kết quả BUG-055 hiện tại:

```
caodong      status=candidate  number=13  (đường DILA 13 nút: 良价→道膺→道丕→觀志→緣觀→
                                            警玄→義青→道楷→子淳→清了→宗玨→智鑒→如淨)
chan_ca_diep_1 status=candidate number=50
linji        status=unreachable number=None
```

Không đổi gì so với trước phase 2 — khớp đúng BUG-055 hiện tại (không có hồi quy, xem
mục 7). Nếu/khi Admin bật `canonical_chains` (12 nút, bỏ qua 清了/宗玨, thêm trích dẫn
cho 正覺→智鑒), engine sẽ trả `caodong=12` cho A013813 (đã chứng minh ở TEST6) — cùng
quy ước vị trí, khác đường đi (12 nút thay 13 nút).

Người soạn chuỗi 12 nút đã tra đúng 12 `person_id` từ chính witness thật (không đoán
theo tên): `A009489, A010588, A020826, A020827, A003665, A004661, A001466, A001539,
A000084, A000278, A014688, A013813`. Đã xác minh: **không có cạnh nào (mọi nguồn)**
nối trực tiếp `A000278(天童正覺) → A014688(雪竇智鑒)` trong `lineage_edge_assertions`
(0 dòng) — đây chính là mắt xích #10 còn `citation_status: "missing"`, đúng lý do
Admin cần cung cấp trích dẫn riêng.

## 7. Hồi quy — trước/sau, 3 hệ, dữ liệu thật

**Quyết định phạm vi (đo thật, không đoán):** một lần quét kiệt toàn bộ
`chan_ca_diep_1` (18.828 người) + `linji` (15.899 người) cho cả before+after ước tính
nhiều giờ (ngoại suy từ `caodong`: 4.908 người mất 364-1382 giây/lượt tuỳ cache). Vì
vậy:
- `caodong` (hệ chứa cả 3 cạnh BUG-055 + target A013813): **quét kiệt TOÀN BỘ 4908
  người thuộc hệ** (forward-reachable từ root A009489), before VÀ after.
- `chan_ca_diep_1`, `linji`: mẫu có chủ đích (không phải ngẫu nhiên) — mọi người thứ
  15 trong danh sách sắp theo thứ tự (stride sample, trải đều theo độ sâu) HỢP với mọi
  ID "liên quan" đã nêu trong báo cáo BUG-055 gốc và task này (`A013813, A004017,
  A014436, A001466, A004661, A000004, A001719, A003623, A009489, A003627, A001361,
  A004980` + các node trong chuỗi 12 nút) — 1276 người (chan_ca_diep_1) + 1071 người
  (linji).
- Chứng minh cấu trúc (phần A, chi phí ~0): `excluded_edges`/`synthetic_edges` giữa
  file cũ (`data/dharma_edge_overrides.json`, backup) và file mới
  (`src_python/overrides/lineage_overrides.json`) **giống nhau từng byte** sau parse
  JSON; `canonical_chains` là mục HOÀN TOÀN MỚI (không tồn tại ở file cũ) và đang
  `status=pending` → về lý thuyết code, hành vi `parents()`/`compute()` cho MỌI người
  không thể khác trước, vì (a) tập cạnh loại/thêm giống hệt, (b) nhánh canonical_chain
  chỉ kích hoạt khi `status=='active'`, không đúng với bất kỳ ai hiện tại.
- "before" = module engine BACKUP (`generation_engine_v2.py.before_bug055_phase2`,
  tức đúng code+vị trí file override TRƯỚC phase 2) nạp qua `importlib`, trỏ vào file
  override backup gốc. "after" = module engine hiện tại trong worktree, trỏ vào file
  mới. Cả hai đọc CÙNG MỘT `data/lineage.db` thật, `mode=ro`.
- Streaming: bảng `lineage_edge_assertions` chỉ đọc 1 lần qua cursor (generator) vào 1
  dict kề liên (~35k chuỗi ngắn), không nạp toàn bộ DB; mỗi `compute()` tự quản lý
  `seen`/`graph` cục bộ như code gốc.

**Kết quả (script, output thật, không chỉnh sửa tay):**

```
scheme= caodong         tested_n= 4908  full_scheme_n= ALL=4908   changed= 0
scheme= chan_ca_diep_1  tested_n= 1276  full_scheme_n= 18828      changed= 0
scheme= linji           tested_n= 1071  full_scheme_n= 15899      changed= 0
TOTAL CHANGED: 0
```

Danh sách người thay đổi: **RỖNG** (đúng dự kiến — mục `canonical_chains` duy nhất
đang pending, không áp dụng cho ai).

Đối chiếu riêng 4 ID chủ chốt (before==after cả 3 hệ, từng field):

```
A013813: caodong 13/13, chan_ca_diep_1 50/50, linji unreachable/unreachable
A004017: caodong unreachable/unreachable, chan_ca_diep_1 44/44, linji 7/7
A001466: caodong 7/7, chan_ca_diep_1 44/44, linji unreachable/unreachable
A014436: caodong unreachable/unreachable, chan_ca_diep_1 45/45, linji 8/8
```

**Giới hạn:** `chan_ca_diep_1`/`linji` không quét kiệt 100% (lý do + luận cứ cấu trúc
ở trên); nếu Admin muốn quét kiệt tuyệt đối, cần phân bổ nhiều giờ máy hoặc tối ưu
thêm (vd. cache liên-tiến-trình thay vì chỉ trong 1 lần chạy script).

## 8. Điểm Admin cần cung cấp để bật mục 天童如淨

1. **Trích dẫn sử liệu cho mắt xích #10** (`天童正覺 A000278 → 雪竇智鑒 A014688`) — hiện
   KHÔNG có cạnh nào (DILA/MARCUS/khác) nối 2 người này trong DB; đây là mắt xích duy
   nhất đang `citation_status: "missing"`.
2. **Quyết định chính thức** về việc loại `真歇清了(A006941)`/`宗玨(A014330)` khỏi đường
   đếm Tào Động của 天童如淨 — 2 cạnh DILA thật nối `子淳→清了→宗玨→智鑒` (`id=11294/
   17623/22292`) vẫn còn nguyên trong `lineage_edge_assertions` (canonical_chains
   KHÔNG xoá/đổi cạnh DB nào, chỉ thay đường ĐẾM cho riêng A013813).
3. Sau khi có cả hai: sửa `src_python/overrides/lineage_overrides.json` —
   `canonical_chains[0].links[9].citation` (điền trích dẫn) +
   `citation_status: "provided"`, rồi `canonical_chains[0].status: "active"`.
   KHÔNG cần sửa code. Validator sẽ tự chấp nhận (đã chứng minh ở TEST5/6) nếu đủ
   citation ở mọi mắt xích; nếu còn thiếu, `load_lineage_overrides()` sẽ `raise` ngay
   (không âm thầm áp dụng nửa chừng).
4. **Tích hợp:** khi merge vào cây chính, cần `git add -f
   src_python/overrides/lineage_overrides.json` (xem mục 2) để file thực sự được git
   track lần đầu — hoặc Admin quyết định thêm 1 dòng allowlist vào `.gitignore` gốc
   (KHÔNG tự làm trong task này).

## 9. Phase 2b (2026-11-20) — QA yêu cầu 2 việc, đã sửa

QA chấm phase 2 CHƯA ĐẠT vì 2 điểm, cả hai đã sửa trong lượt này (worktree `wt/bugs`,
chưa commit):

**(a) Validator thiếu kiểm nodes[0] đúng anchor number=1.** Trước phase 2b,
`validate_canonical_chains()` chỉ kiểm cấu trúc + định danh từng node, KHÔNG kiểm
`nodes[0]` (khai tổ, quy ước đời 1) có thật đúng là anchor number=1 của chính
`scheme_id` đó trong `generation_v2_scheme_revisions` hay không — ghi chú
`generation_convention` trong JSON chỉ là COMMENT, không được code xác nhận. Đã thêm
hàm `_scheme_anchor_number_1_ids(conn, scheme_id)` (đọc qua `schemes()`, cùng nguồn
anchor mà `compute()` tự neo đời 1) + 1 bước kiểm trong `validate_canonical_chains()`:
nếu `nodes[0]['person_id']` không thuộc tập đó, `raise ValueError` nêu rõ `chain_id`,
`scheme_id` và ID sai. Áp dụng cho MỌI chain (kể cả `status='pending'`), không chỉ khi
`active`. Không đổi kết quả hiện tại — chain `BUG055-CHAIN-caodong-nhu-tinh-v1` vẫn
`pending`, `nodes[0]=A009489` vẫn đúng anchor `number=1` thật của scheme `caodong`
(xem mục 6) nên không bị ảnh hưởng.

Test (script tạm trong scratchpad, DB sqlite tạm chỉ chứa 1 scheme `caodong` giả lập
đúng anchor thật `A009489`, KHÔNG đụng `data/lineage.db`/file override thật — xem
báo cáo build summary cho log đầy đủ): nodes[0] đúng → không raise (3 biến thể: chain
pending thật, chain active đủ citation); nodes[0] sai (đổi thành node khác trong
chuỗi, hoặc ID không tồn tại, hoặc scheme_id không có trong registry) → raise đúng
thông báo nêu chain_id/scheme_id/ID, ở cả trạng thái pending và active. Regression:
`load_lineage_overrides()` với file thật không đổi hành vi (missing/corrupt file vẫn
raise; file hợp lệ vẫn nạp đúng 1 canonical_chain).

**(b) Comment sai về git tracking.** `generation_engine_v2.py` (dòng ~30-32, cũ) và
`scripts/bug055_dharma_proxy_edges_migration.py` (dòng ~50-52, cũ) viết
"`src_python/overrides/lineage_overrides.json` (được git theo dõi)" — SAI, vì (đã nêu
ở mục 2 trên) `.gitignore` gốc repo có rule `*.json` vẫn ignore file này cho tới khi
tích hợp chạy `git add -f`. Đã sửa cả 2 comment để nói đúng: file CHƯA tự được git
theo dõi, cần `git add -f src_python/overrides/lineage_overrides.json` lúc tích hợp
(không sửa `.gitignore`). `docs/bugs.md`/`docs/tasktodo.md` đã rà lại — phần nói về
git tracking ở đó mô tả đúng hiện trạng (mục `.gitignore` gốc + `git add -f`), không
cần sửa.

Backup trước sửa: `docs/sessions/2026-11-19/generation_engine_v2.py.before_phase2b`,
`docs/sessions/2026-11-19/bug055_dharma_proxy_edges_migration.py.before_phase2b`.
`python -m py_compile` cả 2 file: PASS. Chưa `git add/commit`, chưa tích hợp, chưa
đánh Done — chờ QA vòng 2.

## 10. Sửa mắt xích theo DB (2026-11-20)

Admin xác nhận (2026-11-19/20, phương án A, đọc trực tiếp `lineage_edge_consensus` trên
`data/lineage.db` thật, bảng cột `teacher_id`/`disciple_id`):

- `丹霞子淳(A000084) → 天童正覺(A000278)`: `confirmed_2plus`
- `丹霞子淳(A000084) → 真歇清了(A006941)`: `confirmed_2plus`
- `真歇清了(A006941) → 天童宗玨(A014330)`: `confirmed_2plus`
- `天童宗玨(A014330) → 雪竇智鑒(A014688)`: `confirmed_2plus`
- `雪竇智鑒(A014688) → 天童如淨(A013813)`: `confirmed_2plus`
- `天童正覺(A000278) → 雪竇智鑒(A014688)`: **KHÔNG có cạnh nào** (0 dòng mọi nguồn)

Kết luận: mắt xích 10 cũ (`天童正覺→雪竇智鑒`) trong `BUG055-CHAIN-caodong-nhu-tinh-v1`
là SAI — không có cạnh trong DB. Admin duyệt phương án A: bỏ `天童正覺` khỏi đường đếm
đời của `天童如淨`; đường đúng đi qua `真歇清了→天童宗玨→雪竇智鑒` (khớp cả DILA và
Marcus, `consensus_status='confirmed_2plus'` mọi mắt xích). KHÔNG loại `清了`/`宗玨` —
không còn exclusion nào cho 2 người này. Cạnh `丹霞子淳→正覺` (DILA:11292) vẫn giữ
nguyên trong `lineage_edge_assertions`/`lineage_edge_consensus`, không xoá/đổi cạnh DB
nào — `canonical_chains` chỉ thay đường ĐẾM riêng cho A013813.

**Verify DB (độc lập, trước khi sửa file):** chạy lại đúng 6 cặp trên qua
`lineage_edge_consensus` (cột `consensus_status`/`dila_asserted`/`marcus_asserted`/
`agreeing_source_count`/`source_badge`) — khớp 100% với bối cảnh Admin đưa ra. Đồng thời
đọc `lineage_edge_assertions` (lọc `relation_type='da:isTeacherOf'`,
`raw_relation_type='dila:teacher_of'`, `status='active'`, `mapping_verified=1`, đúng
điều kiện `parents()` dùng) cho 3 mắt xích mới — ra đúng `id=11294` (子淳→清了),
`id=17623` (清了→宗玨), `id=22292` (宗玨→智鑒), khớp đúng 3 ID đã ghi sẵn trong
`rationale`/`pending_admin_decisions` cũ của chain.

**Diff `src_python/overrides/lineage_overrides.json` (`canonical_chains[0]`):**

| Vị trí | Trước | Sau |
|---|---|---|
| 1–9 | (không đổi: 洞山良价, 雲居道膺, 同安丕, 同安志, 梁山緣觀, 大陽警玄, 投子義青, 芙蓉道楷, 丹霞子淳) | không đổi |
| 10 | `天童正覺(A000278)` | `真歇清了(A006941)` |
| 11 | `雪竇智鑒(A014688)` | `天童宗玨(A014330)` |
| 12 | `天童如淨(A013813)` | `雪竇智鑒(A014688)` |
| 13 | (không có) | `天童如淨(A013813)` |

Tổng `nodes`: 12 → 13. Tổng `links`: 11 → 12.

Mắt xích (links) đổi:
- Link 9 (vị trí 9→10): `丹霞子淳→天童正覺` (citation `provided`, 望月) → `丹霞子淳→真歇
  清了` (`source_edge_id: "DILA:11294"`, `citation`: ghi rõ là BẰNG CHỨNG DB
  (`lineage_edge_consensus ... confirmed_2plus`; `lineage_edge_assertions.id=11294`),
  `citation_status: "missing"` — CHƯA phải trích dẫn sử liệu đã duyệt).
- Link 10 (vị trí 10→11): MỚI — `真歇清了→天童宗玨` (`source_edge_id: "DILA:17623"`,
  citation DB tương tự, `citation_status: "missing"`). Thay cho link cũ `天童正覺→雪竇
  智鑒` (`citation_status: "missing"`, citation rỗng, 0 cạnh DB) — đã XOÁ khỏi chain.
- Link 11 (vị trí 11→12): MỚI — `天童宗玨→雪竇智鑒` (`source_edge_id: "DILA:22292"`,
  citation DB tương tự, `citation_status: "missing"`).
- Link 12 (vị trí 12→13, trước là link 11 vị trí 11→12): `雪竇智鑒→天童如淨` — GIỮ
  NGUYÊN citation cũ (望月, `citation_status: "provided"`) — cạnh này không đổi, chỉ đổi
  số vị trí do chèn 2 nút mới phía trước.
- Link 1–8 (vị trí 1→2 .. 8→9): không đổi.

`blocking.missing_citation_links`: `[10]` → `[9, 10, 11]` (3 mắt xích mới, chưa có sử
liệu ngoài DB). `blocking.pending_admin_decisions` cập nhật: bỏ yêu cầu cũ (trích dẫn
cho `天童正覺→智鑒`, nay không còn trong chain), thêm yêu cầu trích dẫn sử liệu cho 3
mắt xích mới + xác nhận đường qua `清了`/`宗玨` (đã Admin duyệt). `rationale` viết lại
mô tả đầy đủ lý do sửa + nguồn DB. `status` chain: **vẫn `"pending"`** (không đổi) —
Validator (`validate_canonical_chains()`) bắt buộc mọi link `citation_status="provided"`
mới cho phép `status="active"`; 3 mắt xích mới đang `"missing"` nên chain KHÔNG thể bật
active cho tới khi Admin cung cấp trích dẫn sử liệu — đúng quy tắc hiện có, không đổi
code validator.

**Backup trước sửa:**
`docs/sessions/2026-11-19/lineage_overrides.json.before_chain_fix` (bản đầy đủ trước
khi sửa mục này).

**Kết quả validator (chạy thật, script tạm `_bug055_validate.py` trong worktree, đã xoá
sau khi chạy xong — không phải file bàn giao):** `validate_canonical_chains(conn, data)`
gọi với `conn` mở `data/lineage.db` thật (`mode=ro`) + file override đã sửa — **KHÔNG
raise**, trả về đúng 1 chain hợp lệ (`status="pending"`, `nodes=13`, `links=12`). Mọi
node (bao gồm 2 node mới `A006941`/`A014330`) qua được `identity(conn, pid, name_zh)` —
tên Hán khớp đúng record DILA thật.

**Giả lập active (chỉ trong bộ nhớ, KHÔNG ghi file thật, KHÔNG ghi DB):** deepcopy chain
từ file đã sửa, đặt `status="active"` CHỈ trên bản deepcopy, gọi thẳng
`compute_from_canonical_chain(conn, 'A013813', c, base, chain_deepcopy)` (hàm thật được
dùng khi chain active — không duyệt đồ thị DILA, chỉ dùng `nodes`/`links`). Kết quả:
`number=13`, `status='candidate'`, `nodes_checked=13`, `edges_checked=12` — **khớp đúng
kỳ vọng 13**. (Không chạy qua đường đầy đủ `compute()→canonical_chain_for()→
load_lineage_overrides()→validate_canonical_chains()` với `status="active"` thật, vì
validator sẽ `raise` đúng thiết kế do 3 mắt xích còn `citation_status="missing"` — đây
KHÔNG phải lỗi, mà là rào chặn chủ đích chờ Admin cung cấp sử liệu; gọi thẳng
`compute_from_canonical_chain()` là cách duy nhất kiểm được số đời sẽ ra bao nhiêu MỘT
KHI chain được bật active hợp lệ, mà không phá quy tắc validator.)

**Hồi quy:** chạy `compute()` THẬT (đường đầy đủ, không bypass) cho A013813/scheme
`caodong`, với file override đã sửa nhưng `canonical_chains[0].status` vẫn `"pending"`
(đúng trạng thái thật trong file) — `canonical_chain_for()` trả `None` (đúng, vì pending
không được coi là khớp), `compute()` rơi xuống nhánh duyệt đồ thị DILA bình thường →
`number=13`, `candidates=[13]`. Đối chiếu trực tiếp với file GỐC (bản backup
`.before_chain_fix`, cũng chưa active) qua cùng script/cùng DB — **cũng ra `number=13`,
`candidates=[13]`, `canonical_chain_for()` cũng `None`** — hoàn toàn khớp, **0 thay đổi**
hành vi `compute()` thật do sửa mục này (đúng dự kiến: sửa `nodes`/`links` của 1 chain
đang `pending` không ảnh hưởng `parents()`/graph-walk, vì `canonical_chains` chỉ áp dụng
khi `status="active"`).

**Tài liệu đã cập nhật cùng lượt:** `docs/bugs.md` (mục BUG-055, thêm đoạn "Cập nhật
2026-11-20"), `docs/tasktodo.md` (thêm dòng BUG-055 mới trong block
`<!-- BUG-055:START -->...END -->`).

**Trạng thái:** BUG-055 vẫn **MỞ** — mắt xích nay đúng theo DB nhưng CHƯA có sử liệu
(sách cổ) ngoài DB cho 3 mắt xích mới, nên chain vẫn `pending`. Chưa `git add/commit`,
chưa tích hợp, chưa đánh Done — chờ Admin cung cấp trích dẫn sử liệu + QA.

## 11. Ghi trích dẫn 五燈會元 và bật chain (2026-11-20)

Admin cung cấp trích dẫn sử liệu cho 3 mắt xích còn `citation_status="missing"` (vị trí
9, 10, 11), đã được Admin xác minh bằng WebFetch trên `https://zh.wikisource.org/wiki/
五燈會元/卷第十四` (bản số hóa, quyển 14) — ba tiêu đề đều có trên trang:

- Link 9 (vị trí 9→10, `丹霞子淳 A000084 → 真歇清了 A006941`): 《五燈會元》卷14，
  "青原下十三世丹霞淳禪師法嗣長蘆清了禪師"（mục 長蘆真歇清了禪師）.
- Link 10 (vị trí 10→11, `真歇清了 A006941 → 天童宗玨 A014330`): 《五燈會元》卷14，
  "青原下十四世長蘆了禪師法嗣天童宗玨禪師"（mục 明州天童宗玨禪師）.
- Link 11 (vị trí 11→12, `天童宗玨 A014330 → 雪竇智鑒 A014688`): 《五燈會元》卷14，
  "青原下十五世天童玨禪師法嗣雪竇智鑒禪師"（mục 明州雪竇智鑒禪師）.

Nguồn: zh.wikisource.org (bản số hóa, quyển 14) — không ghi số trang in.

**Backup trước sửa:** `docs/sessions/2026-11-19/lineage_overrides.json.before_citations`
(bản đầy đủ `src_python/overrides/lineage_overrides.json` trước khi ghi 3 trích dẫn).

**Thay đổi trong `src_python/overrides/lineage_overrides.json` (`canonical_chains[0]`):**
- Link 9/10/11: `citation` đổi từ ghi chú "BẰNG CHỨNG DB (không phải trích dẫn sử liệu
  đã duyệt)" sang nội dung trích dẫn 《五燈會元》卷14 ở trên (kèm URL nguồn + vẫn giữ tham
  chiếu `lineage_edge_consensus`/`lineage_edge_assertions.id` cũ để đối chiếu); `citation_status`
  đổi `"missing"` → `"provided"` cho cả 3 link. Các link khác (1–8, 12) giữ nguyên, không đổi.
- `blocking.missing_citation_links`: `[9, 10, 11]` → `[]`. `blocking.pending_admin_decisions`:
  xoá 2 mục cũ (đã giải quyết), thay bằng `resolved_2026_11_20` ghi lại tóm tắt việc đã
  giải quyết (nguồn trích dẫn + xác minh WebFetch + xác nhận đường qua 清了/宗玨).
- `status` chain: `"pending"` → `"active"` — hợp lệ vì sau khi ghi trích dẫn, mọi link
  (1–12) đều `citation_status="provided"`, đúng điều kiện `validate_canonical_chains()`
  yêu cầu khi `status="active"`.

**Kết quả validator (chạy thật, `conn` mở `data/lineage.db` thật qua `mode=ro`, không ghi
DB):**
- Trước khi đổi `status` (còn `"pending"`, 3 link vừa chuyển `provided`):
  `validate_canonical_chains(conn, data['canonical_chains'])` — KHÔNG raise, trả về 1 chain.
- Sau khi đổi `status` → `"active"`: `validate_canonical_chains(conn, data['canonical_chains'])`
  — KHÔNG raise, trả về 1 chain, `chains[0]['status'] == 'active'` — đúng, vì mọi 12 link
  đều `citation_status="provided"` (điều kiện bắt buộc riêng cho `status="active"` trong
  `validate_canonical_chains()`).

**Kết quả `compute()` thật (đường đầy đủ, không bypass) cho `A013813`/scheme `caodong`:**
- Trước khi đổi `status` (chain còn `pending`, `canonical_chain_for()` trả `None`):
  `number=13`, `status='candidate'`, đi qua nhánh duyệt đồ thị DILA bình thường (không
  qua canonical_chain) — khớp đúng số cũ trước lần sửa citation này.
- Sau khi đổi `status` → `"active"`: `number=13`, `status='candidate'`,
  `message="Số đời theo canonical_chains đã duyệt (chain_id=BUG055-CHAIN-caodong-nhu-tinh-v1);
  không duyệt đồ thị DILA cho người này."` — `canonical_chain_for()` nay trả đúng chain (vì
  `status="active"` + khớp `target_person_id`/`scheme_id`), `compute_from_canonical_chain()`
  được dùng, `provenance.edges` chứa các cạnh dạng `CHAIN:BUG055-CHAIN-caodong-nhu-tinh-v1:*`
  — xác nhận đã đi qua đường chain chuẩn, không phải graph-walk.

**Hồi quy:** `number=13` KHÔNG đổi so với trước khi bật chain (13 trước = qua graph-walk
tự nhiên vì các cạnh DB `confirmed_2plus` vốn đã tồn tại; 13 sau = qua canonical_chain cố
định) — đúng kỳ vọng "không đổi". `canonical_chains[0]` chỉ có 1 mục, `target_person_id=
"A013813"` duy nhất — không ảnh hưởng người khác (không có mục canonical_chain nào khác
trong file để so sánh thêm).

**Tài liệu đã cập nhật cùng lượt:** `docs/bugs.md` (mục BUG-055, thêm đoạn "Cập nhật
2026-11-20 (ghi trích dẫn + bật chain)"), `docs/tasktodo.md` (dòng BUG-055 trong block
`<!-- BUG-055:START -->...END -->`, ghi trạng thái chain đã active, BUG-055 vẫn mở).

**Trạng thái:** BUG-055 vẫn **MỞ** — chain `BUG055-CHAIN-caodong-nhu-tinh-v1` nay
`status="active"` với đầy đủ trích dẫn sử liệu, validator không raise, `compute(A013813)`
vẫn ra 13 qua đường chain. Chưa `git add/commit`, chưa tích hợp (`wt_integrate.py`), chưa
tự đánh Done — chờ Admin xác nhận DONE và kiểm chứng UI (tab hiển thị số đời + nguồn trích
dẫn cho 天童如淨 trên route thật).

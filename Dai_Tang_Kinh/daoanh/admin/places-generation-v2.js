/* T232: panel phụ, số suy dẫn có quy ước/đường; không thay số đời legacy của cây.
   Nếu trang có #lineage-gen-v2-body → render inline vào left panel (places.html).
   Ngược lại → giữ nguyên corner panel cũ (fallback cho các trang khác). */
(function(){'use strict';
let serial=0,current='';
const inlineBody=()=>document.getElementById('lineage-gen-v2-body');
const inlineWrap=()=>document.getElementById('lineage-gen-v2-inline');
/* Corner panel legacy — ẩn khi dùng inline mode */
const panel=document.createElement('section');panel.id='lineage-generation-v2';panel.style.cssText='position:fixed;right:16px;bottom:18px;width:min(360px,calc(100vw - 32px));max-height:42vh;overflow:auto;padding:14px;background:#020617;color:#e2e8f0;border:1px solid #d97706;border-radius:10px;z-index:70;font-family:Inter,sans-serif;font-size:12px;box-shadow:0 8px 24px #0008';
const cornerTitle=document.createElement('h3');cornerTitle.textContent='Pháp mạch · theo từng hệ truyền thừa';cornerTitle.style.cssText='margin:0 0 8px;font-size:14px;color:#fbbf24';panel.append(cornerTitle);const box=document.createElement('div');panel.append(box);panel.hidden=true;document.body.append(panel);
/* BUG-056: lọc + sắp xếp results dùng chung giữa renderInto() (panel "Truyền Thừa
   · Đời thứ N") và _ptdaGetGenerationNumbers() (số đời từng người trong quicklist
   Pháp hệ, places.html) — tách ra để 2 chỗ luôn chọn ĐÚNG CÙNG MỘT hệ (không lệch
   số đời hiển thị giữa 2 panel). Logic giữ nguyên BUG-053 (sort number giảm dần). */
function _visibleSortedResults(results){
  var visible=(results||[]).filter(function(r){
    return r.number!==null && !(r.label&&r.label.includes('Thích Ca 1'));
  });
  return visible.slice().sort(function(a,b){return b.number-a.number;});
}
function renderInto(container,id,data,wrap){
  container.replaceChildren();
  /* Chỉ hiển thị dòng có số xác định (number !== null) và
     bỏ hệ "Thích Ca 1" (trùng với Ca Diếp 1, +1; Ca Diếp=1 là quy ước chuẩn).
     BUG-053: sắp theo number giảm dần — hệ tổng quát (đếm từ Ca Diếp, bao trùm
     mọi hệ nhánh) có số đời lớn hơn lên trước, hệ nhánh cùng mức sau. */
  var rawResults=data.report&&data.report.results;
  var visible=_visibleSortedResults(rawResults);
  if(!visible.length){
    /* fix_lineage22_duplicate_text (2026-11-15): trước đây ở đây dựng câu "Chưa xác định số
       đời: N tông chưa nối tới mốc, ..." — Admin yêu cầu bỏ hẳn (không chỉ ẩn bằng CSS) vì dư
       thừa ngay dưới tiêu đề "Pháp hệ · ..." khi popup "❓ Chú giải" đã có đủ "Cách đọc cây
       truyền thừa". Giữ nguyên hành vi chống BUG-027: khi ĐÃ có results (chỉ là không hệ nào
       chốt được số đời), KHÔNG ẩn wrap (tránh tái diễn "panel biến mất không lý do") — chỉ để
       container trống, không dựng câu giải thích nữa. Khi HOÀN TOÀN không có result nào thì vẫn
       ẩn wrap như trước.
       BUG-058 (2026-11-20): biến đổi tên từ `results` → `visible`/`rawResults` khi tách
       `_visibleSortedResults()` (BUG-056) bỏ sót dòng này — `results` không tồn tại trong scope
       này (chỉ là tên tham số của hàm khác) → ReferenceError "results is not defined" bị
       try/catch của load() nuốt và in thẳng e.message ra panel trái. Dùng `rawResults` (mảng gốc
       trước khi lọc number!==null) để giữ đúng ý định ban đầu: ẩn wrap chỉ khi KHÔNG có result
       nào hết, không phải khi lọc xong còn 0 (đó là case bình thường, giữ wrap hiện). */
    if(!rawResults||!rawResults.length){if(wrap)wrap.style.display='none';}
    return;
  }
  visible.forEach(function(r){
    /* Rút gọn label: bỏ suffix hệ đếm " · Ca Diếp 1" / " · Thích Ca 1", thêm "Truyền Thừa " */
    var cleanLabel='Truyền Thừa '+r.label.replace(/\s*·\s*(Ca Diếp|Thích Ca)\s*\d+\s*$/,'').trim();
    var row=document.createElement('div');row.style.cssText='font-size:13px;font-weight:600;color:var(--da-text);padding:3px 0';
    row.textContent=cleanLabel+' · Đời thứ '+r.number;
    container.append(row);
  });
  /* BUG-054 (2026-11-19): engine (generation_engine_v2.py parents(), chủ đích
     "Chỉ DILA direct teacher; Marcus/TTL/đồng môn không được trộn vào đường đếm")
     luôn tính số đời từ cạnh DILA, bất kể đang bấm tab "Cây DILA/Marcus/TTL/Chồng
     cây" nào trên panel phải. Ghi rõ 1 dòng để không bị hiểu nhầm là panel "đứng
     yên"/bug — đây là methodology cố định, khác với chuỗi pháp mạch (quicklist bên
     dưới) vốn ĐÃ đổi theo tab từ bản fix này. Đổi hành vi (tính riêng theo từng
     nguồn) là quyết định học thuật, ngoài phạm vi bug UI — cần Admin chốt riêng.*/
  var note=document.createElement('div');
  note.style.cssText='font-size:9.5px;color:var(--da-muted);padding-top:2px;font-style:italic';
  note.textContent='Số đời tính riêng theo nguồn DILA, không đổi theo tab Cây DILA/Marcus/TTL/Chồng cây.';
  container.append(note);
}
async function load(id){
  const body=inlineBody(),wrap=inlineWrap();
  const useInline=!!(body&&wrap);
  if(!/^A\d{6}$/.test(id||'')){if(useInline)wrap.style.display='none';else panel.hidden=true;current='';return;}
  if(id===current&&(useInline?wrap.style.display!=='none':!panel.hidden))return;
  current=id;
  if(useInline){wrap.style.display='';body.innerHTML='<div style="color:#94a3b8;font-size:10px">Đang tính cho '+id+'…</div>';}
  else{panel.hidden=false;box.textContent='Đang tính cho '+id+'…';}
  const n=++serial;
  try{const response=await fetch('/daoanh/api/admin/ttl_v2/generation/calculate/'+id);const data=await response.json();if(n!==serial)return;if(!response.ok||!data.ok)throw new Error(data.error||'Chưa đọc được mốc số đời.');renderInto(useInline?body:box,id,data,useInline?wrap:null);}
  catch(e){if(n===serial)(useInline?body:box).textContent=e.message;}
}
/* T355 vong 2 (BUG-033): url() TRUOC ĐÂY luôn gọi load(focus) MỖI LẦN được gọi — kể cả khi
   history.pushState/replaceState chỉ ghi lại do đổi "chain" (mở/thu node trong tab Pháp mạch,
   xem places.html _t130SyncUrl ~11202), focus/mode không hề đổi. Vì admin/places-generation-v2.js
   monkey-patch pushState/replaceState (bên dưới) để gọi lại url() sau MỌI lần ghi URL, mỗi click
   mở/thu node sinh ra 1 request load(focus) chạy song song với request load(pid) đúng (gọi trực
   tiếp từ places.html khi click thân node, dòng ~6754) — 2 request này RACE nhau qua biến `serial`
   dùng chung trong load(), kết quả hiển thị cuối cùng là request NÀO VỀ SAU, không phải node vừa
   chọn. Bằng chứng: network log docs/sessions/2026-10-11/T355_round2_network_BEFORE.txt — mỗi lần
   click đều sinh cặp request xen kẽ /generation/calculate/<focus> và /generation/calculate/<pid>.
   Fix: chỉ load(focus) khi focus/mode THỰC SỰ đổi so với lần url() chạy trước (điều hướng thật —
   initial load, popstate, hoặc đổi focus) — bỏ qua khi URL chỉ đổi do sync chain/expand-state. */
  let _lastUrlFocus=null,_lastUrlMode=null;
  function url(){const q=new URLSearchParams(location.search);const _m=q.get('mode'),_f=q.get('focus');if(_m==='lineage'){if(_f===_lastUrlFocus&&_m===_lastUrlMode)return;_lastUrlFocus=_f;_lastUrlMode=_m;load(_f);}else{_lastUrlFocus=null;_lastUrlMode=null;const wrap=inlineWrap();if(wrap)wrap.style.display='none';panel.hidden=true;current='';}}
window.addEventListener('popstate',url);
/* T354: hàm network.on('click') của cây Pháp mạch (places.html, mode=lineage)
   tự cập nhật sidebar title/breadcrumb/quicklist bằng DOM trực tiếp, KHÔNG
   gọi qua selectPerson/openPersonLineage/_gmpShowNodeDetail/_nexusShowDetail
   — nên panel "Đời thứ N" không bao giờ tính lại khi click node trong cây.
   Expose load() để places.html gọi thẳng, không cần thêm 1 lớp monkey-patch. */
window._ptdaLoadGenerationV2=load;
/* BUG-056 (2026-11-20): panel "Pháp hệ" (places.html, chuỗi tổ sư Huệ Năng → tâm,
   #lineage-quicklist) cần số đời TỪNG NGƯỜI trong chuỗi ("Đời thứ N - <tên>"),
   không chỉ số đời của riêng tâm đang xem. Dữ liệu này đã có sẵn trong response
   /generation/calculate/<id> (không cần sửa backend): provenance.witnesses[number]
   .person_ids là CHUỖI anchor→...→id theo đúng thứ tự, mỗi bước +1 đời (xem
   src_python/generation_engine_v2.py compute(), vòng witnesses[str(number)]).
   Hàm này tự fetch riêng (độc lập với load()/renderInto() ở trên — không chia sẻ
   biến `current`/`serial` để tránh tái diễn race BUG-033), chọn ĐÚNG CÙNG 1 hệ mà
   renderInto() đã chọn (dùng chung _visibleSortedResults), rồi suy ra generation
   từng person_id bằng vị trí trong person_ids (number - (len-1-idx)) — đây LÀ số
   đời thật do generation_engine_v2 tính, không phải suy đoán tự do trong UI.
   Trả về null khi không tính được (API lỗi, hệ chưa chốt số) — nơi gọi phải tự
   xử lý "không có số" thay vì đoán. */
window._ptdaGetGenerationNumbers=async function(id){
  if(!/^A\d{6}$/.test(id||''))return null;
  try{
    const response=await fetch('/daoanh/api/admin/ttl_v2/generation/calculate/'+id);
    const data=await response.json();
    if(!response.ok||!data.ok)return null;
    const visible=_visibleSortedResults(data.report&&data.report.results);
    if(!visible.length)return null;
    const top=visible[0];
    const w=top.provenance&&top.provenance.witnesses&&top.provenance.witnesses[String(top.number)];
    if(!w||!Array.isArray(w.person_ids)||!w.person_ids.length)return null;
    const ids=w.person_ids,len=ids.length,map={};
    ids.forEach(function(pid,idx){map[pid]=top.number-(len-1-idx);});
    return {schemeLabel:top.label,number:top.number,map:map};
  }catch(e){return null;}
};
['selectPerson','openPersonLineage'].forEach(function(name){var original=window[name];if(typeof original==='function')window[name]=function(id){for(var _len=arguments.length,args=new Array(_len>1?_len-1:0),_key=1;_key<_len;_key++)args[_key-1]=arguments[_key];load(id);return original.apply(this,[id].concat(args));};});
['_gmpShowNodeDetail','_nexusShowDetail'].forEach(function(name){var original=window[name];if(typeof original==='function')window[name]=function(node){for(var _len=arguments.length,args=new Array(_len>1?_len-1:0),_key=1;_key<_len;_key++)args[_key-1]=arguments[_key];load(node&&(node.person_id||node.dila_id||node.id));return original.apply(this,[node].concat(args));};});
var replace=history.replaceState.bind(history);history.replaceState=function(){var result=replace.apply(history,arguments);url();return result;};var push=history.pushState.bind(history);history.pushState=function(){var result=push.apply(history,arguments);url();return result;};
url();
}());

'use strict';
const $=id=>document.getElementById(id), esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), money=n=>Number(n||0).toLocaleString('vi-VN')+' đ', qty=n=>(Number(n||0)/1000).toLocaleString('vi-VN',{maximumFractionDigits:3}), today=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Ho_Chi_Minh'}), role={admin:'Quản lý',waiter:'Phục vụ',cashier:'Thu ngân',stock:'Quản lý kho'}, st={empty:'Bàn trống',busy:'Đang phục vụ',reserved:'Đã đặt'}, mtype={in:'Nhập kho',out:'Xuất kho',adjust:'Kiểm kê',sale:'Tiêu hao bán hàng'};
let me=null,page='',cache={},orderState=null,modalAction=null,toastTimer,reportRange={start:today(),end:today()},invoiceRange={start:"",end:""};
async function api(kind,data,query={}){let r=await fetch('/api/'+kind+(Object.keys(query).length?'?'+new URLSearchParams(query):''),data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let j=await r.json();if(!r.ok){if(r.status===401&&kind!=='login'){me=null;loginView();}throw Error(j.detail||'Yêu cầu thất bại.');}return j;}
function notify(t,bad=false){if($('modal').open&&bad){const status=$('modal-status');status.textContent=t;status.hidden=false;return}let el=$('toast');el.textContent=t;el.className=bad?'error':'';el.style.display='block';clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.style.display='none',4200)}
let actionBusy=false;
async function act(fn){if(actionBusy)return;actionBusy=true;try{if($('modal-status'))$('modal-status').hidden=true;await fn()}catch(e){notify(e.message||String(e),true)}finally{actionBusy=false}}
function has(...r){return me?.MaVaiTro==='admin'||r.includes(me?.MaVaiTro)}
function pill(t,c=''){return `<span class="pill ${c}">${esc(t)}</span>`}
function button(t,fn,cls='primary'){return `<button type="button" class="btn btn-${cls}" onclick="${fn}">${esc(t)}</button>`}
function mini(t,fn,cls='outline-primary'){return `<button class="btn btn-${cls} mini" onclick="${fn}">${esc(t)}</button>`}
function field(label,name,value='',type='text',extra=''){return `<div><label class="form-label" for="f-${name}">${esc(label)}</label><input id="f-${name}" name="${name}" class="form-control" type="${type}" value="${esc(value)}" ${extra}></div>`}
function select(label,name,opts,val){return `<div><label class="form-label" for="f-${name}">${esc(label)}</label><select id="f-${name}" name="${name}" class="form-select">${opts.map(([k,t])=>`<option value="${esc(k)}" ${String(k)===String(val)?'selected':''}>${esc(t)}</option>`).join('')}</select></div>`}
function form(fields,submit='Lưu'){return `<form id="edit-form"><div class="form-grid">${fields}</div><div class="actions mt-3 justify-content-end">${button('Hủy','closeModal()','light')}<button type="submit" class="btn btn-primary">${esc(submit)}</button></div></form>`}
function openModal(t,html,action){$('modal-status').hidden=true;$('modal-status').textContent='';$('modal-title').textContent=t;$('modal-body').innerHTML=html;modalAction=action;$('modal').showModal();let f=$('edit-form');if(f)f.onsubmit=e=>{e.preventDefault();act(async()=>{await action(Object.fromEntries(new FormData(f)));})};}
function closeModal(){if($('modal').open)$('modal').close()}
function table(headers,rs){return `<div class="table-responsive"><table class="table table-hover"><thead><tr>${headers.map(h=>`<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rs.length?rs.map(r=>`<tr>${r.map(x=>`<td>${x}</td>`).join('')}</tr>`).join(''):`<tr><td colspan="${headers.length}" class="empty">Chưa có dữ liệu phù hợp</td></tr>`}</tbody></table></div>`}
// HTML mẫu nằm trong index.html; JavaScript chỉ điền dữ liệu.
function template(id){return $(id).content.firstElementChild.cloneNode(true)}
function head(title,desc,actions=''){const el=template('tpl-head');el.querySelector('h1').textContent=title;el.querySelector('p').textContent=desc;el.querySelector('.actions').innerHTML=actions;return el.outerHTML}
function panel(title,body,action=''){const el=template('tpl-panel');el.querySelector('h2').textContent=title;el.querySelector('.panel-actions').innerHTML=action;el.querySelector('.panel-body').innerHTML=body;return el.outerHTML}
function metric(label,v,hint=''){const el=template('tpl-metric');el.querySelector('small').textContent=label;el.querySelector('strong').textContent=v;el.querySelector('.hint').textContent=hint;return el.outerHTML}
function togglePassword(btn){const f=$('f-password');f.type=f.type==='password'?'text':'password';btn.textContent=f.type==='password'?'Hiện':'Ẩn';btn.setAttribute('aria-label',f.type==='password'?'Hiện mật khẩu':'Ẩn mật khẩu')}
function loginView(){closeModal();page='';orderState=null;cache={};$('app').replaceChildren(template('tpl-login'));$('login-form').onsubmit=e=>{e.preventDefault();act(async()=>{me=await api('login',Object.fromEntries(new FormData(e.target)));await navigate(has()?'home':has('waiter','cashier')?'tables':'stock')})}}
async function logout(){if(orderState?.dirty&&!confirm('Phiếu gọi món có thay đổi chưa lưu. Đăng xuất?'))return;await api('logout',{});me=null;loginView()}
const groups=[['VẬN HÀNH',[['home','⌂','Tổng quan',[]],['hours','◴','Giờ hoạt động',['waiter','cashier','stock']],['tables','▦','Sơ đồ bàn & order',['waiter','cashier']],['search','⌕','Tra cứu thực đơn',['waiter','cashier','stock']],['invoices','▤','Hóa đơn',['cashier']]]],['QUẢN LÝ',[['menu','▧','Thực đơn',[]],['vouchers','◇','Khuyến mãi',[]],['stock','▥','Kho nguyên liệu',['stock']],['recipes','≡','Định lượng',['stock']],['movements','⇄','Phiếu kho',['stock']],['reports','▥','Báo cáo',[]]]],['HỆ THỐNG',[['users','♙','Tài khoản',[]],['params','⚙','Tham số',[]],['logs','◷','Nhật ký giao dịch',['cashier']]]]];
function toggleSidebar(force){const sidebar=$('sidebar');if(!sidebar)return;const open=force??!sidebar.classList.contains('open');sidebar.classList.toggle('open',open);document.querySelector('.layout').classList.toggle('menu-open',open);document.querySelector('.mobile-menu').setAttribute('aria-expanded',String(open))}
function shell(){
  if($('sidebar'))return; // Không dựng lại sidebar khi chuyển trang.
  $('app').replaceChildren(template('tpl-shell'));
  const nav=$('navigation');
  for(const [g,items] of groups){const shown=items.filter(a=>has(...a[3]));if(!shown.length)continue;const label=document.createElement('div');label.className='nav-label';label.textContent=g;nav.append(label);for(const [key,icon,name] of shown){const btn=document.createElement('button');btn.type='button';btn.className='nav-btn';btn.dataset.page=key;const glyph=document.createElement('span');glyph.textContent=icon;glyph.setAttribute('aria-hidden','true');btn.append(glyph,document.createTextNode(name));btn.onclick=()=>act(()=>navigate(key));nav.append(btn)}}
  $('today-label').textContent=new Date().toLocaleDateString('vi-VN',{weekday:'long',day:'numeric',month:'numeric',year:'numeric',timeZone:'Asia/Ho_Chi_Minh'});
  $('shop-status').onclick=()=>act(()=>navigate('hours'));
  $('user-avatar').textContent=me.HoTen[0];$('user-name').textContent=me.HoTen;$('user-role').textContent=role[me.MaVaiTro];
}
function markNav(p){document.querySelectorAll('[data-page]').forEach(b=>{const active=b.dataset.page===p;b.classList.toggle('active',active);if(active){moveNavIndicator(b);b.setAttribute('aria-current','page');$('current-section').textContent=b.textContent.slice(1).trim()}else b.removeAttribute('aria-current')})}
function renderTransition(){enterPage($('content'))}
function scrollMain(){const main=$('main');if(main)main.scrollTop=0;window.scrollTo(0,0)}
async function navigate(p){
  if(orderState?.dirty&&!confirm('Phiếu gọi món có thay đổi chưa lưu. Rời màn hình?'))return;
  const previous=page,fromOrder=!!orderState;
  closeModal();shell();toggleSidebar(false);
  const content=$('content');
  content.setAttribute('aria-busy','true');
  try{
    // Nội dung cũ rời màn hình trước khi được thay thế; sidebar giữ nguyên DOM.
    if(previous!==p||fromOrder)await exitPage(content);
    page=p;markNav(p);
    if(previous!==p||fromOrder)scrollMain();
    orderState=null;
    content.innerHTML='<div class="loading-state"><span class="loader"></span> Đang tải dữ liệu…</div>';
    resetPageMotion(content);
    const handlers={home:dashboard,hours:hoursView,tables:tablesView,search:searchView,menu:menuView,vouchers:voucherView,stock:stockView,recipes:recipeView,movements:movementView,invoices:invoiceView,reports:reportsView,users:userView,params:paramView,logs:logsView};
    await refreshOperating();
    await handlers[p]();
    if($('content')===content)renderTransition();
  }catch(e){
    if($('content')===content){resetPageMotion(content);content.innerHTML='<div class="panel empty">'+esc(e.message)+'<div class="mt-3">'+button('Thử lại',`act(()=>navigate('${p}'))`,'outline-primary')+'</div></div>';renderTransition()}
    throw e;
  }finally{content.removeAttribute('aria-busy');content.inert=false;}
}
function bars(items,label,value,format=String){let max=Math.max(1,...items.map(x=>x[value]));return items.length?items.map(x=>`<div class="bar-row"><span class="small">${esc(x[label])}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.max(0,x[value]/max*100)}%"></div></div><b class="text-end small">${esc(format(x[value]))}</b></div>`).join(''):'<div class="empty">Chưa có giao dịch trong khoảng thời gian</div>'}
async function dashboard(){
  const r=await api('report',undefined,{start:today(),end:today()});
  const content=$('content');content.innerHTML=head('Tổng quan','Theo dõi tình hình vận hành và kinh doanh hôm nay.',button('Làm mới',"act(()=>navigate('home'))",'outline-primary'));content.append(template('tpl-dashboard'));
  $('greeting').textContent='Xin chào, '+me.HoTen+'!';
  $('dashboard-metrics').innerHTML=metric('Doanh thu hôm nay',money(r.revenue),'Hóa đơn đã thanh toán')+metric('Hóa đơn',r.count,'Đã hoàn tất')+metric('Bàn đang phục vụ',r.tables.busy+'/'+r.tables.total,r.tables.empty+' bàn trống · '+r.tables.reserved+' đã đặt')+metric('Nguyên liệu cần nhập',r.low,'Tồn thấp hơn hoặc bằng ngưỡng');
  $('dashboard-charts').innerHTML=panel('Doanh thu theo ngày',bars(r.days,'day','revenue',money))+panel('Món bán chạy',bars(r.top.slice(0,6),'TenMon','qty'));
}

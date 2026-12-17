/* UC07 — giao diện trạng thái từng món, dùng HTML template trong index.html. */
function servingOriginal(id){return orderState.original.find(x=>x.id===id)}
function servingBounds(item){
 const original=servingOriginal(item.id);
 return {min:Math.min(item.qty,original?.served||0),max:Math.min(item.qty,original?.qty||0)};
}
function updateServingOverview(){
 const items=orderState.items.filter(i=>i.qty>0),total=items.reduce((s,i)=>s+i.qty,0),served=items.reduce((s,i)=>s+i.served,0),done=items.filter(i=>i.qty===i.served).length,pct=total?Math.round(served/total*100):0;
 $('serving-count').textContent=`${done}/${items.length} món hoàn tất`;
 $('serving-percent').textContent=pct+'%';$('serving-portions').textContent=`${served}/${total} phần đã lên`;
 $('serving-fill').style.width=pct+'%';$('serving-fill').parentElement.setAttribute('aria-valuenow',String(pct));
 $('serving-overview').classList.toggle('all-served',total>0&&served===total);
 const status=$('serving-save-state');status.textContent=orderState.dirty?'Chưa lưu':orderState.id?'Đã lưu':'Order mới';status.classList.toggle('pending',orderState.dirty);
 $('serving-hint').textContent=!orderState.id?'Gửi order trước khi xác nhận món đã lên.':total>0&&served===total?'Tất cả món đã lên đủ.'+(orderState.dirty?' Nhớ lưu cập nhật.':''):'Xác nhận từng phần hoặc chọn Đã lên đủ, sau đó lưu cập nhật.';
}
function paintServingLine(row,i){
 const original=servingOriginal(i.id),bounds=servingBounds(i),state=i.qty===0?'removed':i.served===i.qty?'complete':i.served>0?'partial':'waiting';
 row.dataset.status=state;row.classList.toggle('serving-draft',i.served!==(original?.served||0));
 row.querySelector('.serving-status-icon').textContent={waiting:'○',partial:'◔',complete:'✓',removed:'−'}[state];
 row.querySelector('.serving-state').textContent={waiting:'Chưa lên',partial:'Lên một phần',complete:'Đã lên đủ',removed:'Chờ xóa món'}[state];
 const qty=row.querySelector('.qty-input'),served=row.querySelector('.served-input');qty.value=i.qty;served.value=i.served;served.min=bounds.min;served.max=bounds.max;
 served.disabled=!original||i.qty===0;
 row.querySelector('.remaining-value').textContent=Math.max(0,i.qty-i.served)+' phần';
 row.querySelector('.serving-plus').disabled=!original||i.served>=bounds.max;
 row.querySelector('.serving-all').disabled=!original||!i.qty||i.qty>bounds.max||i.served>=i.qty;
 const undo=row.querySelector('.serving-undo');undo.hidden=!(i.served>bounds.min);undo.disabled=undo.hidden;
 const correct=row.querySelector('.serving-correct');correct.hidden=!(original&&original.served>0);correct.disabled=orderState.dirty||!original||original.correctionMin>=original.served;
 const hint=row.querySelector('.serving-row-hint');
 hint.textContent=i.qty===0?'Món sẽ được xóa khi lưu cập nhật.':!original||i.qty>original.qty?'Lưu order trước khi xác nhận phần mới gọi.':i.served!==original.served?'Trạng thái mới chưa được lưu.':original.served>0&&original.correctionMin>=original.served?'Cần quản lý hoặc thu ngân sửa xác nhận đã lưu.':'';
}
function paintServingRows(){for(const row of $('cart').querySelectorAll('[data-item-id]')){const i=orderState.items.find(x=>x.id===Number(row.dataset.itemId));if(i)paintServingLine(row,i)}updateServingOverview()}
function editItem(id,k,v){
 if(actionBusy)return;const i=orderState.items.find(x=>x.id===id);if(!i)return;
 if(k==='note'){i.note=v;orderState.dirty=true;paintServingRows();return}
 const n=Math.max(0,Math.min(1000,Math.floor(Number(v)||0)));
 if(k==='qty'){i.qty=n;i.served=Math.min(i.served,n)}else{const b=servingBounds(i);i.served=Math.max(b.min,Math.min(b.max,n))}
 orderState.dirty=true;paintServingRows();drawCartTotal();
}
function drawCart(){
 const cart=$('cart'),scroll=cart.scrollTop;cart.replaceChildren();const items=orderState.items.filter(i=>i.qty>0);
 if(!items.length){const empty=document.createElement('div');empty.className='empty';empty.textContent='Chưa chọn món. Bấm món bên trái để thêm.';cart.append(empty)}
 for(const i of items){
  const row=template('tpl-serving-line');row.dataset.itemId=i.id;row.querySelector('.name').textContent=i.name;row.querySelector('.serving-price').textContent=money(i.price);
  const qty=row.querySelector('.qty-input'),served=row.querySelector('.served-input'),note=row.querySelector('.serving-note');
  qty.id='qty-'+i.id;served.id='served-'+i.id;row.querySelector('.qty-label').htmlFor=qty.id;row.querySelector('.served-label').htmlFor=served.id;
  qty.setAttribute('aria-label','Số lượng '+i.name);served.setAttribute('aria-label','Đã phục vụ '+i.name);note.setAttribute('aria-label','Ghi chú '+i.name);note.value=i.note||'';note.closest('details').open=!!i.note;
  qty.onchange=()=>editItem(i.id,'qty',qty.value);served.onchange=()=>editItem(i.id,'served',served.value);note.oninput=()=>editItem(i.id,'note',note.value);
  row.querySelector('.serving-plus').onclick=()=>editItem(i.id,'served',i.served+1);
  row.querySelector('.serving-all').onclick=()=>editItem(i.id,'served',i.qty);
  row.querySelector('.serving-undo').onclick=()=>editItem(i.id,'served',servingBounds(i).min);
  row.querySelector('.serving-correct').onclick=()=>act(()=>correctServingForm(i.id));
  cart.append(row);paintServingLine(row,i);
 }
 drawCartTotal();updateServingOverview();cart.scrollTop=scroll;
}
async function reloadServingOrder(id){
 const o=await api('order',undefined,{id});if(!orderState||orderState.id!==id)return;
 orderState.version=o.PhienBan;orderState.note=o.GhiChu;orderState.dirty=false;
 orderState.original=o.items.map(i=>({id:i.MaDong,qty:i.SoLuong,served:i.DaPhucVu,correctionMin:i.CorrectionMin??i.DaPhucVu}));
 orderState.items=o.items.map(i=>({id:i.MaDong,dish:i.MaMon,line:i.MaDong,name:i.TenMon,qty:i.SoLuong,served:i.DaPhucVu,note:i.GhiChu,price:i.DonGiaTaiThoiDiem}));
 $('order-note').value=o.GhiChu||'';if(o.GhiChu)$('order-note-wrap').open=true;drawCart();
}
async function correctServingForm(mid){
 if(orderState.dirty)throw Error('Hãy lưu cập nhật trước khi sửa xác nhận đã lưu.');
 const id=orderState.id,i=orderState.items.find(x=>x.id===mid),original=servingOriginal(mid);
 if(!original||original.served<=0||original.correctionMin>=original.served)throw Error('Không có xác nhận đủ điều kiện hoàn tác.');
 openModal('Sửa xác nhận phục vụ',`<p><strong>${esc(i.name)}</strong> · Đã lưu ${original.served}/${original.qty} phần.</p><p class="notice">Chỉ dùng khi bấm nhầm. Không dùng để hủy món đã thực sự mang lên. Số lượng gọi, tiền và kho không thay đổi. ${has('cashier')?'Cần ghi lý do.':'Chỉ hoàn tác phần vừa xác nhận của mình trong 5 phút.'}</p>`+form(field('Số phần thực sự đã lên','served',original.correctionMin,'number',`required min="${original.correctionMin}" max="${original.served-1}" step="1"`)+field('Lý do sửa xác nhận','reason','','text','required maxlength="250"'),'Xác nhận sửa'),async d=>{
  await api('correct-serving',{id,dish:i.dish,line:i.line,version:orderState.version,served:d.served,reason:d.reason});closeModal();await reloadServingOrder(id);notify('Đã sửa xác nhận phục vụ và ghi nhật ký.');
 });
}

function toggleServingFocus(){
 if(!orderState?.id)return;
 const layout=document.querySelector('.order-layout'),btn=$('serving-focus');
 const focused=layout.classList.toggle('serving-focus');
 btn.setAttribute('aria-pressed',String(focused));btn.textContent=focused?'Về chế độ gọi món':'Chế độ phục vụ';
 $('cart').scrollTop=0;
 if(!motionPreference.matches&&layout.animate)layout.animate([{opacity:.65,transform:'translateY(5px)'},{opacity:1,transform:'translateY(0)'}],{duration:260,easing:'ease-out'});
}

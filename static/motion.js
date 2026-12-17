/* Soft: hiệu ứng trình bày, độc lập với API và quy tắc nghiệp vụ. */
'use strict';
const motionPreference=window.matchMedia('(prefers-reduced-motion: reduce)');
const pageAnimations=new WeakMap();
function resetPageMotion(el){
  if(!el)return;
  const animation=pageAnimations.get(el);
  if(animation){animation.cancel();pageAnimations.delete(el)}
  delete el.dataset.motion;
  el.classList.remove('enter');
  el.inert=false;
}
async function exitPage(el){
  if(!el)return;
  resetPageMotion(el);
  if(motionPreference.matches||!el.childElementCount||!el.animate)return;
  el.dataset.motion='leaving';
  el.inert=true;
  const animation=el.animate([
    {opacity:1,transform:'translateY(0) scale(1)'},
    {opacity:0,transform:'translateX(-24px) translateY(-8px) scale(.98)'}
  ],{duration:280,easing:'cubic-bezier(.4,0,.6,1)',fill:'forwards'});
  pageAnimations.set(el,animation);
  try{await animation.finished}catch(_){/* Có thể bị hủy khi phiên kết thúc. */}
}
function enterPage(el){
  if(!el)return;
  resetPageMotion(el);
  if(motionPreference.matches||!el.animate)return;
  el.dataset.motion='entering';
  const animation=el.animate([
    {opacity:0,transform:'translateX(30px) translateY(14px) scale(.985)'},
    {opacity:1,transform:'translateY(0) scale(1)'}
  ],{duration:500,easing:'cubic-bezier(.16,1,.3,1)'});
  pageAnimations.set(el,animation);
  animation.finished.then(()=>{
    if(pageAnimations.get(el)===animation){pageAnimations.delete(el);delete el.dataset.motion;}
  }).catch(()=>{});
}
// Phản hồi ngay tại vị trí chạm, không gọi API, không đổi hành vi click.
function inkFeedback(button,x,y){
  if(motionPreference.matches||button.disabled||button.getAttribute('aria-disabled')==='true')return;
  const r=button.getBoundingClientRect();if(!r.width||!r.height)return;
  const left=x==null?r.width/2:x-r.left,top=y==null?r.height/2:y-r.top;
  const diameter=2*Math.max(Math.hypot(left,top),Math.hypot(r.width-left,top),Math.hypot(left,r.height-top),Math.hypot(r.width-left,r.height-top));
  button.querySelectorAll('.motion-ink').forEach(n=>n.remove());
  button.classList.add('ink-host');
  const ink=document.createElement('span');ink.className='motion-ink';ink.setAttribute('aria-hidden','true');
  Object.assign(ink.style,{width:diameter+'px',height:diameter+'px',left:left+'px',top:top+'px'});
  button.append(ink);ink.addEventListener('animationend',()=>ink.remove(),{once:true});setTimeout(()=>ink.remove(),750);
}
const inkSelector='button.btn,button.nav-btn,button.table-tile,button.dish,button.password-toggle,button.floor-tab,button.shop-status';
document.addEventListener('pointerdown',e=>{if(e.button!==0||!e.isPrimary)return;const b=e.target.closest(inkSelector);if(b)inkFeedback(b,e.clientX,e.clientY)},{passive:true});
document.addEventListener('click',e=>{if(e.detail!==0)return;const b=e.target.closest(inkSelector);if(b)inkFeedback(b,null,null)},true);
function pulseTotal(){
  const total=document.querySelector('#order-summary .total-line');
  if(!total||motionPreference.matches||!total.animate)return;
  total.animate([{backgroundColor:'#dceafe',transform:'scale(.985)'},{backgroundColor:'transparent',transform:'scale(1)'}],{duration:340,easing:'cubic-bezier(.16,1,.3,1)'});
}

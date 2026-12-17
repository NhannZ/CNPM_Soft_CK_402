"""Kiểm tra hiệu ứng trên Chromium, với CSDL và API ASGI riêng."""
import os,sys,tempfile,json,re
from pathlib import Path
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root));os.chdir(root)
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'motion.db')
 from app import app
 from db import init
 init();client=TestClient(app);errors=[];results=[]
 def check(name,condition):
  assert condition,name
  results.append(name);print('PASS',name)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
  pg=browser.new_page(viewport={'width':1100,'height':570});pg.on('pageerror',lambda e:errors.append(str(e)))
  def bridge(url,options):
   res=client.request(options.get('method','GET'),url,content=options.get('body'),headers={'Content-Type':'application/json'});return {'status':res.status_code,'body':res.text}
  pg.expose_function('backend_request',bridge)
  pg.evaluate("""() => {window.fetch=async (url,options={})=>{let r=await window.backend_request(url,options);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}""")
  html=(root/'static/index.html').read_text()
  html=re.sub(r'<link rel="stylesheet" href="/static/([^"?]+)(?:\?[^" ]+)?">',lambda m:'<style>'+(root/'static'/m[1]).read_text()+'</style>',html)
  html=re.sub(r'<script src="/static/([^"?]+)(?:\?[^" ]+)?" defer></script>',lambda m:'<script>'+(root/'static'/m[1]).read_text()+'</script>',html)
  pg.set_content(html);pg.locator('#f-password').fill('Soft@123');pg.get_by_role('button',name='Đăng nhập',exact=True).click();pg.wait_for_selector('h1:has-text("Tổng quan")');pg.wait_for_function("!document.querySelector('#content').dataset.motion")
  pg.evaluate("""() => {window.events=[];const el=document.querySelector('#content');new MutationObserver(()=>{const phase=el.dataset.motion;if(phase)window.events.push({phase,title:el.querySelector('h1')?.textContent,opacity:getComputedStyle(el).opacity});}).observe(el,{attributes:true,attributeFilter:['data-motion']});window.originalNav=document.querySelector('#navigation');}""")
  pg.locator('[data-page="tables"]').click();pg.wait_for_selector('#content[data-motion="leaving"]');pg.wait_for_timeout(65)
  check('Nội dung Tổng quan vẫn tồn tại trong giai đoạn rời trang',pg.locator('#content h1').inner_text()=='Tổng quan')
  opacity=float(pg.locator('#content').evaluate('n=>getComputedStyle(n).opacity'))
  check('Độ mờ thay đổi thực tế trong chuyển cảnh',0<opacity<1)
  check('Hiệu ứng ripple xuất hiện tại nút menu',pg.locator('[data-page="tables"] .motion-ink').count()==1)
  pg.wait_for_selector('h1:has-text("Sơ đồ bàn ăn")');pg.wait_for_function("!document.querySelector('#content').dataset.motion")
  events=pg.evaluate('window.events');check('Thứ tự rời Tổng quan rồi vào Sơ đồ bàn',any(x['phase']=='leaving' and x['title']=='Tổng quan' for x in events) and any(x['phase']=='entering' and x['title']=='Sơ đồ bàn ăn' for x in events))
  pg.wait_for_function("!document.querySelector('.motion-ink')");check('Ripple tự dọn sau hiệu ứng',True)
  check('Không dựng lại menu',pg.evaluate('window.originalNav===document.querySelector("#navigation")'))
  nav=pg.locator('#navigation');nav.evaluate('n=>n.scrollTop=n.scrollHeight');before=nav.evaluate('n=>n.scrollTop')
  for key,title in [('params','Tham số hệ thống'),('logs','Nhật ký giao dịch')]:
   pg.locator(f'[data-page="{key}"]').click();pg.wait_for_selector(f'h1:has-text("{title}")');pg.wait_for_function("!document.querySelector('#content').dataset.motion")
  after=nav.evaluate('n=>n.scrollTop');check(f'Cuộn sidebar giữ nguyên {before}px -> {after}px',before>0 and abs(before-after)<=2)
  # Mô phỏng cài đặt giảm chuyển động ở hệ điều hành.
  pg.emulate_media(reduced_motion='reduce');pg.evaluate('window.events=[]');pg.locator('[data-page="params"]').click();pg.wait_for_selector('h1:has-text("Tham số hệ thống")');pg.wait_for_function("!document.querySelector('#content').hasAttribute('aria-busy')")
  check('Reduced motion không chạy chuyển cảnh hoặc ripple',pg.evaluate('window.events.length===0 && !document.querySelector(".motion-ink")'))
  check('Không có lỗi JavaScript',not errors)
  browser.close()
 (root/'docs'/'test-motion.json').write_text(json.dumps({'passed':len(results),'checks':results,'method':'Chromium + ASGI TestClient fetch bridge, temporary SQLite database'},ensure_ascii=False,indent=2),encoding='utf8')

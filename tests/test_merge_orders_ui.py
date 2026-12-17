"""Kiểm tra UI thật bằng Chromium, API thật qua cầu nối ASGI khi localhost bị chặn."""
import os,sys,tempfile,json,re
from pathlib import Path
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root));os.chdir(root)
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'experience.db')
 from app import app
 from db import init,local_now
 import services
 services.shop_now=lambda:local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 init();client=TestClient(app);errors=[];results=[];out=root/'docs'/'giao_dien';out.mkdir(exist_ok=True)
 def check(name,condition):
  assert condition,name
  results.append(name);print('PASS',name,flush=True)
 def bridge(url,options):
  res=client.request(options.get('method','GET'),url,content=options.get('body'),headers={'Content-Type':'application/json'});return {'status':res.status_code,'body':res.text}
 html=(root/'static/index.html').read_text();html=re.sub(r'<link rel="stylesheet" href="/static/([^"?]+)(?:\?[^" ]+)?">',lambda m:'<style>'+(root/'static'/m[1]).read_text()+'</style>',html);html=re.sub(r'<script src="/static/([^"?]+)(?:\?[^" ]+)?" defer></script>',lambda m:'<script>'+(root/'static'/m[1]).read_text()+'</script>',html)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
  pg=browser.new_page(viewport={'width':1440,'height':1000});pg.set_default_timeout(10000);pg.on('pageerror',lambda e:errors.append(str(e)));pg.on('dialog',lambda d:d.accept());pg.expose_function('backend_request',bridge)
  pg.evaluate("""() => {window.fetch=async (url,options={})=>{let r=await window.backend_request(url,options);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}""")
  def ready():pg.wait_for_function("document.querySelector('#content')&&!document.querySelector('#content').dataset.motion&&!document.querySelector('#content').hasAttribute('aria-busy')")
  def nav(key,title):pg.locator(f'[data-page="{key}"]').click();pg.wait_for_selector(f'#content h1:has-text("{title}")');ready()
  def shot(name):pg.screenshot(path=str(out/name),animations='allow')
  # Prepare two independent open orders through the actual API; use cashier in browser.
  seed=TestClient(app)
  def post(path,data):
   r=seed.post('/api/'+path,json=data);assert r.status_code==200,r.text;return r.json()
  post('login',{'username':'admin','password':'Soft@123'})
  a=post('save-order',{'table':3,'items':[{'id':1,'qty':2,'served':2,'note':'Ít cay'},{'id':2,'qty':1,'served':0}]})['id']
  post('menu',{'id':1,'name':'Bún Thái hải sản','category':1,'price':60000,'active':1,'description':'Tôm, mực, bún'})
  b=post('save-order',{'table':4,'items':[{'id':1,'qty':1,'served':0,'note':'Không cay'},{'id':2,'qty':2,'served':1}]})['id']
  pg.set_content(html);pg.locator('#f-username').fill('thungan');pg.locator('#f-password').fill('Soft@123');pg.get_by_role('button',name='Đăng nhập',exact=True).click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready()
  check('Thu ngân có nút gộp bàn',pg.locator('#merge-toggle').is_visible())
  pg.locator('[data-table-id="1"]').click();pg.get_by_role('button',name='Đặt bàn',exact=True).click();pg.locator('#f-name').fill('Khách thử');pg.get_by_role('button',name='Xác nhận đặt bàn').click();pg.wait_for_function("document.querySelector('[data-table-id=\"1\"]')?.classList.contains('reserved')");ready();check('Thu ngân đặt bàn được',pg.locator('[data-table-id="1"]').evaluate('e=>e.classList.contains("reserved")'));shot('26-thu-ngan-dat-ban.png')
  pg.locator('[data-table-id="1"]').click();pg.get_by_role('button',name='Hủy đặt bàn',exact=True).click();pg.wait_for_function("document.querySelector('[data-table-id=\"1\"]')?.classList.contains('empty')");ready();check('Thu ngân hủy đặt bàn được',pg.locator('[data-table-id="1"]').evaluate('e=>e.classList.contains("empty")'))
  pg.locator('#merge-toggle').click();pg.wait_for_selector('#merge-selection:visible');pg.locator('#merge-guests').fill('10');pg.locator('[data-table-id="3"]').click();pg.locator('[data-table-id="4"]').click();pg.locator('#merge-primary').select_option('4');check('Chọn được hai bàn đang phục vụ, bàn chính tự chỉ định',pg.locator('.merge-picked').count()==2 and pg.locator('#merge-primary').input_value()=='4');shot('27-chon-gop-order.png')
  check('Hiển thị hai order và tổng tạm tính 245.000', '2 order' in pg.locator('#merge-summary').inner_text() and '245.000' in pg.locator('#merge-summary').inner_text())
  pg.locator('#merge-submit').click();pg.wait_for_selector('#modal-title:has-text("Xác nhận hợp nhất order")');check('Hiển thị xác nhận trước khi hợp nhất',pg.locator('#modal').is_visible());shot('28-xac-nhan-hop-nhat.png')
  pg.get_by_role('button',name='Xác nhận hợp nhất',exact=True).click();pg.wait_for_selector('#dish-search');ready();check('Mở order chung trên bàn chính', 'Bàn 03 + Bàn 04' in pg.locator('#content h1').inner_text());lines=pg.locator('#cart .line');check('Ba dòng giữ nguyên hai giá bún, cộng dồn trà',lines.count()==3 and '245.000' in pg.locator('#order-summary').inner_text());check('Màu trạng thái phục vụ còn nguyên',pg.locator('[data-status="complete"]').count()==1 and pg.locator('[data-status="partial"]').count()==1 and pg.locator('[data-status="waiting"]').count()==1)
  pg.locator('#serving-focus').click();pg.wait_for_timeout(450);shot('29-order-hop-nhat.png');check('Mã dòng món trên DOM không trùng',len(set(lines.evaluate_all('es=>es.map(e=>e.dataset.itemId)')))==3)
  pg.locator('#cart .line[data-status=waiting]').locator('.serving-all').click();pg.get_by_role('button',name='Lưu cập nhật',exact=True).click();pg.wait_for_function("document.querySelector('#serving-save-state')?.textContent==='Đã lưu'");check('Lưu trạng thái từng dòng món sau gộp',pg.locator('[data-status="complete"]').count()==2)
  pg.get_by_role('button',name='Về sơ đồ bàn',exact=True).click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready();check('Bàn phụ hiển thị đã gộp','Đã gộp' in pg.locator('[data-table-id="3"]').inner_text());pg.locator('[data-table-id="3"]').click();pg.wait_for_selector('#dish-search');ready();check('Mở bàn phụ vẫn đúng order chung',pg.locator('#cart .line').count()==3 and pg.locator('[data-status="complete"]').count()==2)
  pg.get_by_role('button',name='Thanh toán',exact=True).click();pg.get_by_role('button',name='Xác nhận thanh toán').click();pg.wait_for_selector('#modal-title:has-text("Hóa đơn #")');check('Hóa đơn chung đủ tiền và tên bàn','245.000' in pg.locator('.receipt').inner_text() and 'Bàn 03 + Bàn 04' in pg.locator('.receipt').inner_text());shot('30-hoa-don-hop-nhat.png');pg.locator('#modal button[aria-label="Đóng"]').click();ready();nav('tables','Sơ đồ bàn ăn');check('Thanh toán giải phóng cả hai bàn',pg.locator('[data-table-id="3"]').evaluate('e=>e.classList.contains("empty")') and pg.locator('[data-table-id="4"]').evaluate('e=>e.classList.contains("empty")'));check('Không lỗi JavaScript',not errors);browser.close()
 (root/'docs'/'test-merge-orders-ui.json').write_text(json.dumps(dict(passed=len(results),checks=results,method='Chromium + ASGI TestClient; CSDL tạm; giờ 12:00'),ensure_ascii=False,indent=2),encoding='utf8')

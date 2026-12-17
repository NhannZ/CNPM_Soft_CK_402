"""Chromium: giao diện thật, API qua cầu nối ASGI, dữ liệu tạm."""
import os,sys,tempfile,json,re
from pathlib import Path
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'ui.db')
 from app import app
 from db import init,local_now
 import services
 services.shop_now=lambda:local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 init();client=TestClient(app);results=[];errors=[]
 def check(name,b):
  assert b,name
  results.append(name);print('PASS',name,flush=True)
 def bridge(url,options):
  r=client.request(options.get('method','GET'),url,content=options.get('body'),headers={'Content-Type':'application/json'});return {'status':r.status_code,'body':r.text}
 html=(root/'static/index.html').read_text();html=re.sub(r'<link rel="stylesheet" href="/static/([^"?]+)(?:\?[^" ]+)?">',lambda m:'<style>'+(root/'static'/m[1]).read_text()+'</style>',html);html=re.sub(r'<script src="/static/([^"?]+)(?:\?[^" ]+)?" defer></script>',lambda m:'<script>'+(root/'static'/m[1]).read_text()+'</script>',html)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);pg=browser.new_page(viewport={'width':1440,'height':1000});pg.set_default_timeout(12000);pg.on('pageerror',lambda e:errors.append(str(e)));pg.on('dialog',lambda d:d.accept());pg.expose_function('backend_request',bridge);pg.evaluate("""() => {window.fetch=async (url,options={})=>{let r=await window.backend_request(url,options);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}""")
  def ready():pg.wait_for_function("document.querySelector('#content')&&!document.querySelector('#content').dataset.motion&&!document.querySelector('#content').hasAttribute('aria-busy')")
  def nav(key,title):pg.locator(f'[data-page="{key}"]').click();pg.wait_for_selector(f'#content h1:has-text("{title}")');ready()
  def shot(n):pg.screenshot(path=str(root/'docs'/'giao_dien'/n),animations='disabled')
  def post(p,d):
   r=client.post('/api/'+p,json=d);assert r.status_code==200,r.text;return r.json()
  pg.set_content(html);pg.locator('#f-username').fill('admin');pg.locator('#f-password').fill('Soft@123');pg.get_by_role('button',name='Đăng nhập',exact=True).click();pg.wait_for_selector('#content h1:has-text("Tổng quan")');ready();nav('menu','Quản lý thực đơn')
  pg.get_by_role('button',name='Thêm món',exact=True).click();pg.locator('#f-name').fill('Nước cam thử');pg.locator('#f-category').select_option('2');pg.locator('#f-price').fill('20000');pg.locator('#prepared-toggle').check();pg.locator('[name=unit]').select_option('ml');pg.locator('[name=initial]').fill('3000');pg.locator('[name=usage]').fill('250');pg.locator('[name=minimum]').fill('500');pg.locator('[name=cost]').fill('10');check('Biểu mẫu tồn món có 15 đơn vị, tên tự gợi ý',pg.locator('[name=unit] option').count()==15 and 'Nước cam thử' in pg.locator('[name=stock_name]').input_value());shot('31-them-mon-ton-kho.png');pg.get_by_role('button',name='Lưu',exact=True).click();pg.wait_for_selector('#food-list tr:has-text("Nước cam thử")');ready();check('Món mới có 12 suất khả dụng', '12 suất' in pg.locator('#food-list tr:has-text("Nước cam thử")').inner_text());shot('32-thuc-don-kha-dung.png')
  nav('stock','Kho nguyên liệu');row=pg.locator('#stock-list tr:has-text("Nước cam thử")');check('Tồn kho 3000 ml hiển thị đúng', 'ml' in row.inner_text() and '3.000' in row.inner_text());row.get_by_role('button',name='Nhập kho',exact=True).click();pg.locator('#f-qty').fill('500');pg.locator('#f-reason').fill('Nhập thêm nước cam');pg.get_by_role('button',name='Lưu phiếu nhập').click();pg.wait_for_function("Array.from(document.querySelectorAll('#stock-list tr')).some(r=>r.textContent.includes('Nước cam thử')&&r.textContent.includes('3.500'))");ready();check('Nút nhập kho trực tiếp cập nhật tồn', '3.500' in pg.locator('#stock-list tr:has-text("Nước cam thử")').inner_text());nav('menu','Quản lý thực đơn');check('Khả dụng sau nhập kho thành 14 suất','14 suất' in pg.locator('#food-list tr:has-text("Nước cam thử")').inner_text())
  pg.get_by_role('button',name='Thêm món',exact=True).click();pg.locator('#f-name').fill('Món chưa công thức');pg.locator('#f-price').fill('10000');pg.get_by_role('button',name='Lưu',exact=True).click();pg.wait_for_selector('#food-list tr:has-text("Món chưa công thức")');ready();row=pg.locator('#food-list tr:has-text("Món chưa công thức")');check('Hiện lý do 0 suất và nút thiết lập tồn','Chưa có định lượng' in row.inner_text());row.get_by_role('button',name='Thiết lập tồn').click();pg.locator('[name=initial]').fill('10');pg.get_by_role('button',name='Lưu tồn và định lượng').click();pg.wait_for_function("Array.from(document.querySelectorAll('#food-list tr')).some(r=>r.textContent.includes('Món chưa công thức')&&r.textContent.includes('10 suất'))");ready();check('Thiết lập tồn cho món cũ thành công','10 suất' in pg.locator('#food-list tr:has-text("Món chưa công thức")').inner_text())
  nav('stock','Kho nguyên liệu');pg.get_by_role('button',name='Thêm nguyên liệu',exact=True).click();pg.locator('#f-name').fill('Chè theo phần thử');pg.locator('#f-unit').select_option('phan');pg.locator('#f-initial').fill('15');pg.get_by_role('button',name='Lưu',exact=True).click();pg.wait_for_selector('#stock-list tr:has-text("Chè theo phần thử")');ready();check('Thêm nguyên liệu có tồn đầu theo phần','15' in pg.locator('#stock-list tr:has-text("Chè theo phần thử")').inner_text())
  # Prepare one paid invoice by API, then backdate only the test fixture.
  m=next(x for x in client.get('/api/menu').json() if x['TenMon']=='Nước cam thử');oid=post('save-order',{'table':1,'items':[{'id':m['MaMon'],'qty':2,'served':0}]})['id'];o=client.get(f'/api/order?id={oid}').json();post('pay',{'id':oid,'version':o['PhienBan'],'method':'cash','cash':40000,'expected_total':40000});from db import connect
  with connect() as c:c.execute("UPDATE HOA_DON SET NgayLap='2025-01-01T12:00:00'")
  nav('invoices','Lịch sử hóa đơn');check('Mặc định tất cả hóa đơn, bao gồm ngày cũ', '1 / 1 hóa đơn' in pg.locator('#content').inner_text() and '2025-01-01' in pg.locator('#invoices-list').inner_text());shot('33-lich-su-hoa-don.png');pg.get_by_role('button',name='Hôm nay',exact=True).click();pg.wait_for_function("document.querySelector('#content')?.textContent.includes('0 / 1 hóa đơn')");ready();check('Lọc hôm nay không làm mất hóa đơn trong CSDL','0 / 1 hóa đơn' in pg.locator('#content').inner_text());pg.get_by_role('button',name='Tất cả',exact=True).click();pg.wait_for_function("document.querySelector('#content')?.textContent.includes('1 / 1 hóa đơn')");ready();check('Tất cả khôi phục lịch sử','2025-01-01' in pg.locator('#invoices-list').inner_text());check('Không lỗi JavaScript',not errors);browser.close()
 (root/'docs'/'test-stock-history-ui.json').write_text(json.dumps({'passed':len(results),'checks':results},ensure_ascii=False,indent=2),encoding='utf8')

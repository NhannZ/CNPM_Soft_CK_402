"""Kiểm tra màn hình sau chuyển đổi CSDL cũ bằng Chromium và ASGI TestClient."""
import os,sys,tempfile,json,re
from pathlib import Path
from contextlib import closing
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'ui.db')
 from app import app
 import db,services
 services.shop_now=lambda:db.local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 db.init()
 with closing(db.connect()) as c,c:
  c.execute("UPDATE NGUYEN_LIEU SET MaDVT='kg',SoLuongTon=5000,TonToiThieu=1500 WHERE MaNL=9")
  c.execute('UPDATE DINH_LUONG_MON SET SoLuongDung=200 WHERE MaMon=6 AND MaNL=9')
  c.execute("UPDATE NGUYEN_LIEU SET MaDVT='l',SoLuongTon=15000,TonToiThieu=2000 WHERE MaNL=4")
  c.execute('UPDATE DINH_LUONG_MON SET SoLuongDung=250 WHERE MaMon=2 AND MaNL=4')
  c.execute("UPDATE NGUYEN_LIEU SET MaDVT='cai' WHERE MaNL=8")
 db.init();client=TestClient(app);results=[];errors=[]
 def check(name,b):assert b,name;results.append(name);print('PASS',name,flush=True)
 def bridge(url,options):
  r=client.request(options.get('method','GET'),url,content=options.get('body'),headers={'Content-Type':'application/json'});return {'status':r.status_code,'body':r.text}
 html=(ROOT/'static/index.html').read_text();html=re.sub(r'<link rel="stylesheet" href="/static/([^"?]+)(?:\?[^" ]+)?">',lambda m:'<style>'+(ROOT/'static'/m[1]).read_text()+'</style>',html);html=re.sub(r'<script src="/static/([^"?]+)(?:\?[^" ]+)?" defer></script>',lambda m:'<script>'+(ROOT/'static'/m[1]).read_text()+'</script>',html)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);pg=browser.new_page(viewport={'width':1440,'height':950});pg.set_default_timeout(15000);pg.on('pageerror',lambda e:errors.append(str(e)));pg.expose_function('backend_request',bridge);pg.evaluate("""() => {window.fetch=async (url,options={})=>{let r=await window.backend_request(url,options);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}""")
  def ready():pg.wait_for_function("document.querySelector('#content')&&!document.querySelector('#content').dataset.motion&&!document.querySelector('#content').hasAttribute('aria-busy')")
  def nav(key,title):pg.locator(f'[data-page="{key}"]').click();pg.wait_for_selector(f'#content h1:has-text("{title}")');ready()
  def choose(mid,unit,value):
   pg.locator('#recipe-menu').select_option(str(mid));pg.wait_for_function("v=>document.querySelector('.rec-id option:checked')?.textContent.includes(v)",arg=unit);check('Định lượng '+unit+' hiển thị đúng',pg.locator('.rec-qty').input_value()==value and pg.locator('.recipe-unit-hint').inner_text()==unit.strip('()'))
  pg.set_content(html);pg.locator('#f-username').fill('admin');pg.locator('#f-password').fill('Soft@123');pg.get_by_role('button',name='Đăng nhập',exact=True).click();pg.wait_for_selector('#content h1:has-text("Tổng quan")');ready();nav('recipes','Định lượng món ăn')
  choose(6,'(phần)','1');pg.screenshot(path=str(ROOT/'docs/giao_dien/34-dinh-luong-che.png'),animations='disabled');choose(2,'(ml)','250');choose(5,'(chai)','1')
  check('Không có nguyên liệu lưu lịch sử trong danh sách định lượng','Đã đổi ĐVT' not in pg.locator('.rec-id').inner_text())
  nav('stock','Kho nguyên liệu');check('Kho hiển thị 25 phần chè', '25' in pg.locator('#stock-list tr:has-text("Chè khúc bạch")').inner_text());check('Ẩn mã cũ mặc định','Đã đổi ĐVT' not in pg.locator('#stock-list').inner_text());pg.screenshot(path=str(ROOT/'docs/giao_dien/35-kho-don-vi.png'),animations='disabled')
  pg.locator('#archived-units').check();check('Có thể tra cứu mã cũ khi bật bộ lọc','Đã đổi ĐVT' in pg.locator('#stock-list').inner_text());pg.locator('#archived-units').uncheck()
  pg.locator('#stock-list tr:has-text("Tôm tươi")').get_by_role('button',name='Đổi ĐVT').click();pg.locator('#f-unit').select_option('g');check('Tự tính hệ số kg sang g',pg.locator('#f-ratio').input_value()=='0.001' and '10.500' in pg.locator('#unit-preview').inner_text());pg.screenshot(path=str(ROOT/'docs/giao_dien/36-doi-don-vi.png'),animations='disabled');pg.get_by_role('button',name='Xác nhận đổi đơn vị').click();pg.wait_for_function("Array.from(document.querySelectorAll('#stock-list tr')).some(r=>r.cells[0]?.textContent==='Tôm tươi'&&r.cells[1]?.textContent==='g')");ready();check('Đổi đơn vị thật từ giao diện, tồn 10.500 g','10.500' in pg.locator('#stock-list tr:has-text("Tôm tươi")').inner_text());check('Không lỗi JavaScript',not errors);browser.close()
 (ROOT/'docs'/'test-unit-conversion-ui.json').write_text(json.dumps({'passed':len(results),'checks':results},ensure_ascii=False,indent=2),encoding='utf8');print('Kết quả:',len(results),'/',len(results))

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
  pg=browser.new_page(viewport={'width':1440,'height':1000});pg.on('pageerror',lambda e:errors.append(str(e)));pg.on('dialog',lambda d:d.accept());pg.expose_function('backend_request',bridge)
  pg.evaluate("""() => {window.fetch=async (url,options={})=>{let r=await window.backend_request(url,options);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}""")
  def ready():pg.wait_for_function("document.querySelector('#content')&&!document.querySelector('#content').dataset.motion&&!document.querySelector('#content').hasAttribute('aria-busy')")
  def nav(key,title):pg.locator(f'[data-page="{key}"]').click();pg.wait_for_selector(f'#content h1:has-text("{title}")');ready()
  def shot(name):pg.screenshot(path=str(out/name),animations='allow')
  pg.set_content(html);shot('00-dang-nhap.png');pg.locator('#f-password').fill('Soft@123');pg.get_by_role('button',name='Đăng nhập',exact=True).click();pg.wait_for_selector('#content h1:has-text("Tổng quan")');ready();shot('01-tong-quan.png')
  nav('tables','Sơ đồ bàn ăn')
  pg.locator('#merge-toggle').click();pg.wait_for_selector('#merge-selection:visible');pg.locator('#merge-guests').fill('10')
  pg.locator('[data-table-id="3"]').click();pg.locator('[data-table-id="4"]').click();check('Chọn 2 bàn trên mặt bằng và cộng 10 chỗ',pg.locator('#merge-capacity').inner_text()=='10 chỗ' and pg.locator('.merge-picked').count()==2);shot('20-chon-ban-gop.png')
  pg.locator('#merge-guests').fill('11');check('Vượt sức chứa không xác nhận được',pg.locator('#merge-submit').is_disabled());pg.locator('#merge-guests').fill('10');pg.locator('#merge-submit').click();pg.wait_for_selector('#modal-title:has-text("Bàn 03 + Bàn 04")');ready();check('Cả hai bàn có mã nhóm chung',pg.locator('.floor-table.joined').count()==2);shot('21-nhom-ban.png')
  pg.get_by_role('button',name='Tạo order',exact=True).click();pg.wait_for_selector('#dish-search');ready();check('Tên order hiển thị cả hai bàn','Bàn 03 + Bàn 04' in pg.locator('#content h1').inner_text());pg.locator('.dish').first.click();pg.get_by_role('button',name='Gửi order',exact=True).click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready();check('Hai bàn vẫn cùng nhóm sau khi tạo order',pg.locator('.floor-table.joined').count()==2)
  pg.locator('[data-table-id="4"]').click();pg.wait_for_selector('#dish-search');ready();check('Chọn bàn phụ mở đúng order chung',pg.locator('#cart .line').count()==1 and 'Bàn 03 + Bàn 04' in pg.locator('#content h1').inner_text());shot('22-order-chung.png')
  pg.get_by_role('button',name='Thanh toán',exact=True).click();pg.get_by_role('button',name='Xác nhận thanh toán').click();pg.wait_for_selector('#modal-title:has-text("Hóa đơn #")');check('Hóa đơn hiển thị cả hai bàn','Bàn 03 + Bàn 04' in pg.locator('.receipt').inner_text());shot('23-hoa-don-nhom.png');pg.locator('#modal button[aria-label="Đóng"]').click();ready();nav('tables','Sơ đồ bàn ăn');check('Thanh toán trả cả hai bàn',pg.locator('.floor-table.joined').count()==0 and pg.locator('[data-table-id="3"]').evaluate('n=>n.classList.contains("empty")') and pg.locator('[data-table-id="4"]').evaluate('n=>n.classList.contains("empty")'))
  pg.locator('#merge-toggle').click();pg.wait_for_selector('#merge-selection:visible');pg.locator('#merge-guests').fill('8');pg.locator('[data-table-id="1"]').click();pg.locator('[data-table-id="2"]').click();pg.locator('#merge-submit').click();pg.wait_for_selector('#modal-title:has-text("Bàn 01 + Bàn 02")');ready();pg.get_by_role('button',name='Tách nhóm bàn',exact=True).click();pg.locator('#f-reason').fill('Khách đổi kế hoạch');pg.get_by_role('button',name='Xác nhận tách nhóm').click();pg.wait_for_function("document.querySelectorAll('.floor-table.joined').length===0 && document.querySelectorAll('.floor-table').length===8");ready();check('Tách nhóm chưa gọi món trả lại bàn',pg.locator('.floor-table.joined').count()==0)
  check('Không lỗi JavaScript',not errors);browser.close()
 (root/'docs'/'test-merge-ui.json').write_text(json.dumps(dict(passed=len(results),checks=results,method='Chromium + ASGI TestClient; cơ sở dữ liệu tạm; đồng hồ 12:00'),ensure_ascii=False,indent=2),encoding='utf8')

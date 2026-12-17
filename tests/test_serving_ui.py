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
  pg.set_content(html);pg.locator('#f-password').fill('Soft@123');pg.get_by_role('button',name='Đăng nhập',exact=True).click();pg.wait_for_selector('#content h1:has-text("Tổng quan")');ready()
  nav('tables','Sơ đồ bàn ăn');pg.locator('[data-table-id="2"]').click();pg.get_by_role('button',name='Tạo order',exact=True).click();pg.wait_for_selector('#dish-search');ready()
  dishes=pg.locator('.dish:not([disabled])');assert dishes.count()>=4
  for i in range(4):dishes.nth(i).click();dishes.nth(i).click()
  check('Order nháp chưa thể xác nhận phục vụ',pg.locator('.serving-all:disabled').count()==4 and pg.locator('#cart .line').count()==4)
  pg.get_by_role('button',name='Gửi order',exact=True).click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready()
  pg.locator('[data-table-id="2"]').click();pg.wait_for_selector('#dish-search');ready();lines=pg.locator('#cart .line');check('Bốn món mới đều chưa lên',pg.locator('[data-status="waiting"]').count()==4)
  lines.nth(0).locator('.serving-all').click();lines.nth(1).locator('.serving-all').click();lines.nth(2).locator('.serving-plus').click()
  check('Hai món xanh, một vàng, một chưa lên',pg.locator('[data-status="complete"]').count()==2 and pg.locator('[data-status="partial"]').count()==1 and pg.locator('[data-status="waiting"]').count()==1)
  check('Tiến độ 5/8 phần và 2/4 món',pg.locator('#serving-portions').inner_text()=='5/8 phần đã lên' and '2/4' in pg.locator('#serving-count').inner_text())
  check('Nháp có chỉ báo chưa lưu',pg.locator('#serving-save-state').inner_text()=='Chưa lưu')
  lines.nth(2).locator('.serving-undo').click();check('Hoàn tác nháp đổi trạng thái',pg.locator('[data-status="waiting"]').count()==2);lines.nth(2).locator('.serving-plus').click()
  pg.wait_for_timeout(450);check('Màu nền thực sự khác nhau',len(set(lines.nth(i).evaluate('e=>getComputedStyle(e).backgroundColor') for i in [0,2,3]))==3)
  pg.get_by_role('button',name='Lưu cập nhật',exact=True).click();pg.wait_for_function("document.querySelector('#serving-save-state')?.textContent==='Đã lưu'");check('Sau lưu vẫn ở phiếu gọi món và giữ trạng thái',pg.locator('#dish-search').is_visible() and pg.locator('[data-status="complete"]').count()==2)
  pg.locator('#serving-focus').click();check('Chế độ phục vụ mở rộng danh sách và giữ tiến độ',pg.locator('.order-layout').evaluate('e=>e.classList.contains("serving-focus")') and pg.locator('#cart .line').count()==4 and not pg.locator('#dish-search').is_visible());pg.locator('#main').evaluate('e=>e.scrollTop=0');pg.wait_for_timeout(400);shot('24-tien-do-phuc-vu.png');pg.locator('#serving-focus').click();check('Quay lại gọi món không mất trạng thái',pg.locator('#dish-search').is_visible() and pg.locator('[data-status=complete]').count()==2)
  lines.nth(0).locator('.serving-correct').click();pg.locator('#f-served').fill('1');pg.locator('#f-reason').fill('Bấm nhầm một phần');pg.get_by_role('button',name='Xác nhận sửa').click();pg.wait_for_function("document.querySelector('#cart .line')?.dataset.status==='partial' && !document.querySelector('#modal').open");check('Sửa xác nhận đã lưu đổi xanh thành vàng',lines.nth(0).get_attribute('data-status')=='partial')
  pg.get_by_role('button',name='Về sơ đồ bàn',exact=True).click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready();pg.locator('[data-table-id="2"]').click();pg.wait_for_selector('#dish-search');ready();check('Mở lại order giữ trạng thái từ CSDL',pg.locator('[data-status="partial"]').count()==2 and pg.locator('[data-status="complete"]').count()==1)
  for i in [0,2,3]:lines.nth(i).locator('.serving-all').click()
  pg.get_by_role('button',name='Lưu cập nhật',exact=True).click();pg.wait_for_function("document.querySelector('#serving-save-state')?.textContent==='Đã lưu'");check('Hoàn tất toàn bộ order',pg.locator('#serving-overview').evaluate('e=>e.classList.contains("all-served")') and pg.locator('#serving-percent').inner_text()=='100%');pg.locator('#serving-focus').click();pg.locator('#main').evaluate('e=>e.scrollTop=0');pg.wait_for_timeout(400);shot('25-hoan-tat-phuc-vu.png')
  pg.get_by_role('button',name='Thanh toán',exact=True).click();pg.get_by_role('button',name='Xác nhận thanh toán').click();pg.wait_for_selector('#modal-title:has-text("Hóa đơn #")');check('Thanh toán vẫn hoạt động',pg.locator('.receipt').is_visible());check('Không lỗi JavaScript',not errors);browser.close()
 (root/'docs'/'test-serving-ui.json').write_text(json.dumps(dict(passed=len(results),checks=results,method='Chromium + ASGI TestClient; cơ sở dữ liệu tạm; giờ nhận món 12:00'),ensure_ascii=False,indent=2),encoding='utf8')

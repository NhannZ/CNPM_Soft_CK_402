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
  check('Trạng thái giờ mở ở thanh tiêu đề',pg.locator('#shop-status').get_attribute('data-state')=='open')
  # capture a real transition, not a standalone demo
  pg.locator('[data-page="tables"]').click();pg.wait_for_selector('#content[data-motion="leaving"]');check('Trang cũ đang rời và chưa bị thay',pg.locator('#content h1').inner_text()=='Tổng quan');shot('02-chuyen-canh-roi.png')
  pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');shot('03-chuyen-canh-vao.png');ready();shot('04-mat-bang-tret.png')
  check('Tầng trệt có 8 bàn đúng dữ liệu và kiến trúc HTML',pg.locator('.floor-table').count()==8 and pg.locator('.room-kitchen').count()==1 and pg.locator('.room-aisle').count()==1)
  table=pg.locator('[data-table-id="1"]');table.hover();pg.wait_for_timeout(400);check('Hover bàn thực sự thay đổi transform',table.evaluate('n=>getComputedStyle(n).transform')!='none');shot('05-hover-ban.png')
  pg.locator('[data-zone="Tầng 1"]').click();pg.wait_for_timeout(500);check('Tầng 1 có 4 bàn, vẫn cùng API',pg.locator('.floor-table').count()==4 and pg.locator('[data-table-id="9"]').count()==1);shot('06-mat-bang-tang-1.png')
  pg.locator('#capacity').select_option('6');check('Lọc sức chứa giữ nguyên vị trí và làm mờ bàn không phù hợp',pg.locator('.floor-table').count()==4 and pg.locator('.floor-table:disabled').count()==2);pg.locator('#capacity').select_option('0')
  pg.locator('[data-zone="Tầng trệt"]').click();pg.wait_for_timeout(500);pg.locator('[data-table-id="1"]').click();pg.get_by_role('button',name='Tạo order',exact=True).click();pg.wait_for_selector('#dish-search');ready();pg.locator('.dish').first.click();check('Chọn món cập nhật tổng tiền',pg.locator('#cart .line').count()==1 and '55.000' in pg.locator('#order-summary').inner_text());shot('07-goi-mon.png');pg.get_by_role('button',name='Gửi order',exact=True).click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready();check('Bàn đổi trạng thái đang phục vụ',pg.locator('[data-table-id="1"]').evaluate('n=>n.classList.contains("busy")'))
  nav('hours','Giờ hoạt động');shot('08-gio-hoat-dong.png');pg.locator('#lead').select_option('60');pg.get_by_role('button',name='Lưu giờ hoạt động').click();pg.wait_for_function("document.querySelector('#hours-cutoff')?.textContent==='21:00'");ready();check('Thay đổi 60 phút từ giao diện',pg.locator('#hours-cutoff').inner_text()=='21:00');pg.get_by_role('button',name='Đóng quán ngay').click();pg.wait_for_function("document.querySelector('#shop-status').dataset.state==='closed'");ready();shot('09-da-dong-cua.png');check('Đóng thủ công hiển thị trạng thái',pg.locator('#hours-label').inner_text()=='Đã đóng cửa')
  nav('tables','Sơ đồ bàn ăn');pg.locator('[data-table-id="2"]').click();check('Bàn trống không có nút tạo order khi đóng',pg.get_by_role('button',name='Tạo order',exact=True).count()==0);pg.locator('#modal button[aria-label="Đóng"]').click();pg.locator('[data-table-id="1"]').click();pg.wait_for_selector('#dish-search');ready();check('Order đang mở vẫn xem được nhưng không thêm món',pg.locator('.dish:enabled').count()==0);pg.get_by_role('button',name='Thanh toán',exact=True).click();pg.locator('#f-method').select_option('transfer');check('Chuyển khoản có checkbox xác nhận bắt buộc',pg.locator('#transfer-confirmed').is_visible() and pg.locator('#transfer-confirmed').evaluate('n=>n.required'));pg.locator('#transfer-confirmed').check();pg.get_by_role('button',name='Xác nhận thanh toán').click();pg.wait_for_selector('#modal-title:has-text("Hóa đơn #")');check('Thanh toán và hóa đơn vẫn hoạt động sau đóng quán',True);shot('10-hoa-don.png');pg.locator('#modal button[aria-label="Đóng"]').click();ready();
  pg.set_viewport_size({'width':1100,'height':570});nav('params','Tham số hệ thống');navloc=pg.locator('#navigation');navloc.evaluate('n=>n.scrollTop=n.scrollHeight');before=navloc.evaluate('n=>n.scrollTop');nav('logs','Nhật ký giao dịch');after=navloc.evaluate('n=>n.scrollTop');check(f'Sidebar giữ vị trí cuộn {before}px → {after}px',before>0 and abs(before-after)<=2)
  pg.set_viewport_size({'width':390,'height':844});pg.locator('.mobile-menu').click();pg.locator('[data-page="tables"]').click();pg.wait_for_selector('#content h1:has-text("Sơ đồ bàn ăn")');ready();check('Mặt bằng cuộn độc lập trên màn hình nhỏ',pg.locator('.floor-scroll').evaluate('n=>n.scrollWidth>n.clientWidth') and pg.evaluate('document.documentElement.scrollWidth<=window.innerWidth'));shot('11-mobile.png')
  pg.set_viewport_size({'width':1440,'height':1000});
  for key,title in [('search','Tra cứu'),('menu','Quản lý thực đơn'),('vouchers','Quản lý khuyến mãi'),('stock','Kho nguyên liệu'),('recipes','Định lượng'),('movements','Phiếu kho'),('reports','Báo cáo'),('users','Tài khoản')]:
   nav(key,title);shot(f'12-{key}.png')
  check('Mở được 8 màn hình tra cứu/quản lý bổ sung',True)
  check('Không lỗi JavaScript',not errors);browser.close()
 (root/'docs'/'test-experience.json').write_text(json.dumps(dict(passed=len(results),checks=results,method='Chromium + ASGI TestClient, cơ sở dữ liệu tạm; đồng hồ nghiệp vụ 12:00'),ensure_ascii=False,indent=2),encoding='utf8')

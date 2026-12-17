import os,tempfile,sys,json,concurrent.futures
from pathlib import Path
from datetime import date,timedelta,datetime
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from fastapi.testclient import TestClient
results=[]
def test(id,name,data,want,fn):
 try:ok,actual=fn(); state='PASS' if ok else 'FAIL'
 except Exception as e:state='FAIL';actual=str(e)
 results.append(dict(id=id,name=name,data=data,expected=want,actual=actual,result=state));print(id,state,actual)
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'test.db')
 from app import app
 from db import init,local_now
 import services
 services.shop_now=lambda: local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 init();a,w,k,s,k2=[TestClient(app) for _ in range(5)]
 for c,u in zip((a,w,k,s,k2),('admin','phucvu','thungan','kho','thungan')):assert c.post('/api/login',json={'username':u,'password':'Soft@123'}).status_code==200
 def post(c,p,d):return c.post('/api/'+p,json=d)
 def get(c,p):return c.get('/api/'+p)
 def order(table,qty=1):return post(w,'save-order',{'table':table,'items':[{'id':1,'qty':qty,'served':0}]}).json()['id']
 def v(code='FIXED',typ='AMOUNT',value=10000,start=str(date.today()-timedelta(days=1)),end=str(date.today()+timedelta(days=1)),active=1):return dict(code=code,name=code,type=typ,value=value,start=start,end=end,minimum=0,active=active)
 def chk(r,status=200):assert r.status_code==status,(r.status_code,r.text);return r.json()
 def result(b,t):return bool(b),str(t)
 oid=order(1)
 def exact():
  h=chk(post(k,'pay',{'id':oid,'version':2,'expected_total':55000,'method':'cash','cash':55000}))['id'];bill=chk(get(k,f'bill?id={h}'));return result(bill['TienThua']==0,f'Hóa đơn {h}; tiền thừa {bill["TienThua"]}')
 test('BS01','Thanh toán vừa đủ','1 bún 55.000; tiền mặt 55.000','Tiền thừa 0',exact)
 oid2=order(2); oid3=order(3)
 def mixed():
  chk(post(w,'cancel-order',{'id':oid3,'version':2,'reason':'Khách hủy'})); r=chk(get(a,'report'));return result(r['revenue']==55000 and r['count']==1,f"{r['count']} hóa đơn; {r['revenue']} đồng")
 test('BS02','Báo cáo với order mở/hủy','1 paid; 1 open; 1 cancelled','Chỉ tính 55.000 đồng, 1 hóa đơn',mixed)
 test('BS03','Không có hóa đơn trong khoảng ngày','2000-01-01 đến 2000-01-02','Danh sách rỗng',lambda:result(chk(get(k,'invoices?start=2000-01-01&end=2000-01-02'))==[],'[]'))
 def fixed():
  chk(post(a,'voucher',v()));r=chk(get(k,f'quote?id={oid2}&voucher=FIXED'));return result(r['total']==45000,r)
 test('BS04','Voucher cố định','55.000; giảm 10.000','45.000 đồng',fixed)
 def expired():
  chk(post(a,'voucher',v('EXPIRED',end=str(date.today()-timedelta(days=1)))));r=get(k,f'quote?id={oid2}&voucher=EXPIRED');return result(r.status_code==400,r.text)
 test('BS05','Voucher hết hạn','Mã EXPIRED hết hạn hôm qua','Từ chối',expired)
 def vat():
  chk(post(a,'params',{'key':'TS_VAT','value':'8'}));r=chk(get(k,f'quote?id={oid2}&voucher=FIXED'));chk(post(a,'params',{'key':'TS_VAT','value':'0'}));return result(r['total']==48600,r)
 test('BS06','Tính VAT trên tiền sau giảm','55.000; giảm 10.000; VAT 8%','48.600 đồng',vat)
 def transfer():
  h=post(k,'pay',{'id':oid2,'version':2,'expected_total':55000,'method':'transfer'});return result(h.status_code!=200,f'HTTP {h.status_code}; {h.text}')
 test('BS07','API chuyển khoản thiếu xác nhận','Không có trường xác nhận đã nhận tiền','Không tạo hóa đơn nếu thiếu xác nhận riêng',transfer)
 def dupv():
  chk(post(a,'voucher',v('TEST20','PERCENT',20)));r=post(a,'voucher',v('TEST20','PERCENT',50));value=next(x['GiaTriGiam'] for x in chk(get(a,'vouchers')) if x['MaVoucher']=='TEST20');return result(r.status_code!=200 and value==20,f'HTTP {r.status_code}; giá trị {value}%')
 test('BS08','Tạo trùng mã voucher','TEST20=20%, tạo lại 50%','Từ chối tạo mới trùng mã, giữ 20%',dupv)
 def dupcat():
  chk(post(a,'category',{'name':'TestCategory'}));r=post(a,'category',{'name':'testcategory'});return result(r.status_code!=200,f'HTTP {r.status_code}')
 test('BS09','Trùng tên danh mục khác hoa thường','TestCategory, testcategory','Từ chối trùng tên không phân biệt hoa thường',dupcat)
 def vperm():
  r=get(k,'vouchers');return result(r.status_code==403,f'HTTP {r.status_code}')
 test('BS10','Thu ngân xem toàn bộ danh mục voucher','GET /api/vouchers bằng thungan','403 nếu chỉ được tra voucher qua báo giá',vperm)
 def zeroadj():
  before=len(chk(get(s,'movements')));n=chk(get(s,'stock'))[0];r=post(s,'movement',{'type':'adjust','reason':'Không lệch','items':[{'id':n['MaNL'],'qty':n['SoLuongTon']/1000}]});after=len(chk(get(s,'movements')));return result(before==after,f'HTTP {r.status_code}; số phiếu {before} -> {after}')
 test('BS11','Kiểm kê không chênh lệch','Tồn thực tế bằng tồn hệ thống','Không tạo phiếu biến động bằng 0',zeroadj)
 def race():
  o=order(4)
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: codes=list(pool.map(lambda c:post(c,'pay',{'id':o,'version':2,'expected_total':55000,'method':'cash','cash':55000}).status_code,[k,k2]))
  return result(sorted(codes)==[200,409],codes)
 test('BS12','Hai yêu cầu thanh toán đồng thời','2 tài khoản/phiên gửi pay cho cùng order','Một 200, một 409',race)
 def reprint():
  inv=chk(get(k,'invoices'));cnt=len(inv);id=inv[0]['MaHD'];chk(get(k,f'bill?id={id}'));chk(get(k,f'bill?id={id}'));return result(len(chk(get(k,'invoices')))==cnt,f'{cnt} hóa đơn không đổi; chỉ kiểm tra API đọc')
 test('BS13','Đọc lại hóa đơn để in','GET bill hai lần','Không lập hóa đơn mới',reprint)
 def badver():
  o=order(5);r=post(w,'save-order',{'id':o,'table':5,'items':[{'id':1,'qty':2,'served':0}]});return result(r.status_code!=200,f'HTTP {r.status_code} khi thiếu version')
 test('BS14','Chỉnh sửa order thiếu phiên bản','Không gửi version','Từ chối nếu bắt buộc đối soát phiên bản',badver)
(root/'docs').mkdir(exist_ok=True)
(root/'docs'/'test-review-extra.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print('Kết quả:',sum(x['result']=='PASS' for x in results),'/',len(results))
sys.exit(0 if all(x['result']=='PASS' for x in results) else 1)

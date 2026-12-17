"""Kiểm thử tồn món, đơn vị, lịch sử và sao lưu bằng CSDL riêng."""
import os,sys,tempfile,json,sqlite3,subprocess
from pathlib import Path
from datetime import timedelta
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as tmp:
 db=Path(tmp)/'test.db';os.environ['SOFT_DB']=str(db)
 from app import app
 from db import init,connect,local_now
 import services
 from database_tools import backup
 services.shop_now=lambda:local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 init();results=[]
 def call(c,p,d=None,status=200):
  r=c.get('/api/'+p) if d is None else c.post('/api/'+p,json=d);assert r.status_code==status,(p,r.status_code,r.text);return r.json()
 def client(u):
  c=TestClient(app);call(c,'login',{'username':u,'password':'Soft@123'});return c
 a,w,k,s=map(client,['admin','phucvu','thungan','kho'])
 def tc(name,fn):
  fn();results.append(name);print('PASS',name,flush=True)
 def eq(a,b): assert a==b,(a,b)
 def dish(id):return next(m for m in call(a,'menu') if m['MaMon']==id)
 def ing(id):return next(m for m in call(s,'stock') if m['MaNL']==id)
 def base(name):return dict(name=name,category=2,price=20000,active=1,description='')
 def prep(name,unit,initial,usage=1):return dict(stock_name=name,unit=unit,initial=initial,usage=usage,minimum=2,cost=1000)
 def sql(q):
  with closing(connect()) as c:return c.execute(q).fetchone()[0]
 tc('15 đơn vị, có ml, g, ly, chai, phần',lambda:eq(len(call(a,'units')),15))
 tc('Phân quyền kho và thiết lập tồn',lambda:(call(w,'units',status=403),call(s,'prepared-stock',{'id':1,**prep('Sai','ly',1)},403)))
 mid=call(a,'menu',base('Món chưa có công thức'))['id']
 tc('Món chưa có định lượng hiển thị nguyên nhân, 0 suất',lambda:(eq(dish(mid)['available'],0),eq(dish(mid)['recipe_count'],0),eq(dish(mid)['availability_reason'],'Chưa có định lượng')))
 tc('Không gọi món chưa có công thức',lambda:call(w,'save-order',{'table':1,'items':[{'id':mid,'qty':1,'served':0}]},400))
 before=sql('SELECT COUNT(*) FROM PHIEU_KHO');r=call(a,'prepared-stock',{'id':mid,**prep('Nước đóng chai demo','chai',20)});iid=r['ingredient']
 tc('Thiết lập tồn cho món cũ: tạo phiếu, công thức, 20 suất',lambda:(eq(dish(mid)['available'],20),eq(ing(iid)['SoLuongTon'],20000),eq(sql('SELECT COUNT(*) FROM PHIEU_KHO'),before+1)))
 tc('Chặn thiết lập lại làm trùng tồn hoặc ghi đè công thức',lambda:call(a,'prepared-stock',{'id':mid,**prep('Không được','chai',99)},409))
 mid2=call(a,'menu',{**base('Nước rót thử'), 'prepared':prep('Nước rót tồn','ml',3000,250)})['id']
 tc('Món mới + tồn 3000 ml / 250 ml cho 12 suất',lambda:eq(dish(mid2)['available'],12))
 n=sql('SELECT COUNT(*) FROM MON_AN')
 tc('Tạo món và tồn lỗi phải rollback toàn bộ',lambda:(call(a,'menu',{**base('Món lỗi'), 'prepared':prep('Nước rót tồn','ml',3000,250)},409),eq(sql('SELECT COUNT(*) FROM MON_AN'),n)))
 tc('Đơn vị không hợp lệ rollback',lambda:(call(a,'menu',{**base('Món lỗi đơn vị'), 'prepared':prep('Không tồn tại','xxx',3)},404),eq(sql('SELECT COUNT(*) FROM MON_AN'),n)))
 tc('Lượng dùng 0 bị từ chối',lambda:call(a,'menu',{**base('Món lỗi lượng'), 'prepared':prep('Không hợp lệ','phan',5,0)},400))
 i2=call(s,'ingredient',{'name':'Chè theo phần thử','unit':'phan','minimum':2,'active':1,'initial':12,'cost':10000})['id']
 tc('Kho thêm nguyên liệu có tồn đầu đúng số lượng',lambda:eq(ing(i2)['SoLuongTon'],12000))
 tc('Không đổi đơn vị nếu từng có phiếu kho',lambda:call(s,'ingredient',{'id':i2,'name':'Chè theo phần thử','unit':'kg','minimum':0,'active':1},400))
 tc('Nhập thêm 5 chai tăng khả dụng',lambda:(call(s,'movement',{'type':'in','reason':'Nhập thêm','items':[{'id':iid,'qty':5,'price':1000}]}),eq(dish(mid)['available'],25)))
 order=call(w,'save-order',{'table':1,'items':[{'id':mid,'qty':3,'served':0},{'id':mid2,'qty':2,'served':0}]})['id']
 tc('Giữ 3 chai và 500 ml, chưa trừ tồn thực',lambda:(eq(ing(iid)['Reserved'],3000),eq(ing(iid)['SoLuongTon'],25000),eq(dish(mid)['available'],22),eq(dish(mid2)['available'],10)))
 tc('Chặn sửa công thức trong order mở',lambda:call(s,'recipe',{'id':mid,'items':[{'id':i2,'qty':1}]},409))
 q=call(k,f'quote?id={order}');v=call(k,f'order?id={order}')['PhienBan'];hid=call(k,'pay',{'id':order,'version':v,'expected_total':q['total'],'method':'cash','cash':q['total']})['id']
 tc('Thanh toán trừ tồn đúng một lần, giải phóng giữ kho',lambda:(eq(ing(iid)['SoLuongTon'],22000),eq(ing(iid)['Reserved'],0),eq(dish(mid)['available'],22),call(k,'pay',{'id':order,'version':v,'expected_total':q['total'],'method':'cash','cash':q['total']},409)))
 tc('Lịch sử mặc định và tổng số hóa đơn',lambda:(eq(len(call(k,'invoices?start=&end=')),1),eq(call(k,'invoice-count')['count'],1)))
 # Backdate only fixture to prove filtering on an older day; never production data.
 with closing(connect()) as c,c:c.execute('UPDATE HOA_DON SET NgayLap=? WHERE MaHD=?',((local_now()-timedelta(days=10)).isoformat(),hid))
 tc('Hóa đơn cũ hiển thị Tất cả nhưng không thuộc hôm nay',lambda:(eq(len(call(k,'invoices')),1),eq(len(call(k,f'invoices?start={local_now().date()}&end={local_now().date()}')),0)))
 tc('Khoảng ngày sai và truy cập trái quyền bị chặn',lambda:(call(k,'invoices?start=2026-02-30',status=400),call(k,'invoices?start=2026-12-31&end=2026-01-01',status=400),call(w,'invoice-count',status=403)))
 before=sql('SELECT COUNT(*) FROM NHAT_KY_HOAT_DONG');init();init()
 tc('Khởi tạo lại hai lần không xóa hóa đơn, nhật ký, tồn',lambda:(eq(sql('SELECT COUNT(*) FROM HOA_DON'),1),eq(sql('SELECT COUNT(*) FROM NHAT_KY_HOAT_DONG'),before),eq(ing(iid)['SoLuongTon'],22000)))
 def restart():
  code="from app import app; from fastapi.testclient import TestClient; c=TestClient(app); c.__enter__(); assert c.post('/api/login',json={'username':'thungan','password':'Soft@123'}).status_code==200; assert c.get('/api/invoice-count').json()['count']==1; assert len(c.get('/api/invoices').json())==1; c.__exit__(None,None,None)"
  subprocess.run([sys.executable,'-c',code],cwd=ROOT,check=True,env=os.environ.copy(),capture_output=True)
 tc('Tiến trình Python mới khởi động lại vẫn đọc hóa đơn',restart)
 dest=backup(db,Path(tmp)/'backup.db')
 def verify_backup():
  with closing(sqlite3.connect(dest)) as c:
   eq(c.execute('SELECT COUNT(*) FROM HOA_DON').fetchone()[0],1);eq(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
  try:backup(db,dest)
  except FileExistsError:pass
  else:raise AssertionError('Không được ghi đè backup')
 tc('SQLite backup giữ hóa đơn, không ghi đè bản cũ',verify_backup)
 def integrity():
  with closing(connect()) as c:eq(c.execute('PRAGMA foreign_key_check').fetchall(),[])
 tc('Toàn vẹn khóa ngoại sau các nghiệp vụ',integrity)
 (ROOT/'docs'/'test-stock-history.json').write_text(json.dumps({'passed':len(results),'checks':results},ensure_ascii=False,indent=2),encoding='utf8');print('Kết quả:',len(results),'/',len(results))

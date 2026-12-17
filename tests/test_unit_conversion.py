"""Kiểm thử chuyển đơn vị trên CSDL tạm, dữ liệu mô phỏng phiên bản cũ."""
import os,sys,tempfile,json
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'units.db')
 import db,services
 from app import app
 from fastapi.testclient import TestClient
 services.shop_now=lambda:db.local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 db.init();results=[]
 def call(c,p,d=None,status=200):
  r=c.get('/api/'+p) if d is None else c.post('/api/'+p,json=d);assert r.status_code==status,(p,r.status_code,r.text);return r.json()
 def login(name):
  c=TestClient(app);call(c,'login',{'username':name,'password':'Soft@123'});return c
 a,w,k,s=map(login,['admin','phucvu','thungan','kho'])
 def tc(name,fn):
  fn();results.append(name);print('PASS',name,flush=True)
 def eq(a,b):assert a==b,(a,b)
 def stock(name):return next(x for x in call(s,'stock') if x['TenNL']==name)
 def menu():return {x['MaMon']:x['available'] for x in call(a,'menu')}
 def recipe(mid):return call(s,f'recipes?id={mid}')[0]
 def allrows(q):
  with closing(db.connect()) as c:return [tuple(x) for x in c.execute(q)]
 tc('Khởi tạo mới: chè phần, trà ml, nước chai',lambda:eq([recipe(x)['MaDVT'] for x in (6,2,5)],['phan','ml','chai']))
 # Giả lập dữ liệu cũ trước nâng cấp, bao gồm 2 chứng từ có ĐVT kg.
 with closing(db.connect()) as c,c:
  c.execute("UPDATE NGUYEN_LIEU SET MaDVT='l',SoLuongTon=15000,TonToiThieu=2000 WHERE MaNL=4")
  c.execute("UPDATE NGUYEN_LIEU SET MaDVT='cai' WHERE MaNL=8")
  c.execute("UPDATE NGUYEN_LIEU SET MaDVT='kg',SoLuongTon=5000,TonToiThieu=1500 WHERE MaNL=9")
  c.execute('UPDATE DINH_LUONG_MON SET SoLuongDung=250 WHERE MaMon=2 AND MaNL=4')
  c.execute('UPDATE DINH_LUONG_MON SET SoLuongDung=200 WHERE MaMon=6 AND MaNL=9')
  for price in (3,50000):
   pid=c.execute("INSERT INTO PHIEU_KHO(Loai,MaNV,NgayLap,LyDo) VALUES('in',4,?,'Nhập cũ')",(db.now(),)).lastrowid
   c.execute('INSERT INTO CT_PHIEU_KHO VALUES(?,?,?,?)',(pid,9,2000,price))
 # Có cả hóa đơn đã thanh toán và order đang mở khi chuyển đổi.
 paid=call(w,'save-order',{'table':1,'items':[{'id':2,'qty':2,'served':0}]})['id']
 q=call(k,f'quote?id={paid}');v=call(k,f'order?id={paid}')['PhienBan'];hid=call(k,'pay',{'id':paid,'version':v,'expected_total':q['total'],'method':'cash','cash':q['total']})['id']
 oid=call(w,'save-order',{'table':2,'items':[{'id':5,'qty':4,'served':0},{'id':6,'qty':2,'served':0}]})['id']
 before=menu();history=allrows('SELECT * FROM CT_PHIEU_KHO');bill=allrows('SELECT * FROM HOA_DON');order_items=allrows('SELECT * FROM CT_ORDER');version=call(w,f'order?id={oid}')['PhienBan']
 db.init()
 tc('Chè 5 kg / 0,2 kg: chuyển thành 25 phần / 1 phần',lambda:(eq(stock('Chè khúc bạch')['SoLuongTon'],25000),eq(recipe(6)['SoLuongDung'],1000),eq(recipe(6)['MaDVT'],'phan')))
 tc('Trà sau bán 0,5 lít: 14.500 ml / 250 ml',lambda:(eq(stock('Trà đào')['SoLuongTon'],14500000),eq(recipe(2)['SoLuongDung'],250000)))
 tc('Nước suối giữ 4 chai, 40 chai tồn thực',lambda:(eq(stock('Nước suối')['MaDVT'],'chai'),eq(stock('Nước suối')['SoLuongTon'],40000),eq(stock('Nước suối')['Reserved'],4000)))
 tc('Bảo toàn khả dụng tất cả món',lambda:eq(menu(),before))
 tc('Bảo toàn mức tồn tối thiểu chè và trà',lambda:(eq(stock('Chè khúc bạch')['TonToiThieu'],7500),eq(stock('Trà đào')['TonToiThieu'],2000000)))
 tc('Không sửa dòng chi tiết order hoặc hóa đơn cũ',lambda:(eq(allrows('SELECT * FROM CT_ORDER'),order_items),eq(allrows('SELECT * FROM HOA_DON'),bill)))
 tc('Không sửa chứng từ lịch sử và đơn vị kg',lambda:(eq(allrows('SELECT * FROM CT_PHIEU_KHO ORDER BY MaPhieu,MaNL')[:len(history)],history),eq(call(s,'movement?id=1')[0]['MaDVT'],'kg')))
 tc('Tạo phiếu chuyển đổi, nhật ký và vô hiệu mã cũ',lambda:(eq(len([x for x in call(s,'stock') if x['Archived']]),3),eq(allrows("SELECT count(*) FROM NHAT_KY_HOAT_DONG WHERE HanhDong='Đổi đơn vị tính'"),[(3,)])))
 tc('Order mở tăng phiên bản nhưng giữ số phần',lambda:(eq(call(w,f'order?id={oid}')['PhienBan'],version+2),eq(stock('Chè khúc bạch')['Reserved'],2000)))
 snap=allrows('SELECT * FROM NGUYEN_LIEU');db.init();db.init()
 tc('Khởi động lại không chuyển đổi lặp',lambda:eq(allrows('SELECT * FROM NGUYEN_LIEU'),snap))
 tc('Không cho nhập kho vào mã cũ',lambda:call(s,'movement',{'type':'in','reason':'Sai mã','items':[{'id':9,'qty':1,'price':0}]},409))
 tc('Không cho sửa mã cũ',lambda:call(s,'ingredient',{'id':9,'name':'Chè cũ','unit':'kg','minimum':0,'active':1},409))
 tc('Không cho phục vụ tự chuyển đơn vị',lambda:call(w,'unit-conversion',{'id':1,'unit':'g','ratio':'0.001','reason':'Thử'},403))
 tc('Từ chối hệ số vật lý sai',lambda:call(s,'unit-conversion',{'id':1,'unit':'g','ratio':'1','reason':'Sai'},409))
 tc('Từ chối khối lượng sang thể tích',lambda:call(s,'unit-conversion',{'id':1,'unit':'ml','ratio':'1','reason':'Sai'},409))
 snap=allrows('SELECT * FROM NGUYEN_LIEU');tc('Từ chối hệ số gây mất chính xác và rollback',lambda:(call(s,'unit-conversion',{'id':1,'unit':'phan','ratio':'0.333','reason':'Sai'},409),eq(allrows('SELECT * FROM NGUYEN_LIEU'),snap)))
 new=call(s,'unit-conversion',{'id':1,'unit':'g','ratio':'0.001','reason':'Quản lý theo gram'})['id']
 tc('Đổi kg sang g cho nguyên liệu tùy chọn, giữ khả dụng',lambda:(eq(stock('Tôm tươi')['MaDVT'],'g'),eq(menu(),before)))
 # Thanh toán order đang mở sau khi chuyển đổi, không trừ ở mã cũ.
 q=call(k,f'quote?id={oid}');v=call(k,f'order?id={oid}')['PhienBan'];call(k,'pay',{'id':oid,'version':v,'expected_total':q['total'],'method':'cash','cash':q['total']})
 tc('Thanh toán trừ đúng 4 chai và 2 phần theo đơn vị mới',lambda:(eq(stock('Nước suối')['SoLuongTon'],36000),eq(stock('Chè khúc bạch')['SoLuongTon'],23000),eq(stock('Chè khúc bạch')['Reserved'],0),eq(allrows('SELECT SoLuongTon FROM NGUYEN_LIEU WHERE MaNL=9'),[(0,)])))
 tc('Kiểm tra toàn vẹn và số bảng',lambda:(eq(allrows('PRAGMA integrity_check'),[('ok',)]),eq(allrows('PRAGMA foreign_key_check'),[]),eq(allrows("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"),[(21,)])))
 (ROOT/'docs'/'test-unit-conversion.json').write_text(json.dumps({'passed':len(results),'checks':results},ensure_ascii=False,indent=2),encoding='utf8');print('Kết quả:',len(results),'/',len(results))

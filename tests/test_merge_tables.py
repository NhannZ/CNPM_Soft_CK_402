"""Kiểm thử gộp bàn, sử dụng CSDL riêng và đồng hồ nghiệp vụ cố định."""
import os, sys, tempfile, json
from pathlib import Path
from datetime import timedelta
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
results=[]
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'test.db')
 from app import app
 from db import init, local_now, connect
 import services
 clock=[local_now().replace(hour=12,minute=0,second=0,microsecond=0)]
 services.shop_now=lambda:clock[0]; init(); init()
 a,w,k,s=[TestClient(app) for _ in range(4)]
 def call(c,path,d=None,status=200):
  r=c.get('/api/'+path) if d is None else c.post('/api/'+path,json=d)
  assert r.status_code==status,(path,r.status_code,r.text);return r.json()
 for c,u in zip((a,w,k,s),('admin','phucvu','thungan','kho')):call(c,'login',{'username':u,'password':'Soft@123'})
 def eq(x,y):assert x==y,(x,y)
 def tc(code,name,fn):
  try:fn();result='PASS';detail='Đúng kết quả mong đợi'
  except Exception as e:result='FAIL';detail=str(e)
  results.append(dict(id=code,name=name,result=result,detail=detail));print(code,result,name,detail if result=='FAIL' else '',flush=True)
 def merge(ids,guests=8,c=w,status=200):return call(c,'merge-tables',{'tables':ids,'guests':guests},status)
 def tb(i):return next(t for t in call(w,'tables') if t['MaBan']==i)
 def create(table,group=None,qty=1,status=200):return call(w,'save-order',{'table':table,'group':group,'items':[{'id':1,'qty':qty,'served':0}]},status)
 def order(id):return call(w,f'order?id={id}')
 def pay(id):
  o=order(id);return call(k,'pay',{'id':id,'version':o['PhienBan'],'expected_total':o['subtotal'],'method':'transfer','transfer_confirmed':True})
 def split(i,status=200):return call(w,'split-tables',{'table':i,'reason':'Khách đổi kế hoạch'},status)
 tc('GB01','Thu ngân được gộp, kho bị chặn',lambda:(merge([1,2],c=k),split(1),merge([1,2],c=s,status=403)))
 tc('GB02','Chặn chọn một bàn, trùng bàn và khác tầng',lambda:(merge([1],status=400),merge([1,1],status=400),merge([1,9],status=400)))
 tc('GB03','Chặn vượt tổng sức chứa và không đổi trạng thái',lambda:(merge([1,2],9,status=400),eq(tb(1)['MaTTBan'],'empty'),eq(tb(2)['MaTTBan'],'empty')))
 tc('GB04','Đặt trước không được gộp',lambda:(call(w,'reserve',{'table':1,'name':'Khách','guests':2,'arrival':(clock[0]+timedelta(hours=1)).isoformat(timespec='minutes')}),merge([1,2],status=409),call(w,'cancel-reservation',{'table':1})))
 gid=merge([3,4],10)['id'];tc('GB05','Gộp bàn 6+4, cùng nhóm và cùng sức chứa 10',lambda:(eq(tb(3)['MaNhom'],gid),eq(tb(4)['MaNhom'],gid),eq(tb(4)['MaBanChinh'],3),eq(tb(3)['SucChuaNhom'],10),eq(tb(4)['MaTTBan'],'busy')))
 tc('GB06','Chặn gộp lặp, đặt bàn nhóm, trả bàn lẻ và tạo order bàn phụ',lambda:(merge([4,5],status=409),call(w,'reserve',{'table':4,'name':'Khách','guests':2,'arrival':(clock[0]+timedelta(hours=1)).isoformat(timespec='minutes')},409),call(w,'release-table',{'table':4,'reason':'Test'},409),create(4,gid,status=409)))
 tc('GB07','Order không hợp lệ rollback, nhóm vẫn chưa có order',lambda:(create(3,gid,qty=1000,status=409),eq(tb(3)['MaOrder'],None)))
 oid=create(3,gid,qty=2)['id'];tc('GB08','Hai bàn mở cùng order, tổng tiền và nhãn chung',lambda:(eq(tb(3)['MaOrder'],oid),eq(tb(4)['MaOrder'],oid),eq(tb(4)['Tong'],110000),eq(order(oid)['TenBan'],'Bàn 03 + Bàn 04')))
 tc('GB09','Chặn tách khi đã có order và chặn order mới trên bàn chính',lambda:(split(4,409),create(3,gid,status=409)))
 old=next(x['SoLuongTon'] for x in call(a,'stock') if x['MaNL']==1);hid=pay(oid)['id']
 tc('GB10','Thanh toán trả cả hai bàn, trừ kho một lần và giữ nhãn hóa đơn',lambda:(eq(tb(3)['MaTTBan'],'empty'),eq(tb(4)['MaTTBan'],'empty'),eq(tb(3).get('MaNhom'),None),eq(next(x['SoLuongTon'] for x in call(a,'stock') if x['MaNL']==1),old-300),eq(call(k,f'bill?id={hid}')['TenBan'],'Bàn 03 + Bàn 04'),eq(next(h['TenBan'] for h in call(k,'invoices') if h['MaHD']==hid),'Bàn 03 + Bàn 04')))
 tc('GB11','Có thể sử dụng lại bàn sau thanh toán, hóa đơn cũ không đổi',lambda:(merge([3,4],9),split(4),eq(tb(3)['MaTTBan'],'empty'),eq(call(k,f'bill?id={hid}')['TenBan'],'Bàn 03 + Bàn 04')))
 tc('GB12','Tách nhóm trước khi order, chặn gửi nhóm cũ',lambda:(merge([1,2]),(lambda g:(split(2),create(1,g,status=409)))(tb(1)['MaNhom']),eq(tb(2)['MaTTBan'],'empty')))
 gid2=merge([5,6],9)['id'];oid2=create(5,gid2)['id'];tc('GB13','Hủy order giải phóng toàn bộ nhóm',lambda:(call(w,'cancel-order',{'id':oid2,'version':order(oid2)['PhienBan'],'reason':'Khách hủy'}),eq(tb(5)['MaTTBan'],'empty'),eq(tb(6)['MaTTBan'],'empty')))
 oid3=create(7)['id'];tc('GB14','Chặn gộp order nếu thiếu thông tin đối soát phiên bản',lambda:merge([7,8],status=409))
 tc('GB15','Sau giờ ngừng món không nhận nhóm mới',lambda:(clock.__setitem__(0,clock[0].replace(hour=21,minute=30)),merge([1,2],status=409),eq(tb(1)['MaTTBan'],'empty')))
 tc('GB16','Khóa ngoại và lưu lịch sử nhóm hợp lệ',lambda:(init(),eq(call(k,f'bill?id={hid}')['TenBan'],'Bàn 03 + Bàn 04')))
 (ROOT/'docs'/'test-merge-tables.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
 print('Kết quả:',sum(r['result']=='PASS' for r in results),'/',len(results));sys.exit(0 if all(r['result']=='PASS' for r in results) else 1)

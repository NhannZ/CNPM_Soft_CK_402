"""Kiểm thử giờ hoạt động, phân quyền và các biên thời gian với đồng hồ cố định."""
import os,sys,tempfile,json
from pathlib import Path
from datetime import datetime,timedelta
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
results=[]
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'test.db')
 from app import app
 from db import init,local_now,connect
 import services
 day=local_now().date();clock=[datetime.combine(day,datetime.min.time()).replace(hour=12)]
 services.shop_now=lambda:clock[0];init()
 a,w,k=[TestClient(app) for _ in range(3)]
 def call(c,path,data=None,status=200):
  r=c.get('/api/'+path) if data is None else c.post('/api/'+path,json=data)
  assert r.status_code==status,(path,r.status_code,r.text);return r.json()
 for c,u in zip((a,w,k),('admin','phucvu','thungan')):call(c,'login',{'username':u,'password':'Soft@123'})
 def settime(h,m=0):clock[0]=datetime.combine(day,datetime.min.time()).replace(hour=h,minute=m)
 def config(mode='auto',opening='08:00',closing='22:00',lead=30,client=a,status=200):return call(client,'operating',dict(opening=opening,closing=closing,lead=lead,mode=mode),status)
 def state():return call(w,'operating')['state']
 def eq(x,y):assert x==y,(x,y)
 def tc(id,name,fn):
  try:fn();result='PASS';detail='Đúng kết quả mong đợi'
  except Exception as e:result='FAIL';detail=str(e)
  results.append(dict(id=id,name=name,result=result,detail=detail));print(id,result,name,detail if result=='FAIL' else '')
 def book(table,h,m=0,days=0,status=200):return call(w,'reserve',dict(table=table,guests=2,name='Khách',arrival=(datetime.combine(day+timedelta(days=days),datetime.min.time()).replace(hour=h,minute=m)).isoformat(timespec='minutes')),status)
 def create(table,status=200):return call(w,'save-order',dict(table=table,items=[dict(id=1,qty=1,served=0)]),status)
 def update(oid,qty=1,served=0,status=200,version=None):
  o=call(w,f'order?id={oid}');return call(w,'save-order',dict(id=oid,table=o['MaBan'],version=o['PhienBan'] if version is None else version,items=[dict(id=1,qty=qty,served=served)]),status)
 tc('GH01','Trước giờ mở cửa bị chặn order',lambda:(settime(7,59),eq(state(),'closed'),create(1,409)))
 tc('GH02','Đúng giờ mở được nhận order',lambda:(settime(8),eq(state(),'open')))
 oid=create(1)['id']
 tc('GH03','Trước giờ ngừng món một phút còn nhận thêm',lambda:(settime(21,29),update(oid,2)))
 tc('GH04','Đúng 21:30 chặn order mới, không đổi bàn',lambda:(settime(21,30),eq(state(),'last_call'),create(2,409),eq(call(w,'tables')[1]['MaTTBan'],'empty')))
 tc('GH05','Chặn thêm món vào order cũ sau giờ ngừng',lambda:(update(oid,3,status=409),eq(call(w,f'order?id={oid}')['items'][0]['SoLuong'],2)))
 tc('GH06','Sau giờ ngừng vẫn cập nhật đã phục vụ',lambda:update(oid,2,2))
 tc('GH07','Sau đóng cửa vẫn thanh toán order đang mở',lambda:(settime(22),eq(state(),'closed'),call(k,'pay',dict(id=oid,version=call(w,f'order?id={oid}')['PhienBan'],expected_total=110000,method='transfer',transfer_confirmed=True)),eq(call(w,'tables')[0]['MaTTBan'],'empty')))
 tc('GH08','Đặt bàn lúc 00:00 ngày mai bị từ chối',lambda:book(2,0,days=1,status=409))
 tc('GH09','Đặt bàn đúng giờ ngừng nhận món bị chặn',lambda:book(2,21,30,days=1,status=409))
 tc('GH10','Đặt bàn tương lai trong khung giờ được lưu',lambda:book(2,8,days=1))
 tc('GH11','Không nhận khách đặt bàn ngày mai từ hôm nay',lambda:(settime(12),call(w,'seat',{'table':2},409)))
 tc('GH12','Chỉ quản lý được đổi lịch',lambda:config(client=w,status=403))
 tc('GH13','Không cho lịch ca qua đêm hoặc quá ngắn',lambda:(config(opening='22:00',closing='08:00',status=400),config(opening='08:00',closing='08:30',status=400)))
 tc('GH14','Lịch mới không xung đột với đặt chỗ đã lưu',lambda:config(opening='09:00',status=409))
 tc('GH15','Đóng thủ công ngay chặn order và đặt hôm nay',lambda:(config('closed'),eq(state(),'closed'),create(3,409),book(3,13,status=409)))
 tc('GH16','Đặt ngày sau được khi quán đóng thủ công',lambda:book(3,12,days=1))
 tc('GH17','Mở lại theo lịch, chọn ngừng trước 60 phút',lambda:(config(lead=60),eq(state(),'open'),settime(21),eq(state(),'last_call'),create(4,409)))
 tc('GH18','Giờ nhận món và trạng thái lưu bền trong DB',lambda:(eq(call(a,'operating')['cutoff'],'21:00'),eq(call(a,'operating')['manual_closed'],False)))
 tc('GH19','Không thể sửa lẻ tham số để bỏ qua kiểm tra lịch',lambda:call(a,'params',{'key':'TS_GIO_DONG_CUA','value':'01:00'},400))
 tc('GH20','Giờ đến trong quá khứ bị chặn',lambda:book(4,20,status=400))
 tc('GH21','Cập nhật phiên bản thiếu bị chặn độc lập',lambda:(settime(12),create(5),call(w,'save-order',dict(id=call(w,'tables')[4]['MaOrder'],table=5,items=[dict(id=1,qty=2,served=0)]),409)))
 tc('GH22','Có thể sửa voucher rõ ràng, không tạo mới trùng',lambda:(call(a,'voucher',dict(code='VCP10',name='Giảm 12%',type='PERCENT',value=12,start=str(day),end=str(day+timedelta(days=1)),minimum=0,active=1,edit=True)),eq(next(v['GiaTriGiam'] for v in call(a,'vouchers') if v['MaVoucher']=='VCP10'),12)))
 (ROOT/'docs'/'test-operating.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
 print('Kết quả:',sum(r['result']=='PASS' for r in results),'/',len(results))
 sys.exit(0 if all(r['result']=='PASS' for r in results) else 1)

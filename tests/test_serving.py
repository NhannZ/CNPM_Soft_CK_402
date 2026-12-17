"""Kiểm thử UC07 trên API, cơ sở dữ liệu tạm; không thay đổi dữ liệu vận hành."""
import os,sys,tempfile,json
from pathlib import Path
from datetime import timedelta
from contextlib import closing
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
results=[]
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'serving.db')
 from app import app
 from db import init,local_now,connect
 import services
 services.shop_now=lambda:local_now().replace(hour=12,minute=0,second=0,microsecond=0)
 init();a,w,k,s=[TestClient(app) for _ in range(4)]
 for c,u in zip((a,w,k,s),('admin','phucvu','thungan','kho')):assert c.post('/api/login',json={'username':u,'password':'Soft@123'}).status_code==200
 def post(c,p,d,status=200):
  r=c.post('/api/'+p,json=d);assert r.status_code==status,(r.status_code,r.text);return r.json()
 def get(c,p):
  r=c.get('/api/'+p);assert r.status_code==200,r.text;return r.json()
 def order(id,c=w):return get(c,f'order?id={id}')
 def stock():return [(x['MaNL'],x['SoLuongTon'],x['Reserved']) for x in get(s,'stock')]
 def save(id,updates,c=w,status=200,version=None):
  o=order(id,c);items=[{'id':i['MaMon'],'qty':i['SoLuong'],'served':updates.get(i['MaMon'],i['DaPhucVu']),'note':i['GhiChu']} for i in o['items']]
  return post(c,'save-order',{'id':id,'table':o['MaBan'],'version':o['PhienBan'] if version is None else version,'items':items,'note':o['GhiChu']},status)
 def correct(id,mid,served,c=w,status=200,reason='Xác nhận nhầm',version=None):
  o=order(id,c);return post(c,'correct-serving',{'id':id,'dish':mid,'version':o['PhienBan'] if version is None else version,'served':served,'reason':reason},status)
 def counts(id):return {i['MaMon']:i['DaPhucVu'] for i in order(id)['items']}
 def eq(a,b):assert a==b,(a,b)
 def tc(code,name,fn):
  try:fn();results.append(dict(id=code,name=name,result='PASS'));print(code,'PASS',name)
  except Exception as e:results.append(dict(id=code,name=name,result='FAIL',detail=str(e)));print(code,'FAIL',name,e)
 menu=[x for x in get(a,'menu') if x['TrangThai'] and x['available']>=2][:4];ids=[x['MaMon'] for x in menu];assert len(ids)==4
 oid=post(w,'save-order',{'table':1,'items':[{'id':mid,'qty':2,'served':0} for mid in ids]})['id'];initial=stock();subtotal=order(oid)['subtotal'];mov=len(get(s,'movements'))
 tc('PV01','Order mới có 4 món chưa phục vụ',lambda:eq(counts(oid),dict.fromkeys(ids,0)))
 tc('PV02','Cập nhật 2 món hoàn tất, 1 món một phần',lambda:(save(oid,{ids[0]:2,ids[1]:2,ids[2]:1}),eq(counts(oid),dict(zip(ids,[2,2,1,0])))))
 tc('PV03','Lưu trạng thái không đổi giá, tồn hay lượng giữ',lambda:(eq(stock(),initial),eq(order(oid)['subtotal'],subtotal),eq(len(get(s,'movements')),mov)))
 tc('PV04','Từ chối số đã lên vượt số gọi',lambda:save(oid,{ids[3]:3},status=400))
 tc('PV05','Từ chối giảm qua API cập nhật order thông thường',lambda:save(oid,{ids[0]:0},status=409))
 tc('PV06','Phục vụ hoàn tác xác nhận của mình trong 5 phút',lambda:(correct(oid,ids[0],0),eq(counts(oid)[ids[0]],0)))
 tc('PV07','Hoàn tác không lập phiếu kho hoặc đổi tổng tiền',lambda:(eq(stock(),initial),eq(order(oid)['subtotal'],subtotal),eq(len(get(s,'movements')),mov)))
 tc('PV08','Từ chối sửa thiếu lý do',lambda:correct(oid,ids[1],1,reason='',status=400))
 tc('PV09','Từ chối phiên bản cũ',lambda:correct(oid,ids[1],1,version=1,status=409))
 tc('PV10','Số xác nhận không giảm bị từ chối',lambda:correct(oid,ids[1],2,status=400))
 def old_event():
  with closing(connect()) as c,c:c.execute("UPDATE NHAT_KY_HOAT_DONG SET ThoiGian=? WHERE DoiTuong=? AND HanhDong='Xác nhận phục vụ'",((local_now()-timedelta(minutes=6)).isoformat(timespec='seconds'),f'Order {oid} / Món {ids[1]}'))
  correct(oid,ids[1],1,status=403)
 tc('PV11','Phục vụ không hoàn tác sau 5 phút',old_event)
 tc('PV12','Thu ngân sửa xác nhận sau 5 phút có lý do',lambda:(correct(oid,ids[1],1,c=k),eq(counts(oid)[ids[1]],1)))
 def another():
  save(oid,{ids[3]:1},c=a);correct(oid,ids[3],0,status=403)
 tc('PV13','Phục vụ không hoàn tác xác nhận của tài khoản khác',another)
 tc('PV14','Nhân viên kho không được sửa xác nhận',lambda:post(s,'correct-serving',{'id':oid,'dish':ids[1],'version':order(oid)['PhienBan'],'served':0,'reason':'test'},403))
 def floor():
  save(oid,{ids[2]:2});correct(oid,ids[2],0,status=403);correct(oid,ids[2],1);eq(counts(oid)[ids[2]],1)
 tc('PV15','Chỉ hoàn tác phần tăng trong lần xác nhận gần nhất',floor)
 def after_hours():
  services.shop_now=lambda:local_now().replace(hour=23,minute=0,second=0,microsecond=0)
  save(oid,{ids[0]:1});correct(oid,ids[0],0);eq(counts(oid)[ids[0]],0)
 tc('PV16','Sau đóng cửa vẫn xác nhận và sửa order mở',after_hours)
 def logged():
  logs=get(a,'logs');assert any(x['HanhDong']=='Sửa xác nhận phục vụ' and 'Xác nhận nhầm' in x['NoiDung'] and x['TenDangNhap']=='phucvu' for x in logs)
 tc('PV17','Nhật ký có người thao tác, món và lý do',logged)
 def pay():
  o=order(oid,k);post(k,'pay',{'id':oid,'version':o['PhienBan'],'expected_total':subtotal,'method':'cash','cash':subtotal});correct(oid,ids[1],0,c=k,status=409);eq(len(get(k,'invoices')),1)
 tc('PV18','Đã thanh toán không được sửa xác nhận',pay)
 def group():
  services.shop_now=lambda:local_now().replace(hour=12,minute=0,second=0,microsecond=0)
  g=post(w,'merge-tables',{'tables':[3,4],'guests':10});id=post(w,'save-order',{'table':3,'group':g['id'],'items':[{'id':ids[0],'qty':1,'served':0}]})['id'];save(id,{ids[0]:1});tables=get(w,'tables');eq(tables[2]['MaOrder'],tables[3]['MaOrder']);eq(counts(id)[ids[0]],1);correct(id,ids[0],0);eq(counts(id)[ids[0]],0)
 tc('PV19','Hai bàn gộp dùng chung trạng thái món',group)
(root/'docs'/'test-serving.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
print('Kết quả:',sum(x['result']=='PASS' for x in results),'/',len(results));sys.exit(0 if all(x['result']=='PASS' for x in results) else 1)

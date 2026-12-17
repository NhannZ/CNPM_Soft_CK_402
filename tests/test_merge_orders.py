"""Kiểm thử hợp nhất order, phân quyền, bảo toàn dữ liệu và nâng cấp CSDL."""
import os,sys,tempfile,json,concurrent.futures
from pathlib import Path
from datetime import timedelta
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
results=[]
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'test.db')
 from app import app
 from db import init,connect,local_now,rows,one
 import services
 clock=[local_now().replace(hour=12,minute=0,second=0,microsecond=0)];services.shop_now=lambda:clock[0];init()
 a,w,k,s=[TestClient(app) for _ in range(4)]
 def call(c,path,d=None,status=200):
  r=c.get('/api/'+path) if d is None else c.post('/api/'+path,json=d)
  assert r.status_code==status,(path,r.status_code,r.text);return r.json()
 for c,u in zip((a,w,k,s),('admin','phucvu','thungan','kho')):call(c,'login',{'username':u,'password':'Soft@123'})
 def eq(x,y): assert x==y,(x,y)
 def tc(code,name,fn):
  try: fn();result='PASS';detail='Đúng kết quả mong đợi'
  except Exception as e: result='FAIL';detail=repr(e)
  results.append(dict(id=code,name=name,result=result,detail=detail));print(code,result,name,detail if result=='FAIL' else '',flush=True)
 def tb(i):return next(t for t in call(w,'tables') if t['MaBan']==i)
 def snap(ids):return {str(i):{'status':(b:=tb(i))['MaTTBan'],'order':b['MaOrder'],'version':b['OrderVersion']} for i in ids}
 def merge(ids,primary,guests=8,c=k,status=200,snapshot=None):return call(c,'merge-tables',{'tables':ids,'primary':primary,'guests':guests,'snapshot':snap(ids) if snapshot is None else snapshot},status)
 def create(t,items,note=''):return call(w,'save-order',{'table':t,'items':items,'note':note})['id']
 def item(i,q=1,s=0,n=''):return {'id':i,'qty':q,'served':s,'note':n}
 def order(id):return call(w,f'order?id={id}')
 def update(o,items,client=k,status=200):return call(client,'save-order',{'id':o['MaOrder'],'table':o['MaBan'],'version':o['PhienBan'],'items':items,'note':o['GhiChu']},status)
 def payload(o):return [{'id':x['MaMon'],'line':x['MaDong'],'qty':x['SoLuong'],'served':x['DaPhucVu'],'note':x['GhiChu']} for x in o['items']]
 def pay(id,status=200,version=None,total=None):
  o=order(id);return call(k,'pay',{'id':id,'version':o['PhienBan'] if version is None else version,'expected_total':o['subtotal'] if total is None else total,'method':'transfer','transfer_confirmed':True},status)
 def stock():return {x['MaNL']:(x['SoLuongTon'],x['Reserved']) for x in call(a,'stock')}
 def movements():return len(call(a,'movements'))
 def book(c,t,status=200):return call(c,'reserve',{'table':t,'name':'Khách thử','guests':2,'arrival':(clock[0]+timedelta(hours=1)).isoformat(timespec='minutes')},status)
 tc('HN01','Thu ngân đặt bàn, nhận khách và trả bàn chưa order',lambda:(book(k,1),eq(tb(1)['MaTTBan'],'reserved'),call(k,'seat',{'table':1}),call(k,'release-table',{'table':1,'reason':'Khách đổi ý'}),eq(tb(1)['MaTTBan'],'empty')))
 tc('HN02','Thu ngân hủy đặt bàn; kho không được đặt',lambda:(book(k,1),call(k,'cancel-reservation',{'table':1}),book(s,1,403),eq(tb(1)['MaTTBan'],'empty')))
 tc('HN03','Thu ngân gộp bàn trống, chọn bàn chính khác thứ tự',lambda:(merge([1,2],2),eq(tb(1)['MaBanChinh'],2),call(k,'split-tables',{'table':1,'reason':'Test'})))
 oid=create(1,[item(1,2,1)],'Ít cay');before=stock();old=order(oid)
 tc('HN04','Gộp bàn đang phục vụ với bàn trống chọn bàn chính trống',lambda:(merge([1,2],2),eq(tb(1)['MaOrder'],oid),eq(order(oid)['MaBan'],2),eq(order(oid)['GhiChu'],'Ít cay'),eq(stock(),before)))
 tc('HN05','Order trước gộp bị vô hiệu phiên bản',lambda:pay(oid,409,old['PhienBan'],old['subtotal']))
 tc('HN06','Từ chối gộp nhóm đã tồn tại',lambda:merge([2,3],3,8,status=409))
 tc('HN07','Thanh toán nhóm giữ nhãn bàn và giải phóng cả hai',lambda:(eq(call(k,f'bill?id={pay(oid)["id"]}')['TenBan'],'Bàn 01 + Bàn 02'),eq(tb(1)['MaTTBan'],'empty'),eq(tb(2)['MaTTBan'],'empty')))
 x=create(3,[item(1,2,1,'ít cay'),item(2,1,0)],'Ghi chú A'); y=create(4,[item(1,3,2,'ít cay'),item(3,1,1)],'Ghi chú B');before=stock();mov=movements();total=order(x)['subtotal']+order(y)['subtotal'];oldy=order(y);oldx=order(x)
 tc('HN08','Hai order độc lập hợp nhất theo bàn chính người dùng chọn',lambda:(merge([3,4],4,10,c=w),eq(tb(3)['MaOrder'],y),eq(tb(4)['MaOrder'],y),eq(order(y)['subtotal'],total)))
 tc('HN09','Cộng món cùng giá/ghi chú, giữ số đã lên và ghi chú hai order',lambda:(eq([(z['SoLuong'],z['DaPhucVu']) for z in order(y)['items'] if z['MaMon']==1],[(5,3)]),eq('Ghi chú A' in order(y)['GhiChu'] and 'Ghi chú B' in order(y)['GhiChu'],True)))
 tc('HN10','Gộp không đổi tồn thực, lượng giữ và số phiếu kho',lambda:(eq(stock(),before),eq(movements(),mov)))
 tc('HN11','Order nguồn lưu lịch sử, khóa chỉnh sửa, hủy và thanh toán',lambda:(eq(order(x)['MaOrderGop'],y),eq(order(x)['subtotal'],oldx['subtotal']),update(oldx,payload(oldx),status=409),pay(x,409),call(k,'cancel-order',{'id':x,'version':oldx['PhienBan'],'reason':'Test'},409)))
 tc('HN12','Không dùng xác nhận thanh toán cũ của bàn chính',lambda:pay(y,409,oldy['PhienBan'],oldy['subtotal']))
 tc('HN13','Thanh toán hợp nhất chỉ trừ kho một lần, không tạo hóa đơn nguồn',lambda:(pay(y),pay(y,409),eq(movements(),mov+1),eq(stock(),{n:(v[0]-v[1],0) for n,v in before.items()}),eq(tb(3)['MaTTBan'],'empty'),eq(tb(4)['MaTTBan'],'empty')))
 # Cùng món, khác giá hoặc ghi chú: giữ dòng riêng và mã dòng độc lập.
 x=create(5,[item(1,1,1,'ít cay'),item(2,1,0,'ít đá')]);call(a,'menu',{'id':1,'name':'Bún Thái hải sản','category':1,'price':60000,'active':1,'description':'Tôm, mực, bún'});y=create(6,[item(1,1,0,'ít cay'),item(2,1,1,'không đá')]);total=order(x)['subtotal']+order(y)['subtotal'];before=stock()
 tc('HN14','Khác đơn giá hoặc ghi chú giữ từng dòng riêng, không sai tiền',lambda:(merge([5,6],5,10),eq(len(order(x)['items']),4),eq(order(x)['subtotal'],total),eq(sorted(z['DonGiaTaiThoiDiem'] for z in order(x)['items'] if z['MaMon']==1),[55000,60000]),eq(stock(),before)))
 def change_line():
  o=order(x);line=next(z for z in o['items'] if z['MaMon']==1 and z['DonGiaTaiThoiDiem']==60000);call(k,'correct-serving',{'id':x,'dish':1,'line':line['MaDong'],'version':o['PhienBan'],'served':0,'reason':'Chưa lên'},400);items=payload(o);next(z for z in items if z['line']==line['MaDong'])['served']=1;update(o,items);eq([z['DaPhucVu'] for z in order(x)['items'] if z['MaMon']==1],[1,1]);o=order(x);call(k,'correct-serving',{'id':x,'dish':1,'line':line['MaDong'],'version':o['PhienBan'],'served':0,'reason':'Bấm nhầm'});eq([z['DaPhucVu'] for z in order(x)['items'] if z['MaMon']==1],[1,0]);eq(stock(),before)
 tc('HN15','UC07 cập nhật và sửa xác nhận đúng một dòng trong món trùng',change_line)
 tc('HN16','API cũ thiếu mã dòng khi có món trùng bị chặn',lambda:update(order(x),[item(1)],status=409))
 tc('HN17','Hủy order gộp tính đúng hao hụt nhiều dòng cùng món',lambda:(call(k,'cancel-order',{'id':x,'version':order(x)['PhienBan'],'reason':'Khách hủy'}),eq(stock()[1][0],before[1][0]-150),eq(tb(5)['MaTTBan'],'empty'),eq(tb(6)['MaTTBan'],'empty')))
 x=create(7,[item(1)]);y=create(8,[item(2)]);snapshot=snap([7,8]);update(order(x),[item(1,2)]);before=stock()
 tc('HN18','Phiên bản thay đổi sau chọn bàn: từ chối, không mất order',lambda:(merge([7,8],8,8,status=409,snapshot=snapshot),eq(tb(7)['MaOrder'],x),eq(tb(8)['MaOrder'],y),eq(stock(),before)))
 tc('HN19','Bàn đặt trước, khác tầng, thiếu sức chứa, sai quyền bị chặn',lambda:(book(k,1),merge([1,2],2,status=409),call(k,'cancel-reservation',{'table':1}),merge([1,9],1,status=400),merge([1,2],1,99,status=400),merge([1,2],1,c=s,status=403)))
 tc('HN20','Đúng giờ ngừng nhận món chặn cả gộp bàn trống lẫn order',lambda:(clock.__setitem__(0,clock[0].replace(hour=21,minute=30)),merge([7,8],7,status=409),merge([1,2],1,status=409),clock.__setitem__(0,clock[0].replace(hour=12,minute=0))))
 # Khi một thu ngân đã thanh toán trong lúc người kia xác nhận gộp, snapshot cũ bị từ chối.
 snapshot=snap([7,8]);pay(x)
 tc('HN21','Thanh toán trước khi gộp: không gộp order đã chốt',lambda:(merge([7,8],8,status=409,snapshot=snapshot),eq(tb(7)['MaTTBan'],'empty'),eq(tb(8)['MaOrder'],y)))
 tc('HN22','CSDL đọc lại sau khởi động, khóa ngoại và 21 bảng',lambda:(init(),eq(call(w,f'order?id={y}')['MaTTOrder'],'open'),(lambda c:(eq(list(c.execute('PRAGMA foreign_key_check')),[]),eq(c.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0],21),c.close()))(connect())))
 # Giả lập lỗi ghi ở cuối giao dịch để kiểm chứng rollback cả order nguồn.
 z1=create(1,[item(1)]);z2=create(2,[item(2)]);before=stock();o1=order(z1);o2=order(z2)
 def rollback_test():
  with connect() as c:c.execute("CREATE TRIGGER test_abort_merge BEFORE INSERT ON CT_NHOM_BAN WHEN NEW.MaBan=2 BEGIN SELECT RAISE(ABORT,'test rollback'); END")
  try:merge([1,2],1,status=409);eq(order(z1),o1);eq(order(z2),o2);eq(stock(),before);eq(tb(1).get('MaNhom'),None);eq(tb(2).get('MaNhom'),None)
  finally:
   with connect() as c:c.execute('DROP TRIGGER test_abort_merge')
 tc('HN23','Lỗi ghi cuối giao dịch rollback order, nhóm và kho',rollback_test)
 def concurrent_test():
  ss=snap([1,2]);o=order(z2);other=TestClient(app);call(other,'login',{'username':'thungan','password':'Soft@123'})
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   f=pool.submit(k.post,'/api/merge-tables',json={'tables':[1,2],'primary':1,'guests':8,'snapshot':ss});g=pool.submit(other.post,'/api/pay',json={'id':z2,'version':o['PhienBan'],'expected_total':o['subtotal'],'method':'transfer','transfer_confirmed':True});codes=sorted([f.result().status_code,g.result().status_code])
  eq(codes,[200,409]);
  if f.result().status_code==200: eq(tb(2)['MaOrder'],z1);eq(order(z2)['MaOrderGop'],z1)
  else: eq(tb(2)['MaTTBan'],'empty');eq(order(z2)['MaTTOrder'],'paid');eq(tb(1)['MaOrder'],z1)
 tc('HN24','Gộp đồng thời thanh toán: chỉ một giao dịch thành công',concurrent_test)
 (root/'docs'/'test-merge-orders.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
 print('Kết quả:',sum(z['result']=='PASS' for z in results),'/',len(results));sys.exit(0 if all(z['result']=='PASS' for z in results) else 1)

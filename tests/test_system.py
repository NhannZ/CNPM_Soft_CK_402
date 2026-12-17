"""Kiểm thử API qua ASGI TestClient và CSDL riêng, không thay đổi dữ liệu demo."""
import os,sys,tempfile,time,json,sqlite3
from pathlib import Path
from datetime import datetime,timedelta
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient

def run():
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/'test.db';os.environ['SOFT_DB']=str(db)
        from app import app
        from db import init,local_now
        import services
        services.shop_now=lambda: local_now().replace(hour=12,minute=0,second=0,microsecond=0)
        init()
        results=[]
        class Client:
            def __init__(self):self.c=TestClient(app)
            def call(self,path,data=None):return self.c.get('/api/'+path) if data is None else self.c.post('/api/'+path,json=data)
            def ok(self,path,data=None):
                r=self.call(path,data);assert r.status_code==200,(path,r.status_code,r.text);return r.json()
            def bad(self,path,data=None,status=400):
                r=self.call(path,data);assert r.status_code==status,(path,r.status_code,r.text);return r.json()
        a,w,k,s,x=[Client() for _ in range(5)]
        def tc(code,name,fn):
            t=time.perf_counter()
            try:fn();state='PASS';detail='Đúng kết quả mong đợi'
            except Exception as e:state='FAIL';detail=str(e)
            results.append(dict(id=code,name=name,result=state,detail=detail,ms=round((time.perf_counter()-t)*1000,1)));print(code,state,name,detail if state=='FAIL' else '')
        def login(c,u):return c.ok('login',{'username':u,'password':'Soft@123'})
        def eq(a,b):assert a==b,(a,b)
        tc('TC01','Chưa đăng nhập bị chặn',lambda:x.bad('tables',status=401))
        tc('TC02','Mật khẩu sai bị từ chối',lambda:x.bad('login',{'username':'admin','password':'wrong'},401))
        tc('TC03','Đăng nhập bốn vai trò',lambda:[login(c,u) for c,u in [(a,'admin'),(w,'phucvu'),(k,'thungan'),(s,'kho')]])
        tc('TC04','Phục vụ không được truy cập tài khoản',lambda:w.bad('users',status=403))
        tc('TC05','Tra cứu thực đơn',lambda:eq(len(w.ok('menu')),8))
        arrival=(services.shop_now()+timedelta(hours=1)).isoformat(timespec='minutes')
        tc('TC06','Đặt bàn vượt sức chứa bị chặn',lambda:w.bad('reserve',{'table':1,'guests':99,'name':'Khách','arrival':arrival}))
        tc('TC07','Đặt bàn và không đặt trùng',lambda:(w.ok('reserve',{'table':1,'guests':3,'name':'Khách demo','arrival':arrival}),w.bad('reserve',{'table':1,'guests':2,'name':'Khách khác','arrival':arrival},409)))
        tc('TC08','Nhận khách đã đặt',lambda:w.ok('seat',{'table':1}))
        order={'table':1,'items':[{'id':1,'qty':2,'served':0},{'id':2,'qty':2,'served':0}]}
        oid=[];tc('TC09','Tạo order 2 bún, 2 trà',lambda:oid.append(w.ok('save-order',order)['id']))
        if not oid:raise RuntimeError('Tạo order thất bại')
        oid=oid[0]
        tc('TC10','Không tạo hai order mở trên cùng bàn',lambda:w.bad('save-order',order,409))
        tc('TC11','Giữ nguyên liệu nhưng chưa trừ tồn',lambda:(eq(s.ok('stock')[0]['SoLuongTon'],10500),eq(s.ok('stock')[0]['Reserved'],300)))
        tc('TC12','Order vượt tồn bị rollback',lambda:(w.bad('save-order',{'table':2,'items':[{'id':1,'qty':999,'served':0}]},409),eq(w.ok('tables')[1]['MaTTBan'],'empty')))
        tc('TC13','Cập nhật trạng thái món đã phục vụ',lambda:w.ok('save-order',{**order,'id':oid,'version':2,'items':[{'id':1,'qty':2,'served':2},{'id':2,'qty':2,'served':2}]}))
        tc('TC14','Phục vụ không được hủy món đã lên',lambda:w.bad('save-order',{'table':1,'id':oid,'version':3,'items':[{'id':2,'qty':2,'served':2}]},403))
        tc('TC15','Không sửa định lượng khi đang có order',lambda:s.bad('recipe',{'id':1,'items':[{'id':1,'qty':1}]},409))
        tc('TC16','Voucher sai bị từ chối',lambda:k.bad(f'quote?id={oid}&voucher=SAI'))
        tc('TC17','Voucher 10% tính đúng 144.000',lambda:eq(k.ok(f'quote?id={oid}&voucher=VCP10')['total'],144000))
        tc('TC18','Tiền khách đưa thiếu không lập hóa đơn',lambda:(k.bad('pay',{'id':oid,'version':3,'expected_total':144000,'voucher':'VCP10','method':'cash','cash':100000}),eq(len(k.ok('invoices')),0)))
        tc('TC19','Phục vụ không được chốt hóa đơn',lambda:w.bad('pay',{'id':oid,'method':'cash','cash':160000},403))
        hid=[];tc('TC20','Thanh toán đúng và trả tiền thừa',lambda:hid.append(k.ok('pay',{'id':oid,'version':3,'expected_total':144000,'voucher':'VCP10','method':'cash','cash':150000})['id']))
        if not hid:raise RuntimeError('Thanh toán lỗi')
        hid=hid[0]
        tc('TC21','Hóa đơn và số tiền thừa đúng',lambda:(eq(k.ok(f'bill?id={hid}')['TienThua'],6000),eq(k.ok(f'bill?id={hid}')['TongThanhToan'],144000)))
        tc('TC22','Thanh toán lần hai bị chặn',lambda:k.bad('pay',{'id':oid,'method':'cash','cash':160000},409))
        tc('TC23','Bàn trống và tồn kho giảm đúng một lần',lambda:(eq(w.ok('tables')[0]['MaTTBan'],'empty'),eq(s.ok('stock')[0]['SoLuongTon'],10200),eq(s.ok('stock')[0]['Reserved'],0)))
        tc('TC24','Nhập kho 1,25 kg',lambda:(s.ok('movement',{'type':'in','reason':'NCC demo','items':[{'id':1,'qty':1.25,'price':150000}]}),eq(s.ok('stock')[0]['SoLuongTon'],11450)))
        tc('TC25','Xuất quá tồn bị chặn',lambda:s.bad('movement',{'type':'out','reason':'Hỏng','items':[{'id':1,'qty':99}]},409))
        tc('TC26','Kiểm kê đúng số lượng thực tế',lambda:(s.ok('movement',{'type':'adjust','reason':'Kiểm kê','items':[{'id':1,'qty':9.5}]}),eq(s.ok('stock')[0]['SoLuongTon'],9500)))
        tc('TC27','Báo cáo đúng doanh thu và món bán',lambda:(eq(a.ok('report')['revenue'],144000),eq(a.ok('report')['count'],1)))
        tc('TC28','Cập nhật thực đơn, giữ giá hóa đơn cũ',lambda:(a.ok('menu',{'id':1,'name':'Bún Thái hải sản','category':1,'price':60000,'active':1}),eq(k.ok(f'bill?id={hid}')['items'][0]['DonGiaTaiThoiDiem'],55000)))
        tc('TC29','Voucher vượt 100% bị chặn',lambda:a.bad('voucher',{'code':'OVER','name':'Sai','type':'PERCENT','value':101,'start':'2026-01-01','end':'2027-01-01','minimum':0,'active':1}))
        tc('TC30','Nhật ký có đúng thu ngân thanh toán',lambda:eq(next(l for l in a.ok('logs') if l['HanhDong']=='Thanh toán')['TenDangNhap'],'thungan'))
        tc('TC31','Đổi mật khẩu và thu hồi phiên cũ',lambda:(w.ok('password',{'old':'Soft@123','new':'Soft@456','confirm':'Soft@456'}),w.bad('me',status=401),w.ok('login',{'username':'phucvu','password':'Soft@456'})))
        tc('TC32','Đăng xuất thu hồi phiên',lambda:(w.ok('logout',{}),w.bad('me',status=401)))
        tc('TC33','Khóa tài khoản và chặn đăng nhập',lambda:(a.ok('user',{'id':4,'name':'Nhân viên kho','username':'kho','role':'stock','phone':'','password':'','active':0}),s.bad('me',status=401),s.bad('login',{'username':'kho','password':'Soft@123'},401)))
        tc('TC34','Ràng buộc FK và toàn vẹn cơ sở dữ liệu',lambda:(eq(sqlite3.connect(db).execute('PRAGMA integrity_check').fetchone()[0],'ok'),eq(sqlite3.connect(db).execute('PRAGMA foreign_key_check').fetchall(),[])))
        tc('TC35','Dữ liệu hóa đơn đọc lại từ kết nối mới',lambda:eq(sqlite3.connect(db).execute('SELECT TongThanhToan FROM HOA_DON WHERE MaHD=?',(hid,)).fetchone()[0],144000))
        (ROOT/'docs'/'test-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8');print('Kết quả:',sum(x['result']=='PASS' for x in results),'/',len(results));return all(x['result']=='PASS' for x in results) and len(results)==35
if __name__=='__main__':sys.exit(0 if run() else 1)

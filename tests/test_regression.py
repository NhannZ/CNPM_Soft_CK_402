"""Kiểm thử bổ sung phiên bản 2; dữ liệu tạm độc lập."""
import os,sys,tempfile,json
from pathlib import Path
from datetime import datetime,timedelta
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient

def run():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['SOFT_DB']=str(Path(tmp)/'test.db')
        from app import app
        from db import init,local_now
        import services
        services.shop_now=lambda: local_now().replace(hour=12,minute=0,second=0,microsecond=0)
        init()
        a,w,k,s=[TestClient(app) for _ in range(4)]
        def call(c,kind,data=None,status=200):
            r=c.get('/api/'+kind) if data is None else c.post('/api/'+kind,json=data)
            assert r.status_code==status,(kind,r.status_code,r.text)
            return r.json()
        for c,u in zip((a,w,k,s),('admin','phucvu','thungan','kho')): call(c,'login',{'username':u,'password':'Soft@123'})
        results=[]
        def tc(id,name,fn):
            try:fn();result='PASS';detail='Đúng kết quả mong đợi'
            except Exception as e:result='FAIL';detail=str(e)
            results.append(dict(id=id,name=name,result=result,detail=detail));print(id,result,name,detail if result=='FAIL' else '')
        def eq(a,b):assert a==b,(a,b)
        oid=call(w,'save-order',{'table':1,'items':[{'id':1,'qty':2,'served':2}]})['id']
        def state():return call(w,f'order?id={oid}')
        def update(c,qty,served,**extra):return call(c,'save-order',{'id':oid,'version':state()['PhienBan'],'table':1,'items':[{'id':1,'qty':qty,'served':served}],**extra},status=extra.get('status',200))
        def served():return state()['items'][0]['DaPhucVu']
        def stock():return call(s,'stock')[0]['SoLuongTon']
        tc('R01','Phục vụ không thể hạ số món đã mang lên',lambda:(update(w,2,0,status=409),eq(served(),2)))
        tc('R02','Thu ngân không thể hạ số món đã mang lên mà giữ số lượng',lambda:(update(k,2,0,status=409),eq(served(),2)))
        tc('R03','Hủy món đã phục vụ ghi hao hụt đúng một lần',lambda:(update(k,1,1,reason='Khách trả món'),eq(stock(),10350),eq(served(),1)))
        tc('R04','Phiên bản order cũ không được hủy',lambda:(call(k,'cancel-order',{'id':oid,'version':1,'reason':'Thử'},409),eq(state()['MaTTOrder'],'open')))
        tc('R05','Số tiền hiển thị cũ không được chốt',lambda:(call(k,'pay',{'id':oid,'version':state()['PhienBan'],'method':'cash','cash':60000,'expected_total':50000},409),eq(stock(),10350),eq(len(call(k,'invoices')),0)))
        tc('R06','Thanh toán đúng số tiền, trừ phần nguyên liệu còn lại',lambda:(call(k,'pay',{'id':oid,'version':state()['PhienBan'],'method':'cash','cash':60000,'expected_total':55000}),eq(stock(),10200),eq(len(call(k,'invoices')),1)))
        tc('R07','Khoảng ngày không hợp lệ bị chặn',lambda:call(a,'report?start=abc&end=xyz',status=400))
        tc('R08','Không nhận giờ đặt bàn có múi giờ không hỗ trợ',lambda:call(w,'reserve',{'table':2,'guests':2,'name':'Khách','arrival':'2030-01-01T12:00:00+07:00'},400))
        def release():
            arrival=(services.shop_now()+timedelta(hours=1)).isoformat(timespec='minutes')
            call(w,'reserve',{'table':2,'guests':2,'name':'Khách','arrival':arrival});call(w,'seat',{'table':2});call(w,'release-table',{'table':2,'reason':'Khách rời đi chưa gọi món'});eq(call(w,'tables')[1]['MaTTBan'],'empty')
        tc('R09','Trả bàn đã nhận khách nhưng chưa tạo order',release)
        def blocked_release():
            call(w,'save-order',{'table':2,'items':[{'id':1,'qty':1,'served':0}]});call(w,'release-table',{'table':2,'reason':'Thử trả bàn'},409);eq(call(w,'tables')[1]['MaTTBan'],'busy')
        tc('R10','Không trả bàn nếu có order đang mở',blocked_release)
        (ROOT/'docs'/'test-regression.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
        print('Kết quả:',sum(x['result']=='PASS' for x in results),'/',len(results))
        return all(x['result']=='PASS' for x in results)
if __name__=='__main__':sys.exit(0 if run() else 1)

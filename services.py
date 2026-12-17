"""Tầng nghiệp vụ: phân quyền, quản lý bàn, order, thanh toán và kho."""
from db import *
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date, time, timezone
import unicodedata
import json
from unit_conversion import convert, archived, ConversionError
class Error(Exception):
    def __init__(self,msg,status=400): self.msg=msg; self.status=status

def shop_now():
    """Thời gian nghiệp vụ của quán, UTC+7; không phụ thuộc múi giờ máy khách."""
    return local_now()

def operating(c, at=None):
    t=at or shop_now()
    params={r['MaTS']:r['GiaTri'] for r in rows(c,'SELECT * FROM THAM_SO')}
    opening=time.fromisoformat(params['TS_GIO_MO_CUA']); closing=time.fromisoformat(params['TS_GIO_DONG_CUA'])
    start=datetime.combine(t.date(),opening); end=datetime.combine(t.date(),closing)
    cutoff=end-timedelta(minutes=int(params['TS_NGUNG_ORDER']))
    manual=params['TS_TRANG_THAI_QUAN']=='closed'
    state='closed' if manual or not start<=t<end else 'last_call' if t>=cutoff else 'open'
    return dict(state=state,can_order=state=='open',manual_closed=manual,opening=opening.strftime('%H:%M'),closing=closing.strftime('%H:%M'),cutoff=cutoff.strftime('%H:%M'),lead=int(params['TS_NGUNG_ORDER']),now=t.isoformat(timespec='seconds'),open_at=start.isoformat(timespec='minutes'),cutoff_at=cutoff.isoformat(timespec='minutes'),close_at=end.isoformat(timespec='minutes'))

def require_order_time(c):
    o=operating(c)
    if not o['can_order']: raise Error(f"Quán không nhận món lúc này. Giờ nhận món: {o['opening']} đến trước {o['cutoff']} (giờ Việt Nam).",409)

def valid_arrival(c, arrival):
    t=shop_now()
    try:
        dt=datetime.fromisoformat(arrival)
        if dt.tzinfo is not None or dt<t: raise ValueError()
    except (ValueError,TypeError): raise Error('Giờ đến phải là thời điểm tương lai, theo giờ Việt Nam.')
    o=operating(c,dt)
    if not (o['open_at'] <= dt.isoformat(timespec='minutes') < o['cutoff_at']) or (dt.date()==t.date() and o['manual_closed']):
        raise Error(f"Chỉ đặt bàn trong giờ nhận món {o['opening']} đến trước {o['cutoff']}; quán đang đóng thủ công không nhận đặt hôm nay.",409)
    return dt

def require(u,*roles):
    if u['MaVaiTro'] not in ('admin',*roles): raise Error('Tài khoản không có quyền thực hiện thao tác này.',403)
def txt(d,k,maxlen=200,required=True):
    v=str(d.get(k,'')).strip()
    if (required and not v) or len(v)>maxlen: raise Error('Thông tin '+k+' không hợp lệ.')
    return v
def num(d,k,minimum=0,maximum=10**9,scale=1):
    try:
        v=Decimal(str(d.get(k,'')))*scale
        if not v.is_finite() or v!=v.to_integral_value() or not minimum<=v<=maximum: raise ValueError()
        return int(v)
    except (ValueError,InvalidOperation,TypeError): raise Error('Giá trị '+k+' không hợp lệ.')
def get(c,table,key,value):
    r=one(c,f'SELECT * FROM {table} WHERE {key}=?',(value,))
    if r is None: raise Error('Không tìm thấy dữ liệu.',404)
    return r
def audit(c,u,action,obj,detail): c.execute('INSERT INTO NHAT_KY_HOAT_DONG(MaTK,ThoiGian,HanhDong,DoiTuong,NoiDung) VALUES(?,?,?,?,?)',(u['MaTK'],now(),action,obj,detail))
def open_order(c,id):
    o=get(c,'[ORDER]','MaOrder',id)
    if o.get('MaOrderGop'): raise Error(f"Order đã gộp vào order #{o['MaOrderGop']}. Hãy mở order chung.",409)
    if o['MaTTOrder']!='open': raise Error('Order đã đóng, không thể thay đổi.',409)
    return o
def reserved(c):
    return {r['MaNL']:r['qty'] for r in rows(c,"SELECT d.MaNL,SUM(d.SoLuongDung*ct.SoLuong) qty FROM CT_ORDER ct JOIN [ORDER] o USING(MaOrder) JOIN DINH_LUONG_MON d USING(MaMon) WHERE o.MaTTOrder='open' GROUP BY d.MaNL")}
def check_stock(c):
    for id,qty in reserved(c).items():
        r=get(c,'NGUYEN_LIEU','MaNL',id)
        if not r['TrangThai'] or qty>r['SoLuongTon']: raise Error(f"Không đủ nguyên liệu khả dụng: {r['TenNL']}.",409)
def consume_cancelled(c,u,removed,reason):
    # Món đã phục vụ và bị hủy được ghi nhận xuất hao hụt, không hoàn nguyên kho.
    amounts={}
    for mid,n in removed.items():
        for r in rows(c,'SELECT MaNL,SoLuongDung FROM DINH_LUONG_MON WHERE MaMon=?',(mid,)):
            amounts[r['MaNL']]=amounts.get(r['MaNL'],0)+r['SoLuongDung']*n
    if not amounts:return
    pid=c.execute("INSERT INTO PHIEU_KHO(Loai,MaNV,NgayLap,LyDo) VALUES('out',?,?,?)",(u['MaNV'],now(),'Hủy món đã phục vụ: '+reason)).lastrowid
    for id,q in amounts.items():
        if get(c,'NGUYEN_LIEU','MaNL',id)['SoLuongTon']<q:raise Error('Tồn kho không đủ ghi nhận hao hụt.',409)
        c.execute('UPDATE NGUYEN_LIEU SET SoLuongTon=SoLuongTon-? WHERE MaNL=?',(q,id));c.execute('INSERT INTO CT_PHIEU_KHO VALUES(?,?,?,0)',(pid,id,-q))
# UC07: xác nhận phục vụ và sửa xác nhận nhầm là hai thao tác riêng biệt.
SERVING_UNDO_MINUTES = 5

def serving_event(c,u,oid,mid,before,after,action='Xác nhận phục vụ',reason=''):
    audit(c,u,action,f'Order {oid} / Món {mid}',json.dumps({'before':before,'after':after,'reason':reason},ensure_ascii=False))

def serving_correction_floor(c,u,oid,item):
    """Quản lý/thu ngân được hiệu chỉnh order mở; phục vụ chỉ hoàn tác xác nhận gần nhất của mình."""
    served=item['DaPhucVu']
    if u['MaVaiTro'] in ('admin','cashier'): return 0
    if u['MaVaiTro']!='waiter' or served<=0: return served
    event=one(c,"SELECT * FROM NHAT_KY_HOAT_DONG WHERE DoiTuong=? AND HanhDong IN ('Xác nhận phục vụ','Sửa xác nhận phục vụ','Điều chỉnh do hủy món','Hợp nhất trạng thái phục vụ') ORDER BY MaNK DESC LIMIT 1",(f'Order {oid} / Món {item["MaDong"]}',))
    if event and event['MaTK']==u['MaTK'] and event['HanhDong']=='Xác nhận phục vụ':
        try:
            elapsed=local_now()-datetime.fromisoformat(event['ThoiGian']); info=json.loads(event['NoiDung'])
            if timedelta(0)<=elapsed<=timedelta(minutes=SERVING_UNDO_MINUTES) and info['after']==served:
                return max(0,min(served,int(info['before'])))
        except (ValueError,TypeError,KeyError): pass
    return served

def active_group(c, table):
    return one(c, "SELECT n.* FROM NHOM_BAN n JOIN CT_NHOM_BAN ct USING(MaNhom) WHERE ct.MaBan=? AND n.ThoiGianKetThuc IS NULL", (table,))
def group_members(c, gid):
    return rows(c, 'SELECT b.MaBan,b.TenBan,b.SucChua,b.KhuVuc FROM CT_NHOM_BAN ct JOIN BAN b USING(MaBan) WHERE ct.MaNhom=? ORDER BY b.MaBan', (gid,))
def group_label(c, gid):
    return ' + '.join(b['TenBan'] for b in group_members(c,gid))
def finish_group(c, group):
    c.execute("UPDATE BAN SET MaTTBan='empty' WHERE MaBan IN (SELECT MaBan FROM CT_NHOM_BAN WHERE MaNhom=?)", (group['MaNhom'],))
    c.execute('UPDATE NHOM_BAN SET ThoiGianKetThuc=? WHERE MaNhom=? AND ThoiGianKetThuc IS NULL', (now(),group['MaNhom']))
def finish_order_tables(c, order):
    group=one(c,'SELECT * FROM NHOM_BAN WHERE MaOrder=? AND ThoiGianKetThuc IS NULL',(order['MaOrder'],))
    if group: finish_group(c,group)
    else: c.execute("UPDATE BAN SET MaTTBan='empty' WHERE MaBan=?",(order['MaBan'],))
def historical_group_label(c, order_id, fallback):
    g=one(c,'SELECT MaNhom FROM NHOM_BAN WHERE MaOrder=?',(order_id,))
    return group_label(c,g['MaNhom']) if g else fallback

def order_detail(c,id):
    o=one(c,'SELECT o.*,b.TenBan,n.HoTen FROM [ORDER] o JOIN BAN b USING(MaBan) JOIN NHAN_VIEN n USING(MaNV) WHERE MaOrder=?',(id,))
    if not o: raise Error('Không tìm thấy order.',404)
    o['TenBan']=historical_group_label(c,id,o['TenBan']); o['items']=rows(c,'SELECT ct.*,ct.TenMonTaiThoiDiem AS TenMon FROM CT_ORDER ct WHERE MaOrder=? ORDER BY MaDong',(id,)); o['subtotal']=sum(i['SoLuong']*i['DonGiaTaiThoiDiem'] for i in o['items']); return o
def quote(c,id,code=''):
    o=open_order(c,id); subtotal=order_detail(c,id)['subtotal']; discount=0; code=code.strip().upper()
    if not subtotal and not c.execute('SELECT 1 FROM CT_ORDER WHERE MaOrder=?',(id,)).fetchone(): raise Error('Order chưa có món.')
    if code:
        v=one(c,'SELECT * FROM VOUCHER WHERE MaVoucher=?',(code,)); today=str(local_now().date())
        if not v or not v['TrangThai'] or not v['NgayBatDau']<=today<=v['NgayKetThuc'] or subtotal<v['DonToiThieu']: raise Error('Voucher không hợp lệ, hết hạn hoặc chưa đủ giá trị tối thiểu.')
        discount=min(subtotal,int((Decimal(subtotal)*v['GiaTriGiam']/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP)) if v['LoaiGiam']=='PERCENT' else v['GiaTriGiam'])
    vat=int(get(c,'THAM_SO','MaTS','TS_VAT')['GiaTri']); tax=int((Decimal(subtotal-discount)*vat/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    return {'subtotal':subtotal,'discount':discount,'tax':tax,'total':subtotal-discount+tax,'voucher':code or None}
def bill(c,id):
    h=one(c,'SELECT h.*,b.TenBan,n.HoTen FROM HOA_DON h JOIN [ORDER] o USING(MaOrder) JOIN BAN b USING(MaBan) JOIN NHAN_VIEN n ON h.MaNV=n.MaNV WHERE h.MaHD=?',(id,))
    if not h: raise Error('Không tìm thấy hóa đơn.',404)
    h['TenBan']=historical_group_label(c,h['MaOrder'],h['TenBan']); h['items']=order_detail(c,h['MaOrder'])['items']; return h

def read(c,u,kind,q):
    if kind=='operating': return operating(c)
    if kind=='tables':
        require(u,'waiter','cashier'); data=rows(c,"SELECT b.*,o.MaOrder,o.PhienBan AS OrderVersion,d.MaDat,d.TenKhach,d.GioDen,d.SoKhach,COALESCE((SELECT SUM(SoLuong*DonGiaTaiThoiDiem) FROM CT_ORDER WHERE MaOrder=o.MaOrder),0) Tong FROM BAN b LEFT JOIN [ORDER] o ON b.MaBan=o.MaBan AND o.MaTTOrder='open' LEFT JOIN DAT_BAN d ON b.MaBan=d.MaBan AND d.TrangThai='booked' ORDER BY b.MaBan")
        by_id={b['MaBan']:b for b in data}
        for g in rows(c,'SELECT * FROM NHOM_BAN WHERE ThoiGianKetThuc IS NULL'):
            members=group_members(c,g['MaNhom']); lead=by_id[g['MaBanChinh']]; label=' + '.join(b['TenBan'] for b in members)
            for member in members:
                b=by_id[member['MaBan']]; b.update(MaNhom=g['MaNhom'],MaBanChinh=g['MaBanChinh'],TenNhom=label,SucChuaNhom=sum(x['SucChua'] for x in members),SoKhachNhom=g['SoKhach'],MaOrder=lead['MaOrder'],OrderVersion=lead['OrderVersion'],Tong=lead['Tong'])
        return data
    if kind=='menu':
        require(u,'waiter','cashier','stock'); rr=reserved(c); result=rows(c,'SELECT m.*,d.TenDM FROM MON_AN m JOIN DANH_MUC_MON d USING(MaDM) ORDER BY m.MaDM,m.MaMon')
        for m in result:
            rec=rows(c,'SELECT d.*,n.SoLuongTon,n.TrangThai FROM DINH_LUONG_MON d JOIN NGUYEN_LIEU n USING(MaNL) WHERE MaMon=?',(m['MaMon'],)); m['available']=min([max(0,(i['SoLuongTon']-rr.get(i['MaNL'],0))//i['SoLuongDung']) if i['TrangThai'] else 0 for i in rec],default=0)
            m['recipe_count']=len(rec)
            m['availability_reason']='Ngừng bán' if not m['TrangThai'] else 'Chưa có định lượng' if not rec else 'Thiếu nguyên liệu khả dụng' if not m['available'] else 'Có thể gọi món'
            if not m['TrangThai']: m['available']=0
        return result
    if kind=='categories': return rows(c,'SELECT * FROM DANH_MUC_MON ORDER BY MaDM')
    if kind=='order':
        require(u,'waiter','cashier'); o=order_detail(c,int(q['id']))
        for item in o['items']:
            item['CorrectionMin']=serving_correction_floor(c,u,o['MaOrder'],item) if o['MaTTOrder']=='open' else item['DaPhucVu']
        return o
    if kind=='quote': require(u,'cashier'); return quote(c,int(q['id']),q.get('voucher',''))
    if kind=='bill': require(u,'cashier'); return bill(c,int(q['id']))
    if kind=='invoices':
        require(u,'cashier'); start=q.get('start') or '0001-01-01'; end=q.get('end') or '9999-12-31'
        try: date.fromisoformat(start); date.fromisoformat(end)
        except ValueError: raise Error('Ngày hóa đơn không hợp lệ.')
        if start>end: raise Error('Khoảng ngày không hợp lệ.')
        data=rows(c,'SELECT h.*,b.TenBan,n.HoTen FROM HOA_DON h JOIN [ORDER] o USING(MaOrder) JOIN BAN b USING(MaBan) JOIN NHAN_VIEN n ON h.MaNV=n.MaNV WHERE date(NgayLap) BETWEEN ? AND ? ORDER BY MaHD DESC',(start,end))
        for h in data: h['TenBan']=historical_group_label(c,h['MaOrder'],h['TenBan'])
        return data
    if kind=='invoice-count': require(u,'cashier'); return one(c,'SELECT COUNT(*) count,MIN(date(NgayLap)) first,MAX(date(NgayLap)) last FROM HOA_DON')
    if kind=='vouchers': require(u); return rows(c,'SELECT * FROM VOUCHER ORDER BY MaVoucher')
    if kind=='stock':
        require(u,'stock'); rr=reserved(c); data=rows(c,'SELECT n.*,d.TenDVT FROM NGUYEN_LIEU n JOIN DON_VI_TINH d USING(MaDVT) ORDER BY MaNL')
        for n in data:
            n['Reserved']=rr.get(n['MaNL'],0); n['Archived']=archived(n['TenNL'])
        return data
    if kind=='units': require(u,'stock'); return rows(c,'SELECT * FROM DON_VI_TINH')
    if kind=='recipes': require(u,'stock'); return rows(c,'SELECT d.*,n.TenNL,n.MaDVT FROM DINH_LUONG_MON d JOIN NGUYEN_LIEU n USING(MaNL) WHERE MaMon=?',(int(q['id']),))
    if kind=='movements': require(u,'stock'); return rows(c,'SELECT p.*,n.HoTen,(SELECT COUNT(*) FROM CT_PHIEU_KHO WHERE MaPhieu=p.MaPhieu) SoDong FROM PHIEU_KHO p JOIN NHAN_VIEN n USING(MaNV) ORDER BY MaPhieu DESC LIMIT 200')
    if kind=='movement': require(u,'stock'); return rows(c,'SELECT ct.*,n.TenNL,n.MaDVT FROM CT_PHIEU_KHO ct JOIN NGUYEN_LIEU n USING(MaNL) WHERE MaPhieu=?',(int(q['id']),))
    if kind=='users': require(u); return rows(c,'SELECT t.MaTK,t.TenDangNhap,t.MaVaiTro,t.TrangThai,n.HoTen,n.SDT FROM TAI_KHOAN t JOIN NHAN_VIEN n USING(MaNV) ORDER BY MaTK')
    if kind=='params': require(u); return rows(c,'SELECT * FROM THAM_SO ORDER BY MaTS')
    if kind=='logs': require(u,'cashier'); return rows(c,"SELECT l.*,t.TenDangNhap FROM NHAT_KY_HOAT_DONG l LEFT JOIN TAI_KHOAN t USING(MaTK) ORDER BY MaNK DESC")
    if kind=='report':
        require(u); start=q.get('start',str(local_now().date())); end=q.get('end',str(local_now().date()));
        try: date.fromisoformat(start); date.fromisoformat(end)
        except ValueError: raise Error('Ngày báo cáo không hợp lệ.')
        if start>end: raise Error('Khoảng thời gian không hợp lệ.')
        args=(start,end); where='date(h.NgayLap) BETWEEN ? AND ?'
        totals=one(c,f'SELECT COUNT(*) count,COALESCE(SUM(TongThanhToan),0) revenue,COALESCE(SUM(TienGiam),0) discount FROM HOA_DON h WHERE {where}',args)
        totals['days']=rows(c,f'SELECT date(NgayLap) day,SUM(TongThanhToan) revenue,COUNT(*) count FROM HOA_DON h WHERE {where} GROUP BY day ORDER BY day',args)
        totals['top']=rows(c,f'SELECT ct.TenMonTaiThoiDiem TenMon,SUM(ct.SoLuong) qty,SUM(ct.SoLuong*ct.DonGiaTaiThoiDiem) gross FROM HOA_DON h JOIN CT_ORDER ct USING(MaOrder) WHERE {where} GROUP BY ct.MaMon,ct.TenMonTaiThoiDiem ORDER BY qty DESC',args)
        totals['tables']=one(c,"SELECT COUNT(*) total,SUM(MaTTBan='empty') empty,SUM(MaTTBan='busy') busy,SUM(MaTTBan='reserved') reserved FROM BAN")
        totals['low']=c.execute('SELECT COUNT(*) FROM NGUYEN_LIEU WHERE TrangThai=1 AND SoLuongTon<=TonToiThieu').fetchone()[0]; return totals
    raise Error('Chức năng không tồn tại.',404)

def setup_prepared(c,u,mid,d):
    """Món bán theo đơn vị tồn kho riêng; không nhập số khả dụng giả tạo."""
    require(u)
    m=get(c,'MON_AN','MaMon',mid)
    if not isinstance(d,dict): raise Error('Thông tin tồn món không hợp lệ.')
    if c.execute('SELECT 1 FROM DINH_LUONG_MON WHERE MaMon=?',(mid,)).fetchone(): raise Error('Món đã có định lượng. Hãy quản lý qua Kho và Định lượng.',409)
    name=txt(d,'stock_name',200); unit=txt(d,'unit',10); get(c,'DON_VI_TINH','MaDVT',unit)
    initial=num(d,'initial',scale=1000); usage=num(d,'usage',1,scale=1000); minimum=num(d,'minimum',scale=1000); cost=num(d,'cost')
    iid=c.execute('INSERT INTO NGUYEN_LIEU(TenNL,MaDVT,TonToiThieu,TrangThai) VALUES(?,?,?,1)',(name,unit,minimum)).lastrowid
    c.execute('INSERT INTO DINH_LUONG_MON VALUES(?,?,?)',(mid,iid,usage))
    if initial: write(c,u,'movement',{'type':'in','reason':'Tồn đầu món '+m['TenMon'],'items':[{'id':iid,'qty':d['initial'],'price':cost}]})
    audit(c,u,'Thiết lập tồn món','Kho',m['TenMon']+' / '+name)
    return {'id':mid,'ingredient':iid,'available':initial//usage}

def write(c,u,kind,d):
    if kind=='password':
        a=get(c,'TAI_KHOAN','MaTK',u['MaTK']); new=txt(d,'new',128)
        if not verify(txt(d,'old',128),a['MatKhauHash']): raise Error('Mật khẩu hiện tại không đúng.')
        if len(new)<8 or new!=d.get('confirm'): raise Error('Mật khẩu mới ít nhất 8 ký tự và phải trùng xác nhận.')
        c.execute('UPDATE TAI_KHOAN SET MatKhauHash=? WHERE MaTK=?',(hash_password(new),u['MaTK'])); c.execute('DELETE FROM PHIEN WHERE MaTK=?',(u['MaTK'],)); audit(c,u,'Đổi mật khẩu','Tài khoản','Đã đổi mật khẩu'); return {}
    if kind=='operating':
        require(u)
        opening=txt(d,'opening',5); closing=txt(d,'closing',5); lead=num(d,'lead',30,60)
        mode=txt(d,'mode',10)
        if mode not in ('auto','closed') or lead not in (30,60): raise Error('Chọn chế độ hợp lệ và 30 hoặc 60 phút.')
        try:
            start=datetime.strptime(opening,'%H:%M'); end=datetime.strptime(closing,'%H:%M')
            if len(opening)!=5 or len(closing)!=5 or end-start<=timedelta(minutes=lead): raise ValueError()
        except ValueError: raise Error('Giờ đóng phải sau giờ mở và đủ thời gian nhận món. Không hỗ trợ ca qua đêm.')
        before=operating(c)
        # Không âm thầm làm mất hoặc vô hiệu hóa đặt chỗ đã có.
        if opening!=before['opening'] or closing!=before['closing'] or lead!=before['lead']:
            cutoff=(end-timedelta(minutes=lead)).time()
            for r in rows(c,"SELECT GioDen, TenKhach FROM DAT_BAN WHERE TrangThai='booked'"):
                dt=datetime.fromisoformat(r['GioDen'])
                if dt>=shop_now() and not start.time()<=dt.time()<cutoff:
                    raise Error('Lịch mới xung đột với đặt bàn hiện có. Hãy xử lý đặt chỗ trước khi đổi giờ.',409)
        for key,value in [('TS_GIO_MO_CUA',opening),('TS_GIO_DONG_CUA',closing),('TS_NGUNG_ORDER',str(lead)),('TS_TRANG_THAI_QUAN',mode)]:
            c.execute('UPDATE THAM_SO SET GiaTri=? WHERE MaTS=?',(value,key))
        audit(c,u,'Cấu hình giờ hoạt động','Hệ thống',f'{opening}–{closing}; ngừng nhận trước {lead} phút; {mode}')
        return operating(c)
    if kind=='merge-tables':
        require(u,'waiter','cashier'); require_order_time(c)
        ids=d.get('tables')
        if not isinstance(ids,list) or not 2<=len(ids)<=12: raise Error('Chọn ít nhất hai bàn.')
        ids=[num({'id':x},'id',1) for x in ids]
        if len(set(ids))!=len(ids): raise Error('Danh sách bàn bị trùng.')
        bs=[get(c,'BAN','MaBan',i) for i in ids]
        if len({b['KhuVuc'] for b in bs})!=1: raise Error('Chỉ gộp các bàn cùng tầng.')
        guests=num(d,'guests',1,sum(b['SucChua'] for b in bs))
        lead=num(d,'primary',1) if 'primary' in d else ids[0]
        if lead not in ids: raise Error('Bàn chính phải thuộc nhóm đã chọn.')
        snapshot=d.get('snapshot'); orders={}
        if snapshot is not None and (not isinstance(snapshot,dict) or set(snapshot)!=set(map(str,ids))): raise Error('Thông tin xác nhận bàn không đầy đủ.',409)
        for b in bs:
            bid=b['MaBan']
            if b['MaTTBan'] not in ('empty','busy') or active_group(c,bid) or one(c,"SELECT MaDat FROM DAT_BAN WHERE MaBan=? AND TrangThai='booked'",(bid,)):
                raise Error('Bàn đã đặt hoặc thuộc nhóm khác. Hãy tải lại sơ đồ.',409)
            o=one(c,"SELECT * FROM [ORDER] WHERE MaBan=? AND MaTTOrder='open'",(bid,))
            if o:
                if b['MaTTBan']!='busy' or one(c,'SELECT MaHD FROM HOA_DON WHERE MaOrder=?',(o['MaOrder'],)): raise Error('Order không còn hợp lệ.',409)
                orders[bid]=o
            current={'status':b['MaTTBan'],'order':o['MaOrder'] if o else None,'version':o['PhienBan'] if o else None}
            if snapshot is None:
                if b['MaTTBan']!='empty' or o: raise Error('Hãy tải sơ đồ và xác nhận thông tin order trước khi gộp bàn đang phục vụ.',409)
            elif snapshot[str(bid)]!=current: raise Error('Bàn hoặc order đã thay đổi. Hãy tải lại sơ đồ trước khi gộp.',409)
        dest=orders.get(lead) or next(iter(orders.values()),None); oid=dest['MaOrder'] if dest else None
        before_reserved=reserved(c)
        if dest:
            notes=[f'{b["TenBan"]}: {orders[b["MaBan"]]["GhiChu"]}' for b in bs if b['MaBan'] in orders and orders[b['MaBan']]['GhiChu']]
            combined='\n'.join(notes) if len(orders)>1 else dest['GhiChu'] or ''
            if len(combined)>4000: raise Error('Ghi chú chung quá dài, hãy rút gọn trước khi gộp.')
            lines=rows(c,'SELECT * FROM CT_ORDER WHERE MaOrder=? ORDER BY MaDong',(oid,)); used={x['MaDong'] for x in lines}
            for source in orders.values():
                sid=source['MaOrder']
                if sid==oid: continue
                for item in rows(c,'SELECT * FROM CT_ORDER WHERE MaOrder=? ORDER BY MaDong',(sid,)):
                    key=lambda x:(x['MaMon'],x['DonGiaTaiThoiDiem'],x['TenMonTaiThoiDiem'],x['GhiChu'] or '')
                    same=next((x for x in lines if key(x)==key(item)),None)
                    if same:
                        same['SoLuong']+=item['SoLuong']; same['DaPhucVu']+=item['DaPhucVu']
                        if same['SoLuong']>1000: raise Error('Số lượng sau gộp vượt giới hạn 1000 phần/dòng.')
                    else:
                        item=dict(item); lid=item['MaDong']
                        if lid in used: lid=max(used|{0})+1
                        used.add(lid); item['MaDong']=lid; lines.append(item)
                # Giữ nguyên chi tiết nguồn để truy vết, không phát sinh hao hụt/hóa đơn.
                c.execute("UPDATE [ORDER] SET MaTTOrder='cancelled',MaOrderGop=?,PhienBan=PhienBan+1 WHERE MaOrder=?",(oid,sid))
            if len(lines)>100: raise Error('Order chung vượt giới hạn 100 dòng món.')
            c.execute('DELETE FROM CT_ORDER WHERE MaOrder=?',(oid,))
            c.executemany('INSERT INTO CT_ORDER VALUES(?,?,?,?,?,?,?,?)',[(oid,x['MaMon'],x['SoLuong'],x['DaPhucVu'],x['DonGiaTaiThoiDiem'],x['TenMonTaiThoiDiem'],x['GhiChu'],x['MaDong']) for x in lines])
            c.execute('UPDATE [ORDER] SET MaBan=?,GhiChu=?,PhienBan=PhienBan+1 WHERE MaOrder=?',(lead,combined,oid))
            for x in lines: serving_event(c,u,oid,x['MaDong'],x['DaPhucVu'],x['DaPhucVu'],'Hợp nhất trạng thái phục vụ','Mốc xác nhận sau gộp; giữ nguyên số đã lên')
        gid=c.execute('INSERT INTO NHOM_BAN(MaBanChinh,SoKhach,MaNV,ThoiGianTao,MaOrder) VALUES(?,?,?,?,?)',(lead,guests,u['MaNV'],now(),oid)).lastrowid
        c.executemany('INSERT INTO CT_NHOM_BAN VALUES(?,?)',[(gid,i) for i in ids]); c.executemany("UPDATE BAN SET MaTTBan='busy' WHERE MaBan=?",[(i,) for i in ids])
        if reserved(c)!=before_reserved: raise Error('Lượng giữ kho thay đổi bất thường; đã hủy gộp.',409)
        check_stock(c)
        audit(c,u,'Gộp bàn','Nhóm bàn',f'Nhóm {gid}: {group_label(c,gid)}; {guests} khách; bàn chính {lead}; order nguồn {[o["MaOrder"] for o in orders.values()]}; order chung {oid}')
        return {'id':gid,'primary':lead,'order':oid}
    if kind=='split-tables':
        require(u,'waiter','cashier'); table=num(d,'table',1); group=active_group(c,table)
        if not group: raise Error('Bàn không thuộc nhóm đang hoạt động.',409)
        if group['MaOrder'] is not None: raise Error('Không thể tách nhóm đã có order; hãy hoàn tất thanh toán hoặc hủy order.',409)
        reason=txt(d,'reason',250); finish_group(c,group); audit(c,u,'Tách nhóm bàn','Nhóm bàn',f'{group_label(c,group["MaNhom"])}: {reason}'); return {}
    if kind in ('reserve','cancel-reservation','seat'):
        require(u,'waiter','cashier'); b=get(c,'BAN','MaBan',num(d,'table',1)); id=b['MaBan']
        if kind=='reserve':
            if b['MaTTBan']!='empty': raise Error('Bàn không còn trống.',409)
            guests=num(d,'guests',1,b['SucChua']); arrival=txt(d,'arrival',32)
            valid_arrival(c,arrival)
            c.execute('INSERT INTO DAT_BAN(MaBan,TenKhach,SDT,SoKhach,GioDen) VALUES(?,?,?,?,?)',(id,txt(d,'name'),txt(d,'phone',20,False),guests,arrival)); c.execute("UPDATE BAN SET MaTTBan='reserved' WHERE MaBan=?",(id,)); audit(c,u,'Đặt bàn','Bàn',b['TenBan']); return {}
        if b['MaTTBan']!='reserved': raise Error('Bàn chưa có đặt chỗ.')
        if kind=='cancel-reservation':
            c.execute("UPDATE DAT_BAN SET TrangThai='cancelled' WHERE MaBan=? AND TrangThai='booked'",(id,)); c.execute("UPDATE BAN SET MaTTBan='empty' WHERE MaBan=?",(id,)); audit(c,u,'Hủy đặt bàn','Bàn',b['TenBan']); return {}
        require_order_time(c)
        booking=one(c,"SELECT GioDen FROM DAT_BAN WHERE MaBan=? AND TrangThai='booked'",(id,))
        if not booking or datetime.fromisoformat(booking['GioDen']).date()!=shop_now().date(): raise Error('Chỉ nhận khách có đặt bàn trong ngày.',409)
        # Nhận khách đặt trước: giữ bàn tới khi tạo order, tránh người khác chiếm.
        c.execute("UPDATE DAT_BAN SET TrangThai='seated' WHERE MaBan=? AND TrangThai='booked'",(id,)); c.execute("UPDATE BAN SET MaTTBan='busy' WHERE MaBan=?",(id,)); audit(c,u,'Nhận khách','Bàn',b['TenBan']); return {}
    if kind=='release-table':
        require(u,'waiter','cashier'); table=num(d,'table',1); b=get(c,'BAN','MaBan',table); reason=txt(d,'reason',250)
        if active_group(c,table): raise Error('Bàn đang thuộc nhóm. Hãy dùng chức năng tách nhóm bàn.',409)
        if b['MaTTBan']!='busy' or c.execute("SELECT 1 FROM [ORDER] WHERE MaBan=? AND MaTTOrder='open'",(table,)).fetchone(): raise Error('Chỉ trả bàn đã nhận khách nhưng chưa có order mở.',409)
        c.execute("UPDATE BAN SET MaTTBan='empty' WHERE MaBan=?",(table,)); audit(c,u,'Trả bàn chưa gọi món','Bàn',b['TenBan']+': '+reason); return {}
    if kind=='save-order':
        require(u,'waiter','cashier'); table=num(d,'table',1); b=get(c,'BAN','MaBan',table); oid=d.get('id'); existing=bool(oid); group=active_group(c,table)
        if group and group['MaBanChinh']!=table: raise Error('Hãy mở order chung qua bàn chính của nhóm.',409)
        if not existing and d.get('group') is not None and (not group or num(d,'group',1)!=group['MaNhom']): raise Error('Nhóm bàn đã thay đổi, hãy tải lại sơ đồ.',409)
        if existing:
            oid=int(oid); o=open_order(c,oid)
            if o['MaBan']!=table: raise Error('Order không thuộc bàn này.')
            if d.get('version') is None or num(d,'version',1)!=o['PhienBan']: raise Error('Order đã được cập nhật ở thiết bị khác. Hãy tải lại.',409)
        else:
            require_order_time(c)
            if b['MaTTBan']=='reserved': raise Error('Cần xác nhận khách đặt bàn đã đến.')
            if c.execute("SELECT 1 FROM [ORDER] WHERE MaBan=? AND MaTTOrder='open'",(table,)).fetchone(): raise Error('Bàn đã có order.',409)
            oid=c.execute('INSERT INTO [ORDER](MaBan,MaNV,ThoiGianTao,GhiChu) VALUES(?,?,?,?)',(table,u['MaNV'],now(),txt(d,'note',250,False))).lastrowid
        if group and not existing: c.execute('UPDATE NHOM_BAN SET MaOrder=? WHERE MaNhom=?',(oid,group['MaNhom']))
        items=d.get('items',[])
        if not isinstance(items,list) or not items or len(items)>100: raise Error('Cần chọn ít nhất một món.')
        old={x['MaDong']:x for x in rows(c,'SELECT * FROM CT_ORDER WHERE MaOrder=?',(oid,))}; seen=set(); new=[]; used=set(old)
        for x in items:
            mid=num(x,'id',1); qty=num(x,'qty',1,1000); m=get(c,'MON_AN','MaMon',mid); served=num(x,'served',0,qty)
            if x.get('line') is not None:
                lid=num(x,'line',1); prev=old.get(lid)
                if not prev or prev['MaMon']!=mid: raise Error('Dòng món không còn hợp lệ.',409)
            elif 'line' not in x:
                matches=[r for r in old.values() if r['MaMon']==mid]
                if len(matches)>1: raise Error('Món có nhiều dòng, cần gửi mã dòng.',409)
                prev=matches[0] if matches else None; lid=prev['MaDong'] if prev else mid
                if not prev and lid in used: lid=max(used|{0})+1
            else:
                prev=None; lid=mid if mid not in used else max(used|{0})+1
            if lid in seen: raise Error('Dòng món bị trùng trong order.')
            if 'line' not in x and not prev and any(r[1]==mid for r in new): raise Error('Món trùng trong order.')
            seen.add(lid); used.add(lid)
            if existing and (not prev or qty>prev['SoLuong']): require_order_time(c)
            if (not prev or qty>prev['SoLuong']) and (not m['TrangThai'] or not c.execute('SELECT 1 FROM DINH_LUONG_MON WHERE MaMon=?',(mid,)).fetchone()): raise Error('Món đã ngừng bán hoặc chưa có định lượng.')
            if prev and qty<prev['DaPhucVu']: require(u,'cashier'); txt(d,'reason',250)
            if prev and served<min(prev['DaPhucVu'],qty): raise Error('Không thể giảm số món đã phục vụ. Nếu hủy món, giảm số lượng và ghi lý do theo quyền thu ngân.',409)
            new.append((oid,mid,qty,served,prev['DonGiaTaiThoiDiem'] if prev else m['DonGia'],prev['TenMonTaiThoiDiem'] if prev else m['TenMon'],txt(x,'note',200,False),lid))
        for lid,prev in old.items():
            if lid not in seen and prev['DaPhucVu']>0: require(u,'cashier'); txt(d,'reason',250)
        c.execute('DELETE FROM CT_ORDER WHERE MaOrder=?',(oid,)); c.executemany('INSERT INTO CT_ORDER VALUES(?,?,?,?,?,?,?,?)',new)
        for line in new:
            lid,served=line[7],line[3]; before=old.get(lid,{}).get('DaPhucVu',0)
            if served!=before: serving_event(c,u,oid,lid,before,served,'Xác nhận phục vụ' if served>before else 'Điều chỉnh do hủy món')
        for lid,prev in old.items():
            if lid not in seen and prev['DaPhucVu']>0: serving_event(c,u,oid,lid,prev['DaPhucVu'],0,'Điều chỉnh do hủy món')
        newqty={x[7]:x[2] for x in new}; removed={}
        for lid,prev in old.items():
            mid=prev['MaMon']; removed[mid]=removed.get(mid,0)+max(0,prev['DaPhucVu']-newqty.get(lid,0))
        consume_cancelled(c,u,{k:v for k,v in removed.items() if v},txt(d,'reason',250,False)); check_stock(c)
        c.execute('UPDATE [ORDER] SET GhiChu=?,PhienBan=PhienBan+1 WHERE MaOrder=?',(txt(d,'note',4000,False),oid)); c.execute("UPDATE BAN SET MaTTBan='busy' WHERE MaBan=?",(table,)); audit(c,u,'Cập nhật order' if existing else 'Tạo order','Order',f'Order {oid}; {txt(d,"reason",250,False)}'); return {'id':oid}
    if kind=='correct-serving':
        require(u,'waiter','cashier'); oid=num(d,'id',1); mid=num(d,'dish',1); o=open_order(c,oid)
        if num(d,'version',1)!=o['PhienBan']: raise Error('Order đã thay đổi. Hãy tải lại trước khi sửa xác nhận.',409)
        if d.get('line') is not None:
            item=one(c,'SELECT * FROM CT_ORDER WHERE MaOrder=? AND MaDong=? AND MaMon=?',(oid,num(d,'line',1),mid))
        else:
            matches=rows(c,'SELECT * FROM CT_ORDER WHERE MaOrder=? AND MaMon=?',(oid,mid))
            if len(matches)>1: raise Error('Món có nhiều dòng, cần gửi mã dòng.',409)
            item=matches[0] if matches else None
        if not item: raise Error('Món không thuộc order.',404)
        served=num(d,'served',0,item['SoLuong'])
        if not isinstance(d.get('reason'),str): raise Error('Cần nhập lý do sửa xác nhận.')
        reason=txt(d,'reason',250)
        if served>=item['DaPhucVu']: raise Error('Số đã lên sau hiệu chỉnh phải nhỏ hơn số đã lưu.')
        if served<serving_correction_floor(c,u,oid,item): raise Error('Phục vụ chỉ được hoàn tác phần mình vừa xác nhận trong 5 phút. Hãy liên hệ quản lý hoặc thu ngân.',403)
        c.execute('UPDATE CT_ORDER SET DaPhucVu=? WHERE MaOrder=? AND MaDong=?',(served,oid,item['MaDong']))
        c.execute('UPDATE [ORDER] SET PhienBan=PhienBan+1 WHERE MaOrder=?',(oid,))
        serving_event(c,u,oid,item['MaDong'],item['DaPhucVu'],served,'Sửa xác nhận phục vụ',reason)
        # Không thay đổi số lượng gọi, đơn giá, phiếu kho, tồn kho hay hóa đơn.
        return {'id':oid,'version':o['PhienBan']+1}
    if kind=='cancel-order':
        require(u,'waiter','cashier'); oid=num(d,'id',1); o=open_order(c,oid); reason=txt(d,'reason',250)
        if d.get('version') is None or num(d,'version',1)!=o['PhienBan']: raise Error('Order đã thay đổi. Tải lại trước khi hủy.',409)
        if c.execute('SELECT 1 FROM CT_ORDER WHERE MaOrder=? AND DaPhucVu>0',(oid,)).fetchone(): require(u,'cashier')
        c.execute("UPDATE [ORDER] SET MaTTOrder='cancelled' WHERE MaOrder=?",(oid,)); consume_cancelled(c,u,{i['MaMon']:i['DaPhucVu'] for i in rows(c,'SELECT MaMon,SUM(DaPhucVu) DaPhucVu FROM CT_ORDER WHERE MaOrder=? AND DaPhucVu>0 GROUP BY MaMon',(oid,))},reason); check_stock(c); finish_order_tables(c,o); audit(c,u,'Hủy order','Order',f'{oid}: {reason}'); return {}
    if kind=='pay':
        require(u,'cashier'); oid=num(d,'id',1); o=open_order(c,oid); calc=quote(c,oid,txt(d,'voucher',20,False)); method=txt(d,'method',20)
        if d.get('version') is None or num(d,'version',1)!=o['PhienBan']: raise Error('Order đã thay đổi, cần kiểm tra lại.',409)
        if d.get('expected_total') is None or num(d,'expected_total',0,10**15)!=calc['total']: raise Error('Số tiền đã thay đổi. Mở lại thanh toán để xác nhận.',409)
        if method not in ('cash','transfer'): raise Error('Phương thức thanh toán không hợp lệ.')
        if method=='transfer' and d.get('transfer_confirmed') is not True: raise Error('Cần xác nhận đã nhận tiền chuyển khoản.')
        cash=num(d,'cash',calc['total']) if method=='cash' else calc['total']; check_stock(c)
        hid=c.execute('INSERT INTO HOA_DON(MaOrder,MaNV,MaPTTT,MaVoucher,NgayLap,TongTienTruocGiam,TienGiam,Thue,TongThanhToan,TienKhachDua,TienThua) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(oid,u['MaNV'],method,calc['voucher'],now(),calc['subtotal'],calc['discount'],calc['tax'],calc['total'],cash,cash-calc['total'])).lastrowid
        pid=c.execute("INSERT INTO PHIEU_KHO(Loai,MaNV,NgayLap,LyDo,MaOrder) VALUES('sale',?,?,?,?)",(u['MaNV'],now(),f'Tiêu hao theo hóa đơn {hid}',oid)).lastrowid
        for r in rows(c,'SELECT d.MaNL,SUM(d.SoLuongDung*ct.SoLuong) qty FROM CT_ORDER ct JOIN DINH_LUONG_MON d USING(MaMon) WHERE ct.MaOrder=? GROUP BY d.MaNL',(oid,)):
            c.execute('UPDATE NGUYEN_LIEU SET SoLuongTon=SoLuongTon-? WHERE MaNL=?',(r['qty'],r['MaNL'])); c.execute('INSERT INTO CT_PHIEU_KHO VALUES(?,?,?,0)',(pid,r['MaNL'],-r['qty']))
        c.execute("UPDATE [ORDER] SET MaTTOrder='paid' WHERE MaOrder=?",(oid,)); finish_order_tables(c,o); audit(c,u,'Thanh toán','Hóa đơn',f'Hóa đơn {hid}; {calc["total"]} VND'); return {'id':hid}
    if kind=='menu':
        require(u); mid=d.get('id'); name=txt(d,'name'); cat=num(d,'category',1); price=num(d,'price'); active=num(d,'active',0,1); desc=txt(d,'description',250,False)
        if mid: get(c,'MON_AN','MaMon',int(mid)); c.execute('UPDATE MON_AN SET TenMon=?,MaDM=?,DonGia=?,MoTa=?,TrangThai=? WHERE MaMon=?',(name,cat,price,desc,active,int(mid)))
        else: mid=c.execute('INSERT INTO MON_AN(TenMon,MaDM,DonGia,MoTa,TrangThai) VALUES(?,?,?,?,?)',(name,cat,price,desc,active)).lastrowid
        if d.get('prepared') is not None: setup_prepared(c,u,int(mid),d['prepared'])
        audit(c,u,'Lưu món','Thực đơn',name); return {'id':mid}
    if kind=='prepared-stock':
        require(u); mid=num(d,'id',1); return setup_prepared(c,u,mid,d)
    if kind=='category':
        require(u); name=txt(d,'name'); key=lambda x:unicodedata.normalize('NFC',x).casefold()
        if any(key(r['TenDM'])==key(name) for r in rows(c,'SELECT TenDM FROM DANH_MUC_MON')): raise Error('Tên danh mục đã tồn tại.',409)
        c.execute('INSERT INTO DANH_MUC_MON(TenDM) VALUES(?)',(name,)); audit(c,u,'Thêm danh mục','Thực đơn',name); return {}
    if kind=='voucher':
        require(u); code=txt(d,'code',20).upper(); typ=txt(d,'type',10); value=num(d,'value',0,100 if typ=='PERCENT' else 10**9)
        start=txt(d,'start',10); end=txt(d,'end',10)
        try: date.fromisoformat(start); date.fromisoformat(end)
        except ValueError: raise Error('Ngày không hợp lệ.')
        if typ not in ('PERCENT','AMOUNT') or start>end: raise Error('Loại hoặc thời hạn voucher không hợp lệ.')
        exists=one(c,'SELECT MaVoucher FROM VOUCHER WHERE MaVoucher=?',(code,))
        editing=d.get('edit') is True
        if exists and not editing: raise Error('Mã voucher đã tồn tại. Chọn Sửa để cập nhật.',409)
        if editing and not exists: raise Error('Không tìm thấy voucher cần sửa.',404)
        c.execute('INSERT INTO VOUCHER VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(MaVoucher) DO UPDATE SET TenVoucher=excluded.TenVoucher,LoaiGiam=excluded.LoaiGiam,GiaTriGiam=excluded.GiaTriGiam,NgayBatDau=excluded.NgayBatDau,NgayKetThuc=excluded.NgayKetThuc,DonToiThieu=excluded.DonToiThieu,TrangThai=excluded.TrangThai',(code,txt(d,'name'),typ,value,start,end,num(d,'minimum'),num(d,'active',0,1))); audit(c,u,'Lưu voucher','Voucher',code); return {}
    if kind=='unit-conversion':
        require(u,'stock'); iid=num(d,'id',1)
        try: result=convert(c,iid,txt(d,'unit',10),txt(d,'ratio',40),txt(d,'reason',250),u)
        except ConversionError as e: raise Error(str(e),409)
        check_stock(c); return result
    if kind=='ingredient':
        require(u,'stock'); id=d.get('id'); name=txt(d,'name'); unit=txt(d,'unit',10); minimum=num(d,'minimum',scale=1000); active=num(d,'active',0,1)
        if id:
            old=get(c,'NGUYEN_LIEU','MaNL',int(id))
            if archived(old['TenNL']): raise Error('Nguyên liệu đã chuyển đơn vị, chỉ giữ để tra cứu lịch sử.',409)
            if old['MaDVT']!=unit and (old['SoLuongTon'] or c.execute('SELECT 1 FROM DINH_LUONG_MON WHERE MaNL=?',(id,)).fetchone() or c.execute('SELECT 1 FROM CT_PHIEU_KHO WHERE MaNL=?',(id,)).fetchone()): raise Error('Không đổi đơn vị khi đã có tồn hoặc định lượng.')
            c.execute('UPDATE NGUYEN_LIEU SET TenNL=?,MaDVT=?,TonToiThieu=?,TrangThai=? WHERE MaNL=?',(name,unit,minimum,active,int(id)))
        else:
            id=c.execute('INSERT INTO NGUYEN_LIEU(TenNL,MaDVT,TonToiThieu,TrangThai) VALUES(?,?,?,?)',(name,unit,minimum,active)).lastrowid
            if 'initial' in d and num(d,'initial',scale=1000)>0:
                write(c,u,'movement',{'type':'in','reason':'Tồn đầu khi khai báo '+name,'items':[{'id':id,'qty':d['initial'],'price':d.get('cost',0)}]})
        check_stock(c); audit(c,u,'Lưu nguyên liệu','Kho',name); return {'id':id}
    if kind=='recipe':
        require(u,'stock'); mid=num(d,'id',1); get(c,'MON_AN','MaMon',mid)
        if c.execute("SELECT 1 FROM CT_ORDER ct JOIN [ORDER] o USING(MaOrder) WHERE MaMon=? AND o.MaTTOrder='open'",(mid,)).fetchone(): raise Error('Không đổi định lượng khi món đang nằm trong order mở.',409)
        items=d.get('items',[])
        if not items: raise Error('Định lượng cần ít nhất một nguyên liệu.')
        c.execute('DELETE FROM DINH_LUONG_MON WHERE MaMon=?',(mid,))
        for i in items:
            iid=num(i,'id',1)
            if not get(c,'NGUYEN_LIEU','MaNL',iid)['TrangThai']: raise Error('Nguyên liệu đã ngừng dùng.')
            c.execute('INSERT INTO DINH_LUONG_MON VALUES(?,?,?)',(mid,iid,num(i,'qty',1,scale=1000)))
        check_stock(c)
        audit(c,u,'Lưu định lượng','Kho',f'Món {mid}'); return {}
    if kind=='movement':
        require(u,'stock'); typ=txt(d,'type',10); reason=txt(d,'reason',250)
        if typ not in ('in','out','adjust'): raise Error('Loại phiếu không hợp lệ.')
        items=d.get('items',[])
        if not items or len(items)>100: raise Error('Cần ít nhất một nguyên liệu.')
        pid=None; seen=set()
        for i in items:
            id=num(i,'id',1); old=get(c,'NGUYEN_LIEU','MaNL',id)
            if archived(old['TenNL']): raise Error('Nguyên liệu đã chuyển đơn vị, hãy chọn mã mới.',409)
            qty=num(i,'qty',0 if typ=='adjust' else 1,scale=1000); delta=qty if typ=='in' else -qty if typ=='out' else qty-old['SoLuongTon']
            if id in seen: raise Error('Nguyên liệu bị trùng trong phiếu.')
            seen.add(id)
            if old['SoLuongTon']+delta<0: raise Error('Không đủ tồn kho.',409)
            if delta==0: continue
            if pid is None: pid=c.execute('INSERT INTO PHIEU_KHO(Loai,MaNV,NgayLap,LyDo) VALUES(?,?,?,?)',(typ,u['MaNV'],now(),reason)).lastrowid
            c.execute('UPDATE NGUYEN_LIEU SET SoLuongTon=SoLuongTon+? WHERE MaNL=?',(delta,id)); c.execute('INSERT INTO CT_PHIEU_KHO VALUES(?,?,?,?)',(pid,id,delta,num(i,'price') if typ=='in' else 0))
        check_stock(c)
        if pid is None: audit(c,u,'Kiểm kê không chênh lệch','Kho',reason); return {'id':None,'message':'Tồn thực tế khớp hệ thống; không phát sinh phiếu biến động.'}
        audit(c,u,'Lập phiếu kho','Kho',f'{pid}: {reason}'); return {'id':pid}
    if kind=='user':
        require(u); id=d.get('id'); role=txt(d,'role',20); active=num(d,'active',0,1); name=txt(d,'name'); username=txt(d,'username',50); phone=txt(d,'phone',20,False); pw=txt(d,'password',128,False)
        if role not in ('admin','waiter','cashier','stock'): raise Error('Vai trò không hợp lệ.')
        if id:
            old=get(c,'TAI_KHOAN','MaTK',int(id))
            if int(id)==u['MaTK'] and (not active or role!='admin'): raise Error('Không tự khóa hoặc hạ quyền tài khoản đang dùng.')
            if pw and len(pw)<8: raise Error('Mật khẩu ít nhất 8 ký tự.')
            c.execute('UPDATE NHAN_VIEN SET HoTen=?,SDT=?,TrangThai=? WHERE MaNV=?',(name,phone,active,old['MaNV'])); c.execute('UPDATE TAI_KHOAN SET TenDangNhap=?,MaVaiTro=?,TrangThai=?,MatKhauHash=? WHERE MaTK=?',(username,role,active,hash_password(pw) if pw else old['MatKhauHash'],int(id))); c.execute('DELETE FROM PHIEN WHERE MaTK=?',(int(id),))
        else:
            if len(pw)<8: raise Error('Mật khẩu ít nhất 8 ký tự.')
            nid=c.execute('INSERT INTO NHAN_VIEN(HoTen,SDT,TrangThai) VALUES(?,?,?)',(name,phone,active)).lastrowid; c.execute('INSERT INTO TAI_KHOAN(MaNV,MaVaiTro,TenDangNhap,MatKhauHash,TrangThai) VALUES(?,?,?,?,?)',(nid,role,username,hash_password(pw),active))
        audit(c,u,'Lưu tài khoản','Tài khoản',username); return {}
    if kind=='params':
        require(u); k=txt(d,'key',40); v=txt(d,'value',50); get(c,'THAM_SO','MaTS',k)
        if k=='TS_VAT': v=str(num(d,'value',0,100))
        elif k=='TS_IN_HD': v=str(num(d,'value',1,5))
        elif k=='TS_TG_CHO': v=str(num(d,'value',1,180))
        elif k=='TS_TIEN_TE' and v!='VND': raise Error('Bản này chỉ hỗ trợ VND.')
        elif k in ('TS_GIO_MO_CUA','TS_GIO_DONG_CUA','TS_NGUNG_ORDER','TS_TRANG_THAI_QUAN'): raise Error('Cấu hình tại màn hình Giờ hoạt động để kiểm tra đồng thời các tham số.')
        c.execute('UPDATE THAM_SO SET GiaTri=? WHERE MaTS=?',(v,k)); audit(c,u,'Sửa tham số','Hệ thống',k+'='+v); return {}
    raise Error('Chức năng không tồn tại.',404)

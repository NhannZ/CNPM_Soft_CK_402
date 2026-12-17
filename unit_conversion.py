"""Đổi đơn vị tồn kho có truy vết, không viết lại chứng từ cũ.
Mọi lượng lưu ở dạng số nguyên theo 1/1000 đơn vị. Caller quản lý giao dịch.
"""
from fractions import Fraction
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone, timedelta
import json

ARCHIVE = ' [Đã đổi ĐVT #'

class ConversionError(Exception):
    pass

def archived(name):
    return ARCHIVE in name and name.endswith(']')

def current_time():
    return datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None).isoformat(timespec='seconds')

def legacy_candidates(c):
    """Chỉ tự động chuyển các nguyên liệu mẫu đã biết, không đoán quy đổi món tự tạo."""
    result=[]
    for n in c.execute("SELECT * FROM NGUYEN_LIEU WHERE TrangThai=1 AND ((TenNL='Trà đào' AND MaDVT='l') OR (TenNL='Nước suối' AND MaDVT='cai') OR (TenNL='Chè khúc bạch' AND MaDVT='kg'))"):
        # Một nguyên liệu đã qua chuyển đổi thủ công không bị ép đổi lại khi khởi động.
        if c.execute("SELECT 1 FROM NHAT_KY_HOAT_DONG WHERE HanhDong='Đổi đơn vị tính' AND DoiTuong LIKE ?",('% → '+str(n['MaNL']),)).fetchone():
            continue
        if n['TenNL']=='Trà đào': target,ratio='ml','0.001'
        elif n['TenNL']=='Nước suối': target,ratio='chai','1'
        else:
            recipes=c.execute('SELECT d.SoLuongDung,m.TenMon FROM DINH_LUONG_MON d JOIN MON_AN m USING(MaMon) WHERE d.MaNL=?',(n['MaNL'],)).fetchall()
            if len(recipes)!=1 or recipes[0]['TenMon']!='Chè khúc bạch' or recipes[0]['SoLuongDung']!=200:
                continue
            target,ratio='phan','0.2'
        result.append((n['MaNL'],target,ratio))
    return result

def convert(c,iid,target,ratio,reason,actor=None):
    n=c.execute('SELECT * FROM NGUYEN_LIEU WHERE MaNL=?',(iid,)).fetchone()
    if not n: raise ConversionError('Không tìm thấy nguyên liệu.')
    if archived(n['TenNL']) or not n['TrangThai']: raise ConversionError('Chỉ đổi đơn vị của nguyên liệu đang dùng.')
    if target==n['MaDVT'] or not c.execute('SELECT 1 FROM DON_VI_TINH WHERE MaDVT=?',(target,)).fetchone(): raise ConversionError('Đơn vị mới phải khác đơn vị cũ và có trong danh mục.')
    try:
        if len(str(ratio))>40: raise ValueError()
        value=Decimal(str(ratio))
        if not value.is_finite() or not Decimal('0.000000001')<=value<=Decimal('1000000'): raise ValueError()
        ratio=Fraction(value)
    except (ValueError,InvalidOperation,ZeroDivisionError,OverflowError): raise ConversionError('Hệ số quy đổi phải là số dương hợp lệ.')
    # Cùng đại lượng vật lý thì bắt buộc dùng hệ số chuẩn, không cho làm sai tồn.
    physical={'kg':('mass',1000),'g':('mass',1),'l':('volume',1000),'ml':('volume',1)}
    old=n['MaDVT']
    if old in physical and target in physical:
        a,b=physical[old],physical[target]
        if a[0]!=b[0]: raise ConversionError('Không quy đổi trực tiếp khối lượng sang thể tích; hãy khai báo tồn theo kết quả kiểm kê thực tế.')
        if ratio!=Fraction(b[1],a[1]): raise ConversionError('Hệ số kg/g hoặc lít/ml phải theo quy đổi chuẩn.')
    def quantity(v):
        r=Fraction(v)/ratio
        if r.denominator!=1 or not 0<=r<=10**9: raise ConversionError('Không thể quy đổi chính xác với độ chia 0,001 hoặc vượt giới hạn tồn kho. Cần kiểm kê và chọn hệ số phù hợp.')
        return int(r)
    stock=quantity(n['SoLuongTon']); minimum=quantity(n['TonToiThieu'])
    recipes=c.execute('SELECT * FROM DINH_LUONG_MON WHERE MaNL=?',(iid,)).fetchall()
    new_rec=[(r['MaMon'],quantity(r['SoLuongDung'])) for r in recipes]
    if any(not q for _,q in new_rec): raise ConversionError('Định lượng mới phải lớn hơn 0.')
    if not reason.strip() or len(reason)>250: raise ConversionError('Cần ghi lý do đổi đơn vị (tối đa 250 ký tự).')
    # Mã mới giữ riêng đơn vị của chứng từ cũ; chỉ đổi liên kết của công thức hiện hành.
    name=n['TenNL']; stamp=current_time()
    c.execute('UPDATE NGUYEN_LIEU SET TenNL=?,SoLuongTon=0,TrangThai=0 WHERE MaNL=?',(f'{name}{ARCHIVE}{iid}]',iid))
    new=c.execute('INSERT INTO NGUYEN_LIEU(TenNL,MaDVT,SoLuongTon,TonToiThieu,TrangThai) VALUES(?,?,?,?,1)',(name,target,stock,minimum)).lastrowid
    for mid,q in new_rec:
        c.execute('UPDATE DINH_LUONG_MON SET MaNL=?,SoLuongDung=? WHERE MaMon=? AND MaNL=?',(new,q,mid,iid))
    # Order mở giữ cùng lượng vật lý và số suất; tăng phiên bản chống ghi đè từ màn hình cũ.
    if new_rec:
        c.execute("UPDATE [ORDER] SET PhienBan=PhienBan+1 WHERE MaTTOrder='open' AND MaOrder IN (SELECT ct.MaOrder FROM CT_ORDER ct JOIN DINH_LUONG_MON d USING(MaMon) WHERE d.MaNL=?)",(new,))
    if actor is None:
        actor=c.execute("SELECT MaTK,MaNV FROM TAI_KHOAN WHERE MaVaiTro='admin' ORDER BY TrangThai DESC,MaTK LIMIT 1").fetchone()
    if not actor: raise ConversionError('Không tìm thấy tài khoản quản lý để lập chứng từ chuyển đổi.')
    description=f'Đổi ĐVT {name}: 1 {target} = {value} {old}. {reason}'
    if stock:
        pid=c.execute("INSERT INTO PHIEU_KHO(Loai,MaNV,NgayLap,LyDo) VALUES('adjust',?,?,?)",(actor['MaNV'],stamp,description)).lastrowid
        c.executemany('INSERT INTO CT_PHIEU_KHO VALUES(?,?,?,0)',[(pid,iid,-n['SoLuongTon']),(pid,new,stock)])
    c.execute('INSERT INTO NHAT_KY_HOAT_DONG(MaTK,ThoiGian,HanhDong,DoiTuong,NoiDung) VALUES(?,?,?,?,?)',(actor['MaTK'],stamp,'Đổi đơn vị tính',f'Nguyên liệu {iid} → {new}',description))
    return dict(id=new,old_id=iid,unit=target,stock=stock,minimum=minimum)

def migrate_legacy(c):
    for iid,target,ratio in legacy_candidates(c):
        convert(c,iid,target,ratio,'Chuẩn hóa đơn vị dữ liệu mẫu khi nâng cấp.')

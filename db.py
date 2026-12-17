"""Tầng truy cập dữ liệu; mọi kết nối đều bật kiểm tra khóa ngoại."""
import os, sqlite3, hashlib, secrets, hmac
from pathlib import Path
from datetime import datetime, timedelta, timezone
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('SOFT_DB',ROOT/'data'/'quanan.db')).expanduser().resolve()
UNITS=[('kg','Kilogram (kg)'),('g','Gram (g)'),('l','Lít (l)'),('ml','Mililít (ml)'),('cai','Cái'),('lon','Lon'),('chai','Chai'),('ly','Ly'),('phan','Phần'),('to','Tô'),('chen','Chén'),('hop','Hộp'),('goi','Gói'),('qua','Quả'),('mieng','Miếng')]
def local_now(): return datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None)
def now(): return local_now().isoformat(timespec='seconds')
def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=10000'); return c
def rows(c,sql,args=()): return [dict(r) for r in c.execute(sql,args)]
def one(c,sql,args=()):
    r=c.execute(sql,args).fetchone(); return dict(r) if r else None
def hash_password(password):
    salt=secrets.token_hex(16); digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),210000).hex(); return salt+'$'+digest
def verify(password,stored):
    try:
        salt,digest=stored.split('$'); return hmac.compare_digest(digest,hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),210000).hex())
    except (ValueError,TypeError): return False
def token_hash(t): return hashlib.sha256(t.encode()).hexdigest()
def init():
    with connect() as c:
        c.executescript((ROOT/'schema.sql').read_text(encoding='utf8'))
        # Nâng cấp tại chỗ, giữ nguyên dữ liệu và lịch sử hóa đơn cũ.
        c.execute('BEGIN IMMEDIATE')
        if 'MaOrderGop' not in {r['name'] for r in c.execute('PRAGMA table_info([ORDER])')}:
            c.execute('ALTER TABLE [ORDER] ADD COLUMN MaOrderGop INTEGER REFERENCES [ORDER](MaOrder)')
        if 'MaDong' not in {r['name'] for r in c.execute('PRAGMA table_info(CT_ORDER)')}:
            c.execute('ALTER TABLE CT_ORDER RENAME TO CT_ORDER_CU')
            c.execute("CREATE TABLE CT_ORDER (MaOrder INTEGER NOT NULL REFERENCES [ORDER], MaMon INTEGER NOT NULL REFERENCES MON_AN, SoLuong INTEGER NOT NULL CHECK(SoLuong>0), DaPhucVu INTEGER NOT NULL DEFAULT 0 CHECK(DaPhucVu>=0 AND DaPhucVu<=SoLuong), DonGiaTaiThoiDiem INTEGER NOT NULL CHECK(DonGiaTaiThoiDiem>=0), TenMonTaiThoiDiem TEXT NOT NULL, GhiChu TEXT DEFAULT '', MaDong INTEGER NOT NULL, PRIMARY KEY(MaOrder,MaDong))")
            c.execute('INSERT INTO CT_ORDER SELECT MaOrder,MaMon,SoLuong,DaPhucVu,DonGiaTaiThoiDiem,TenMonTaiThoiDiem,GhiChu,MaMon FROM CT_ORDER_CU')
            c.execute('DROP TABLE CT_ORDER_CU')
        c.execute('CREATE INDEX IF NOT EXISTS idx_ct_order_mon ON CT_ORDER(MaMon)')

        c.executemany('INSERT OR IGNORE INTO THAM_SO VALUES(?,?,?)', [
            ('TS_GIO_MO_CUA','Giờ mở cửa','08:00'),('TS_GIO_DONG_CUA','Giờ đóng cửa','22:00'),
            ('TS_NGUNG_ORDER','Ngừng nhận món trước giờ đóng (phút)','30'),
            ('TS_TRANG_THAI_QUAN','Chế độ hoạt động','auto')])
        c.executemany('INSERT OR IGNORE INTO DON_VI_TINH VALUES(?,?)',UNITS)
        if c.execute('SELECT COUNT(*) FROM VAI_TRO').fetchone()[0]:
            from unit_conversion import migrate_legacy
            migrate_legacy(c)
            return
        c.executemany('INSERT INTO VAI_TRO VALUES(?,?)',[('admin','Quản lý'),('waiter','Phục vụ'),('cashier','Thu ngân'),('stock','Quản lý kho')])
        for i,(u,n,r) in enumerate([('admin','Quản lý Soft','admin'),('phucvu','Nhân viên phục vụ','waiter'),('thungan','Nhân viên thu ngân','cashier'),('kho','Nhân viên kho','stock')],1):
            c.execute('INSERT INTO NHAN_VIEN(MaNV,HoTen) VALUES(?,?)',(i,n)); c.execute('INSERT INTO TAI_KHOAN VALUES(?,?,?,?,?,1)',(i,i,r,u,hash_password('Soft@123')))
        c.executemany('INSERT INTO DANH_MUC_MON VALUES(?,?)',[(1,'Món chính'),(2,'Đồ uống'),(3,'Khai vị'),(4,'Tráng miệng')])
        c.executemany('INSERT INTO MON_AN VALUES(?,?,?,?,?,1)',[(1,'Bún Thái hải sản',1,55000,'Tôm, mực, bún'),(2,'Trà đào cam sả',2,25000,'Trà đào mát lạnh'),(3,'Cơm gà xối mỡ',1,49000,'Cơm và gà giòn'),(4,'Gỏi cuốn tôm',3,35000,'2 cuốn'),(5,'Nước suối',2,10000,'Chai 500 ml'),(6,'Chè khúc bạch',4,28000,'Chè lạnh'),(7,'Mực chiên giòn',3,69000,'Mực tươi'),(8,'Cơm chiên hải sản',1,59000,'Cơm, tôm, mực')])
        c.executemany('INSERT INTO NGUYEN_LIEU VALUES(?,?,?,?,?,1)',[(1,'Tôm tươi','kg',10500,2000),(2,'Mực tươi','kg',8000,1500),(3,'Bún','kg',12000,2000),(4,'Trà đào','ml',15000000,2000000),(5,'Gạo','kg',25000,5000),(6,'Thịt gà','kg',12000,2000),(7,'Bánh tráng','cai',50000,5000),(8,'Nước suối','chai',40000,5000),(9,'Chè khúc bạch','phan',25000,7500)])
        c.executemany('INSERT INTO DINH_LUONG_MON VALUES(?,?,?)',[(1,1,150),(1,2,100),(1,3,180),(2,4,250000),(3,5,200),(3,6,250),(4,1,80),(4,7,2000),(5,8,1000),(6,9,1000),(7,2,250),(8,1,100),(8,2,80),(8,5,200)])
        c.executemany('INSERT INTO BAN(MaBan,TenBan,SucChua,KhuVuc) VALUES(?,?,?,?)',[(i,f'Bàn {i:02}',4 if i%3 else 6,'Tầng trệt' if i<=8 else 'Tầng 1') for i in range(1,13)])
        d=local_now().date(); c.executemany('INSERT INTO VOUCHER VALUES(?,?,?,?,?,?,?,1)', [('VCP10','Giảm 10%','PERCENT',10,str(d-timedelta(days=30)),str(d+timedelta(days=365)),100000),('VCA50','Giảm 50.000đ','AMOUNT',50000,str(d-timedelta(days=30)),str(d+timedelta(days=365)),250000)])
        c.executemany('INSERT OR IGNORE INTO THAM_SO VALUES(?,?,?)',[('TS_VAT','Thuế VAT (%)','0'),('TS_TIEN_TE','Đơn vị tiền tệ','VND'),('TS_IN_HD','Số liên hóa đơn','1'),('TS_GIO_MO_CUA','Giờ mở cửa','08:00'),('TS_GIO_DONG_CUA','Giờ đóng cửa','22:00'),('TS_TG_CHO','Thời gian chờ thanh toán (phút)','15')])

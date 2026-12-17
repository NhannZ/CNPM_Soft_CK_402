"""Tạo CSDL theo DDL thật của bản Quản lý phục vụ, sau đó nâng cấp bằng db.init."""
import os,sys,tempfile,json,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['SOFT_DB']=str(Path(tmp)/'legacy.db')
 from db import init,connect,hash_password
 with connect() as c:
  c.executescript((root/'tests/fixtures/schema_before_merge.sql').read_text(encoding='utf8'))
  c.execute("INSERT INTO VAI_TRO VALUES('admin','Quản lý')")
  c.execute("INSERT INTO NHAN_VIEN(MaNV,HoTen) VALUES(1,'Test')")
  c.execute("INSERT INTO TAI_KHOAN VALUES(1,1,'admin','admin',?,1)",(hash_password('Soft@123'),))
  c.execute("INSERT INTO BAN VALUES(1,'Bàn 01',4,'Tầng trệt','busy')")
  c.execute("INSERT INTO BAN VALUES(2,'Bàn 02',4,'Tầng trệt','empty')")
  c.execute("INSERT INTO DANH_MUC_MON VALUES(1,'Món chính')")
  c.execute("INSERT INTO MON_AN VALUES(1,'Món thử',1,10000,'',1)")
  c.execute("INSERT INTO [ORDER] VALUES(1,1,1,'open','2026-12-01T12:00:00',3,'Ghi chú cũ')")
  c.execute("INSERT INTO CT_ORDER VALUES(1,1,2,1,10000,'Món thử','Ít cay')")
  c.execute("INSERT INTO [ORDER] VALUES(2,2,1,'paid','2026-12-01T12:00:00',2,'')")
  c.execute("INSERT INTO CT_ORDER VALUES(2,1,1,1,8000,'Tên món cũ','')")
  c.execute("INSERT INTO HOA_DON VALUES(1,2,1,'cash',NULL,'2026-12-01T12:30:00',8000,0,0,8000,8000,0)")
 init();init()
 with connect() as c:
  assert list(c.execute('PRAGMA foreign_key_check'))==[]
  assert tuple(c.execute('SELECT MaDong,SoLuong,DaPhucVu,DonGiaTaiThoiDiem,GhiChu FROM CT_ORDER WHERE MaOrder=1').fetchone())==(1,2,1,10000,'Ít cay')
  assert tuple(c.execute('SELECT MaDong,DonGiaTaiThoiDiem,TenMonTaiThoiDiem FROM CT_ORDER WHERE MaOrder=2').fetchone())==(1,8000,'Tên món cũ')
  assert tuple(c.execute('SELECT PhienBan,GhiChu,MaOrderGop FROM [ORDER] WHERE MaOrder=1').fetchone())==(3,'Ghi chú cũ',None)
  assert c.execute('SELECT TongThanhToan FROM HOA_DON WHERE MaHD=1').fetchone()[0]==8000
  assert c.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]==21
 print('PASS: nâng cấp CSDL cũ hai lần, giữ nguyên order mở, hóa đơn lịch sử và khóa ngoại')
 (root/'docs'/'test-merge-migration.json').write_text(json.dumps({'result':'PASS','checks':['Order mở và trạng thái phục vụ','Giá lịch sử và hóa đơn','Khóa ngoại','21 bảng','Khởi động lặp']},ensure_ascii=False,indent=2),encoding='utf8')

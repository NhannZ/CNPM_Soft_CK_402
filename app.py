"""REST API và máy chủ giao diện Soft Quán Ăn."""
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from db import *
from services import read, write, Error, audit
from contextlib import asynccontextmanager, closing
import sqlite3
@asynccontextmanager
async def lifespan(app):
    # Bản sao lưu đầu tiên mỗi ngày, trước mọi thay đổi lược đồ.
    if not os.environ.get('SOFT_DB') and DB.is_file() and DB.stat().st_size:
        from database_tools import backup
        snapshot=DB.parent/'backups'/('quanan_auto_'+str(local_now().date())+'.db')
        if not snapshot.exists(): backup(DB,snapshot)
        # Sao lưu riêng ngay trước chuyển đổi, kể cả đã có bản sao lưu trong ngày.
        from unit_conversion import legacy_candidates
        with closing(connect()) as c:
            needs_conversion = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='NGUYEN_LIEU'").fetchone() and legacy_candidates(c)
        if needs_conversion: backup(DB)
    init()
    with closing(connect()) as c:
        print(f"CSDL: {DB} | Hóa đơn: {c.execute('SELECT COUNT(*) FROM HOA_DON').fetchone()[0]} | Nhật ký: {c.execute('SELECT COUNT(*) FROM NHAT_KY_HOAT_DONG').fetchone()[0]}",flush=True)
    yield
app=FastAPI(title='Soft Quán Ăn',lifespan=lifespan)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/')
def home(): return FileResponse(ROOT/'static'/'index.html',headers={'Cache-Control':'no-cache'})
@app.exception_handler(Error)
async def err(req,e): return JSONResponse({'detail':e.msg},status_code=e.status)
@app.exception_handler(sqlite3.IntegrityError)
async def integrity(req,e): return JSONResponse({'detail':'Dữ liệu trùng lặp hoặc vi phạm ràng buộc. Thao tác đã được hủy.'},status_code=409)
@app.exception_handler(ValueError)
@app.exception_handler(KeyError)
@app.exception_handler(TypeError)
async def bad(req,e): return JSONResponse({'detail':'Dữ liệu yêu cầu không hợp lệ.'},status_code=400)
def user(c,r):
    token=r.cookies.get('soft_session',''); u=one(c,'SELECT t.MaTK,t.MaNV,t.MaVaiTro,t.TenDangNhap,n.HoTen FROM PHIEN p JOIN TAI_KHOAN t USING(MaTK) JOIN NHAN_VIEN n USING(MaNV) WHERE p.TokenHash=? AND p.HetHan>? AND t.TrangThai=1 AND n.TrangThai=1',(token_hash(token),now()))
    if not u: raise Error('Vui lòng đăng nhập lại.',401)
    return u
@app.post('/api/login')
def login(d:dict,response:Response):
    with closing(connect()) as c,c:
        u=one(c,'SELECT t.*,n.HoTen,n.TrangThai nv_active FROM TAI_KHOAN t JOIN NHAN_VIEN n USING(MaNV) WHERE TenDangNhap=?',(str(d.get('username','')),))
        if not u or not u['TrangThai'] or not u['nv_active'] or not verify(str(d.get('password','')),u['MatKhauHash']): raise Error('Tên đăng nhập hoặc mật khẩu không đúng.',401)
        token=secrets.token_urlsafe(32); c.execute('DELETE FROM PHIEN WHERE HetHan<=?',(now(),)); c.execute('INSERT INTO PHIEN VALUES(?,?,?)',(token_hash(token),u['MaTK'],(local_now()+timedelta(hours=8)).isoformat(timespec='seconds'))); audit(c,u,'Đăng nhập','Hệ thống','Đăng nhập thành công'); response.set_cookie('soft_session',token,httponly=True,samesite='strict',max_age=28800); return {k:u[k] for k in ('MaTK','MaNV','MaVaiTro','TenDangNhap','HoTen')}
@app.get('/api/me')
def me(r:Request):
    with closing(connect()) as c: return user(c,r)
@app.post('/api/logout')
def logout(r:Request,response:Response):
    with closing(connect()) as c,c:
        u=user(c,r); c.execute('DELETE FROM PHIEN WHERE TokenHash=?',(token_hash(r.cookies.get('soft_session','')),)); audit(c,u,'Đăng xuất','Hệ thống','Kết thúc phiên'); response.delete_cookie('soft_session'); return {}
@app.get('/api/{kind}')
def query(kind:str,r:Request):
    with closing(connect()) as c: return read(c,user(c,r),kind,dict(r.query_params))
@app.post('/api/{kind}')
def command(kind:str,d:dict,r:Request):
    with closing(connect()) as c,c:
        c.execute('BEGIN IMMEDIATE'); u=user(c,r); return write(c,u,kind,d)
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)

"""Kiểm tra và sao lưu SQLite an toàn; không tạo CSDL mới khi kiểm tra."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import datetime
from db import DB


def inspect(path):
    path=Path(path).resolve()
    if not path.is_file(): raise FileNotFoundError(f'Không tìm thấy CSDL: {path}')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as c:
        print('CSDL:',path)
        print('Kiểm tra:',c.execute('PRAGMA quick_check').fetchone()[0])
        for table in ('HOA_DON','ORDER','NHAT_KY_HOAT_DONG','PHIEU_KHO'):
            print(f'{table}:',c.execute(f'SELECT COUNT(*) FROM [{table}]').fetchone()[0])
        print('Order đang mở:',c.execute("SELECT COUNT(*) FROM [ORDER] WHERE MaTTOrder='open'").fetchone()[0])


def backup(path, destination=None):
    path=Path(path).resolve()
    if not path.is_file(): raise FileNotFoundError(f'Không tìm thấy CSDL: {path}')
    dest=Path(destination).resolve() if destination else path.parent/'backups'/('quanan_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
    if dest.exists(): raise FileExistsError(f'Không ghi đè bản sao lưu: {dest}')
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(dest)) as out:
            src.backup(out)
            if out.execute('PRAGMA quick_check').fetchone()[0]!='ok': raise RuntimeError('Bản sao lưu không toàn vẹn.')
    except Exception:
        dest.unlink(missing_ok=True); raise
    print('Đã sao lưu:',dest)
    return dest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['info','backup'])
    parser.add_argument('--db',type=Path,default=DB)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    try:
        if args.action=='info': inspect(args.db)
        else: backup(args.db,args.output)
    except (OSError,sqlite3.Error,RuntimeError) as e:
        parser.exit(1,f'Lỗi: {e}\n')

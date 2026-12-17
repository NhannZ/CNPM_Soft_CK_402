SOFT QUÁN ĂN – NHÓM SOFT
Công nghệ: HTML/CSS/JavaScript, Bootstrap, Python FastAPI, SQLite.

Tài liệu thao tác toàn bộ chức năng: HUONG_DAN_SU_DUNG.txt.
Tóm tắt cập nhật và kiểm thử: docs/Ket_qua_ra_soat.txt.

Cài lần đầu: mở thư mục chứa app.py, chạy KHOI_DONG.bat; hoặc:
    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe app.py
Mở http://127.0.0.1:8000/. Dừng bằng Ctrl+C.
Tài khoản mẫu admin, phucvu, thungan, kho; mật khẩu Soft@123 (CSDL mới).

Cập nhật dự án cũ: dừng máy chủ, sao lưu cả dự án/data, chép đè code vào
thư mục chứa app.py, giữ .venv và data. Chạy lại, nhấn Ctrl+F5.
Không thay file quanan.db. Startup sẽ in đường dẫn CSDL và số hóa đơn.
Kiểm tra/sao lưu: database_tools.py info / backup (xem hướng dẫn chi tiết).

CSDL giữ 21 bảng, thêm các lựa chọn đơn vị vào DON_VI_TINH bằng INSERT OR IGNORE.
Tự chuyển đổi dữ liệu mẫu cũ khi chạy: trà đào lít sang ml, nước suối cái sang chai, chè khúc bạch 0,2 kg/suất sang 1 phần/suất. Sao lưu riêng trước khi chuyển. Không thay đổi số suất khả dụng; chứng từ cũ vẫn giữ đơn vị ban đầu.
Đối với nguyên liệu khác: Kho nguyên liệu > Đổi ĐVT, chọn đơn vị và nhập hệ số thực tế. Xem HUONG_DAN_SU_DUNG.txt mục 6.5.
Gói bàn giao không chứa CSDL cá nhân, môi trường .venv hay phiên đăng nhập.

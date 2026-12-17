CREATE DATABASE QLQUANAN
GO

USE QLQUANAN;
GO

CREATE TABLE NHOM_NGUOI_DUNG (
	MaNhomND INT PRIMARY KEY,
	TenNhom NVARCHAR(50),
	MoTa NVARCHAR(255),
	TrangThai BIT
);

CREATE TABLE NGUOI_DUNG(
	MaND INT PRIMARY KEY,
	TenDangNhap VARCHAR(50),
	MatKhauHash VARCHAR(255),
	HoTen NVARCHAR(100),
	Email VARCHAR(100),
	SDT VARCHAR(15),
	TrangThai BIT,
	NgayTao DATETIME,
	MaNhom INT

	CONSTRAINT FK_NGUOIDUNG_MANHOM FOREIGN KEY (MaNhom) REFERENCES NHOM_NGUOI_DUNG(MaNhomND)
);

CREATE TABLE NHOM_CHUC_NANG(
	MaNhomCN INT PRIMARY KEY, 
	TenNhomCN NVARCHAR(100),
	MoTa NVARCHAR(255)
);

CREATE TABLE CHUC_NANG(
	MaCN INT PRIMARY KEY,
	TenCN NVARCHAR(100),
	MaUC VARCHAR(10),
	MoTa NVARCHAR(255),
	MaNhomCN INT,

	CONSTRAINT FK_CN_MaNhomCN FOREIGN KEY (MaNhomCN) REFERENCES NHOM_CHUC_NANG(MaNhomCN)
);

CREATE TABLE PHAN_QUYEN (
	MaNhomND INT,
	MaCN INT,
	QuyenXem BIT,
	QuyenThem BIT,
	QuyenSua BIT,
	QuyenXoa BIT,
	QuyenDuyet BIT,

	CONSTRAINT PK_PHANQUYEN PRIMARY KEY (MaNhomND, MaCN),
	CONSTRAINT FK_PQ_MANHOMND FOREIGN  KEY (MaNhomND) REFERENCES NHOM_NGUOI_DUNG(MaNhomND),
	CONSTRAINT FK_PQ_MACN FOREIGN KEY (MaCN) REFERENCES CHUC_NANG(MaCN)
);



CREATE TABLE NHAT_KY_HOAT_DONG(
	MaNK BIGINT PRIMARY KEY,
	MaND INT,
	ThoiGian DATETIME,
	HanhDong NVARCHAR(50),
	DoiTuong NVARCHAR(50),
	MaBanGhi VARCHAR(50),
	NoiDung NVARCHAR(500),
	KetQua NVARCHAR(30),

	CONSTRAINT FK_NKHD_MaND FOREIGN KEY (MaND) REFERENCES NGUOI_DUNG(MaND)
);

CREATE TABLE THAM_SO(
	MaTS VARCHAR(30) PRIMARY KEY,
	TenTS NVARCHAR(100) NOT NULL,
	GiaTri NVARCHAR(255) NOT NULL,
	KieuDuLieu VARCHAR(20) NOT NULL,
	MoTa NVARCHAR(255),
	NgayCapNhat DATETIME
);

CREATE TABLE DANH_MUC_MON (
	MaDM VARCHAR(10) PRIMARY KEY,
	TenDM NVARCHAR(100) NOT NULL UNIQUE,
	MoTa NVARCHAR(255),
	TrangThai BIT NOT NULL
);

CREATE TABLE DON_VI_TINH(
	MaDVT VARCHAR(10) PRIMARY KEY,
	TenDVT NVARCHAR(50) NOT NULL,
	KyHieu VARCHAR(10) NOT NULL UNIQUE,
	MoTa NVARCHAR(255),
	TrangThai BIT NOT NULL
);

CREATE TABLE PHUONG_THUC_THANH_TOAN(
	MaPTTT VARCHAR(10) PRIMARY KEY,
	TenPTTT NVARCHAR(50) NOT NULL UNIQUE,
	MoTa NVARCHAR(255),
	TrangThai BIT NOT NULL
);

CREATE TABLE TRANG_THAI_BAN(
	MaTTBan VARCHAR(10) PRIMARY KEY,
	TenTTBan NVARCHAR(50) NOT NULL UNIQUE,
	MoTa NVARCHAR(255),
	TrangThaiSD BIT NOT NULL
);

CREATE TABLE TRANG_THAI_ORDER(
	MaTTOrder VARCHAR(10) PRIMARY KEY,
	TenTTOrder NVARCHAR(50) NOT NULL UNIQUE,
	MoTa NVARCHAR(255),
	TrangThaiSD BIT NOT NULL
);

CREATE TABLE NHAN_VIEN(
	MaNV VARCHAR(10) PRIMARY KEY,
	HoTen NVARCHAR(100) NOT NULL,
	SDT VARCHAR(15),
	Email VARCHAR(100),
	DiaChi NVARCHAR(255),
	TrangThai BIT NOT NULL
);

CREATE TABLE VAI_TRO(
	MaVT VARCHAR(10) PRIMARY KEY, 
	TenVT NVARCHAR(50) NOT NULL UNIQUE,
	MoTa NVARCHAR(255)
);

CREATE TABLE TAI_KHOAN(
	MaTK VARCHAR(10) PRIMARY KEY,
	MaNV VARCHAR(10),
	MaVaiTro VARCHAR(10),
	TenDangNhap VARCHAR(50) NOT NULL UNIQUE ,
	MatKhauhash VARCHAR(255) NOT NULL,
	TrangThai BIT NOT NULL,
	NgayTao DATETIME NOT NULL DEFAULT GETDATE(),

	CONSTRAINT FK_TK_MaNV FOREIGN KEY (MaNV) REFERENCES NHAN_VIEN(MaNV),
	CONSTRAINT FK_TK_MaVaiTro FOREIGN KEY (MaVaiTro) REFERENCES VAI_TRO(MaVT)
);

CREATE TABLE MON_AN(
	MaMon VARCHAR(10) PRIMARY KEY,
	TenMon NVARCHAR(100) NOT NULL,
	MaDM VARCHAR(10),
	DonGia DECIMAL(12,2) NOT NULL,
	MoTa NVARCHAR(255),
	TrangThai BIT NOT NULL,

	CONSTRAINT FK_MONAN_MaDM FOREIGN KEY (MaDM) REFERENCES DANH_MUC_MON(MaDM),
	CONSTRAINT CK_DONGIA CHECK (DonGia>=0)
);

CREATE TABLE NGUYEN_LIEU(
	MaNL VARCHAR(10) PRIMARY KEY,
	TenNL NVARCHAR(100) NOT NULL,
	MaDVT VARCHAR(10),
	SoLuongTon DECIMAL(12,3) NOT NULL,
	TonToiThieu DECIMAL(12,3) NOT NULL,
	TrangThai BIT NOT NULL,

	CONSTRAINT FK_NL_MaDVT FOREIGN KEY (MaDVT) REFERENCES DON_VI_TINH(MaDVT),
	CONSTRAINT CK_SLTon CHECK (SoLuongTon>=0),
	CONSTRAINT CK_TonTT CHECK (TonToiThieu >=0)
); 

CREATE TABLE DINH_LUONG_MON(
	MaMon VARCHAR(10),
    MaNL VARCHAR(10),
    SoLuongDung DECIMAL(12,3) NOT NULL CHECK (SoLuongDung > 0),

    CONSTRAINT PK_DINH_LUONG_MON PRIMARY KEY (MaMon, MaNL),
	CONSTRAINT FK_DLM_MaMon FOREIGN KEY (MaMon) REFERENCES MON_AN(MaMon),
	CONSTRAINT FK_DLM_MaNL FOREIGN KEY (MaNL) REFERENCES NGUYEN_LIEU(MaNL)
);

CREATE TABLE BAN (
    MaBan VARCHAR(10) PRIMARY KEY,
    TenBan NVARCHAR(50) NOT NULL UNIQUE,
    SucChua INT NOT NULL CHECK (SucChua > 0),
    MaTTBan VARCHAR(10),
    GhiChu NVARCHAR(255),

    CONSTRAINT FK_BAN_MaTTBan FOREIGN KEY (MaTTBan) REFERENCES TRANG_THAI_BAN(MaTTBan)
);

CREATE TABLE [ORDER] (
    MaOrder VARCHAR(12) PRIMARY KEY,
    MaBan VARCHAR(10),
    MaNV VARCHAR(10),
    MaTTOrder VARCHAR(10),
    ThoiGianTao DATETIME NOT NULL,
    GhiChu NVARCHAR(255),

    CONSTRAINT FK_ORDER_MaBan FOREIGN KEY (MaBan) REFERENCES BAN(MaBan),

    CONSTRAINT FK_ORDER_MaNV FOREIGN KEY (MaNV) REFERENCES NHAN_VIEN(MaNV),

    CONSTRAINT FK_ORDER_MaTTOrder FOREIGN KEY (MaTTOrder) REFERENCES TRANG_THAI_ORDER(MaTTOrder)
);

CREATE TABLE CT_ORDER (
    MaOrder VARCHAR(12),
    MaMon VARCHAR(10),
    SoLuong INT NOT NULL CHECK (SoLuong > 0),
    DonGiaTaiThoiDiem DECIMAL(12,2) NOT NULL CHECK (DonGiaTaiThoiDiem >= 0),
    GhiChu NVARCHAR(255),

    CONSTRAINT PK_CT_ORDER PRIMARY KEY (MaOrder, MaMon),

    CONSTRAINT FK_CTORDER_MaOrder FOREIGN KEY (MaOrder) REFERENCES [ORDER](MaOrder),

    CONSTRAINT FK_CTORDER_MaMon FOREIGN KEY (MaMon) REFERENCES MON_AN(MaMon)
);

CREATE TABLE VOUCHER (
    MaVoucher VARCHAR(20) PRIMARY KEY,
    TenVoucher NVARCHAR(100) NOT NULL,
    LoaiGiam VARCHAR(10) NOT NULL CHECK (LoaiGiam IN ('PERCENT', 'AMOUNT')),
    GiaTriGiam DECIMAL(12,2) NOT NULL CHECK (GiaTriGiam >= 0),
    NgayBatDau DATETIME,
    NgayKetThuc DATETIME,
    DonToiThieu DECIMAL(12,2),
    TrangThai BIT NOT NULL


);

CREATE TABLE HOA_DON (
    MaHD VARCHAR(12) PRIMARY KEY,
    MaOrder VARCHAR(12) UNIQUE,
    MaNV VARCHAR(10),
    MaPTTT VARCHAR(10),
    MaVoucher VARCHAR(20),
    NgayLap DATETIME NOT NULL,
    TongTienTruocGiam DECIMAL(12,2) NOT NULL CHECK (TongTienTruocGiam >= 0),
    TienGiam DECIMAL(12,2) NOT NULL CHECK (TienGiam >= 0),
    TongThanhToan DECIMAL(12,2) NOT NULL CHECK (TongThanhToan >= 0),
    TienKhachDua DECIMAL(12,2) CHECK (TienKhachDua >= 0),
    TienThua DECIMAL(12,2) CHECK (TienThua >= 0),
    TrangThaiThanhToan VARCHAR(20) NOT NULL,

    CONSTRAINT FK_HD_MaOrder FOREIGN KEY (MaOrder) REFERENCES [ORDER](MaOrder),

    CONSTRAINT FK_HD_MaNV FOREIGN KEY (MaNV) REFERENCES NHAN_VIEN(MaNV),

    CONSTRAINT FK_HD_MaPTTT FOREIGN KEY (MaPTTT) REFERENCES PHUONG_THUC_THANH_TOAN(MaPTTT),

    CONSTRAINT FK_HD_MaVoucher FOREIGN KEY (MaVoucher) REFERENCES VOUCHER(MaVoucher)
);

CREATE TABLE PHIEU_NHAP_KHO (
    MaPN VARCHAR(12) PRIMARY KEY,
    MaNV VARCHAR(10) NOT NULL,
    NgayNhap DATETIME NOT NULL,
    NhaCungCap NVARCHAR(150),
    GhiChu NVARCHAR(255),

    CONSTRAINT FK_PNK_MaNV
        FOREIGN KEY (MaNV)
        REFERENCES NHAN_VIEN(MaNV)
);

-- 18. CT_PHIEU_NHAP_KHO
CREATE TABLE CT_PHIEU_NHAP_KHO (
    MaPN VARCHAR(12),
    MaNL VARCHAR(10),
    SoLuongNhap DECIMAL(12,3) NOT NULL
        CHECK (SoLuongNhap > 0),
    DonGiaNhap DECIMAL(12,2) NOT NULL
        CHECK (DonGiaNhap >= 0),

    CONSTRAINT PK_CT_PHIEU_NHAP_KHO
        PRIMARY KEY (MaPN, MaNL),

    CONSTRAINT FK_CTPNK_MaPN
        FOREIGN KEY (MaPN)
        REFERENCES PHIEU_NHAP_KHO(MaPN),

    CONSTRAINT FK_CTPNK_MaNL
        FOREIGN KEY (MaNL)
        REFERENCES NGUYEN_LIEU(MaNL)
);

-- 19. PHIEU_XUAT_KHO
CREATE TABLE PHIEU_XUAT_KHO (
    MaPX VARCHAR(12) PRIMARY KEY,

    MaNV VARCHAR(10) NOT NULL,

    NgayXuat DATETIME NOT NULL,

    LyDoXuat NVARCHAR(150) NOT NULL,

    GhiChu NVARCHAR(255),

    CONSTRAINT FK_PXK_MaNV
        FOREIGN KEY (MaNV)
        REFERENCES NHAN_VIEN(MaNV)
);

CREATE TABLE CT_PHIEU_XUAT_KHO (
    MaPX VARCHAR(12),

    MaNL VARCHAR(10),

    SoLuongXuat DECIMAL(12,3) NOT NULL
        CHECK (SoLuongXuat > 0),

    CONSTRAINT PK_CT_PHIEU_XUAT_KHO
        PRIMARY KEY (MaPX, MaNL),

    CONSTRAINT FK_CTPXK_MaPX
        FOREIGN KEY (MaPX)
        REFERENCES PHIEU_XUAT_KHO(MaPX),

    CONSTRAINT FK_CTPXK_MaNL
        FOREIGN KEY (MaNL)
        REFERENCES NGUYEN_LIEU(MaNL)
);

GO


INSERT INTO NHOM_NGUOI_DUNG (MaNhomND, TenNhom, MoTa, TrangThai) VALUES
(1, N'Quản lý', N'Toàn quyền quản trị hệ thống', 1),
(2, N'Thu ngân', N'Lập hóa đơn và thanh toán', 1);

INSERT INTO NGUOI_DUNG (MaND, TenDangNhap, MatKhauHash, HoTen, Email, SDT, TrangThai, MaNhom) VALUES
(1, 'admin', 'hash_pass_123', N'Nguyễn Văn Quản Lý', 'admin@quan.com', '0901234567', 1, 1),
(2, 'thungan01', 'hash_pass_456', N'Lê Thị Thu Ngân', 'thungan@quan.com', '0907654321', 1, 2);

INSERT INTO THAM_SO (MaTS, TenTS, GiaTri, KieuDuLieu, MoTa) VALUES
('TS_VAT', N'Thuế VAT', '0', 'INT', N'Phần trăm thuế VAT áp dụng'),
('TS_TIEN_TE', N'Đơn vị tiền tệ', 'VND', 'STRING', N'Đơn vị tiền tệ sử dụng');

INSERT INTO DANH_MUC_MON (MaDM, TenDM, MoTa, TrangThai) VALUES
('DM01', N'Món Chính', N'Các món bún, cơm, lẩu', 1),
('DM02', N'Đồ Uống', N'Nước giải khát, trà', 1);

INSERT INTO DON_VI_TINH (MaDVT, TenDVT, KyHieu, MoTa, TrangThai) VALUES
('DVT01', N'Kilogram', 'Kg', N'Đơn vị khối lượng', 1),
('DVT02', N'Chai/Lon', 'Lon', N'Đơn vị đóng gói', 1);

INSERT INTO TRANG_THAI_BAN (MaTTBan, TenTTBan, MoTa, TrangThaiSD) VALUES
('TTB01', N'Trống', N'Bàn sẵn sàng phục vụ', 1),
('TTB02', N'Đang phục vụ', N'Bàn đang có khách', 1),
('TTB03', N'Đã được đặt', N'Bàn đã có khách đặt trước', 1);

INSERT INTO TRANG_THAI_ORDER (MaTTOrder, TenTTOrder, MoTa, TrangThaiSD) VALUES
('TTO01', N'Mới tạo', N'Order mới tiếp nhận', 1),
('TTO02', N'Đã hoàn thành', N'Order đã thanh toán xong', 1);

INSERT INTO PHUONG_THUC_THANH_TOAN (MaPTTT, TenPTTT, MoTa, TrangThai) VALUES
('PT01', N'Tiền mặt', N'Thanh toán bằng tiền mặt', 1),
('PT02', N'Chuyển khoản', N'Thanh toán qua mã QR / Ngân hàng', 1);

INSERT INTO NHAN_VIEN (MaNV, HoTen, SDT, Email, DiaChi, TrangThai) VALUES
('NV01', N'Nguyễn Văn An', '0901112223', 'an.nv@quan.com', N'Quận 1, TP.HCM', 1),
('NV02', N'Trần Thị Bình', '0904445556', 'binh.tt@quan.com', N'Quận 3, TP.HCM', 1);

INSERT INTO VAI_TRO (MaVT, TenVT, MoTa) VALUES
('VT01', N'Quản lý', N'Quản lý chung'),
('VT02', N'Phục vụ', N'Nhân viên Order');

INSERT INTO TAI_KHOAN (MaTK, MaNV, MaVaiTro, TenDangNhap, MatKhauHash, TrangThai) VALUES
('TK01', 'NV01', 'VT01', 'an.nv', 'hash_1', 1),
('TK02', 'NV02', 'VT02', 'binh.tt', 'hash_2', 1);

INSERT INTO MON_AN (MaMon, TenMon, MaDM, DonGia, MoTa, TrangThai) VALUES
('M01', N'Bún Thái Hải Sản', 'DM01', 55000, N'Bún Thái cay nồng', 1),
('M02', N'Trà Đào Cam Sả', 'DM02', 25000, N'Giải khát', 1);

INSERT INTO NGUYEN_LIEU (MaNL, TenNL, MaDVT, SoLuongTon, TonToiThieu, TrangThai) VALUES
('NL01', N'Tôm tươi', 'DVT01', 10.5, 2.0, 1),
('NL02', N'Mực tươi', 'DVT01', 8.0, 1.5, 1);

INSERT INTO DINH_LUONG_MON (MaMon, MaNL, SoLuongDung) VALUES
('M01', 'NL01', 0.150), -- 150g tôm cho 1 tô bún Thái
('M01', 'NL02', 0.100); -- 100g mực cho 1 tô bún Thái

INSERT INTO BAN (MaBan, TenBan, SucChua, MaTTBan, GhiChu) VALUES
('B01', N'Bàn 01', 4, 'TTB02', N'Gần cửa sổ'),
('B02', N'Bàn 02', 6, 'TTB01', N'Bàn lớn');

INSERT INTO [ORDER] (MaOrder, MaBan, MaNV, MaTTOrder, ThoiGianTao, GhiChu) VALUES
('ORD001', 'B01', 'NV02', 'TTO02', GETDATE(), N'Khách ăn ít cay');

INSERT INTO CT_ORDER (MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu) VALUES
('ORD001', 'M01', 2, 55000, N'Tô 1 ít ớt'),
('ORD001', 'M02', 2, 25000, N'Nhiều đá');


INSERT INTO VOUCHER (MaVoucher, TenVoucher, LoaiGiam, GiaTriGiam, NgayBatDau, NgayKetThuc, DonToiThieu, TrangThai) VALUES
('VCP10', N'Giảm 10%', 'PERCENT', 10, '2026-01-01', '2026-12-31', 100000, 1),
('VCP20', N'Giảm 20%', 'PERCENT', 20, '2026-01-01', '2026-12-31', 200000, 1),
('VCA50', N'Giảm 50.000 cho đơn trên 250.000', 'AMOUNT', 50000, '2026-01-01', '2026-12-31', 250000, 1);

INSERT INTO HOA_DON (MaHD, MaOrder, MaNV, MaPTTT, MaVoucher, NgayLap, TongTienTruocGiam, TienGiam, TongThanhToan, TienKhachDua, TienThua, TrangThaiThanhToan) VALUES
('HD001', 'ORD001', 'NV01', 'PT01', 'VCP10', GETDATE(), 160000, 16000, 144000, 150000, 6000, N'Đã thanh toán');

-- Dữ liệu mẫu cho Phiếu Nhập Kho & Chi Tiết Phiếu Nhập
INSERT INTO PHIEU_NHAP_KHO (MaPN, MaNV, NgayNhap, NhaCungCap, GhiChu) VALUES
('PN001', 'NV01', GETDATE(), N'Công ty Thực Phẩm Sạch VN', N'Nhập nguyên liệu định kỳ');

INSERT INTO CT_PHIEU_NHAP_KHO (MaPN, MaNL, SoLuongNhap, DonGiaNhap) VALUES
('PN001', 'NL01', 20.0, 150000),
('PN001', 'NL02', 15.0, 120000);

-- Dữ liệu mẫu cho Phiếu Xuất Kho & Chi Tiết Phiếu Xuất
INSERT INTO PHIEU_XUAT_KHO (MaPX, MaNV, NgayXuat, LyDoXuat, GhiChu) VALUES
('PX001', 'NV01', GETDATE(), N'Hủy nguyên liệu hỏng', N'Nguyên liệu không đạt chất lượng');

INSERT INTO CT_PHIEU_XUAT_KHO (MaPX, MaNL, SoLuongXuat) VALUES
('PX001', 'NL01', 0.5);

-- Dữ liệu mẫu cho Nhật Ký Hoạt Động
INSERT INTO NHAT_KY_HOAT_DONG (MaNK, MaND, ThoiGian, HanhDong, DoiTuong, MaBanGhi, NoiDung, KetQua) VALUES
(1, 1, GETDATE(), 'INSERT', 'HOA_DON', 'HD001', N'Lập hóa đơn thanh toán cho bàn B01', 'Thành công');

GO
CREATE TRIGGER trg_TinhTienHoaDon
ON HOA_DON
INSTEAD OF INSERT
AS
BEGIN
    SET NOCOUNT ON;

    -- Biến tạm để tính toán cho từng hóa đơn được thêm vào
    DECLARE @MaHD VARCHAR(12), @MaOrder VARCHAR(12), @MaNV VARCHAR(10), @MaPTTT VARCHAR(10), @MaVoucher VARCHAR(20);
    DECLARE @NgayLap DATETIME, @TienKhachDua DECIMAL(12,2), @TrangThaiThanhToan VARCHAR(20);
    
    DECLARE @TongTienTruocGiam DECIMAL(12,2), @TienGiam DECIMAL(12,2), @TongThanhToan DECIMAL(12,2), @TienThua DECIMAL(12,2);
    DECLARE @LoaiGiam VARCHAR(10), @GiaTriGiam DECIMAL(12,2), @DonToiThieu DECIMAL(12,2);

    -- Lấy dữ liệu từ bảng tạm 'inserted' (dữ liệu người dùng vừa câu lệnh INSERT vào)
    SELECT 
        @MaHD = i.MaHD,
        @MaOrder = i.MaOrder,
        @MaNV = i.MaNV,
        @MaPTTT = i.MaPTTT,
        @MaVoucher = i.MaVoucher,
        @NgayLap = i.NgayLap,
        @TienKhachDua = ISNULL(i.TienKhachDua, 0),
        @TrangThaiThanhToan = i.TrangThaiThanhToan
    FROM inserted i;

    -- 1. Tính tổng tiền trước giảm từ các món ăn trong CT_ORDER của order đó
    SELECT @TongTienTruocGiam = ISNULL(SUM(SoLuong * DonGiaTaiThoiDiem), 0)
    FROM CT_ORDER
    WHERE MaOrder = @MaOrder;

    -- 2. Xử lý tính tiền giảm nếu có Voucher
    SET @TienGiam = 0;
    IF @MaVoucher IS NOT NULL AND EXISTS (SELECT 1 FROM VOUCHER WHERE MaVoucher = @MaVoucher AND TrangThai = 1)
    BEGIN
        -- Lấy thông tin voucher
        SELECT 
            @LoaiGiam = LoaiGiam, 
            @GiaTriGiam = GiaTriGiam, 
            @DonToiThieu = ISNULL(DonToiThieu, 0)
        FROM VOUCHER 
        WHERE MaVoucher = @MaVoucher;

        -- Kiểm tra điều kiện đơn tối thiểu
        IF @TongTienTruocGiam >= @DonToiThieu
        BEGIN
            IF @LoaiGiam = 'PERCENT'
            BEGIN
                SET @TienGiam = @TongTienTruocGiam * (@GiaTriGiam / 100.0);
            END
            ELSE IF @LoaiGiam = 'AMOUNT'
            BEGIN
                SET @TienGiam = @GiaTriGiam;
                -- Không để tiền giảm lớn hơn tổng tiền trước giảm
                IF @TienGiam > @TongTienTruocGiam SET @TienGiam = @TongTienTruocGiam;
            END
        END
    END

    -- 3. Tính tổng thanh toán và tiền thừa
    SET @TongThanhToan = @TongTienTruocGiam - @TienGiam;
    SET @TienThua = @TienKhachDua - @TongThanhToan;
    IF @TienThua < 0 SET @TienThua = 0; -- Trường hợp khách chưa đưa đủ tiền hoặc nợ

    -- 4. Thêm dữ liệu chính thức vào bảng HOA_DON với các giá trị đã được tự động tính toán chuẩn xác
    INSERT INTO HOA_DON (
        MaHD, MaOrder, MaNV, MaPTTT, MaVoucher, NgayLap, 
        TongTienTruocGiam, TienGiam, TongThanhToan, TienKhachDua, TienThua, TrangThaiThanhToan
    )
    VALUES (
        @MaHD, @MaOrder, @MaNV, @MaPTTT, @MaVoucher, @NgayLap,
        @TongTienTruocGiam, @TienGiam, @TongThanhToan, @TienKhachDua, @TienThua, @TrangThaiThanhToan
    );
END
GO
-- 1. Tạo một Order mới chưa từng lập hóa đơn
/*INSERT INTO [ORDER] (MaOrder, MaBan, MaNV, MaTTOrder, ThoiGianTao, GhiChu) 
VALUES ('ORD002', 'B02', 'NV02', 'TTO01', GETDATE(), N'Khách gọi thêm món');

-- 2. Thêm chi tiết món ăn cho order mới này
INSERT INTO CT_ORDER (MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu) 
VALUES ('ORD002', 'M01', 3, 55000, N'3 tô bún thái');

-- 3. Lập hóa đơn cho 'ORD002' (Sử dụng mã hóa đơn mới hoàn toàn như 'HD015')
INSERT INTO HOA_DON (MaHD, MaOrder, MaNV, MaPTTT, MaVoucher, NgayLap, TienKhachDua, TrangThaiThanhToan) 
VALUES ('HD015', 'ORD002', 'NV01', 'PT01', 'VCP10', GETDATE(), 200000, N'Đã thanh toán');

-- 4. Kiểm tra kết quả
SELECT * FROM HOA_DON WHERE MaHD = 'HD015';
*/

GO
CREATE TRIGGER trg_KiemTraVaTruKhoTruocKhiOrder
ON CT_ORDER
INSTEAD OF INSERT
AS
BEGIN
    SET NOCOUNT ON;

    -- Kiểm tra xem trong các món khách vừa gọi, có nguyên liệu nào bị thiếu trong kho hay không
    IF EXISTS (
        SELECT 1
        FROM inserted i
        JOIN DINH_LUONG_MON d ON i.MaMon = d.MaMon
        JOIN NGUYEN_LIEU nl ON d.MaNL = nl.MaNL
        WHERE nl.SoLuongTon < (i.SoLuong * d.SoLuongDung)
    )
    BEGIN
        -- Nếu thiếu nguyên liệu, báo lỗi và hủy toàn bộ thao tác đặt món
        RAISERROR (N'Thất bại! Nguyên liệu trong kho không đủ để làm món này.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    -- Nếu ĐỦ nguyên liệu, tiến hành cho phép chèn dữ liệu vào bảng CT_ORDER
    INSERT INTO CT_ORDER (MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu)
    SELECT MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu
    FROM inserted;

    -- Đồng thời tự động trừ số lượng tồn kho nguyên liệu luôn
    UPDATE NL
    SET NL.SoLuongTon = NL.SoLuongTon - (i.SoLuong * d.SoLuongDung)
    FROM NGUYEN_LIEU NL
    JOIN DINH_LUONG_MON d ON NL.MaNL = d.MaNL
    JOIN inserted i ON d.MaMon = i.MaMon;
END
GO
/*
-- Tạo một Order mới
INSERT INTO [ORDER] (MaOrder, MaBan, MaNV, MaTTOrder, ThoiGianTao, GhiChu) 
VALUES ('ORD777', 'B01', 'NV02', 'TTO01', GETDATE(), N'Test gọi món hợp lệ');

-- Gọi 2 tô bún thái (M01). Kiểm tra thấy kho đủ tôm/mực -> Cho phép đặt và tự động trừ kho
INSERT INTO CT_ORDER (MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu) 
VALUES ('ORD777', 'M01', 2, 55000, N'2 tô bình thường');
-- Tạo thêm 1 Order nữa
INSERT INTO [ORDER] (MaOrder, MaBan, MaNV, MaTTOrder, ThoiGianTao, GhiChu) 
VALUES ('ORD888', 'B02', 'NV02', 'TTO01', GETDATE(), N'Test gọi món vượt quá kho');

-- Thử gọi tới 1000 tô bún Thái (chắc chắn vượt quá số lượng tôm/mực đang có trong kho)
-- SQL Server sẽ chặn lại, văng lỗi và không cho insert vào CT_ORDER
INSERT INTO CT_ORDER (MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu) 
VALUES ('ORD888', 'M01', 1000, 55000, N'1000 tô bún thái');

*/

CREATE TRIGGER trg_GhiNhatKyHoaDon
ON HOA_DON
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @MaHD VARCHAR(12), @MaNV VARCHAR(10), @NgayLap DATETIME;

    -- Lấy thông tin từ bảng tạm inserted
    SELECT @MaHD = i.MaHD, @MaNV = i.MaNV, @NgayLap = i.NgayLap
    FROM inserted i;

    -- Tự động chèn dòng nhật ký vào bảng NHAT_KY_HOAT_DONG
    -- Giả sử MaND (Mã người dùng) ta lấy tương ứng hoặc mặc định, ở đây ta insert trực tiếp mô tả
    INSERT INTO NHAT_KY_HOAT_DONG (MaNK, MaND, ThoiGian, HanhDong, DoiTuong, MaBanGhi, NoiDung, KetQua)
    VALUES (
        (SELECT ISNULL(MAX(MaNK), 0) + 1 FROM NHAT_KY_HOAT_DONG), -- Tự tăng MaNK
        1, -- ID người dùng mặc định (hoặc lấy theo nhân viên)
        @NgayLap,
        'INSERT',
        'HOA_DON',
        @MaHD,
        N'Nhân viên ' + @MaNV + N' lập hóa đơn thanh toán thành công mã: ' + @MaHD,
        'Thành công'
    );
END
GO
-- 1. Tạo một Order mới chưa từng lập hóa đơn
/*-- 0. (Tuỳ chọn) Thêm bàn B03 nếu chưa có trong danh sách bàn
INSERT INTO BAN (MaBan, TenBan, SucChua, MaTTBan, GhiChu) 
VALUES ('B03', N'Bàn 03', 4, 'TTB01', N'Bàn giữa quán');

-- 1. Tạo một Order mới gắn với bàn 'B03'
INSERT INTO [ORDER] (MaOrder, MaBan, MaNV, MaTTOrder, ThoiGianTao, GhiChu) 
VALUES ('ORD003', 'B03', 'NV02', 'TTO01', GETDATE(), N'Khách gọi thêm món');

-- 2. Thêm chi tiết món ăn cho order mới này
INSERT INTO CT_ORDER (MaOrder, MaMon, SoLuong, DonGiaTaiThoiDiem, GhiChu) 
VALUES ('ORD003', 'M01', 3, 55000, N'3 tô bún thái');

-- 3. Lập hóa đơn cho 'ORD003' (Sử dụng mã hóa đơn 'HD014')
INSERT INTO HOA_DON (MaHD, MaOrder, MaNV, MaPTTT, MaVoucher, NgayLap, TienKhachDua, TrangThaiThanhToan) 
VALUES ('HD014', 'ORD003', 'NV01', 'PT01', 'VCP10', GETDATE(), 200000, N'Đã thanh toán');

-- 4. Kiểm tra kết quả
SELECT * FROM HOA_DON WHERE MaHD = 'HD014';
SELECT * FROM NHAT_KY_HOAT_DONG;
*/

GO
CREATE TRIGGER trg_TuDongDoiTrangThaiBan
ON [ORDER]
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    -- Cập nhật trạng thái bàn thành 'TTB02' (Đang phục vụ) dựa vào MaBan vừa được đặt trong order mới
    UPDATE B
    SET B.MaTTBan = 'TTB02'
    FROM BAN B
    JOIN inserted i ON B.MaBan = i.MaBan;
END
GO

/*
-- 1. Kiểm tra trạng thái bàn B02 trước khi Order (đang là 'TTB01' - Trống)
SELECT MaBan, TenBan, MaTTBan FROM BAN WHERE MaBan = 'B02';

-- 2. Tạo một Order mới gắn vào bàn B02
INSERT INTO [ORDER] (MaOrder, MaBan, MaNV, MaTTOrder, ThoiGianTao, GhiChu) 
VALUES ('ORD999', 'B02', 'NV02', 'TTO01', GETDATE(), N'Khách vào bàn B02 gọi món');

-- 3. Kiểm tra lại trạng thái bàn B02 sau khi Order -> Sẽ tự động chuyển thành 'TTB02' (Đang phục vụ)
SELECT MaBan, TenBan, MaTTBan FROM BAN WHERE MaBan = 'B02';
*/




from sqlalchemy import (
    Column, Integer, BigInteger, String, Text, DECIMAL, Float,
    Enum, TIMESTAMP, ForeignKey, SmallInteger, func
)
from sqlalchemy.orm import relationship
from models.database import Base


class NguoiDung(Base):
    __tablename__ = "nguoiDung"

    id = Column(Integer, primary_key=True, autoincrement=True)
    hoTen = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    matKhau = Column(String(255), nullable=False)
    soDienThoai = Column(String(20), nullable=True)
    diaChi = Column(Text, nullable=True)
    anhDaiDien = Column(String(255), nullable=True)
    vaiTro = Column(Enum("khachHang", "quanTriVien"), nullable=False, default="khachHang")
    trangThai = Column(SmallInteger, nullable=False, default=1)
    ngayTao = Column(TIMESTAMP, server_default=func.current_timestamp())
    ngayCapNhat = Column(TIMESTAMP, server_default=func.current_timestamp(), onupdate=func.current_timestamp())


class SanPhamHoa(Base):
    __tablename__ = "sanPhamHoa"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tenSanPham = Column(String(150), nullable=False)
    nhanAi = Column(Enum("cucHoaMi", "boCongAnh", "hoaHong", "huongDuong", "tulip"), nullable=False)
    tenLoaiHoa = Column(String(100), nullable=False)
    giaBan = Column(DECIMAL(12, 2), nullable=False)
    soLuongTon = Column(Integer, nullable=False, default=0)
    moTa = Column(Text, nullable=True)
    hinhAnh = Column(String(255), nullable=True)
    dangMoBan = Column(SmallInteger, nullable=False, default=1)
    daXoa = Column(SmallInteger, nullable=False, default=0)
    nguoiTaoId = Column(Integer, ForeignKey("nguoiDung.id", ondelete="SET NULL"), nullable=True)
    ngayTao = Column(TIMESTAMP, server_default=func.current_timestamp())
    ngayCapNhat = Column(TIMESTAMP, server_default=func.current_timestamp(), onupdate=func.current_timestamp())


class DonHang(Base):
    __tablename__ = "donHang"

    id = Column(Integer, primary_key=True, autoincrement=True)
    maDonHang = Column(String(30), unique=True, nullable=False)
    nguoiDungId = Column(Integer, ForeignKey("nguoiDung.id", ondelete="RESTRICT"), nullable=False)
    tenNguoiNhan = Column(String(100), nullable=False)
    sdtNguoiNhan = Column(String(20), nullable=False)
    diaChiGiao = Column(Text, nullable=False)
    ghiChu = Column(Text, nullable=True)
    tongTien = Column(DECIMAL(12, 2), nullable=False)
    phuongThucThanhToan = Column(Enum("tienMat", "chuyenKhoan", "sepay"), nullable=False, default="tienMat")
    maGiaoDichVnpay = Column(String(50), nullable=True)
    nganHangVnpay = Column(String(30), nullable=True)
    thoiGianThanhToan = Column(TIMESTAMP, nullable=True)
    trangThaiThanhToan = Column(Enum("chuaThanhToan", "daThanhToan"), nullable=False, default="chuaThanhToan")
    trangThai = Column(
        Enum("choXacNhan", "daXacNhan", "dangGiao", "hoanThanh", "daHuy"),
        nullable=False,
        default="choXacNhan"
    )
    nguoiDuyetId = Column(Integer, ForeignKey("nguoiDung.id", ondelete="SET NULL"), nullable=True)
    ngayTao = Column(TIMESTAMP, server_default=func.current_timestamp())
    ngayCapNhat = Column(TIMESTAMP, server_default=func.current_timestamp(), onupdate=func.current_timestamp())

    chiTiet = relationship("ChiTietDonHang", back_populates="donHang", cascade="all, delete-orphan")
    nguoiDat = relationship("NguoiDung", foreign_keys=[nguoiDungId])
    giaoDichSepay = relationship("GiaoDichSepay", viewonly=True)


class GiaoDichSepay(Base):
    __tablename__ = "giaoDichSepay"

    # id giao dịch (UUID) của SePay làm khóa chính để một giao dịch không bị cộng hai lần.
    id = Column(String(36), primary_key=True)
    # NULL: có mã DH nhưng không khớp đơn SePay nào, quản trị viên đối soát.
    donHangId = Column(Integer, ForeignKey("donHang.id", ondelete="RESTRICT"), nullable=True, index=True)
    soTien = Column(BigInteger, nullable=False)
    noiDung = Column(String(255))
    maThamChieu = Column(String(64), nullable=True)
    ngayNhan = Column(TIMESTAMP, server_default=func.current_timestamp())


class ChiTietDonHang(Base):
    __tablename__ = "chiTietDonHang"

    id = Column(Integer, primary_key=True, autoincrement=True)
    donHangId = Column(Integer, ForeignKey("donHang.id", ondelete="CASCADE"), nullable=False)
    sanPhamHoaId = Column(Integer, ForeignKey("sanPhamHoa.id", ondelete="RESTRICT"), nullable=False)
    soLuong = Column(Integer, nullable=False)
    donGia = Column(DECIMAL(12, 2), nullable=False)

    donHang = relationship("DonHang", back_populates="chiTiet")
    sanPham = relationship("SanPhamHoa")


class LichSuNhanDien(Base):
    __tablename__ = "lichSuNhanDien"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nguoiDungId = Column(Integer, ForeignKey("nguoiDung.id", ondelete="SET NULL"), nullable=True)
    duongDanAnh = Column(String(255), nullable=False)
    nhanDuDoan = Column(String(50), nullable=False)
    doTinCay = Column(Float, nullable=False)
    ngayTao = Column(TIMESTAMP, server_default=func.current_timestamp())

    nguoiDung = relationship("NguoiDung", foreign_keys=[nguoiDungId])

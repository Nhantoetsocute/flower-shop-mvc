from typing import Annotated, List, Optional, Literal
from pydantic import BaseModel, EmailStr, Field, StringConstraints


# --- AUTH SCHEMAS ---
class DangKyRequest(BaseModel):
    hoTen: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    matKhau: str = Field(..., min_length=6)
    soDienThoai: Optional[str] = None
    diaChi: Optional[str] = None


class DangNhapRequest(BaseModel):
    email: EmailStr
    matKhau: str


class AdminTaoNguoiDungRequest(BaseModel):
    hoTen: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    matKhau: str = Field(..., min_length=6)
    soDienThoai: Optional[str] = None
    diaChi: Optional[str] = None
    vaiTro: Literal["khachHang", "quanTriVien"] = "khachHang"
    trangThai: int = Field(1, ge=0, le=1)


class AdminCapNhatNguoiDungRequest(BaseModel):
    hoTen: Optional[str] = Field(None, min_length=2, max_length=100)
    soDienThoai: Optional[str] = None
    diaChi: Optional[str] = None
    vaiTro: Optional[Literal["khachHang", "quanTriVien"]] = None
    trangThai: Optional[int] = Field(None, ge=0, le=1)
    matKhauMoi: Optional[str] = Field(None, min_length=6)


# --- FLOWER SCHEMAS ---
NhanAiType = Literal["cucHoaMi", "boCongAnh", "hoaHong", "huongDuong", "tulip"]


class SanPhamHoaCreate(BaseModel):
    tenSanPham: str
    nhanAi: NhanAiType
    tenLoaiHoa: str
    giaBan: float = Field(..., gt=0)
    soLuongTon: int = Field(..., ge=0)
    moTa: Optional[str] = None
    hinhAnh: Optional[str] = None
    dangMoBan: int = 1


class SanPhamHoaUpdate(BaseModel):
    tenSanPham: Optional[str] = None
    nhanAi: Optional[NhanAiType] = None
    tenLoaiHoa: Optional[str] = None
    giaBan: Optional[float] = Field(None, gt=0)
    soLuongTon: Optional[int] = Field(None, ge=0)
    moTa: Optional[str] = None
    hinhAnh: Optional[str] = None
    dangMoBan: Optional[int] = None


# --- ORDER SCHEMAS ---
class MonHangItem(BaseModel):
    sanPhamHoaId: int
    soLuong: int = Field(..., gt=0)


class TaoDonHangRequest(BaseModel):
    tenNguoiNhan: str
    sdtNguoiNhan: str
    diaChiGiao: str
    ghiChu: Optional[str] = None
    phuongThucThanhToan: Literal["tienMat", "chuyenKhoan", "sepay"] = "tienMat"
    danhSachSanPham: List[MonHangItem]


class CapNhatTrangThaiDonRequest(BaseModel):
    trangThai: Literal["choXacNhan", "daXacNhan", "dangGiao", "hoanThanh", "daHuy"]
    trangThaiThanhToan: Optional[Literal["chuaThanhToan", "daThanhToan"]] = None


class GanGiaoDichRequest(BaseModel):
    maDonHang: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=30)]

from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from config import bat_buoc
from models.database import get_db
from models.entities import NguoiDung
from models.schemas import DangKyRequest, DangNhapRequest

SECRET_KEY = bat_buoc("JWT_SECRET", 32)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24

security = HTTPBearer(auto_error=False)


def bam_mat_khau(mat_khau: str) -> str:
    return bcrypt.hashpw(mat_khau.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def kiem_tra_mat_khau(mat_khau: str, mat_khau_hash: str) -> bool:
    try:
        return bcrypt.checkpw(mat_khau.encode("utf-8"), mat_khau_hash.encode("utf-8"))
    except ValueError:
        return False


def tao_jwt_token(user: NguoiDung) -> str:
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "vaiTro": user.vaiTro,
        "exp": datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def lay_nguoi_dung_hien_tai(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> NguoiDung:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Vui lòng đăng nhập")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token không hợp lệ hoặc đã hết hạn")

    user = db.query(NguoiDung).filter(NguoiDung.id == user_id, NguoiDung.trangThai == 1).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản không tồn tại hoặc đã bị khóa")
    return user


def lay_nguoi_dung_tuy_chon(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    if not credentials:
        return None
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return db.query(NguoiDung).filter(NguoiDung.id == int(payload.get("sub"))).first()
    except Exception:
        return None


def yeu_cau_quan_tri_vien(current_user: NguoiDung = Depends(lay_nguoi_dung_hien_tai)) -> NguoiDung:
    if current_user.vaiTro != "quanTriVien":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ Quản trị viên mới có quyền thao tác")
    return current_user


def xu_ly_dang_ky(data: DangKyRequest, db: Session):
    ton_tai = db.query(NguoiDung).filter(NguoiDung.email == data.email).first()
    if ton_tai:
        raise HTTPException(status_code=400, detail="Email này đã được sử dụng")

    nguoi_dung_moi = NguoiDung(
        hoTen=data.hoTen,
        email=data.email,
        matKhau=bam_mat_khau(data.matKhau),
        soDienThoai=data.soDienThoai,
        diaChi=data.diaChi,
        vaiTro="khachHang"
    )
    db.add(nguoi_dung_moi)
    db.commit()
    db.refresh(nguoi_dung_moi)

    token = tao_jwt_token(nguoi_dung_moi)
    return {
        "thongBao": "Đăng ký tài khoản thành công",
        "accessToken": token,
        "nguoiDung": {
            "id": nguoi_dung_moi.id,
            "hoTen": nguoi_dung_moi.hoTen,
            "email": nguoi_dung_moi.email,
            "vaiTro": nguoi_dung_moi.vaiTro,
            "anhDaiDien": nguoi_dung_moi.anhDaiDien,
        }
    }


def xu_ly_dang_nhap(data: DangNhapRequest, db: Session):
    user = db.query(NguoiDung).filter(NguoiDung.email == data.email).first()
    if not user or not kiem_tra_mat_khau(data.matKhau, user.matKhau):
        raise HTTPException(status_code=401, detail="Sai email hoặc mật khẩu")
    if user.trangThai == 0:
        raise HTTPException(status_code=403, detail="Tài khoản của bạn đã bị khóa")

    token = tao_jwt_token(user)
    return {
        "thongBao": "Đăng nhập thành công",
        "accessToken": token,
        "nguoiDung": {
            "id": user.id,
            "hoTen": user.hoTen,
            "email": user.email,
            "soDienThoai": user.soDienThoai,
            "diaChi": user.diaChi,
            "vaiTro": user.vaiTro,
            "anhDaiDien": user.anhDaiDien,
        }
    }

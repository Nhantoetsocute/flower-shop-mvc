import os
import uuid
from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from models.database import get_db
from models.entities import NguoiDung, DonHang
from models.schemas import (
    DangKyRequest, DangNhapRequest, AdminTaoNguoiDungRequest,
    AdminCapNhatNguoiDungRequest,
)
from controllers.auth_controller import (
    bam_mat_khau, xu_ly_dang_ky, xu_ly_dang_nhap,
    yeu_cau_quan_tri_vien, lay_nguoi_dung_hien_tai,
)

router = APIRouter(prefix="/api/auth", tags=["Xác thực & Phân quyền"])


@router.post("/dang-ky")
def dang_ky(data: DangKyRequest, db: Session = Depends(get_db)):
    return xu_ly_dang_ky(data, db)


@router.post("/dang-nhap")
def dang_nhap(data: DangNhapRequest, db: Session = Depends(get_db)):
    return xu_ly_dang_nhap(data, db)


@router.get("/thong-tin-cua-toi")
def thong_tin_cua_toi(current_user: NguoiDung = Depends(lay_nguoi_dung_hien_tai)):
    return {"id": current_user.id, "hoTen": current_user.hoTen, "email": current_user.email,
            "soDienThoai": current_user.soDienThoai, "diaChi": current_user.diaChi,
            "vaiTro": current_user.vaiTro, "anhDaiDien": current_user.anhDaiDien}


@router.post("/cap-nhat-avatar")
async def cap_nhat_avatar(
    file: UploadFile = File(...),
    current_user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Vui lòng tải lên tệp hình ảnh hợp lệ")

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        ext = ".jpg"
    filename = f"avatar_{current_user.id}_{uuid.uuid4().hex}{ext}"
    upload_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
    os.makedirs(upload_dir, exist_ok=True)
    filepath = os.path.join(upload_dir, filename)

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Tệp ảnh tải lên đang trống")
    with open(filepath, "wb") as saved_file:
        saved_file.write(contents)

    old_avatar = current_user.anhDaiDien
    current_user.anhDaiDien = f"/uploads/{filename}"
    try:
        db.commit()
        db.refresh(current_user)
    except Exception:
        db.rollback()
        if os.path.exists(filepath):
            os.remove(filepath)
        raise

    if old_avatar and old_avatar.startswith("/uploads/avatar_"):
        old_path = os.path.join(upload_dir, os.path.basename(old_avatar))
        if old_path != filepath and os.path.isfile(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass

    return {"thongBao": "Cập nhật ảnh đại diện thành công", "anhDaiDien": current_user.anhDaiDien}


@router.get("/admin/nguoi-dung")
def danh_sach_nguoi_dung(
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    order_counts = dict(
        db.query(DonHang.nguoiDungId, func.count(DonHang.id))
        .group_by(DonHang.nguoiDungId).all()
    )
    users = db.query(NguoiDung).order_by(NguoiDung.id.desc()).all()
    return [{
        "id": user.id,
        "hoTen": user.hoTen,
        "email": user.email,
        "soDienThoai": user.soDienThoai,
        "diaChi": user.diaChi,
        "anhDaiDien": user.anhDaiDien,
        "vaiTro": user.vaiTro,
        "trangThai": user.trangThai,
        "ngayTao": user.ngayTao,
        "ngayCapNhat": user.ngayCapNhat,
        "soDonHang": order_counts.get(user.id, 0),
    } for user in users]


@router.post("/admin/nguoi-dung", status_code=201)
def tao_nguoi_dung_admin(
    data: AdminTaoNguoiDungRequest,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    if db.query(NguoiDung.id).filter(NguoiDung.email == str(data.email)).first():
        raise HTTPException(status_code=400, detail="Email này đã được sử dụng")
    user = NguoiDung(
        hoTen=data.hoTen.strip(), email=str(data.email).lower(),
        matKhau=bam_mat_khau(data.matKhau), soDienThoai=data.soDienThoai,
        diaChi=data.diaChi, vaiTro=data.vaiTro, trangThai=data.trangThai,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email này đã được sử dụng")
    db.refresh(user)
    return {"thongBao": "Đã tạo tài khoản thành công", "id": user.id}


@router.put("/admin/nguoi-dung/{user_id}")
def cap_nhat_nguoi_dung_admin(
    user_id: int,
    data: AdminCapNhatNguoiDungRequest,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    user = db.query(NguoiDung).filter(NguoiDung.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    changes = data.dict(exclude_unset=True)
    if user_id == admin.id:
        if changes.get("vaiTro") == "khachHang":
            raise HTTPException(status_code=400, detail="Bạn không thể tự hạ quyền quản trị viên")
        if changes.get("trangThai") == 0:
            raise HTTPException(status_code=400, detail="Bạn không thể tự khóa tài khoản quản trị của mình")
    password = changes.pop("matKhauMoi", None)
    if password:
        user.matKhau = bam_mat_khau(password)
    for field in ("hoTen", "soDienThoai", "diaChi", "vaiTro", "trangThai"):
        if field in changes:
            value = changes[field]
            setattr(user, field, value.strip() if field == "hoTen" and value else value)
    db.commit()
    db.refresh(user)
    return {"thongBao": "Đã cập nhật tài khoản thành công"}


@router.put("/admin/nguoi-dung/{user_id}/trang-thai")
def cap_nhat_trang_thai_nguoi_dung(
    user_id: int,
    trangThai: int = Body(..., embed=True),
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    if trangThai not in (0, 1):
        raise HTTPException(status_code=422, detail="Trạng thái chỉ nhận giá trị 0 hoặc 1")
    if user_id == admin.id and trangThai == 0:
        raise HTTPException(status_code=400, detail="Bạn không thể tự khóa tài khoản quản trị của mình")
    user = db.query(NguoiDung).filter(NguoiDung.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    user.trangThai = trangThai
    db.commit()
    db.refresh(user)
    return {
        "thongBao": "Đã cập nhật trạng thái người dùng",
        "nguoiDung": {"id": user.id, "trangThai": user.trangThai}
    }


@router.delete("/admin/nguoi-dung/{user_id}")
def xoa_nguoi_dung_admin(
    user_id: int,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Bạn không thể xóa tài khoản quản trị đang đăng nhập")
    user = db.query(NguoiDung).filter(NguoiDung.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    if db.query(DonHang.id).filter(DonHang.nguoiDungId == user_id).first():
        raise HTTPException(
            status_code=400,
            detail="Tài khoản này đã phát sinh đơn hàng, vui lòng chuyển sang trạng thái Khóa thay vì xóa vĩnh viễn",
        )
    db.delete(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Tài khoản này đã phát sinh dữ liệu liên quan, vui lòng khóa thay vì xóa vĩnh viễn",
        )
    return {"thongBao": "Đã xóa tài khoản thành công"}

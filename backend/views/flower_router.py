import os
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy.orm import Session
from models.database import get_db
from models.entities import NguoiDung
from models.schemas import SanPhamHoaCreate, SanPhamHoaUpdate
from controllers.auth_controller import yeu_cau_quan_tri_vien, lay_nguoi_dung_tuy_chon
from controllers.flower_controller import (
    lay_danh_sach_hoa, lay_chi_tiet_hoa, them_san_pham_hoa,
    cap_nhat_san_pham_hoa, xoa_san_pham_hoa, nhan_dien_hoa_bang_anh,
    lay_lich_su_nhan_dien, xoa_lich_su_nhan_dien,
    xoa_toan_bo_lich_su_nhan_dien,
)

router = APIRouter(prefix="/api/hoa", tags=["Sản phẩm Hoa & AI SVM"])


@router.get("")
def danh_sach_hoa(
    nhanAi: Optional[str] = None,
    tuKhoa: Optional[str] = None,
    sapXep: Optional[str] = "moiNhat",
    db: Session = Depends(get_db),
):
    return lay_danh_sach_hoa(nhanAi, la_admin=False, db=db, tu_khoa=tuKhoa, sap_xep=sapXep)


@router.get("/admin/tat-ca")
def danh_sach_hoa_admin(
    nhanAi: Optional[str] = None,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    return lay_danh_sach_hoa(nhanAi, la_admin=True, db=db)


@router.get("/admin/lich-su-nhan-dien")
def lich_su_nhan_dien_admin(
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    return lay_lich_su_nhan_dien(db)


@router.delete("/admin/lich-su-nhan-dien")
def xoa_toan_bo_lich_su_admin(
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    return xoa_toan_bo_lich_su_nhan_dien(db)


@router.delete("/admin/lich-su-nhan-dien/{lich_su_id}")
def xoa_lich_su_admin(
    lich_su_id: int,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    return xoa_lich_su_nhan_dien(lich_su_id, db)


@router.get("/{hoa_id}")
def chi_tiet_hoa(hoa_id: int, db: Session = Depends(get_db)):
    return lay_chi_tiet_hoa(hoa_id, db)


@router.post("/nhan-dien")
async def nhan_dien_hoa(
    file: UploadFile = File(...),
    current_user: Optional[NguoiDung] = Depends(lay_nguoi_dung_tuy_chon),
    db: Session = Depends(get_db)
):
    return await nhan_dien_hoa_bang_anh(file, current_user, db)


@router.post("/upload-anh")
async def upload_anh_san_pham(
    file: UploadFile = File(...),
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien)
):
    os.makedirs("uploads", exist_ok=True)
    ext = os.path.splitext(file.filename)[1] or ".jpg"
    filename = f"flower_{uuid.uuid4().hex}{ext}"
    filepath = os.path.join("uploads", filename)
    with open(filepath, "wb") as f:
        f.write(await file.read())
    return {"hinhAnh": f"/uploads/{filename}"}


@router.post("")
def tao_hoa(
    data: SanPhamHoaCreate,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    return them_san_pham_hoa(data, admin, db)


@router.put("/{hoa_id}")
def sua_hoa(
    hoa_id: int,
    data: SanPhamHoaUpdate,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    return cap_nhat_san_pham_hoa(hoa_id, data, db)


@router.delete("/{hoa_id}")
def xoa_hoa(
    hoa_id: int,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    return xoa_san_pham_hoa(hoa_id, db)

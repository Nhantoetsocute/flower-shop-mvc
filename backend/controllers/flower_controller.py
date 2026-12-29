import os
import uuid
from pathlib import Path
from typing import Optional
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload
from models.entities import SanPhamHoa, ChiTietDonHang, LichSuNhanDien, NguoiDung
from models.schemas import SanPhamHoaCreate, SanPhamHoaUpdate
from ai_engine.predictor import du_doan_loai_hoa

UPLOAD_DIR = "uploads"


def lay_danh_sach_hoa(
    nhan_ai: Optional[str], la_admin: bool, db: Session,
    tu_khoa: Optional[str] = None, sap_xep: Optional[str] = "moiNhat",
):
    query = db.query(SanPhamHoa).filter(SanPhamHoa.daXoa == 0)
    if not la_admin:
        query = query.filter(SanPhamHoa.dangMoBan == 1)
    if nhan_ai:
        query = query.filter(SanPhamHoa.nhanAi == nhan_ai)
    if tu_khoa and tu_khoa.strip():
        term = f"%{tu_khoa.strip()}%"
        query = query.filter(
            SanPhamHoa.tenSanPham.ilike(term) | SanPhamHoa.moTa.ilike(term)
        )
    if sap_xep == "giaTang":
        query = query.order_by(SanPhamHoa.giaBan.asc(), SanPhamHoa.id.desc())
    elif sap_xep == "giaGiam":
        query = query.order_by(SanPhamHoa.giaBan.desc(), SanPhamHoa.id.desc())
    else:
        query = query.order_by(SanPhamHoa.id.desc())
    return query.all()


def lay_chi_tiet_hoa(hoa_id: int, db: Session):
    hoa = db.query(SanPhamHoa).filter(SanPhamHoa.id == hoa_id, SanPhamHoa.daXoa == 0).first()
    if not hoa:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm hoa")
    return hoa


def lay_lich_su_nhan_dien(db: Session):
    records = (
        db.query(LichSuNhanDien)
        .options(joinedload(LichSuNhanDien.nguoiDung))
        .order_by(LichSuNhanDien.id.desc())
        .all()
    )
    return [{
        "id": record.id,
        "nguoiDungId": record.nguoiDungId,
        "duongDanAnh": record.duongDanAnh,
        "nhanDuDoan": record.nhanDuDoan,
        "doTinCay": record.doTinCay,
        "ngayTao": record.ngayTao,
        "nguoiDung": ({"hoTen": record.nguoiDung.hoTen, "email": record.nguoiDung.email}
                      if record.nguoiDung else None),
    } for record in records]


def _xoa_anh_lich_su(duong_dan: Optional[str]):
    if not duong_dan or not duong_dan.startswith("/uploads/"):
        return
    filename = os.path.basename(duong_dan.split("?", 1)[0])
    if not filename.startswith("ai_") or filename in {".", ".."}:
        return
    uploads_dir = Path("uploads").resolve()
    image_path = (uploads_dir / filename).resolve()
    if image_path.parent != uploads_dir:
        return
    try:
        if image_path.is_file():
            os.remove(image_path)
    except OSError:
        # DB history is authoritative; a filesystem permission issue must not
        # undo a successful deletion of the database row.
        pass


def xoa_lich_su_nhan_dien(lich_su_id: int, db: Session):
    record = db.query(LichSuNhanDien).filter(LichSuNhanDien.id == lich_su_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi lịch sử nhận diện")
    image_path = record.duongDanAnh
    db.delete(record)
    db.commit()
    _xoa_anh_lich_su(image_path)
    return {"thongBao": "Đã xóa bản ghi lịch sử nhận diện"}


def xoa_toan_bo_lich_su_nhan_dien(db: Session):
    records = db.query(LichSuNhanDien.duongDanAnh).all()
    paths = [record[0] for record in records]
    db.query(LichSuNhanDien).delete(synchronize_session=False)
    db.commit()
    for image_path in paths:
        _xoa_anh_lich_su(image_path)
    return {"thongBao": "Đã xóa toàn bộ lịch sử nhận diện AI"}


def them_san_pham_hoa(data: SanPhamHoaCreate, admin: NguoiDung, db: Session):
    hoa_moi = SanPhamHoa(**data.model_dump(), nguoiTaoId=admin.id)
    db.add(hoa_moi)
    db.commit()
    db.refresh(hoa_moi)
    return hoa_moi


def cap_nhat_san_pham_hoa(hoa_id: int, data: SanPhamHoaUpdate, db: Session):
    hoa = lay_chi_tiet_hoa(hoa_id, db)
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(hoa, key, value)
    db.commit()
    db.refresh(hoa)
    return hoa


def xoa_san_pham_hoa(hoa_id: int, db: Session):
    hoa = lay_chi_tiet_hoa(hoa_id, db)
    da_co_don = db.query(ChiTietDonHang).filter(ChiTietDonHang.sanPhamHoaId == hoa_id).first()

    if da_co_don:
        # Xóa mềm để bảo toàn lịch sử đơn hàng cũ
        hoa.daXoa = 1
        hoa.dangMoBan = 0
        db.commit()
        return {"thongBao": "Sản phẩm đã có trong đơn hàng nên được chuyển sang trạng thái ẩn (xóa mềm)"}

    # Xóa cứng nếu chưa từng phát sinh đơn hàng
    db.delete(hoa)
    db.commit()
    return {"thongBao": "Đã xóa vĩnh viễn sản phẩm hoa"}


async def nhan_dien_hoa_bang_anh(file: UploadFile, current_user: Optional[NguoiDung], db: Session):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Vui lòng tải lên tệp hình ảnh hợp lệ")

    image_bytes = await file.read()

    # Lưu ảnh tải lên vào thư mục uploads/
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = os.path.splitext(file.filename)[1] or ".jpg"
    saved_filename = f"ai_{uuid.uuid4().hex}{ext}"
    saved_path = os.path.join(UPLOAD_DIR, saved_filename)
    with open(saved_path, "wb") as f:
        f.write(image_bytes)

    # Chạy mô hình SVM dự đoán
    ket_qua_ai = du_doan_loai_hoa(image_bytes, nguong_tin_cay=0.60)

    # Lưu vết vào bảng lichSuNhanDien
    lich_su = LichSuNhanDien(
        nguoiDungId=current_user.id if current_user else None,
        duongDanAnh=f"/uploads/{saved_filename}",
        nhanDuDoan=ket_qua_ai["nhanDuDoan"],
        doTinCay=ket_qua_ai["doTinCay"]
    )
    db.add(lich_su)
    db.commit()

    # Nếu đạt ngưỡng >= 60%, truy vấn danh sách bó hoa tương ứng trong MySQL
    san_pham_goi_y = []
    if ket_qua_ai["nhanDienThanhCong"]:
        san_pham_goi_y = (
            db.query(SanPhamHoa)
            .filter(
                SanPhamHoa.nhanAi == ket_qua_ai["nhanDuDoan"],
                SanPhamHoa.dangMoBan == 1,
                SanPhamHoa.daXoa == 0,
                SanPhamHoa.soLuongTon > 0
            )
            .all()
        )

    return {
        **ket_qua_ai,
        "anhDaTaiLen": f"/uploads/{saved_filename}",
        "sanPhamGoiY": san_pham_goi_y
    }

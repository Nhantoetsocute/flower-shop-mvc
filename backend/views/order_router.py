from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session, joinedload, selectinload
from models.database import get_db
from models.entities import NguoiDung, DonHang, ChiTietDonHang
from models.schemas import TaoDonHangRequest, CapNhatTrangThaiDonRequest, GanGiaoDichRequest
from controllers.auth_controller import lay_nguoi_dung_hien_tai, yeu_cau_quan_tri_vien
from controllers.order_controller import (
    tao_don_hang, cap_nhat_trang_thai_don,
    lay_don_hang_cua_user, huy_don_hang_cua_user,
    tao_lai_thanh_toan_vnpay, xac_thuc_ket_qua_vnpay, tao_phan_hoi_vnpay_test,
)
from controllers.sepay_controller import trang_thai_thanh_toan_sepay, giao_dich_chua_khop, gan_giao_dich

router = APIRouter(prefix="/api/don-hang", tags=["Quản lý Đơn hàng"])


@router.post("")
def dat_hang(
    data: TaoDonHangRequest,
    request: Request,
    user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db)
):
    return tao_don_hang(data, user, db, request.client.host if request.client else "127.0.0.1")


@router.get("/vnpay/xac-thuc-ket-qua")
def xac_thuc_ket_qua_thanh_toan_vnpay(request: Request, db: Session = Depends(get_db)):
    return xac_thuc_ket_qua_vnpay(dict(request.query_params), db)


@router.post("/vnpay/tao-phan-hoi-test")
def tao_phan_hoi_test_vnpay(
    data: dict,
    request: Request,
    user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db),
):
    if request.client and request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(status_code=403, detail="Cổng mô phỏng chỉ cho phép yêu cầu từ localhost")
    return tao_phan_hoi_vnpay_test(str(data.get("maDonHang", "")), user, db,
                                   str(data.get("vnp_ResponseCode", "")),
                                   str(data.get("vnp_TransactionNo", "")))


@router.post("/{don_id}/thanh-toan-lai-vnpay")
def thanh_toan_lai_vnpay(
    don_id: int,
    request: Request,
    user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db),
):
    return tao_lai_thanh_toan_vnpay(don_id, user, db, request.client.host if request.client else "127.0.0.1")


@router.get("/{don_id}/sepay")
def thong_tin_thanh_toan_sepay(
    don_id: int,
    user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db),
):
    return trang_thai_thanh_toan_sepay(don_id, user, db)


@router.get("/cua-toi")
def lich_su_don_hang_user(
    user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db)
):
    orders = lay_don_hang_cua_user(user, db)
    return [{
        "id": order.id,
        "maDonHang": order.maDonHang,
        "tenNguoiNhan": order.tenNguoiNhan,
        "sdtNguoiNhan": order.sdtNguoiNhan,
        "diaChiGiao": order.diaChiGiao,
        "ghiChu": order.ghiChu,
        "tongTien": float(order.tongTien),
        "phuongThucThanhToan": order.phuongThucThanhToan,
        "trangThaiThanhToan": order.trangThaiThanhToan,
        "maGiaoDichVnpay": order.maGiaoDichVnpay,
        "nganHangVnpay": order.nganHangVnpay,
        "thoiGianThanhToan": order.thoiGianThanhToan,
        "soTienDaNhan": sum(gd.soTien for gd in order.giaoDichSepay),
        "trangThai": order.trangThai,
        "ngayTao": order.ngayTao,
        "chiTiet": [{
            "id": item.id,
            "sanPhamHoaId": item.sanPhamHoaId,
            "soLuong": item.soLuong,
            "donGia": float(item.donGia),
            "sanPham": ({
                "id": item.sanPham.id,
                "tenSanPham": item.sanPham.tenSanPham,
                "tenLoaiHoa": item.sanPham.tenLoaiHoa,
                "hinhAnh": item.sanPham.hinhAnh,
                "soLuongTon": item.sanPham.soLuongTon,
                "dangMoBan": item.sanPham.dangMoBan,
            } if item.sanPham else None),
        } for item in order.chiTiet],
    } for order in orders]


@router.put("/{don_id}/huy")
def khach_hang_huy_don_hang(
    don_id: int,
    user: NguoiDung = Depends(lay_nguoi_dung_hien_tai),
    db: Session = Depends(get_db),
):
    return huy_don_hang_cua_user(don_id, user, db)


@router.get("/admin/tat-ca")
def danh_sach_don_admin(
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    orders = (
        db.query(DonHang)
        .options(
            joinedload(DonHang.chiTiet).joinedload(ChiTietDonHang.sanPham),
            joinedload(DonHang.nguoiDat),
            selectinload(DonHang.giaoDichSepay),
        )
        .order_by(DonHang.id.desc())
        .all()
    )
    return [{
        "id": order.id,
        "maDonHang": order.maDonHang,
        "nguoiDungId": order.nguoiDungId,
        "nguoiDat": ({"hoTen": order.nguoiDat.hoTen, "email": order.nguoiDat.email} if order.nguoiDat else None),
        "tenNguoiNhan": order.tenNguoiNhan,
        "sdtNguoiNhan": order.sdtNguoiNhan,
        "diaChiGiao": order.diaChiGiao,
        "ghiChu": order.ghiChu,
        "tongTien": float(order.tongTien),
        "phuongThucThanhToan": order.phuongThucThanhToan,
        "trangThaiThanhToan": order.trangThaiThanhToan,
        "maGiaoDichVnpay": order.maGiaoDichVnpay,
        "nganHangVnpay": order.nganHangVnpay,
        "thoiGianThanhToan": order.thoiGianThanhToan,
        "soTienDaNhan": sum(gd.soTien for gd in order.giaoDichSepay),
        "trangThai": order.trangThai,
        "nguoiDuyetId": order.nguoiDuyetId,
        "ngayTao": order.ngayTao,
        "chiTiet": [{
            "id": item.id,
            "sanPhamHoaId": item.sanPhamHoaId,
            "soLuong": item.soLuong,
            "donGia": float(item.donGia),
            "sanPham": ({
                "id": item.sanPham.id,
                "tenSanPham": item.sanPham.tenSanPham,
                "tenLoaiHoa": item.sanPham.tenLoaiHoa,
                "hinhAnh": item.sanPham.hinhAnh,
            } if item.sanPham else None),
        } for item in order.chiTiet],
    } for order in orders]


@router.get("/admin/sepay/chua-khop")
def danh_sach_giao_dich_chua_khop(
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    return giao_dich_chua_khop(db)


@router.put("/admin/sepay/{giao_dich_id}/gan")
def gan_giao_dich_vao_don(
    giao_dich_id: str,
    data: GanGiaoDichRequest,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db),
):
    return gan_giao_dich(giao_dich_id, data.maDonHang, db)


@router.put("/admin/{don_id}/trang-thai")
def duyet_don_hang(
    don_id: int,
    data: CapNhatTrangThaiDonRequest,
    admin: NguoiDung = Depends(yeu_cau_quan_tri_vien),
    db: Session = Depends(get_db)
):
    return cap_nhat_trang_thai_don(don_id, data, admin, db)

from datetime import datetime
import random
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload, selectinload
from models.entities import DonHang, ChiTietDonHang, SanPhamHoa, NguoiDung
from models.schemas import TaoDonHangRequest, CapNhatTrangThaiDonRequest
from controllers.vnpay_helper import tao_url_thanh_toan_vnpay, kiem_tra_chu_ky_vnpay, tao_url_ket_qua_test, VNP_TMN_CODE
from controllers.sepay_controller import cap_nhat_thanh_toan, dong_bo, hoan_ton_kho, tong_da_nhan
from controllers.sepay_helper import da_cau_hinh


def tao_don_hang(data: TaoDonHangRequest, user: NguoiDung, db: Session, ip_addr: str = "127.0.0.1"):
    if user.vaiTro == "quanTriVien":
        raise HTTPException(status_code=403, detail="Tài khoản Quản trị viên không được phép đặt mua hàng")
    if not data.danhSachSanPham:
        raise HTTPException(status_code=400, detail="Giỏ hàng đang trống")
    if data.phuongThucThanhToan == "sepay" and not da_cau_hinh():
        raise HTTPException(status_code=503, detail="Thanh toán SePay tạm thời không khả dụng, vui lòng chọn phương thức khác")

    tong_tien = 0
    chi_tiet_items = []

    # Kiểm tra tồn kho & tính tổng tiền
    for item in sorted(data.danhSachSanPham, key=lambda mon: mon.sanPhamHoaId):
        hoa = (
            db.query(SanPhamHoa)
            .filter(SanPhamHoa.id == item.sanPhamHoaId, SanPhamHoa.dangMoBan == 1, SanPhamHoa.daXoa == 0)
            .with_for_update()
            .first()
        )
        if not hoa:
            raise HTTPException(status_code=404, detail=f"Sản phẩm ID {item.sanPhamHoaId} không tồn tại")
        if hoa.soLuongTon < item.soLuong:
            raise HTTPException(status_code=400, detail=f"'{hoa.tenSanPham}' chỉ còn {hoa.soLuongTon} bó")

        don_gia = float(hoa.giaBan)
        tong_tien += don_gia * item.soLuong
        hoa.soLuongTon -= item.soLuong

        chi_tiet_items.append(
            ChiTietDonHang(sanPhamHoaId=hoa.id, soLuong=item.soLuong, donGia=don_gia)
        )

    ma_don = f"DH{datetime.now().strftime('%Y%m%d')}{random.randint(1000, 9999)}"
    don_hang = DonHang(
        maDonHang=ma_don,
        nguoiDungId=user.id,
        tenNguoiNhan=data.tenNguoiNhan,
        sdtNguoiNhan=data.sdtNguoiNhan,
        diaChiGiao=data.diaChiGiao,
        ghiChu=data.ghiChu,
        tongTien=tong_tien,
        phuongThucThanhToan=data.phuongThucThanhToan,
        chiTiet=chi_tiet_items
    )
    db.add(don_hang)
    db.commit()
    db.refresh(don_hang)
    if data.phuongThucThanhToan == "chuyenKhoan":
        payment_url = tao_url_thanh_toan_vnpay(don_hang.maDonHang, tong_tien, ip_addr)
        return {"thongBao": "Khởi tạo đơn hàng thành công, đang chuyển sang VNPAY...",
                "maDonHang": don_hang.maDonHang, "donHangId": don_hang.id,
                "yeuCauThanhToanVnpay": True, "paymentUrl": payment_url}
    if data.phuongThucThanhToan == "sepay":
        return {"thongBao": "Đặt hàng thành công, vui lòng quét mã QR để thanh toán",
                "maDonHang": don_hang.maDonHang, "donHangId": don_hang.id,
                "yeuCauThanhToanSepay": True}
    return {"thongBao": "Đặt hàng thành công", "maDonHang": don_hang.maDonHang, "donHangId": don_hang.id}


def lay_don_hang_cua_user(user: NguoiDung, db: Session):
    return (
        db.query(DonHang)
        .options(joinedload(DonHang.chiTiet).joinedload(ChiTietDonHang.sanPham), selectinload(DonHang.giaoDichSepay))
        .filter(DonHang.nguoiDungId == user.id)
        .order_by(DonHang.id.desc())
        .all()
    )


def huy_don_hang_cua_user(don_id: int, user: NguoiDung, db: Session):
    user_id = user.id
    cho_tra_sepay = db.query(DonHang.id).filter(
        DonHang.id == don_id, DonHang.nguoiDungId == user_id, DonHang.phuongThucThanhToan == "sepay",
        DonHang.trangThai == "choXacNhan", DonHang.trangThaiThanhToan == "chuaThanhToan",
    ).first()
    if cho_tra_sepay:
        # Kéo tiền vừa chuyển về trước khi hủy, để không phải hoàn tiền. Đóng transaction trước khi gọi SePay.
        db.commit()
        if not dong_bo(bat_buoc=True):
            raise HTTPException(status_code=409, detail="Chưa kiểm tra được giao dịch SePay, vui lòng thử hủy lại sau ít phút")
    don = (
        db.query(DonHang)
        .filter(DonHang.id == don_id, DonHang.nguoiDungId == user_id)
        .with_for_update()
        .first()
    )
    if not don:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    if don.phuongThucThanhToan == "chuyenKhoan" and don.trangThaiThanhToan == "daThanhToan":
        raise HTTPException(status_code=400, detail="Đơn hàng đã thanh toán qua VNPAY, vui lòng liên hệ cửa hàng để được hỗ trợ hoàn tiền")
    if don.phuongThucThanhToan == "sepay" and don.trangThaiThanhToan == "daThanhToan":
        raise HTTPException(status_code=400, detail="Đơn hàng đã thanh toán qua SePay, vui lòng liên hệ cửa hàng để được hỗ trợ hoàn tiền")
    if don.trangThai != "choXacNhan":
        raise HTTPException(
            status_code=400,
            detail="Không thể hủy đơn hàng đã được xác nhận hoặc đang vận chuyển",
        )
    if don.phuongThucThanhToan == "sepay" and tong_da_nhan(db, don.id) > 0:
        raise HTTPException(status_code=400, detail="Đơn hàng đã nhận được tiền chuyển khoản, vui lòng liên hệ cửa hàng để được hỗ trợ")

    try:
        hoan_ton_kho(don, db)
        don.trangThai = "daHuy"
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"thongBao": "Đã hủy đơn hàng thành công"}


def tao_lai_thanh_toan_vnpay(don_id: int, user: NguoiDung, db: Session, ip_addr: str):
    don = db.query(DonHang).filter(DonHang.id == don_id, DonHang.nguoiDungId == user.id).with_for_update().first()
    if not don:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    if don.phuongThucThanhToan != "chuyenKhoan" or don.trangThai != "choXacNhan" or don.trangThaiThanhToan != "chuaThanhToan":
        raise HTTPException(status_code=400, detail="Đơn hàng không đủ điều kiện thanh toán lại qua VNPAY")
    return {"paymentUrl": tao_url_thanh_toan_vnpay(don.maDonHang, float(don.tongTien), ip_addr),
            "maDonHang": don.maDonHang}


def _don_hang_result(don: DonHang):
    return {"id": don.id, "maDonHang": don.maDonHang, "tongTien": float(don.tongTien),
            "trangThai": don.trangThai, "trangThaiThanhToan": don.trangThaiThanhToan,
            "maGiaoDichVnpay": don.maGiaoDichVnpay, "nganHangVnpay": don.nganHangVnpay,
            "thoiGianThanhToan": don.thoiGianThanhToan}


def xac_thuc_ket_qua_vnpay(params: dict, db: Session):
    if not kiem_tra_chu_ky_vnpay(params):
        raise HTTPException(status_code=400, detail="Chữ ký phản hồi VNPAY không hợp lệ")
    if params.get("vnp_TmnCode") != VNP_TMN_CODE:
        raise HTTPException(status_code=400, detail="Mã merchant VNPAY không khớp")
    ma_don = params.get("vnp_TxnRef")
    if not ma_don:
        raise HTTPException(status_code=400, detail="Thiếu mã đơn hàng trong phản hồi VNPAY")
    don = db.query(DonHang).filter(DonHang.maDonHang == ma_don).with_for_update().first()
    if not don:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    if don.phuongThucThanhToan != "chuyenKhoan":
        raise HTTPException(status_code=400, detail="Đơn hàng này không thanh toán qua VNPAY")
    try:
        amount = int(params.get("vnp_Amount", ""))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Số tiền phản hồi VNPAY không hợp lệ")
    if amount != int(round(float(don.tongTien) * 100)):
        raise HTTPException(status_code=400, detail="Số tiền phản hồi VNPAY không khớp đơn hàng")

    response_code = params.get("vnp_ResponseCode")
    if response_code == "00":
        if don.trangThai == "daHuy":
            raise HTTPException(status_code=409, detail="Đơn hàng đã hủy, không thể xác nhận thanh toán")
        if don.trangThaiThanhToan != "daThanhToan":
            don.trangThaiThanhToan = "daThanhToan"
            don.maGiaoDichVnpay = params.get("vnp_TransactionNo")
            don.nganHangVnpay = params.get("vnp_BankCode")
            don.thoiGianThanhToan = func.now()
            db.commit()
            db.refresh(don)
        return {"thanhCong": True, "thongBao": "Thanh toán VNPAY thành công", "donHang": _don_hang_result(don)}

    if don.trangThaiThanhToan == "daThanhToan":
        raise HTTPException(status_code=409, detail="Đơn hàng đã thanh toán thành công, không thể xử lý phản hồi thất bại")
    if don.trangThai != "daHuy":
        for detail in don.chiTiet:
            flower = db.query(SanPhamHoa).filter(SanPhamHoa.id == detail.sanPhamHoaId).with_for_update().first()
            if flower:
                flower.soLuongTon += detail.soLuong
        don.trangThai = "daHuy"
        db.commit()
        db.refresh(don)
    return {"thanhCong": False, "thongBao": "Giao dịch VNPAY đã bị hủy hoặc thất bại. Tồn kho đã được hoàn lại.",
            "donHang": _don_hang_result(don)}


def tao_phan_hoi_vnpay_test(ma_don_hang: str, user: NguoiDung, db: Session,
                            response_code: str, transaction_no: str):
    if VNP_TMN_CODE != "SANDBOX_DEMO":
        raise HTTPException(status_code=404, detail="Cổng mô phỏng chỉ khả dụng với merchant SANDBOX_DEMO")
    don = db.query(DonHang).filter(DonHang.maDonHang == ma_don_hang, DonHang.nguoiDungId == user.id).first()
    if not don:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    if don.phuongThucThanhToan != "chuyenKhoan" or don.trangThai != "choXacNhan" or don.trangThaiThanhToan != "chuaThanhToan":
        raise HTTPException(status_code=400, detail="Đơn hàng không đủ điều kiện thanh toán thử")
    if response_code not in {"00", "24"}:
        raise HTTPException(status_code=422, detail="Mã kết quả thử không hợp lệ")
    return {"redirectUrl": tao_url_ket_qua_test(don.maDonHang, float(don.tongTien), response_code,
                                                  transaction_no, "NCB")}


def lay_tat_ca_don_hang(db: Session):
    return db.query(DonHang).order_by(DonHang.id.desc()).all()


def cap_nhat_trang_thai_don(don_id: int, data: CapNhatTrangThaiDonRequest, admin: NguoiDung, db: Session):
    # Khóa đơn: tác vụ hủy đơn SePay quá hạn có thể chạy cùng lúc và hoàn kho hai lần.
    don = db.query(DonHang).filter(DonHang.id == don_id).with_for_update().first()
    if not don:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")

    if don.trangThai == "daHuy" and data.trangThai != "daHuy":
        raise HTTPException(status_code=400, detail="Đơn hàng đã hủy không thể khôi phục trạng thái")

    # Nếu Admin hủy đơn từ trạng thái chưa hủy -> hoàn lại số lượng tồn kho
    if data.trangThai == "daHuy" and don.trangThai != "daHuy":
        for ct in don.chiTiet:
            hoa = db.query(SanPhamHoa).filter(SanPhamHoa.id == ct.sanPhamHoaId).with_for_update().first()
            if hoa:
                hoa.soLuongTon += ct.soLuong

    don.trangThai = data.trangThai
    da_nhan = cap_nhat_thanh_toan(don, db) if don.phuongThucThanhToan == "sepay" else 0
    if data.trangThaiThanhToan:
        # Trang admin có thể gửi trạng thái cũ: không ghi đè đơn SePay đã nhận đủ tiền, hoặc đã hủy mà còn giữ tiền.
        if not (da_nhan > 0 and (don.trangThai == "daHuy" or da_nhan >= don.tongTien)):
            don.trangThaiThanhToan = data.trangThaiThanhToan
    elif data.trangThai == "hoanThanh" and don.phuongThucThanhToan == "tienMat":
        don.trangThaiThanhToan = "daThanhToan"
    don.nguoiDuyetId = admin.id

    db.commit()
    db.refresh(don)
    return {
        "thongBao": "Cập nhật trạng thái đơn hàng thành công",
        "donHang": {
            "id": don.id,
            "maDonHang": don.maDonHang,
            "trangThai": don.trangThai,
            "trangThaiThanhToan": don.trangThaiThanhToan,
            "tongTien": float(don.tongTien),
        },
    }

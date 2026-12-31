"""Thanh toán SePay: kéo giao dịch về (không cần webhook), khớp đơn, hủy đơn quá hạn."""
import logging
import math
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from controllers.sepay_helper import (
    HET_HAN_SAU_PHUT, SepayQuaGioiHan, cau_hinh, co_ma_gan_dung, da_cau_hinh, lay_giao_dich, tao_url_qr, tim_ma_don,
)
from models.database import SessionLocal
from models.entities import DonHang, GiaoDichSepay, NguoiDung, SanPhamHoa

log = logging.getLogger(__name__)

_DON_CHO_THANH_TOAN = (
    DonHang.phuongThucThanhToan == "sepay",
    DonHang.trangThai == "choXacNhan",
    DonHang.trangThaiThanhToan == "chuaThanhToan",
)

_khoa_dong_bo = threading.Lock()
_lan_lay_cuoi = 0.0
_bi_chan_den = 0.0


def hoan_ton_kho(don: DonHang, db: Session):
    # Khóa hoa theo thứ tự id (giống lúc đặt hàng) để hai bên không khóa chéo nhau.
    for chi_tiet in sorted(don.chiTiet, key=lambda ct: ct.sanPhamHoaId):
        hoa = db.query(SanPhamHoa).filter(SanPhamHoa.id == chi_tiet.sanPhamHoaId).with_for_update().first()
        if hoa:
            hoa.soLuongTon += chi_tiet.soLuong


def tong_da_nhan(db: Session, don_id: int) -> int:
    # Đọc có khóa: MySQL REPEATABLE READ có thể trả số cũ nếu đọc thường. Gọi sau khi đã khóa đơn.
    return int(
        db.query(func.coalesce(func.sum(GiaoDichSepay.soTien), 0))
        .filter(GiaoDichSepay.donHangId == don_id)
        .with_for_update()
        .scalar()
    )


def cap_nhat_thanh_toan(don: DonHang, db: Session) -> int:
    """Quy tắc đã thanh toán chung cho đồng bộ, đối soát và admin cập nhật đơn. Gọi sau khi đã khóa đơn."""
    da_nhan = tong_da_nhan(db, don.id)
    if da_nhan > 0:
        if don.trangThai == "daHuy":
            log.warning("Đơn %s đã hủy nhưng vẫn nhận được tiền, cần hoàn tiền cho khách", don.maDonHang)
        # Đơn đã hủy mà có tiền, dù thiếu, cũng đánh dấu để quản trị viên thấy và hoàn tiền.
        if don.trangThaiThanhToan != "daThanhToan" and (don.trangThai == "daHuy" or da_nhan >= don.tongTien):
            don.trangThaiThanhToan = "daThanhToan"
            don.thoiGianThanhToan = func.now()
    return da_nhan


def _gio_db(db: Session) -> datetime:
    # ngayTao do database sinh ra nên phải so với đồng hồ của database.
    return db.query(func.current_timestamp()).scalar()


def _lay_tu_ngay() -> str:
    # Lấy lại theo khoảng ngày thay vì theo id lớn nhất: giao dịch hiện muộn có id nhỏ hơn sẽ không bị sót.
    with SessionLocal() as db:
        khoang = timedelta(days=3)
        # Bỏ qua đơn trả thiếu: đơn này không tự hủy, để lâu sẽ kéo khoảng ngày dài mãi.
        cu_nhat = db.query(func.min(DonHang.ngayTao)).filter(
            *_DON_CHO_THANH_TOAN, ~DonHang.giaoDichSepay.any()
        ).scalar()
        if cu_nhat:
            khoang = max(khoang, _gio_db(db) - cu_nhat + timedelta(hours=1))
    # Giờ Việt Nam cố định UTC+7 (Windows có thể thiếu tzdata cho ZoneInfo).
    tu = datetime.now(timezone(timedelta(hours=7))) - khoang
    return tu.strftime("%Y-%m-%d %H:%M:%S")


def xu_ly_giao_dich(gd: dict):
    ma_don = tim_ma_don(gd["noiDung"]) or tim_ma_don(gd["code"])
    # Giao dịch không liên quan là chuyện riêng của chủ tài khoản: không lưu.
    if not (ma_don or co_ma_gan_dung(gd["noiDung"]) or co_ma_gan_dung(gd["code"])):
        return
    if not gd["soTien"] or gd["soTien"] <= 0:
        return
    with SessionLocal() as db:
        if db.get(GiaoDichSepay, gd["id"]):
            return
        don = db.query(DonHang).filter(DonHang.maDonHang == ma_don).with_for_update().first() if ma_don else None
        if don and don.phuongThucThanhToan != "sepay":
            don = None
        db.add(GiaoDichSepay(
            id=gd["id"], donHangId=don.id if don else None, soTien=gd["soTien"],
            noiDung=gd["noiDung"][:255], maThamChieu=gd["maThamChieu"],
        ))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            if db.get(GiaoDichSepay, gd["id"]):
                return
            raise
        if not don:
            log.warning("Giao dịch SePay %s có mã đơn nhưng không khớp đơn SePay nào, cần đối soát", gd["id"])
        else:
            cap_nhat_thanh_toan(don, db)
        db.commit()


def dong_bo(bat_buoc: bool = False) -> bool:
    """Kéo giao dịch mới. Chỉ trả True khi thực sự đã hỏi SePay và xử lý xong.

    bat_buoc: chờ lượt đang chạy rồi hỏi lại (lượt đó có thể đã hỏi trước khi tiền tới).
    """
    global _lan_lay_cuoi, _bi_chan_den
    # Chờ có giới hạn: SePay treo thì các yêu cầu hủy không chiếm hết luồng của server.
    if not da_cau_hinh() or not _khoa_dong_bo.acquire(timeout=10 if bat_buoc else 0):
        return False
    try:
        bay_gio = time.monotonic()
        if bay_gio < _bi_chan_den or (not bat_buoc and bay_gio - _lan_lay_cuoi < 5):
            return False
        if bat_buoc:
            time.sleep(max(0.0, _lan_lay_cuoi + 1 - bay_gio))
        ngay_tu = _lay_tu_ngay()
        _lan_lay_cuoi = time.monotonic()
        for gd in lay_giao_dich(ngay_tu):
            xu_ly_giao_dich(gd)
        return True
    except SepayQuaGioiHan as loi:
        _bi_chan_den = time.monotonic() + loi.cho_giay
        log.warning("%s", loi)
        return False
    except Exception as loi:
        log.warning("Đồng bộ SePay thất bại: %s", loi)
        return False
    finally:
        _khoa_dong_bo.release()


def huy_don_qua_han():
    with SessionLocal() as db:
        han = _gio_db(db) - timedelta(minutes=HET_HAN_SAU_PHUT)
        don_ids = [row.id for row in db.query(DonHang.id).filter(*_DON_CHO_THANH_TOAN, DonHang.ngayTao < han)]
    for don_id in don_ids:
        with SessionLocal() as db:
            don = db.query(DonHang).filter(DonHang.id == don_id, *_DON_CHO_THANH_TOAN).with_for_update().first()
            # Đơn đã nhận một phần tiền để quản trị viên xử lý.
            if don and tong_da_nhan(db, don.id) == 0:
                hoan_ton_kho(don, db)
                don.trangThai = "daHuy"
                db.commit()


def dong_bo_va_huy_don_qua_han():
    # Không đồng bộ được thì không hủy, tránh hủy nhầm đơn vừa trả tiền.
    if dong_bo(bat_buoc=True):
        huy_don_qua_han()


def chay_nen(dung: threading.Event):
    while not dung.wait(15):
        try:
            dong_bo_va_huy_don_qua_han()
        except Exception:
            log.exception("Lỗi tác vụ nền SePay")


def giao_dich_chua_khop(db: Session):
    rows = (
        db.query(GiaoDichSepay).filter(GiaoDichSepay.donHangId.is_(None))
        .order_by(GiaoDichSepay.ngayNhan.desc()).all()
    )
    return [{
        "id": gd.id, "soTien": gd.soTien, "noiDung": gd.noiDung,
        "maThamChieu": gd.maThamChieu, "ngayNhan": gd.ngayNhan,
    } for gd in rows]


def gan_giao_dich(giao_dich_id: str, ma_don: str, db: Session):
    # Khóa đơn trước rồi mới khóa giao dịch (cùng thứ tự với lúc đồng bộ) để không khóa chéo nhau.
    don = db.query(DonHang).filter(DonHang.maDonHang == ma_don).with_for_update().first()
    if not don:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
    giao_dich = db.query(GiaoDichSepay).filter(GiaoDichSepay.id == giao_dich_id).with_for_update().first()
    if not giao_dich:
        raise HTTPException(status_code=404, detail="Không tìm thấy giao dịch")
    if don.phuongThucThanhToan != "sepay":
        raise HTTPException(status_code=400, detail="Đơn hàng này không thanh toán qua SePay")
    if giao_dich.donHangId is not None:
        raise HTTPException(status_code=409, detail="Giao dịch này đã được gán cho một đơn hàng")
    # Gán không hoàn tác được: chặn nhầm sang đơn đã đủ tiền.
    if tong_da_nhan(db, don.id) >= don.tongTien:
        raise HTTPException(status_code=409, detail=f"Đơn {don.maDonHang} đã nhận đủ tiền, hãy kiểm tra lại mã đơn")

    giao_dich.donHangId = don.id
    db.flush()  # autoflush đang tắt: ghi trước để tổng tiền tính cả giao dịch này
    da_nhan = cap_nhat_thanh_toan(don, db)
    if don.trangThai == "daHuy":
        thong_bao = f"Đã gán giao dịch. Đơn {don.maDonHang} đã hủy, cần hoàn tiền cho khách"
    elif da_nhan < don.tongTien:
        con_thieu = f"{math.ceil(don.tongTien - da_nhan):,}".replace(",", ".")
        thong_bao = f"Đã gán giao dịch. Đơn {don.maDonHang} còn thiếu {con_thieu} ₫"
    else:
        thong_bao = f"Đã gán giao dịch. Đơn {don.maDonHang} đã nhận đủ tiền"
    ket_qua = {
        "thongBao": thong_bao, "maDonHang": don.maDonHang, "daNhan": da_nhan, "tongTien": float(don.tongTien),
        "trangThai": don.trangThai, "trangThaiThanhToan": don.trangThaiThanhToan,
    }
    db.commit()
    return ket_qua


def trang_thai_thanh_toan_sepay(don_id: int, user: NguoiDung, db: Session):
    user_id = user.id

    def lay_don():
        don = db.query(DonHang).filter(
            DonHang.id == don_id, DonHang.nguoiDungId == user_id, DonHang.phuongThucThanhToan == "sepay"
        ).first()
        if not don:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
        return don

    lay_don()
    # Kết thúc transaction trước khi gọi SePay: trả kết nối và để lần đọc sau thấy dữ liệu mới.
    db.commit()
    dong_bo()
    don = lay_don()
    da_nhan = sum(gd.soTien for gd in don.giaoDichSepay)
    chuyen_khoan = None
    if don.trangThaiThanhToan == "chuaThanhToan" and don.trangThai == "choXacNhan" and da_cau_hinh():
        c = cau_hinh()
        so_tien = max(0, math.ceil(don.tongTien - da_nhan))
        chuyen_khoan = {
            "nganHang": c["nganHang"], "soTaiKhoan": c["soTaiKhoan"], "chuTaiKhoan": c["chuTaiKhoan"],
            "noiDung": don.maDonHang, "soTien": so_tien, "qrUrl": tao_url_qr(don.maDonHang, so_tien),
            "hetHanSauPhut": HET_HAN_SAU_PHUT,
        }
    return {
        "id": don.id, "maDonHang": don.maDonHang, "tongTien": float(don.tongTien), "daNhan": da_nhan,
        "trangThai": don.trangThai, "trangThaiThanhToan": don.trangThaiThanhToan, "chuyenKhoan": chuyen_khoan,
    }

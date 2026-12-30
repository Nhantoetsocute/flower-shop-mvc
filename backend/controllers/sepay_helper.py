"""Cấu hình SePay và gọi API SePay (không đụng database)."""
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HET_HAN_SAU_PHUT = 30


class SepayQuaGioiHan(Exception):
    def __init__(self, cho_giay: int):
        super().__init__(f"SePay giới hạn tần suất, thử lại sau {cho_giay} giây")
        self.cho_giay = cho_giay


def cau_hinh() -> dict:
    return {
        "nganHang": os.getenv("SEPAY_BANK", "").strip(),
        "soTaiKhoan": os.getenv("SEPAY_ACCOUNT_NUMBER", "").strip(),
        "chuTaiKhoan": os.getenv("SEPAY_ACCOUNT_NAME", "").strip(),
        "token": os.getenv("SEPAY_API_TOKEN", "").strip(),
        "apiUrl": (os.getenv("SEPAY_API_URL", "").strip() or "https://userapi.sepay.vn/v2").rstrip("/"),
    }


def da_cau_hinh() -> bool:
    c = cau_hinh()
    return bool(
        re.fullmatch(r"[A-Za-z0-9]{2,20}", c["nganHang"])
        and re.fullmatch(r"[0-9]{4,30}", c["soTaiKhoan"])
        and re.fullmatch(r"[!-~]{16,256}", c["token"])
        and re.fullmatch(r"[A-Za-z0-9 .,/&-]{0,80}", c["chuTaiKhoan"])
        and c["apiUrl"].startswith("https://")
    )


def _chuan_hoa(noi_dung) -> str:
    # Ngân hàng/khách hay chèn khoảng trắng, dấu câu hoặc đổi hoa thường trong nội dung.
    return re.sub(r"[^A-Z0-9]", "", str(noi_dung or "").upper())


def tim_ma_don(noi_dung):
    khop = re.search(r"DH20[0-9]{10}", _chuan_hoa(noi_dung))
    return khop.group() if khop else None


def co_ma_gan_dung(noi_dung) -> bool:
    """Mã đơn ghi thiếu/sai: đủ để lưu lại cho quản trị viên đối soát.

    Cần 6 số để không lưu nhầm tiền riêng như "hoc phi DH 2025".
    """
    return bool(re.search(r"DH20[0-9]{4}", _chuan_hoa(noi_dung)))


def tao_url_qr(noi_dung: str, so_tien: int) -> str:
    c = cau_hinh()
    return "https://vietqr.app/img?" + urlencode({
        "acc": c["soTaiKhoan"], "bank": c["nganHang"], "amount": so_tien,
        "des": noi_dung, "template": "compact",
    })


def _so_tien(gia_tri):
    """None nếu không phải số nguyên đồng."""
    try:
        so = Decimal(str(gia_tri))
    except InvalidOperation:
        return None
    if not so.is_finite() or so != so.to_integral_value():
        return None
    return int(so)


def _goi_api(params: dict) -> dict:
    c = cau_hinh()
    request = Request(
        f"{c['apiUrl']}/transactions?{urlencode(params)}",
        headers={"Accept": "application/json", "User-Agent": "flower-shop-mvc"},
    )
    # unredirected: không để token đi theo nếu API chuyển hướng sang host khác.
    request.add_unredirected_header("Authorization", f"Bearer {c['token']}")
    try:
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    except HTTPError as loi:
        if loi.code != 429:
            raise
        cho = str(loi.headers.get("Retry-After") or "")
        raise SepayQuaGioiHan(min(60, max(1, int(cho) if cho.isdigit() else 5))) from None


def lay_giao_dich(ngay_tu: str) -> list:
    """Tiền vào tài khoản nhận tiền từ ngay_tu (giờ Việt Nam), cũ trước (SePay API v2)."""
    tai_khoan = cau_hinh()["soTaiKhoan"]
    ket_qua, trang = [], 1
    while True:
        body = _goi_api({
            "transfer_type": "in", "transaction_date_from": ngay_tu, "transaction_date_sort": "asc",
            "per_page": 100, "page": trang,
        })
        try:
            rows, con_trang = body["data"], body["meta"]["pagination"]["has_more"]
            for row in rows:
                # Tài khoản cấu hình có thể là số chính hoặc tài khoản ảo (VA).
                if tai_khoan in (row["account_number"], row.get("va")):
                    ket_qua.append({
                        "id": row["id"],
                        "soTien": _so_tien(row["amount_in"]),
                        "noiDung": row["transaction_content"] or "",
                        "code": row.get("code"),
                        "maThamChieu": str(row.get("reference_number") or "")[:64] or None,
                    })
        except (KeyError, TypeError) as loi:
            raise ValueError("Phản hồi SePay không đúng định dạng") from loi
        if not con_trang:
            return ket_qua
        if not rows or trang >= 100:
            raise ValueError("Phân trang SePay bất thường")
        trang += 1
        time.sleep(0.4)  # SePay giới hạn 3 yêu cầu mỗi giây

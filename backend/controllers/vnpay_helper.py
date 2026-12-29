import hashlib
import hmac
import os
from datetime import datetime
from decimal import Decimal
from urllib.parse import quote_plus, urlencode
from zoneinfo import ZoneInfo

VNP_TMN_CODE = os.getenv("VNP_TMN_CODE", "SANDBOX_DEMO")
VNP_HASH_SECRET = os.getenv("VNP_HASH_SECRET", "FLOWERAI_VNPAY_SECRET_KEY_2026")
VNP_URL = os.getenv("VNP_URL", "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html")
VNP_RETURN_URL = os.getenv("VNP_RETURN_URL", "http://localhost:5173/payment/vnpay-return")


def _query_string(params: dict) -> str:
    return urlencode(sorted(params.items()), quote_via=quote_plus)


def _sign(params: dict) -> str:
    digest = hmac.new(VNP_HASH_SECRET.encode("utf-8"), _query_string(params).encode("utf-8"), hashlib.sha512)
    return digest.hexdigest()


def tao_url_thanh_toan_vnpay(ma_don_hang: str, tong_tien: float, ip_addr: str) -> str:
    amount = int(Decimal(str(tong_tien)) * 100)
    params = {
        "vnp_Version": "2.1.0",
        "vnp_Command": "pay",
        "vnp_TmnCode": VNP_TMN_CODE,
        "vnp_Amount": amount,
        "vnp_CurrCode": "VND",
        "vnp_TxnRef": ma_don_hang,
        "vnp_OrderInfo": f"Thanh toan don hang {ma_don_hang}",
        "vnp_OrderType": "other",
        "vnp_Locale": "vn",
        "vnp_ReturnUrl": VNP_RETURN_URL,
        "vnp_IpAddr": ip_addr,
        "vnp_CreateDate": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y%m%d%H%M%S"),
    }
    secure_hash = _sign(params)
    if VNP_TMN_CODE == "SANDBOX_DEMO":
        return "/payment/vnpay-gateway?" + urlencode({
            "maDonHang": ma_don_hang,
            "soTien": int(Decimal(str(tong_tien))),
            "vnp_SecureHash": secure_hash,
        }, quote_via=quote_plus)
    params["vnp_SecureHash"] = secure_hash
    return f"{VNP_URL}?{_query_string(params)}"


def kiem_tra_chu_ky_vnpay(query_params: dict) -> bool:
    received = str(query_params.get("vnp_SecureHash", ""))
    if not received:
        return False
    signed_params = {
        key: value for key, value in query_params.items()
        if key not in {"vnp_SecureHash", "vnp_SecureHashType"}
    }
    return hmac.compare_digest(_sign(signed_params).lower(), received.lower())


def tao_url_ket_qua_test(ma_don_hang: str, so_tien: float, response_code: str,
                         transaction_no: str, bank_code: str = "NCB") -> str:
    params = {
        "vnp_Amount": int(Decimal(str(so_tien)) * 100),
        "vnp_BankCode": bank_code,
        "vnp_CurrCode": "VND",
        "vnp_OrderInfo": f"Thanh toan don hang {ma_don_hang}",
        "vnp_PayDate": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y%m%d%H%M%S"),
        "vnp_ResponseCode": response_code,
        "vnp_TmnCode": VNP_TMN_CODE,
        "vnp_TransactionNo": transaction_no,
        "vnp_TransactionStatus": "00" if response_code == "00" else response_code,
        "vnp_TxnRef": ma_don_hang,
        "vnp_Version": "2.1.0",
    }
    params["vnp_SecureHash"] = _sign(params)
    return VNP_RETURN_URL + "?" + _query_string(params)

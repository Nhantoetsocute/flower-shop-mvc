"""Biến môi trường bắt buộc, nạp từ backend/.env (mẫu: backend/.env.example)."""
import os

from dotenv import load_dotenv

load_dotenv()


def bat_buoc(ten: str, dai_toi_thieu: int = 1) -> str:
    gia_tri = os.getenv(ten, "").strip()
    if len(gia_tri) < dai_toi_thieu:
        loi = f"cần ít nhất {dai_toi_thieu} ký tự" if gia_tri else "chưa được đặt"
        raise RuntimeError(f"Biến môi trường {ten} {loi}, xem backend/.env.example")
    return gia_tri

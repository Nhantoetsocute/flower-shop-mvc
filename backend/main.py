import logging
import os
import threading
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from models.database import SessionLocal, engine
from models.entities import NguoiDung
from controllers.auth_controller import bam_mat_khau
from controllers.sepay_controller import chay_nen
from controllers.sepay_helper import da_cau_hinh

load_dotenv()

from views import auth_router, flower_router, order_router
from models.database import Base
from models import entities  # noqa: F401 - register metadata tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs("uploads", exist_ok=True)
    # Bổ sung cột avatar cho các database đã được tạo trước khi có tính năng này.
    with engine.begin() as connection:
        columns = {column["name"] for column in inspect(connection).get_columns("nguoiDung")}
        if "anhDaiDien" not in columns:
            connection.execute(text("ALTER TABLE `nguoiDung` ADD COLUMN `anhDaiDien` VARCHAR(255) NULL"))
        order_columns = {column["name"]: column["type"] for column in inspect(connection).get_columns("donHang")}
        for column, definition in (
            ("maGiaoDichVnpay", "VARCHAR(50) NULL"),
            ("nganHangVnpay", "VARCHAR(30) NULL"),
            ("thoiGianThanhToan", "TIMESTAMP NULL"),
        ):
            if column not in order_columns:
                connection.execute(text(f"ALTER TABLE `donHang` ADD COLUMN `{column}` {definition}"))
        if "sepay" not in getattr(order_columns["phuongThucThanhToan"], "enums", ["sepay"]):
            connection.execute(text(
                "ALTER TABLE `donHang` MODIFY COLUMN `phuongThucThanhToan` "
                "ENUM('tienMat','chuyenKhoan','sepay') NOT NULL DEFAULT 'tienMat'"
            ))
    Base.metadata.create_all(bind=engine)
    # Tự động chuẩn hóa mật khẩu mẫu thành '123456' nếu đang dùng chuỗi giả lập từ file SQL
    db = SessionLocal()
    try:
        for email in ["admin@flowershop.vn", "user@gmail.com"]:
            user = db.query(NguoiDung).filter(NguoiDung.email == email).first()
            if user and "hashed_" in user.matKhau:
                user.matKhau = bam_mat_khau("123456")
        db.commit()
    finally:
        db.close()
    dung_sepay = threading.Event()
    if da_cau_hinh():
        threading.Thread(target=chay_nen, args=(dung_sepay,), daemon=True).start()
    elif os.getenv("SEPAY_API_TOKEN"):
        logging.getLogger(__name__).warning("Cấu hình SEPAY_* chưa hợp lệ, thanh toán SePay đang tắt")
    yield
    dung_sepay.set()


app = FastAPI(
    title="API Cửa Hàng Bán Hoa Tích Hợp AI (SVM)",
    version="1.0.0",
    lifespan=lifespan
)

# Cấu hình CORS cho Frontend ReactJS (Vite & CRA)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Phục vụ ảnh tĩnh tại đường dẫn /uploads/...
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Đăng ký các Router
app.include_router(auth_router.router)
app.include_router(flower_router.router)
app.include_router(order_router.router)


@app.get("/")
def root():
    return {"thongBao": "Backend MVC Bán Hoa & Nhận Diện SVM đang hoạt động!"}

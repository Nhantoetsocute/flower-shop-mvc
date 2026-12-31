import io
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

# Đặt trước khi import: config.py bắt buộc có, và kiểm thử không bao giờ được nối database thật trong .env.
os.environ.update(DATABASE_URL="sqlite://", JWT_SECRET="j" * 32, VNP_HASH_SECRET="v" * 32)
patch("dotenv.load_dotenv").start()

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from controllers import sepay_controller, sepay_helper
from controllers.auth_controller import tao_jwt_token
from controllers.order_controller import cap_nhat_trang_thai_don, huy_don_hang_cua_user, tao_don_hang
from models.database import Base, get_db
from models.entities import ChiTietDonHang, DonHang, GiaoDichSepay, NguoiDung, SanPhamHoa
from models.schemas import CapNhatTrangThaiDonRequest, GanGiaoDichRequest, TaoDonHangRequest
from views import order_router

CAU_HINH = {
    "SEPAY_BANK": "MBBank", "SEPAY_ACCOUNT_NUMBER": "0123456789", "SEPAY_ACCOUNT_NAME": "",
    "SEPAY_API_TOKEN": "token-gia-cho-kiem-thu-0001", "SEPAY_API_URL": "",
}
MA_DON = "DH202601011234"


def gd(ma, so_tien, noi_dung=MA_DON):
    return {"id": str(ma), "soTien": so_tien, "noiDung": noi_dung, "code": None, "maThamChieu": None}


class SepayTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.addCleanup(engine.dispose)
        self.Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        self.giao_dich = []  # danh sách giao dịch giả, hoặc Exception để giả lập SePay lỗi

        def lay_gia(ngay_tu):
            self.ngay_tu = ngay_tu
            if isinstance(self.giao_dich, Exception):
                raise self.giao_dich
            return self.giao_dich

        for ban_va in (
            patch.dict(os.environ, CAU_HINH),
            patch.object(sepay_controller, "SessionLocal", self.Session),
            patch.object(sepay_controller, "lay_giao_dich", lay_gia),
            patch.object(sepay_controller.time, "sleep"),
            patch.object(sepay_controller, "_lan_lay_cuoi", 0.0),
            patch.object(sepay_controller, "_bi_chan_den", 0.0),
        ):
            ban_va.start()
            self.addCleanup(ban_va.stop)

        self.db = self.Session()
        self.addCleanup(self.db.close)
        self.chu = NguoiDung(hoTen="Khach", email="a@example.com", matKhau="x")
        self.khac = NguoiDung(hoTen="Khac", email="b@example.com", matKhau="x")
        self.hoa = SanPhamHoa(tenSanPham="Bo hong", nhanAi="hoaHong", tenLoaiHoa="Hoa Hong",
                              giaBan=50000, soLuongTon=8)
        self.db.add_all([self.chu, self.khac, self.hoa])
        self.db.commit()

    def tao_don(self, ma=MA_DON, tuoi_phut=0, **khac):
        don = DonHang(
            maDonHang=ma, nguoiDungId=self.chu.id, tenNguoiNhan="A", sdtNguoiNhan="1", diaChiGiao="B",
            tongTien=100000, phuongThucThanhToan="sepay",
            ngayTao=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=tuoi_phut),
            chiTiet=[ChiTietDonHang(sanPhamHoaId=self.hoa.id, soLuong=2, donGia=50000)], **khac,
        )
        self.db.add(don)
        self.db.commit()
        return don

    def dong_bo(self, *giao_dich):
        self.giao_dich = list(giao_dich)
        self.db.commit()
        return sepay_controller.dong_bo(bat_buoc=True)

    def da_luu(self):
        with self.Session() as db:
            return {int(g.id): g.donHangId for g in db.query(GiaoDichSepay)}

    def kiem_tra(self, don, trang_thai, thanh_toan, ton_kho):
        self.db.expire_all()
        self.assertEqual((don.trangThai, don.trangThaiThanhToan, self.hoa.soLuongTon),
                         (trang_thai, thanh_toan, ton_kho))

    def gan(self, ma_gd, ma_don=MA_DON):
        self.db.commit()
        return sepay_controller.gan_giao_dich(str(ma_gd), ma_don, self.db)

    def loi_gan(self, ma_gd, ma_don=MA_DON):
        with self.assertRaises(HTTPException) as loi:
            self.gan(ma_gd, ma_don)
        self.db.rollback()
        return loi.exception.status_code

    def test_admin_huy_don_tra_thieu_thi_can_hoan_tien(self):
        don = self.tao_don()
        self.dong_bo(gd(1, 40000))
        self.db.expire_all()
        data = CapNhatTrangThaiDonRequest(trangThai="daHuy", trangThaiThanhToan="chuaThanhToan")
        with self.assertLogs(sepay_controller.log, "WARNING"):
            cap_nhat_trang_thai_don(don.id, data, self.chu, self.db)
        self.kiem_tra(don, "daHuy", "daThanhToan", 10)
        self.assertIsNotNone(don.thoiGianThanhToan)
        cap_nhat_trang_thai_don(don.id, data, self.chu, self.db)  # gửi lại trạng thái cũ
        self.kiem_tra(don, "daHuy", "daThanhToan", 10)

    def test_admin_huy_don_chua_nhan_tien_van_chua_thanh_toan(self):
        don = self.tao_don()
        data = CapNhatTrangThaiDonRequest(trangThai="daHuy", trangThaiThanhToan="chuaThanhToan")
        cap_nhat_trang_thai_don(don.id, data, self.chu, self.db)
        self.kiem_tra(don, "daHuy", "chuaThanhToan", 10)

    def test_ma_gan_dung_luu_null_con_khong_co_ma_thi_khong_luu(self):
        self.tao_don()
        self.assertTrue(self.dong_bo(
            gd(1, 100000, "ck dh 2026-0101 123"), gd(2, 100000, "hoc phi DH 2025"), gd(3, 100000, "tien nha"),
            {**gd(4, 100000, "x"), "code": "DH20260101"}, gd(5, 0, "DH20260101"),
        ))
        self.assertEqual(self.da_luu(), {1: None, 4: None})

    def test_gan_du_tien(self):
        don = self.tao_don()
        self.dong_bo(gd(1, 100000, "DH20260101"))
        self.assertEqual([g["id"] for g in sepay_controller.giao_dich_chua_khop(self.db)], ["1"])
        ket_qua = self.gan(1)
        self.assertEqual((ket_qua["daNhan"], ket_qua["trangThaiThanhToan"]), (100000, "daThanhToan"))
        self.kiem_tra(don, "choXacNhan", "daThanhToan", 8)
        self.assertEqual((self.da_luu(), sepay_controller.giao_dich_chua_khop(self.db)), ({1: don.id}, []))

    def test_gan_thieu_tien_roi_gan_them_cho_du(self):
        don = self.tao_don()
        self.dong_bo(gd(1, 40000, "DH20260101"), gd(2, 60000, "DH20260101"))
        ket_qua = self.gan(1)
        self.assertIn("còn thiếu 60.000", ket_qua["thongBao"])
        self.kiem_tra(don, "choXacNhan", "chuaThanhToan", 8)
        self.gan(2)
        self.kiem_tra(don, "choXacNhan", "daThanhToan", 8)
        self.dong_bo(gd(3, 50000, "DH20260101"))
        self.assertEqual(self.loi_gan(3), 409)  # đơn đã đủ tiền
        self.assertIsNone(self.da_luu()[3])

    def test_gan_hai_lan_va_gan_sai(self):
        self.tao_don()
        cod = self.tao_don(ma="DH202601019999")
        cod.phuongThucThanhToan = "tienMat"
        self.dong_bo(gd(1, 40000, "DH20260101"), gd(2, 40000, "DH20260101"))
        self.gan(1)
        self.assertEqual(self.loi_gan(1), 409)
        self.assertEqual(self.loi_gan(2, cod.maDonHang), 400)
        self.assertEqual(self.loi_gan(2, "DH200000000000"), 404)
        self.assertEqual(self.loi_gan(99), 404)
        self.assertIsNone(self.da_luu()[2])

    def test_gan_vao_don_da_huy(self):
        don = self.tao_don(trangThai="daHuy")
        self.dong_bo(gd(1, 40000, "DH20260101"))
        with self.assertLogs(sepay_controller.log, "WARNING"):
            ket_qua = self.gan(1)
        self.assertIn("hoàn tiền", ket_qua["thongBao"])
        self.kiem_tra(don, "daHuy", "daThanhToan", 8)

    def test_api_doi_soat_chi_cho_quan_tri_vien(self):
        app = FastAPI()
        app.include_router(order_router.router)

        def db_gia():
            with self.Session() as db:
                yield db

        app.dependency_overrides[get_db] = db_gia
        client = TestClient(app)
        quan_tri = NguoiDung(hoTen="Admin", email="c@example.com", matKhau="x", vaiTro="quanTriVien")
        self.db.add(quan_tri)
        self.db.commit()
        self.tao_don()
        self.dong_bo(gd(1, 100000, "DH20260101"))
        khach, admin = ({"Authorization": f"Bearer {tao_jwt_token(u)}"} for u in (self.chu, quan_tri))
        self.db.commit()
        goc, than = "/api/don-hang/admin/sepay", {"maDonHang": f"  {MA_DON.lower()} "}

        self.assertEqual(GanGiaoDichRequest(**than).maDonHang, MA_DON)
        self.assertEqual(client.get(f"{goc}/chua-khop", headers=khach).status_code, 403)
        self.assertEqual(client.put(f"{goc}/1/gan", headers=khach, json=than).status_code, 403)
        self.assertEqual(self.da_luu(), {1: None})
        self.assertEqual(client.get(f"{goc}/chua-khop", headers=admin).json()[0]["soTien"], 100000)
        self.assertEqual(client.put(f"{goc}/1/gan", headers=admin, json=than).json()["maDonHang"], MA_DON)

    def test_tim_ma_don_co_nhieu_cua_ngan_hang(self):
        self.assertEqual(sepay_helper.tim_ma_don("MBVCB.123 dh 2026-0101.1234 FT99"), MA_DON)
        self.assertIsNone(sepay_helper.tim_ma_don("DH20260101123"))
        self.assertIsNone(sepay_helper.tim_ma_don(None))

    def test_tra_du(self):
        don = self.tao_don()
        self.assertTrue(self.dong_bo(gd(1, 100000, f"ck {MA_DON.lower()} xin cam on")))
        self.kiem_tra(don, "choXacNhan", "daThanhToan", 8)
        self.assertIsNotNone(don.thoiGianThanhToan)

    def test_tra_tung_phan_roi_du_va_trung_id(self):
        don = self.tao_don()
        self.dong_bo(gd(1, 40000))
        self.dong_bo(gd(1, 40000), gd(1, 40000))  # trùng id không được cộng thêm
        self.kiem_tra(don, "choXacNhan", "chuaThanhToan", 8)
        self.dong_bo(gd(1, 40000), gd(2, 60000))
        self.kiem_tra(don, "choXacNhan", "daThanhToan", 8)
        self.assertEqual(self.da_luu(), {1: don.id, 2: don.id})

    def test_tra_thua(self):
        don = self.tao_don()
        self.dong_bo(gd(1, 150000))
        self.kiem_tra(don, "choXacNhan", "daThanhToan", 8)

    def test_ma_la_luu_null_va_giao_dich_khong_lien_quan_khong_luu(self):
        self.tao_don()
        self.assertTrue(self.dong_bo(
            gd(1, 100000, "DH209999999999"), gd(2, 100000, "tien nha"), gd(3, 0), gd(4, None),
        ))
        self.assertEqual(self.da_luu(), {1: None})

    def test_don_khong_dung_sepay_luu_null(self):
        don = self.tao_don()
        don.phuongThucThanhToan = "tienMat"
        self.dong_bo(gd(1, 100000))
        self.kiem_tra(don, "choXacNhan", "chuaThanhToan", 8)
        self.assertEqual(self.da_luu(), {1: None})

    def test_qua_han_huy_va_hoan_kho_mot_lan(self):
        don = self.tao_don(tuoi_phut=31)
        moi = self.tao_don(ma="DH202601019999", tuoi_phut=29)
        sepay_controller.dong_bo_va_huy_don_qua_han()
        sepay_controller.dong_bo_va_huy_don_qua_han()
        self.kiem_tra(don, "daHuy", "chuaThanhToan", 10)
        self.assertEqual(moi.trangThai, "choXacNhan")

    def test_khong_huy_khi_dong_bo_loi(self):
        don = self.tao_don(tuoi_phut=31)
        self.giao_dich = OSError("mat mang")
        sepay_controller.dong_bo_va_huy_don_qua_han()
        self.kiem_tra(don, "choXacNhan", "chuaThanhToan", 8)

    def test_tra_mot_phan_khong_bi_huy(self):
        don = self.tao_don(tuoi_phut=31)
        self.giao_dich = [gd(1, 40000)]
        sepay_controller.dong_bo_va_huy_don_qua_han()
        self.kiem_tra(don, "choXacNhan", "chuaThanhToan", 8)

    def test_khach_huy_bi_tu_choi_khi_tien_da_den(self):
        for ma, so_tien in ((1, 40000), (2, 100000)):
            with self.subTest(so_tien=so_tien):
                don = self.tao_don(ma=f"DH20260101000{ma}")
                self.giao_dich = [gd(ma, so_tien, don.maDonHang)]
                with self.assertRaises(HTTPException) as loi:
                    huy_don_hang_cua_user(don.id, self.chu, self.db)
                self.assertEqual(loi.exception.status_code, 400)
                self.assertNotIn("VNPAY", loi.exception.detail)
                self.kiem_tra(don, "choXacNhan", "daThanhToan" if so_tien == 100000 else "chuaThanhToan", 8)

    def test_khach_huy_bi_tu_choi_khi_dong_bo_loi(self):
        don = self.tao_don()
        self.giao_dich = OSError("mat mang")
        with self.assertRaises(HTTPException) as loi:
            huy_don_hang_cua_user(don.id, self.chu, self.db)
        self.assertEqual(loi.exception.status_code, 409)
        self.kiem_tra(don, "choXacNhan", "chuaThanhToan", 8)

    def test_khach_huy_thanh_cong_roi_tien_den_muon(self):
        don = self.tao_don()
        huy_don_hang_cua_user(don.id, self.chu, self.db)
        self.kiem_tra(don, "daHuy", "chuaThanhToan", 10)
        with self.assertLogs(sepay_controller.log, "WARNING"):
            self.dong_bo(gd(1, 100000))
        self.kiem_tra(don, "daHuy", "daThanhToan", 10)

    def test_trang_thai_chi_cho_chu_don(self):
        don = self.tao_don()
        self.giao_dich = [gd(1, 40000)]
        with self.assertRaises(HTTPException) as loi:
            sepay_controller.trang_thai_thanh_toan_sepay(don.id, self.khac, self.db)
        self.assertEqual(loi.exception.status_code, 404)
        ket_qua = sepay_controller.trang_thai_thanh_toan_sepay(don.id, self.chu, self.db)
        self.assertEqual((ket_qua["daNhan"], ket_qua["chuyenKhoan"]["soTien"]), (40000, 60000))
        self.assertTrue(ket_qua["chuyenKhoan"]["qrUrl"].startswith("https://vietqr.app/img?acc=0123456789&"))

    def test_trang_thai_van_tra_ve_khi_sepay_loi(self):
        don = self.tao_don()
        self.giao_dich = OSError("mat mang")
        ket_qua = sepay_controller.trang_thai_thanh_toan_sepay(don.id, self.chu, self.db)
        self.assertEqual(ket_qua["chuyenKhoan"]["soTien"], 100000)

    def test_chua_cau_hinh_khong_tru_kho(self):
        data = TaoDonHangRequest(
            tenNguoiNhan="A", sdtNguoiNhan="1", diaChiGiao="B", phuongThucThanhToan="sepay",
            danhSachSanPham=[{"sanPhamHoaId": self.hoa.id, "soLuong": 2}],
        )
        with patch.dict(os.environ, {"SEPAY_API_TOKEN": ""}), self.assertRaises(HTTPException) as loi:
            tao_don_hang(data, self.chu, self.db)
        self.assertEqual(loi.exception.status_code, 503)
        self.db.rollback()
        self.assertEqual((self.hoa.soLuongTon, self.db.query(DonHang).count()), (8, 0))
        self.assertTrue(tao_don_hang(data, self.chu, self.db)["yeuCauThanhToanSepay"])

    def test_admin_gui_trang_thai_cu_khong_ghi_de_don_da_tra(self):
        don = self.tao_don()
        self.dong_bo(gd(1, 100000))
        self.db.expire_all()
        data = CapNhatTrangThaiDonRequest(trangThai="daXacNhan", trangThaiThanhToan="chuaThanhToan")
        cap_nhat_trang_thai_don(don.id, data, self.chu, self.db)
        self.assertEqual((don.trangThai, don.trangThaiThanhToan), ("daXacNhan", "daThanhToan"))

    def test_giao_dich_hien_muon_id_nho_hon_van_duoc_tinh(self):
        don, khac = self.tao_don(), self.tao_don(ma="DH202601019999")
        self.dong_bo(gd(101, 100000, khac.maDonHang))
        self.dong_bo(gd(100, 100000), gd(101, 100000, khac.maDonHang))
        self.db.expire_all()
        self.assertEqual((don.trangThaiThanhToan, khac.trangThaiThanhToan), ("daThanhToan", "daThanhToan"))

    def test_khoang_ngay_bao_trum_don_cho_cu_nhat(self):
        self.tao_don(tuoi_phut=5 * 24 * 60)
        self.dong_bo()
        luc_dat = datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None) - timedelta(days=5)
        self.assertLess(datetime.strptime(self.ngay_tu, "%Y-%m-%d %H:%M:%S"), luc_dat)
        self.dong_bo(gd(1, 40000))
        self.dong_bo()  # đơn đã trả thiếu không kéo dài khoảng ngày nữa
        self.assertGreater(datetime.strptime(self.ngay_tu, "%Y-%m-%d %H:%M:%S"), luc_dat + timedelta(days=1))

    def test_tien_thieu_den_sau_khi_huy_van_danh_dau(self):
        don = self.tao_don(trangThai="daHuy")
        self.dong_bo(gd(1, 40000))
        self.db.expire_all()
        self.assertEqual((don.trangThai, don.trangThaiThanhToan), ("daHuy", "daThanhToan"))

    def test_bi_gioi_han_tan_suat_thi_ngung_hoi(self):
        self.giao_dich = sepay_helper.SepayQuaGioiHan(60)
        self.assertFalse(sepay_controller.dong_bo(bat_buoc=True))
        self.giao_dich = []
        self.assertFalse(sepay_controller.dong_bo(bat_buoc=True))

    def test_doc_api_nhieu_trang(self):
        def dong(ma, tien, tai_khoan="0123456789", va=None):
            return {"id": ma, "account_number": tai_khoan, "va": va, "amount_in": tien, "transaction_content": "x"}

        def tra(rows, con_trang):
            body = {"data": rows, "meta": {"pagination": {"has_more": con_trang}}}
            return io.BytesIO(json.dumps(body).encode())

        trang = [tra([dong("a", 50000), dong("b", 9, "999")], True), tra([dong("c", 7, "999", "0123456789")], False)]
        with patch.object(sepay_helper, "urlopen", side_effect=trang) as goi, patch.object(sepay_helper.time, "sleep"):
            ket_qua = sepay_helper.lay_giao_dich("2026-01-01 00:00:00")
        self.assertEqual([(g["id"], g["soTien"]) for g in ket_qua], [("a", 50000), ("c", 7)])
        self.assertIn("https://userapi.sepay.vn/v2/transactions?", goi.call_args.args[0].full_url)
        self.assertIn("page=2", goi.call_args.args[0].full_url)
        for hong in (b'{"status": "error"}', b'[]', b'{"data": [], "meta": {"pagination": {"has_more": true}}}',
                     b'{"data": null, "meta": {"pagination": {"has_more": false}}}'):
            with patch.object(sepay_helper, "urlopen", return_value=io.BytesIO(hong)), self.assertRaises(ValueError):
                sepay_helper.lay_giao_dich("2026-01-01 00:00:00")


if __name__ == "__main__":
    unittest.main()

"""Biến môi trường bắt buộc: mỗi trường hợp chạy một tiến trình riêng, không đọc .env."""
import os
import subprocess
import sys
import unittest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOP_LE = {"DATABASE_URL": "sqlite://", "JWT_SECRET": "j" * 32, "VNP_HASH_SECRET": "v" * 32}
NGAN = "bi-mat-ngan-khong-duoc-in"


def nap(module, **ghi_de):
    env = {**os.environ, **HOP_LE, **ghi_de, "PYTHONIOENCODING": "utf-8"}
    ma = f"import dotenv; dotenv.load_dotenv = lambda *a, **k: False; import {module}"
    return subprocess.run(
        [sys.executable, "-c", ma], cwd=BACKEND, capture_output=True, encoding="utf-8", timeout=30,
        env={ten: gia_tri for ten, gia_tri in env.items() if gia_tri is not None},
    )


class CauHinhTest(unittest.TestCase):
    def test_du_bien_thi_nap_duoc(self):
        ket_qua = nap("views.order_router")
        self.assertEqual(ket_qua.returncode, 0, ket_qua.stderr)

    def test_thieu_rong_hoac_qua_ngan_thi_bao_loi(self):
        for module, ten, cac_gia_tri in (
            ("models.database", "DATABASE_URL", (None, "")),
            ("controllers.auth_controller", "JWT_SECRET", (None, "", NGAN)),
            ("controllers.vnpay_helper", "VNP_HASH_SECRET", (None, "", NGAN)),
        ):
            for gia_tri in cac_gia_tri:
                with self.subTest(ten=ten, gia_tri=gia_tri):
                    ket_qua = nap(module, **{ten: gia_tri})
                    self.assertNotEqual(ket_qua.returncode, 0)
                    self.assertIn(f"RuntimeError: Biến môi trường {ten}", ket_qua.stderr)
                    self.assertIn("backend/.env.example", ket_qua.stderr)
                    self.assertNotIn(NGAN, ket_qua.stderr)


if __name__ == "__main__":
    unittest.main()

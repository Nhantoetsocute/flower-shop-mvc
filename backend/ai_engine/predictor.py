import io
import os
import joblib
import numpy as np
from PIL import Image, ImageOps
from keras.applications import MobileNetV2
from keras.applications.mobilenet_v2 import preprocess_input

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "svm_flower_model.joblib")

# Nạp gói mô hình SVM đã huấn luyện
bundle = joblib.load(MODEL_PATH)
svm_model = bundle["svm_model"]
scaler = bundle.get("scaler")
feature_norm = bundle.get("feature_norm")
power_alpha = float(bundle.get("power_alpha", 0.5))
multiview_tta = bool(bundle.get("multiview_tta", False))
classes = bundle["classes"]
img_size = tuple(bundle["img_size"])

# Nạp bộ trích xuất đặc trưng MobileNetV2
feature_extractor = MobileNetV2(
    weights="imagenet",
    include_top=False,
    pooling="avg",
    input_shape=(224, 224, 3),
)

TEN_TIENG_VIET = {
    "boCongAnh": "Hoa Bồ Công Anh",
    "cucHoaMi": "Hoa Cúc Họa Mi",
    "hoaHong": "Hoa Hồng",
    "huongDuong": "Hoa Hướng Dương",
    "tulip": "Hoa Tulip",
}


def _center_crop_square(img: Image.Image) -> Image.Image:
    width, height = img.size
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return img.crop((left, top, left + side, top + side))


def _build_input_batch(img: Image.Image) -> np.ndarray:
    img = ImageOps.exif_transpose(img).convert("RGB")
    resized = img.resize(img_size, Image.Resampling.BILINEAR)
    if not multiview_tta:
        return np.expand_dims(np.array(resized, dtype=np.float32), axis=0)
    resized_flip = ImageOps.mirror(resized)
    cropped = _center_crop_square(img).resize(img_size, Image.Resampling.BILINEAR)
    cropped_flip = ImageOps.mirror(cropped)
    return np.stack([
        np.array(resized, dtype=np.float32),
        np.array(resized_flip, dtype=np.float32),
        np.array(cropped, dtype=np.float32),
        np.array(cropped_flip, dtype=np.float32),
    ], axis=0)


def _normalize_features(features: np.ndarray) -> np.ndarray:
    if feature_norm == "power_l2":
        powered = np.sign(features) * (np.abs(features) ** power_alpha)
        norms = np.linalg.norm(powered, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return powered / norms
    if scaler is not None:
        return scaler.transform(features)
    return features


def du_doan_loai_hoa(image_bytes: bytes, nguong_tin_cay: float = 0.60) -> dict:
    with Image.open(io.BytesIO(image_bytes)) as img:
        batch = _build_input_batch(img)

    raw_features = feature_extractor.predict(preprocess_input(batch), verbose=0)
    features = np.mean(raw_features, axis=0, keepdims=True)
    features_norm = _normalize_features(features)
    probs = svm_model.predict_proba(features_norm)[0]

    best_idx = int(np.argmax(probs))
    best_prob = float(probs[best_idx])
    nhan_du_doan = classes[best_idx]

    chi_tiet_xac_suat = {
        cls: round(float(p) * 100, 2) for cls, p in zip(classes, probs)
    }

    dat_nguong = best_prob >= nguong_tin_cay
    return {
        "nhanDuDoan": nhan_du_doan,
        "tenLoaiHoa": TEN_TIENG_VIET.get(nhan_du_doan, nhan_du_doan),
        "doTinCay": round(best_prob * 100, 2),
        "nhanDienThanhCong": dat_nguong,
        "chiTietXacSuat": chi_tiet_xac_suat,
    }

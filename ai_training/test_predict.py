import os
import random
import certifi
import joblib
import numpy as np
from PIL import Image, ImageOps

os.environ.setdefault("SSL_CERT_FILE", certifi.where())

from keras.applications import MobileNetV2
from keras.applications.mobilenet_v2 import preprocess_input

# Tải mô hình SVM đã lưu
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
bundle = joblib.load(os.path.join(SCRIPT_DIR, "svm_flower_model.joblib"))
svm_model = bundle["svm_model"]
scaler = bundle.get("scaler")
feature_norm = bundle.get("feature_norm")
power_alpha = float(bundle.get("power_alpha", 0.5))
multiview_tta = bool(bundle.get("multiview_tta", False))
classes = bundle["classes"]
img_size = tuple(bundle["img_size"])

# Khởi tạo bộ trích xuất đặc trưng
feature_extractor = MobileNetV2(
    weights="imagenet",
    include_top=False,
    pooling="avg",
    input_shape=(224, 224, 3),
)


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


def predict_single_image(image_path, threshold=0.60):
    with Image.open(image_path) as img:
        batch = _build_input_batch(img)

    raw_features = feature_extractor.predict(preprocess_input(batch), verbose=0)
    features = np.mean(raw_features, axis=0, keepdims=True)
    features_norm = _normalize_features(features)
    probs = svm_model.predict_proba(features_norm)[0]

    best_idx = int(np.argmax(probs))
    best_prob = float(probs[best_idx])
    predicted_label = classes[best_idx]

    print(f"Đường dẫn ảnh: {image_path}")
    for cls, p in zip(classes, probs):
        print(f"  - {cls:<12}: {p * 100:.2f}%")

    if best_prob < threshold:
        print(f"=> KẾT QUẢ: Không nhận diện được (Độ tin cậy {best_prob * 100:.2f}% < 60%)")
    else:
        print(f"=> KẾT QUẢ KHỚP MYSQL (nhanAi): '{predicted_label}' ({best_prob * 100:.2f}%)")


if __name__ == "__main__":
    # Lấy ngẫu nhiên 1 ảnh Hoa Hồng từ tập Test (20%) để kiểm thử
    test_rose_dir = os.path.join(SCRIPT_DIR, "dataset", "test", "hoaHong")
    sample_file = random.choice(os.listdir(test_rose_dir))
    predict_single_image(os.path.join(test_rose_dir, sample_file))

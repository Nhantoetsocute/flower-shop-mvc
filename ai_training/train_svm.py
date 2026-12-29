import argparse
import json
import os
import shutil
import warnings
import certifi

os.environ.setdefault("SSL_CERT_FILE", certifi.where())

import joblib
import numpy as np
from joblib import Parallel, delayed
from PIL import Image, ImageOps
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.svm import SVC

from keras.applications import MobileNetV2
from keras.applications.mobilenet_v2 import preprocess_input

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
TRAIN_DIR = os.path.join(SCRIPT_DIR, "dataset", "train")
TEST_DIR = os.path.join(SCRIPT_DIR, "dataset", "test")
CLASSES = ["boCongAnh", "cucHoaMi", "hoaHong", "huongDuong", "tulip"]
IMG_SIZE = (224, 224)
MODEL_OUTPUT_PATH = os.path.join(SCRIPT_DIR, "svm_flower_model.joblib")
BACKEND_MODEL_PATH = os.path.join(PROJECT_ROOT, "backend", "ai_engine", "svm_flower_model.joblib")
REPORT_OUTPUT_PATH = os.path.join(SCRIPT_DIR, "evaluation_report.json")
CANDIDATE_C_VALUES = [1.0, 2.0, 3.0, 5.0, 10.0]


def center_crop_square(img: Image.Image) -> Image.Image:
    width, height = img.size
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return img.crop((left, top, left + side, top + side))


def build_multiview_arrays(img: Image.Image, img_size=IMG_SIZE) -> list[np.ndarray]:
    """Tạo 4 góc nhìn (gốc, lật ngang, crop vuông giữa, crop lật ngang) sau khi chuẩn hóa EXIF."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    resized = img.resize(img_size, Image.Resampling.BILINEAR)
    resized_flip = ImageOps.mirror(resized)
    cropped = center_crop_square(img).resize(img_size, Image.Resampling.BILINEAR)
    cropped_flip = ImageOps.mirror(cropped)
    return [
        np.array(resized, dtype=np.float32),
        np.array(resized_flip, dtype=np.float32),
        np.array(cropped, dtype=np.float32),
        np.array(cropped_flip, dtype=np.float32),
    ]


def power_l2_normalize(features: np.ndarray, alpha: float = 0.5) -> np.ndarray:
    """Chuẩn hóa Power-L2 (Hellinger / Root-L2) tối ưu cho vector đặc trưng CNN + SVM RBF."""
    powered = np.sign(features) * (np.abs(features) ** alpha)
    norms = np.linalg.norm(powered, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return powered / norms


def load_multiview_images_from_folder(base_dir: str, classes: list[str]):
    views = [[], [], [], []]
    labels = []
    valid_extensions = (".jpg", ".jpeg", ".png", ".webp")

    for class_idx, class_name in enumerate(classes):
        class_folder = os.path.join(base_dir, class_name)
        if not os.path.isdir(class_folder):
            raise FileNotFoundError(f"Không tìm thấy thư mục: {class_folder}")

        file_list = sorted([
            f for f in os.listdir(class_folder)
            if f.lower().endswith(valid_extensions)
        ])
        print(f"  - Đang nạp '{class_name}': {len(file_list)} ảnh")

        for filename in file_list:
            img_path = os.path.join(class_folder, filename)
            try:
                with Image.open(img_path) as img:
                    img_views = build_multiview_arrays(img, IMG_SIZE)
                    for i in range(4):
                        views[i].append(img_views[i])
                    labels.append(class_idx)
            except Exception as e:
                print(f"    [Cảnh báo] Bỏ qua ảnh lỗi {img_path}: {e}")

    return [np.array(v, dtype=np.float32) for v in views], np.array(labels)


def extract_averaged_features(base_model, view_arrays: list[np.ndarray], batch_size: int = 64) -> np.ndarray:
    extracted = [
        base_model.predict(preprocess_input(arr.copy()), batch_size=batch_size, verbose=1).astype(np.float32)
        for arr in view_arrays
    ]
    return sum(extracted) / len(extracted)


def select_best_c_via_cv(X_train: np.ndarray, y_train: np.ndarray, n_splits: int = 5):
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    splits = list(skf.split(X_train, y_train))

    best_c = CANDIDATE_C_VALUES[0]
    best_mean = -1.0
    best_std = 0.0
    cv_summary = []

    for c_val in CANDIDATE_C_VALUES:
        def fit_fold(tr_idx, val_idx):
            clf = SVC(kernel="rbf", C=c_val, gamma="scale", random_state=42)
            clf.fit(X_train[tr_idx], y_train[tr_idx])
            return accuracy_score(y_train[val_idx], clf.predict(X_train[val_idx]))

        fold_scores = Parallel(n_jobs=n_splits, prefer="threads")(
            delayed(fit_fold)(tr_idx, val_idx) for tr_idx, val_idx in splits
        )
        mean_acc = float(np.mean(fold_scores))
        std_acc = float(np.std(fold_scores))
        cv_summary.append({"C": c_val, "cv_mean": round(mean_acc * 100, 2), "cv_std": round(std_acc * 100, 2)})
        print(f"  - 5-Fold CV (C={c_val:<4}): {mean_acc * 100:.2f}% ± {std_acc * 100:.2f}%")
        if mean_acc > best_mean:
            best_mean = mean_acc
            best_std = std_acc
            best_c = c_val

    return best_c, best_mean, best_std, cv_summary


def main():
    parser = argparse.ArgumentParser(description="Huấn luyện mô hình MobileNetV2 (4-View + Power-L2) + SVM RBF")
    parser.add_argument("--cache", type=str, default=None, help="Đường dẫn file .npz cache đặc trưng (tùy chọn)")
    args = parser.parse_args()

    if args.cache and os.path.isfile(args.cache):
        print(f"=== BƯỚC 1 & 2: NẠP ĐẶC TRƯNG ĐÃ CACHE TỪ {args.cache} ===")
        cached = np.load(args.cache)
        X_train_raw = 0.25 * (cached["X_tr_o"] + cached["X_tr_f"] + cached["X_tr_c"] + cached["X_tr_cf"])
        y_train = cached["y_train"]
        X_test_raw = 0.25 * (cached["X_te_o"] + cached["X_te_f"] + cached["X_te_c"] + cached["X_te_cf"])
        y_test = cached["y_test"]
        print(f"Tổng cộng: {len(X_train_raw)} mẫu Train | {len(X_test_raw)} mẫu Test\n")
    else:
        print("=== BƯỚC 1: NẠP DỮ LIỆU TRAIN (80%) VÀ TEST (20%) (4 GÓC NHÌN + EXIF) ===")
        print("Đang đọc tập Train:")
        train_views, y_train = load_multiview_images_from_folder(TRAIN_DIR, CLASSES)

        print("\nĐang đọc tập Test:")
        test_views, y_test = load_multiview_images_from_folder(TEST_DIR, CLASSES)
        print(f"\nTổng cộng: {len(y_train)} mẫu Train | {len(y_test)} mẫu Test\n")

        print("=== BƯỚC 2: TRÍCH XUẤT ĐẶC TRƯNG ĐA GÓC NHÌN BẰNG MOBILENETV2 ===")
        base_model = MobileNetV2(
            weights="imagenet",
            include_top=False,
            pooling="avg",
            input_shape=(224, 224, 3),
        )
        X_train_raw = extract_averaged_features(base_model, train_views)
        X_test_raw = extract_averaged_features(base_model, test_views)

    print("=== BƯỚC 3: CHUẨN HÓA POWER-L2 & TỐI ƯU SIÊU THAM SỐ QUA 5-FOLD STRATIFIED CV ===")
    X_train_norm = power_l2_normalize(X_train_raw, alpha=0.5)
    X_test_norm = power_l2_normalize(X_test_raw, alpha=0.5)

    best_c, best_cv_mean, best_cv_std, cv_summary = select_best_c_via_cv(X_train_norm, y_train, n_splits=5)
    print(f"=> Chọn tham số tối ưu: C={best_c} (5-Fold CV = {best_cv_mean * 100:.2f}% ± {best_cv_std * 100:.2f}%)\n")

    print("=== BƯỚC 4: HUẤN LUYỆN MÔ HÌNH SVM CUỐI CÙNG (RBF + PLATT SCALING) ===")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        svm_classifier = SVC(
            kernel="rbf",
            C=best_c,
            gamma="scale",
            probability=True,
            random_state=42,
        )
        svm_classifier.fit(X_train_norm, y_train)

    print("\n=== BƯỚC 5: ĐÁNH GIÁ MÔ HÌNH TRÊN TẬP TEST (20%) ===")
    y_probs = svm_classifier.predict_proba(X_test_norm)
    y_pred = np.argmax(y_probs, axis=1)

    acc = float(accuracy_score(y_test, y_pred))
    macro_f1 = float(f1_score(y_test, y_pred, average="macro"))
    test_log_loss = float(log_loss(y_test, y_probs))
    test_roc_auc = float(roc_auc_score(y_test, y_probs, multi_class="ovr"))
    cm = confusion_matrix(y_test, y_pred)

    print(f"Độ chính xác 5-Fold CV (Train): {best_cv_mean * 100:.2f}% ± {best_cv_std * 100:.2f}%")
    print(f"Độ chính xác Test (Accuracy)  : {acc * 100:.2f}%")
    print(f"Macro F1-Score (Test)         : {macro_f1 * 100:.2f}%")
    print(f"Log Loss (Test)               : {test_log_loss:.4f}")
    print(f"ROC-AUC OvR (Test)            : {test_roc_auc:.4f}\n")

    print("Báo cáo chi tiết từng loài hoa (Precision / Recall / F1-Score):")
    print(classification_report(y_test, y_pred, target_names=CLASSES, digits=4))

    print("Ma trận nhầm lẫn (Confusion Matrix):")
    print(cm)

    model_bundle = {
        "svm_model": svm_classifier,
        "scaler": None,
        "feature_norm": "power_l2",
        "power_alpha": 0.5,
        "multiview_tta": True,
        "classes": CLASSES,
        "img_size": IMG_SIZE,
        "metrics": {
            "cv_accuracy_mean": round(best_cv_mean * 100, 2),
            "cv_accuracy_std": round(best_cv_std * 100, 2),
            "test_accuracy": round(acc * 100, 2),
            "test_macro_f1": round(macro_f1 * 100, 2),
            "test_log_loss": round(test_log_loss, 4),
            "test_roc_auc_ovr": round(test_roc_auc, 4),
            "best_c": best_c,
        },
    }
    joblib.dump(model_bundle, MODEL_OUTPUT_PATH, compress=3)
    print(f"\n[THÀNH CÔNG] Đã lưu mô hình tại: {os.path.abspath(MODEL_OUTPUT_PATH)}")

    if os.path.isdir(os.path.dirname(BACKEND_MODEL_PATH)):
        shutil.copy2(MODEL_OUTPUT_PATH, BACKEND_MODEL_PATH)
        print(f"[THÀNH CÔNG] Đã đồng bộ mô hình sang Backend: {os.path.abspath(BACKEND_MODEL_PATH)}")

    report = {
        "architecture": "MobileNetV2 (ImageNet, 4-View TTA) + Power-L2 Normalization + SVM (RBF Kernel)",
        "img_size": list(IMG_SIZE),
        "classes": CLASSES,
        "train_samples": int(len(y_train)),
        "test_samples": int(len(y_test)),
        "cv_tuning": cv_summary,
        "best_c": best_c,
        "metrics": model_bundle["metrics"],
        "confusion_matrix": cm.tolist(),
    }
    with open(REPORT_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"[THÀNH CÔNG] Đã lưu báo cáo đánh giá tại: {os.path.abspath(REPORT_OUTPUT_PATH)}")


if __name__ == "__main__":
    main()

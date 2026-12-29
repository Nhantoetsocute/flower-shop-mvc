import os
import shutil
from sklearn.model_selection import train_test_split

RAW_DIR = "raw_dataset"
OUTPUT_DIR = "dataset"
CLASSES = ["boCongAnh", "cucHoaMi", "hoaHong", "huongDuong", "tulip"]
VALID_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def split_dataset():
    if os.path.exists(OUTPUT_DIR):
        shutil.rmtree(OUTPUT_DIR)

    total_train = 0
    total_test = 0

    for cls in CLASSES:
        src_folder = os.path.join(RAW_DIR, cls)
        if not os.path.isdir(src_folder):
            raise FileNotFoundError(f"Không tìm thấy thư mục nguồn: {src_folder}")

        files = sorted([
            f for f in os.listdir(src_folder)
            if f.lower().endswith(VALID_EXTENSIONS)
        ])

        if len(files) == 0:
            raise ValueError(f"Thư mục '{src_folder}' đang trống, hãy thêm ảnh trước khi chạy!")

        # Chia cố định 80% Train - 20% Test
        train_files, test_files = train_test_split(
            files, test_size=0.20, random_state=42
        )

        train_dst = os.path.join(OUTPUT_DIR, "train", cls)
        test_dst = os.path.join(OUTPUT_DIR, "test", cls)
        os.makedirs(train_dst, exist_ok=True)
        os.makedirs(test_dst, exist_ok=True)

        for f in train_files:
            shutil.copy2(os.path.join(src_folder, f), os.path.join(train_dst, f))
        for f in test_files:
            shutil.copy2(os.path.join(src_folder, f), os.path.join(test_dst, f))

        total_train += len(train_files)
        total_test += len(test_files)
        print(f"Loài '{cls}': {len(train_files)} ảnh Train (80%) | {len(test_files)} ảnh Test (20%)")

    print("-" * 60)
    print(f"HOÀN TẤT CHIA DỮ LIỆU: Tổng Train = {total_train} ảnh | Tổng Test = {total_test} ảnh")


if __name__ == "__main__":
    split_dataset()
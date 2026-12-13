from pathlib import Path
import random
import shutil


CLASS_NAMES = ["限速50", "禁止通行", "直行", "左转", "注意行人", "其他物体"]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SOURCE_DIR = Path("traffic_sign_images")
TARGET_DIR = Path("traffic_sign_images_split")


def collect_images(directory):
    # 只遍历一次并按后缀集合过滤，避免 Windows 多后缀 glob 重复匹配。
    return sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def main():
    if not SOURCE_DIR.exists():
        raise SystemExit("未找到原始数据目录，请先运行 1.download_data.py。")

    rng = random.Random(42)
    total_train = 0
    total_test = 0
    print("========== 开始划分训练集/测试集（8:2）==========")

    for class_name in CLASS_NAMES:
        source_class_dir = SOURCE_DIR / class_name
        if not source_class_dir.exists():
            print(f"跳过「{class_name}」：目录不存在。")
            continue

        images = collect_images(source_class_dir)
        if not images:
            print(f"跳过「{class_name}」：没有可用图片。")
            continue

        rng.shuffle(images)
        split_index = int(len(images) * 0.8)
        train_images = images[:split_index]
        test_images = images[split_index:]

        train_dir = TARGET_DIR / "train" / class_name
        test_dir = TARGET_DIR / "test" / class_name
        train_dir.mkdir(parents=True, exist_ok=True)
        test_dir.mkdir(parents=True, exist_ok=True)

        for image in train_images:
            shutil.copy2(image, train_dir / image.name)
        for image in test_images:
            shutil.copy2(image, test_dir / image.name)

        total_train += len(train_images)
        total_test += len(test_images)
        print(
            f"「{class_name}」：总 {len(images)} 张 -> "
            f"训练集 {len(train_images)} 张 | 测试集 {len(test_images)} 张"
        )

    print("========== 数据集划分完成 ==========")
    print(f"整体统计：训练集 {total_train} 张 | 测试集 {total_test} 张")


if __name__ == "__main__":
    main()

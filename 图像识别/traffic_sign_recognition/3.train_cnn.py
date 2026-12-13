from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from PIL import Image
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from tqdm import tqdm


DATA_DIR = Path("traffic_sign_images_split")
MODEL_PATH = Path("models/traffic_sign_model.pth")
IMAGE_SIZE = 128
BATCH_SIZE = 32
EPOCHS = 20
LEARNING_RATE = 0.001
FALLBACK_CLASSES = ["其他物体", "限速50", "禁止通行", "直行", "左转", "注意行人"]

train_transform = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.RandomRotation(30),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomResizedCrop((IMAGE_SIZE, IMAGE_SIZE), scale=(0.75, 1.0)),
        transforms.ColorJitter(brightness=0.3, contrast=0.3),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ]
)

val_transform = transforms.Compose(
    [
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ]
)


def custom_image_loader(path):
    try:
        with open(path, "rb") as file:
            image = Image.open(file)
            return image.convert("RGB")
    except (OSError, ValueError) as exc:
        print(f"跳过损坏/无效图片：{path}（{exc}）")
        return None


class SafeImageFolder(datasets.ImageFolder):
    def __init__(self, root, transform):
        super().__init__(root=root, transform=transform, loader=custom_image_loader)
        valid_samples = []
        for path, target in self.samples:
            try:
                with Image.open(path) as image:
                    image.verify()
                valid_samples.append((path, target))
            except (OSError, ValueError) as exc:
                print(f"过滤损坏/无效图片：{path}（{exc}）")
        self.samples = valid_samples
        self.imgs = valid_samples
        self.targets = [target for _, target in valid_samples]


class TrafficSignCNN(nn.Module):
    def __init__(self, num_classes=6):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(128, 128, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
        )
        self.classifier = nn.Sequential(
            nn.Dropout(0.5),
            nn.Linear(128 * 8 * 8, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(0.5),
            nn.Linear(256, num_classes),
        )

    def forward(self, inputs):
        features = self.features(inputs)
        features = torch.flatten(features, 1)
        return self.classifier(features)


def build_data_loaders():
    if not DATA_DIR.exists():
        raise SystemExit("未找到划分后的数据集目录，请先运行 2.split_data.py。")

    train_dataset = SafeImageFolder(DATA_DIR / "train", train_transform)
    test_dataset = SafeImageFolder(DATA_DIR / "test", val_transform)
    if not train_dataset.samples or not test_dataset.samples:
        raise SystemExit("训练集或测试集为空，请检查数据目录及图片文件。")
    if train_dataset.classes != test_dataset.classes:
        raise SystemExit("训练集与测试集的类别目录不一致，请重新划分数据。")

    pin_memory = torch.cuda.is_available()
    train_loader = DataLoader(
        train_dataset,
        batch_size=BATCH_SIZE,
        shuffle=True,
        num_workers=0,
        pin_memory=pin_memory,
    )
    test_loader = DataLoader(
        test_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False,
        num_workers=0,
        pin_memory=pin_memory,
    )
    return train_loader, test_loader, train_dataset.classes


def evaluate(model, loader, criterion, device):
    model.eval()
    running_loss = 0.0
    correct = 0
    total = 0
    with torch.no_grad():
        for inputs, labels in loader:
            inputs = inputs.to(device)
            labels = labels.to(device)
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            running_loss += loss.item() * labels.size(0)
            correct += (outputs.argmax(dim=1) == labels).sum().item()
            total += labels.size(0)
    return running_loss / total, correct / total, correct, total


def save_training_history(history):
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    epochs = range(1, len(history["train_accuracy"]) + 1)
    figure, axes = plt.subplots(1, 2, figsize=(13, 5))

    axes[0].plot(epochs, history["train_accuracy"], label="训练准确率", marker="o")
    axes[0].plot(epochs, history["test_accuracy"], label="测试准确率", marker="o")
    axes[0].set(title="模型准确率", xlabel="Epoch", ylabel="Accuracy", ylim=(0, 1))
    axes[0].grid(alpha=0.25)
    axes[0].legend()

    axes[1].plot(epochs, history["train_loss"], label="训练损失", marker="o")
    axes[1].plot(epochs, history["test_loss"], label="测试损失", marker="o")
    axes[1].set(title="模型损失", xlabel="Epoch", ylabel="Loss")
    axes[1].grid(alpha=0.25)
    axes[1].legend()

    figure.tight_layout()
    figure.savefig("training_history.png", dpi=150)
    plt.close(figure)


def predict_example(model, class_names, device):
    example_dir = DATA_DIR / "test" / "限速50"
    preferred_path = example_dir / "限速50_1.jpg"
    if preferred_path.exists():
        example_path = preferred_path
    else:
        candidates = sorted(
            path
            for path in example_dir.iterdir()
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
        ) if example_dir.exists() else []
        if not candidates:
            print("未找到限速50测试图片，跳过单张预测可视化。")
            return
        example_path = candidates[0]

    with open(example_path, "rb") as file:
        image = Image.open(file).convert("RGB")
    input_tensor = val_transform(image).unsqueeze(0).to(device)
    model.eval()
    with torch.no_grad():
        probabilities = torch.softmax(model(input_tensor), dim=1)[0]
        confidence, predicted_index = probabilities.max(dim=0)
    predicted_class = class_names[predicted_index.item()]

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axis = plt.subplots(figsize=(6, 6))
    axis.imshow(np.asarray(image))
    axis.set_title(f"预测结果：{predicted_class}（{confidence.item():.2%}）")
    axis.axis("off")
    figure.tight_layout()
    output_path = Path(f"prediction_{example_path.parent.name}.png")
    figure.savefig(output_path, dpi=150)
    plt.close(figure)
    print(f"单张预测结果已保存为：{output_path}")


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"使用计算设备：{device}")
    train_loader, test_loader, class_names = build_data_loaders()
    print(f"类别顺序：{class_names}")

    model = TrafficSignCNN(num_classes=len(class_names)).to(device)
    print(f"模型结构：\n{model}")
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)
    history = {"train_loss": [], "train_accuracy": [], "test_loss": [], "test_accuracy": []}

    print("开始训练模型...")
    for epoch in range(1, EPOCHS + 1):
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0
        progress = tqdm(train_loader, desc=f"Epoch {epoch}/{EPOCHS} [Train]")
        for inputs, labels in progress:
            inputs = inputs.to(device)
            labels = labels.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * labels.size(0)
            correct += (outputs.argmax(dim=1) == labels).sum().item()
            total += labels.size(0)
            progress.set_postfix(loss=f"{loss.item():.4f}", acc=f"{correct / total:.4f}")

        train_loss = running_loss / total
        train_accuracy = correct / total
        test_loss, test_accuracy, _, _ = evaluate(model, test_loader, criterion, device)
        history["train_loss"].append(train_loss)
        history["train_accuracy"].append(train_accuracy)
        history["test_loss"].append(test_loss)
        history["test_accuracy"].append(test_accuracy)
        print(
            f"Epoch {epoch} 总结：训练损失 {train_loss:.4f} | 训练准确率 {train_accuracy:.4f} | "
            f"测试损失 {test_loss:.4f} | 测试准确率 {test_accuracy:.4f}"
        )

    save_training_history(history)
    final_loss, final_accuracy, correct, total = evaluate(model, test_loader, criterion, device)
    print(f"测试集最终准确率：{final_accuracy:.4f}（{correct}/{total}），损失：{final_loss:.4f}")

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "class_names": class_names,
            "final_accuracy": final_accuracy,
            "epochs": EPOCHS,
            "history": history,
        },
        MODEL_PATH,
    )
    print(f"模型已保存为：{MODEL_PATH}")
    predict_example(model, class_names, device)


if __name__ == "__main__":
    main()

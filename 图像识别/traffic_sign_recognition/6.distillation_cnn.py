from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as functional
import torch.optim as optim
from PIL import Image
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from tqdm import tqdm


DATA_DIR = Path("traffic_sign_images_split")
TEACHER_MODEL_PATH = Path("models/traffic_sign_model.pth")
STUDENT_MODEL_PATH = Path("models/distilled_traffic_sign_model.pth")
IMAGE_SIZE = 128
BATCH_SIZE = 32
EPOCHS = 50
LEARNING_RATE = 0.001
TEMPERATURE = 2.0
ALPHA = 2.0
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


def distillation_loss(student_logits, teacher_logits, labels):
    soft_targets = functional.softmax(teacher_logits / TEMPERATURE, dim=1)
    soft_probabilities = functional.log_softmax(student_logits / TEMPERATURE, dim=1)
    soft_loss = functional.kl_div(soft_probabilities, soft_targets, reduction="batchmean")
    hard_loss = functional.cross_entropy(student_logits, labels)
    return ALPHA * (TEMPERATURE**2) * soft_loss + hard_loss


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


def evaluate(model, loader, device):
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for inputs, labels in loader:
            inputs = inputs.to(device)
            labels = labels.to(device)
            outputs = model(inputs)
            correct += (outputs.argmax(dim=1) == labels).sum().item()
            total += labels.size(0)
    return correct / total, correct, total


def load_teacher(device, class_names):
    if not TEACHER_MODEL_PATH.exists():
        raise SystemExit("未找到教师模型，请先运行 3.train_cnn.py。")
    checkpoint = torch.load(TEACHER_MODEL_PATH, map_location=device, weights_only=False)
    saved_classes = checkpoint.get("class_names", FALLBACK_CLASSES)
    if saved_classes != class_names:
        raise SystemExit("教师模型类别与当前数据集不一致，请重新训练教师模型。")
    teacher = TrafficSignCNN(num_classes=len(saved_classes)).to(device)
    teacher.load_state_dict(checkpoint["model_state_dict"])
    teacher.eval()
    for parameter in teacher.parameters():
        parameter.requires_grad = False
    return teacher


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"使用计算设备：{device}")
    train_loader, test_loader, class_names = build_data_loaders()
    teacher = load_teacher(device, class_names)
    teacher_accuracy, teacher_correct, total = evaluate(teacher, test_loader, device)
    print(
        f"教师模型在测试集上的准确率：{teacher_accuracy:.4f} "
        f"({teacher_accuracy:.2%}, {teacher_correct}/{total})"
    )

    student = TrafficSignCNN(num_classes=len(class_names)).to(device)
    optimizer = optim.Adam(student.parameters(), lr=LEARNING_RATE)
    best_accuracy = -1.0
    history = {"train_loss": [], "test_accuracy": []}
    STUDENT_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)

    print(f"开始知识蒸馏训练：T={TEMPERATURE}，alpha={ALPHA}，共 {EPOCHS} 轮。")
    for epoch in range(1, EPOCHS + 1):
        student.train()
        running_loss = 0.0
        sample_count = 0
        progress = tqdm(train_loader, desc=f"Epoch {epoch}/{EPOCHS} [Distill]")
        for inputs, labels in progress:
            inputs = inputs.to(device)
            labels = labels.to(device)
            optimizer.zero_grad()
            student_logits = student(inputs)
            with torch.no_grad():
                teacher_logits = teacher(inputs)
            loss = distillation_loss(student_logits, teacher_logits, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * labels.size(0)
            sample_count += labels.size(0)
            progress.set_postfix(loss=f"{loss.item():.4f}")

        average_loss = running_loss / sample_count
        student_accuracy, _, _ = evaluate(student, test_loader, device)
        history["train_loss"].append(average_loss)
        history["test_accuracy"].append(student_accuracy)
        print(
            f"Epoch {epoch} 总结：平均训练损失 {average_loss:.4f} | "
            f"学生模型测试准确率 {student_accuracy:.4f} ({student_accuracy:.2%}) | "
            f"教师模型基准准确率 {teacher_accuracy:.4f} ({teacher_accuracy:.2%})"
        )

        if student_accuracy > best_accuracy:
            best_accuracy = student_accuracy
            torch.save(
                {
                    "model_state_dict": student.state_dict(),
                    "optimizer_state_dict": optimizer.state_dict(),
                    "class_names": class_names,
                    "best_accuracy": best_accuracy,
                    "final_accuracy": best_accuracy,
                    "epochs": epoch,
                    "history": {key: values.copy() for key, values in history.items()},
                    "temperature": TEMPERATURE,
                    "alpha": ALPHA,
                    "teacher_accuracy": teacher_accuracy,
                },
                STUDENT_MODEL_PATH,
            )
            print(f"最优模型已保存（测试准确率：{best_accuracy:.4f}）")

    print(f"蒸馏模型保存路径：{STUDENT_MODEL_PATH}")
    print(f"学生模型最佳测试准确率：{best_accuracy:.4f} ({best_accuracy:.2%})")


if __name__ == "__main__":
    main()

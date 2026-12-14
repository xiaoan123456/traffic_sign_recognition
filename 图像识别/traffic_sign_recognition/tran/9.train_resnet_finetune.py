import json
import time
from pathlib import Path

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from torchvision.models import resnet50

from model import class_names


SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR.parent / "traffic_sign_images_split"
CHECKPOINT_DIR = SCRIPT_DIR / "checkpoint"
CHECKPOINT_PATH = CHECKPOINT_DIR / "finetune_weight.pth"
HISTORY_PATH = CHECKPOINT_DIR / "finetune_history.json"
IMAGE_SIZE = 128
BATCH_SIZE = 16
HEAD_EPOCHS = 3
FINETUNE_EPOCHS = 7
HEAD_LEARNING_RATE = 0.001
FINETUNE_LEARNING_RATE = 0.0001


def build_data_loaders():
    normalize = transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    )
    train_transform = transforms.Compose([
        transforms.RandomResizedCrop((IMAGE_SIZE, IMAGE_SIZE), scale=(0.8, 1.0)),
        transforms.RandomRotation(10),
        transforms.ColorJitter(brightness=0.2, contrast=0.2),
        transforms.ToTensor(),
        normalize,
    ])
    test_transform = transforms.Compose([
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        normalize,
    ])
    train_dataset = datasets.ImageFolder(DATA_DIR / "train", transform=train_transform)
    test_dataset = datasets.ImageFolder(DATA_DIR / "test", transform=test_transform)
    for dataset in (train_dataset, test_dataset):
        if set(dataset.classes) != set(class_names):
            raise RuntimeError("数据集类别目录与任务要求的六个类别不一致")
        target_map = {
            dataset.class_to_idx[name]: class_names.index(name) for name in class_names
        }
        dataset.samples = [(path, target_map[target]) for path, target in dataset.samples]
        dataset.imgs = dataset.samples
        dataset.targets = [target for _, target in dataset.samples]
        dataset.classes = list(class_names)
        dataset.class_to_idx = {name: index for index, name in enumerate(class_names)}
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
    return train_loader, test_loader


def evaluate(model, loader, criterion, device):
    model.eval()
    running_loss = 0.0
    correct = 0
    total = 0
    with torch.no_grad():
        for images, labels in loader:
            images = images.to(device)
            labels = labels.to(device)
            outputs = model(images)
            loss = criterion(outputs, labels)
            running_loss += loss.item() * labels.size(0)
            correct += (outputs.argmax(dim=1) == labels).sum().item()
            total += labels.size(0)
    return running_loss / total, correct / total


def train_epochs(model, optimizer, train_loader, test_loader, criterion, device,
                 stage, epochs, history):
    for epoch in range(1, epochs + 1):
        model.train()
        if stage == "阶段一":
            for name, module in model.named_children():
                if name != "fc":
                    module.eval()
        running_loss = 0.0
        correct = 0
        total = 0
        for images, labels in train_loader:
            images = images.to(device)
            labels = labels.to(device)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * labels.size(0)
            correct += (outputs.argmax(dim=1) == labels).sum().item()
            total += labels.size(0)

        train_loss = running_loss / total
        train_accuracy = correct / total
        test_loss, test_accuracy = evaluate(model, test_loader, criterion, device)
        record = {
            "stage": stage,
            "epoch": epoch,
            "train_loss": train_loss,
            "train_accuracy": train_accuracy,
            "test_loss": test_loss,
            "test_accuracy": test_accuracy,
        }
        history.append(record)
        print(
            f"{stage} Epoch [{epoch:02d}/{epochs}] "
            f"train_loss={train_loss:.4f} train_acc={train_accuracy:.2%} "
            f"test_loss={test_loss:.4f} test_acc={test_accuracy:.2%}",
            flush=True,
        )


def main():
    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 72, flush=True)
    print("ResNet50 ImageNet 预训练权重两阶段微调", flush=True)
    print(f"计算设备：{device}", flush=True)
    print(f"输入尺寸：{IMAGE_SIZE}x{IMAGE_SIZE}，批次大小：{BATCH_SIZE}", flush=True)
    print(f"类别顺序：{class_names}", flush=True)

    train_loader, test_loader = build_data_loaders()
    print(f"训练集：{len(train_loader.dataset)} 张，测试集：{len(test_loader.dataset)} 张", flush=True)

    model = resnet50(weights="IMAGENET1K_V1")
    model.fc = nn.Linear(model.fc.in_features, len(class_names))
    model = model.to(device)
    criterion = nn.CrossEntropyLoss()
    history = []
    start_time = time.perf_counter()

    print("-" * 72, flush=True)
    print(f"阶段一：冻结主干，仅训练分类头，共 {HEAD_EPOCHS} 轮", flush=True)
    for parameter in model.parameters():
        parameter.requires_grad = False
    for parameter in model.fc.parameters():
        parameter.requires_grad = True
    optimizer = optim.Adam(model.fc.parameters(), lr=HEAD_LEARNING_RATE)
    train_epochs(
        model, optimizer, train_loader, test_loader, criterion, device,
        "阶段一", HEAD_EPOCHS, history,
    )

    print("-" * 72, flush=True)
    print(
        f"阶段二：解冻全部网络，整体微调，共 {FINETUNE_EPOCHS} 轮，"
        f"学习率 {FINETUNE_LEARNING_RATE}",
        flush=True,
    )
    for parameter in model.parameters():
        parameter.requires_grad = True
    optimizer = optim.Adam(model.parameters(), lr=FINETUNE_LEARNING_RATE)
    train_epochs(
        model, optimizer, train_loader, test_loader, criterion, device,
        "阶段二", FINETUNE_EPOCHS, history,
    )

    elapsed = time.perf_counter() - start_time
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "class_names": class_names,
            "mode": "finetune",
            "image_size": IMAGE_SIZE,
            "head_epochs": HEAD_EPOCHS,
            "finetune_epochs": FINETUNE_EPOCHS,
            "final_test_accuracy": history[-1]["test_accuracy"],
            "history": history,
        },
        CHECKPOINT_PATH,
    )
    HISTORY_PATH.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=" * 72, flush=True)
    print(f"两阶段训练完成，耗时：{elapsed / 60:.2f} 分钟", flush=True)
    print(f"最终测试准确率：{history[-1]['test_accuracy']:.2%}", flush=True)
    print(f"权重已保存：{CHECKPOINT_PATH}", flush=True)


if __name__ == "__main__":
    main()

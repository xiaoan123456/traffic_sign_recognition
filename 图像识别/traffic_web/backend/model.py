from pathlib import Path

import torch
import torch.nn as nn
import torchvision.transforms as transforms
from torchvision.models import resnet50

# ResNet50 训练时使用的类别顺序
class_names = ["限速50", "禁止通行", "直行", "左转", "注意行人", "其他物体"]
# 早期 CNN（教师/学生）训练时使用的类别顺序
legacy_class_names = ["其他物体", "左转", "注意行人", "直行", "禁止通行", "限速50"]

MODEL_MODES = ("scratch", "finetune", "teacher", "student", "ensemble")

CHECKPOINT_DIR = Path(__file__).resolve().parent / "checkpoint"


class TrafficSignCNN(nn.Module):
    """早期训练的 CNN，教师/学生模型共用该结构"""

    def __init__(self, num_classes=6):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(128, 128, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
        )
        self.classifier = nn.Sequential(
            nn.Dropout(0.5),
            nn.Linear(128 * 8 * 8, 256),
            nn.ReLU(),
            nn.Dropout(0.5),
            nn.Linear(256, num_classes),
        )

    def forward(self, x):
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)


normalize = transforms.Normalize(
    mean=[0.485, 0.456, 0.406],
    std=[0.229, 0.224, 0.225],
)

# 两种网络都按 128x128 训练
cnn_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
    normalize,
])
resnet_transform = cnn_transform


def build_resnet(classes: int = len(class_names)):
    model = resnet50(weights=None)
    model.fc = nn.Linear(model.fc.in_features, classes)
    return model


def load_resnet_model(mode: str):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    filename = "scratch_weight.pth" if mode == "scratch" else "traffic_sign_model.pth"
    checkpoint = torch.load(CHECKPOINT_DIR / filename, map_location=device, weights_only=False)
    if checkpoint.get("class_names") != class_names:
        raise ValueError(f"{filename} 中的类别顺序与 ResNet50 定义不一致")

    model = build_resnet()
    model.load_state_dict(checkpoint["model_state_dict"])
    model = model.to(device)
    model.eval()
    return model, device, class_names, resnet_transform


def load_cnn_model(mode: str):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    filename = "teacher_checkpoint.pth" if mode == "teacher" else "student_checkpoint.pth"
    checkpoint = torch.load(CHECKPOINT_DIR / filename, map_location=device, weights_only=False)
    if checkpoint.get("class_names") != legacy_class_names:
        raise ValueError(f"{filename} 中的类别顺序与 CNN 定义不一致")

    model = TrafficSignCNN(num_classes=len(legacy_class_names))
    model.load_state_dict(checkpoint["model_state_dict"])
    model = model.to(device)
    model.eval()
    return model, device, legacy_class_names, cnn_transform


def load_model(mode: str):
    """按模式加载模型，返回 (model, device, labels, transform)"""
    if mode in ("scratch", "finetune"):
        return load_resnet_model(mode)
    if mode in ("teacher", "student"):
        return load_cnn_model(mode)
    raise ValueError(f"不支持的模型模式：{mode}")

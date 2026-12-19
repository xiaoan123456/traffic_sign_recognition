import base64
import io
import threading

import torch
from PIL import Image

from model import MODEL_MODES, load_model

_cache = {}
_lock = threading.Lock()


def _get(mode: str):
    """按模式缓存已加载的模型，首次使用时才加载"""
    if mode not in _cache:
        with _lock:
            if mode not in _cache:
                _cache[mode] = load_model(mode)
    return _cache[mode]


def predict_base64(img_b64: str, mode: str = "finetune"):
    """接收 base64 图片和模型模式，返回识别结果名称、置信度"""
    if mode not in MODEL_MODES:
        raise ValueError(f"不支持的模型模式：{mode}")

    raw = img_b64.split(",")[-1]
    img_bytes = base64.b64decode(raw)
    pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

    if mode == "ensemble":
        teacher, device, labels, image_transform = _get("teacher")
        student, _, _, _ = _get("student")
        tensor = image_transform(pil_img).unsqueeze(0).to(device)
        with torch.no_grad():
            prob = (
                torch.softmax(teacher(tensor), dim=1)
                + torch.softmax(student(tensor), dim=1)
            ) / 2
        conf, idx = torch.max(prob, dim=1)
    else:
        model, device, labels, image_transform = _get(mode)
        tensor = image_transform(pil_img).unsqueeze(0).to(device)
        with torch.no_grad():
            out = model(tensor)
            prob = torch.softmax(out, dim=1)
            conf, idx = torch.max(prob, dim=1)

    label = labels[idx.item()]
    conf_str = f"{round(float(conf.item()) * 100, 2)}%"
    probs = prob[0].tolist()
    probabilities = [
        {"label": labels[i], "value": round(float(probs[i]) * 100, 2)}
        for i in range(len(labels))
    ]
    return label, conf_str, probabilities

import io

from flask import Flask, jsonify, render_template, request
from PIL import Image, UnidentifiedImageError
import torch

from model import (
    class_names,
    legacy_class_names,
    load_model,
    load_resnet_model,
    resnet_transform,
    transform,
)


app = Flask(__name__)
teacher_model, device = load_model("teacher_checkpoint.pth")
student_model, _ = load_model()
scratch_model, _ = load_resnet_model("scratch")
finetune_model, _ = load_resnet_model("finetune")
models = {
    "teacher": teacher_model,
    "student": student_model,
    "scratch": scratch_model,
    "finetune": finetune_model,
}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/predict", methods=["POST"])
def predict():
    mode = request.form.get("mode", "finetune")
    if mode not in models and mode != "ensemble":
        return jsonify({"error": "预测模式必须为 teacher、student、ensemble、scratch 或 finetune"}), 400
    file = request.files.get("image")
    if file is None:
        return jsonify({"error": "未接收到图片，请使用字段 image 上传"}), 400
    try:
        image = Image.open(io.BytesIO(file.read())).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        return jsonify({"error": f"无法读取图片：{exc}"}), 400

    image_transform = resnet_transform if mode in {"scratch", "finetune"} else transform
    tensor = image_transform(image).unsqueeze(0).to(device)
    with torch.no_grad():
        if mode == "ensemble":
            probabilities = (
                torch.softmax(teacher_model(tensor), dim=1)
                + torch.softmax(student_model(tensor), dim=1)
            ) / 2
        else:
            probabilities = torch.softmax(models[mode](tensor), dim=1)
        confidence, index = torch.max(probabilities, dim=1)
    labels = class_names if mode in {"scratch", "finetune"} else legacy_class_names
    return jsonify({
        "label": labels[index.item()],
        "confidence": round(float(confidence.item()) * 100, 2),
        "mode": mode,
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)

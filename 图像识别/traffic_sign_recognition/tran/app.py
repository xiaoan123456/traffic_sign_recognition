import io

from flask import Flask, jsonify, render_template, request
from PIL import Image, UnidentifiedImageError
import torch

from model import class_names, load_model, transform


app = Flask(__name__)
model, device = load_model()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/predict", methods=["POST"])
def predict():
    file = request.files.get("image")
    if file is None:
        return jsonify({"error": "未接收到图片，请使用字段 image 上传"}), 400
    try:
        image = Image.open(io.BytesIO(file.read())).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        return jsonify({"error": f"无法读取图片：{exc}"}), 400

    tensor = transform(image).unsqueeze(0).to(device)
    with torch.no_grad():
        output = model(tensor)
        probabilities = torch.softmax(output, dim=1)
        confidence, index = torch.max(probabilities, dim=1)
    return jsonify({
        "label": class_names[index.item()],
        "confidence": round(float(confidence.item()) * 100, 2),
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)

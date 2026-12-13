from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import torch
from torch import nn
from PIL import Image, ImageTk
from torchvision import transforms


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "traffic_sign_model.pth"
USER_INFO_PATH = BASE_DIR / "user_info.txt"
DEFAULT_CLASS_NAMES = ["其他物体", "限速50", "禁止通行", "直行", "左转", "注意行人"]
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
PREPROCESS = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    ),
])


class TrafficSignCNN(nn.Module):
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
            nn.Linear(8192, 256),
            nn.ReLU(),
            nn.Dropout(0.5),
            nn.Linear(256, num_classes),
        )

    def forward(self, x):
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)


def load_users():
    users = {}
    with USER_INFO_PATH.open("r", encoding="utf-8-sig") as file:
        for line_number, raw_line in enumerate(file, start=1):
            line = raw_line.strip()
            if not line:
                continue
            if "," not in line:
                raise ValueError(f"账号文件第 {line_number} 行格式错误，应为 username,password")
            username, password = (part.strip() for part in line.split(",", 1))
            if not username:
                raise ValueError(f"账号文件第 {line_number} 行的用户名不能为空")
            users[username] = password
    return users


class LoginDialog(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.authenticated = False
        self.title("用户登录")
        self.resizable(False, False)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="交通路牌识别系统", font=("Microsoft YaHei UI", 14, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(0, 18)
        )
        ttk.Label(frame, text="用户名：").grid(row=1, column=0, sticky="e", pady=6)
        username_entry = ttk.Entry(frame, textvariable=self.username_var, width=24)
        username_entry.grid(row=1, column=1, pady=6)
        ttk.Label(frame, text="密码：").grid(row=2, column=0, sticky="e", pady=6)
        password_entry = ttk.Entry(frame, textvariable=self.password_var, width=24, show="*")
        password_entry.grid(row=2, column=1, pady=6)
        ttk.Button(frame, text="登录", command=self._login).grid(
            row=3, column=0, columnspan=2, pady=(16, 0)
        )
        self.bind("<Return>", lambda _event: self._login())
        username_entry.focus_set()
        self.grab_set()

    def _login(self):
        try:
            users = load_users()
        except (OSError, ValueError) as exc:
            messagebox.showerror("账号文件错误", str(exc), parent=self)
            return
        username = self.username_var.get().strip()
        if username in users and users[username] == self.password_var.get():
            self.authenticated = True
            self.destroy()
        else:
            messagebox.showwarning("登录失败", "用户名或密码错误。", parent=self)


class ClassifierApp:
    def __init__(self, root):
        self.root = root
        self.root.title("交通路牌识别系统 - 本地图片预测")
        self.root.geometry("760x650")
        self.root.minsize(680, 580)

        self.model = None
        self.class_names = []
        self.model_error = ""
        self.current_image = None
        self.current_path = None
        self.preview_photo = None

        self.path_var = tk.StringVar(value="尚未选择图片")
        self.result_var = tk.StringVar(value="预测类别：--")
        self.confidence_var = tk.StringVar(value="Softmax 置信度：--")
        self.status_var = tk.StringVar()
        self.model_status_var = tk.StringVar()

        self._build_ui()
        self._load_model()
        self.root.deiconify()

    def _build_ui(self):
        ttk.Label(
            self.root,
            textvariable=self.status_var,
            relief="sunken",
            anchor="w",
            padding=(8, 5),
        ).pack(side="bottom", fill="x")

        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="交通路牌图片识别", font=("Microsoft YaHei UI", 16, "bold")).pack(
            anchor="w", pady=(0, 12)
        )
        ttk.Label(
            main,
            textvariable=self.model_status_var,
            wraplength=700,
            foreground="#9c2f2f",
        ).pack(anchor="w", pady=(0, 10))

        controls = ttk.Frame(main)
        controls.pack(fill="x", pady=4)
        ttk.Button(controls, text="选择本地图片", command=self._select_image).pack(side="left")
        ttk.Button(controls, text="开始预测", command=self._predict).pack(side="left", padx=(10, 0))
        ttk.Label(main, textvariable=self.path_var, wraplength=700).pack(anchor="w", pady=(4, 10))

        self.preview_label = tk.Label(
            main,
            text="图片预览",
            bg="#f2f2f2",
            fg="#666666",
            relief="groove",
            height=18,
        )
        self.preview_label.pack(fill="both", expand=True, padx=2, pady=4)

        result_frame = ttk.Frame(main)
        result_frame.pack(fill="x", pady=(14, 0))
        ttk.Label(result_frame, textvariable=self.result_var, font=("Microsoft YaHei UI", 13, "bold")).pack(
            side="left"
        )
        ttk.Label(result_frame, textvariable=self.confidence_var, font=("Microsoft YaHei UI", 12)).pack(
            side="left", padx=(30, 0)
        )

    def _load_model(self):
        if not MODEL_PATH.is_file():
            self.model_error = f"模型文件不存在：{MODEL_PATH}"
            self.model_status_var.set(self.model_error + "。请选择图片后也不会执行预测。")
            self.status_var.set("模型未加载，预测功能不可用")
            return
        try:
            checkpoint = torch.load(MODEL_PATH, map_location=DEVICE)
            if isinstance(checkpoint, dict) and checkpoint.get("class_names") is not None:
                class_names = list(checkpoint["class_names"])
            else:
                class_names = list(DEFAULT_CLASS_NAMES)
            if not class_names:
                raise ValueError("checkpoint['class_names'] 不能为空")

            if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
                state_dict = checkpoint["model_state_dict"]
            elif isinstance(checkpoint, dict) and "state_dict" in checkpoint:
                state_dict = checkpoint["state_dict"]
            else:
                state_dict = checkpoint

            model = TrafficSignCNN(num_classes=len(class_names))
            model.load_state_dict(state_dict)
            model.to(DEVICE)
            model.eval()
            self.model = model
            self.class_names = class_names
            self.model_status_var.set(f"模型已加载，设备：{DEVICE}，类别数：{len(class_names)}")
            self.status_var.set("就绪，请选择本地图片")
        except Exception as exc:
            self.model = None
            self.class_names = []
            self.model_error = f"模型加载失败：{exc}"
            self.model_status_var.set(self.model_error)
            self.status_var.set("模型未加载，预测功能不可用")

    def _select_image(self):
        path = filedialog.askopenfilename(
            title="选择交通路牌图片",
            filetypes=[("图片文件", "*.jpg *.jpeg *.png *.bmp *.gif"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            with Image.open(path) as image:
                self.current_image = image.convert("RGB")
            self.current_path = Path(path)
            self.path_var.set(str(self.current_path))
            self.result_var.set("预测类别：--")
            self.confidence_var.set("Softmax 置信度：--")
            self._show_preview(self.current_image)
            self.status_var.set("图片已加载，可以开始预测")
        except Exception as exc:
            self.current_image = None
            self.current_path = None
            messagebox.showerror("图片读取失败", str(exc), parent=self.root)
            self.status_var.set("图片读取失败")

    def _show_preview(self, image):
        preview = image.copy()
        preview.thumbnail((650, 390), Image.Resampling.LANCZOS)
        self.preview_photo = ImageTk.PhotoImage(preview, master=self.root)
        self.preview_label.configure(image=self.preview_photo, text="")

    def _predict(self):
        if self.model is None:
            messagebox.showwarning("模型不可用", self.model_error or "模型未加载，无法预测。", parent=self.root)
            self.status_var.set("预测已取消：模型不可用")
            return
        if self.current_image is None:
            messagebox.showwarning("未选择图片", "请先选择一张本地图片。", parent=self.root)
            return
        try:
            inputs = PREPROCESS(self.current_image).unsqueeze(0).to(DEVICE)
            with torch.inference_mode():
                logits = self.model(inputs)
                probabilities = torch.softmax(logits, dim=1)
                confidence, predicted = torch.max(probabilities, dim=1)
            index = int(predicted.item())
            self.result_var.set(f"预测类别：{self.class_names[index]}")
            self.confidence_var.set(f"Softmax 置信度：{float(confidence.item()) * 100:.2f}%")
            self.status_var.set("预测完成")
        except Exception as exc:
            messagebox.showerror("预测失败", str(exc), parent=self.root)
            self.status_var.set("预测失败")


def main():
    root = tk.Tk()
    root.withdraw()
    login = LoginDialog(root)
    root.wait_window(login)
    if not login.authenticated:
        root.destroy()
        return
    ClassifierApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

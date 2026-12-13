from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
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
        ttk.Entry(frame, textvariable=self.password_var, width=24, show="*").grid(
            row=2, column=1, pady=6
        )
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


class CameraClassifierApp:
    def __init__(self, root):
        self.root = root
        self.root.title("交通路牌识别系统 - 图片与摄像头")
        self.root.geometry("840x700")
        self.root.minsize(720, 600)
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

        self.model = None
        self.class_names = []
        self.model_error = ""
        self.current_image = None
        self.preview_photo = None
        self.latest_frame = None
        self.display_mode = "local"

        self.camera_queue = queue.Queue()
        self.camera_thread = None
        self.camera_stop_event = None
        self.camera_active = False
        self.camera_after_id = None
        self.closing = False

        self.path_var = tk.StringVar(value="本地图片：尚未选择")
        self.result_var = tk.StringVar(value="预测类别：--")
        self.confidence_var = tk.StringVar(value="Softmax 置信度：--")
        self.status_var = tk.StringVar()
        self.model_status_var = tk.StringVar()

        self._build_ui()
        self._load_model()
        self.camera_after_id = self.root.after(40, self._poll_camera_queue)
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
        ttk.Label(main, text="交通路牌图片与摄像头识别", font=("Microsoft YaHei UI", 16, "bold")).pack(
            anchor="w", pady=(0, 10)
        )
        ttk.Label(main, textvariable=self.model_status_var, wraplength=790, foreground="#9c2f2f").pack(
            anchor="w", pady=(0, 10)
        )

        local_frame = ttk.LabelFrame(main, text="本地图片", padding=8)
        local_frame.pack(fill="x", pady=4)
        ttk.Button(local_frame, text="选择图片", command=self._select_image).pack(side="left")
        ttk.Button(local_frame, text="预测本地图片", command=self._predict_local).pack(side="left", padx=10)
        ttk.Label(local_frame, textvariable=self.path_var, wraplength=510).pack(side="left", fill="x", expand=True)

        camera_frame = ttk.LabelFrame(main, text="摄像头", padding=8)
        camera_frame.pack(fill="x", pady=4)
        ttk.Button(camera_frame, text="启动实时预览", command=self._start_camera).pack(side="left")
        ttk.Button(camera_frame, text="拍照并预测", command=self._capture_and_predict).pack(side="left", padx=10)
        ttk.Button(camera_frame, text="关闭摄像头", command=self._stop_camera).pack(side="left")

        self.preview_label = tk.Label(
            main,
            text="图片或摄像头画面预览",
            bg="#f2f2f2",
            fg="#666666",
            relief="groove",
            height=18,
        )
        self.preview_label.pack(fill="both", expand=True, padx=2, pady=10)

        result_frame = ttk.Frame(main)
        result_frame.pack(fill="x")
        ttk.Label(result_frame, textvariable=self.result_var, font=("Microsoft YaHei UI", 13, "bold")).pack(
            side="left"
        )
        ttk.Label(result_frame, textvariable=self.confidence_var, font=("Microsoft YaHei UI", 12)).pack(
            side="left", padx=(30, 0)
        )

    def _load_model(self):
        if not MODEL_PATH.is_file():
            self.model_error = f"模型文件不存在：{MODEL_PATH}"
            self.model_status_var.set(self.model_error + "。界面仍可使用，但预测将被禁止。")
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
            self.status_var.set("就绪，可选择图片或启动摄像头")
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
            self.display_mode = "local"
            self.path_var.set(f"本地图片：{path}")
            self.result_var.set("预测类别：--")
            self.confidence_var.set("Softmax 置信度：--")
            self._show_preview(self.current_image)
            self.status_var.set("本地图片已加载")
        except Exception as exc:
            self.current_image = None
            messagebox.showerror("图片读取失败", str(exc), parent=self.root)
            self.status_var.set("图片读取失败")

    def _show_preview(self, image):
        preview = image.copy()
        preview.thumbnail((750, 410), Image.Resampling.LANCZOS)
        self.preview_photo = ImageTk.PhotoImage(preview, master=self.root)
        self.preview_label.configure(image=self.preview_photo, text="")

    def _predict_image(self, image, source):
        if self.model is None:
            messagebox.showwarning("模型不可用", self.model_error or "模型未加载，无法预测。", parent=self.root)
            self.status_var.set("预测已取消：模型不可用")
            return
        try:
            inputs = PREPROCESS(image).unsqueeze(0).to(DEVICE)
            with torch.inference_mode():
                logits = self.model(inputs)
                probabilities = torch.softmax(logits, dim=1)
                confidence, predicted = torch.max(probabilities, dim=1)
            index = int(predicted.item())
            self.result_var.set(f"预测类别：{self.class_names[index]}")
            self.confidence_var.set(f"Softmax 置信度：{float(confidence.item()) * 100:.2f}%")
            self.status_var.set(f"{source}预测完成")
        except Exception as exc:
            messagebox.showerror("预测失败", str(exc), parent=self.root)
            self.status_var.set("预测失败")

    def _predict_local(self):
        if self.current_image is None:
            messagebox.showwarning("未选择图片", "请先选择一张本地图片。", parent=self.root)
            return
        self._predict_image(self.current_image, "本地图片")

    def _start_camera(self):
        if self.camera_thread is not None:
            self.status_var.set("摄像头已启动或正在关闭，请勿重复启动")
            return
        self.latest_frame = None
        self.display_mode = "camera"
        self.camera_stop_event = threading.Event()
        self.camera_active = True
        self.camera_thread = threading.Thread(
            target=self._camera_worker,
            args=(self.camera_stop_event,),
            name="camera-reader",
            daemon=True,
        )
        self.camera_thread.start()
        self.status_var.set("正在启动摄像头...")

    def _open_camera_in_worker(self):
        backends = []
        if sys.platform.startswith("win"):
            backends = [("CAP_DSHOW", cv2.CAP_DSHOW), ("CAP_MSMF", cv2.CAP_MSMF)]
        backends.append(("默认后端", None))
        for name, backend in backends:
            capture = cv2.VideoCapture(0) if backend is None else cv2.VideoCapture(0, backend)
            if capture.isOpened():
                return capture, name
            capture.release()
        return None, ""

    def _camera_worker(self, stop_event):
        capture = None
        try:
            capture, backend_name = self._open_camera_in_worker()
            if capture is None:
                self.camera_queue.put(("camera_error", "无法打开摄像头，已尝试 CAP_DSHOW、CAP_MSMF 和默认后端。"))
                return
            self.camera_queue.put(("camera_status", f"摄像头已启动（{backend_name}）"))
            failed_reads = 0
            while not stop_event.is_set():
                success, frame = capture.read()
                if not success:
                    failed_reads += 1
                    if failed_reads >= 30:
                        self.camera_queue.put(("camera_error", "摄像头连续读取失败，请检查设备连接。"))
                        break
                    stop_event.wait(0.05)
                    continue
                failed_reads = 0
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                self.camera_queue.put(("camera_frame", rgb_frame))
                stop_event.wait(0.03)
        except Exception as exc:
            self.camera_queue.put(("camera_error", f"摄像头运行失败：{exc}"))
        finally:
            if capture is not None:
                capture.release()
            self.camera_queue.put(("camera_stopped", "摄像头已关闭并释放资源"))

    def _poll_camera_queue(self):
        if self.closing:
            return
        newest_frame = None
        try:
            while True:
                event, data = self.camera_queue.get_nowait()
                if event == "camera_frame":
                    if self.camera_active:
                        newest_frame = data
                elif event == "camera_status":
                    self.status_var.set(data)
                elif event == "camera_error":
                    self.status_var.set(data)
                    messagebox.showerror("摄像头错误", data, parent=self.root)
                elif event == "camera_stopped":
                    self.camera_active = False
                    self.camera_thread = None
                    self.latest_frame = None
                    self.status_var.set(data)
        except queue.Empty:
            pass

        if newest_frame is not None:
            self.latest_frame = newest_frame
            if self.display_mode == "camera":
                self._show_preview(Image.fromarray(newest_frame))
        self.camera_after_id = self.root.after(40, self._poll_camera_queue)

    def _capture_and_predict(self):
        if not self.camera_active or self.latest_frame is None:
            messagebox.showwarning("无摄像头画面", "请先启动摄像头并等待实时画面。", parent=self.root)
            return
        captured_image = Image.fromarray(self.latest_frame).convert("RGB")
        self._predict_image(captured_image, "摄像头拍照")

    def _stop_camera(self):
        if self.camera_thread is None:
            self.status_var.set("摄像头当前未启动")
            return
        self.camera_active = False
        self.latest_frame = None
        if self.camera_stop_event is not None:
            self.camera_stop_event.set()
        self.status_var.set("正在关闭摄像头...")

    def _on_closing(self):
        if self.closing:
            return
        self.closing = True
        self.camera_active = False
        if self.camera_stop_event is not None:
            self.camera_stop_event.set()
        if self.camera_after_id is not None:
            try:
                self.root.after_cancel(self.camera_after_id)
            except tk.TclError:
                pass
        if self.camera_thread is not None and self.camera_thread.is_alive():
            self.camera_thread.join(timeout=2.0)
        self.camera_thread = None
        self.root.destroy()


def main():
    root = tk.Tk()
    root.withdraw()
    login = LoginDialog(root)
    root.wait_window(login)
    if not login.authenticated:
        root.destroy()
        return
    CameraClassifierApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

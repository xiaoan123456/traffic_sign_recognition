from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
import torch
from torch import nn
from torch.utils.data import DataLoader
from PIL import Image, ImageTk
from torchvision import datasets, transforms


BASE_DIR = Path(__file__).resolve().parent
TEACHER_MODEL_PATH = BASE_DIR / "models" / "traffic_sign_model.pth"
STUDENT_MODEL_PATH = BASE_DIR / "models" / "distilled_traffic_sign_model.pth"
TEST_DATA_DIR = BASE_DIR / "traffic_sign_images_split" / "test"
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


class DistillationPredictorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("交通路牌识别系统 - 知识蒸馏预测与评估")
        self.root.geometry("860x740")
        self.root.minsize(740, 640)
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

        self.teacher_model = None
        self.student_model = None
        self.teacher_class_names = []
        self.student_class_names = []
        self.teacher_error = ""
        self.student_error = ""
        self.class_name_error = ""

        self.current_image = None
        self.preview_photo = None
        self.ui_queue = queue.Queue()
        self.ui_after_id = None
        self.closing = False

        self.camera_thread = None
        self.camera_stop_event = None
        self.camera_active = False
        self.latest_frame = None
        self.display_mode = "local"
        self.evaluation_thread = None
        self.evaluation_stop_event = None

        self.mode_var = tk.StringVar(value="teacher")
        self.path_var = tk.StringVar(value="本地图片：尚未选择")
        self.result_var = tk.StringVar(value="预测类别：--")
        self.confidence_var = tk.StringVar(value="Softmax 置信度：--")
        self.status_var = tk.StringVar(value="正在加载模型...")
        self.model_status_var = tk.StringVar()

        self._build_ui()
        self._load_models()
        self.ui_after_id = self.root.after(50, self._process_ui_queue)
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
        ttk.Label(main, text="知识蒸馏模型预测与评估", font=("Microsoft YaHei UI", 16, "bold")).pack(
            anchor="w", pady=(0, 10)
        )
        ttk.Label(main, textvariable=self.model_status_var, wraplength=800, foreground="#9c2f2f").pack(
            anchor="w", pady=(0, 10)
        )

        mode_frame = ttk.LabelFrame(main, text="预测模式", padding=8)
        mode_frame.pack(fill="x", pady=4)
        ttk.Radiobutton(mode_frame, text="教师模型", value="teacher", variable=self.mode_var).pack(side="left")
        ttk.Radiobutton(mode_frame, text="学生模型", value="student", variable=self.mode_var).pack(
            side="left", padx=18
        )
        ttk.Radiobutton(mode_frame, text="集成（平均 logits）", value="ensemble", variable=self.mode_var).pack(
            side="left"
        )

        input_frame = ttk.LabelFrame(main, text="图片输入与预测", padding=8)
        input_frame.pack(fill="x", pady=4)
        ttk.Button(input_frame, text="选择本地图片", command=self._select_image).grid(row=0, column=0, padx=4, pady=4)
        ttk.Button(input_frame, text="预测本地图片", command=self._predict_local).grid(row=0, column=1, padx=4, pady=4)
        ttk.Button(input_frame, text="打开摄像头", command=self._start_camera).grid(row=0, column=2, padx=4, pady=4)
        ttk.Button(input_frame, text="拍照并预测", command=self._capture_and_predict).grid(
            row=0, column=3, padx=4, pady=4
        )
        ttk.Button(input_frame, text="关闭摄像头", command=self._stop_camera).grid(row=0, column=4, padx=4, pady=4)
        ttk.Label(input_frame, textvariable=self.path_var, wraplength=740).grid(
            row=1, column=0, columnspan=5, sticky="w", padx=4, pady=4
        )

        evaluation_frame = ttk.LabelFrame(main, text="测试集评估", padding=8)
        evaluation_frame.pack(fill="x", pady=4)
        self.evaluation_button = ttk.Button(
            evaluation_frame,
            text="后台评估测试集",
            command=self._start_evaluation,
        )
        self.evaluation_button.pack(side="left")
        ttk.Label(evaluation_frame, text=f"数据目录：{TEST_DATA_DIR}", wraplength=600).pack(
            side="left", padx=(12, 0)
        )

        self.preview_label = tk.Label(
            main,
            text="本地图片或摄像头拍照预览",
            bg="#f2f2f2",
            fg="#666666",
            relief="groove",
            height=16,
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

    @staticmethod
    def _load_one_model(model_path):
        if not model_path.is_file():
            return None, [], f"模型文件不存在：{model_path}"
        try:
            checkpoint = torch.load(model_path, map_location=DEVICE)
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
            return model, class_names, ""
        except Exception as exc:
            return None, [], f"模型加载失败：{model_path}；{exc}"

    def _load_models(self):
        self.teacher_model, self.teacher_class_names, self.teacher_error = self._load_one_model(
            TEACHER_MODEL_PATH
        )
        self.student_model, self.student_class_names, self.student_error = self._load_one_model(
            STUDENT_MODEL_PATH
        )

        teacher_status = "已加载" if self.teacher_model is not None else self.teacher_error
        student_status = "已加载" if self.student_model is not None else self.student_error
        status_lines = [f"教师模型：{teacher_status}", f"学生模型：{student_status}"]

        if self.teacher_model is not None and self.student_model is not None:
            if self.teacher_class_names != self.student_class_names:
                self.class_name_error = (
                    "教师与学生模型的 class_names 数量或顺序不一致，已禁止预测和评估。\n"
                    f"教师：{self.teacher_class_names}\n学生：{self.student_class_names}"
                )
                status_lines.append(self.class_name_error)
            else:
                status_lines.append(
                    f"class_names 校验通过，共 {len(self.teacher_class_names)} 类；设备：{DEVICE}"
                )

        if self.teacher_model is None and self.student_model is not None:
            self.mode_var.set("student")
        self.model_status_var.set("\n".join(status_lines))
        if self.class_name_error:
            self.status_var.set("模型类别配置不一致，预测和评估不可用")
        elif self.teacher_model is None and self.student_model is None:
            self.status_var.set("教师和学生模型均未加载，预测功能不可用")
        elif self.teacher_model is None or self.student_model is None:
            self.status_var.set("部分模型未加载，仅可用的单模型模式可以预测")
        else:
            self.status_var.set("模型加载完成，可进行预测或测试集评估")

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
        preview.thumbnail((760, 390), Image.Resampling.LANCZOS)
        self.preview_photo = ImageTk.PhotoImage(preview, master=self.root)
        self.preview_label.configure(image=self.preview_photo, text="")

    def _selected_models(self):
        if self.class_name_error:
            messagebox.showerror("类别配置错误", self.class_name_error, parent=self.root)
            self.status_var.set("操作已取消：class_names 不一致")
            return None
        mode = self.mode_var.get()
        if mode == "teacher":
            if self.teacher_model is None:
                messagebox.showwarning("教师模型不可用", self.teacher_error, parent=self.root)
                self.status_var.set("预测已取消：教师模型不可用")
                return None
            return self.teacher_model, None, self.teacher_class_names, "教师模型"
        if mode == "student":
            if self.student_model is None:
                messagebox.showwarning("学生模型不可用", self.student_error, parent=self.root)
                self.status_var.set("预测已取消：学生模型不可用")
                return None
            return None, self.student_model, self.student_class_names, "学生模型"
        if self.teacher_model is None or self.student_model is None:
            details = "\n".join(error for error in [self.teacher_error, self.student_error] if error)
            messagebox.showwarning("集成模型不可用", "集成模式需要教师和学生模型。\n" + details, parent=self.root)
            self.status_var.set("预测已取消：集成模型不完整")
            return None
        return self.teacher_model, self.student_model, self.teacher_class_names, "集成"

    def _predict_image(self, image, source):
        selected = self._selected_models()
        if selected is None:
            return
        teacher, student, class_names, mode_name = selected
        try:
            inputs = PREPROCESS(image).unsqueeze(0).to(DEVICE)
            with torch.inference_mode():
                if mode_name == "教师模型":
                    logits = teacher(inputs)
                elif mode_name == "学生模型":
                    logits = student(inputs)
                else:
                    teacher_logits = teacher(inputs)
                    student_logits = student(inputs)
                    logits = (teacher_logits + student_logits) / 2.0
                probabilities = torch.softmax(logits, dim=1)
                confidence, predicted = torch.max(probabilities, dim=1)
            index = int(predicted.item())
            self.result_var.set(f"预测类别：{class_names[index]}（{mode_name}）")
            self.confidence_var.set(f"Softmax 置信度：{float(confidence.item()) * 100:.2f}%")
            self.status_var.set(f"{source}使用{mode_name}预测完成")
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
                raise RuntimeError("无法打开摄像头，已尝试 CAP_DSHOW、CAP_MSMF 和默认后端。")
            self.ui_queue.put(("camera_status", f"摄像头已启动（{backend_name}）"))
            failed_reads = 0
            while not stop_event.is_set():
                success, frame = capture.read()
                if not success:
                    failed_reads += 1
                    if failed_reads >= 30:
                        raise RuntimeError("摄像头连续读取失败，请检查设备连接。")
                    stop_event.wait(0.05)
                    continue
                failed_reads = 0
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                self.ui_queue.put(("camera_frame", rgb_frame))
                stop_event.wait(0.03)
        except Exception as exc:
            if not stop_event.is_set():
                self.ui_queue.put(("camera_error", str(exc)))
        finally:
            if capture is not None:
                capture.release()
            self.ui_queue.put(("camera_finished", "摄像头已关闭并释放资源"))

    def _capture_and_predict(self):
        if not self.camera_active or self.latest_frame is None:
            messagebox.showwarning("无摄像头画面", "请先打开摄像头并等待实时画面。", parent=self.root)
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

    def _start_evaluation(self):
        if self.class_name_error:
            messagebox.showerror("类别配置错误", self.class_name_error, parent=self.root)
            return
        if self.teacher_model is None or self.student_model is None:
            details = "\n".join(error for error in [self.teacher_error, self.student_error] if error)
            messagebox.showwarning("模型不完整", "测试集评估需要教师和学生模型。\n" + details, parent=self.root)
            self.status_var.set("评估已取消：模型不完整")
            return
        if self.evaluation_thread is not None:
            self.status_var.set("测试集评估正在运行或结束，请勿重复启动")
            return
        if not TEST_DATA_DIR.is_dir():
            messagebox.showwarning("测试集不存在", f"未找到目录：{TEST_DATA_DIR}", parent=self.root)
            self.status_var.set("评估已取消：测试集目录不存在")
            return

        self.evaluation_stop_event = threading.Event()
        self.evaluation_thread = threading.Thread(
            target=self._evaluation_worker,
            args=(
                self.evaluation_stop_event,
                self.teacher_model,
                self.student_model,
                list(self.teacher_class_names),
            ),
            name="test-set-evaluation",
            daemon=True,
        )
        self.evaluation_button.state(["disabled"])
        self.evaluation_thread.start()
        self.status_var.set("测试集评估正在后台运行，界面可继续操作...")

    def _evaluation_worker(self, stop_event, teacher, student, class_names):
        try:
            dataset = datasets.ImageFolder(root=str(TEST_DATA_DIR), transform=PREPROCESS)
            if not dataset.samples:
                raise ValueError("测试集为空。")
            model_index_by_name = {name: index for index, name in enumerate(class_names)}
            missing_names = [name for name in dataset.classes if name not in model_index_by_name]
            if missing_names:
                raise ValueError(f"测试集类别不在模型 class_names 中：{missing_names}")
            target_mapping = {
                dataset.class_to_idx[name]: model_index_by_name[name]
                for name in dataset.classes
            }
            loader = DataLoader(dataset, batch_size=32, shuffle=False, num_workers=0)

            teacher_correct = 0
            student_correct = 0
            ensemble_correct = 0
            total = 0
            with torch.inference_mode():
                for images, dataset_targets in loader:
                    if stop_event.is_set():
                        return
                    mapped_targets = [target_mapping[int(target)] for target in dataset_targets]
                    targets = torch.tensor(mapped_targets, dtype=torch.long, device=DEVICE)
                    images = images.to(DEVICE)
                    teacher_logits = teacher(images)
                    student_logits = student(images)
                    ensemble_logits = (teacher_logits + student_logits) / 2.0
                    teacher_correct += (teacher_logits.argmax(dim=1) == targets).sum().item()
                    student_correct += (student_logits.argmax(dim=1) == targets).sum().item()
                    ensemble_correct += (ensemble_logits.argmax(dim=1) == targets).sum().item()
                    total += targets.size(0)
            if total == 0:
                raise ValueError("测试集没有可评估样本。")
            results = {
                "total": total,
                "teacher": teacher_correct / total * 100.0,
                "student": student_correct / total * 100.0,
                "ensemble": ensemble_correct / total * 100.0,
            }
            if not stop_event.is_set():
                self.ui_queue.put(("evaluation_done", results))
        except Exception as exc:
            if not stop_event.is_set():
                self.ui_queue.put(("evaluation_error", f"测试集评估失败：{exc}"))
        finally:
            self.ui_queue.put(("evaluation_finished", None))

    def _process_ui_queue(self):
        if self.closing:
            return
        newest_frame = None
        try:
            while True:
                event, data = self.ui_queue.get_nowait()
                if event == "camera_frame":
                    if self.camera_active:
                        newest_frame = data
                elif event == "camera_status":
                    self.status_var.set(data)
                elif event == "camera_error":
                    self.status_var.set(data)
                    messagebox.showerror("摄像头错误", data, parent=self.root)
                elif event == "camera_finished":
                    self.camera_thread = None
                    self.camera_active = False
                    self.latest_frame = None
                    self.status_var.set(data)
                elif event == "evaluation_done":
                    self.status_var.set(f"测试集评估完成，共 {data['total']} 个样本")
                    report = (
                        f"测试样本数：{data['total']}\n\n"
                        f"教师模型准确率：{data['teacher']:.2f}%\n"
                        f"学生模型准确率：{data['student']:.2f}%\n"
                        f"集成模型准确率：{data['ensemble']:.2f}%"
                    )
                    messagebox.showinfo("测试集评估结果", report, parent=self.root)
                elif event == "evaluation_error":
                    self.status_var.set(data)
                    messagebox.showerror("评估错误", data, parent=self.root)
                elif event == "evaluation_finished":
                    self.evaluation_thread = None
                    self.evaluation_button.state(["!disabled"])
        except queue.Empty:
            pass

        if newest_frame is not None:
            self.latest_frame = newest_frame
            if self.display_mode == "camera":
                self._show_preview(Image.fromarray(newest_frame))
        self.ui_after_id = self.root.after(50, self._process_ui_queue)

    def _on_closing(self):
        if self.closing:
            return
        self.closing = True
        self.camera_active = False
        self.latest_frame = None
        if self.camera_stop_event is not None:
            self.camera_stop_event.set()
        if self.evaluation_stop_event is not None:
            self.evaluation_stop_event.set()
        if self.ui_after_id is not None:
            try:
                self.root.after_cancel(self.ui_after_id)
            except tk.TclError:
                pass
        if self.camera_thread is not None and self.camera_thread.is_alive():
            self.camera_thread.join(timeout=2.0)
        if self.evaluation_thread is not None and self.evaluation_thread.is_alive():
            self.evaluation_thread.join(timeout=2.0)
        self.camera_thread = None
        self.evaluation_thread = None
        self.root.destroy()


def main():
    root = tk.Tk()
    root.withdraw()
    login = LoginDialog(root)
    root.wait_window(login)
    if not login.authenticated:
        root.destroy()
        return
    DistillationPredictorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

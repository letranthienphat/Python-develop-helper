import os
import re
import ast
import gc
import shutil
import subprocess
import sys
import threading
import time
import json
import hashlib
import importlib
import pkgutil
import builtins
from io import BytesIO
from tkinter import (
    Button, Label, Entry, Text, Tk, Toplevel, TOP, X, BOTH, LEFT, RIGHT, END, 
    Scrollbar, Y, Frame, messagebox, filedialog, ttk, StringVar, Checkbutton, BooleanVar
)

# =====================================================================
# THÔNG TIN PHIÊN BẢN
# =====================================================================
VERSION = "3.4.0"
APP_NAME = "Python Developer Helper - Auto Install & Fix"
AUTHOR_EMAIL = "tranthienphatle@gmail.com"

# =====================================================================
# KIỂM TRA THƯ VIỆN
# =====================================================================
def check_and_report_missing_libs():
    required_modules = {
        "psutil": "psutil",
        "PyInstaller": "pyinstaller",
        "ctransformers": "ctransformers"
    }
    
    missing = []
    installed_modules = set(sys.builtin_module_names)
    
    try:
        for module in pkgutil.iter_modules():
            installed_modules.add(module.name)
    except Exception:
        pass
    
    for mod_name, pkg_name in required_modules.items():
        try:
            importlib.import_module(mod_name)
        except ImportError:
            missing.append((mod_name, pkg_name))
        except Exception:
            missing.append((mod_name, pkg_name))
    
    if missing:
        print("\n" + "="*70)
        print("⚠️  CÁC THƯ VIỆN CÒN THIẾU:")
        print("="*70)
        for mod_name, pkg_name in missing:
            print(f"  • {mod_name} (cài đặt: pip install {pkg_name})")
        print("="*70 + "\n")
    else:
        print("[System] Tất cả thư viện cần thiết đã được cài đặt.")
    
    return missing

missing_libs = check_and_report_missing_libs()

# =====================================================================
# IMPORT CÁC THƯ VIỆN
# =====================================================================

try:
    import psutil
except ImportError:
    psutil = None

CTRANSFORMERS_AVAILABLE = False
try:
    from ctransformers import AutoModelForCausalLM
    CTRANSFORMERS_AVAILABLE = True
    print("[System] ctransformers đã sẵn sàng!")
except ImportError:
    print("[System] ctransformers chưa được cài đặt.")
except Exception as e:
    print(f"[System] Lỗi ctransformers: {e}")

# =====================================================================
# HỆ THỐNG QUẢN LÝ THƯ VIỆN - CÓ CHỌN FILE/THƯ MỤC
# =====================================================================
class LibraryManager:
    @staticmethod
    def get_all_installed_libraries():
        libraries = []
        try:
            for module in pkgutil.iter_modules(): libraries.append(module.name)
        except Exception: pass
        libraries.extend([m for m in dir(builtins) if not m.startswith('_')])
        return sorted(list(set(libraries)))
    
    @staticmethod
    def scan_imports(code):
        imports = set()
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name.split('.')[0])
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.add(node.module.split('.')[0])
        except Exception:
            pattern = r'^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w\s,]+))'
            for line in code.split('\n'):
                match = re.match(pattern, line)
                if match:
                    if match.group(1): imports.add(match.group(1).split('.')[0])
                    elif match.group(2):
                        for imp in match.group(2).split(','):
                            imports.add(imp.strip().split('.')[0])
        return sorted(list(imports))
    
    @staticmethod
    def detect_missing_libraries(code):
        imports = LibraryManager.scan_imports(code)
        installed = LibraryManager.get_all_installed_libraries()
        missing = []
        for imp in imports:
            if imp not in installed and imp not in sys.builtin_module_names:
                missing.append(imp)
        return missing

    @staticmethod
    def scan_file(file_path):
        """Quét một file Python để tìm thư viện thiếu"""
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                code = f.read()
            return LibraryManager.detect_missing_libraries(code)
        except Exception as e:
            return {"error": str(e)}

    @staticmethod
    def scan_directory(dir_path):
        """Quét toàn bộ thư mục Python để tìm thư viện thiếu"""
        all_missing = {}
        count = 0
        for root, _, files in os.walk(dir_path):
            for file in files:
                if file.endswith(".py") and not file.endswith(".bak"):
                    file_path = os.path.join(root, file)
                    missing = LibraryManager.scan_file(file_path)
                    if missing and isinstance(missing, list):
                        all_missing[file_path] = missing
                        count += 1
        return all_missing, count

    @staticmethod
    def auto_install_missing_libraries(code, callback=None):
        missing = LibraryManager.detect_missing_libraries(code)
        if not missing:
            return {"success": True, "message": "Tất cả thư viện đã được cài đặt.", "installed": [], "failed": []}
        
        pypi_mapping = {
            "PIL": "Pillow",
            "cv2": "opencv-python",
            "bs4": "beautifulsoup4",
            "sklearn": "scikit-learn",
            "yaml": "pyyaml",
            "ctransformers": "ctransformers",
            "psutil": "psutil",
            "PyInstaller": "pyinstaller",
            "llama_cpp": "llama-cpp-python",
            "pandas": "pandas",
            "numpy": "numpy",
            "matplotlib": "matplotlib",
            "seaborn": "seaborn",
            "requests": "requests",
            "flask": "flask",
            "django": "django",
            "sqlalchemy": "sqlalchemy",
            "pytest": "pytest"
        }
        
        installed, failed = [], []
        for lib in missing:
            pkg = pypi_mapping.get(lib, lib)
            try:
                if callback:
                    callback(f"📦 Đang cài: {pkg}...")
                subprocess.run([sys.executable, "-m", "pip", "install", pkg], 
                             capture_output=True, check=True, timeout=180)
                installed.append(lib)
                if callback:
                    callback(f"✅ Đã cài: {pkg}")
            except Exception as e:
                failed.append(lib)
                if callback:
                    callback(f"❌ Lỗi cài {pkg}: {e}")
        
        return {
            "success": len(failed) == 0,
            "installed": installed,
            "failed": failed,
            "message": f"Đã cài: {len(installed)} thành công, {len(failed)} thất bại."
        }

# =====================================================================
# AI ENGINE
# =====================================================================
class LocalAIEngine:
    _model_instance = None
    _current_model_path = None
    _available = CTRANSFORMERS_AVAILABLE

    @staticmethod
    def is_available():
        return LocalAIEngine._available

    @staticmethod
    def find_local_models(directory=None):
        if directory is None:
            directory = os.path.dirname(os.path.abspath(sys.argv[0]))
        gguf_files = []
        for root, _, files in os.walk(directory):
            for f in files:
                if f.lower().endswith('.gguf'):
                    gguf_files.append(os.path.join(root, f))
        return gguf_files

    @staticmethod
    def detect_model_type(model_path):
        model_name = os.path.basename(model_path).lower()
        if "llama" in model_name:
            return "llama"
        elif "mistral" in model_name:
            return "mistral"
        elif "gpt" in model_name:
            return "gpt2"
        elif "phi" in model_name:
            return "phi"
        elif "qwen" in model_name:
            return "qwen"
        elif "gemma" in model_name:
            return "gemma"
        else:
            return "llama"

    @classmethod
    def unload_model(cls):
        if cls._model_instance is not None:
            try:
                del cls._model_instance
            except:
                pass
            cls._model_instance = None
            cls._current_model_path = None
            gc.collect()

    @classmethod
    def load_model(cls, model_path):
        if not cls._available:
            return None
            
        if cls._current_model_path == model_path and cls._model_instance is not None:
            return cls._model_instance

        cls.unload_model()

        try:
            from ctransformers import AutoModelForCausalLM
            model_type = cls.detect_model_type(model_path)
            print(f"[AI] Nạp: {os.path.basename(model_path)} (type: {model_type})")
            cls._model_instance = AutoModelForCausalLM.from_pretrained(
                model_path, model_type=model_type, context_length=4096, gpu_layers=0
            )
            cls._current_model_path = model_path
            return cls._model_instance
        except Exception as e:
            print(f"[AI] Lỗi: {e}")
            return None

    @classmethod
    def generate_fix(cls, model_path, code):
        if not cls._available:
            return None, "ctransformers không khả dụng.", "NOT_AVAILABLE"
            
        llm = cls.load_model(model_path)
        if not llm:
            return None, "Không thể nạp mô hình.", "LOAD_FAILED"

        prompt = (
            "Bạn là chuyên gia Python. Sửa lỗi code sau:\n\n"
            f"```python\n{code}\n```\n\n"
            "Trả về code đã sửa trong cặp thẻ:\n"
            "---CODE_START---\n"
            "<code đã sửa>\n"
            "---CODE_END---"
        )

        try:
            response = llm(prompt, max_new_tokens=2048, temperature=0.1)
            raw_response = response.strip()

            code_match = re.search(r'---CODE_START---(.*?)---CODE_END---', raw_response, re.DOTALL)
            fixed_code = code_match.group(1).strip() if code_match else None

            if not fixed_code:
                md_match = re.search(r'```(?:python)?\n(.*?)```', raw_response, re.DOTALL)
                fixed_code = md_match.group(1).strip() if md_match else None

            return fixed_code, "", "OK" if fixed_code else "NO_CODE"
        except Exception as e:
            return None, "", str(e)
        finally:
            cls.unload_model()

# =====================================================================
# SAFE MODE & ROLLBACK
# =====================================================================
SAFE_MODE_FILE = "safe_mode.json"
BACKUP_DIR = "backups"

class SafeModeManager:
    @staticmethod
    def get_safe_mode_path():
        return os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), SAFE_MODE_FILE)
    
    @staticmethod
    def get_backup_dir():
        return os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), BACKUP_DIR)
    
    @staticmethod
    def save_safe_state(version, file_hash, timestamp=None):
        if timestamp is None: timestamp = time.time()
        state = {"version": version, "file_hash": file_hash, "timestamp": timestamp, "backup_file": None}
        backup_dir = SafeModeManager.get_backup_dir()
        os.makedirs(backup_dir, exist_ok=True)
        current_file = os.path.abspath(sys.argv[0])
        backup_file = os.path.join(backup_dir, f"backup_{int(timestamp)}_{version}.py")
        
        try:
            shutil.copy2(current_file, backup_file)
            state["backup_file"] = backup_file
        except Exception as e:
            print(f"[SafeMode] Không thể tạo backup: {e}")
        
        try:
            with open(SafeModeManager.get_safe_mode_path(), "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            return True
        except Exception as e:
            print(f"[SafeMode] Không thể lưu trạng thái: {e}")
            return False
    
    @staticmethod
    def load_safe_state():
        try:
            with open(SafeModeManager.get_safe_mode_path(), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception: return None
    
    @staticmethod
    def check_file_integrity():
        current_file = os.path.abspath(sys.argv[0])
        try:
            with open(current_file, "rb") as f:
                current_hash = hashlib.sha256(f.read()).hexdigest()
            state = SafeModeManager.load_safe_state()
            if state and state.get("file_hash") == current_hash:
                return True, "OK"
            return False, "File đã bị chỉnh sửa hoặc bị hỏng."
        except Exception as e:
            return False, f"Lỗi đọc file: {e}"

    @staticmethod
    def rollback_to_safe_version():
        state = SafeModeManager.load_safe_state()
        if not state or not state.get("backup_file"):
            return False, "Không tìm thấy bản backup hợp lệ!"
        
        backup_file = state["backup_file"]
        if not os.path.exists(backup_file):
            return False, f"File backup không tồn tại: {backup_file}"
        
        current_file = os.path.abspath(sys.argv[0])
        try:
            with open(backup_file, "r", encoding="utf-8") as f:
                backup_content = f.read()
            ast.parse(backup_content)
            
            shutil.copy2(current_file, current_file + ".pre_rollback.bak")
            with open(current_file, "w", encoding="utf-8") as f:
                f.write(backup_content)
            
            state["file_hash"] = hashlib.sha256(backup_content.encode()).hexdigest()
            state["timestamp"] = time.time()
            with open(SafeModeManager.get_safe_mode_path(), "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            return True, f"Rollback thành công về phiên bản {state.get('version', 'unknown')}"
        except Exception as e:
            return False, f"Lỗi rollback: {e}"

    @staticmethod
    def create_first_safe_state():
        if SafeModeManager.load_safe_state(): return True
        current_file = os.path.abspath(sys.argv[0])
        try:
            with open(current_file, "rb") as f:
                file_hash = hashlib.sha256(f.read()).hexdigest()
            return SafeModeManager.save_safe_state(VERSION, file_hash)
        except Exception: return False

# =====================================================================
# MULTI STAGE OPTIMIZER
# =====================================================================
class MultiStageOptimizer:
    @staticmethod
    def basic_fix(code):
        lines = code.splitlines(keepends=True)
        fixed_lines = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                fixed_lines.append(line)
                continue
            if stripped.startswith(("if ", "elif ", "else", "for ", "while ", "def ", "class ", "try", "except")):
                if not stripped.endswith(":") and not stripped.endswith("\\"):
                    line = line.rstrip("\r\n") + ":\n"
            if stripped.startswith("print ") and not stripped.startswith("print("):
                content = stripped[6:].strip()
                indent = line[:len(line) - len(line.lstrip())]
                line = f'{indent}print({content})\n'
            fixed_lines.append(line)
        return "".join(fixed_lines)

class CodeAnalyzer:
    @staticmethod
    def analyze_code(code):
        stats = {"lines": len(code.splitlines()), "functions": 0, "classes": 0, "imports": 0, "issues": []}
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef): stats["functions"] += 1
                elif isinstance(node, ast.ClassDef): stats["classes"] += 1
                elif isinstance(node, (ast.Import, ast.ImportFrom)): stats["imports"] += 1
        except Exception as e:
            stats["issues"].append(f"Lỗi cú pháp AST: {e}")
        return stats

# =====================================================================
# GIAO DIỆN CHÍNH (GUI)
# =====================================================================
class PythonDeveloperToolGUI:
    def __init__(self, root):
        self.root = root
        self.is_aborted = False
        self.current_thread = None
        self.gguf_directory = os.path.dirname(os.path.abspath(sys.argv[0]))
        
        if not self.handle_corruption_check():
            sys.exit(1)
        
        self.init_ui()
        self.refresh_gguf_list()
        
        if not LocalAIEngine.is_available():
            self.log("⚠️ ctransformers không khả dụng. Cài: pip install ctransformers")
        if missing_libs:
            self.log(f"⚠️ Có {len(missing_libs)} thư viện còn thiếu.")

    def handle_corruption_check(self):
        try:
            SafeModeManager.create_first_safe_state()
            is_valid, msg = SafeModeManager.check_file_integrity()
            if not is_valid:
                if messagebox.askyesno("⚠️ CẢNH BÁO", f"{msg}\nBạn có muốn Rollback?"):
                    success, result = SafeModeManager.rollback_to_safe_version()
                    if success:
                        messagebox.showinfo("Thành công", "Đã Rollback thành công!")
                        self.restart_application()
                        return False
            return True
        except Exception: return True
    
    def restart_application(self):
        python = sys.executable
        os.execl(python, python, *sys.argv)

    def init_ui(self):
        self.root.title(f"{APP_NAME} - v{VERSION}")
        try:
            if os.name == 'nt': self.root.state('zoomed')
            else: self.root.wm_attributes('-zoomed', True)
        except Exception: self.root.geometry("1100x750")
            
        self.root.minsize(1000, 700)
        
        title_frame = Frame(self.root, bg="#2c3e50")
        title_frame.pack(fill=X)
        Label(title_frame, text=f"{APP_NAME} (v{VERSION})", font=("Segoe UI", 14, "bold"), fg="white", bg="#2c3e50", pady=10).pack(side=LEFT, padx=15)

        main_frame = Frame(self.root)
        main_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)
        
        self.left_menu = Frame(main_frame, width=240, bg="#ecf0f1", padx=5, pady=5)
        self.left_menu.pack(side=LEFT, fill=Y)
        self.left_menu.pack_propagate(False)
        
        self.right_content = Frame(main_frame, bg="white", padx=10, pady=5)
        self.right_content.pack(side=RIGHT, fill=BOTH, expand=True)
        
        Label(self.left_menu, text="DANH MỤC CHỨC NĂNG", font=("Segoe UI", 10, "bold"), bg="#ecf0f1", fg="#2c3e50", pady=5).pack(fill=X)
        btn_style = {"font": ("Segoe UI", 10), "bg": "#34495e", "fg": "white", "activebackground": "#2c3e50", "activeforeground": "white", "pady": 8, "bd": 0, "cursor": "hand2"}
        
        Button(self.left_menu, text="1. Đóng gói EXE", command=self.show_build_exe, **btn_style).pack(fill=X, pady=4)
        Button(self.left_menu, text="2. Quét & Cài thư viện", command=self.show_scan_install, **btn_style).pack(fill=X, pady=4)
        Button(self.left_menu, text="3. Sửa & Phục hồi File", command=self.show_fix_code, **btn_style).pack(fill=X, pady=4)
        Button(self.left_menu, text="4. Sửa Code bằng AI", command=self.show_paste_code_fixer, **btn_style).pack(fill=X, pady=4)
        Button(self.left_menu, text="5. Thông tin", command=self.show_about_software, **btn_style).pack(fill=X, pady=4)
        
        Button(self.left_menu, text="🔄 Rollback", font=("Segoe UI", 10, "bold"), bg="#e67e22", fg="white", bd=0, pady=6, command=self.manual_rollback).pack(fill=X, pady=4)
        
        Label(self.left_menu, bg="#ecf0f1").pack(fill=BOTH, expand=True)
        
        self.btn_abort = Button(self.left_menu, text="🛑 DỪNG KHẨN CẤP", font=("Segoe UI", 10, "bold"), bg="#7f8c8d", fg="white", bd=0, pady=8, command=self.trigger_emergency_stop, state="disabled")
        self.btn_abort.pack(fill=X, pady=10)
        
        log_frame = Frame(self.root, padx=10, pady=5)
        log_frame.pack(fill=X, side=TOP)
        Label(log_frame, text="📋 Nhật ký hoạt động:", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        
        self.log_text = Text(log_frame, height=6, font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4")
        scrollbar = Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        self.log_text.pack(fill=BOTH, expand=True)
        
        self.show_welcome()

    def log(self, message):
        self.log_text.insert(END, f"[{time.strftime('%H:%M:%S')}] {message}\n")
        self.log_text.see(END)

    def start_task_thread(self, target_func, *args):
        self.is_aborted = False
        self.btn_abort.config(state="normal", bg="#e74c3c")
        self.current_thread = threading.Thread(target=target_func, args=args, daemon=True)
        self.current_thread.start()

    def end_task_status(self):
        self.btn_abort.config(state="disabled", bg="#7f8c8d")

    def trigger_emergency_stop(self):
        self.is_aborted = True
        self.log("⚠️ Người dùng đã kích hoạt Dừng Khẩn Cấp!")
        self.btn_abort.config(state="disabled")

    def clear_right_content(self):
        for widget in self.right_content.winfo_children(): widget.destroy()

    def show_welcome(self):
        self.clear_right_content()
        Label(self.right_content, text=f"Chào mừng đến với {APP_NAME}!\nHãy chọn chức năng bên trái.", font=("Segoe UI", 12), bg="white", fg="#555", pady=50).pack(fill=BOTH, expand=True)

    def manual_rollback(self):
        state = SafeModeManager.load_safe_state()
        if not state:
            messagebox.showwarning("Cảnh báo", "Không tìm thấy bản lưu sao lưu!")
            return
        if messagebox.askyesno("Xác nhận", f"Rollback về bản {state.get('version')}?"):
            success, result = SafeModeManager.rollback_to_safe_version()
            if success:
                messagebox.showinfo("Thành công", result)
                self.restart_application()
            else:
                messagebox.showerror("Lỗi", result)

    def show_explanation_popup(self, file_path, explanation_text):
        popup = Toplevel(self.root)
        popup.title(f"🔍 BÁO CÁO - {os.path.basename(file_path)}")
        popup.geometry("750x550")
        popup.transient(self.root)
        
        top_frame = Frame(popup, bg="#27ae60", padx=10, pady=8)
        top_frame.pack(fill=X)
        Label(top_frame, text=f"📄 File: {os.path.basename(file_path)}", font=("Segoe UI", 11, "bold"), fg="white", bg="#27ae60").pack(anchor="w")

        content_frame = Frame(popup, padx=10, pady=10)
        content_frame.pack(fill=BOTH, expand=True)
        
        Label(content_frame, text="Chi tiết:", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 5))
        
        txt_exp = Text(content_frame, font=("Segoe UI", 10), bg="#f8f9fa", fg="#2c3e50", wrap="word", bd=1, relief="solid")
        scr = Scrollbar(content_frame, command=txt_exp.yview)
        txt_exp.configure(yscrollcommand=scr.set)
        scr.pack(side=RIGHT, fill=Y)
        txt_exp.pack(fill=BOTH, expand=True)
        
        txt_exp.insert(END, explanation_text if explanation_text else "Không có chi tiết.")
        txt_exp.config(state="disabled")
        
        Button(popup, text="Đóng", font=("Segoe UI", 10, "bold"), bg="#34495e", fg="white", bd=0, pady=6, command=popup.destroy).pack(pady=10)

    # =====================================================================
    # CHỨC NĂNG 1: ĐÓNG GÓI EXE
    # =====================================================================
    def show_build_exe(self):
        self.clear_right_content()
        Label(self.right_content, text="ĐÓNG GÓI ỨNG DỤNG PYTHON SANG EXE", font=("Segoe UI", 13, "bold"), bg="white", fg="#2c3e50").pack(anchor="w", pady=10)
        
        frame = Frame(self.right_content, bg="white")
        frame.pack(fill=X, pady=5)
        
        Label(frame, text="File Script (.py):", font=("Segoe UI", 10, "bold"), bg="white").grid(row=0, column=0, sticky="w", pady=5)
        self.exe_script_path = StringVar()
        Entry(frame, textvariable=self.exe_script_path, width=60, font=("Segoe UI", 10)).grid(row=0, column=1, padx=5, pady=5)
        Button(frame, text="Chọn file...", command=lambda: self.exe_script_path.set(filedialog.askopenfilename(filetypes=[("Python Files", "*.py")])), bg="#34495e", fg="white", bd=0, padx=10).grid(row=0, column=2)

        self.exe_onefile = BooleanVar(value=True)
        Checkbutton(frame, text="Đóng gói 1 file (--onefile)", variable=self.exe_onefile, bg="white", font=("Segoe UI", 10)).grid(row=1, column=1, sticky="w", pady=5)
        
        self.exe_noconsole = BooleanVar(value=False)
        Checkbutton(frame, text="Ẩn Console (--noconsole)", variable=self.exe_noconsole, bg="white", font=("Segoe UI", 10)).grid(row=2, column=1, sticky="w", pady=5)

        Button(self.right_content, text="🚀 BẮT ĐẦU ĐÓNG GÓI", font=("Segoe UI", 11, "bold"), bg="#27ae60", fg="white", bd=0, pady=10, command=self.run_build_exe).pack(fill=X, pady=20)

    def run_build_exe(self):
        script = self.exe_script_path.get().strip()
        if not os.path.exists(script):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn file .py hợp lệ!")
            return
        
        cmd = [sys.executable, "-m", "PyInstaller", script]
        if self.exe_onefile.get(): cmd.append("--onefile")
        if self.exe_noconsole.get(): cmd.append("--noconsole")
        
        self.start_task_thread(self.execute_build_exe, cmd)

    def execute_build_exe(self, cmd):
        try:
            self.log(f"Bắt đầu đóng gói: {' '.join(cmd)}")
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
            for line in proc.stdout:
                if self.is_aborted:
                    proc.terminate()
                    self.log("🛑 Đã ngắt!")
                    return
                self.log(line.strip())
            proc.wait()
            if proc.returncode == 0:
                self.log("🎉 ĐÓNG GÓI EXE THÀNH CÔNG!")
                messagebox.showinfo("Thành công", "Đã đóng gói EXE thành công!")
            else:
                self.log("❌ Đóng gói gặp lỗi!")
        except Exception as e:
            self.log(f"Lỗi: {e}")
        finally:
            self.end_task_status()

    # =====================================================================
    # CHỨC NĂNG 2: QUÉT & CÀI THƯ VIỆN - CHỌN FILE/THƯ MỤC
    # =====================================================================
    def show_scan_install(self):
        self.clear_right_content()
        Label(self.right_content, text="🔍 QUÉT & CÀI TỰ ĐỘNG THƯ VIỆN", font=("Segoe UI", 13, "bold"), bg="white", fg="#2c3e50").pack(anchor="w", pady=10)
        
        # Khu vực chọn file/thư mục
        select_frame = Frame(self.right_content, bg="#f8f9fa", bd=1, relief="solid", padx=8, pady=8)
        select_frame.pack(fill=X, pady=5)
        
        Label(select_frame, text="📂 Chọn file hoặc thư mục để quét:", font=("Segoe UI", 10, "bold"), bg="#f8f9fa").pack(anchor="w")
        
        # Chọn file
        file_frame = Frame(select_frame, bg="#f8f9fa")
        file_frame.pack(fill=X, pady=2)
        Button(file_frame, text="📁 Chọn File (.py)", font=("Segoe UI", 9), bg="#2980b9", fg="white", bd=0, padx=10, command=self.scan_single_file).pack(side=LEFT, padx=2)
        Button(file_frame, text="📂 Chọn Thư mục", font=("Segoe UI", 9), bg="#2980b9", fg="white", bd=0, padx=10, command=self.scan_directory).pack(side=LEFT, padx=2)
        Button(file_frame, text="🧹 Xóa kết quả", font=("Segoe UI", 9), bg="#e67e22", fg="white", bd=0, padx=10, command=self.clear_scan_results).pack(side=LEFT, padx=2)
        
        # Hiển thị đường dẫn đã chọn
        self.scan_path_label = Label(select_frame, text="📌 Chưa chọn file/thư mục", font=("Segoe UI", 9), bg="#f8f9fa", fg="#7f8c8d")
        self.scan_path_label.pack(anchor="w", pady=2)
        
        # Kết quả quét
        result_frame = Frame(self.right_content, bg="white")
        result_frame.pack(fill=BOTH, expand=True, pady=5)
        
        Label(result_frame, text="📋 Kết quả quét:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        
        # Frame chứa Text và Scrollbar
        text_frame = Frame(result_frame, bg="white")
        text_frame.pack(fill=BOTH, expand=True)
        
        self.scan_result_text = Text(text_frame, font=("Consolas", 9), bg="#fafafa", fg="#2c3e50", bd=1, relief="solid")
        scrollbar = Scrollbar(text_frame, command=self.scan_result_text.yview)
        self.scan_result_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        self.scan_result_text.pack(side=LEFT, fill=BOTH, expand=True)
        
        # Nút cài đặt
        btn_frame = Frame(self.right_content, bg="white")
        btn_frame.pack(fill=X, pady=5)
        
        Button(btn_frame, text="⚡ CÀI TẤT CẢ THƯ VIỆN THIẾU", font=("Segoe UI", 11, "bold"), bg="#27ae60", fg="white", bd=0, pady=8, command=self.install_all_from_scan).pack(side=LEFT, expand=True, fill=X, padx=2)
        Button(btn_frame, text="📦 CÀI CHỌN LỌC", font=("Segoe UI", 11, "bold"), bg="#2980b9", fg="white", bd=0, pady=8, command=self.install_selected_from_scan).pack(side=LEFT, expand=True, fill=X, padx=2)
        
        # Biến lưu kết quả quét
        self.scan_results = {}  # {file_path: [missing_libs]}
        self.scan_total_files = 0

    def scan_single_file(self):
        """Quét một file Python"""
        file_path = filedialog.askopenfilename(title="Chọn file Python", filetypes=[("Python Files", "*.py")])
        if not file_path:
            return
        
        self.scan_path_label.config(text=f"📌 File: {file_path}", fg="#2c3e50")
        self.log(f"🔍 Đang quét file: {os.path.basename(file_path)}")
        
        missing = LibraryManager.scan_file(file_path)
        if isinstance(missing, dict) and "error" in missing:
            self.scan_result_text.insert(END, f"❌ Lỗi đọc file: {missing['error']}\n")
            self.log(f"❌ Lỗi đọc file: {missing['error']}")
            return
        
        self.scan_results = {file_path: missing}
        self.scan_total_files = 1
        self.display_scan_results()

    def scan_directory(self):
        """Quét một thư mục Python"""
        dir_path = filedialog.askdirectory(title="Chọn thư mục chứa file Python")
        if not dir_path:
            return
        
        self.scan_path_label.config(text=f"📌 Thư mục: {dir_path}", fg="#2c3e50")
        self.log(f"🔍 Đang quét thư mục: {dir_path}")
        self.scan_result_text.delete("1.0", END)
        self.scan_result_text.insert(END, f"🔄 Đang quét thư mục: {dir_path}\n\n")
        self.root.update()
        
        # Quét
        results, count = LibraryManager.scan_directory(dir_path)
        self.scan_results = results
        self.scan_total_files = count
        
        self.display_scan_results()

    def clear_scan_results(self):
        """Xóa kết quả quét"""
        self.scan_result_text.delete("1.0", END)
        self.scan_results = {}
        self.scan_total_files = 0
        self.scan_path_label.config(text="📌 Chưa chọn file/thư mục", fg="#7f8c8d")
        self.log("🧹 Đã xóa kết quả quét")

    def display_scan_results(self):
        """Hiển thị kết quả quét"""
        self.scan_result_text.delete("1.0", END)
        
        if not self.scan_results:
            self.scan_result_text.insert(END, "✅ Không có file nào được quét.\n")
            return
        
        total_missing = set()
        self.scan_result_text.insert(END, f"📊 Đã quét {self.scan_total_files} file Python\n")
        self.scan_result_text.insert(END, "="*60 + "\n\n")
        
        for file_path, missing in self.scan_results.items():
            file_name = os.path.basename(file_path)
            if missing:
                self.scan_result_text.insert(END, f"📄 {file_name}:\n")
                for lib in missing:
                    self.scan_result_text.insert(END, f"   ⚠️ {lib}\n")
                    total_missing.add(lib)
                self.scan_result_text.insert(END, "\n")
            else:
                self.scan_result_text.insert(END, f"✅ {file_name}: Tất cả thư viện đã có\n")
        
        self.scan_result_text.insert(END, "="*60 + "\n")
        if total_missing:
            self.scan_result_text.insert(END, f"⚠️ TỔNG THƯ VIỆN THIẾU ({len(total_missing)}):\n")
            for lib in sorted(total_missing):
                self.scan_result_text.insert(END, f"   • {lib}\n")
            self.scan_result_text.insert(END, "\n💡 Bấm 'CÀI TẤT CẢ' để cài đặt.\n")
        else:
            self.scan_result_text.insert(END, "✅ TẤT CẢ THƯ VIỆN ĐÃ ĐƯỢC CÀI ĐẶT!\n")
        
        self.log(f"✅ Quét xong: {self.scan_total_files} file, {len(total_missing)} thư viện thiếu")

    def install_all_from_scan(self):
        """Cài đặt tất cả thư viện thiếu từ kết quả quét"""
        if not self.scan_results:
            messagebox.showwarning("Cảnh báo", "Vui lòng quét file/thư mục trước!")
            return
        
        # Lấy tất cả thư viện thiếu
        all_missing = set()
        for missing in self.scan_results.values():
            if isinstance(missing, list):
                all_missing.update(missing)
        
        if not all_missing:
            messagebox.showinfo("Thông báo", "Không có thư viện nào cần cài!")
            return
        
        self.start_task_thread(self.execute_install_all, all_missing)

    def execute_install_all(self, all_missing):
        try:
            self.log(f"📦 Bắt đầu cài {len(all_missing)} thư viện...")
            self.scan_result_text.insert(END, f"\n📦 Đang cài {len(all_missing)} thư viện...\n")
            self.root.update()
            
            # Tạo code giả để dùng auto_install
            code = "\n".join([f"import {lib}" for lib in all_missing])
            result = LibraryManager.auto_install_missing_libraries(code, callback=lambda m: self.log(m))
            
            self.log(result["message"])
            self.scan_result_text.insert(END, f"\n{result['message']}\n")
            if result["installed"]:
                self.scan_result_text.insert(END, f"✅ Đã cài: {', '.join(result['installed'])}\n")
            if result["failed"]:
                self.scan_result_text.insert(END, f"❌ Lỗi cài: {', '.join(result['failed'])}\n")
            self.scan_result_text.see(END)
            
            messagebox.showinfo("Thông báo", result["message"])
        except Exception as e:
            self.log(f"Lỗi: {e}")
        finally:
            self.end_task_status()

    def install_selected_from_scan(self):
        """Cài đặt thư viện được chọn từ danh sách"""
        # Lấy text được chọn từ kết quả quét
        try:
            selected = self.scan_result_text.get("sel.first", "sel.last").strip()
            if not selected:
                messagebox.showwarning("Cảnh báo", "Vui lòng chọn tên thư viện trong danh sách!")
                return
            
            # Tìm các thư viện trong text được chọn
            import re
            libs = re.findall(r'•\s*(\w+)', selected)
            if not libs:
                # Thử tìm theo dòng có "⚠️"
                lines = selected.split('\n')
                for line in lines:
                    if '⚠️' in line:
                        lib_match = re.search(r'⚠️\s*(\w+)', line)
                        if lib_match:
                            libs.append(lib_match.group(1))
            
            if not libs:
                messagebox.showwarning("Cảnh báo", "Không tìm thấy tên thư viện trong vùng chọn!")
                return
            
            self.start_task_thread(self.execute_install_selected, libs)
        except:
            messagebox.showwarning("Cảnh báo", "Vui lòng bôi đen tên thư viện cần cài trong danh sách!")

    def execute_install_selected(self, libs):
        try:
            self.log(f"📦 Cài {len(libs)} thư viện được chọn: {', '.join(libs)}")
            code = "\n".join([f"import {lib}" for lib in libs])
            result = LibraryManager.auto_install_missing_libraries(code, callback=lambda m: self.log(m))
            
            self.log(result["message"])
            self.scan_result_text.insert(END, f"\n{result['message']}\n")
            if result["installed"]:
                self.scan_result_text.insert(END, f"✅ Đã cài: {', '.join(result['installed'])}\n")
            if result["failed"]:
                self.scan_result_text.insert(END, f"❌ Lỗi cài: {', '.join(result['failed'])}\n")
            self.scan_result_text.see(END)
            
            messagebox.showinfo("Thông báo", result["message"])
        except Exception as e:
            self.log(f"Lỗi: {e}")
        finally:
            self.end_task_status()

    # =====================================================================
    # CHỨC NĂNG 3: SỬA FILE - CHỌN THƯ MỤC/FILE
    # =====================================================================
    def show_fix_code(self):
        self.clear_right_content()
        Label(self.right_content, text="🔧 SỬA LỖI & PHỤC HỒI MÃ NGUỒN", font=("Segoe UI", 13, "bold"), bg="white", fg="#2c3e50").pack(anchor="w", pady=10)
        
        # Chọn thư mục GGUF
        gguf_frame = Frame(self.right_content, bg="#f8f9fa", bd=1, relief="solid", padx=8, pady=6)
        gguf_frame.pack(fill=X, pady=(0, 10))
        
        Label(gguf_frame, text="📁 Thư mục chứa GGUF:", font=("Segoe UI", 9, "bold"), bg="#f8f9fa").pack(side=LEFT)
        self.gguf_dir_var = StringVar(value=self.gguf_directory)
        Entry(gguf_frame, textvariable=self.gguf_dir_var, width=50, font=("Segoe UI", 9)).pack(side=LEFT, padx=10)
        Button(gguf_frame, text="📂 Chọn", bg="#34495e", fg="white", bd=0, padx=10, command=self.select_gguf_directory).pack(side=LEFT)
        
        # Danh sách model
        model_frame = Frame(self.right_content, bg="white")
        model_frame.pack(fill=X, pady=5)
        Label(model_frame, text="🤖 Mô hình AI (.gguf):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        
        self.model_listbox = ttk.Combobox(model_frame, values=["Đang tải..."], state="readonly", width=70)
        self.model_listbox.pack(fill=X, pady=5)
        Button(model_frame, text="🔄 Làm mới", bg="#34495e", fg="white", bd=0, pady=5, command=self.refresh_gguf_list).pack()
        
        ai_status = "✅ AI khả dụng" if LocalAIEngine.is_available() else "❌ AI không khả dụng"
        Label(model_frame, text=ai_status, font=("Segoe UI", 8), fg="#27ae60" if LocalAIEngine.is_available() else "#e74c3c", bg="white").pack(anchor="w", pady=2)

        # Các nút chức năng
        grid_frame = Frame(self.right_content, bg="white")
        grid_frame.pack(fill=X, pady=10)
        
        Button(grid_frame, text="📁 Sửa 1 File (.py)", font=("Segoe UI", 10, "bold"), bg="#27ae60", fg="white", bd=0, pady=10, command=self.fix_single_file_action).grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        Button(grid_frame, text="🗂️ Sửa Cả Thư Mục", font=("Segoe UI", 10, "bold"), bg="#2980b9", fg="white", bd=0, pady=10, command=self.fix_directory_action).grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        Button(grid_frame, text="🔄 Phục hồi 1 File .bak", font=("Segoe UI", 10, "bold"), bg="#e67e22", fg="white", bd=0, pady=10, command=self.restore_single_file_action).grid(row=1, column=0, padx=5, pady=5, sticky="ew")
        Button(grid_frame, text="🗂️ Phục hồi Cả Thư Mục", font=("Segoe UI", 10, "bold"), bg="#d35400", fg="white", bd=0, pady=10, command=self.restore_directory_action).grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        grid_frame.columnconfigure(0, weight=1)
        grid_frame.columnconfigure(1, weight=1)

    def select_gguf_directory(self):
        dir_path = filedialog.askdirectory(title="Chọn thư mục chứa file GGUF")
        if dir_path:
            self.gguf_directory = dir_path
            self.gguf_dir_var.set(dir_path)
            self.refresh_gguf_list()

    def refresh_gguf_list(self):
        try:
            models = LocalAIEngine.find_local_models(self.gguf_directory)
            model_names = [os.path.basename(m) for m in models] if models else ["Không có file .gguf"]
            if hasattr(self, 'model_listbox'):
                self.model_listbox['values'] = model_names
                if model_names and model_names[0] != "Không có file .gguf":
                    self.model_listbox.current(0)
            
            if models:
                self.log(f"✅ Tìm thấy {len(models)} file GGUF")
            else:
                self.log(f"⚠️ Không tìm thấy file .gguf")
        except Exception as e:
            self.log(f"Lỗi quét GGUF: {e}")

    def get_selected_model_path(self):
        selected_name = self.model_listbox.get()
        if not selected_name or selected_name == "Không có file .gguf":
            return None
        models = LocalAIEngine.find_local_models(self.gguf_directory)
        for m in models:
            if os.path.basename(m) == selected_name:
                return m
        return None

    def fix_single_file_action(self):
        f = filedialog.askopenfilename(title="Chọn file Python", filetypes=[("Python Files", "*.py")])
        if not f: return
        model_path = self.get_selected_model_path()
        if not model_path:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn mô hình AI (.gguf) trước!")
            return
        self.start_task_thread(self.execute_fix_file, f, model_path)

    def execute_fix_file(self, file_path, model_path):
        try:
            self.log(f"📁 Xử lý file: {file_path}")
            bak_path = file_path + ".bak"
            shutil.copy2(file_path, bak_path)
            self.log(f"💾 Đã sao lưu: {os.path.basename(bak_path)}")
            
            with open(file_path, "r", encoding="utf-8", errors="ignore") as file:
                code = file.read()

            # Tự động phát hiện và cài thư viện thiếu
            missing = LibraryManager.detect_missing_libraries(code)
            if missing:
                self.log(f"⚠️ PHÁT HIỆN {len(missing)} THƯ VIỆN THIẾU: {', '.join(missing)}")
                self.log("📦 Đang tự động cài đặt...")
                result = LibraryManager.auto_install_missing_libraries(code, callback=lambda m: self.log(m))
                self.log(result["message"])
            
            fixed_code, explanation, status = None, "", "FAILED"
            
            if LocalAIEngine.is_available() and model_path and os.path.exists(model_path):
                self.log("🤖 Đang chạy AI...")
                fixed_code, explanation, status = LocalAIEngine.generate_fix(model_path, code)
                
                if not fixed_code:
                    self.log(f"⚠️ AI lỗi ({status}), dùng sửa tĩnh")
            else:
                self.log("⚠️ AI không khả dụng, dùng sửa tĩnh")
            
            if not fixed_code:
                fixed_code = MultiStageOptimizer.basic_fix(code)
                explanation = "Đã sử dụng bộ sửa lỗi cú pháp tĩnh."
                
            with open(file_path, "w", encoding="utf-8") as file:
                file.write(fixed_code)
                
            self.log(f"✅ Đã sửa: {os.path.basename(file_path)}")
            
            if explanation:
                self.root.after(0, lambda: self.show_explanation_popup(file_path, explanation))
                
        except Exception as e:
            self.log(f"❌ Lỗi: {e}")
        finally:
            self.end_task_status()

    def fix_directory_action(self):
        d = filedialog.askdirectory(title="Chọn thư mục chứa file .py")
        if not d: return
        model_path = self.get_selected_model_path()
        if not model_path:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn mô hình AI (.gguf) trước!")
            return
        self.start_task_thread(self.execute_fix_directory, d, model_path)

    def execute_fix_directory(self, dir_path, model_path):
        try:
            count = 0
            for root, _, files in os.walk(dir_path):
                for file in files:
                    if self.is_aborted:
                        self.log("🛑 Đã hủy!")
                        return
                    if file.endswith(".py") and not file.endswith(".bak"):
                        full_path = os.path.join(root, file)
                        self.execute_fix_file(full_path, model_path)
                        count += 1
            self.log(f"🎉 Đã sửa {count} file .py!")
            messagebox.showinfo("Thành công", f"Đã sửa {count} file Python!")
        except Exception as e:
            self.log(f"Lỗi: {e}")
        finally:
            self.end_task_status()

    def restore_single_file_action(self):
        f = filedialog.askopenfilename(title="Chọn file .bak", filetypes=[("Backup Files", "*.bak")])
        if not f: return
        orig_file = f[:-4]
        try:
            shutil.copy2(f, orig_file)
            self.log(f"✅ Đã khôi phục: {orig_file}")
            messagebox.showinfo("Thành công", "Đã khôi phục file!")
        except Exception as e:
            self.log(f"Lỗi: {e}")

    def restore_directory_action(self):
        d = filedialog.askdirectory(title="Chọn thư mục chứa file .bak")
        if not d: return
        count = 0
        for root, _, files in os.walk(d):
            for file in files:
                if file.endswith(".py.bak"):
                    bak_path = os.path.join(root, file)
                    orig_path = bak_path[:-4]
                    shutil.copy2(bak_path, orig_path)
                    count += 1
        self.log(f"✅ Đã khôi phục {count} file!")
        messagebox.showinfo("Thành công", f"Đã khôi phục {count} file!")

    # =====================================================================
    # CHỨC NĂNG 4: SỬA CODE BẰNG AI (PASTE)
    # =====================================================================
    def show_paste_code_fixer(self):
        self.clear_right_content()
        Label(self.right_content, text="🤖 SỬA CODE TRỰC TIẾP BẰNG AI", font=("Segoe UI", 13, "bold"), bg="white", fg="#2c3e50").pack(anchor="w", pady=5)
        
        # Chọn GGUF
        ai_frame = Frame(self.right_content, bg="#f8f9fa", bd=1, relief="solid", padx=8, pady=6)
        ai_frame.pack(fill=X, pady=(0, 5))
        
        Label(ai_frame, text="📁 Thư mục GGUF:", font=("Segoe UI", 9, "bold"), bg="#f8f9fa").pack(side=LEFT)
        self.ai_dir_var = StringVar(value=self.gguf_directory)
        Entry(ai_frame, textvariable=self.ai_dir_var, width=40, font=("Segoe UI", 9)).pack(side=LEFT, padx=10)
        Button(ai_frame, text="📂 Chọn", bg="#34495e", fg="white", bd=0, padx=10, command=self.select_ai_directory).pack(side=LEFT)
        
        models = LocalAIEngine.find_local_models(self.gguf_directory)
        model_names = [os.path.basename(m) for m in models] if models else ["Chưa có file .gguf"]
        self.combo_ai_model = ttk.Combobox(ai_frame, values=model_names, state="readonly" if models else "disabled", width=40)
        if models: self.combo_ai_model.current(0)
        self.combo_ai_model.pack(side=LEFT, padx=10)
        
        ai_status = "✅ AI khả dụng" if LocalAIEngine.is_available() else "❌ AI không khả dụng"
        Label(ai_frame, text=ai_status, font=("Segoe UI", 8), fg="#27ae60" if LocalAIEngine.is_available() else "#e74c3c", bg="#f8f9fa").pack(side=LEFT, padx=10)
        
        panels_frame = Frame(self.right_content, bg="white")
        panels_frame.pack(fill=BOTH, expand=True)
        
        left_panel = Frame(panels_frame, bg="white")
        left_panel.pack(side=LEFT, fill=BOTH, expand=True, padx=(0, 5))
        Label(left_panel, text="1. Dán code cần sửa:", font=("Segoe UI", 10, "bold"), bg="white", fg="#d35400").pack(anchor="w", pady=2)
        self.txt_input_code = Text(left_panel, font=("Consolas", 10), bg="#fafafa", fg="#2c3e50", bd=1, relief="solid")
        self.txt_input_code.pack(fill=BOTH, expand=True)
        
        right_panel = Frame(panels_frame, bg="white")
        right_panel.pack(side=RIGHT, fill=BOTH, expand=True, padx=(5, 0))
        
        toolbar = Frame(right_panel, bg="#f3f3f3", height=30)
        toolbar.pack(fill=X, side=TOP, pady=(0, 2))
        toolbar.pack_propagate(False)
        Label(toolbar, text=" ✨ Kết quả:", font=("Segoe UI", 10, "bold"), bg="#f3f3f3", fg="#27ae60").pack(side=LEFT, padx=5, pady=3)
        
        Button(toolbar, text="📋 Sao chép", font=("Segoe UI", 9), bg="#34495e", fg="white", bd=0, padx=10, command=self.copy_to_clipboard).pack(side=RIGHT, padx=2)
        Button(toolbar, text="💾 Tải (.py)", font=("Segoe UI", 9), bg="#2980b9", fg="white", bd=0, padx=10, command=self.download_fixed_code).pack(side=RIGHT, padx=2)
        
        self.txt_output_code = Text(right_panel, font=("Consolas", 10), bg="#2d2d2d", fg="#f8f8f2", bd=1, relief="solid")
        self.txt_output_code.pack(fill=BOTH, expand=True)
        
        action_frame = Frame(self.right_content, bg="white")
        action_frame.pack(fill=X, pady=5)
        
        Button(action_frame, text="⚡ SỬA BẰNG AI", font=("Segoe UI", 11, "bold"), bg="#27ae60", fg="white", bd=0, pady=10, command=self.action_fix_with_ai).pack(side=LEFT, expand=True, fill=X, padx=2)
        Button(action_frame, text="📊 PHÂN TÍCH CODE", font=("Segoe UI", 11, "bold"), bg="#2980b9", fg="white", bd=0, pady=10, command=self.analyze_pasted_code).pack(side=LEFT, expand=True, fill=X, padx=2)
        Button(action_frame, text="📦 CÀI THƯ VIỆN THIẾU", font=("Segoe UI", 11, "bold"), bg="#e67e22", fg="white", bd=0, pady=10, command=self.install_libs_from_paste).pack(side=LEFT, expand=True, fill=X, padx=2)

    def select_ai_directory(self):
        dir_path = filedialog.askdirectory(title="Chọn thư mục chứa file GGUF")
        if dir_path:
            self.gguf_directory = dir_path
            self.ai_dir_var.set(dir_path)
            models = LocalAIEngine.find_local_models(dir_path)
            model_names = [os.path.basename(m) for m in models] if models else ["Chưa có file .gguf"]
            self.combo_ai_model['values'] = model_names
            if models:
                self.combo_ai_model.current(0)

    def get_selected_model_path_ai(self):
        selected_name = self.combo_ai_model.get()
        if not selected_name or selected_name == "Chưa có file .gguf":
            return None
        models = LocalAIEngine.find_local_models(self.gguf_directory)
        for m in models:
            if os.path.basename(m) == selected_name:
                return m
        return None

    def action_fix_with_ai(self):
        raw_code = self.txt_input_code.get("1.0", END)
        if not raw_code.strip():
            messagebox.showwarning("Cảnh báo", "Vui lòng dán code cần sửa!")
            return

        model_path = self.get_selected_model_path_ai()
        if not model_path:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn mô hình AI (.gguf)!")
            return
        
        self.start_task_thread(self.execute_ai_fix_thread, raw_code, model_path)

    def execute_ai_fix_thread(self, raw_code, model_path):
        try:
            self.log("🤖 Bắt đầu phân tích AI...")
            
            # Tự động phát hiện và cài thư viện
            missing = LibraryManager.detect_missing_libraries(raw_code)
            if missing:
                self.log(f"⚠️ PHÁT HIỆN {len(missing)} THƯ VIỆN THIẾU: {', '.join(missing)}")
                self.log("📦 Đang tự động cài đặt...")
                result = LibraryManager.auto_install_missing_libraries(raw_code, callback=lambda m: self.log(m))
                self.log(result["message"])

            fixed_code, explanation, status = None, "", "FAILED"
            
            if LocalAIEngine.is_available() and model_path and os.path.exists(model_path):
                self.log("🤖 Đang chạy AI...")
                fixed_code, explanation, status = LocalAIEngine.generate_fix(model_path, raw_code)
                
                if fixed_code:
                    self.txt_output_code.delete("1.0", END)
                    self.txt_output_code.insert("1.0", fixed_code)
                    self.log("🎉 AI đã sửa code thành công!")
                    
                    if explanation:
                        self.root.after(0, lambda: self.show_explanation_popup("Code dán", explanation))
                else:
                    self.log(f"⚠️ Lỗi AI ({status}), dùng sửa tĩnh...")
                    fixed_code = MultiStageOptimizer.basic_fix(raw_code)
                    self.txt_output_code.delete("1.0", END)
                    self.txt_output_code.insert("1.0", fixed_code)
            else:
                self.log("⚠️ AI không khả dụng, dùng sửa tĩnh...")
                fixed_code = MultiStageOptimizer.basic_fix(raw_code)
                self.txt_output_code.delete("1.0", END)
                self.txt_output_code.insert("1.0", fixed_code)

        except Exception as e:
            self.log(f"❌ Lỗi: {e}")
        finally:
            self.end_task_status()

    def install_libs_from_paste(self):
        """Cài thư viện từ code đã dán"""
        code = self.txt_input_code.get("1.0", END)
        if not code.strip():
            messagebox.showwarning("Cảnh báo", "Vui lòng dán code để kiểm tra!")
            return
        self.start_task_thread(self.execute_auto_install, code)

    def execute_auto_install(self, code):
        try:
            self.log("🔍 Đang phát hiện và cài thư viện...")
            result = LibraryManager.auto_install_missing_libraries(code, callback=lambda m: self.log(m))
            self.log(result["message"])
            messagebox.showinfo("Thông báo", result["message"])
        except Exception as e:
            self.log(f"❌ Lỗi: {e}")
        finally:
            self.end_task_status()

    def analyze_pasted_code(self):
        code = self.txt_input_code.get("1.0", END)
        if not code.strip(): return
        stats = CodeAnalyzer.analyze_code(code)
        report = f"📊 KẾT QUẢ PHÂN TÍCH:\n- Số dòng: {stats['lines']}\n- Hàm: {stats['functions']}\n- Lớp: {stats['classes']}\n- Import: {stats['imports']}\n- Lỗi cú pháp: {len(stats['issues'])}\n"
        if stats["issues"]:
            report += f"\nLỗi: {stats['issues'][0]}"
        self.txt_output_code.delete("1.0", END)
        self.txt_output_code.insert("1.0", report)

    def copy_to_clipboard(self):
        content = self.txt_output_code.get("1.0", END).rstrip()
        if content:
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            messagebox.showinfo("Thành công", "Đã sao chép!")

    def download_fixed_code(self):
        content = self.txt_output_code.get("1.0", END).rstrip()
        if not content: return
        f = filedialog.asksaveasfilename(defaultextension=".py", filetypes=[("Python Files", "*.py")])
        if f:
            with open(f, "w", encoding="utf-8") as file: file.write(content)
            messagebox.showinfo("Thành công", f"Đã lưu: {f}")

    # =====================================================================
    # CHỨC NĂNG 5: THÔNG TIN
    # =====================================================================
    def show_about_software(self):
        self.clear_right_content()
        Label(self.right_content, text="📌 THÔNG TIN PHẦN MỀM", font=("Segoe UI", 13, "bold"), bg="white", fg="#2c3e50").pack(anchor="w", pady=10)
        
        info = (
            f"Tên: {APP_NAME}\n"
            f"Phiên bản: {VERSION}\n"
            f"Tác giả: Lê Trần Thiên Phát\n"
            f"Email: {AUTHOR_EMAIL}\n\n"
            "⚡ TÍNH NĂNG:\n"
            "• Quét file/thư mục phát hiện thư viện thiếu\n"
            "• Cài tự động tất cả thư viện thiếu\n"
            "• Sửa code bằng AI (ctransformers)\n"
            "• Chọn file/thư mục linh hoạt\n"
            "• Đóng gói EXE\n"
            "• Phục hồi file từ backup\n\n"
            "📦 CÀI ĐẶT AI:\n"
            "pip install ctransformers\n\n"
            "📄 HƯỚNG DẪN:\n"
            "1. Vào tab 'Quét & Cài thư viện'\n"
            "2. Chọn file hoặc thư mục để quét\n"
            "3. Bấm 'CÀI TẤT CẢ' để cài tự động"
        )
        Label(self.right_content, text=info, font=("Segoe UI", 10), bg="white", justify="left").pack(anchor="w", pady=10)


if __name__ == "__main__":
    root = Tk()
    app = PythonDeveloperToolGUI(root)
    root.mainloop()

import os
import subprocess
import glob
import threading
import time
import pandas as pd
import customtkinter as ctk
from tkinter import filedialog, messagebox

# ==========================================
# 强制声明独立窗口画图引擎，解决静默模式
# ==========================================
import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt

plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.sans-serif'] = ['Gill Sans MT', 'Arial']

# ==========================================
# 界面主题设置 (Light Theme)
# ==========================================
ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")


class OdbExtractorPro(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Abaqus ODB Extractor - Frank Edition (V14)")
        self.geometry("1400x980")
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)

        self.f_title  = ("Gill Sans MT", 24, "bold")
        self.f_sub    = ("Gill Sans MT", 14)
        self.f_base   = ("Gill Sans MT", 13)
        self.f_small  = ("Gill Sans MT", 12)
        self.f_btn    = ("Gill Sans MT", 16, "bold")

        self.bg_color      = "#FFFFFF"
        self.fg_color      = "#333333"
        self.accent_color  = "#3B8ED0"
        self.error_color   = "#E63946"
        self.success_color = "#2B712F"
        self.frame_fg_color = "#F0F0F0"

        self.configure(fg_color=self.bg_color)
        self.work_dir = ""
        self.file_checkboxes = {}
        self.last_generated_files = []
        self.current_process = None
        self.stop_requested = False
        self.task_start_time = 0.0

        self.create_widgets()

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def create_widgets(self):
        # ── 左侧控制面板 ──────────────────────────────────────────────
        self.control_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.control_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.control_frame.grid_columnconfigure(0, weight=1)

        # 标题
        ctk.CTkLabel(self.control_frame, text="Abaqus batch job launcher",
                     font=self.f_title, text_color=self.fg_color).grid(row=0, column=0, pady=(20, 5))
        ctk.CTkLabel(self.control_frame, text="Engine: Field Output | V14  (通用荷载-位移提取)",
                     font=self.f_sub, text_color="gray").grid(row=1, column=0, pady=(0, 10))

        # 目录选择
        self.dir_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.dir_frame.grid(row=2, column=0, pady=5, sticky="ew")
        self.dir_frame.grid_columnconfigure(0, weight=1)
        self.dir_entry = ctk.CTkEntry(self.dir_frame, placeholder_text="请选择 ODB 所在目录...",
                                      font=self.f_base, fg_color="#F5F5F5",
                                      text_color=self.fg_color, border_color="#DDDDDD")
        self.dir_entry.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        ctk.CTkButton(self.dir_frame, text="浏览 (Browse)", command=self.browse_folder,
                      width=100, font=self.f_base).grid(row=0, column=1)

        # 分析步
        self.param_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.param_frame.grid(row=3, column=0, pady=5, sticky="ew")
        ctk.CTkLabel(self.param_frame, text="分析步 (Step):", font=self.f_base,
                     text_color=self.fg_color).pack(side="left")
        self.step_entry = ctk.CTkEntry(self.param_frame, font=self.f_base, width=120,
                                       fg_color="#F5F5F5", text_color=self.fg_color,
                                       border_color="#DDDDDD")
        self.step_entry.insert(0, "Step-1")
        self.step_entry.pack(side="left", padx=10)

        # ── 提取参数设置区块 ─────────────────────────────────────────
        self._build_extraction_params(row=4)

        # 全选 / 全不选
        self.tool_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.tool_frame.grid(row=5, column=0, pady=(10, 0), sticky="ew")
        ctk.CTkButton(self.tool_frame, text="全选", width=100, height=28,
                      font=self.f_base, command=self.select_all).pack(side="left", padx=5)
        ctk.CTkButton(self.tool_frame, text="全不选", width=100, height=28,
                      font=self.f_base, fg_color="#AAAAAA", text_color="#FFFFFF",
                      hover_color="#888888", command=self.select_none).pack(side="left", padx=5)

        # ODB 文件列表
        self.list_frame = ctk.CTkFrame(self.control_frame, fg_color=self.frame_fg_color)
        self.list_frame.grid(row=6, column=0, pady=10, sticky="nsew")
        self.control_frame.grid_rowconfigure(6, weight=1)
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.scroll_frame = ctk.CTkScrollableFrame(
            self.list_frame, label_text="发现的 ODB 文件 (Detected ODBs)",
            label_font=self.f_base, label_text_color=self.fg_color,
            fg_color=self.frame_fg_color)
        self.scroll_frame.grid(row=0, column=0, padx=10, pady=5, sticky="nsew")
        self.list_frame.grid_rowconfigure(0, weight=1)

        # 执行 / 停止
        self.action_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.action_frame.grid(row=7, column=0, pady=10, sticky="ew")
        self.run_btn = ctk.CTkButton(self.action_frame, text="▶ 执行提取 (Run)",
                                     height=45, font=self.f_btn,
                                     fg_color=self.accent_color, hover_color="#2A6F9D",
                                     command=self.start_extraction)
        self.run_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.stop_btn = ctk.CTkButton(self.action_frame, text="⏹ 停止 (Stop)",
                                      width=120, height=45, font=self.f_btn,
                                      fg_color=self.error_color, hover_color="#B82E38",
                                      state="disabled", command=self.stop_extraction)
        self.stop_btn.pack(side="right", padx=(5, 0))

        ctk.CTkLabel(self.control_frame, text="The author of this program is Frank Lai.",
                     font=("Gill Sans MT", 12, "italic"),
                     text_color="gray").grid(row=8, column=0, pady=(15, 10))

        # ── 右侧日志与绘图区 ─────────────────────────────────────────
        self.plot_area_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.plot_area_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.plot_area_frame.grid_columnconfigure(0, weight=1)
        self.plot_area_frame.grid_rowconfigure(0, weight=1)

        self.log_box = ctk.CTkTextbox(self.plot_area_frame, height=600, font=self.f_base,
                                      state="disabled", fg_color="#F5F5F5",
                                      text_color=self.fg_color,
                                      border_color="#DDDDDD", border_width=1)
        self.log_box.grid(row=0, column=0, pady=(10, 10), sticky="nsew")

        self.plot_frame = ctk.CTkFrame(self.plot_area_frame, fg_color=self.frame_fg_color)
        self.plot_frame.grid(row=1, column=0, pady=5, sticky="ew")
        ctk.CTkLabel(self.plot_frame, text="绘图模式:", font=self.f_base,
                     text_color=self.fg_color).pack(side="left", padx=10)
        self.plot_mode = ctk.CTkSegmentedButton(self.plot_frame,
                                                values=["合并画图", "单独画图"],
                                                font=self.f_base,
                                                selected_color=self.accent_color)
        self.plot_mode.set("合并画图")
        self.plot_mode.pack(side="left", padx=10, pady=10)
        ctk.CTkButton(self.plot_frame, text="📊 开始绘图 (Plot Data)",
                      width=150, height=40, font=self.f_btn,
                      fg_color=self.success_color, hover_color="#1E4E21",
                      text_color="#FFFFFF",
                      command=self.handle_plotting).pack(side="right", padx=10, pady=5)

    def _build_extraction_params(self, row):
        """提取参数区块：位移设置 + 力设置"""
        ep = ctk.CTkFrame(self.control_frame, fg_color=self.frame_fg_color, corner_radius=8)
        ep.grid(row=row, column=0, pady=(8, 4), sticky="ew", padx=2)
        for c in range(4):
            ep.grid_columnconfigure(c, weight=1)

        # ── 位移设置标题 ──
        ctk.CTkLabel(ep, text="── 位移设置  Displacement ──",
                     font=self.f_small, text_color="gray").grid(
            row=0, column=0, columnspan=4, pady=(8, 2))

        # 位移模式
        ctk.CTkLabel(ep, text="模式:", font=self.f_base,
                     text_color=self.fg_color).grid(row=1, column=0, padx=(10, 4), pady=4, sticky="e")
        self.disp_mode = ctk.CTkSegmentedButton(
            ep, values=["两点相对位移", "单点绝对位移"],
            font=self.f_small, selected_color=self.accent_color,
            command=self.on_disp_mode_change)
        self.disp_mode.set("两点相对位移")
        self.disp_mode.grid(row=1, column=1, columnspan=3, padx=(4, 10), pady=4, sticky="w")

        # Set 1
        ctk.CTkLabel(ep, text="Set 1:", font=self.f_base,
                     text_color=self.fg_color).grid(row=2, column=0, padx=(10, 4), pady=4, sticky="e")
        self.set1_entry = ctk.CTkEntry(ep, font=self.f_base, width=110,
                                       fg_color="#F5F5F5", text_color=self.fg_color,
                                       border_color="#DDDDDD", placeholder_text="e.g. LSD1")
        self.set1_entry.insert(0, "LSD1")
        self.set1_entry.grid(row=2, column=1, padx=4, pady=4, sticky="ew")

        # Set 2
        self.set2_label = ctk.CTkLabel(ep, text="Set 2:", font=self.f_base,
                                       text_color=self.fg_color)
        self.set2_label.grid(row=2, column=2, padx=(10, 4), pady=4, sticky="e")
        self.set2_entry = ctk.CTkEntry(ep, font=self.f_base, width=110,
                                       fg_color="#F5F5F5", text_color=self.fg_color,
                                       border_color="#DDDDDD", placeholder_text="e.g. LSD2")
        self.set2_entry.insert(0, "LSD2")
        self.set2_entry.grid(row=2, column=3, padx=(4, 10), pady=4, sticky="ew")

        # 位移分量 + 位移限制
        ctk.CTkLabel(ep, text="位移分量:", font=self.f_base,
                     text_color=self.fg_color).grid(row=3, column=0, padx=(10, 4), pady=4, sticky="e")
        self.disp_comp_menu = ctk.CTkOptionMenu(ep, values=["U1", "U2", "U3"],
                                                font=self.f_base, width=90)
        self.disp_comp_menu.set("U1")
        self.disp_comp_menu.grid(row=3, column=1, padx=4, pady=4, sticky="w")

        ctk.CTkLabel(ep, text="限制 Limit (mm):", font=self.f_base,
                     text_color=self.fg_color).grid(row=3, column=2, padx=(10, 4), pady=4, sticky="e")
        self.limit_entry = ctk.CTkEntry(ep, font=self.f_base, width=80,
                                        fg_color="#F5F5F5", text_color=self.fg_color,
                                        border_color="#DDDDDD")
        self.limit_entry.insert(0, "1.5")
        self.limit_entry.grid(row=3, column=3, padx=(4, 10), pady=4, sticky="ew")

        # ── 力设置标题 ──
        ctk.CTkLabel(ep, text="── 力设置  Force ──",
                     font=self.f_small, text_color="gray").grid(
            row=4, column=0, columnspan=4, pady=(8, 2))

        # 力 Set + 场输出
        ctk.CTkLabel(ep, text="力 Set:", font=self.f_base,
                     text_color=self.fg_color).grid(row=5, column=0, padx=(10, 4), pady=4, sticky="e")
        self.force_set_entry = ctk.CTkEntry(ep, font=self.f_base, width=110,
                                            fg_color="#F5F5F5", text_color=self.fg_color,
                                            border_color="#DDDDDD", placeholder_text="e.g. RP_FIXED")
        self.force_set_entry.insert(0, "RP_FIXED")
        self.force_set_entry.grid(row=5, column=1, padx=4, pady=4, sticky="ew")

        ctk.CTkLabel(ep, text="场输出 Field:", font=self.f_base,
                     text_color=self.fg_color).grid(row=5, column=2, padx=(10, 4), pady=4, sticky="e")
        self.force_field_entry = ctk.CTkEntry(ep, font=self.f_base, width=80,
                                              fg_color="#F5F5F5", text_color=self.fg_color,
                                              border_color="#DDDDDD")
        self.force_field_entry.insert(0, "RF")
        self.force_field_entry.grid(row=5, column=3, padx=(4, 10), pady=4, sticky="ew")

        # 力分量 + 对称系数
        ctk.CTkLabel(ep, text="力分量:", font=self.f_base,
                     text_color=self.fg_color).grid(row=6, column=0, padx=(10, 4), pady=4, sticky="e")
        self.force_comp_menu = ctk.CTkOptionMenu(
            ep, values=["Comp 1", "Comp 2", "Comp 3", "Magnitude"],
            font=self.f_base, width=110)
        self.force_comp_menu.set("Comp 1")
        self.force_comp_menu.grid(row=6, column=1, padx=4, pady=4, sticky="w")

        ctk.CTkLabel(ep, text="对称系数 ×:", font=self.f_base,
                     text_color=self.fg_color).grid(row=6, column=2, padx=(10, 4), pady=4, sticky="e")
        self.sym_factor_entry = ctk.CTkEntry(ep, font=self.f_base, width=80,
                                             fg_color="#F5F5F5", text_color=self.fg_color,
                                             border_color="#DDDDDD")
        self.sym_factor_entry.insert(0, "4.0")
        self.sym_factor_entry.grid(row=6, column=3, padx=(4, 10), pady=(4, 10), sticky="ew")

    # ------------------------------------------------------------------
    # UI 事件
    # ------------------------------------------------------------------
    def on_disp_mode_change(self, value):
        if value == "单点绝对位移":
            self.set2_entry.configure(state="disabled", fg_color="#E0E0E0")
            self.set2_label.configure(text_color="gray")
        else:
            self.set2_entry.configure(state="normal", fg_color="#F5F5F5")
            self.set2_label.configure(text_color=self.fg_color)

    def log_message(self, message):
        self.after(0, self._safe_log_message, message)

    def _safe_log_message(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{time.strftime('%H:%M:%S')}] {message}\n")
        last_line = self.log_box.get("end - 2c", "end - 1c")
        if "[SUCCESS]" in last_line or "耗时" in last_line:
            self.log_box.configure(text_color=self.success_color)
        elif "[ERROR]" in last_line or "KILLED" in last_line or "STOPPED" in last_line:
            self.log_box.configure(text_color=self.error_color)
        else:
            self.log_box.configure(text_color=self.fg_color)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def reset_buttons_after_task(self):
        self.run_btn.configure(state="normal", fg_color=self.accent_color, text="▶ 执行提取 (Run)")
        self.stop_btn.configure(state="disabled", text="⏹ 停止 (Stop)")

    # ------------------------------------------------------------------
    # 逻辑功能
    # ------------------------------------------------------------------
    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.dir_entry.delete(0, 'end')
            self.dir_entry.insert(0, folder)
            self.work_dir = folder
            self.load_odb_files()

    def load_odb_files(self):
        for cb in self.file_checkboxes.values():
            cb.destroy()
        self.file_checkboxes.clear()
        odb_files = [f for f in glob.glob(os.path.join(self.work_dir, "*.odb"))
                     if not f.endswith('.lck')]
        for i, file_path in enumerate(odb_files):
            cb = ctk.CTkCheckBox(self.scroll_frame, text=os.path.basename(file_path),
                                 font=self.f_base, text_color=self.fg_color)
            cb.grid(row=i, column=0, padx=10, pady=5, sticky="w")
            cb.select()
            self.file_checkboxes[file_path] = cb
        self.log_message(f"Folder loaded. Found {len(odb_files)} ODB files.")

    def select_all(self):
        for cb in self.file_checkboxes.values():
            cb.select()

    def select_none(self):
        for cb in self.file_checkboxes.values():
            cb.deselect()

    def _read_params(self):
        """从界面读取所有提取参数，返回 dict。"""
        disp_comp_map = {"U1": 0, "U2": 1, "U3": 2}
        force_comp_map = {"Comp 1": 0, "Comp 2": 1, "Comp 3": 2, "Magnitude": -1}
        try:
            limit = float(self.limit_entry.get().strip() or "1.5")
        except ValueError:
            limit = 1.5
        try:
            sym = float(self.sym_factor_entry.get().strip() or "1.0")
        except ValueError:
            sym = 1.0
        return {
            "disp_mode":   self.disp_mode.get(),
            "set1":        self.set1_entry.get().strip(),
            "set2":        self.set2_entry.get().strip(),
            "disp_comp":   disp_comp_map.get(self.disp_comp_menu.get(), 0),
            "limit":       limit,
            "force_set":   self.force_set_entry.get().strip(),
            "force_field": self.force_field_entry.get().strip() or "RF",
            "force_comp":  force_comp_map.get(self.force_comp_menu.get(), 0),
            "sym_factor":  sym,
        }

    def start_extraction(self):
        selected_files = [p for p, cb in self.file_checkboxes.items() if cb.get() == 1]
        step_val = self.step_entry.get().strip()
        if not selected_files:
            return

        params = self._read_params()
        self.safe_paths = [p.replace('\\', '/') for p in selected_files]
        self.last_generated_files = [p.replace('.odb', '_LoadDisp.csv') for p in self.safe_paths]
        self.stop_requested = False

        self.run_btn.configure(state="disabled", fg_color="#AAAAAA", text="⏳ 正在全速提取中...")
        self.stop_btn.configure(state="normal")

        self.task_start_time = time.time()
        self.log_message("-" * 30 + " EXTRACTION STARTED " + "-" * 30)
        self.log_message(
            f"模式: {params['disp_mode']} | Set1: {params['set1']} | Set2: {params['set2']} | "
            f"位移分量: U{params['disp_comp']+1} | 限制: {params['limit']} mm")
        self.log_message(
            f"力Set: {params['force_set']} | 场输出: {params['force_field']} | "
            f"力分量: {self.force_comp_menu.get()} | 对称系数: {params['sym_factor']}")

        threading.Thread(
            target=self.run_backend,
            args=(self.safe_paths, step_val, params),
            daemon=True).start()

    def stop_extraction(self):
        if self.current_process is None:
            return
        self.log_message("⚠️ 收到中止指令，正在强行击杀后台 Abaqus 进程...")
        self.stop_requested = True
        self.stop_btn.configure(state="disabled", text="正在停止...")
        try:
            subprocess.call(
                ['taskkill', '/F', '/T', '/PID', str(self.current_process.pid)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        except Exception as e:
            self.log_message(f"Kill command error: {str(e)}")

    # ------------------------------------------------------------------
    # 后端脚本生成与执行
    # ------------------------------------------------------------------
    def run_backend(self, odb_paths, step_val, params):
        disp_mode  = params['disp_mode']
        set1       = params['set1']
        set2       = params['set2']
        disp_comp  = params['disp_comp']
        limit_x    = params['limit']
        force_set  = params['force_set']
        force_field= params['force_field']
        force_comp = params['force_comp']
        sym_factor = params['sym_factor']
        is_relative = (disp_mode == "两点相对位移")

        script_content = f"""# -*- coding: mbcs -*-
from odbAccess import openOdb
import csv, os, sys

odb_paths   = {odb_paths}
step_name   = '{step_val}'
set1_kw     = '{set1}'
set2_kw     = '{set2}'
disp_comp   = {disp_comp}
limit_x     = {limit_x}
force_set_kw= '{force_set}'
force_field = '{force_field}'
force_comp  = {force_comp}
sym_factor  = {sym_factor}
is_relative = {is_relative}

def find_node_set(odb, keyword):
    kw = keyword.upper()
    for key in odb.rootAssembly.nodeSets.keys():
        if kw in key.upper(): return odb.rootAssembly.nodeSets[key]
    for inst in odb.rootAssembly.instances.values():
        for key in inst.nodeSets.keys():
            if kw in key.upper(): return inst.nodeSets[key]
    return None

def get_component(val_obj, comp_idx):
    # comp_idx == -1 → magnitude
    if comp_idx == -1:
        return val_obj.magnitude
    try:
        return val_obj.data[comp_idx]
    except:
        return val_obj.dataDouble[comp_idx]

for path in odb_paths:
    sys.stdout.write(">> PROCESSING: " + os.path.basename(path) + "\\n")
    sys.stdout.flush()
    odb = None
    try:
        odb = openOdb(path=path, readOnly=True)
        step = odb.steps[step_name]

        s1 = find_node_set(odb, set1_kw)
        s_force = find_node_set(odb, force_set_kw)
        if not s1: raise ValueError("Node Set not found: " + set1_kw)
        if not s_force: raise ValueError("Node Set not found: " + force_set_kw)
        s2 = None
        if is_relative:
            s2 = find_node_set(odb, set2_kw)
            if not s2: raise ValueError("Node Set not found: " + set2_kw)

        output_csv = path.replace('.odb', '_LoadDisp.csv')
        with open(output_csv, 'wb') as f:
            writer = csv.writer(f)
            writer.writerow(['Frame', 'Time_s', 'Disp_mm', 'Force_kN'])
            for frame_idx, frame in enumerate(step.frames):
                try:
                    u_fo    = frame.fieldOutputs['U']
                    force_fo= frame.fieldOutputs[force_field]

                    u1_v = get_component(u_fo.getSubset(region=s1).values[0], disp_comp)
                    if is_relative:
                        u2_v = get_component(u_fo.getSubset(region=s2).values[0], disp_comp)
                        disp = abs(u1_v - u2_v)
                    else:
                        disp = abs(u1_v)

                    f_raw = get_component(force_fo.getSubset(region=s_force).values[0], force_comp)
                    force = (abs(f_raw) * sym_factor) / 1000.0

                    if disp <= limit_x:
                        writer.writerow([frame_idx, frame.frameValue, disp, force])
                    else:
                        break
                except Exception:
                    pass

        sys.stdout.write("   - [SUCCESS] " + os.path.basename(output_csv) + "\\n")
    except Exception as e:
        sys.stdout.write("   - [ERROR] : " + str(e) + "\\n")
    finally:
        if odb is not None:
            try: odb.close()
            except: pass

sys.stdout.write("FINISH_ALL\\n")
"""
        temp_filename = f"_temp_extractor_{int(time.time())}.py"
        temp_script = os.path.join(self.work_dir, temp_filename)

        with open(temp_script, "w", encoding="utf-8") as f:
            f.write(script_content)

        creationflags = 0x08000000 if os.name == 'nt' else 0
        self.current_process = subprocess.Popen(
            f"abaqus python {temp_filename}",
            shell=True, cwd=self.work_dir,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1, errors='ignore',
            creationflags=creationflags)

        while True:
            line = self.current_process.stdout.readline()
            if not line:
                if self.current_process.poll() is not None:
                    break
                continue
            if line.strip() == "FINISH_ALL":
                break
            elif line.strip():
                self.log_message(line.strip())

        self.current_process.wait()

        if os.path.exists(temp_script):
            try:
                os.remove(temp_script)
            except:
                pass

        if self.stop_requested:
            self.log_message("-" * 30 + " 任务已被强制中止 (KILLED) " + "-" * 30)
        else:
            elapsed = time.time() - self.task_start_time
            self.log_message(f"🏆 所有任务处理完毕，总计耗时: {elapsed:.2f} 秒")
            self.log_message("-" * 30 + " COMPLETED " + "-" * 30)

        self.after(0, self.reset_buttons_after_task)
        self.current_process = None

    # ------------------------------------------------------------------
    # 绘图
    # ------------------------------------------------------------------
    def handle_plotting(self):
        valid_csvs = [f for f in self.last_generated_files if os.path.exists(f)]
        if not valid_csvs:
            messagebox.showwarning("警告", "未发现已生成的 CSV 文件，请先执行提取任务。")
            return
        mode = self.plot_mode.get()
        self.log_message(f"正在主线程启动画图引擎 ({mode})...")
        plt.close('all')
        try:
            if mode == "合并画图":
                self.plot_merge(valid_csvs)
            else:
                self.plot_separate(valid_csvs)
            self.log_message("绘图完成！")
        except Exception as e:
            self.log_message(f"[ERROR] 绘图失败: {str(e)}")

    def plot_merge(self, csv_list):
        plt.figure("Merged Load-Displacement Curves", figsize=(10, 6), facecolor="#FFFFFF")
        ax = plt.gca()
        ax.set_facecolor("#FFFFFF")
        for f in csv_list:
            df = pd.read_csv(f)
            label = os.path.basename(f).replace('_LoadDisp.csv', '')
            plt.plot(df['Disp_mm'], df['Force_kN'], label=label, linewidth=1.5)
        plt.xlabel('Displacement (mm)', fontdict={'size': 12, 'color': self.fg_color})
        plt.ylabel('Load (kN)',          fontdict={'size': 12, 'color': self.fg_color})
        plt.title('Abaqus Post-Processing: Load vs Displacement',
                  fontdict={'size': 14, 'weight': 'bold', 'color': self.fg_color})
        plt.grid(True, linestyle='--', alpha=0.6, color="#CCCCCC")
        plt.legend(fontsize=9, loc='best')
        plt.tight_layout()
        plt.show()

    def plot_separate(self, csv_list):
        for f in csv_list:
            df = pd.read_csv(f)
            plt.figure(f"Curve: {os.path.basename(f)}", figsize=(7, 5), facecolor="#FFFFFF")
            plt.plot(df['Disp_mm'], df['Force_kN'], color=self.accent_color, linewidth=2)
            plt.xlabel('Displacement (mm)', fontdict={'size': 12, 'color': self.fg_color})
            plt.ylabel('Load (kN)',          fontdict={'size': 12, 'color': self.fg_color})
            plt.title(os.path.basename(f),   fontdict={'size': 12, 'color': self.fg_color})
            plt.grid(True, linestyle=':', color="#CCCCCC")
            plt.tight_layout()
        plt.show()


if __name__ == "__main__":
    app = OdbExtractorPro()
    app.mainloop()

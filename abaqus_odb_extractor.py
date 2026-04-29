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

# 全局解决负号显示警告问题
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
        self.title("Abaqus ODB Extractor - Frank Edition (V15.1)")
        self.geometry("1400x900") 
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2) 
        self.grid_rowconfigure(0, weight=1)

        self.f_title = ("Gill Sans MT", 24, "bold")
        self.f_sub = ("Gill Sans MT", 14)
        self.f_base = ("Gill Sans MT", 13)
        self.f_btn = ("Gill Sans MT", 16, "bold")

        self.bg_color = "#FFFFFF" 
        self.fg_color = "#333333" 
        self.accent_color = "#3B8ED0" 
        self.error_color = "#E63946" 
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

    def create_widgets(self):
        # ------------------------------------------
        # 左侧：控制面板
        # ------------------------------------------
        self.control_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.control_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.control_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(self.control_frame, text="Abaqus batch job launcher", font=self.f_title, text_color=self.fg_color)
        self.title_label.grid(row=0, column=0, pady=(20, 5))
        self.subtitle_label = ctk.CTkLabel(self.control_frame, text="Engine: Field Output | V15.1 (核心引擎回调修复)", font=self.f_sub, text_color="gray")
        self.subtitle_label.grid(row=1, column=0, pady=(0, 10))

        self.dir_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.dir_frame.grid(row=2, column=0, pady=5, sticky="ew")
        self.dir_frame.grid_columnconfigure(0, weight=1)
        self.dir_entry = ctk.CTkEntry(self.dir_frame, placeholder_text="请选择 ODB 所在目录...", font=self.f_base, fg_color="#F5F5F5", text_color=self.fg_color, border_color="#DDDDDD")
        self.dir_entry.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        self.browse_btn = ctk.CTkButton(self.dir_frame, text="浏览 (Browse)", command=self.browse_folder, width=100, font=self.f_base)
        self.browse_btn.grid(row=0, column=1)

        self.param_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.param_frame.grid(row=3, column=0, pady=5, sticky="ew")
        ctk.CTkLabel(self.param_frame, text="分析步 (Step):", font=self.f_base, text_color=self.fg_color).pack(side="left")
        self.step_entry = ctk.CTkEntry(self.param_frame, font=self.f_base, width=120, fg_color="#F5F5F5", text_color=self.fg_color, border_color="#DDDDDD")
        self.step_entry.insert(0, "Step-1")
        self.step_entry.pack(side="left", padx=10)

        self.tool_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.tool_frame.grid(row=4, column=0, pady=(10, 0), sticky="ew")
        self.select_all_btn = ctk.CTkButton(self.tool_frame, text="全选", width=100, height=28, font=self.f_base, command=self.select_all)
        self.select_all_btn.pack(side="left", padx=5)
        self.select_none_btn = ctk.CTkButton(self.tool_frame, text="全不选", width=100, height=28, font=self.f_base, fg_color="#AAAAAA", text_color="#FFFFFF", hover_color="#888888", command=self.select_none)
        self.select_none_btn.pack(side="left", padx=5)

        self.list_frame = ctk.CTkFrame(self.control_frame, fg_color=self.frame_fg_color)
        self.list_frame.grid(row=5, column=0, pady=10, sticky="nsew")
        self.control_frame.grid_rowconfigure(5, weight=1) 
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.scroll_frame = ctk.CTkScrollableFrame(self.list_frame, label_text="发现的 ODB 文件 (Detected ODBs)", label_font=self.f_base, label_text_color=self.fg_color, fg_color=self.frame_fg_color)
        self.scroll_frame.grid(row=0, column=0, padx=10, pady=5, sticky="nsew")
        self.list_frame.grid_rowconfigure(0, weight=1)

        self.action_frame = ctk.CTkFrame(self.control_frame, fg_color="transparent")
        self.action_frame.grid(row=6, column=0, pady=10, sticky="ew")
        
        self.run_btn = ctk.CTkButton(self.action_frame, text="▶ 执行提取 (Run)", height=45, font=self.f_btn, fg_color=self.accent_color, hover_color="#2A6F9D", command=self.start_extraction)
        self.run_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        self.stop_btn = ctk.CTkButton(self.action_frame, text="⏹ 停止 (Stop)", width=120, height=45, font=self.f_btn, fg_color=self.error_color, hover_color="#B82E38", state="disabled", command=self.stop_extraction)
        self.stop_btn.pack(side="right", padx=(5, 0))

        self.footer_label = ctk.CTkLabel(self.control_frame, text="The author of this program is Frank Lai.", font=("Gill Sans MT", 12, "italic"), text_color="gray")
        self.footer_label.grid(row=7, column=0, pady=(15, 10))

        # ------------------------------------------
        # 右侧：日志与绘图预览区
        # ------------------------------------------
        self.plot_area_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.plot_area_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.plot_area_frame.grid_columnconfigure(0, weight=1)
        self.plot_area_frame.grid_rowconfigure(0, weight=1)

        self.log_box = ctk.CTkTextbox(self.plot_area_frame, height=600, font=self.f_base, state="disabled", fg_color="#F5F5F5", text_color=self.fg_color, border_color="#DDDDDD", border_width=1)
        self.log_box.grid(row=0, column=0, pady=(10, 10), sticky="nsew")

        self.plot_frame = ctk.CTkFrame(self.plot_area_frame, fg_color=self.frame_fg_color)
        self.plot_frame.grid(row=1, column=0, pady=5, sticky="ew")
        ctk.CTkLabel(self.plot_frame, text="绘图模式:", font=self.f_base, text_color=self.fg_color).pack(side="left", padx=10)
        self.plot_mode = ctk.CTkSegmentedButton(self.plot_frame, values=["合并画图", "单独画图"], font=self.f_base, selected_color=self.accent_color)
        self.plot_mode.set("合并画图")
        self.plot_mode.pack(side="left", padx=10, pady=10)
        self.plot_btn = ctk.CTkButton(self.plot_frame, text="📊 开始绘图 (Plot Data)", width=150, height=40, font=self.f_btn, fg_color=self.success_color, hover_color="#1E4E21", text_color="#FFFFFF", command=self.handle_plotting)
        self.plot_btn.pack(side="right", padx=10, pady=5)

    # --- UI 更新函数 ---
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

    # --- 逻辑功能函数 ---
    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.dir_entry.delete(0, 'end')
            self.dir_entry.insert(0, folder)
            self.work_dir = folder
            self.load_odb_files()

    def load_odb_files(self):
        for cb in self.file_checkboxes.values(): cb.destroy()
        self.file_checkboxes.clear()
        odb_files = [f for f in glob.glob(os.path.join(self.work_dir, "*.odb")) if not f.endswith('.lck')]
        for i, file_path in enumerate(odb_files):
            cb = ctk.CTkCheckBox(self.scroll_frame, text=os.path.basename(file_path), font=self.f_base, text_color=self.fg_color)
            cb.grid(row=i, column=0, padx=10, pady=5, sticky="w")
            cb.select()  
            self.file_checkboxes[file_path] = cb
        self.log_message(f"Folder loaded. Found {len(odb_files)} ODB files.")

    def select_all(self):
        for cb in self.file_checkboxes.values(): cb.select()

    def select_none(self):
        for cb in self.file_checkboxes.values(): cb.deselect()

    def start_extraction(self):
        selected_files = [path for path, cb in self.file_checkboxes.items() if cb.get() == 1]
        step_val = self.step_entry.get().strip()
        if not selected_files: return
        
        self.safe_paths = [p.replace('\\', '/') for p in selected_files]
        self.last_generated_files = [p.replace('.odb', '_LoadSlip.csv') for p in self.safe_paths]
        self.stop_requested = False
        
        self.run_btn.configure(state="disabled", fg_color="#AAAAAA", text="⏳ 正在全速提取中...")
        self.stop_btn.configure(state="normal") 
        
        self.task_start_time = time.time()
        self.log_message("-" * 30 + " EXTRACTION STARTED " + "-" * 30)
        
        threading.Thread(target=self.run_backend, args=(self.safe_paths, step_val), daemon=True).start()

    def stop_extraction(self):
        if self.current_process is None: return
        self.log_message("⚠️ 收到中止指令，正在强行击杀后台 Abaqus 进程...")
        self.stop_requested = True
        self.stop_btn.configure(state="disabled", text="正在停止...")
        
        try:
            subprocess.call(['taskkill', '/F', '/T', '/PID', str(self.current_process.pid)], 
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        except Exception as e:
            self.log_message(f"Kill command error: {str(e)}")

    def run_backend(self, odb_paths, step_val):
        # [V15.1 核心修复] 彻底回调到 V8.1 的完美提取语法，规避 Abaqus API 不支持 .get() 的问题
        script_content = f"""# -*- coding: mbcs -*-
from odbAccess import openOdb
import csv, os, sys

odb_paths = {odb_paths}
step_name = '{step_val}'
limit_x = 1.5

def find_node_set(odb, keyword):
    kw = keyword.upper()
    for key in odb.rootAssembly.nodeSets.keys():
        if kw in key.upper(): return odb.rootAssembly.nodeSets[key]
    for inst in odb.rootAssembly.instances.values():
        for key in inst.nodeSets.keys():
            if kw in key.upper(): return inst.nodeSets[key]
    return None

def get_val(val_obj):
    try: return val_obj.data[0]
    except: return val_obj.dataDouble[0]

for path in odb_paths:
    sys.stdout.write(">> PROCESSING: " + os.path.basename(path) + "\\n")
    sys.stdout.flush()
    odb = None
    try:
        odb = openOdb(path=path, readOnly=True)
        step = odb.steps[step_name]
        s_rp = find_node_set(odb, 'RP_FIXED')
        s_u1 = find_node_set(odb, 'LSD1')
        s_u2 = find_node_set(odb, 'LSD2')
        if not s_rp or not s_u1 or not s_u2: raise ValueError("Node Sets missing")
        
        output_csv = path.replace('.odb', '_LoadSlip.csv')
        with open(output_csv, 'wb') as f:
            writer = csv.writer(f)
            writer.writerow(['Frame', 'Time_s', 'Slip_mm', 'Force_kN'])
            frames = step.frames

            for frame_idx, frame in enumerate(frames):
                try:
                    # 使用标准原生索引，Abaqus不支持字典的.get()
                    u_f = frame.fieldOutputs['U']
                    rf_f = frame.fieldOutputs['RF']

                    # 结合索引错误保护机制，直接定位 values[0]
                    rf_v = get_val(rf_f.getSubset(region=s_rp).values[0])
                    u1_v = get_val(u_f.getSubset(region=s_u1).values[0])
                    u2_v = get_val(u_f.getSubset(region=s_u2).values[0])

                    slip, load = abs(u1_v - u2_v), (abs(rf_v) * 4.0) / 1000.0
                    if slip <= limit_x: writer.writerow([frame_idx, frame.frameValue, slip, load])
                    else: break
                except Exception:
                    # 捕捉 KeyError(帧无此数据) 或 IndexError(获取到的values为空)
                    pass
        
        sys.stdout.write("   - [SUCCESS] " + os.path.basename(output_csv) + "\\n")
    except Exception as e:
        sys.stdout.write("   - [ERROR] : " + str(e) + "\\n")
    finally:
        if odb is not None:
            try:
                odb.close()
            except:
                pass
sys.stdout.write("FINISH_ALL\\n")
"""
        temp_filename = f"_temp_extractor_{int(time.time())}.py"
        temp_script = os.path.join(self.work_dir, temp_filename)
        
        with open(temp_script, "w", encoding="utf-8") as f: f.write(script_content)
        
        creationflags = 0x08000000 if os.name == 'nt' else 0
        self.current_process = subprocess.Popen(f"abaqus python {temp_filename}", shell=True, cwd=self.work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, errors='ignore', creationflags=creationflags)
        
        while True:
            line = self.current_process.stdout.readline()
            if not line:
                if self.current_process.poll() is not None: break
                continue
                
            if line.strip() == "FINISH_ALL": 
                break
            elif line.strip(): 
                self.log_message(line.strip())

        self.current_process.wait()
        
        if os.path.exists(temp_script): 
            try: os.remove(temp_script)
            except: pass
            
        if self.stop_requested:
            self.log_message("-" * 30 + " 任务已被强制中止 (KILLED) " + "-" * 30)
        else:
            elapsed = time.time() - self.task_start_time
            self.log_message(f"🏆 所有任务处理完毕，总计耗时: {elapsed:.2f} 秒")
            self.log_message("-" * 30 + " COMPLETED " + "-" * 30)
            
        self.after(0, self.reset_buttons_after_task)
        self.current_process = None

    # --- 绘图处理 ---
    def handle_plotting(self):
        valid_csvs = [f for f in self.last_generated_files if os.path.exists(f)]
        
        if not valid_csvs:
            messagebox.showwarning("警告", "未发现已生成的 CSV 文件，请先执行提取任务。")
            return
        
        mode = self.plot_mode.get()
        self.log_message(f"正在主线程启动画图引擎 ({mode})...")
        
        plt.close('all') 
        try:
            if mode == "合并画图": self.plot_merge(valid_csvs)
            else: self.plot_separate(valid_csvs)
            self.log_message("绘图完成！")
        except Exception as e:
            self.log_message(f"[ERROR] 绘图失败: {str(e)}")

    def plot_merge(self, csv_list):
        plt.figure("Merged Load-Slip Curves Comparison", figsize=(10, 6), facecolor="#FFFFFF")
        ax = plt.gca()
        ax.set_facecolor("#FFFFFF")

        for f in csv_list:
            df = pd.read_csv(f)
            plt.plot(df['Slip_mm'], df['Force_kN'], label=os.path.basename(f).replace('_LoadSlip.csv', ''), linewidth=1.5)
        
        plt.xlabel('Slip (mm)', fontdict={'size': 12, 'color': self.fg_color})
        plt.ylabel('Load (kN)', fontdict={'size': 12, 'color': self.fg_color})
        plt.title('Abaqus Post-Processing: Load vs Slip Comparison', fontdict={'size': 14, 'weight': 'bold', 'color': self.fg_color})
        
        plt.grid(True, linestyle='--', alpha=0.6, color="#CCCCCC")
        plt.legend(fontsize=9, loc='best')
        plt.tight_layout()
        plt.show()

    def plot_separate(self, csv_list):
        for f in csv_list:
            df = pd.read_csv(f)
            plt.figure(f"Curve: {os.path.basename(f)}", figsize=(7, 5), facecolor="#FFFFFF")
            plt.plot(df['Slip_mm'], df['Force_kN'], color=self.accent_color, linewidth=2)
            
            plt.xlabel('Slip (mm)', fontdict={'size': 12, 'color': self.fg_color})
            plt.ylabel('Load (kN)', fontdict={'size': 12, 'color': self.fg_color})
            plt.title(os.path.basename(f), fontdict={'size': 12, 'color': self.fg_color})
            plt.grid(True, linestyle=':', color="#CCCCCC")
            plt.tight_layout()
        plt.show()

if __name__ == "__main__":
    app = OdbExtractorPro()
    app.mainloop()
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading
import time
import datetime
import serial
import csv
import webbrowser
import platform
import sys
import os
import numpy as np

# Import existing logic
import thermometer_reader

# --- Dark Mode Colors ---
BG_COLOR = "#2E2E2E"
FG_COLOR = "#FFFFFF"
ACCENT_COLOR = "#007ACC"
ACCENT_HOVER = "#005FA3"
PANEL_BG = "#3C3C3C"
GRAPH_BG = "#2E2E2E" 
TEXT_COLOR = "#E0E0E0"
SUCCESS_COLOR = "#4CAF50"
ERROR_COLOR = "#F44336"
WARNING_COLOR = "#FF9800"

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class ModernThermometerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("RS Pro 1384 Data Logger")
        self.root.geometry("1100x750")
        self.root.configure(bg=BG_COLOR)
        
        # State
        self.is_connected = False
        self.is_recording = False
        self.serial_thread = None
        self.csv_file = None
        self.csv_writer = None
        
        # Data storage for plotting
        self.history_len = 120
        self.times = []
        self.t1_data = []
        self.t2_data = []
        self.t3_data = []
        self.t4_data = []

        # Configure Styles
        self.configure_styles()

        # Main Tab Control
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Tabs
        self.dashboard_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.dashboard_frame, text="  Dashboard  ")
        self.setup_dashboard(self.dashboard_frame)

        self.about_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.about_frame, text="  About  ")
        self.setup_about(self.about_frame)

        # Handle Close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Start Update Loop
        self.update_job = self.root.after(500, self.update_gui)

    def configure_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TFrame", background=BG_COLOR)
        style.configure("TLabel", background=BG_COLOR, foreground=TEXT_COLOR, font=("Segoe UI", 10))
        style.configure("TNotebook", background=BG_COLOR, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL_BG, foreground=TEXT_COLOR, padding=[10, 5], font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", ACCENT_COLOR)], foreground=[("selected", "#FFFFFF")])
        style.configure("TButton", background=ACCENT_COLOR, foreground="#FFFFFF", font=("Segoe UI", 9, "bold"), borderwidth=0)
        style.map("TButton", background=[("active", ACCENT_HOVER)])
        style.configure("TEntry", fieldbackground=PANEL_BG, foreground=TEXT_COLOR, insertcolor=FG_COLOR, borderwidth=1, relief="flat")
        style.configure("Panel.TFrame", background=PANEL_BG, relief="flat")
        style.configure("Card.TFrame", background=PANEL_BG, relief="groove", borderwidth=0)

    def setup_dashboard(self, parent):
        control_frame = ttk.Frame(parent, style="Panel.TFrame", padding="15")
        control_frame.pack(side=tk.TOP, fill=tk.X, padx=0, pady=(0, 10))
        
        ttk.Label(control_frame, text="COM Port:", background=PANEL_BG).pack(side=tk.LEFT, padx=(0, 5))
        self.port_var = tk.StringVar(value="COM16")
        self.port_entry = ttk.Entry(control_frame, textvariable=self.port_var, width=12)
        self.port_entry.pack(side=tk.LEFT, padx=5)
        
        self.btn_connect = ttk.Button(control_frame, text="CONNECT", command=self.toggle_connection, width=12)
        self.btn_connect.pack(side=tk.LEFT, padx=10)
        
        self.btn_record = ttk.Button(control_frame, text="START REC", command=self.toggle_recording, state=tk.DISABLED, width=12)
        self.btn_record.pack(side=tk.LEFT, padx=5)
        
        self.status_label = ttk.Label(control_frame, text="DISCONNECTED", background=PANEL_BG, foreground=ERROR_COLOR, font=("Segoe UI", 9, "bold"))
        self.status_label.pack(side=tk.RIGHT, padx=10)

        readout_frame = ttk.Frame(parent)
        readout_frame.pack(side=tk.TOP, fill=tk.X, pady=5)
        
        self.temp_labels = {}
        colors = ['#FF5252', '#69F0AE', '#448AFF', '#FFAB40']
        for i in range(1, 5):
            card = ttk.Frame(readout_frame, style="Card.TFrame", padding="15")
            card.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=5)
            ttk.Label(card, text=f"CHANNEL {i}", background=PANEL_BG, foreground=colors[i-1], font=("Segoe UI", 9, "bold")).pack(anchor="w")
            self.temp_labels[i] = ttk.Label(card, text="--.- °C", background=PANEL_BG, foreground=FG_COLOR, font=("Segoe UI", 28, "bold"))
            self.temp_labels[i].pack(pady=(5, 0))

        self.create_dark_graph(parent)

    def create_dark_graph(self, parent):
        plt.style.use('dark_background')
        self.fig, self.ax = plt.subplots(figsize=(8, 4), dpi=100)
        self.fig.patch.set_facecolor(BG_COLOR)
        self.ax.set_facecolor(BG_COLOR)
        self.ax.set_title("Live Temperature Data", color=TEXT_COLOR, pad=15)
        self.ax.set_xlabel("Time (s)", color=TEXT_COLOR)
        self.ax.set_ylabel("Temperature (°C)", color=TEXT_COLOR)
        self.ax.grid(True, color="#444444", linestyle='--', linewidth=0.5)
        self.ax.spines['top'].set_visible(False)
        self.ax.spines['right'].set_visible(False)
        self.ax.spines['bottom'].set_color('#666666')
        self.ax.spines['left'].set_color('#666666')
        self.ax.tick_params(colors=TEXT_COLOR)
        self.lines = {}
        colors = ['#FF5252', '#69F0AE', '#448AFF', '#FFAB40']
        for i in range(1, 5):
            self.lines[i], = self.ax.plot([], [], label=f"T{i}", color=colors[i-1], linewidth=2)
        self.ax.legend(loc='upper left', facecolor=PANEL_BG, edgecolor=PANEL_BG, labelcolor=TEXT_COLOR)
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        self.canvas.draw()
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=BG_COLOR, highlightthickness=0)
        widget.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=0, pady=10)

    def setup_about(self, parent):
        container = ttk.Frame(parent, padding="40")
        container.pack(fill=tk.BOTH, expand=True)
        ttk.Label(container, text="Embedism Thermometer Logger", font=("Segoe UI", 24, "bold"), foreground=FG_COLOR).pack(pady=(0, 10))
        ttk.Label(container, text="v1.0.0", font=("Segoe UI", 12), foreground="#888888").pack(pady=(0, 20))
        link_label = tk.Label(container, text="Visit Embedism.com", font=("Segoe UI", 12, "underline"), fg=ACCENT_COLOR, bg=BG_COLOR, cursor="hand2")
        link_label.pack(pady=5)
        link_label.bind("<Button-1>", lambda e: webbrowser.open("https://embedism.com"))
        license_frame = ttk.Frame(container, style="Panel.TFrame", padding="20")
        license_frame.pack(fill=tk.BOTH, expand=True, pady=30)
        scrollbar = ttk.Scrollbar(license_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_area = tk.Text(license_frame, height=10, bg=PANEL_BG, fg=TEXT_COLOR, font=("Consolas", 9), relief="flat", yscrollcommand=scrollbar.set, borderwidth=0)
        text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=text_area.yview)
        try:
            with open(resource_path("LICENSE.md"), "r") as f:
                text_area.insert(tk.END, f.read())
        except:
            text_area.insert(tk.END, "LICENSE.md not found.")
        text_area.config(state=tk.DISABLED)

    def toggle_connection(self):
        if not self.is_connected:
            port = self.port_var.get()
            try:
                thermometer_reader.stop_event.clear()
                self.serial_thread = threading.Thread(target=thermometer_reader.read_thermometer, kwargs={'port': port})
                self.serial_thread.daemon = True
                self.serial_thread.start()
                self.is_connected = True
                self.btn_connect.config(text="DISCONNECT")
                self.btn_record.config(state=tk.NORMAL)
                self.status_label.config(text=f"CONNECTED: {port}", foreground=SUCCESS_COLOR)
            except Exception as e:
                messagebox.showerror("Connection Error", str(e))
        else:
            thermometer_reader.stop_event.set()
            # Wait for thread to finish briefly
            if self.serial_thread:
                self.serial_thread.join(timeout=1.0)
            if self.is_recording: self.toggle_recording()
            self.is_connected = False
            self.btn_connect.config(text="CONNECT")
            self.btn_record.config(state=tk.DISABLED)
            self.status_label.config(text="DISCONNECTED", foreground=ERROR_COLOR)

    def toggle_recording(self):
        if not self.is_recording:
            filename = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
            if filename:
                try:
                    self.csv_file = open(filename, 'w', newline='')
                    self.csv_writer = csv.writer(self.csv_file)
                    self.csv_writer.writerow(["Timestamp", "System Time", "T1 (C)", "T2 (C)", "T3 (C)", "T4 (C)"])
                    self.is_recording = True
                    self.btn_record.config(text="STOP REC")
                    self.status_label.config(text="RECORDING...", foreground=WARNING_COLOR)
                except Exception as e:
                    messagebox.showerror("File Error", str(e))
        else:
            self.is_recording = False
            if self.csv_file: self.csv_file.close(); self.csv_file = None
            self.btn_record.config(text="START REC")
            self.status_label.config(text="CONNECTED", foreground=SUCCESS_COLOR)

    def on_closing(self):
        # Cancel scheduled GUI updates
        if self.update_job:
            self.root.after_cancel(self.update_job)
            self.update_job = None

        # Force a stop of the serial thread
        thermometer_reader.stop_event.set()
        if self.serial_thread:
            self.serial_thread.join(timeout=0.5)
        if self.is_recording:
            self.toggle_recording()
        
        # Give a moment for objects to settle
        self.root.after(100, self.root.destroy)

    def update_gui(self):
        if self.is_connected:
            for i in range(1, 5):
                temp_c = thermometer_reader.latest_readings[i]["c"]
                self.temp_labels[i].config(text=f"{temp_c:.1f} °C" if temp_c is not None else "--.- °C")
            
            if self.is_recording and self.csv_writer:
                now = datetime.datetime.now()
                self.csv_writer.writerow([now.timestamp(), now.strftime("%Y-%m-%d %H:%M:%S"), thermometer_reader.latest_readings[1]["c"], thermometer_reader.latest_readings[2]["c"], thermometer_reader.latest_readings[3]["c"], thermometer_reader.latest_readings[4]["c"]])
            
            curr = time.time()
            self.times.append(curr)
            for i in range(1, 5):
                val = thermometer_reader.latest_readings[i]["c"]
                # Use NaN for plotting disconnected points (Matplotlib creates gaps)
                getattr(self, f"t{i}_data").append(val if val is not None else np.nan)

            if len(self.times) > self.history_len:
                for d in [self.times, self.t1_data, self.t2_data, self.t3_data, self.t4_data]: d.pop(0)
            
            if self.times:
                rel = [t - self.times[0] for t in self.times]
                for i in range(1, 5): 
                    self.lines[i].set_data(rel, getattr(self, f"t{i}_data"))
                self.ax.relim(); self.ax.autoscale_view(); self.canvas.draw()

            if thermometer_reader.stop_event.is_set() and self.is_connected:
                 # Check if it died unexpectedly
                 if not self.serial_thread.is_alive():
                    self.toggle_connection()
                    messagebox.showwarning("Disconnected", "Serial connection lost.")
        
        self.update_job = self.root.after(1000, self.update_gui)

if __name__ == "__main__":
    root = tk.Tk()
    app = ModernThermometerGUI(root)
    root.mainloop()

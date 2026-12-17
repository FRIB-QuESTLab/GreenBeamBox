# -*- coding: utf-8 -*-
"""
Created on Fri Oct  2 16:16:36 2026

@author: QUESTLAB
"""

#Necessary Imports
import tkinter
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import (FigureCanvasTkAgg, NavigationToolbar2Tk)
from matplotlib.backend_bases import key_press_handler
from matplotlib.figure import Figure
import os
import numpy as np
from datetime import datetime
import threading

# -*- coding: utf-8 -*-
"""
Created on Fri Oct  2 15:14:12 2026

@author: mikisilv
"""

import serial
import time
from datetime import datetime
import os


class Lakeshore_218:
    def __init__(self, com_str):
        self.ser = serial.Serial(
            port=com_str,
            baudrate=9600,
            bytesize=serial.SEVENBITS,
            parity=serial.PARITY_ODD,
            timeout=2)
        
    def get_single_8channel_temp(self, ser):
        data = []
        for i in range(1,9):
            write_str = 'KRDG?' + str(i) + '\r\n'
            ser.write(write_str.encode('utf-8'))
            data.append(float(ser.readline().decode("utf-8").lstrip("+")))
        return data

    def make_today_string(self):
        now_object = datetime.now()
        today_string = str(now_object.year) + '-' + str(now_object.month) + '-' + str(now_object.day)
        return today_string
    
    def make_timestamp_string(self):
        now_object = datetime.now()
        timestamp_string = str(now_object.hour) + ':' + str(now_object.minute) + ':' + str(now_object.second)
        return timestamp_string
    
    def acquire(self, save_dir, dt=60, stop_event=None):
        try:
            os.makedirs(save_dir, exist_ok=True)
            while stop_event is None or not stop_event.is_set():
                file_path = os.path.join(save_dir, f"{self.make_today_string()}.txt")
                with open(file_path, 'a') as f:
                    data = self.get_single_8channel_temp(self.ser)
                    data = [self.make_timestamp_string()] + data
                    f.write(','.join(map(str, data)))
                    f.write('\n')
                    print(','.join(map(str, data)))
                
                if stop_event is not None:
                    stop_event.wait(dt)
                else:
                    time.sleep(dt)
        except KeyboardInterrupt:
            print("Loop stopped by user.")
            self.stop()            
            f.close()
        
        except ValueError:
            print("Value Error, check if Lakeshore device is disconnected from computer")
            self.stop()            
            f.close()
    

    def stop(self):
        self.ser.close()

class Agilent_xgs_600:
    def __init__(self, com_str):
        self.ser = serial.Serial(
            port=com_str,
            baudrate=9600,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=1)
        
    def make_timestamp_string(self):
        return datetime.now().strftime("%H:%M:%S")
    
    def make_today_string(self):
        now_object = datetime.now()
        today_string = str(now_object.year) + '-' + str(now_object.month) + '-' + str(now_object.day)
        return today_string
    
    def get_gauge_data(self, ser):
        data = []
        ser.reset_input_buffer()
        ser.write("#000F\r".encode("ascii"))
        time.sleep(0.2)
    
        resp = ser.read(ser.in_waiting or 1)
        decoded = resp.decode("ascii", errors="replace").strip()
    
        if decoded.startswith(">"):
            decoded = decoded[1:]
    
        fields = decoded.split(",")
    
        for f in fields:
            try:
                data.append(float(f.strip()))
            except ValueError:
                data.append(0.0) # channels without readings will be "zero" not "nan" for graphing reasons
    
        return data
    
    def acquire(self, save_dir, dt=60, stop_event=None):
        try:
            os.makedirs(save_dir, exist_ok=True)
            while stop_event is None or not stop_event.is_set():
                file_path = os.path.join(save_dir, f"{self.make_today_string()}.txt")
                with open(file_path, 'a') as f:
                    data = self.get_gauge_data(self.ser)
                    data = [self.make_timestamp_string()] + data
                    line = ','.join(map(str, data))
                    f.write(line + '\n')
                    print(line)
                
                if stop_event is not None:
                    stop_event.wait(dt)
                else:
                    time.sleep(dt)
                    
            print("     XGS-600 acquisition stopped by user.")
            self.stop()
                
        except KeyboardInterrupt:
            print("Loop stopped by user.")
            self.stop()
            
        except Exception as e:
            print(f"Agilent XGS-600 error: {e}")
            self.stop()
            
    def stop(self):
        if hasattr(self, 'ser') and self.ser.is_open:
            self.ser.close()
            
#Create Class
class Temp_GUI:
    def __init__(self, root):
        self.root = root
        self.root.title('CBGB Temp monitor')
        self.lakeshore_stop_event = threading.Event()
        self.lakeshore_running = False
        self.agilent_stop_event = threading.Event()
        self.agilent_running = False
        
        # Initialize Files
        self.current_temp_file = None
        self.current_pressure_file = None

	    # Manual y-axis limits
        self.temp_ymin = 0
        self.temp_ymax = 315

        self.pressure_ymin = 1e-7
        self.pressure_ymax = 1e1
        
        # Individual y-axis limits for each plot
        self.individual_ylim = {
            "temp_ch1": [self.temp_ymin, self.temp_ymax],
            "temp_ch2": [self.temp_ymin, self.temp_ymax],
            "temp_ch3": [self.temp_ymin, self.temp_ymax],
            "temp_ch4": [self.temp_ymin, self.temp_ymax],
            "temp_ch5": [self.temp_ymin, self.temp_ymax],
            "temp_ch6": [self.temp_ymin, self.temp_ymax],
            "temp_ch7": [self.temp_ymin, self.temp_ymax],
            "temp_ch8": [self.temp_ymin, self.temp_ymax],
            "temp_all":  [self.temp_ymin, self.temp_ymax],

            "pressure_ch1": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch2": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch3": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch4": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch5": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch6": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch7": [self.pressure_ymin, self.pressure_ymax],
            "pressure_ch8": [self.pressure_ymin, self.pressure_ymax],
            "pressure_all":  [self.pressure_ymin, self.pressure_ymax]
            }

        # Set screen width to autosize
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        fig_w = (screen_w / 2) / 100
        fig_grid_h = (screen_h * 0.65) / 100
        fig_summary_h = (screen_h * 0.30) / 100

        # Adding Horizontal and Vertical Scrollbars
        container = tkinter.Frame(root)
        container.grid(row=0, column=0, sticky="nsew")

        self.canvas = tkinter.Canvas(container)
        v_scrollbar = tkinter.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        h_scrollbar = tkinter.Scrollbar(container, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)

        v_scrollbar.pack(side="right", fill="y")
        h_scrollbar.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        
        # Create Searchbar
        self.outer_frame = tkinter.Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.outer_frame, anchor="nw")
        self.outer_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(0, weight=1)

        # Quit Button (row 0)
        self.quit = tkinter.Button(self.outer_frame, text="Quit", command=self._quit)
        self.quit.grid(row=0, column=0, sticky="w", padx=5, pady=5)
        
        #  Lakeshore Button (row 0)
        # Lakeshore Button (row 0)
    
        # --- LAKESHORE BUTTON + INDEPENDENT DT INPUT (INSIDE __init__) ---
        self.Lakeshore_button = tkinter.Button(
            self.root,
            text="Lakeshore218",
            command=self.toggle_lakeshore
        )
        self.Lakeshore_button.grid(row=2, column=2, padx=5, pady=2, sticky="ew")

        tkinter.Label(self.root, text="Lakeshore dt (s):").grid(row=2, column=3, padx=(5, 2), pady=2)
        self.lakeshore_dt_entry = tkinter.Entry(self.root, width=6)
        self.lakeshore_dt_entry.insert(0, "30")
        self.lakeshore_dt_entry.grid(row=2, column=4, padx=(0, 5), pady=2)

        # --- AGILENT BUTTON + INDEPENDENT DT INPUT (INSIDE __init__) ---
        self.Agilent_button = tkinter.Button(
            self.root,
            text="Agilent XGS-600",
            command=self.toggle_agilent
        )
        self.Agilent_button.grid(row=3, column=2, padx=5, pady=2, sticky="ew")

        tkinter.Label(self.root, text="Agilent dt (s):").grid(row=3, column=3, padx=(5, 2), pady=2)
        self.agilent_dt_entry = tkinter.Entry(self.root, width=6)
        self.agilent_dt_entry.insert(0, "60")
        self.agilent_dt_entry.grid(row=3, column=4, padx=(0, 5), pady=2)   

        # Search bars (row 1)
        self._build_searchbar(column=0, label="Temp file (YYYY-MM-DD):", attr="temp_search")
        self._build_searchbar(column=1, label="Pressure file (YYYY-MM-DD):", attr="pressure_search")
        
        # Section Headings (row 2)
        tkinter.Label(self.outer_frame, text="Temperature", font=("Arial", 14, "bold")).grid(row=2, column=0)
        tkinter.Label(self.outer_frame, text="Pressure", font=("Arial", 14, "bold")).grid(row=2, column=1)

        # Y-axis controls
        self._build_ylim_controls(column=0, kind="temp", default_min=self.temp_ymin, default_max=self.temp_ymax)
        self._build_ylim_controls(column=1, kind="pressure", default_min=self.pressure_ymin, default_max=self.pressure_ymax)

        # Individual y_axis controls
        self._build_individual_ylim_controls()

        # First figure (Temp channels)
        self.fig, self.ax = plt.subplots(3, 3, figsize=(fig_w, fig_grid_h), dpi=100)
        self.canvas_fig1 = FigureCanvasTkAgg(self.fig, master=self.outer_frame)
        self.canvas_fig1.get_tk_widget().grid(row=4, column=0)

        # Second figure (Pressure all)
        self.fig2, self.ax2 = plt.subplots(1, 1, figsize=(fig_w, fig_summary_h), dpi=100)
        self.canvas_fig2 = FigureCanvasTkAgg(self.fig2, master=self.outer_frame)
        self.canvas_fig2.get_tk_widget().grid(row=5, column=0)

        # Third figure (Pressure channels)
        self.fig3, self.ax3 = plt.subplots(3, 3, figsize=(fig_w, fig_grid_h), dpi=100)
        self.canvas_fig3 = FigureCanvasTkAgg(self.fig3, master=self.outer_frame)
        self.canvas_fig3.get_tk_widget().grid(row=4, column=1)

        # Fourth figure (Temp all)
        self.fig4, self.ax4 = plt.subplots(1, 1, figsize=(fig_w, fig_summary_h), dpi=100)
        self.canvas_fig4 = FigureCanvasTkAgg(self.fig4, master=self.outer_frame)
        self.canvas_fig4.get_tk_widget().grid(row=5, column=1)

        self._update_plots()
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.after(250, self._autosize_window)

    def get_dt(self, entry_widget, default=30.0):
        try:
            val = float(entry_widget.get())
            return val if val > 0 else default
        except ValueError:
            print(f"Invalid dt value; defaulting to {default}s.")
            return default

    def toggle_lakeshore(self):
        if not getattr(self, 'lakeshore_running', False):
            self.lakeshore_running = True
            self.lakeshore_stop_event = threading.Event()
            self.Lakeshore_button.config(text="Stop Lakeshore218", bg="salmon")
            self.lakeshore_dt_entry.config(state="disabled")
            
            thread = threading.Thread(target=self.Lakeshore, daemon=True)
            thread.start()
        else:
            self.lakeshore_stop_event.set()
            self.Lakeshore_button.config(state="disabled", text="Stopping...")

    def Lakeshore(self):
        lake_218 = None
        try:
            lake_218 = Lakeshore_218(com_str='COM6')
            lake_218.acquire(
                r'I:\QuESTlab\Data\GreenBeamBox\slow_monitoring_acquisition\lakeshore_218', 
                dt=self.get_dt(self.lakeshore_dt_entry, default=30.0), 
                stop_event=self.lakeshore_stop_event
            )
        except Exception as e:
            print(f"Lakeshore218 error: {e}")
        finally:
            self.lakeshore_running = False
            self.root.after(0, lambda: (
                self.Lakeshore_button.config(state="normal", text="Lakeshore218", bg="SystemButtonFace"),
                self.lakeshore_dt_entry.config(state="normal")
            ))

    def toggle_agilent(self):
        if not getattr(self, 'agilent_running', False):
            self.agilent_running = True
            self.agilent_stop_event = threading.Event()
            self.Agilent_button.config(text="Stop Agilent XGS-600", bg="salmon")
            self.agilent_dt_entry.config(state="disabled")
            
            thread = threading.Thread(target=self.Agilent, daemon=True)
            thread.start()
        else:
            self.agilent_stop_event.set()
            self.Agilent_button.config(state="disabled", text="Stopping...")

    def Agilent(self):
        ag_xgs600 = None
        try:
            ag_xgs600 = Agilent_xgs_600(com_str='COM8')
            ag_xgs600.acquire(
                r'I:\QuESTlab\Data\GreenBeamBox\slow_monitoring_acquisition\agilent_xgs_600', 
                dt=self.get_dt(self.agilent_dt_entry, default=60.0), 
                stop_event=self.agilent_stop_event
            )
        except Exception as e:
            print(f"Agilent XGS-600 error: {e}")
        finally:
            self.agilent_running = False
            self.root.after(0, lambda: (
                self.Agilent_button.config(state="normal", text="Agilent XGS-600", bg="SystemButtonFace"),
                self.agilent_dt_entry.config(state="normal")
            ))            
    def _quit(self):
        if hasattr(self, 'lakeshore_stop_event'):
            self.lakeshore_stop_event.set()
        if hasattr(self, 'agilent_stop_event'):
            self.agilent_stop_event.set()
        self.root.quit()
        self.root.destroy()            
    def _build_individual_ylim_controls(self):
        frame = tkinter.LabelFrame(self.outer_frame, text="Individal Y-axis Limits")
        frame.grid(row=6, column=0, columnspan=2, sticky="w", padx=5, pady=5)

        # Dropdownn for selecting plot
        tkinter.Label(frame, text="Plot:").pack(side="left", padx=3)
        self.plot_choice = tkinter.StringVar(value="temp_ch1")
        self.plot_dropdown = tkinter.OptionMenu(frame, self.plot_choice, *self.individual_ylim.keys(), command=self._load_individual_ylim)
        self.plot_dropdown.pack(side="left", padx=3)

        # Minimum limit
        tkinter.Label(frame, text="Y min:").pack(side="left", padx=3)
        self.individual_ymin_entry = tkinter.Entry(frame, width=10)
        self.individual_ymin_entry.pack(side="left", padx=3)

        # Maximum limit
        tkinter.Label(frame, text="Y max:").pack(side="left", padx=3)
        self.individual_ymax_entry = tkinter.Entry(frame, width=10)
        self.individual_ymax_entry.pack(side="left", padx=3)

        # Apply button
        tkinter.Button(frame, text="Set", command=self._set_individual_ylim).pack(side="left", padx=5)

        # Fill entries with inital limits
        self._load_individual_ylim("temp_ch1")

    def _load_individual_ylim(self, selected_plot):
        ymin, ymax = self.individual_ylim[selected_plot]
        self.individual_ymin_entry.delete(0, tkinter.END)
        self.individual_ymin_entry.insert(0, str(ymin))
        self.individual_ymax_entry.delete(0, tkinter.END)
        self.individual_ymax_entry.insert(0, str(ymax))

    def _set_individual_ylim(self):
        selected_plot = self.plot_choice.get()
        try:
            ymin = float(self.individual_ymin_entry.get())
            ymax = float(self.individual_ymax_entry.get())
            if ymin >= ymax:
                raise ValueError
            # Pressure plots use logarithmic y-axis
            if selected_plot.startswith("pressure_") and ymin <= 0:
                raise ValueError

            # Save the new plot limits
            self.individual_ylim[selected_plot] = [ymin, ymax]
            self._update_plots()

        except ValueError:
            print("Invalid y-axis limits for the selected plot.")

    def _build_ylim_controls(self, column, kind, default_min, default_max):
        frame = tkinter.Frame(self.outer_frame)
        frame.grid(row=3, column=column, sticky="w", padx=5, pady=4)

        tkinter.Label(frame, text="Y min:").pack(side="left")

        ymin_entry = tkinter.Entry(frame, width=10)
        ymin_entry.insert(0, str(default_min))
        ymin_entry.pack(side="left", padx=3)

        tkinter.Label(frame, text="Y max:").pack(side="left")

        ymax_entry = tkinter.Entry(frame, width=10)
        ymax_entry.insert(0, str(default_max))
        ymax_entry.pack(side="left", padx=3)

        if kind == "temp":
            self.temp_ymin_entry = ymin_entry
            self.temp_ymax_entry = ymax_entry
            button = tkinter.Button(frame, text="Set", command=self._set_temp_ylim)
        else:
            self.pressure_ymin_entry = ymin_entry
            self.pressure_ymax_entry = ymax_entry
            button = tkinter.Button(frame, text="Set", command=self._set_pressure_ylim)

        button.pack(side="left", padx=5)

    def _set_temp_ylim(self):
        try:
            ymin = float(self.temp_ymin_entry.get())
            ymax = float(self.temp_ymax_entry.get())

            if ymin >= ymax:
                raise ValueError

            self.temp_ymin = ymin
            self.temp_ymax = ymax

            for key in self.individual_ylim:
                if key.startswith("temp_"):
                    self.individual_ylim[key] = [ymin, ymax]

            self._update_plots()

        except ValueError:
            print("Invalid temperature y-axis limits.")

    def _set_pressure_ylim(self):
        try:
            ymin = float(self.pressure_ymin_entry.get())
            ymax = float(self.pressure_ymax_entry.get())

            if ymin <= 0 or ymin >= ymax:
                raise ValueError

            self.pressure_ymin = ymin
            self.pressure_ymax = ymax

            for key in self.individual_ylim:
                if key.startswith("pressure_"):
                    self.individual_ylim[key] = [ymin, ymax]

            self._update_plots()

        except ValueError:
            print("Invalid pressure y-axis limits.")

    # Make Typing in the Searchbar Do Something
    def _build_searchbar(self, column, label, attr):
        frame = tkinter.Frame(self.outer_frame)
        frame.grid(row=1, column=column, sticky="w", padx=5, pady=4)

        tkinter.Label(frame, text=label).pack(side="left")

        entry = tkinter.Entry(frame, width=14)
        entry.pack(side="left", padx=4)
        setattr(self, attr, entry)  # e.g. self.temp_search, self.pressure_search

        kind = "temp" if "temp" in attr else "pressure"
        btn = tkinter.Button(frame, text="Search", command=lambda k=kind: self._search_file(k))
        btn.pack(side="left")

        # Allow pressing Enter in the box to trigger search
        entry.bind("<Return>", lambda e, k=kind: self._search_file(k))

        # Status label to show found/not-found feedback
        status = tkinter.Label(frame, text="", width=22, anchor="w", fg="gray")
        status.pack(side="left", padx=4)
        setattr(self, f"{attr}_status", status)
        
    # Make that Something looking in these file paths for a specific type of file
    def _search_file(self, kind):
        import glob, os
        # Base Directories
        # temp_dir = r"C:\Users\zachn\OneDrive\Desktop\Temperature"
        # pressure_dir =r"C:\Users\zachn\OneDrive\Desktop\Pressure"
        temp_dir     = r"I:\QuESTlab\Data\GreenBeamBox\slow_monitoring_acquisition\lakeshore_218"
        pressure_dir = r"I:\QuESTlab\Data\GreenBeamBox\slow_monitoring_acquisition\agilent_xgs_600"
        

        # Search Temperature Directory
        if kind == "temp":
            date_str     = self.temp_search.get().strip()
            status_label = self.temp_search_status
            search_dir   = temp_dir
        # Search Pressure Directory
        else:
            date_str     = self.pressure_search.get().strip()
            status_label = self.pressure_search_status
            search_dir   = pressure_dir
        # If date is not entered, turn text red to show unavailability
        if not date_str:
            status_label.config(text="Enter a date first.", fg="red")
            return
            
        # Match text in searchbar to file
        matches = glob.glob(os.path.join(search_dir, f"*{date_str}*.txt"))

        # If there arent any matches, display that for clarity
        if not matches:
            status_label.config(text=f"No file found for {date_str}", fg="red")
        # Otherwise, turn text green, and create an access point to that file
        else:
            filepath = matches[0]
            status_label.config(text=os.path.basename(filepath), fg="green")
            
            if kind == "temp":
                self.current_temp_file = filepath
            else:
                self.current_pressure_file = filepath
                
            # Trigger the plots to refresh with the new file
            self._update_plots()

    def _autosize_window(self):
        self.root.update_idletasks()
        self.root.state('zoomed')

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _quit(self):
        self.root.quit()
        self.root.destroy()

    # Given a temp filepath, break the data into channels
    def get_temp_from_txt(self, filepath):
        f = open(filepath, 'r')
        a = f.readlines()
        f.close()
        
        t = []
        ch1 = []
        ch2 = []
        ch3 = []
        ch4 = []
        ch5 = []
        ch6 = []
        ch7 = []
        ch8 = []
        
        for i in range(len(a)):
            b = a[i].strip().split(',')
            t.append(b[0])
            ch1.append(float(b[1]))
            ch2.append(float(b[2]))
            ch3.append(float(b[3]))
            ch4.append(float(b[4]))
            ch5.append(float(b[5]))
            ch6.append(float(b[6]))
            ch7.append(float(b[7]))
            ch8.append(float(b[8]))
    
        t_seconds = []
        for i in range(len(t)):
            temp = t[i].split(':')
            seconds = float(temp[0])*3600 + float(temp[1])*60 + float(temp[2])
            t_seconds.append(seconds)
            
        t_seconds = np.array(t_seconds)
        ch1 = np.array(ch1)
        ch2 = np.array(ch2)
        ch3 = np.array(ch3)
        ch4 = np.array(ch4)
        ch5 = np.array(ch5)
        ch6 = np.array(ch6)
        ch7 = np.array(ch7)
        ch8 = np.array(ch8)
    
        return t_seconds, ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8

    # Given a pressure filepath, break it into channels
    def get_pressure_from_txt(self, filepath):
        with open(filepath, 'r') as f:
            a = f.readlines()

        t = []
        ch = [[] for _ in range(8)]

        for line in a:
            b = line.strip().split(',')
            t.append(b[0])
    
            for i in range(8):
                ch[i].append(float(b[i+1]))
    
        t_seconds = []
        for i in range(len(t)):
            pres = t[i].split(':')
            seconds = float(pres[0])*3600 + float(pres[1])*60 + float(pres[2])
            t_seconds.append(seconds)
    
        t_seconds = np.array(t_seconds)
    
        for i in range(8):
            ch[i] = np.array(ch[i])
    
        return t_seconds, ch

    # Plot channel data function
    def plot_channel_data(self, ax, ch_array, ch_label, t, ylim1, ylim2, ylabel, xlim1=8):
        ax.plot(t, ch_array, '.')
        ax.set_title(ch_label)
        ax.set_ylabel(ylabel)
        ax.set_xlabel('Time (hours)')
        ax.set_ylim(ylim1, ylim2)
        ax.set_xlim(left=xlim1)
        ax.grid()
        # plt.gca().invert_yaxis()   # Invert the y-axis
        # plt.gca().yaxis.set_major_locator(MaxNLocator(nbins=10))

    def plot_channel_data_pressure(self, ax, ch_array, ch_label, t, ylim1, ylim2, ylabel, xlim1=8):
        ax.plot(t, ch_array, '.')
        ax.set_title(ch_label)
        ax.set_ylabel(ylabel)
        ax.set_xlabel('Time (hours)')
        ax.set_ylim(ylim1, ylim2)
        ax.set_xlim(left=xlim1)
        ax.set_yscale('log')
        ax.grid()
        # plt.gca().invert_yaxis()   # Invert the y-axis
        # plt.gca().yaxis.set_major_locator(MaxNLocator(nbins=10))
        
    # Plot all channels on the same plot function
    def plot_all_channels(self, ax, all_channels, t, ylim1, ylim2, xlim1=8):
        for i in range(8):
            ax.plot(t, all_channels[i], '.', label='ch'+str(i+1))
            
        ax.set_title('All Channels')
        ax.set_xlabel('Time (hours)')
        ax.set_ylabel('Pressure (Torr)')
        ax.set_ylim(ylim1, ylim2)
        ax.set_xlim(left=xlim1)
        ax.grid()
        ax.legend()

    def plot_all_channels_pressure(self, ax, all_channels, t, ylim1, ylim2, xlim1=8):
        for i in range(8):
            ax.plot(t, all_channels[i], '.', label='ch'+str(i+1))
            
        ax.set_title('All Channels')
        ax.set_xlabel('Time (hours)')
        ax.set_ylabel('Pressure (Torr)')
        ax.set_ylim(ylim1, ylim2)
        ax.set_xlim(left=xlim1)
        ax.set_yscale('log')
        ax.grid()
        ax.legend()

    # Update the plots, given the prompting in the searchbar, to display the data
    def _update_plots(self):
        for ax_row in self.ax: 
            for a in ax_row: a.clear()
        for ax_row in self.ax3: 
            for a in ax_row: a.clear()
        self.ax2.clear()
        self.ax4.clear()
    
        left_xaxis_lim = 9.5
        
        if self.current_temp_file and os.path.exists(self.current_temp_file):
            temp_limits = self.individual_ylim

            data1 = self.get_temp_from_txt(self.current_temp_file)
            t_hours = data1[0] / 3600
            all_channels = data1[1:] 

            self.plot_all_channels(self.ax2, all_channels, t_hours, *temp_limits["temp_all"], left_xaxis_lim)
            self.ax2.set_ylabel('Temperature (Kelvin)')
            self.plot_channel_data(self.ax[0,1], all_channels[0], 'ch1', t_hours, *temp_limits["temp_ch1"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[0,2], all_channels[1], 'ch2', t_hours, *temp_limits["temp_ch2"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[1,0], all_channels[2], 'ch3', t_hours, *temp_limits["temp_ch3"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[1,1], all_channels[3], 'ch4', t_hours, *temp_limits["temp_ch4"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[1,2], all_channels[4], 'ch5', t_hours, *temp_limits["temp_ch5"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[2,0], all_channels[5], 'ch6', t_hours, *temp_limits["temp_ch6"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[2,1], all_channels[6], 'ch7', t_hours, *temp_limits["temp_ch7"], 'Temperature (Kelvin)', left_xaxis_lim)
            self.plot_channel_data(self.ax[2,2], all_channels[7], 'ch8', t_hours, *temp_limits["temp_ch8"], 'Temperature (Kelvin)', left_xaxis_lim)

        if self.current_pressure_file and os.path.exists(self.current_pressure_file):
            pressure_limits = self.individual_ylim
            
            pressure_data = self.get_pressure_from_txt(self.current_pressure_file)
            t_pres_hours = pressure_data[0] / 3600
            pres_channels = pressure_data[1]
           
            self.plot_all_channels_pressure(self.ax4, pres_channels, t_pres_hours, *pressure_limits["pressure_all"], left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[0,1], pres_channels[0], 'ch1', t_pres_hours, *pressure_limits["pressure_ch1"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[0,2], pres_channels[1], 'ch2', t_pres_hours, *pressure_limits["pressure_ch2"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[1,0], pres_channels[2], 'ch3', t_pres_hours, *pressure_limits["pressure_ch3"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[1,1], pres_channels[3], 'ch4', t_pres_hours, *pressure_limits["pressure_ch4"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[1,2], pres_channels[4], 'ch5', t_pres_hours, *pressure_limits["pressure_ch5"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[2,0], pres_channels[5], 'ch6', t_pres_hours, *pressure_limits["pressure_ch6"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[2,1], pres_channels[6], 'ch7', t_pres_hours, *pressure_limits["pressure_ch7"], 'Pressure (Torr)', left_xaxis_lim)
            self.plot_channel_data_pressure(self.ax3[2,2], pres_channels[7], 'ch8', t_pres_hours, *pressure_limits["pressure_ch8"], 'Pressure (Torr)', left_xaxis_lim)

        self.fig.tight_layout()
        self.fig3.tight_layout()
        self.canvas_fig1.draw()
        self.canvas_fig2.draw()
        self.canvas_fig3.draw()
        self.canvas_fig4.draw()
        
        # Refresh and loop so that we'll always get current data
        self.root.after(15000, self._update_plots)
        
        
        
root = tkinter.Tk()
app = Temp_GUI(root)
root.mainloop()
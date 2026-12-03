import matplotlib as mpl
mpl.rcParams['text.usetex'] = False
mpl.use("module://mplcairo.macosx")
from nanovna import *
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib import animation
from matplotlib.widgets import Button
import matplotlib
import warnings
from types import SimpleNamespace
import time
import cv2
import skrf
import glob
import os
import subprocess
from collections import Counter
from tqdm import tqdm
import joblib
import threading
from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor

win = 3
REC_FRAMES = 70  # frames per recording; Record stops by itself after this many

# On-screen buttons, one row per group: (group name, [(button text, key it stands in for in on_press)])
BUTTON_ROWS = [
    ("View", [("Return Loss", "view:sweep"), ("Spectrogram", "view:spectrogram"),
              ("Smith Chart", "view:smith")]),
    ("Signal Subtraction", [("1s Sliding Window", "v"), ("Current Frame", "j")]),
    ("Recording", [("Record", " "), ("Clear", "r"), ("Save", "S"), ("Load", "load")]),
    ("Label", [(str(d), str(d)) for d in range(10)]),  # sub-row of Recording: the label Record uses
    ("Live Classification", [("Train", "T"), ("Classify", "C"), ("Save Model", "save_model")]),
]
BUTTON_AREA = 0.27    # fraction of the figure height reserved for the buttons
BUTTON_LEFT = 0.22    # buttons start here; the group names sit to the left
BUTTON_MAX_W = 0.165  # widest a single button gets
SUB_ROWS = {"Label"}  # rows drawn indented, as a sub-row of the row above
SUB_INDENT = 0.05
BTN_OFF, BTN_ON, BTN_HOVER = "#333333", "#1f6fd0", "#555555"
BTN_DISABLED = "#161616"  # a button that cannot be used right now
BTN_REC = "#d0312d"  # the Record button while recording
SUB_NAMES = {None: "off", "window": "1s Sliding Window", "frame": "Current Frame"}

class dotdict(dict):
    """dot.notation access to dictionary attributes"""
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__

def get_vna_devices(opt):
    nv = []
    ports = getport_all()
    cnt = 0
    for p in ports:
        device = NanoVNAV2(p)
        # device.set_frequencies(start = opt.start, stop = opt.stop, points = opt.points)
        nv.append(VNAObject(dotdict(opt.__dict__.copy()), device))
    return nv

class VNAObject():
    def __init__(self, opt, device):
        self.device = device
        self.opt = opt
        self.calON = True
        self.port_number = 0
        self.init_vna()
        if self.calON:
            self.set_calibration()

    def init_vna(self, start=None, stop=None, points=None):
        if start is None:
            start = self.opt.start
        if stop is None:
            stop = self.opt.stop
        if points is None:
            points = self.opt.points
        self.opt.start, self.opt.stop, self.opt.points = start, stop, points
        self.device.set_frequencies(start, stop, points)
        self.device.set_sweep(start, stop, points)

        # self.device.serial.write([0x20,0x44,0x01])
        self.device.serial.write([0x20,0x40,0x01])
        self.device.serial.write([0x20,0xE0,0x01])
        self.device.serial.write([0x20,0xE1,0x01])

    def get_data(self, port):
        s = self.device.scan()
        if self.calON:
            s = self.calibrate(s)
        return s[port]

    def get_data_(self):
        s = self.device.scan()
        if self.calON:
            s = self.calibrate(s)
        return s[0], s[1]

    def set_calibration(self):
        step = self.cali_valid_test()
        # load networks of the raw calibration standard measurements
        name = ["data"]
        # name = ["data-ch1","data-ch2"]  # If you decide to use the reader configuration 2.

        cal = []
        for i in range(len(name)):
            short_raw = skrf.Network(f'./utils/{name[i]}/cal_short.s2p')
            open_raw = skrf.Network(f'./utils/{name[i]}/cal_open.s2p')
            match_raw = skrf.Network(f'./utils/{name[i]}/cal_match.s2p')
            thru_raw = skrf.Network(f'./utils/{name[i]}/cal_thru.s2p')

            f = short_raw.frequency
            f_cal = np.arange(f.start,f.stop+1,f.step)
            f_vna = self.device.frequencies
            indices = np.where(np.in1d(f_cal, f_vna))[0]

            short_raw = skrf.Network(frequency=f_vna, s=short_raw.s[indices])
            open_raw = skrf.Network(frequency=f_vna, s=open_raw.s[indices])
            match_raw = skrf.Network(frequency=f_vna, s=match_raw.s[indices])
            thru_raw = skrf.Network(frequency=f_vna, s=thru_raw.s[indices])

            # create an ideal 50-Ohm line for the short, open, match and through reference responses ("ideals")
            line = skrf.DefinedGammaZ0(frequency=short_raw.frequency, Z0=50)
            # create and run the calibration
            _cal = skrf.calibration.TwoPortOnePath(ideals=[line.short(nports=2), line.open(nports=2), line.match(nports=2), line.thru()],
                                measured=[short_raw, open_raw, match_raw, thru_raw],
                                n_thrus=1, source_port=1)
            _cal.run()
            cal.append(_cal)
        self.cal = cal

    def calibrate(self,s):
        data = np.zeros((len(s[0]), 2, 2), dtype=complex)
        data[:,0,0], data[:,1,0] = s[0], s[1]
        data = skrf.Network(frequency=self.device.frequencies, s=data)
        data = self.cal[self.port_number].apply_cal((data)).s
        data = np.array(data)
        data = (data[:,0,0],data[:,1,0])
        return data

    def cali_valid_test(self):
        step = self.device.frequencies[1]-self.device.frequencies[0]
        valid = step - int(step)
        valid = valid == 0
        if not valid:
            print("The frequencies should be in step of 1e6x.")
            exit()
        return step

class VNAStream():
    def __init__(self, opt, devices):
        self.init_params()
        self.nv = devices
        self.opt = opt
        self.setup_rf_switcher()

        self.init_plot()

    def setup_rf_switcher(self):
        try:
            self.max_port = 2
            self.port_number = 0
            # self.ser_switch = serial.Serial('/dev/cu.usbmodem1101', 9600, timeout=1)
            self.ser_switch = serial.Serial('/dev/cu.usbmodem11101', 9600, timeout=1)
            # self.ser_switch = serial.Serial('/dev/cu.usbmodem11401', 9600, timeout=1)
            # self.ser_switch = serial.Serial('/dev/cu.usbmodem1401', 9600, timeout=1)
            print("=====> RF Switcher connected")
        except Exception as e:
            self.ser_switch = None
            self.max_port = 1
            self.port_number = 0
            print(e)
            print("=====> No RF Switcher connection")

    def switch_rf(self):
        if self.ser_switch is not None:
            self.port_number = (self.port_number + 1) % self.max_port
            # self.port_number = 1
            # self.nv[0].port_number = self.port_number
            self.ser_switch.write(str(self.port_number+1).encode())
            self.ser_switch.flush()
            time.sleep(0.001)
            # print(self.get_status())

    def get_status(self):
        """
        Get current port status
        
        Returns:
            str: Response from Arduino
        """
        self.ser_switch.write(b's')
        self.ser_switch.flush()
        
        return self.read_response()

    def read_response(self):
        """
        Read response from Arduino
        
        Returns:
            str: Response message
        """
        response = ""
        while self.ser_switch.in_waiting > 0:
            line = self.ser_switch.readline().decode('utf-8').strip()
            response += line + "\n"
        return response.strip()

    def init_params(self):
        self.fig = None
        self.view = "sweep" # "sweep" (return loss), "spectrogram" or "smith"
        self.isRecord = False
        self.isClassif = False
        # recording buffer: one entry per recorded frame in each of these lists
        self.s_data = []     # raw S11/S21 (what Save writes)
        self.rec_id = []     # which recording the frame belongs to
        self.sub_mode = []   # signal subtraction while it was recorded: "none", "window" or "frame"
        self.ref_idx = []    # index into self.refs of its Current Frame reference, -1 if none
        self.refs = []       # every captured Current Frame reference: raw S11/S21, like an s_data entry
        self.ref_current = {} # port -> index into self.refs of the reference in use
        self.label = []
        self.rec_counter = 0
        self.clf = None      # trained classifier, None until Train
        self.retrain_pending = False # the subtraction reference changed: train again before classifying
        self.model_info = ""
        self.predictions = []
        self.live_feats = [] # most recent (port, features) frames while classifying
        self.label_names = {}
        self.label_curr = 0
        self.timestamp = []
        self.unsaved_count = 0
        self.rec_start = 0 # index in s_data where the current recording began
        self.pbar = None
        self.highlight_freq = None
        self.starttime = time.time()
        self.fps = 1
        self.win_t = 1.0 # sliding window for signal subtraction; seconds
        self.subtraction = None # None, "window" (sliding average) or "frame" (one captured frame)
        self.capture_ports = set() # ports whose next frame becomes the subtraction reference

    @property
    def isSpectrogram(self):
        return self.view == "spectrogram"

    def set_view(self, view):
        """Switch between the return loss, spectrogram and Smith chart views."""
        if view == self.view:
            return
        self.view = view
        self.init_plot()

    def on_close(self, event):
        if self.s_data:
            self.save_data()
            print("Quit with save")

    def init_buttons(self):
        """Create the on-screen buttons that replace the keyboard shortcuts."""
        self.buttons = {}
        self.count_texts = {}  # label key -> text showing its unsaved frame count
        row_h = BUTTON_AREA / len(BUTTON_ROWS)
        for r, (group, row) in enumerate(BUTTON_ROWS):
            y = BUTTON_AREA - (r + 1) * row_h + 0.008
            h = row_h - 0.012
            sub = group in SUB_ROWS
            left = BUTTON_LEFT + (SUB_INDENT if sub else 0)
            self.fig.text(left - 0.015, y + h / 2, ("\u2514 " + group) if sub else group,
                          color='#aaaaaa' if sub else 'white', fontsize=9, ha='right', va='center')
            w = min((0.99 - left) / len(row), BUTTON_MAX_W)
            for n, (text, key) in enumerate(row):
                ax = self.fig.add_axes([left + n * w, y, w - 0.006, h])
                btn = Button(ax, text, color=BTN_OFF, hovercolor=BTN_HOVER)
                btn.label.set_color('white')
                btn.label.set_fontsize(9)
                btn.on_clicked(lambda event, key=key: self.on_button(key))
                self.buttons[key] = btn
                if group == "Label":  # small frame count in the button's right corner
                    self.count_texts[key] = ax.text(0.95, 0.5, "", transform=ax.transAxes, color='#dddddd',
                                                    fontsize=7, ha='right', va='center')
            if group == "Live Classification":  # what the model was trained on, right of the buttons
                self.model_text = self.fig.text(BUTTON_LEFT + len(row) * w + 0.008, y + h / 2, "",
                                                color='#bbbbbb', fontsize=8, ha='left', va='center')
            if group == "Recording":  # what is waiting to be saved, right of the buttons
                self.unsaved_text = self.fig.text(BUTTON_LEFT + len(row) * w + 0.008, y + h / 2, "",
                                                  color='#bbbbbb', fontsize=8, ha='left', va='center')
        # shown in the top-left corner only while recording
        self.rec_text = self.fig.text(0.01, 0.99, "\u25cf REC", color=BTN_REC, fontsize=10,
                                      fontweight='bold', ha='left', va='top', visible=False)
        self.refresh_buttons()

    def on_button(self, key):
        if not self.enabled.get(key, True):
            return  # greyed-out button
        self.on_press(SimpleNamespace(key=key))
        self.refresh_buttons()

    def refresh_buttons(self):
        """Highlight the buttons whose mode is on, and the selected label."""
        active = {
            "C": self.isClassif,
            str(self.label_curr): True,
            "v": self.subtraction == "window", "j": self.subtraction == "frame",
            "view:" + self.view: True,
        }
        # Train needs recorded frames; Classify and Save Model need a trained model
        self.enabled = {"T": bool(self.s_data) and not self.isRecord, "C": self.clf is not None,
                        "save_model": self.clf is not None,
                        "load": not self.isRecord}
        for key, btn in self.buttons.items():
            color = BTN_ON if active.get(key) else BTN_OFF
            if self.isRecord and key == " ":
                color = BTN_REC
            if not self.enabled.get(key, True):
                color = BTN_DISABLED
            if btn.color != color:
                btn.color = color
                btn.hovercolor = color if color == BTN_DISABLED else BTN_HOVER
                btn.label.set_color('#666666' if color == BTN_DISABLED else 'white')
                btn.ax.set_facecolor(color)
        model = self.model_info or "no model:\nrecord labels, then Train"
        if self.model_text.get_text() != model:
            self.model_text.set_text(model)
        if self.rec_text.get_visible() != self.isRecord:
            self.rec_text.set_visible(self.isRecord)
        if self.isRecord:
            self.rec_text.set_text(f"\u25cf REC {len(self.s_data) - self.rec_start}/{REC_FRAMES}")
        if len(self.label) != self.unsaved_count:
            self.unsaved_count = len(self.label)
            self.unsaved_text.set_text(f"{self.unsaved_count} frames" if self.label else "")
            counts = Counter(self.label)  # unsaved frames per label, shown on the label buttons
            for d in range(10):
                self.count_texts[str(d)].set_text(str(counts[d]) if counts[d] else "")

    def set_mode_title(self, text, **kwargs):
        """Mode text above the left plot."""
        self.axes[self.port_number, 0].set_title(text, **kwargs)

    def restore_titles(self):
        """Put the left plots' own titles back after "Predicted: ..." was shown there."""
        for port in range(self.max_port):
            self.axes[port, 0].set_title(self.base_titles[port], fontsize=20, c='white')

    def layout(self):
        """tight_layout for the plots, leaving the bottom strip to the buttons."""
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # button axes are not in the grid
            self.fig.tight_layout(rect=[0, BUTTON_AREA, 1, 1])

    def on_press(self, event, force_key=None):
        mkey = event.key
        print(mkey)
        #--------------------------#
        #        Data Setup        #
        #--------------------------#

        if mkey == 'q':
            time.sleep(0.3)
        elif mkey.startswith("view:"):
            self.set_view(mkey.split(":")[1])
        elif mkey == "p": # spectrogram (time domain) <-> frequency sweep
            self.set_view("sweep" if self.isSpectrogram else "spectrogram")
        # elif mkey == "c": # classification mode
        #     if self.mode == "start":
        #         self.predictions = []
        #         self.labels = ["Human hand", "None", "Long tag", "Middle tag", "Short tag"]
        #         self.clf = joblib.load("./models/model.pkl")
        #         self.mode = "c"
        #     else:
        #         self.mode = "start"
        elif mkey == "j":
            self.toggle_subtraction("frame")
        elif mkey == "v":
            self.toggle_subtraction("window")
        elif mkey == "r":
            print("refresh data stored")
            self.rec_start = 0
            self.s_data = []
            self.rec_id = []
            self.sub_mode = []
            self.ref_idx = []
            self.timestamp = []
            self.label = []
        elif mkey == "S":
            self.save_data()
        elif mkey == "load":
            if not self.isRecord:
                path = self.choose_data_file()
                if path:
                    self.load_data(path)
        elif mkey == " ":
            self.isRecord = not self.isRecord
            if self.isRecord:
                print("Recording...")
                self.rec_counter += 1
                self.rec_start = len(self.s_data)
                self.pbar = None
            else:
                print("Recording stop")
        elif mkey == "T": # train the classifier on the recorded buffer
            if self.s_data and not self.isRecord:
                self.train_model()
        elif mkey == "save_model":
            self.save_model()
        elif mkey == "C": # live classification on/off; needs a trained model
            if self.clf is not None:
                self.isClassif = not self.isClassif
                self.predictions = []
                self.live_feats = []
                print("Classification", "ON" if self.isClassif else "OFF")
                if not self.isClassif:
                    self.restore_titles()
        elif mkey.isdigit(): # select the label that Record uses
            self.label_curr = int(mkey)
            if self.isClassif: # while classifying, a label button also names that label (typed in the terminal)
                label_name = input(f"Type name of label {mkey}: ")
                self.label_names[str(mkey)] = label_name

    def save_data(self):
        """Write everything recorded since the last save (all labels) to one new file."""
        if not self.s_data:
            print("Nothing to save")
            return
        s = np.array(self.s_data)
        s11 = s[:,:,:self.opt.points]
        s21 = s[:,:,self.opt.points:]
        path = "data/"
        filenames = glob.glob(path+"data_*.npz")
        for filen in range(1,300):
            filename = path+'data_{}'.format(filen)
            if not np.any(np.isin(filenames,filename+'.npz')):
                break

        # each frame's Current Frame reference, NaN where Current Frame was not on
        refs = np.full(s.shape, np.nan, dtype=complex)
        for i, ref in enumerate(self.ref_idx):
            if ref >= 0:
                refs[i] = self.refs[ref]

        np.savez(filename+'.npz',
                s11=s11,
                s21=s21,
                ts=self.timestamp,
                start_freq=[self.nv[0].opt.start]*len(s11),
                stop_freq=[self.nv[0].opt.stop]*len(s11),
                label=self.label,
                num_ports=self.max_port,                 # RF-switch ports; their frames alternate in the file
                subtraction=self.sub_mode,               # per frame: "none", "window" or "frame"
                sub_ref_s11=refs[:,:,:self.opt.points],  # per frame: raw S11 of its Current Frame reference (NaN if none)
                sub_ref_s21=refs[:,:,self.opt.points:]   # per frame: raw S21 of its Current Frame reference (NaN if none)
                )
        print(f"Saved {len(s11)} frames, labels {sorted(set(self.label))} -> {filename}.npz")
        self.rec_start = 0
        self.s_data = []
        self.rec_id = []
        self.sub_mode = []
        self.ref_idx = []
        self.timestamp = []
        self.label = []

    def choose_data_file(self):
        """Ask which file in ./data to load, with the macOS file dialog. None if cancelled."""
        folder = os.path.abspath("data")
        os.makedirs(folder, exist_ok=True)
        script = ('POSIX path of (choose file with prompt "Load recorded data" '
                  f'default location POSIX file "{folder}" of type {{"npz"}})')
        # no "tell me to activate" first: that alone takes about 2 seconds
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        return res.stdout.strip() or None

    def load_data(self, path):
        """Add the frames of a saved file to the recording buffer (existing frames are kept)."""
        try:
            d = np.load(path)
            s11, s21 = d["s11"], d["s21"]
            label = [int(l) for l in d["label"]]
            ts = [float(t) for t in d["ts"]] if "ts" in d.files else []
            # files saved before the subtraction fields existed have none of these
            mode = [str(m) for m in d["subtraction"]] if "subtraction" in d.files else ["none"] * len(label)
            ref_idx, file_refs = [-1] * len(label), []
            if "sub_ref_idx" in d.files:  # short-lived format: one row per reference plus an index
                ref_idx = [int(i) for i in d["sub_ref_idx"]]
                file_refs = [np.concatenate([a, b], axis=1) for a, b in zip(d["sub_ref_s11"], d["sub_ref_s21"])]
            elif "sub_ref_s11" in d.files:  # one reference per frame, NaN where there was none
                for i, (a, b) in enumerate(zip(d["sub_ref_s11"], d["sub_ref_s21"])):
                    ref = np.concatenate([a, b], axis=1)
                    if not np.isnan(ref).all():
                        if not file_refs or not np.array_equal(file_refs[-1], ref):
                            file_refs.append(ref)
                        ref_idx[i] = len(file_refs) - 1
        except Exception as e:
            self.load_failed(path, f"cannot read ({e})")
            return
        if len(label) != len(s11) or len(s21) != len(s11) or len(s11) == 0:
            self.load_failed(path, "frames and labels do not match")
            return
        if s11.ndim != 3 or s11.shape[-1] != self.opt.points:
            self.load_failed(path, f"{s11.shape[-1]} points, sweep has {self.opt.points}")
            return
        if len(ts) != len(s11):
            ts = [np.nan] * len(s11)  # older files were saved without timestamps
        first_ref = len(self.refs)
        self.refs.extend(file_refs)
        for i in range(len(s11)):
            # a new recording starts where the label changes or more than a second passed
            if i == 0 or label[i] != label[i - 1] or ts[i] - ts[i - 1] > 1.0:
                self.rec_counter += 1
            self.s_data.append(np.concatenate([s11[i], s21[i]], axis=1))
            ref = first_ref + ref_idx[i] if ref_idx[i] >= 0 else -1
            self.rec_id.append(self.rec_counter)
            self.sub_mode.append(mode[i])
            self.ref_idx.append(ref)
            self.label.append(label[i])
            self.timestamp.append(ts[i])
        print(f"Loaded {len(s11)} frames, labels {sorted(set(label))} <- {path}")

    def load_failed(self, path, why):
        print(f"Could not load {path}: {why}")
        self.unsaved_text.set_text("load failed")  # stays until the frame count changes

    def reset_reference(self):
        """Zero the subtraction reference of every port (i.e. subtract nothing)."""
        shape = (self.num_lines,) if self.isSpectrogram else (self.num_lines, self.opt.points)
        self.default_value = [[np.zeros(shape)] for _ in range(self.max_port)]
        self.ref_current = {}
        # with subtraction on, each port's next frame starts the new reference
        self.capture_ports = set(range(self.max_port)) if self.subtraction else set()
        # the live features change with the reference, so the model has to be fitted again
        self.retrain_pending = self.clf is not None
        self.live_feats = []
        self.predictions = []

    def toggle_subtraction(self, mode):
        """mode "window": subtract the average of the last win_t seconds.
        mode "frame": subtract the frame captured when the button was pressed.
        Pressing the mode that is already on turns subtraction off."""
        self.subtraction = None if self.subtraction == mode else mode
        self.reset_reference()

    def update_reference(self, x):
        """Feed the current port's frame into its subtraction reference."""
        port = self.port_number
        ref = self.default_value[port]
        if port in self.capture_ports:
            self.capture_ports.discard(port)
            ref[:] = [x]
            if self.subtraction == "frame":  # keep the raw frame too, so Save can store it
                self.refs.append(np.concatenate([self.s11, self.s21], axis=1))
                self.ref_current[port] = len(self.refs) - 1
        elif self.subtraction == "window":
            ref.append(x)
            # each port is only measured every max_port-th frame
            if len(ref) > max(1, self.fps * self.win_t / self.max_port):
                ref.pop(0)

    def init_plot(self):
        self.num_lines = self.opt.points*len(self.nv)*4
        if self.fig is None:
            # Create a subplot for each port in the RF switcher
            self.fig, self.axes = plt.subplots(self.max_port, 2, 
                                              gridspec_kw={'width_ratios': [1, 1]},
                                              figsize=(8, 6.5), num="1¢ Devices")
            
            # If there's only one port, axes will be 1D, so reshape to 2D for consistency
            if self.max_port == 1:
                self.axes = np.array([self.axes])
            
            self.fig.canvas.mpl_connect('key_press_event', self.on_press)
            self.fig.canvas.mpl_connect('close_event', self.on_close)
            self.fig.patch.set_facecolor('black')
            anim = animation.FuncAnimation(self.fig, self.animate, interval=1, blit=False)
            
            # Set background color for all subplots
            for row in range(self.max_port):
                for col in range(2):
                    self.axes[row, col].set_facecolor('black')
            
            cid = self.fig.canvas.mpl_connect('button_press_event', self.onclick)
            self.init_buttons()

        if self.isSpectrogram:
            self.ymax, self.ymin = 6, -6
            start, stop = 0, int(self.fps*5) # 5 seconds
            num = stop - start
            self.num_lines = self.opt.points*len(self.nv)*4
        else:
            self.ymax, self.ymin = -0, -25
            start, stop = self.opt.start, self.opt.stop
            num = self.opt.points
            self.num_lines = len(self.nv)*4

        cm = plt.get_cmap('gist_ncar')
        self.color = [cm(1.*i/self.num_lines) for i in range(self.num_lines)]
        self.color[0] = (0.2, 0.2, 1.0, 1.0)

        # Clear all axes and set up for each port
        for port in range(self.max_port):
            for i in range(2):  # Two columns (S11 and S21)
                ax = self.axes[port, i]
                ax.cla()
                ax.set_aspect('auto')
                # S11 is measured at VNA port 1, S21 at VNA port 2; with an RF switcher
                # each row is one switch channel
                name = f"Port {i+1} - S{i+1}1"
                if self.max_port > 1:
                    name = f"Switch {port+1}: {name}"

                if self.view == "smith" and i == 0:  # S11 on a Smith chart
                    skrf.plotting.smith(ax=ax, chart_type='z', draw_labels=True)
                    for t in ax.texts:
                        t.set_color('white')
                    ax.set_title(name + " Smith", fontsize=20, c='white')
                elif self.isSpectrogram:
                    ax.set_xlim(start, stop)
                    ax.set_xticks([start, stop])
                    ax.set_xticklabels([f"{start/self.fps:.1f}", f"{stop/self.fps:.1f}"])
                    ax.set_ylim(self.ymin, self.ymax)
                    ax.set_title(name, fontsize=20, c='white')
                    if port == self.max_port-1:  # Only add xlabel to bottom row
                        ax.set_xlabel("Time (s)", fontsize=15, c='white')
                else:
                    ax.set_xlim(start, stop)
                    ax.set_ylim(self.ymin, self.ymax)
                    ax.set_title(name, fontsize=20, c='white')
                    if port == self.max_port-1:  # Only add xlabel to bottom row
                        ax.set_xlabel("Frequency (Hz)", fontsize=15, c='white')

                # Set tick colors for all axes
                ax.tick_params(colors='white', which='both')

        # Create line objects for all ports
        self.line = []
        self.line_smith = []  # per port, per device: (S11 trace, picked-frequency marker)
        for port in range(self.max_port):
            port_lines = []
            for i in range(self.num_lines):
                idx = 0 if i < self.num_lines/2 else 1
                color = self.color[i]
                if self.isSpectrogram:
                    color = (color[0], color[1], color[2], 0)
                lineobj, = self.axes[port, idx].plot(np.linspace(start, stop, num),
                                    np.ones(num).astype(float)*np.nan,
                                    lw=4, color=color)
                if self.view == "smith" and idx == 0:
                    lineobj.set_visible(False)  # the Smith chart replaces the S11 mag/phase lines
                port_lines.append(lineobj)
            self.line.append(port_lines)

            if self.view == "smith":
                ax = self.axes[port, 0]
                port_smith = []
                for d in range(len(self.nv)):
                    trace, = ax.plot([], [], lw=3, color='#4da3ff' if d == 0 else f"C{d}")
                    marker, = ax.plot([np.nan], [np.nan], 'o', ms=9, color='yellow')
                    port_smith.append((trace, marker))
                self.line_smith.append(port_smith)
                ax.set_xlim(-1.1, 1.1)
                ax.set_ylim(-1.1, 1.1)

            # Legend only on the first row's sweep plots
            if port == 0 and not self.isSpectrogram:
                for i in range(2):
                    if not (self.view == "smith" and i == 0):
                        self.axes[port, i].legend(["Mag(dB)", "Phase(°)"], loc='upper right', fontsize=10)

        # Initialize default values for all ports
        self.reset_reference()

        # Set up spectrograms if needed
        if self.isSpectrogram:
            self.sptrgrm = []
            self.Sxx = []
            for port in range(self.max_port):
                port_sptrgrm = []
                port_Sxx = []
                for i in range(2):  # Two columns (S11 and S21)
                    self.axes[port, i].set_ylim(0, self.opt.points-1)
                    x, y = np.meshgrid(np.arange(stop-start), np.arange(0, self.opt.points))
                    sptrgrm = self.axes[port, i].pcolormesh(x, y, np.zeros(x.shape), 
                                                          shading='nearest', 
                                                          vmin=self.ymin, vmax=self.ymax, 
                                                          cmap='seismic')
                    port_sptrgrm.append(sptrgrm)
                    port_Sxx.append(np.full((stop-start, self.opt.points), np.nan, dtype=float))
                    
                    _y = y[:, 0][::len(y)//6]
                    self.axes[port, i].set_yticks(_y)
                    self.axes[port, i].set_yticklabels(np.around(np.linspace(self.opt.start, self.opt.stop, len(_y))/1e9, 1))
                    
                    if i == 0 and port == 0:  # Only add ylabel to first subplot
                        self.axes[port, i].set_ylabel("Frequency (GHz)", fontsize=15, c='white')
                self.sptrgrm.append(port_sptrgrm)
                self.Sxx.append(port_Sxx)

        self.base_titles = [self.axes[port, 0].get_title() for port in range(self.max_port)]

        # Adjust layout to prevent overlap
        self.layout()
        plt.show()

    def onclick(self, event):
        if any(event.inaxes is btn.ax for btn in self.buttons.values()):
            return  # a click on a button is not a frequency pick
        # a frequency can only be picked on a sweep plot (not the spectrogram or the Smith chart)
        on_smith = self.view == "smith" and any(event.inaxes is ax for ax in self.axes[:, 0])
        target_freq = None if (self.isSpectrogram or on_smith) else event.xdata
        if target_freq is None:
            self.highlight_freq = None
            return
        freqs = np.array(self.nv[0].device.frequencies)
        diff = np.abs(freqs - target_freq)
        idx = np.argmin(diff)
        self.highlight_freq = idx

    def update_signal(self, x, idx, port_number):
        _default_value = np.mean(self.default_value[port_number], axis=0)
        old_y1 = self.line[port_number][idx].get_ydata()
        x = [x_ - _default_value[idx] for x_ in x.tolist()]
        new_y1 = np.r_[old_y1[1:], x]
        self.line[port_number][idx].set_ydata(new_y1)

    def data_store(self):
        s11_mag_lst, s11_phase_lst = [], []
        s11_lst = []
        s21_mag_lst, s21_phase_lst = [], []
        s21_lst = []
        for dev_idx, nv in enumerate(self.nv):
            # s = nv.get_data(port=0)
            s11, s21 = nv.get_data_()
            s11_mag = self.logmag(s11)
            s11_phase = self.phase(s11)
            s21_mag = self.logmag(s21)
            s21_phase = self.phase(s21)
            s11_mag_lst.append(s11_mag)
            s11_phase_lst.append(s11_phase)
            s11_lst.append(s11)
            s21_mag_lst.append(s21_mag)
            s21_phase_lst.append(s21_phase)
            s21_lst.append(s21)
        self.ts = self.get_time()
        self.s11_mag, self.s11_phase = s11_mag_lst, s11_phase_lst
        self.s11 = s11_lst
        self.s21_mag, self.s21_phase = s21_mag_lst, s21_phase_lst
        self.s21 = s21_lst

    def plot_it(self):
        val1, val2 = self.s11_mag, self.s11_phase
        val3, val4 = self.s21_mag, self.s21_phase
        
        # Only update the current port's subplot
        for dev_idx, (s11, s11_phase, s21, s21_phase) in enumerate(zip(val1, val2, val3, val4)):
            _default_value = np.mean(self.default_value[self.port_number], axis=0)
            
            if self.isSpectrogram:
                self.update_reference(np.array([s11, s11_phase, s21, s21_phase]).flatten())
                    
                chunk_size = int(self.num_lines/len(self.nv)/4)
                for i in range(chunk_size):
                    # Update the current port's lines
                    self.update_signal(np.array([s11[i]]), i, self.port_number)
                    self.update_signal(np.array([s21[i]]), chunk_size*2+i, self.port_number)
                    
                self.Sxx[self.port_number][0] = np.r_[self.Sxx[self.port_number][0][1:],
                                                    np.array([s11 - _default_value[:chunk_size]])]
                self.sptrgrm[self.port_number][0].set_array(self.Sxx[self.port_number][0].T)

                self.Sxx[self.port_number][1] = np.r_[self.Sxx[self.port_number][1][1:],
                                                    np.array([s21 - _default_value[chunk_size*2:chunk_size*3]])]
                self.sptrgrm[self.port_number][1].set_array(self.Sxx[self.port_number][1].T)
            else:
                if self.view == "smith":
                    self.smith(self.s11[dev_idx], dev_idx)
                
                self.update_reference(np.array([s11, s11_phase, s21, s21_phase]))

                # Update the current port's lines
                self.line[self.port_number][dev_idx*len(self.nv)+0].set_ydata(s11 - _default_value[0])
                self.line[self.port_number][dev_idx*len(self.nv)+1].set_ydata(s11_phase - _default_value[1])
                self.line[self.port_number][dev_idx*len(self.nv)+2].set_ydata(s21 - _default_value[2])
                self.line[self.port_number][dev_idx*len(self.nv)+3].set_ydata(s21_phase - _default_value[3])

    def feature_frame(self):
        """What the classifier sees of the current frame: S11 and S21 magnitude (dB)
        with the active signal subtraction applied."""
        ref = np.mean(self.default_value[self.port_number], axis=0).reshape(4, -1)
        return np.concatenate([np.array(self.s11_mag) - ref[0],
                               np.array(self.s21_mag) - ref[2]], axis=1).flatten()

    def buffer_features(self):
        """Features of every frame in the recording buffer, built from the raw signal with the
        signal subtraction that is on right now, so that they match the live features.
        Rows are NaN where the frame has no reference."""
        raw = self.logmag(np.array(self.s_data)).reshape(len(self.s_data), -1)  # S11 and S21 in dB
        if self.subtraction is None:
            return raw
        feats = np.full(raw.shape, np.nan)
        for i in range(len(raw)):
            if self.subtraction == "frame":
                # the reference the frame was recorded with; else the one in use now
                ref = self.ref_idx[i]
                if ref < 0:
                    ref = self.ref_current.get(i % self.max_port, -1)
                if ref >= 0:
                    feats[i] = raw[i] - self.logmag(self.refs[ref]).flatten()
            else:
                # sliding window: the same port's frames of the last win_t seconds in this recording
                prev = []
                for j in range(i - self.max_port, -1, -self.max_port):
                    if self.rec_id[j] != self.rec_id[i]:
                        break
                    age = self.timestamp[i] - self.timestamp[j]
                    if age > self.win_t or (np.isnan(age) and len(prev) >= 11):  # no timestamps: 11 frames
                        break
                    prev.append(j)
                if prev:
                    feats[i] = raw[i] - np.mean(raw[prev], axis=0)
        return feats

    def train_model(self):
        """Fit the classifier on the recorded buffer, with the signal subtraction that is on
        right now. One sample is `win` consecutive frames (per switch port) of one recording."""
        self.retrain_pending = False
        self.predictions = []
        self.live_feats = []
        n = win * self.max_port
        feats = self.buffer_features() if self.s_data else []
        X, y = [], []
        for start in range(0, len(feats) - n + 1, self.max_port):
            end = start + n - 1
            if self.rec_id[start] == self.rec_id[end] and np.isfinite(feats[start:end + 1]).all():
                X.append(np.concatenate(feats[start:end + 1]))
                y.append(self.label[end])
        if not X:
            # an older model would not match the live features any more
            self.clf = None
            if self.isClassif:
                self.isClassif = False
                self.restore_titles()
            self.model_info = "not trained: no usable recorded frames"
            print(self.model_info)
            return
        self.clf = ExtraTreesClassifier(n_estimators=100, random_state=42, n_jobs=-1).fit(X, y)
        labels = " ".join(str(l) for l in sorted(set(y)))
        self.model_summary = f"{len(X)} samples, labels {labels}\nsubtraction: {SUB_NAMES[self.subtraction]}"
        self.model_info = "model: " + self.model_summary
        self.model_subtraction = self.subtraction
        print("Trained:", np.array(X).shape, "labels", labels, "subtraction", SUB_NAMES[self.subtraction])

    def save_model(self):
        """Write the trained classifier to the next free models/model_N.pkl (read it with joblib.load)."""
        if self.clf is None:
            print("No trained model to save")
            return
        os.makedirs("models", exist_ok=True)
        n = 1
        while os.path.exists(f"models/model_{n}.pkl"):
            n += 1
        filename = f"models/model_{n}.pkl"
        joblib.dump({
            "clf": self.clf,
            "subtraction": self.model_subtraction or "none",  # signal subtraction of its features
            "win": win,                    # frames per sample (per switch port)
            "num_ports": self.max_port,
            "points": self.opt.points,
            "start_freq": self.nv[0].opt.start,
            "stop_freq": self.nv[0].opt.stop,
            "label_names": dict(self.label_names),
        }, filename)
        self.model_info = f"model_{n}.pkl: " + self.model_summary
        print(f"Saved model -> {filename}")

    def interaction_mode(self):
        if self.isRecord:
            # with an RF switcher, buffer index % max_port is the port the frame came from
            if len(self.s_data) % self.max_port == self.port_number:
                self.s_data.append(np.concatenate([self.s11,self.s21],axis=1))
                self.rec_id.append(self.rec_counter)
                self.sub_mode.append(self.subtraction or "none")
                self.ref_idx.append(self.ref_current.get(self.port_number, -1))
                self.label.append(self.label_curr)
                self.timestamp.append(self.ts)
                if self.pbar is None:
                    self.pbar = tqdm(total=REC_FRAMES, desc="Recording progress", unit="frame")
                self.pbar.update(1)
                if len(self.s_data) - self.rec_start >= REC_FRAMES: # stop; data is kept until Save
                    self.isRecord = False
                    self.pbar.close()
                    print("Recording stop")
        else:
            self.pbar = None

        # subtraction was changed: train again once every port has its new reference
        if self.retrain_pending and not self.capture_ports:
            self.train_model()

        if self.isClassif and not self.retrain_pending:
            n = win * self.max_port
            self.live_feats.append((self.port_number, self.feature_frame()))
            self.live_feats = self.live_feats[-n:]
            # predict once the window holds `win` frames of every port, in training order
            if [p for p, _ in self.live_feats] == [i % self.max_port for i in range(n)]:
                feat = np.concatenate([f for _, f in self.live_feats])
                self.predictions.append(self.clf.predict([feat])[0])
                while len(self.predictions) > 15:
                    self.predictions.pop(0)
                predictions = np.argmax(np.bincount(self.predictions))
                print(f"Predicted: {predictions}")
                self.set_mode_title(f"Predicted: {self.label_names.get(str(predictions), predictions)}",fontsize=30,c='white')

    def get_time(self):   
        current_time = time.time()
        return current_time

    def print_fps(self):
        self.fps = np.around(1/(time.time()-self.starttime),1)
        # print("System frame rate:",self.fps,"FPS",end='\r')
        self.starttime = time.time()

    def animate(self, frame):
        self.data_store()
        self.plot_it()
        self.interaction_mode()
        self.switch_rf()
        self.print_fps()
        self.refresh_buttons()  # recording can stop on its own

    def get_data(self, port):
        s = self.nv.scan()
        s = s[port]
        return s

    def phase(self, x):
        a = np.angle(x)
        a = np.rad2deg(a)
        try:
            a = a / 360 * abs(self.ymax-self.ymin)
            a = a + (self.ymin+self.ymax)/2
        except:
            pass
        return a

    def logmag(self,x):
        return 20*np.log10(np.abs(x))
        # return x

    def linmag(self, x):
        return np.abs(x)

    def groupdelay(self, x):
        gd = np.convolve(np.unwrap(np.angle(x)), [1,-1], mode='same')
        return gd

    def vswr(self, x):
        vswr = (1+np.abs(x))/(1-np.abs(x))
        return vswr

    def polar(self, x):
        return np.angle(x), np.abs(x)

    def tdr(self, x):
        window = np.blackman(len(x))
        NFFT = 256
        td = np.abs(np.fft.ifft(window * x, NFFT))
        t_axis = np.linspace(0, time, NFFT)
        return t_axis, td

    def skrf_network(self, x, freq=None):
        n = skrf.Network()
        if freq==None:
            n.frequency = skrf.Frequency.from_f(self.nv[0].device.frequencies / 1e6, unit='mhz')
        else:
            n.frequency = freq
        n.s = x
        return n

    def smith(self, x, dev_idx):
        trace, marker = self.line_smith[self.port_number][dev_idx]
        trace.set_data(np.real(x), np.imag(x))
        if self.highlight_freq is not None:
            marker.set_data([np.real(x)[self.highlight_freq]], [np.imag(x)[self.highlight_freq]])
        else:
            marker.set_data([np.nan], [np.nan])

def main(opt):
    nano_vna = get_vna_devices(opt)
    VNAStream(opt, devices=nano_vna)


if __name__ == '__main__':
    from optparse import OptionParser
    parser = OptionParser(usage="%prog: [options]")
    parser.add_option("-V", "--vna", dest="numvna",
                      type="int",default=1,
                      help="number of VNA", metavar="NUMVNA")
    parser.add_option("-r", "--raw", dest="rawwave",
                      type="int", default=None,
                      help="plot raw waveform", metavar="RAWWAVE")
    parser.add_option("-L", "--polar", dest="polar",
                      action="store_true", default=False,
                      help="plot polar chart", metavar="POLAR")
    parser.add_option("-D", "--delay", dest="delay",
                      action="store_true", default=False,
                      help="plot delay", metavar="DELAY")
    parser.add_option("-G", "--groupdelay", dest="groupdelay",
                      action="store_true", default=False,
                      help="plot groupdelay", metavar="GROUPDELAY")
    parser.add_option("-W", "--vswr", dest="vswr",
                      action="store_true", default=False,
                      help="plot VSWR", metavar="VSWR")
    parser.add_option("-H", "--phase", dest="phase",
                      action="store_true", default=False,
                      help="plot phase", metavar="PHASE")
    parser.add_option("-U", "--unwrapphase", dest="unwrapphase",
                      action="store_true", default=False,
                      help="plot unwrapped phase", metavar="UNWRAPPHASE")
    parser.add_option("-T", "--timedomain2", dest="tdr",
                      action="store_true", default=False,
                      help="plot TDR", metavar="TDR")
    parser.add_option("-c", "--scan", dest="scan",
                      action="store_true", default=False,
                      help="scan by script", metavar="SCAN")
    parser.add_option("-S", "--start", dest="start",
                      type="float", default=0.5e9,
                      help="start frequency", metavar="START")
    parser.add_option("-E", "--stop", dest="stop",
                      type="float", default=2.5e9,
                      help="stop frequency", metavar="STOP")
    parser.add_option("-N", "--points", dest="points",
                      type="int", default=101,
                      help="scan points", metavar="POINTS")
    parser.add_option("-P", "--port", type="int", dest="port",
                      help="port", metavar="PORT")
    parser.add_option("-d", "--dev", dest="device",
                      help="device node", metavar="DEV")
    parser.add_option("-v", "--verbose",
                      action="store_true", dest="verbose", default=False,
                      help="verbose output")
    parser.add_option("-C", "--capture", dest="capture",
                      help="capture current display to FILE", metavar="FILE")
    parser.add_option("-e", dest="command", action="append",
                      help="send raw command", metavar="COMMAND")
    parser.add_option("-o", dest="save",
                      help="write touch stone file", metavar="SAVE")
    (opt, args) = parser.parse_args()

    main(opt)
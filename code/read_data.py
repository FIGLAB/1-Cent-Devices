"""Viewer for the recordings that demo.py saves in ./data.

Run `python read_data.py`, press Load to pick a file, and use the Signal
Subtraction buttons to switch how the spectrograms are shown.
"""
import os
import subprocess

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Button

WINDOW_S = 1.0       # "1s Sliding Window": subtract the average of the previous second
WINDOW_FRAMES = 11   # ... or of the previous 11 frames, for files without timestamps
FIRST_FRAMES = 11    # "First 11 Frames": subtract the average of the file's first frames
# (group name, [(button text, key)])
BUTTON_ROWS = [
    ("File", [("Load", "load")]),
    ("Signal Subtraction", [("Raw", "raw"), ("1s Sliding Window", "window"),
                            ("First 11 Frames", "first"), ("Saved Reference", "frame")]),
]
MODES = ("raw", "window", "first", "frame")
BUTTON_AREA = 0.13    # fraction of the figure height reserved for the buttons
BUTTON_LEFT = 0.18    # buttons start here; the group names sit to the left
BUTTON_MAX_W = 0.19   # widest a single button gets
BTN_OFF, BTN_ON, BTN_HOVER = "#333333", "#1f6fd0", "#555555"
BTN_DISABLED = "#161616"  # a button that cannot be used right now


def logmag(x):
    return 20*np.log10(np.abs(x))


def choose_data_file():
    """Ask which file in ./data to load, with the macOS file dialog. None if cancelled."""
    folder = os.path.abspath("data")
    os.makedirs(folder, exist_ok=True)
    script = ('POSIX path of (choose file with prompt "Load recorded data" '
              f'default location POSIX file "{folder}" of type {{"npz"}})')
    res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return res.stdout.strip() or None


def read_file(path):
    """Read one demo.py recording into a dict of per-frame arrays."""
    d = np.load(path)
    n = len(d["s11"])
    if n == 0:
        raise ValueError("the file has no frames")
    data = {
        "name": os.path.basename(path),
        "s11": d["s11"][:, 0],  # (frames, points), first VNA
        "s21": d["s21"][:, 0],
        "label": np.array(d["label"]) if len(d["label"]) == n else np.full(n, -1),
        "ts": np.full(n, np.nan),
        "ref11": None,  # reference frame saved with each frame by demo.py (NaN where there was none)
        "ref21": None,
        "num_ports": int(d["num_ports"]) if "num_ports" in d.files else 1,
        "f_start": float(d["start_freq"][0]),
        "f_stop": float(d["stop_freq"][0]),
    }
    if "ts" in d.files and len(d["ts"]) == n:
        data["ts"] = np.array(d["ts"], dtype=float)
    if "sub_ref_s11" in d.files and len(d["sub_ref_s11"]) == n:
        ref11, ref21 = d["sub_ref_s11"][:, 0], d["sub_ref_s21"][:, 0]
        if not np.isnan(ref11).all():
            data["ref11"], data["ref21"] = ref11, ref21
    return data


def subtract(mag, ref_mag, ts, mode):
    """Apply one subtraction mode to a (frames, points) array of dB magnitudes."""
    if mode == "raw":
        return mag
    if mode == "first":
        return mag - np.mean(mag[:FIRST_FRAMES], axis=0)
    if mode == "frame":
        return mag - ref_mag  # NaN where the frame had no reference
    # sliding window: the average of the frames just before each frame
    out = np.full(mag.shape, np.nan)
    for i in range(1, len(mag)):
        if np.isnan(ts[i]):
            first = max(0, i - WINDOW_FRAMES)
        else:
            first = int(np.searchsorted(ts[:i], ts[i] - WINDOW_S))
        if first < i:
            out[i] = mag[i] - np.mean(mag[first:i], axis=0)
    return out


class Viewer():
    def __init__(self):
        self.data = None
        self.mode = "raw"
        self.message = "Press Load to open a file from ./data"
        self.fig = plt.figure(figsize=(10, 7), num="1¢ Devices")
        self.fig.patch.set_facecolor('black')
        self.init_buttons()
        self.draw()

    def init_buttons(self):
        self.buttons = {}
        row_h = BUTTON_AREA / len(BUTTON_ROWS)
        for r, (group, row) in enumerate(BUTTON_ROWS):
            y = BUTTON_AREA - (r + 1) * row_h + 0.012
            h = row_h - 0.016
            self.fig.text(BUTTON_LEFT - 0.015, y + h / 2, group, color='white',
                          fontsize=9, ha='right', va='center')
            w = min((0.99 - BUTTON_LEFT) / len(row), BUTTON_MAX_W)
            for n, (text, key) in enumerate(row):
                ax = self.fig.add_axes([BUTTON_LEFT + n * w, y, w - 0.006, h])
                btn = Button(ax, text, color=BTN_OFF, hovercolor=BTN_HOVER)
                btn.label.set_color('white')
                btn.label.set_fontsize(9)
                btn.on_clicked(lambda event, key=key: self.on_button(key))
                self.buttons[key] = btn
            if group == "File":  # which file is shown, right of the Load button
                self.file_text = self.fig.text(BUTTON_LEFT + len(row) * w + 0.008, y + h / 2, "",
                                               color='#bbbbbb', fontsize=9, ha='left', va='center')
        self.message_text = self.fig.text(0.5, 0.55, "", color='white', fontsize=14,
                                          ha='center', va='center')
        self.refresh_buttons()

    def has_reference(self):
        return self.data is not None and self.data["ref11"] is not None

    def refresh_buttons(self):
        """Highlight the active subtraction mode; grey out Saved Reference if the file has none."""
        self.enabled = {"frame": self.data is None or self.has_reference()}
        for key, btn in self.buttons.items():
            color = BTN_ON if key == self.mode else BTN_OFF
            if not self.enabled.get(key, True):
                color = BTN_DISABLED
            btn.color = color
            btn.hovercolor = color if color == BTN_DISABLED else BTN_HOVER
            btn.label.set_color('#666666' if color == BTN_DISABLED else 'white')
            btn.ax.set_facecolor(color)

    def on_button(self, key):
        if not self.enabled.get(key, True):
            return  # greyed-out button
        if key == "load":
            path = choose_data_file()
            if path:
                self.load(path)
        elif key in MODES:
            self.mode = key
        self.refresh_buttons()
        self.draw()

    def load(self, path):
        try:
            self.data = read_file(path)
            self.message = ""
        except Exception as e:
            self.data = None
            self.message = f"Could not load {os.path.basename(path)}: {e}"
            print(self.message)
            return
        if self.mode == "frame" and not self.has_reference():
            self.mode = "raw"  # this file has no saved reference
        d = self.data
        print(f"Loaded {path}: {len(d['s11'])} frames, labels {sorted(set(d['label'].tolist()))}, "
              f"{d['num_ports']} port(s), saved reference: {'yes' if self.has_reference() else 'no'}")

    def draw(self):
        button_axes = [btn.ax for btn in self.buttons.values()]
        for ax in list(self.fig.axes):
            if ax not in button_axes:
                ax.remove()  # the previous plots and their colour bars
        self.message_text.set_text(self.message)
        d = self.data
        if d is None:
            self.file_text.set_text("")
            self.fig.canvas.draw_idle()
            return

        labels = " ".join(str(l) for l in sorted(set(d["label"].tolist())))
        self.file_text.set_text(f"{d['name']}: {len(d['s11'])} frames, labels {labels}")
        ports = d["num_ports"]
        freqs = np.linspace(d["f_start"], d["f_stop"], d["s11"].shape[1]) / 1e9
        gs = self.fig.add_gridspec(ports, 2, left=0.08, right=0.98, top=0.93,
                                   bottom=BUTTON_AREA + 0.09, hspace=0.45, wspace=0.12)
        for port in range(ports):
            # with an RF switcher the frames of the ports are interleaved in the file
            frames = slice(port, None, ports)
            label, ts = d["label"][frames], d["ts"][frames]
            for col, (s, ref) in enumerate([(d["s11"], d["ref11"]), (d["s21"], d["ref21"])]):
                mag = logmag(s[frames])
                ref_mag = logmag(ref[frames]) if ref is not None else np.full(mag.shape, np.nan)
                z = subtract(mag, ref_mag, ts, self.mode)

                ax = self.fig.add_subplot(gs[port, col])
                ax.set_facecolor('black')
                # same colour map as the Spectrogram view in demo.py, with the range fitted to
                # this file's data (1st-99th percentile, so a few outliers do not wash it out)
                finite = z[np.isfinite(z)]
                if not len(finite):
                    lo, hi = -1, 1
                elif self.mode == "raw":
                    lo, hi = np.percentile(finite, [1, 99])
                else:  # a difference: keep zero in the middle (white)
                    hi = max(np.percentile(np.abs(finite), 99), 1e-6)
                    lo = -hi
                mesh = ax.pcolormesh(np.arange(len(z)), freqs, z.T, shading='nearest',
                                     vmin=lo, vmax=hi, cmap='seismic')
                bar = self.fig.colorbar(mesh, ax=ax, pad=0.02)
                bar.set_label("dB", color='white')
                bar.ax.tick_params(colors='white')

                # mark where each recording starts, with its label
                for i in range(len(label)):
                    if i == 0 or label[i] != label[i - 1] or ts[i] - ts[i - 1] > 1.0:
                        if i > 0:
                            ax.axvline(i - 0.5, color='white', lw=0.8)
                        ax.text(i, freqs[-1], f" {label[i]}", color='white', fontsize=10, ha='left', va='top',
                                bbox=dict(facecolor='black', alpha=0.6, pad=1, edgecolor='none'))

                name = f"Port {col+1} - S{col+1}1"
                if ports > 1:
                    name = f"Switch {port+1}: {name}"
                ax.set_title(name, fontsize=14, c='white')
                ax.tick_params(colors='white', which='both')
                if port == ports - 1:
                    ax.set_xlabel("Frame", fontsize=11, c='white')
                if col == 0:
                    ax.set_ylabel("Frequency (GHz)", fontsize=11, c='white')
        self.fig.canvas.draw_idle()


if __name__ == '__main__':
    viewer = Viewer()
    plt.show()

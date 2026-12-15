"""
smart_eye.py - SmartEye: WiFi camera + AI object detection + decision support.

Run:     python smart_eye.py                 (uses CAMERA_SOURCE from config.py)
         python smart_eye.py 0               (force the laptop webcam)
         python smart_eye.py http://IP/capture
Keys:    a = arm/disarm    s = save snapshot    f = flash LED on/off    c = save training picture
         t = send a Telegram test message      q = quit

What happens in every loop (one loop = one video frame):

  ESP32-CAM --WiFi--> FrameGrabber --> YOLO  ("what objects are in the picture?")
            --> DecisionEngine  ("what does it mean, and what should we do?")
            --> dashboard on screen + alerts (Telegram / beep / flash) + CSV logs
"""

import csv
import os
import re
import subprocess
import sys
import textwrap
import threading
import time
import urllib.request
from datetime import datetime
from urllib.parse import urlparse

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")   # draw 1:1, never stretched
os.environ.setdefault("QT_SCALE_FACTOR", "1")

import cv2
import numpy as np

import config
from decision_engine import (ALERT, INFO, OK, WARNING, Decision, DecisionEngine, Detection,
                             risk_label)

WINDOW = "SmartEye - WiFi Vision + Decision Support"
VIEW_W = 640       # width of the video part of the window
PANEL_W = 400      # width of the dashboard part
MIN_H = 600        # minimum window height

# OpenCV colours are (Blue, Green, Red)
BG = (42, 23, 15)            # dark navy
CARD = (59, 41, 30)          # slightly lighter navy
TEXT = (240, 232, 226)       # near white
MUTED = (184, 163, 148)      # grey-blue
LEVEL_COLORS = {OK: (94, 197, 34), INFO: (246, 130, 59),
                WARNING: (36, 191, 251), ALERT: (68, 68, 239)}
RISK_COLORS = {"LOW": (94, 197, 34), "MEDIUM": (36, 191, 251), "HIGH": (68, 68, 239)}
PERSON_COLOR = (248, 189, 56)    # light blue boxes for people
ITEM_COLOR = (11, 158, 245)      # orange boxes for belongings
OTHER_COLOR = (184, 163, 148)    # grey boxes for anything else

FONT = cv2.FONT_HERSHEY_SIMPLEX
BOLD = cv2.FONT_HERSHEY_DUPLEX


# =============================================================================
# 1) CAMERA: keeps reading frames in the background so the AI always gets the
#    newest picture (no lag building up).
# =============================================================================
class FrameGrabber(threading.Thread):
    def __init__(self, source):
        super().__init__(daemon=True)
        self.source = source
        self.frame = None
        self.frame_time = 0.0
        self.error = ""
        self.running = True
        self.lock = threading.Lock()
        is_url = isinstance(source, str) and source.startswith("http")
        # ".../capture" = ask for one JPEG at a time; anything else = video stream
        self.snapshot_mode = is_url and not source.rstrip("/").endswith("stream")

    def run(self):
        cap = None
        while self.running:
            try:
                if self.snapshot_mode:
                    with urllib.request.urlopen(self.source, timeout=4) as reply:
                        data = reply.read()
                    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                else:
                    if cap is None or not cap.isOpened():
                        cap = cv2.VideoCapture(self.source)
                    ok, frame = cap.read()
                    if not ok:
                        cap.release()
                        cap = None
                        frame = None
                        self.error = "cannot read from camera"
                        time.sleep(1)
                if frame is not None:
                    with self.lock:
                        self.frame = frame
                        self.frame_time = time.time()
                        self.error = ""
            except Exception as exc:   # WiFi hiccup, wrong IP, camera rebooting...
                self.error = str(exc)[:70]
                time.sleep(1)
        if cap is not None:
            cap.release()

    def latest(self):
        """Returns (frame, age_in_seconds, error_text)."""
        with self.lock:
            if self.frame is None:
                return None, 999.0, self.error
            return self.frame.copy(), time.time() - self.frame_time, self.error

    def stop(self):
        self.running = False


# =============================================================================
# 2) ALERTS: Telegram photo message, laptop beep, ESP32-CAM flash LED.
#    Everything runs in a background thread so the video never freezes.
# =============================================================================
def beep():
    try:
        import winsound                      # Windows
        winsound.Beep(1200, 500)
        return
    except ImportError:
        pass
    for sound in ("/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga",
                  "/usr/share/sounds/freedesktop/stereo/bell.oga"):
        if os.path.exists(sound):            # Ubuntu
            try:
                subprocess.Popen(["paplay", sound], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
                return
            except FileNotFoundError:
                break
    print("\a", end="", flush=True)          # terminal bell as last resort


class Notifier:
    def __init__(self, source):
        self.telegram_on = bool(config.TELEGRAM_TOKEN and config.TELEGRAM_CHAT_ID)
        self.flash_url = None
        if isinstance(source, str) and source.startswith("http"):
            u = urlparse(source)
            # the real ESP32-CAM streams on :81 but takes commands on :80;
            # any other port (e.g. the phone simulator on :8081) takes commands on the same port
            port = f":{u.port}" if u.port and u.port != 81 else ""
            self.flash_url = f"{u.scheme}://{u.hostname}{port}/flash"

    def notify(self, decision, image):
        ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
        photo = jpg.tobytes() if ok else None
        threading.Thread(target=self._work, args=(decision, photo), daemon=True).start()

    def _work(self, d, photo):
        if d.level == ALERT:
            if config.SOUND_ON_ALERT:
                beep()
            if config.FLASH_ON_ALERT and self.flash_url:
                self.blink_flash()
        if self.telegram_on:
            self._telegram(d, photo)

    def _telegram(self, d, photo):
        import requests  # installed together with ultralytics
        caption = (f"SmartEye {d.level}: {d.title}\n"
                   + "\n".join(f"- {r}" for r in d.reasons)
                   + f"\nAdvice: {d.advice}\n{datetime.now():%Y-%m-%d %H:%M:%S}")
        base = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}"
        try:
            if photo:
                reply = requests.post(f"{base}/sendPhoto",
                                      data={"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption},
                                      files={"photo": ("alert.jpg", photo, "image/jpeg")},
                                      timeout=15)
            else:
                reply = requests.post(f"{base}/sendMessage",
                                      data={"chat_id": config.TELEGRAM_CHAT_ID, "text": caption},
                                      timeout=15)
            if reply.ok:
                print(f"Telegram message delivered: {d.title}")
            else:
                print("Telegram error:", reply.text[:200])
        except Exception as exc:
            print("Telegram failed (is there internet on the hotspot?):", exc)

    def send_test(self):
        """Key 't': checks the Telegram setup without waiting for a real alert."""
        if not self.telegram_on:
            print("Telegram is OFF: put TELEGRAM_TOKEN and TELEGRAM_CHAT_ID in config.py first.")
            return
        d = Decision(INFO, "TEST MESSAGE", "Nothing to do, this is a test",
                     ["you pressed t on the laptop"], "test")
        print("Sending Telegram test message...")
        threading.Thread(target=self._telegram, args=(d, None), daemon=True).start()

    def set_flash(self, on):
        if not self.flash_url:
            return
        try:
            urllib.request.urlopen(f"{self.flash_url}?on={1 if on else 0}", timeout=2).read()
        except Exception as exc:
            print("Flash command failed:", exc)

    def blink_flash(self, times=3):
        for _ in range(times):
            self.set_flash(True)
            time.sleep(0.25)
            self.set_flash(False)
            time.sleep(0.25)


# =============================================================================
# 3) LOGS: the history the DSS keeps (useful for the report and the demo)
# =============================================================================
class SessionLogger:
    def __init__(self, folder):
        self.folder = folder
        os.makedirs(os.path.join(folder, "snapshots"), exist_ok=True)
        self.events_csv = os.path.join(folder, "events.csv")
        self.status_csv = os.path.join(folder, "occupancy.csv")
        self._header(self.events_csv, ["time", "level", "title", "advice", "reasons",
                                       "people", "risk", "snapshot"])
        self._header(self.status_csv, ["time", "people", "belongings", "risk", "armed",
                                       "top_decision"])
        self.last_status = 0.0

    @staticmethod
    def _header(path, columns):
        if not os.path.exists(path):
            with open(path, "w", newline="") as f:
                csv.writer(f).writerow(columns)

    @staticmethod
    def _append(path, row):
        with open(path, "a", newline="") as f:
            csv.writer(f).writerow(row)

    def snapshot(self, image, tag):
        name = f"{datetime.now():%Y-%m-%d_%H-%M-%S}_{tag}.jpg"
        path = os.path.join(self.folder, "snapshots", name)
        cv2.imwrite(path, image)
        return path

    def event(self, d, state, snapshot_path):
        self._append(self.events_csv, [f"{datetime.now():%Y-%m-%d %H:%M:%S}", d.level, d.title,
                                       d.advice, " | ".join(d.reasons), state.people,
                                       state.risk, snapshot_path])

    def status(self, state, armed):
        now = time.time()
        if now - self.last_status < config.STATUS_LOG_EVERY_S:
            return
        self.last_status = now
        self._append(self.status_csv, [f"{datetime.now():%Y-%m-%d %H:%M:%S}", state.people,
                                       sum(state.items.values()), state.risk, int(armed),
                                       state.decisions[0].title])


# =============================================================================
# 4) DRAWING: boxes on the video + the dashboard panel on the right
#    Everything is laid out in "logical" pixels (a 1040 x 600 window) and then
#    multiplied by UI, so text stays sharp on 4K / HiDPI screens (UI = 2 there).
# =============================================================================
UI = 1.0   # drawing scale, set in main() by detect_ui_scale()


def detect_ui_scale():
    """2 on 4K / HiDPI screens, 1 on normal screens. config.UI_SCALE overrides it."""
    wanted = getattr(config, "UI_SCALE", 0)
    if wanted:
        return float(wanted)
    width = 0
    try:
        if sys.platform.startswith("win"):
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)      # report real pixels
            width = ctypes.windll.user32.GetSystemMetrics(0)
        else:
            out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True,
                                 timeout=3).stdout
            m = re.search(r"current (\d+) x (\d+)", out)
            width = int(m.group(1)) if m else 0
    except Exception:
        pass
    return 2.0 if width >= 2560 else 1.0


def s(v):
    """Logical pixels -> real pixels."""
    return int(round(v * UI))


def put(img, text, x, y, scale=0.5, color=TEXT, thick=1, font=FONT):
    cv2.putText(img, text, (s(x), s(y)), font, scale * UI, color, max(1, s(thick)), cv2.LINE_AA)


def rect(img, x1, y1, x2, y2, color, thick=1):
    cv2.rectangle(img, (s(x1), s(y1)), (s(x2), s(y2)), color,
                  -1 if thick < 0 else max(1, s(thick)))


def text_size(text, font, scale, thick=1):
    (w, h), _ = cv2.getTextSize(text, font, scale * UI, max(1, s(thick)))
    return w / UI, h / UI


def draw_boxes(frame, detections, belongings):
    """detections are in logical pixels of the video area."""
    for d in detections:
        x1, y1, x2, y2 = d.box
        if d.label == "person":
            color = PERSON_COLOR
        elif d.label in belongings:
            color = ITEM_COLOR
        else:
            color = OTHER_COLOR
        rect(frame, x1, y1, x2, y2, color, 2)
        label = f"{d.label} {d.confidence:.0%}"
        tw, th = text_size(label, FONT, 0.55)
        top = max(0, y1 - th - 8)
        rect(frame, x1, top, x1 + tw + 8, top + th + 8, color, -1)
        put(frame, label, x1 + 4, top + th + 3, 0.55, (20, 20, 20))


def draw_panel(state, armed, fps, cam_text, height):
    p = np.full((s(height), s(PANEL_W), 3), BG, np.uint8)
    x = 20

    # Header + mode badge
    put(p, "SmartEye", x, 38, 0.95, TEXT, 2, BOLD)
    put(p, "Decision Support", x, 60, 0.5, MUTED)
    badge, badge_color = ("ARMED", LEVEL_COLORS[ALERT]) if armed else ("DISARMED", LEVEL_COLORS[OK])
    bw, _ = text_size(badge, BOLD, 0.55)
    rect(p, PANEL_W - bw - 36, 22, PANEL_W - 16, 50, badge_color, -1)
    put(p, badge, PANEL_W - bw - 26, 42, 0.55, (20, 20, 20), 1, BOLD)

    # People + belongings cards
    y = 78
    rect(p, x, y, x + 120, y + 80, CARD, -1)
    put(p, "PEOPLE", x + 12, y + 22, 0.45, MUTED)
    put(p, str(state.people), x + 12, y + 66, 1.5, TEXT, 3, BOLD)
    rect(p, x + 132, y, PANEL_W - 20, y + 80, CARD, -1)
    put(p, "BELONGINGS", x + 144, y + 22, 0.45, MUTED)
    if state.items:
        for i, (name, n) in enumerate(list(state.items.items())[:3]):
            put(p, f"{n} x {name}", x + 144, y + 44 + 16 * i, 0.48, TEXT)
    else:
        put(p, "none", x + 144, y + 50, 0.5, MUTED)

    # Risk gauge (weighted sum of criteria)
    y = 180
    level = risk_label(state.risk)
    put(p, "RISK SCORE", x, y, 0.45, MUTED)
    put(p, f"{state.risk}/100  {level}", PANEL_W - 170, y, 0.55, RISK_COLORS[level], 1, BOLD)
    rect(p, x, y + 10, PANEL_W - 20, y + 26, CARD, -1)
    fill = (PANEL_W - 40) * state.risk / 100
    if fill > 0:
        rect(p, x, y + 10, x + fill, y + 26, RISK_COLORS[level], -1)
    parts = "  ".join(f"{k} {v:.0f}" for k, v in state.risk_parts.items())
    put(p, parts, x, y + 46, 0.42, MUTED)

    # Decisions with explanations
    y = 250
    put(p, "DECISIONS", x, y, 0.45, MUTED)
    y += 14
    for d in state.decisions[:3]:
        if y > height - 90:
            break
        color = LEVEL_COLORS[d.level]
        tw, th = text_size(d.level, BOLD, 0.45)
        rect(p, x, y, x + tw + 12, y + th + 10, color, -1)
        put(p, d.level, x + 6, y + th + 5, 0.45, (20, 20, 20), 1, BOLD)
        put(p, d.title, x + tw + 22, y + th + 5, 0.55, TEXT, 1, BOLD)
        y += th + 30
        for line in textwrap.wrap("-> " + d.advice, 44):
            put(p, line, x + 6, y, 0.46, color)
            y += 19
        for reason in d.reasons:
            for line in textwrap.wrap("because " + reason, 46):
                put(p, line, x + 6, y, 0.42, MUTED)
                y += 17
        y += 12

    # Footer
    rect(p, x, height - 56, PANEL_W - 20, height - 56, CARD, 1)
    put(p, f"{fps:4.1f} FPS   camera: {cam_text}", x, height - 34, 0.42, MUTED)
    put(p, "a arm  s snap  f flash  c collect  t tg  q quit", x, height - 14, 0.42, MUTED)
    return p


def in_zone(d, width, height, zone):
    """True if the centre of detection d is inside the zone (fractions of the picture)."""
    x1, y1, x2, y2 = d.box
    cx, cy = (x1 + x2) / 2 / width, (y1 + y2) / 2 / height
    left, top, right, bottom = zone
    return left <= cx <= right and top <= cy <= bottom


def compose(frame, detections, state, armed, fps, cam_text, belongings,
            ignored=(), zone=(0.0, 0.0, 1.0, 1.0)):
    """Builds the full window: annotated video on the left, dashboard on the right."""
    # resize first, then draw, so boxes and labels look the same for any camera resolution
    k = VIEW_W / frame.shape[1]                 # camera pixels -> logical pixels
    vh = frame.shape[0] * k                     # logical height of the video
    video = cv2.resize(frame, (s(VIEW_W), s(vh)), interpolation=cv2.INTER_LINEAR)

    def to_logical(dets, suffix=""):
        return [Detection(d.label + suffix, d.confidence, tuple(v * k for v in d.box))
                for d in dets]

    if tuple(zone) != (0.0, 0.0, 1.0, 1.0):        # show the detection zone
        l, t, r, b = zone
        rect(video, l * VIEW_W, t * vh, r * VIEW_W - 1, b * vh - 1, (255, 255, 255), 1)
        put(video, "detection zone", l * VIEW_W + 6, t * vh + 18, 0.45, (255, 255, 255))
    draw_boxes(video, to_logical(ignored, " (ignored)"), set())   # grey boxes
    draw_boxes(video, to_logical(detections), belongings)

    height = max(MIN_H, vh)
    panel = draw_panel(state, armed, fps, cam_text, height)
    canvas = np.full((panel.shape[0], video.shape[1] + panel.shape[1], 3), BG, np.uint8)
    canvas[:video.shape[0], :video.shape[1]] = video

    # CCTV-style time stamp
    stamp = f"CAM-01  {datetime.now():%Y-%m-%d %H:%M:%S}"
    put(canvas, stamp, 12, vh - 14, 0.55, (0, 0, 0), 3)
    put(canvas, stamp, 12, vh - 14, 0.55, TEXT, 1)

    # Flashing red frame around the video during an ALERT
    if state.decisions[0].level == ALERT and int(time.time() * 2) % 2 == 0:
        rect(canvas, 0, 0, VIEW_W - 1, vh - 1, LEVEL_COLORS[ALERT], 8)

    canvas[:, video.shape[1]:] = panel
    return canvas


def waiting_screen(error, source):
    canvas = np.full((s(MIN_H), s(VIEW_W) + s(PANEL_W), 3), BG, np.uint8)
    put(canvas, "Waiting for camera...", 40, 260, 1.0, TEXT, 2, BOLD)
    put(canvas, f"source: {source}", 40, 300, 0.55, MUTED)
    if error:
        put(canvas, f"last error: {error}", 40, 330, 0.5, LEVEL_COLORS[WARNING])
    put(canvas, "Check: camera powered? same hotspot? correct IP in config.py?", 40, 380, 0.5, MUTED)
    return canvas


# =============================================================================
# 5) MAIN LOOP
# =============================================================================
def pick_source():
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        return int(arg) if arg.isdigit() else arg
    return config.CAMERA_SOURCE


def pick_device():
    """'auto' -> the NVIDIA graphics card if PyTorch can use it, otherwise the CPU."""
    import torch
    wanted = str(getattr(config, "DEVICE", "auto")).lower()
    if wanted == "cpu" or (wanted == "auto" and not torch.cuda.is_available()):
        return "cpu", "CPU"
    if not torch.cuda.is_available():
        print("DEVICE is 'cuda' but PyTorch can't see the graphics card - using the CPU.")
        return "cpu", "CPU"
    return 0, "GPU " + torch.cuda.get_device_name(0)


def main():
    # Always work inside the laptop/ folder, so the model file and the logs end up here
    # no matter where the program is started from.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    source = pick_source()
    cam_text = "webcam" if isinstance(source, int) else urlparse(source).hostname
    print(f"SmartEye starting - camera source: {source}")
    print("Loading the AI model (first run downloads it, please wait)...")
    from ultralytics import YOLO          # imported here so the rest of the file loads fast
    device, device_name = pick_device()
    # A big model is fine on the graphics card but too slow on a CPU, so without a GPU
    # we fall back to the small CPU_MODEL. (No 16-bit "half" mode: with YOLO26 on this
    # ultralytics version it is slower and can return no detections at all.)
    model_name = config.MODEL if device != "cpu" else getattr(config, "CPU_MODEL", config.MODEL)
    custom = getattr(config, "CUSTOM_MODEL", "")
    if custom:                            # a model trained for this room (train_new_environment.py)
        if os.path.exists(custom):
            model_name = custom
        else:
            print(f"CUSTOM_MODEL '{custom}' not found - using the normal model {model_name}.")
    model = YOLO(model_name)
    print(f"AI model: {model_name} on {device_name}")

    engine = DecisionEngine(
        capacity=config.ROOM_CAPACITY, belongings=config.BELONGINGS,
        unattended_after=config.UNATTENDED_AFTER_S, empty_after=config.EMPTY_AFTER_S,
        intruder_after=config.INTRUDER_AFTER_S, crowd_after=config.CROWD_AFTER_S,
        cooldown=config.ALERT_COOLDOWN_S, notify_level=config.NOTIFY_LEVEL,
        weights=config.RISK_WEIGHTS)
    grabber = FrameGrabber(source)
    grabber.start()
    notifier = Notifier(source)
    log = SessionLogger(config.LOG_FOLDER)
    if not notifier.telegram_on:
        print("Telegram alerts are OFF (no token/chat id in config.py) - that's fine for testing.")

    armed = config.START_ARMED
    flash_on = False
    fps, last = 0.0, time.time()
    belongings = set(config.BELONGINGS)
    zone = tuple(getattr(config, "DETECTION_ZONE", (0.0, 0.0, 1.0, 1.0)))
    global UI
    UI = detect_ui_scale()
    print(f"Display scale: {UI:g}x (change UI_SCALE in config.py if the window is too big/small)")
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO | cv2.WINDOW_GUI_NORMAL)
    sized = False
    print("Running. Keys: a = arm/disarm, s = snapshot, f = flash, c = training picture, t = Telegram test, q = quit")

    while True:
        frame, age, error = grabber.latest()
        if frame is None or age > 5:
            view = waiting_screen(error, source)
        else:
            result = model.predict(frame, conf=config.CONFIDENCE, imgsz=config.IMAGE_SIZE,
                                   device=device, verbose=False)[0]
            found = [
                Detection(result.names[int(c)], float(p), tuple(int(v) for v in box))
                for box, c, p in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist(),
                                     result.boxes.conf.tolist())
            ]
            h, w = frame.shape[:2]
            detections = [d for d in found if in_zone(d, w, h, zone)]
            ignored = [d for d in found if not in_zone(d, w, h, zone)]
            state = engine.update(detections, armed)

            now = time.time()
            fps = 0.9 * fps + 0.1 / max(1e-6, now - last)
            last = now

            view = compose(frame, detections, state, armed, fps, cam_text, belongings,
                           ignored, zone)
            for d in state.new_alerts:
                path = log.snapshot(view, d.key)
                log.event(d, state, path)
                notifier.notify(d, view)
                print(f"[{datetime.now():%H:%M:%S}] {d.level}: {d.title} - {'; '.join(d.reasons)}")
            log.status(state, armed)

        cv2.imshow(WINDOW, view)
        if not sized:                    # start at exactly 1 screen pixel per image pixel
            cv2.resizeWindow(WINDOW, view.shape[1], view.shape[0])
            sized = True
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            break
        if key == ord("a"):
            armed = not armed
            print("System", "ARMED (after-hours mode)" if armed else "DISARMED")
        elif key == ord("s"):
            print("Saved", log.snapshot(view, "manual"))
        elif key == ord("f"):
            flash_on = not flash_on
            notifier.set_flash(flash_on)
        elif key == ord("t"):
            notifier.send_test()
        elif key == ord("c") and frame is not None:
            # raw camera picture (no boxes) for teaching SmartEye this room later
            room = getattr(config, "ENVIRONMENT_NAME", "my_room")
            folder = os.path.join("environments", room, "images")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"{datetime.now():%Y%m%d_%H%M%S_%f}.jpg")
            cv2.imwrite(path, frame)
            print("Training picture saved:", path)

    grabber.stop()
    notifier.set_flash(False)
    cv2.destroyAllWindows()
    print("Bye! Logs are in the", config.LOG_FOLDER, "folder. Run plot_session.py for charts.")


if __name__ == "__main__":
    main()

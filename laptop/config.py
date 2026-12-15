"""
config.py - all SmartEye settings in one place. Edit this file only.
"""
import os

# ---------------------------------------------------------------------------
# 1) WHERE DO THE PICTURES COME FROM?
#    0                                   -> your laptop webcam (test BEFORE buying hardware)
#    "http://192.168.43.50/capture"      -> ESP32-CAM, one photo at a time (recommended)
#    "http://192.168.43.50:81/stream"    -> ESP32-CAM, continuous video stream
#    Replace 192.168.43.50 with the IP address printed in the Arduino Serial Monitor.
#
#    "smarteye.local" is the camera's fixed name, so it keeps working if its IP changes.
#    If it ever stops working, use the IP from the Serial Monitor (e.g. "http://10.214.168.49/capture").
#    Laptop webcam instead: CAMERA_SOURCE = 0
#    (Measured 1 Dec 2026: /capture gives ~10 FPS. The :81/stream option does NOT work with OpenCV.)
# ---------------------------------------------------------------------------
CAMERA_SOURCE = "http://smarteye.local/capture"

# ---------------------------------------------------------------------------
# 2) THE AI MODEL (downloaded automatically the first time you run)
#    YOLO26 comes in 5 sizes: n (nano) < s < m < l < x (bigger = more accurate, slower).
#    Measured on this laptop (NVIDIA T1200 4 GB), ESP32-CAM-style 640x480 pictures:
#      yolo26n  12 ms on GPU / 21 ms on CPU   finds 26 of ~30 test people
#      yolo26s  14 ms        / 52 ms          29
#      yolo26l  45 ms        / 167 ms         31   <- best balance on the GPU (~22 FPS)
#      yolo26x  88 ms        / 334 ms         32   (only ~11 FPS, not worth it)
# ---------------------------------------------------------------------------
# Keep these plain file names, NOT full paths: the project folder name contains an
# apostrophe (Fatma's) and the YOLO library removes apostrophes from paths.
MODEL = "yolo26l.pt"       # used on the NVIDIA graphics card
CPU_MODEL = "yolo26n.pt"   # used automatically when there is no usable graphics card
DEVICE = "auto"            # "auto" = graphics card if PyTorch can use it, else CPU. Or "cpu" / "cuda"
CONFIDENCE = 0.40      # ignore detections YOLO is less than 40% sure about
IMAGE_SIZE = 640       # smaller (e.g. 480 or 320) = faster but less accurate

# Only objects whose CENTRE is inside this part of the picture are counted.
# Fractions of the picture: (left, top, right, bottom). (0, 0, 1, 1) = whole picture.
# Use it to ignore the audience at the edges, e.g. (0.15, 0.0, 0.85, 1.0) ignores
# the left and right 15%. Ignored objects are drawn in grey with "(ignored)".
DETECTION_ZONE = (0.0, 0.0, 1.0, 1.0)

# Objects that count as "belongings" for the unattended-item rule.
# Names must be COCO class names (the 80 classes YOLO already knows).
# Tip for testing at home: add "bottle" - YOLO detects bottles very reliably.
BELONGINGS = ["backpack", "handbag", "suitcase", "laptop", "cell phone"]

# ---------------------------------------------------------------------------
# 3) DECISION RULES (the knowledge base of the Decision Support System)
# ---------------------------------------------------------------------------
ROOM_CAPACITY = 3          # more people than this -> "OVER CAPACITY"
UNATTENDED_AFTER_S = 10    # belongings alone this long -> WARNING (x2 -> ALERT)
EMPTY_AFTER_S = 15         # nobody for this long -> "ROOM EMPTY, save energy"
INTRUDER_AFTER_S = 1.5     # person visible this long while ARMED -> ALERT
CROWD_AFTER_S = 3          # over capacity this long -> WARNING
ALERT_COOLDOWN_S = 30      # don't repeat the same alert more often than this
NOTIFY_LEVEL = "WARNING"   # send notifications for WARNING and ALERT
START_ARMED = False        # press "a" in the app to arm / disarm

# Weighted Sum Model for the overall risk score (weights add up to 100)
RISK_WEIGHTS = {"intrusion": 60, "unattended": 30, "crowding": 10}

# ---------------------------------------------------------------------------
# 4) TELEGRAM ALERTS (optional - leave empty to disable)
#    a) In Telegram, talk to @BotFather -> /newbot -> copy the token
#    b) Send any message to your new bot, then run:  python telegram_get_chat_id.py
#    Paste the values below (or set them as environment variables).
#    Never share your token publicly (don't put it in your slides!).
# ---------------------------------------------------------------------------
TELEGRAM_TOKEN = os.environ.get("SMARTEYE_TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("SMARTEYE_TELEGRAM_CHAT_ID", "")

# ---------------------------------------------------------------------------
# 5) EXTRAS
# ---------------------------------------------------------------------------
FLASH_ON_ALERT = True      # blink the ESP32-CAM white LED when an ALERT fires
SOUND_ON_ALERT = True      # beep on the laptop when an ALERT fires
UI_SCALE = 0               # window sharpness: 0 = automatic (2x on 4K screens), or 1 / 1.5 / 2
LOG_FOLDER = "logs"        # events, occupancy history and alert snapshots
STATUS_LOG_EVERY_S = 5     # how often to save the occupancy history

# ---------------------------------------------------------------------------
# 6) NEW ENVIRONMENTS (see train_new_environment.py)
#    ENVIRONMENT_NAME: the room you are collecting training pictures for.
#      In SmartEye, key "c" saves the current camera picture into
#      environments/<ENVIRONMENT_NAME>/images/ for training later.
#    CUSTOM_MODEL: a model trained for one room. Set automatically by
#      "python train_new_environment.py use"; empty = normal YOLO26 (MODEL / CPU_MODEL).
# ---------------------------------------------------------------------------
ENVIRONMENT_NAME = "my_room"
CUSTOM_MODEL = ""

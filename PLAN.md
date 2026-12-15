# SmartEye plan: software first

**Scope (decided 25 Nov 2026):** ESP32-CAM + WiFi + YOLO + decision rules (DSS) + Telegram alerts.
**Not included:** the WiFi Radar / WiFi movement sensing (skip report chapters 7 and 8) and sensor fusion.

Tick the boxes as you go. Times assume about 1 hour a day.

---

## Day 1 (today): order the hardware first
It takes a few days to arrive, so order it before starting the software.
- [ ] ESP32-CAM, AI-Thinker, with OV2640 camera (≈ 495 EGP)
- [ ] ESP32-CAM-MB USB programmer (≈ 75 EGP)
- [ ] Micro-USB **data** cable (≈ 70 EGP)
- [ ] Recommended: a spare ESP32-CAM, plus a mini tripod with a ¼" screw if you'll print the case

---

## Part A: software (no hardware needed)

### A1. Set up Python (Day 1, ≈ 1.5 h, mostly downloading)
```bash
sudo apt install python3-venv python3-pip
cd "$HOME/College/Dr. Fatma's Hardware Project/laptop"
python3 -m venv .venv
source .venv/bin/activate
# NVIDIA graphics card (your Dell's T1200): GPU PyTorch, ~3 GB download
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130
# (no NVIDIA card? use .../whl/cpu instead - SmartEye then uses the small yolo26n model)
pip install -r requirements.txt
python test_decision_engine.py
```
- [x] **Done when:** it prints `All 5 decision-engine tests passed.`
  ✅ Done on 25 Nov 2026: `.venv` is installed (torch 2.14 with CUDA for the T1200 graphics card, ultralytics 8.4, OpenCV 5.1) and all YOLO26 models are downloaded. SmartEye uses `yolo26l` on the graphics card (about 17 FPS for the whole app) and falls back to `yolo26n` on the CPU.

Every time you open a new terminal, run `cd` to the `laptop` folder and then `source .venv/bin/activate` again.

### A2. First run with the laptop webcam (Day 2, ≈ 1 h)
```bash
python smart_eye.py 0
```
- [ ] The first run downloads the YOLO model, a few MB (needs internet)
- [ ] Boxes appear around you and around objects (try a bottle, phone, backpack)
- [ ] Learn the keys: `a` arm/disarm · `s` snapshot · `f` flash (does nothing on the webcam) · `q` quit
- [ ] **Done when:** the people count and belongings on the right side change as you move.

### A3. Trigger every decision rule (Day 2–3, ≈ 1 h)
Use the webcam and a backpack (or add `"bottle"` to `BELONGINGS` in `config.py` for easy testing).
- [ ] **R5 NORMAL:** sit in view
- [ ] **R2 UNATTENDED ITEM:** leave the bag in view and step out. You get WARNING at 10 s, then ALERT at 20 s.
- [ ] **R1 INTRUDER:** press `a` (armed), then walk into view. You get ALERT and a beep.
- [ ] **R3 OVER CAPACITY:** temporarily set `ROOM_CAPACITY = 0` in `config.py`, then sit in view
- [ ] **R4 ROOM EMPTY:** leave the room empty for 15 s
- [ ] Run `python plot_session.py`, then open `logs/session_summary.png`
- [ ] **Done when:** you've seen all 5 decisions on screen at least once.

### A4. Understand the code, for the viva (Day 3–4, ≈ 1.5 h)
- [ ] Read `decision_engine.py` next to report chapter 6. It's short and heavily commented.
- [ ] Change one threshold in `config.py` (e.g. `UNATTENDED_AFTER_S = 5`) and watch the effect
- [ ] Change `CONFIDENCE` between 0.25 and 0.7 and notice the false alarms vs. missed objects
- [ ] Be able to explain in your own words: YOLO, confidence threshold, the 5 rules, timers/grace period, and the weighted risk score
- [ ] **Done when:** you can answer the first 9 questions in report chapter 16 without looking.

### A5. Telegram alerts (Day 4, ≈ 30 min)
- [ ] In Telegram, open @BotFather and send `/newbot`, then copy the token
- [ ] Send "hi" to your new bot, then run `python telegram_get_chat_id.py`
- [ ] Put the token and chat id into `config.py`
- [ ] **Done when:** leaving a bag alone sends a photo with the reasons to your phone.

### A6. Prepare the demo story (Day 5, ≈ 1 h)
- [ ] Choose demo settings in `config.py`: `ROOM_CAPACITY = 3`, `UNATTENDED_AFTER_S = 10`
- [ ] Take snapshots (`s`) of each decision for your slides
- [ ] Save `session_summary.png` for a "DSS reporting" slide

### A6b. Test with your phone as a fake ESP32-CAM (optional, ≈ 20 min)
- [ ] Follow `PHONE_CAMERA.md`: IP Webcam app + `esp32cam_simulator.py`
- [ ] Repeat the A3 rule tests with ESP32-CAM-quality pictures (also try `--look dim`)

### A7. Test it in the showroom (≈ 75 min, bring 1–3 friends)
- [ ] Print `testing/Showroom_Test_Plan.pdf` and work through sections 0–7 in the real room
- [ ] Fix any failures at home using its section 7 (all changes are in `config.py`)

**✅ Software milestone:** the whole demo (chapter 13 script) works on the webcam. From here, the ESP32-CAM only replaces the webcam as the picture source.

---

## Part B: hardware (when the parts arrive)

### B1. Arduino IDE + flash the camera (≈ 1.5 h)
Follow report chapter 11, Phase 0 step 2 and Phase 2.
- [ ] Install Arduino IDE 2 and add the ESP32 boards package
- [ ] Run `sudo usermod -aG dialout $USER`, then `sudo apt remove brltty`, then log out and back in
- [ ] Set your phone hotspot to **2.4 GHz**, then put its name and password into `SmartEye_CAM.ino`
- [ ] **Using an FTDI232 instead of the MB board?** Unplug USB first. Set the FTDI's voltage jumper to **5V**, then wire it with 5 female-to-female jumper wires:
  FTDI `VCC`→CAM `5V` · FTDI `GND`→CAM `GND` · FTDI `TX`→CAM `U0R` · FTDI `RX`→CAM `U0T` · CAM `IO0`→CAM `GND` (the second GND pin, only while uploading).
  When Arduino shows `Connecting....`, press the small RST button on the back of the camera once. After the upload, remove the `IO0` wire and press RST again so the program starts.
- [ ] Choose board "AI Thinker ESP32-CAM" and upload. Read the IP address in the Serial Monitor (115200 baud).
- [x] **Done when:** `http://<camera-ip>/` shows live video in the laptop's browser (laptop on the same hotspot).
  ✅ Done on 1 Dec 2026 using an ESP32-CAM-MB (the FTDI wiring never worked). Uploaded with `arduino-cli` (`~/.local/bin/arduino-cli`, board `esp32:esp32:esp32cam`). Picture rotated 180° in the firmware. Camera was at `10.214.168.49` on the SmartEye hotspot (the address can change after a restart: read it in the Serial Monitor).

### B2. Connect the camera to SmartEye (≈ 1 h)
- [ ] In `config.py`, set `CAMERA_SOURCE = "http://<camera-ip>/capture"`
- [ ] Run `python smart_eye.py` and check you get at least 5 FPS. Press `f` to blink the flash.
- [ ] Repeat the A3 rule tests with the real camera
- [ ] **Done when:** the full demo works through the ESP32-CAM.

### B3. Case (optional, ≈ 1 h of your time + printing)
- [ ] Get a price using `enclosure/quote/` (send it to a shop now, during Part A)
- [ ] Measure your boards, update `enclosure/make_case.py`, print `fit_test_plate.stl`, then print the case

---

## Part C: finish (≈ 4 h)
- [ ] Make the slides: problem, architecture diagram (report ch. 4), YOLO, DSS rules + risk score, live demo, limitations, future work
- [ ] Study the viva Q&A (report ch. 16)
- [ ] Rehearse the 5-minute demo **3 times**, once in the real room if possible
- [ ] Record a backup video of a perfect run
- [ ] Night before: run through the checklist in report chapter 13

## Suggested dates
| When | What |
|---|---|
| 25–29 Nov | Order parts · A1–A6 (software complete on webcam) |
| ~30 Nov – 3 Dec | Parts arrive · B1–B2 |
| 4–7 Dec | Case (optional) · slides |
| 8–14 Dec | Viva study · 3 rehearsals · backup video |
| 15–21 Dec | Buffer for surprises |

If your deadline is 8 December, skip the case and do Part C over 5–7 December.

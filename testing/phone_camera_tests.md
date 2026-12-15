# SmartEye test cases: phone as the ESP32-CAM

**Date:** 30 Nov 2026 · **Time needed:** about 45 min · **Props:** a backpack (or a bottle, see note under test 7)

The setup is already running in two Terminal tabs:

| Tab | What runs | Command (to restart it: click the tab, press ↑ then Enter) |
|---|---|---|
| **Fake ESP32-CAM** | turns the phone picture into ESP32-CAM-quality pictures | `python esp32cam_simulator.py http://192.168.1.6:8080` |
| **SmartEye** | YOLO + decision rules + alerts (opens the SmartEye window) | `python smart_eye.py http://127.0.0.1:8081/capture` |

The old logs from 25 Nov were moved to `laptop/logs_2026-11-25`, so `laptop/logs` holds only today's test.

## Before you start (5 min)
1. **Phone:** IP Webcam running ("Start server"), **back camera** facing a chair or table about **2 m away**, phone propped up and plugged in. Don't touch it during the tests.
2. **Laptop out of view:** put the laptop next to or behind the phone. `laptop` and `cell phone` count as belongings, so a laptop in view would trigger the unattended-item rule. You also need to be able to step out of the picture and still see the screen.
3. **Check Telegram without touching the phone:** after each alert, look for `Telegram message delivered: ...` in the SmartEye tab (or use Telegram Web on the laptop). Read the phone's messages at the end.
4. SmartEye keys (click the SmartEye window first): `a` arm/disarm · `s` snapshot · `f` flash (phone torch) · `t` Telegram test · `q` quit

Write **P** (pass) or **F** (fail) and what you saw in the last column.

---

## Part 1: connection (5 min)

| # | Test | Steps | Expected | Result |
|---|---|---|---|---|
| 1 | Picture arrives | Look at the SmartEye window | Live picture of the room, slightly blurry/noisy (ESP32-CAM look), not black | |
| 2 | Frame rate | Read **FPS** at the bottom of the window | **≥ 5 FPS** (expect about 10–12, the fake camera's limit) | FPS: ___ |
| 3 | Person detected | Sit in the chair facing the camera | Box labelled `person` with confidence **≥ 50%**, people = 1 | conf: ___ % |
| 4 | Flash | Press `f`, wait 2 s, press `f` again | Phone torch turns on, then off. (Some phones block the torch while filming: note it and carry on) | |
| 5 | Telegram link | Press `t` | SmartEye tab prints `Telegram message delivered: TEST MESSAGE` within 10 s | ___ s |

## Part 2: the 5 decision rules (20 min)

| # | Rule | Steps | Expected | Result |
|---|---|---|---|---|
| 6 | **R5 NORMAL** | Sit in view, no bag | **OK · NORMAL**, people = 1, risk **0 (LOW)** | |
| 7 | **R2 UNATTENDED, warning** | Put the backpack on the chair/table, check it gets a box, then step completely out of the picture | **WARNING · UNATTENDED ITEM** at **≈ 10 s**, risk ≈ 15. Telegram photo sent | at ___ s |
| 8 | **R2 escalates to ALERT** | Stay out of the picture | **ALERT** at **≈ 20 s**, risk **30 (MEDIUM)**, red flashing border, laptop **beep**, torch blinks **3×**, 2nd Telegram photo | at ___ s |
| 9 | Owner returns | Walk back next to the bag | UNATTENDED disappears within **≈ 1–2 s**, back to NORMAL, risk 0 | |
| 10 | Cool-down (no spam) | Right after test 9, step out again and wait 25 s | WARNING then ALERT show **on screen**, but **no** new Telegram and **no** new line in the SmartEye tab (same alert < 30 s ago) | |
| 11 | **R1 INTRUDER** | Take the bag away. Step out of view, press `a` (badge turns red **ARMED**), then walk in | **ALERT · INTRUDER DETECTED** within **≈ 2 s**, risk **60 (HIGH)**, beep, torch blinks, Telegram photo | |
| 12 | Disarm | Stay in view, press `a` again | Badge back to disarmed, **NORMAL**, risk 0, no more intruder alerts | |
| 13 | **R3 OVER CAPACITY** | Press `q`. In `laptop/config.py` set `ROOM_CAPACITY = 0`, save, restart SmartEye (↑ Enter), sit in view 3 s | **WARNING · OVER CAPACITY** ("1 people in view, capacity is 0"), risk 10, Telegram | |
| 14 | Put it back | Press `q`, set `ROOM_CAPACITY = 3` again, save, restart | Back to NORMAL when you sit in view | |
| 15 | **R4 ROOM EMPTY** | No bag, no laptop in view. Leave the picture for 15 s | **INFO · ROOM EMPTY** "Turn off lights and AC" at **≈ 15 s**, **no** Telegram (INFO is below the WARNING notify level) | at ___ s |

> **Note for test 7:** if YOLO doesn't box your backpack, try another bag, add light, or move it closer. Backup prop: add `"bottle"` to `BELONGINGS` in `config.py`, restart, and use a water bottle (YOLO finds bottles very reliably).

## Part 3: things that go wrong on demo day (15 min)

| # | Test | Steps | Expected | Result |
|---|---|---|---|---|
| 16 | Camera goes offline | In the **Fake ESP32-CAM** tab press **Ctrl+C**. Wait 10 s. Then press ↑ Enter to restart it | After ≈ 5 s SmartEye shows **"Waiting for camera..."** and does **not** crash. Video comes back by itself within ≈ 5 s of the restart | |
| 17 | Weak WiFi | Ctrl+C the fake camera, restart it with `python esp32cam_simulator.py http://192.168.1.6:8080 --fps 6 --drop 0.1` (slow camera, 10% of pictures lost). Repeat test 11 (intruder) | FPS lower but **≥ 4**, no "Waiting for camera", intruder ALERT still fires | FPS: ___ |
| 18 | Dark room | Restart the fake camera with `... --look dim` (switch your room light off too if you like). Repeat tests 3 and 7 | Person still detected (confidence may drop, note it). Bag still detected. If not, demo-day fix: lights on or `f` flash | conf: ___ % |
| 19 | Back to normal | Restart the fake camera with the plain command (no options) | Picture back to normal quality | |
| 20 | Snapshot | Press `s` | SmartEye tab prints `Saved logs/snapshots/...manual.jpg` | |

## Part 4: logs and charts for the report (5 min)

| # | Test | Steps | Expected | Result |
|---|---|---|---|---|
| 21 | Clean exit | Press `q` in the SmartEye window | Window closes, prints `Bye! Logs are in the logs folder` | |
| 22 | Event log | Open `laptop/logs/events.csv` | One line per alert from tests 7, 8, 11, 13 (and 17), with time, level, reasons, risk, snapshot | |
| 23 | Session chart | In the SmartEye tab run `python plot_session.py`, open `laptop/logs/session_summary.png` | 3 charts: people in the room, risk score over time, notifications sent by rule | |

---

## If a test fails
| Problem | Fix (all in `laptop/config.py`, then restart SmartEye) |
|---|---|
| Black picture / "Waiting for camera..." | Phone face down or lens covered? IP Webcam still running? Phone and laptop on the same WiFi? Open `http://192.168.1.6:8080` in the browser to check |
| Picture freezes when the phone screen goes off | Phone Settings → Apps → IP Webcam → Battery → **Unrestricted** |
| Bag not detected | More light, closer camera, or `CONFIDENCE = 0.30`. Backup: bottle (note under test 7) |
| Ghost people / wrong objects | `CONFIDENCE = 0.50`, remove posters or screens showing people from view |
| Laptop or other people at the edges are counted | Move them out of view, or `DETECTION_ZONE = (0.15, 0.0, 0.85, 1.0)` |
| No Telegram, `Telegram failed` in the SmartEye tab | Check the internet on the WiFi, press `t` again |
| FPS below 5 | Close other programs, plug in the charger, or `IMAGE_SIZE = 480` |
| Scenes feel too slow for a 5-minute demo | `UNATTENDED_AFTER_S = 6`, `EMPTY_AFTER_S = 8` |

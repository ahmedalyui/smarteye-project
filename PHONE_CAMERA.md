# Use your Samsung phone as a fake ESP32-CAM

Until the real ESP32-CAM arrives, your phone can play its role. `laptop/esp32cam_simulator.py` takes the phone's video and turns it into **ESP32-CAM-style pictures**:
- 640×480 resolution
- the narrower 66° lens
- softer, noisier pictures with duller colours and stronger JPEG compression
- about 12 frames per second

It also answers on the **same web addresses as the ESP32-CAM** (`/capture`, `/stream`, `/flash`), so SmartEye runs exactly as it will with the real camera. The phone's torch becomes the flash LED.

```
Samsung phone (IP Webcam app) --WiFi--> esp32cam_simulator.py --> smart_eye.py
     real camera + torch                 "ESP32-CAM look"           YOLO + DSS
```

## 1. Phone setup (once, about 5 minutes)
1. Play Store → install **IP Webcam** (the free app with the camera icon).
2. Open it. In the settings list:
   - **Video preferences → Video resolution →** `1280x720` (`640x480` also works)
   - **Video preferences → Quality →** `80`
3. Stop Samsung from closing the app in the background: phone **Settings → Apps → IP Webcam → Battery → Unrestricted**.
4. Scroll to the bottom and tap **Start server**. The screen shows an address like **`http://192.168.1.23:8080`**. Write it down.
5. Put the phone where the camera will stand (phone holder or tripod), **back camera** facing the demo desk, and keep it plugged in.

**Network:** the phone and laptop must be on the same WiFi. If the laptop is connected to the **phone's own hotspot** and IP Webcam doesn't show an address, run `ip route | grep default` on the laptop. The address after `via` is the phone; add `:8080`.

Quick check: open `http://<phone-address>:8080` in the laptop's browser. You should see the IP Webcam page.

## 2. Run it (two terminals)
**Terminal 1, the fake ESP32-CAM:**
```bash
cd "$HOME/College/Dr. Fatma's Hardware Project/laptop" && source .venv/bin/activate && python esp32cam_simulator.py http://192.168.1.23:8080
```
(use your phone's address). It prints `Fake ESP32-CAM ready!` and, every 10 s, how many frames per second it's serving.

**Terminal 2, SmartEye:**
```bash
cd "$HOME/College/Dr. Fatma's Hardware Project/laptop" && source .venv/bin/activate && python smart_eye.py http://127.0.0.1:8081/capture
```
Or set `CAMERA_SOURCE = "http://127.0.0.1:8081/capture"` in `config.py` once, then just run `python smart_eye.py`.

To check: press **`f`** in SmartEye and the phone's torch turns on, just like the ESP32-CAM flash. On an ALERT the torch blinks 3 times.

To see the "ESP32-CAM view" alone, open `http://127.0.0.1:8081/` in the laptop's browser.

## 3. Options (add them to the Terminal 1 command)
| Option | What it does |
|---|---|
| `--look esp` | Default. Normal ESP32-CAM quality. |
| `--look dim` | Worst case: a dark, noisy picture like an ESP32-CAM in a poorly lit room. Use it to check your demo still works. |
| `--look raw` | The phone picture, only resized to 640×480 (for comparison). |
| `--lens 0` | Keep the phone's wide view instead of the narrower 66° ESP32-CAM lens. |
| `--fps 8` | A slower camera, like the ESP32-CAM on a weak WiFi link. |
| `--drop 0.05` | 5% of pictures fail, to test how SmartEye handles WiFi hiccups. |

## 4. What this simulation can and can't tell you
- ✅ **Good for:** camera placement and distance (same lens angle), detection confidence at ESP32-CAM resolution, all DSS rules, Telegram, flash, and the whole demo flow. In other words, every test in `testing/Showroom_Test_Plan.pdf` except section 8.
- ⚠️ **Approximation:** in a dark room the phone's camera brightens the image automatically, so the real ESP32-CAM will look **darker** than `--look esp`. If your room is dim, test with `--look dim` too.
- ⚠️ The narrower lens means the ESP32-CAM sees **less** than your phone. In a test photo, 2 of 4 people at the edges dropped out of view, so place the camera further back.
- 🔁 When the real ESP32-CAM arrives, repeat the key tests with it (test plan section 8, especially E5).

## If something goes wrong
| Problem | Fix |
|---|---|
| Simulator keeps printing `WAITING FOR PHONE` | Is "Start server" running on the phone? Same WiFi? Open the phone address in the laptop browser to check. |
| Stops working when the phone screen turns off | Set IP Webcam's battery setting to **Unrestricted** (step 1.3), or keep the screen on. |
| `Address already in use` | The simulator is already running in another terminal, or use `--port 8082` (and change the SmartEye address to match). |
| Torch doesn't react to `f` | Some phones block the torch while the camera runs. SmartEye still works; the flash just won't show. |
| Picture is sideways | In IP Webcam: **Video preferences → Video orientation → Landscape**, and hold the phone sideways. |

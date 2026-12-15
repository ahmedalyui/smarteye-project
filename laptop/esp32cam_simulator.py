"""
esp32cam_simulator.py - pretends to be the ESP32-CAM, using your PHONE's camera.

Until the real ESP32-CAM arrives, this lets SmartEye run exactly as it will on demo day:
  * same web addresses as the ESP32-CAM firmware:  /  /capture  /stream  /flash?on=1
  * pictures made to look like an ESP32-CAM (OV2640 sensor): 640x480, narrower lens,
    softer, noisier, less dynamic range, stronger JPEG compression, ~12 frames/s
  * /flash turns the phone's torch on/off, just like the ESP32-CAM's flash LED

Phone side (Android): install "IP Webcam" from the Play Store, tap "Start server",
and note the address it shows at the bottom, e.g. http://192.168.1.23:8080

Run (laptop, in the laptop/ folder with the venv active):
    python esp32cam_simulator.py http://192.168.1.23:8080
    python esp32cam_simulator.py http://192.168.1.23:8080 --look dim     # worst case: dark room
    python esp32cam_simulator.py 0                                        # laptop webcam instead
Then, in a SECOND terminal:
    python smart_eye.py http://127.0.0.1:8081/capture

Options:
    --look esp | dim | raw   picture style (default esp; raw = phone picture, only resized)
    --port 8081              where the fake camera answers
    --fps 12                 maximum frames per second (the real ESP32-CAM gets ~5-12)
    --drop 0.0               fraction of requests that fail, to simulate a weak WiFi link
    --lens 66                lens angle in degrees: 66 = standard ESP32-CAM lens, 0 = phone's own
"""
import argparse
import random
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

PHONE_LENS_DEG = 77        # typical phone main camera, diagonal field of view

LOOKS = {
    #       exposure  noise  blur  saturation  jpeg quality  vignette
    "esp": dict(gain=1.00, noise=4.0, blur=0.8, sat=0.82, jpeg=55, vig=0.22),
    "dim": dict(gain=0.62, noise=9.0, blur=1.1, sat=0.70, jpeg=45, vig=0.30),
    "raw": None,
}


# --------------------------------------------------------------------- phone input
class PhoneCamera(threading.Thread):
    """Keeps the newest frame from the phone (IP Webcam app) or a local webcam."""

    def __init__(self, source):
        super().__init__(daemon=True)
        self.source, self.frame, self.error = source, None, ""
        self.lock = threading.Lock()
        self.base = None
        if isinstance(source, str):
            self.base = source.rstrip("/")
            for suffix in ("/shot.jpg", "/video", "/photo.jpg"):
                if self.base.endswith(suffix):
                    self.base = self.base[: -len(suffix)]
        self.mode = "webcam" if self.base is None else self._probe()

    def _probe(self):
        """IP Webcam offers single pictures (/shot.jpg) and a video stream (/video)."""
        try:
            data = urllib.request.urlopen(self.base + "/shot.jpg", timeout=4).read()
            if cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) is not None:
                return "snapshot"
        except Exception as exc:
            self.error = str(exc)
        return "stream"

    def run(self):
        cap = None
        while True:
            try:
                if self.mode == "snapshot":
                    data = urllib.request.urlopen(self.base + "/shot.jpg", timeout=4).read()
                    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                else:
                    if cap is None or not cap.isOpened():
                        cap = cv2.VideoCapture(self.base + "/video" if self.base else self.source)
                    ok, frame = cap.read()
                    if not ok:
                        cap.release()
                        cap, frame = None, None
                        time.sleep(1)
                if frame is not None:
                    with self.lock:
                        self.frame, self.error = frame, ""
            except Exception as exc:
                self.error = str(exc)[:80]
                time.sleep(1)

    def latest(self):
        with self.lock:
            return None if self.frame is None else self.frame.copy()

    def torch(self, on):
        """IP Webcam's torch = our flash LED."""
        if self.base:
            try:
                urllib.request.urlopen(self.base + ("/enabletorch" if on else "/disabletorch"),
                                       timeout=3).read()
                return True
            except Exception as exc:
                print("Torch command failed:", exc)
        return False


# --------------------------------------------------------------------- ESP32-CAM look
def esp_look(frame, look, lens_deg, flash_boost):
    """Turns a phone picture into something that looks like an OV2640 / ESP32-CAM picture."""
    h, w = frame.shape[:2]
    # 1) 4:3 picture with the field of view of the ESP32-CAM lens (phones see wider)
    crop = 1.0
    if lens_deg and lens_deg < PHONE_LENS_DEG:
        crop = np.tan(np.radians(lens_deg / 2)) / np.tan(np.radians(PHONE_LENS_DEG / 2))
    cw, ch = w * crop, h * crop
    if cw / ch > 4 / 3:
        cw = ch * 4 / 3
    else:
        ch = cw * 3 / 4
    x0, y0 = int((w - cw) / 2), int((h - ch) / 2)
    img = frame[y0:y0 + int(ch), x0:x0 + int(cw)]
    img = cv2.resize(img, (640, 480), interpolation=cv2.INTER_AREA)   # VGA, like the sketch
    if look is None:
        return img, 85

    f = img.astype(np.float32) / 255.0
    # 2) exposure (+ simulated flash LED when no phone torch is available)
    f *= look["gain"] * (1.0 + flash_boost)
    # 3) small sensor: less dynamic range -> highlights clip, shadows crush
    f = np.clip((f - 0.04) * 1.12, 0, 1) ** 1.08
    # 4) cheaper colours: lower saturation and a slight greenish tint (typical OV2640 AWB)
    gray = f.mean(axis=2, keepdims=True)
    f = gray + (f - gray) * look["sat"]
    f *= np.array([0.97, 1.03, 0.98], np.float32)          # B, G, R
    # 5) cheap plastic lens: softer image and darker corners
    f = cv2.GaussianBlur(f, (0, 0), look["blur"])
    yy, xx = np.mgrid[0:480, 0:640].astype(np.float32)
    r2 = ((xx - 320) / 320) ** 2 + ((yy - 240) / 240) ** 2
    f *= (1.0 - look["vig"] * np.clip(r2 / 2.0, 0, 1))[..., None]
    # 6) sensor noise, stronger in dark areas (like a small sensor at high gain)
    lum = f.mean(axis=2, keepdims=True)
    sigma = (look["noise"] / 255.0) * (1.6 - lum)
    f += np.random.normal(0, 1, f.shape).astype(np.float32) * sigma
    return (np.clip(f, 0, 1) * 255).astype(np.uint8), look["jpeg"]


# --------------------------------------------------------------------- fake ESP32 web server
INDEX_HTML = b"""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SmartEye camera (simulator)</title>
<style>body{font-family:sans-serif;background:#0f172a;color:#e2e8f0;text-align:center;margin:0;padding:16px}
img{max-width:100%;border-radius:12px;border:2px solid #334155}a{color:#38bdf8;margin:0 8px}</style></head>
<body><h2>SmartEye ESP32-CAM <small style="color:#f59e0b">(phone simulator)</small></h2>
<img src="/stream" alt="live video">
<p><a href="/capture" target="_blank">Single photo</a>
<a href="#" onclick="fetch('/flash?on=1');return false">Flash ON</a>
<a href="#" onclick="fetch('/flash?on=0');return false">Flash OFF</a></p></body></html>"""


class FakeESP32:
    def __init__(self, camera, look, lens, fps, drop):
        self.camera, self.look, self.lens = camera, look, lens
        self.min_gap, self.drop = 1.0 / fps, drop
        self.flash_on, self.torch_ok = False, True
        self.lock = threading.Lock()
        self.last = 0.0
        self.count, self.t0 = 0, time.time()

    def jpeg(self):
        """One 'capture' of the fake ESP32-CAM: waits like the real sensor, returns JPEG bytes."""
        with self.lock:                                   # the real camera serves one at a time
            wait = self.min_gap - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            time.sleep(random.uniform(0.0, 0.03))         # WiFi jitter
            self.last = time.time()
        frame = self.camera.latest()
        if frame is None:
            return None
        boost = 0.6 if (self.flash_on and not self.torch_ok) else 0.0
        img, quality = esp_look(frame, self.look, self.lens, boost)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
        self.count += 1
        return buf.tobytes() if ok else None

    def set_flash(self, on):
        self.flash_on = on
        self.torch_ok = self.camera.torch(on) if self.camera.base else False


def make_handler(esp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):          # keep the terminal quiet
            pass

        def _send(self, code, ctype, body):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/":
                self._send(200, "text/html", INDEX_HTML)
            elif url.path == "/capture":
                if random.random() < esp.drop:      # simulated WiFi failure
                    time.sleep(2)
                    self._send(500, "text/plain", b"simulated WiFi drop")
                    return
                data = esp.jpeg()
                if data is None:
                    self._send(503, "text/plain", b"phone camera not ready")
                else:
                    self._send(200, "image/jpeg", data)
            elif url.path == "/stream":
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace;boundary=frame")
                self.end_headers()
                try:
                    while True:
                        data = esp.jpeg()
                        if data is None:
                            time.sleep(0.2)
                            continue
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n"
                                         + f"Content-Length: {len(data)}\r\n\r\n".encode()
                                         + data + b"\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    pass                            # viewer closed the page
            elif url.path == "/flash":
                on = parse_qs(url.query).get("on", ["0"])[0] not in ("0", "")
                esp.set_flash(on)
                self._send(200, "text/plain", b"OK")
            else:
                self._send(404, "text/plain", b"not found")
    return Handler


def main():
    ap = argparse.ArgumentParser(description="Fake ESP32-CAM fed by your phone camera")
    ap.add_argument("phone", help="IP Webcam address, e.g. http://192.168.1.23:8080 (or 0 = webcam)")
    ap.add_argument("--look", choices=list(LOOKS), default="esp")
    ap.add_argument("--port", type=int, default=8081)
    ap.add_argument("--fps", type=float, default=12.0)
    ap.add_argument("--drop", type=float, default=0.0)
    ap.add_argument("--lens", type=float, default=66.0)
    args = ap.parse_args()

    source = int(args.phone) if args.phone.isdigit() else args.phone
    camera = PhoneCamera(source)
    print(f"Phone/webcam source: {args.phone}  (mode: {camera.mode})")
    camera.start()
    esp = FakeESP32(camera, LOOKS[args.look], args.lens, args.fps, args.drop)
    try:
        server = ThreadingHTTPServer(("0.0.0.0", args.port), make_handler(esp))
    except OSError:
        raise SystemExit(f"\nPort {args.port} is already in use - is the simulator already running "
                         f"in another terminal?\nClose it (Ctrl+C there), or run with "
                         f"--port {args.port + 1} and use http://127.0.0.1:{args.port + 1}/capture "
                         f"in SmartEye.\nTo see what uses the port:  ss -ltnp | grep {args.port}")
    print("--------------------------------------------------")
    print("Fake ESP32-CAM ready! Put this in laptop/config.py (or pass it to smart_eye.py):")
    print(f'  CAMERA_SOURCE = "http://127.0.0.1:{args.port}/capture"')
    print(f"Live view in a browser:  http://127.0.0.1:{args.port}/")
    print(f"Look: {args.look} · lens {args.lens:g} deg · max {args.fps:g} FPS · drop {args.drop:.0%}")
    print("Stop with Ctrl+C")
    print("--------------------------------------------------")

    def status():
        while True:
            time.sleep(10)
            waiting = "" if camera.latest() is not None else f"  WAITING FOR PHONE ({camera.error})"
            rate = esp.count / max(1e-6, time.time() - esp.t0)
            esp.count, esp.t0 = 0, time.time()
            print(f"[simulator] serving {rate:4.1f} frames/s{waiting}")
    threading.Thread(target=status, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        esp.set_flash(False)
        print("\nSimulator stopped.")


if __name__ == "__main__":
    main()

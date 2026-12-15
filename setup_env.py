"""
setup_env.py - checks the SmartEye environment and installs whatever is missing.
Works on Windows and Linux. Uses only the Python standard library, so it runs
before anything else is installed.

You normally don't run this file directly. Double-click / run instead:
    Windows:  setup_windows.bat
    Linux:    ./setup_linux.sh

Direct use:
    python setup_env.py            check + install what is missing (asks before big steps)
    python setup_env.py --check    only check, change nothing
    python setup_env.py --yes      don't ask, answer "yes" to everything
    python setup_env.py --cpu      install the CPU version of PyTorch even if there is a GPU

What it does:
    1. Python version             5. AI models (yolo26n + yolo26l)
    2. virtual environment        6. decision-engine self-tests
    3. PyTorch (GPU or CPU)       7. extras: camera reachable? Telegram? Arduino? USB port?
    4. other libraries
"""

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
LAPTOP = os.path.join(ROOT, "laptop")
VENV = os.path.join(LAPTOP, ".venv")
WINDOWS = os.name == "nt"
VENV_PY = os.path.join(VENV, "Scripts", "python.exe") if WINDOWS else os.path.join(VENV, "bin", "python")
MODELS = ["yolo26n.pt", "yolo26l.pt"]       # CPU model + GPU model used by smart_eye.py

# PyTorch builds for NVIDIA cards, newest first, with the lowest driver version each needs.
TORCH_CUDA = [("cu130", 580), ("cu128", 570), ("cu126", 560)]
TORCH_URL = "https://download.pytorch.org/whl/"

results = []      # (status, name, detail)  status: OK / WARN / FAIL / INFO


# ---------------------------------------------------------------------------- helpers
def say(text=""):
    print(text, flush=True)


def step(title):
    say("\n" + "-" * 70 + f"\n {title}\n" + "-" * 70)


def record(status, name, detail=""):
    results.append((status, name, detail))
    say(f"  [{status:4}] {name}" + (f" - {detail}" if detail else ""))


def ask(question, args):
    if args.yes:
        return True
    if args.check:
        return False
    try:
        return (input(f"  {question} [Y/n] ").strip().lower() or "y").startswith("y")
    except EOFError:
        return False


def run(cmd, cwd=None, capture=False, timeout=None):
    """Runs a command, shows its output live (unless capture). Returns (ok, output)."""
    try:
        if capture:
            p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
            return p.returncode == 0, (p.stdout or "") + (p.stderr or "")
        p = subprocess.run(cmd, cwd=cwd, timeout=timeout)
        return p.returncode == 0, ""
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def venv_python_code(code, timeout=120):
    """Runs a small Python snippet inside the virtual environment."""
    return run([VENV_PY, "-c", code], cwd=LAPTOP, capture=True, timeout=timeout)


# ---------------------------------------------------------------------------- 1. Python
def check_python():
    step("1/7  Python")
    v = sys.version_info
    text = f"Python {v.major}.{v.minor}.{v.micro} ({platform.system()} {platform.machine()})"
    if v < (3, 9):
        record("FAIL", "Python version", text + " - need 3.9 or newer")
        if WINDOWS:
            say("  Install it with:  winget install -e --id Python.Python.3.12")
        else:
            say("  Install it with:  sudo apt install python3 python3-venv python3-pip")
        return False
    record("OK", "Python version", text)
    if platform.machine().lower() in ("arm64", "aarch64") and WINDOWS:
        record("WARN", "Windows on ARM", "PyTorch support is limited; CPU mode only")
    return True


# ---------------------------------------------------------------------------- 2. venv
def venv_works():
    ok, out = run([VENV_PY, "-c", "import sys; print(sys.prefix)"], capture=True, timeout=30)
    return ok


def check_venv(args):
    step("2/7  Virtual environment (laptop/.venv)")
    if os.path.exists(VENV_PY) and venv_works():
        record("OK", "virtual environment", os.path.relpath(VENV, ROOT))
        return True
    if os.path.isdir(VENV):
        say("  laptop/.venv exists but doesn't work here (copied from another computer or OS?)")
        if not ask("Delete it and make a new one?", args):
            record("FAIL", "virtual environment", "broken - delete laptop/.venv and run again")
            return False
        shutil.rmtree(VENV, ignore_errors=True)
    elif not ask("Create the virtual environment now?", args):
        record("FAIL", "virtual environment", "missing")
        return False

    say("  Creating laptop/.venv ...")
    ok, out = run([sys.executable, "-m", "venv", VENV], capture=True, timeout=300)
    if not ok or not os.path.exists(VENV_PY):
        if not WINDOWS and ("ensurepip" in out or "venv" in out):
            pkg = f"python3.{sys.version_info.minor}-venv"
            say(f"  Ubuntu/Debian needs the package {pkg} (or python3-venv) for this.")
            if shutil.which("apt") and ask(f"Run 'sudo apt install -y {pkg} python3-pip' now?", args):
                run(["sudo", "apt", "install", "-y", pkg, "python3-pip"])
                shutil.rmtree(VENV, ignore_errors=True)
                ok, out = run([sys.executable, "-m", "venv", VENV], capture=True, timeout=300)
        if not ok or not os.path.exists(VENV_PY):
            record("FAIL", "virtual environment", out.strip().splitlines()[-1] if out.strip() else "could not create")
            return False
    run([VENV_PY, "-m", "pip", "install", "--upgrade", "pip", "-q"], timeout=600)
    record("OK", "virtual environment", "created")
    return True


# ---------------------------------------------------------------------------- 3. PyTorch
def nvidia_driver():
    """Returns (gpu_name, driver_major) or (None, 0) when there is no NVIDIA card."""
    exe = shutil.which("nvidia-smi")
    if not exe and WINDOWS:
        candidate = r"C:\Windows\System32\nvidia-smi.exe"
        exe = candidate if os.path.exists(candidate) else None
    if not exe:
        return None, 0
    ok, out = run([exe, "--query-gpu=name,driver_version", "--format=csv,noheader"],
                  capture=True, timeout=20)
    if not ok or not out.strip():
        return None, 0
    name, _, driver = out.strip().splitlines()[0].rpartition(",")
    m = re.match(r"\s*(\d+)", driver)
    return name.strip(), int(m.group(1)) if m else 0


def torch_status():
    ok, out = venv_python_code(
        "import torch; print(torch.__version__, torch.cuda.is_available(),"
        " torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-')", timeout=180)
    if not ok:
        return None, False, ""
    version, cuda, *name = out.strip().splitlines()[-1].split(" ", 2)
    return version, cuda == "True", (name[0] if name else "")


def check_torch(args):
    step("3/7  PyTorch (the AI engine)")
    gpu, driver = (None, 0) if args.cpu else nvidia_driver()
    if gpu:
        say(f"  NVIDIA graphics card found: {gpu} (driver {driver})")
    else:
        say("  No NVIDIA graphics card found (or --cpu): SmartEye will use the CPU and the small model.")

    version, cuda, name = torch_status()
    if version and (cuda or not gpu):
        record("OK", "PyTorch", f"{version} on {'GPU ' + name if cuda else 'CPU'}")
        return True
    if version and gpu:
        say(f"  PyTorch {version} is installed but can't use the graphics card.")
        if not ask("Re-install the GPU version of PyTorch (~3 GB download)?", args):
            record("WARN", "PyTorch", f"{version} on CPU although a GPU exists (slower)")
            return True
    elif not ask("Install PyTorch now? (GPU: ~3 GB, CPU: ~200 MB download)", args):
        record("FAIL", "PyTorch", "not installed")
        return False

    choices = [tag for tag, need in TORCH_CUDA if driver >= need] if gpu else []
    if gpu and not choices:
        say(f"  Your NVIDIA driver ({driver}) is old. Update it for GPU speed; installing CPU version.")
    for tag in choices + ["cpu"]:
        say(f"  Installing PyTorch ({tag}) ...")
        ok, _ = run([VENV_PY, "-m", "pip", "install", "--upgrade", "torch", "torchvision",
                     "--index-url", TORCH_URL + tag], timeout=3600)
        if ok:
            version, cuda, name = torch_status()
            if version and (cuda or tag == "cpu"):
                record("OK" if (cuda or not gpu) else "WARN", "PyTorch",
                       f"{version} on {'GPU ' + name if cuda else 'CPU'}")
                return True
        say(f"  ({tag} did not work, trying the next option)")
    record("FAIL", "PyTorch", "installation failed - check the internet connection and run again")
    return False


# ---------------------------------------------------------------------------- 4. libraries
LIB_CHECK = ("import cv2, ultralytics, requests, matplotlib, numpy;"
             "print(cv2.__version__, ultralytics.__version__)")


def check_libraries(args):
    step("4/7  Other libraries (ultralytics, OpenCV, requests, matplotlib)")
    ok, out = venv_python_code(LIB_CHECK, timeout=180)
    if not ok:
        if not ask("Install the missing libraries now (pip install -r requirements.txt)?", args):
            record("FAIL", "libraries", "missing")
            return False
        run([VENV_PY, "-m", "pip", "install", "-r", "requirements.txt"], cwd=LAPTOP, timeout=3600)
        ok, out = venv_python_code(LIB_CHECK, timeout=180)
    if ok:
        cv, ul = out.strip().splitlines()[-1].split()
        record("OK", "libraries", f"OpenCV {cv}, ultralytics {ul}")
        return True
    if "libGL" in out or "libgthread" in out:
        say("  OpenCV needs a system library:  sudo apt install -y libgl1 libglib2.0-0")
    record("FAIL", "libraries", out.strip().splitlines()[-1] if out.strip() else "import failed")
    return False


# ---------------------------------------------------------------------------- 5. models
def check_models(args):
    step("5/7  AI models")
    missing = [m for m in MODELS if not os.path.exists(os.path.join(LAPTOP, m))]
    if missing and ask(f"Download {', '.join(missing)} now (~60 MB)?", args):
        code = ("from ultralytics import YOLO\n"
                + "".join(f"YOLO('{m}')\n" for m in missing))   # plain names: runs in laptop/
        run([VENV_PY, "-c", code], cwd=LAPTOP, timeout=1800)
    all_ok = True
    for m in MODELS:
        path = os.path.join(LAPTOP, m)
        if os.path.exists(path):
            record("OK", m, f"{os.path.getsize(path) / 1e6:.0f} MB")
        else:
            record("FAIL" if m == "yolo26n.pt" else "WARN", m, "missing (downloaded on first run if online)")
            all_ok = all_ok and m != "yolo26n.pt"
    ok, out = venv_python_code("import config; print(config.CUSTOM_MODEL)", timeout=60)
    custom = out.strip().splitlines()[-1] if ok and out.strip() else ""
    if custom:
        exists = os.path.exists(os.path.join(LAPTOP, custom))
        record("OK" if exists else "WARN", "room model (CUSTOM_MODEL)",
               custom + ("" if exists else " - file missing, normal model will be used"))
    return all_ok


# ---------------------------------------------------------------------------- 6. tests
def check_tests():
    step("6/7  Self-tests")
    ok, out = run([VENV_PY, "test_decision_engine.py"], cwd=LAPTOP, capture=True, timeout=120)
    last = out.strip().splitlines()[-1] if out.strip() else ""
    record("OK" if ok else "FAIL", "decision-engine tests", last)
    ok2, out2 = run([VENV_PY, "test_training_tools.py"], cwd=LAPTOP, capture=True, timeout=300)
    last2 = out2.strip().splitlines()[-1] if out2.strip() else ""
    record("OK" if ok2 else "FAIL", "training-tool tests", last2)
    ok3, out3 = venv_python_code(
        "import numpy, torch, config\n"
        "from ultralytics import YOLO\n"
        "device = 0 if torch.cuda.is_available() else 'cpu'\n"
        "YOLO(config.CPU_MODEL).predict(numpy.zeros((480, 640, 3), 'uint8'), device=device, verbose=False)\n"
        "print('ok')", timeout=300)
    record("OK" if ok3 else "FAIL", "YOLO runs", "model loads and predicts" if ok3 else out3.strip()[-200:])
    return ok and ok2 and ok3


# ---------------------------------------------------------------------------- 7. extras
def check_extras():
    step("7/7  Extras (not required to start)")
    ok, out = venv_python_code("import config; print(repr(config.CAMERA_SOURCE));"
                               "print(bool(config.TELEGRAM_TOKEN and config.TELEGRAM_CHAT_ID))")
    if ok:
        lines = out.strip().splitlines()
        source, telegram = lines[-2], lines[-1] == "True"
        src = source.strip("'\"")
        if src.startswith("http"):
            try:
                urllib.request.urlopen(src, timeout=4).read(100)
                record("OK", "camera", f"{src} answers")
            except Exception as exc:
                record("INFO", "camera", f"{src} not reachable now ({type(exc).__name__}). "
                       "Normal if the ESP32-CAM is off or on another WiFi. Webcam: start with option 2.")
        else:
            record("OK", "camera", f"laptop webcam {src}")
        record("OK" if telegram else "INFO", "Telegram alerts",
               "configured" if telegram else "not set up (optional, see the usage guide)")

    cli = shutil.which("arduino-cli") or (os.path.exists(os.path.expanduser("~/.local/bin/arduino-cli"))
                                          and "~/.local/bin/arduino-cli")
    ide = shutil.which("arduino-ide") or (WINDOWS and os.path.exists(
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Arduino IDE\Arduino IDE.exe")))
    record("OK" if (cli or ide) else "INFO", "Arduino tools",
           "found" if (cli or ide) else "not found - only needed to (re)flash the ESP32-CAM")

    if not WINDOWS and platform.system() == "Linux":
        try:
            groups = subprocess.run(["id", "-nG"], capture_output=True, text=True).stdout.split()
            record("OK" if "dialout" in groups else "INFO", "USB serial permission",
                   "user is in 'dialout'" if "dialout" in groups else
                   "for flashing: sudo usermod -aG dialout $USER, then log out/in")
        except OSError:
            pass


# ---------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Check and install the SmartEye environment")
    ap.add_argument("--check", action="store_true", help="only check, install nothing")
    ap.add_argument("--yes", "-y", action="store_true", help="answer yes to every question")
    ap.add_argument("--cpu", action="store_true", help="force the CPU version of PyTorch")
    args = ap.parse_args()

    say("=" * 70 + "\n SmartEye environment check" + (" (check only)" if args.check else "")
        + "\n" + "=" * 70)
    say(f" Project folder: {ROOT}")
    if check_python() and check_venv(args):
        if check_torch(args) and check_libraries(args):
            check_models(args)
            check_tests()
        check_extras()

    fails = [r for r in results if r[0] == "FAIL"]
    warns = [r for r in results if r[0] == "WARN"]
    say("\n" + "=" * 70)
    say(f" SUMMARY: {sum(r[0] == 'OK' for r in results)} OK, {len(warns)} warnings, {len(fails)} problems")
    for status, name, detail in fails + warns:
        say(f"   [{status}] {name}: {detail}")
    if not fails:
        say("\n SmartEye is ready. Start it with  start_windows.bat  or  ./start_linux.sh")
    else:
        say("\n Fix the problems above and run the setup again (it continues where it stopped).")
    say("=" * 70)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

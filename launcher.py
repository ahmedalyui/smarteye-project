"""
launcher.py - the SmartEye menu. Started by start_windows.bat / start_linux.sh.
Every option runs one of the programs in the laptop/ folder with the right Python.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LAPTOP = os.path.join(ROOT, "laptop")
PY = sys.executable          # the start script already chose laptop/.venv's Python

MENU = [
    ("Start SmartEye (camera from config.py)", ["smart_eye.py"]),
    ("Start SmartEye with the laptop webcam", ["smart_eye.py", "0"]),
    ("Teach SmartEye a new room (training wizard)", ["train_new_environment.py"]),
    ("Show trained rooms / which model is used", ["train_new_environment.py", "status"]),
    ("Go back to the normal YOLO model", ["train_new_environment.py", "reset"]),
    ("Phone as a fake ESP32-CAM (asks for the IP Webcam address)", None),
    ("Charts of the last session (logs/session_summary.png)", ["plot_session.py"]),
    ("Telegram: find my chat id", ["telegram_get_chat_id.py"]),
    ("Run the self-tests", None),
    ("Check / repair the installation", None),
]


def run(args, cwd=LAPTOP):
    try:
        subprocess.run([PY] + args, cwd=cwd)
    except KeyboardInterrupt:
        pass


def main():
    while True:
        print("\n" + "=" * 60 + "\n SmartEye - WiFi vision + decision support\n" + "=" * 60)
        for i, (text, _) in enumerate(MENU, 1):
            print(f" {i:2}) {text}")
        print("  0) Quit")
        try:
            choice = input("\nChoose a number: ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if choice in ("0", "q", ""):
            return
        if not choice.isdigit() or not 1 <= int(choice) <= len(MENU):
            print("Please type one of the numbers.")
            continue
        text, args = MENU[int(choice) - 1]
        print(f"\n--> {text}   (Ctrl+C to stop)\n")
        if args:
            run(args)
        elif "fake ESP32" in text:
            url = input("IP Webcam address shown on the phone (e.g. http://192.168.1.6:8080): ").strip()
            if url:
                print("Keep this window open. In a SECOND start window choose option 1 after setting")
                print('CAMERA_SOURCE = "http://127.0.0.1:8081/capture" in laptop/config.py.')
                run(["esp32cam_simulator.py", url])
        elif "self-tests" in text:
            run(["test_decision_engine.py"])
            run(["test_training_tools.py"])
        else:
            run([os.path.join(ROOT, "setup_env.py")], cwd=ROOT)


if __name__ == "__main__":
    main()

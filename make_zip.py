"""
make_zip.py - packs the project into SmartEye.zip for teammates / Dr. Fatma.

    python make_zip.py

Left out on purpose:
  * laptop/.venv            (works only on the computer that made it; setup recreates it)
  * logs, snapshots, trained rooms (personal pictures)
  * big unused models       (only yolo26n.pt + yolo26l.pt are needed)
  * caches, temporary files, the zip itself
The Telegram token and chat id in config.py are blanked inside the zip
(your own config.py is not changed).
"""
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "SmartEye.zip")
TOP = "SmartEye"                                  # folder name inside the zip

SKIP_DIRS = {".venv", "__pycache__", "logs", "environments", "runs", ".git", ".idea", ".vscode"}
SKIP_DIR_PREFIXES = ("logs_",)
SKIP_FILES = {"laptop/yolo26s.pt", "laptop/yolo26m.pt", "laptop/yolo26x.pt", "SmartEye.zip"}   # paths from the top
SKIP_EXT = (".pyc", ".tmp", ".cache")
EXECUTABLE = {"setup_linux.sh", "start_linux.sh"}


def clean_config(text):
    """Blank the Telegram secrets (keeps the environment-variable lookup)."""
    return re.sub(r'(os\.environ\.get\("SMARTEYE_TELEGRAM_(?:TOKEN|CHAT_ID)",\s*)"[^"]*"', r'\1""', text)


def main():
    count = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for folder, dirs, files in os.walk(ROOT):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(SKIP_DIR_PREFIXES)
                             and not d.startswith("_"))
            for f in sorted(files):
                path = os.path.join(folder, f)
                rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
                if rel in SKIP_FILES or f.endswith(SKIP_EXT) or f.startswith("_"):
                    continue
                arc = f"{TOP}/{rel}"
                info = zipfile.ZipInfo.from_file(path, arc)
                info.compress_type = zipfile.ZIP_DEFLATED
                if f in EXECUTABLE:
                    info.external_attr = (0o100755 << 16)
                if rel == "laptop/config.py":
                    with open(path, encoding="utf-8") as fh:
                        data = clean_config(fh.read()).encode("utf-8")
                    z.writestr(info, data)
                else:
                    with open(path, "rb") as fh:
                        z.writestr(info, fh.read())
                count += 1
    print(f"wrote {OUT}  ({count} files, {os.path.getsize(OUT) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()

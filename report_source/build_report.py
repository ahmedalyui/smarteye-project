"""
build_report.py - assembles report.html (inlines the SVG figures) and prints it to PDF
with Google Chrome / Chromium in headless mode.

    python build_report.py            -> ../SmartEye_Report.pdf
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_HTML = os.path.join(HERE, "_built.html")
OUT_PDF = os.path.join(os.path.dirname(HERE), "SmartEye_Report.pdf")


def inline_svgs(html):
    def repl(match):
        path = os.path.join(HERE, "figures", match.group(1) + ".svg")
        svg = open(path, encoding="utf-8").read()
        svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
        svg = re.sub(r"<!DOCTYPE[^>]*>", "", svg)
        return svg
    return re.sub(r"<!--SVG:([\w-]+)-->", repl, html)


def find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Chrome/Chromium not found.")


def main():
    html = open(os.path.join(HERE, "report.html"), encoding="utf-8").read()
    open(OUT_HTML, "w", encoding="utf-8").write(inline_svgs(html))
    cmd = [find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--virtual-time-budget=15000",
           f"--print-to-pdf={OUT_PDF}", "file://" + OUT_HTML]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    os.remove(OUT_HTML)
    print("wrote", OUT_PDF)


if __name__ == "__main__":
    main()

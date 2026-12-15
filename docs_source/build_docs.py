"""
build_docs.py - turns the HTML documents in this folder into PDFs in ../docs/
using Google Chrome, Chromium or Microsoft Edge in headless mode (Windows + Linux).

    python build_docs.py                  -> all documents
    python build_docs.py usage_guide      -> one document
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIGURES = os.path.join(os.path.dirname(HERE), "report_source", "figures")
OUT = os.path.join(os.path.dirname(HERE), "docs")
DOCS = {
    "usage_guide": "SmartEye_Usage_Guide.pdf",
    "team_report": "SmartEye_Technical_Report_for_the_Team.pdf",
    "remaining_tests": "SmartEye_Remaining_Tests.pdf",
}


def inline_svgs(html):
    def repl(m):
        svg = open(os.path.join(FIGURES, m.group(1) + ".svg"), encoding="utf-8").read()
        return re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg)
    return re.sub(r"<!--SVG:([\w-]+)-->", repl, html)


def find_browser():
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge"]
    for n in names:
        if shutil.which(n):
            return shutil.which(n)
    for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]:
        if os.path.exists(p):
            return p
    sys.exit("Chrome, Chromium or Edge not found.")


def build(name):
    src = os.path.join(HERE, name + ".html")
    tmp = os.path.join(HERE, "_" + name + ".built.html")
    with open(src, encoding="utf-8") as f:
        html = inline_svgs(f.read())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(html)
    os.makedirs(OUT, exist_ok=True)
    pdf = os.path.join(OUT, DOCS[name])
    subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--no-sandbox",
                    "--no-pdf-header-footer", "--virtual-time-budget=15000",
                    f"--print-to-pdf={pdf}", pathlib.Path(tmp).as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    os.remove(tmp)
    print("wrote", pdf)


if __name__ == "__main__":
    for n in (sys.argv[1:] or DOCS):
        build(n)

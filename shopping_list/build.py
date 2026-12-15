"""
build.py - turns shopping_list.html into ../SmartEye_Shopping_List.pdf with headless Chrome.

    python3 build.py
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIGURES = os.path.join(os.path.dirname(HERE), "report_source", "figures")
OUT_HTML = os.path.join(HERE, "_built.html")
OUT_PDF = os.path.join(os.path.dirname(HERE), "SmartEye_Shopping_List.pdf")

# <!--SVG:name:mb--> = only the ESP32-CAM-MB board from the drawing, without its labels
VIEWBOXES = {"mb": "645 64 160 214"}
DROP_PATHS = {"mb": ("M642 96", "M700 160", "M695 228", "M745 266")}  # label leader lines
DROP_REGEX = {"mb": (r'<g fill="#94a3b8"><circle cx="652".*?</g>',)}   # dots at the line ends


def inline_svgs(html):
    def repl(match):
        name, part = match.group(1), match.group(2)
        svg = open(os.path.join(FIGURES, name + ".svg"), encoding="utf-8").read()
        svg = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg)
        if part:
            svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{VIEWBOXES[part]}"', svg, count=1)
            for start in DROP_PATHS.get(part, ()):
                svg = re.sub(r'<path d="' + re.escape(start) + r'[^"]*"\s*/>', "", svg)
            for pattern in DROP_REGEX.get(part, ()):
                svg = re.sub(pattern, "", svg, flags=re.S)
            # make the drawing area exactly the viewBox shape, so nothing outside it shows
            w, h = VIEWBOXES[part].split()[2:]
            svg = svg.replace("<svg ", f'<svg style="height:100%;width:auto;aspect-ratio:{w}/{h}" ', 1)
        return svg
    return re.sub(r"<!--SVG:([\w-]+)(?::(\w+))?-->", repl, html)


def find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Chrome/Chromium not found.")


def main():
    html = open(os.path.join(HERE, "shopping_list.html"), encoding="utf-8").read()
    open(OUT_HTML, "w", encoding="utf-8").write(inline_svgs(html))
    cmd = [find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--virtual-time-budget=15000",
           f"--print-to-pdf={OUT_PDF}", "file://" + OUT_HTML]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    os.remove(OUT_HTML)
    print("wrote", OUT_PDF)


if __name__ == "__main__":
    main()

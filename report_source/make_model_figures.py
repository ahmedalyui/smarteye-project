"""
make_model_figures.py - the "which YOLO26 size?" figures for chapter 5 of the report.

Run it with the laptop's Python (it needs ultralytics and the yolo26*.pt files):
    cd "$HOME/College/Dr. Fatma's Hardware Project/laptop"
    ./.venv/bin/python ../report_source/make_model_figures.py

Writes figures/model_tradeoff.svg (speed vs accuracy chart) and
figures/model_example.png (yolo26n vs yolo26l on the same ESP32-CAM-style picture).

The numbers in MEASURED were measured on 25 Nov 2026 on the Dell Precision 5560
(NVIDIA T1200 4 GB GPU, Intel i7-11850H CPU): 12 test pictures = 2 Ultralytics sample
photos x (normal, dim) light x (1x, 2x, 3x) distance, all passed through the
ESP32-CAM look of esp32cam_simulator.py. "people" = person detections >= 40% sure.
"""
import os
import sys

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
LAPTOP = os.path.join(os.path.dirname(HERE), "laptop")
OUT = os.path.join(HERE, "figures")

# model: (people found, mean confidence %, GPU ms, CPU ms, parameters M, GFLOPs)
MEASURED = {
    "yolo26n": (26, 74, 12, 21, 2.6, 6.2),
    "yolo26s": (29, 76, 14, 52, 10.0, 23.1),
    "yolo26m": (29, 73, 34, 131, 21.9, 75.6),
    "yolo26l": (31, 79, 45, 167, 26.3, 94.2),
    "yolo26x": (32, 79, 88, 334, 59.0, 210.1),
}
CHOSEN = "yolo26l"
CAMERA_MS = 1000 / 12            # the ESP32-CAM sends about 12 pictures per second

INK, MUTED, LINE, TINT = "#0f172a", "#64748b", "#e2e8f0", "#eef4fd"
BLUE, ORANGE, BAR = "#2a78d6", "#eb6834", "#b8cde6"
plt.rcParams.update({
    "font.family": "Noto Sans", "font.size": 8.5, "svg.fonttype": "none",
    "axes.edgecolor": LINE, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": INK, "axes.linewidth": 0.8,
})


def tradeoff_chart():
    names = list(MEASURED)[::-1]                      # yolo26n at the top
    y = np.arange(len(names))
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.25), sharey=True,
                               gridspec_kw={"width_ratios": [1, 1.9], "wspace": 0.06})
    row = names.index(CHOSEN)
    for ax in (a, b):
        ax.axhspan(row - 0.42, row + 0.42, color=TINT, zorder=0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(length=0)

    # left: accuracy (bars start at zero)
    people = [MEASURED[n][0] for n in names]
    a.barh(y, people, height=0.56, color=[BLUE if n == CHOSEN else BAR for n in names], zorder=2)
    for yi, v in zip(y, people):
        a.text(v + 0.6, yi, str(v), va="center", fontsize=8, color=INK)
    a.set_xlim(0, 37)
    a.set_xticks([0, 10, 20, 30])
    a.set_xlabel("people detected in the 12 test pictures")
    a.set_yticks(y)
    a.set_yticklabels(names)
    for lbl in a.get_yticklabels():
        if lbl.get_text() == CHOSEN:
            lbl.set_fontweight("bold")
    a.grid(axis="x", color=LINE, linewidth=0.6, zorder=1)
    a.set_axisbelow(True)

    # right: speed, GPU vs CPU (log scale), camera line
    b.set_xscale("log")
    b.set_xlim(8, 480)
    b.axvspan(8, CAMERA_MS, color="#f6f8fb", zorder=-1)
    b.axvline(CAMERA_MS, color=MUTED, linestyle=(0, (3, 2)), linewidth=1, zorder=1)
    b.text(CAMERA_MS * 0.93, len(names) - 0.45, "faster than the camera", ha="right",
           va="center", fontsize=7.5, color=MUTED)
    b.text(CAMERA_MS * 1.07, len(names) - 0.45, "slower (camera: 1 picture / 83 ms)", ha="left",
           va="center", fontsize=7.5, color=MUTED)
    for yi, n in zip(y, names):
        g, c = MEASURED[n][2], MEASURED[n][3]
        b.plot([g, c], [yi, yi], color="#cbd5e1", linewidth=1.6, zorder=2, solid_capstyle="round")
        b.scatter([c], [yi], s=46, facecolor="white", edgecolor=ORANGE, linewidth=1.6, zorder=3)
        b.scatter([g], [yi], s=46, facecolor=BLUE, edgecolor="white", linewidth=1.2, zorder=4)
        if n in (CHOSEN, "yolo26x"):
            b.text(g / 1.13, yi + 0.02, f"{g} ms", ha="right", va="center", fontsize=7.5, color=INK)
        if n == CHOSEN:
            b.text(c * 1.13, yi + 0.02, f"{c} ms", ha="left", va="center", fontsize=7.5, color=INK)
    b.set_xticks([10, 20, 50, 100, 200, 400])
    b.set_xticklabels(["10", "20", "50", "100", "200", "400 ms"])
    b.minorticks_off()
    b.set_xlabel("time per picture (log scale; less is better)")
    b.grid(axis="x", color=LINE, linewidth=0.6, zorder=0)
    b.scatter([], [], s=46, facecolor=BLUE, edgecolor="white", label="GPU (NVIDIA T1200)")
    b.scatter([], [], s=46, facecolor="white", edgecolor=ORANGE, linewidth=1.6, label="CPU (Intel i7-11850H)")
    b.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, frameon=False, fontsize=7.5,
             handletextpad=0.2, columnspacing=1.2, borderaxespad=0.1)
    b.set_ylim(-0.6, len(names) - 0.1)

    fig.savefig(os.path.join(OUT, "model_tradeoff.svg"), bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def example_figure(test="bus", look="dim", k=2):
    """Same ESP32-CAM-style picture through yolo26n and yolo26l, boxes as the app draws them."""
    os.chdir(LAPTOP)
    sys.path.insert(0, LAPTOP)
    import esp32cam_simulator as sim
    import ultralytics
    from ultralytics import YOLO

    raw = cv2.imread(os.path.join(os.path.dirname(ultralytics.__file__), "assets", f"{test}.jpg"))
    if k > 1:                                         # same scene, k times farther away
        bg = cv2.GaussianBlur(raw, (0, 0), 12)
        small = cv2.resize(raw, (raw.shape[1] // k, raw.shape[0] // k), interpolation=cv2.INTER_AREA)
        y0, x0 = (raw.shape[0] - small.shape[0]) // 2, (raw.shape[1] - small.shape[1]) // 2
        bg[y0:y0 + small.shape[0], x0:x0 + small.shape[1]] = small
        raw = bg
    np.random.seed(1)
    img, q = sim.esp_look(raw, sim.LOOKS[look], 66, 0)
    img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1], 1)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.72), gridspec_kw={"wspace": 0.03})
    for ax, name in zip(axes, ("yolo26n", CHOSEN)):
        r = YOLO(f"{name}.pt").predict(img, conf=0.40, verbose=False)[0]
        ax.imshow(rgb)
        ax.set_axis_off()
        people = 0
        for box, c, p in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
            label = r.names[int(c)]
            col = BLUE if label == "person" else MUTED
            people += label == "person"
            x1, y1, x2, y2 = box
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, edgecolor=col, linewidth=1.4))
            text = f" {p:.0%} " if label == "person" else f" {label} {p:.0%} "
            ax.text(x1, y1 - 1, text, fontsize=6.5, color="white", va="bottom",
                    bbox=dict(boxstyle="square,pad=0.1", facecolor=col, edgecolor="none"))
        tag = "old: tiny model" if name == "yolo26n" else "new: large model"
        ax.set_title(f"{name} ({tag}): {people} people found", fontsize=8, color=INK,
                     loc="left", pad=3, fontweight="bold")
    fig.savefig(os.path.join(OUT, "model_example.png"), dpi=220, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


if __name__ == "__main__":
    tradeoff_chart()
    example_figure(*sys.argv[1:2] or ["bus"])
    print("wrote figures/model_tradeoff.svg and figures/model_example.png")

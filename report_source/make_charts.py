"""Generates the simulated WiFi-CSI charts used in the report (illustrative data)."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
plt.rcParams.update({
    "font.family": "Noto Sans", "font.size": 9, "svg.fonttype": "none",
    "axes.edgecolor": "#cbd5e1", "axes.labelcolor": "#475569",
    "xtick.color": "#475569", "ytick.color": "#475569",
})
INK, MUTED, GRID, BLUE = "#1e293b", "#64748b", "#e2e8f0", "#2a78d6"
RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

rng = np.random.default_rng(7)
fs, T, K = 10, 30, 52                 # 10 samples/s, 30 s, 52 subcarriers
t = np.arange(0, T, 1 / fs)
k = np.arange(K)
base = 20 + 6 * np.sin(k / 7.0) + 3 * np.cos(k / 3.1)
amp = np.zeros((K, t.size))
phases = rng.uniform(0, 2 * np.pi, K)
for i, ti in enumerate(t):
    if ti < 10:                                   # empty room: stable channel
        amp[:, i] = base + rng.normal(0, 0.35, K)
    elif ti < 20:                                 # person walking: multipath keeps changing
        wobble = 0.22 * np.sin(2 * np.pi * 0.9 * ti + phases) + 0.12 * np.sin(2 * np.pi * 2.3 * ti + 2 * phases)
        amp[:, i] = base * (1 + wobble) + rng.normal(0, 1.2, K)
    else:                                         # person sitting still: new but stable pattern
        still = base * 0.9 + 2.5 * np.exp(-((k - 30) / 6.0) ** 2)
        amp[:, i] = still * (1 + 0.012 * np.sin(2 * np.pi * 0.25 * ti)) + rng.normal(0, 0.4, K)

# --- Figure 1: CSI amplitude heat map ---------------------------------------
fig, ax = plt.subplots(figsize=(7.0, 2.2))
cmap = LinearSegmentedColormap.from_list("blue", RAMP)
im = ax.imshow(amp, aspect="auto", origin="lower", cmap=cmap, extent=[0, T, 0, K])
for x in (10, 20):
    ax.axvline(x, color="white", linewidth=1.5)
for x0, label in ((0, "Empty room"), (10, "Person walking"), (20, "Person sitting still")):
    ax.text(x0 + 5, K + 2.5, label, ha="center", va="bottom", color=INK, fontsize=9, fontweight="bold")
ax.set_ylim(0, K)
ax.set_xlabel("Time (seconds)")
ax.set_ylabel("Subcarrier")
cb = fig.colorbar(im, ax=ax, pad=0.015, fraction=0.035)
cb.set_label("Amplitude", color=MUTED)
cb.outline.set_visible(False)
cb.ax.tick_params(colors=MUTED, labelsize=8)
for s in ax.spines.values():
    s.set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "csi_heatmap.svg"), transparent=True)
plt.close(fig)

# --- Figure 2: motion score vs threshold ------------------------------------
sel = [4, 8, 13, 18, 23, 28, 36, 41, 46, 51]          # a fixed subset of subcarriers
turb = amp[sel].std(axis=0) / amp[sel].mean(axis=0)  # "turbulence" per packet
win = fs                                             # 1-second moving window
score = np.array([turb[max(0, i - win):i + 1].std() for i in range(t.size)])
walk = (t >= 10) & (t < 20)
score = np.clip(score / np.percentile(score[walk], 90), 0, 1)
thr = 0.30
fig, ax = plt.subplots(figsize=(7.0, 1.65))
ax.fill_between(t, 0, 1.2, where=score > thr, color=BLUE, alpha=0.10, linewidth=0, step="mid")
ax.plot(t, score, color=BLUE, linewidth=1.8)
ax.axhline(thr, color=INK, linewidth=1)
ax.text(0.3, thr + 0.04, "threshold", color=INK, fontsize=8)
ax.text(15, 1.08, "MOTION detected", ha="center", color=BLUE, fontsize=9, fontweight="bold")
ax.text(26, 0.55, "still person = IDLE\n(a motion sensor can't see them)", ha="center", color=MUTED, fontsize=8)
ax.set_xlim(0, T)
ax.set_ylim(0, 1.2)
ax.set_xlabel("Time (seconds)")
ax.set_ylabel("Motion score")
ax.grid(axis="y", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "csi_motion_score.svg"), transparent=True)
plt.close(fig)

# make the SVG text use the report's font
for name in ("csi_heatmap.svg", "csi_motion_score.svg"):
    p = os.path.join(OUT, name)
    s = open(p).read().replace("font-family:'Noto Sans'", "font-family:Inter,'Noto Sans',sans-serif")
    s = s.replace("font-family: 'Noto Sans'", "font-family: Inter, 'Noto Sans', sans-serif")
    open(p, "w").write(s)
print("charts written to", OUT)

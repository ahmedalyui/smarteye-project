"""
plot_session.py - turns the SmartEye logs into a summary chart (DSS reporting).

Run after a session:   python plot_session.py
Output:                logs/session_summary.png  (put it in your slides!)
"""
import csv
import os
from collections import Counter
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import config

os.chdir(os.path.dirname(os.path.abspath(__file__)))   # logs/ is next to this file

status_csv = os.path.join(config.LOG_FOLDER, "occupancy.csv")
events_csv = os.path.join(config.LOG_FOLDER, "events.csv")
if not os.path.exists(status_csv):
    raise SystemExit("No logs yet - run smart_eye.py first.")

with open(status_csv, newline="") as f:
    rows = list(csv.DictReader(f))
with open(events_csv, newline="") as f:
    events = list(csv.DictReader(f)) if os.path.exists(events_csv) else []
if not rows:
    raise SystemExit("The occupancy log is empty - let smart_eye.py run a little longer.")

times = [datetime.strptime(r["time"], "%Y-%m-%d %H:%M:%S") for r in rows]
people = [int(r["people"]) for r in rows]
risk = [int(r["risk"]) for r in rows]
alerts = Counter(e["title"] for e in events)

blue, red, ink, grid = "#2a78d6", "#d03b3b", "#52514e", "#e4e3df"
fig, axes = plt.subplots(3, 1, figsize=(10, 9), gridspec_kw={"height_ratios": [2, 2, 1.4]})
fig.suptitle("SmartEye session summary", fontsize=16, fontweight="bold", x=0.02, ha="left")

axes[0].step(times, people, where="post", color=blue, linewidth=2)
axes[0].set_title("People in the room", loc="left", color=ink)
axes[0].axhline(config.ROOM_CAPACITY, color=ink, linewidth=1)
axes[0].text(times[0], config.ROOM_CAPACITY + 0.1, f" capacity ({config.ROOM_CAPACITY})", color=ink)

axes[1].plot(times, risk, color=red, linewidth=2)
axes[1].set_title("Risk score (0-100, weighted sum model)", loc="left", color=ink)
axes[1].set_ylim(0, 105)

names = list(alerts.keys()) or ["no alerts"]
counts = [alerts[n] for n in names] if alerts else [0]
axes[2].barh(names, counts, color=blue, height=0.5)
axes[2].set_title("Notifications sent, by rule", loc="left", color=ink)
for i, c in enumerate(counts):
    axes[2].text(c, i, f" {c}", va="center", color=ink)

for ax in axes:
    ax.grid(axis="y" if ax is not axes[2] else "x", color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(grid)
    ax.tick_params(colors=ink)

fig.tight_layout()
out = os.path.join(config.LOG_FOLDER, "session_summary.png")
fig.savefig(out, dpi=150)
print("Saved", out)

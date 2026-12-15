"""
train_new_environment.py - teach SmartEye a NEW room (or a new object).

Why?  YOLO was trained on millions of internet photos, not on YOUR room. A new room
      can have a dark corner, a strange camera angle, posters of people, or chairs
      that look like backpacks. A few minutes of extra training on ~100-200 pictures
      of the new room makes the detector more reliable there ("fine-tuning").

How?  1. COLLECT  pictures of the new room with the SmartEye camera
      2. LABEL    them automatically: the big, slow model (yolo26l) draws the boxes,
                  so you don't have to ("teacher -> student", or pseudo-labelling)
      3. REVIEW   the boxes and delete bad pictures (optional, but recommended)
      4. TRAIN    a small fast model (the "student") on those pictures
      5. USE      the new model in smart_eye.py (one line in config.py, set for you)

Easiest: run it without anything after the name and answer the questions:
      python train_new_environment.py

Or one step at a time:
      python train_new_environment.py collect  --name lab_b       (press SPACE / q)
      python train_new_environment.py label    --name lab_b
      python train_new_environment.py review   --name lab_b
      python train_new_environment.py train    --name lab_b
      python train_new_environment.py use      --name lab_b
      python train_new_environment.py reset                       (back to normal YOLO)
      python train_new_environment.py status                      (list your rooms)

New kind of object (e.g. "fire extinguisher", not one of YOLO's 80 classes)?
      Label it yourself in a free tool such as Roboflow or CVAT, export the dataset in
      "YOLO" format, then:   python train_new_environment.py import FOLDER --name lab_b
      and add the new name to BELONGINGS in config.py.

Everything for one room lives in  laptop/environments/<name>/ :
      images/   labels/   classes.txt   dataset.yaml   training_run/   model.pt
"""

import argparse
import os
import random
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)   # all paths below are RELATIVE to laptop/ (the YOLO library breaks on
#                  the apostrophe in "Dr. Fatma's", so we never give it full paths)

import cv2       # noqa: E402
import numpy as np  # noqa: E402

import config   # noqa: E402

ENV_ROOT = "environments"
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp")


# =============================================================================
# Small helpers
# =============================================================================
def env_dir(name):
    return os.path.join(ENV_ROOT, safe_name(name))


def safe_name(name):
    """'Lab B (2nd floor)' -> 'lab_b_2nd_floor' : safe for folders on Windows and Linux."""
    clean = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return clean or "my_room"


def default_env():
    return getattr(config, "ENVIRONMENT_NAME", "my_room")


def images_of(name):
    folder = os.path.join(env_dir(name), "images")
    if not os.path.isdir(folder):
        return []
    return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                  if f.lower().endswith(IMAGE_EXT))


def label_path(image_path):
    folder, file = os.path.split(image_path)
    return os.path.join(os.path.dirname(folder), "labels", os.path.splitext(file)[0] + ".txt")


def read_classes(name):
    path = os.path.join(env_dir(name), "classes.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]
    # default: the objects the decision rules care about
    classes = ["person"]
    for item in config.BELONGINGS:
        if item not in classes:
            classes.append(item)
    return classes


def write_classes(name, classes):
    os.makedirs(env_dir(name), exist_ok=True)
    with open(os.path.join(env_dir(name), "classes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(classes) + "\n")


def read_labels(image_path):
    """Returns [(class_id, cx, cy, w, h), ...] (YOLO format, numbers 0..1)."""
    path = label_path(image_path)
    if not os.path.exists(path):
        return None
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) == 5:
                rows.append((int(parts[0]), *map(float, parts[1:])))
    return rows


def write_labels(image_path, rows):
    path = label_path(image_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for c, cx, cy, w, h in rows:
            f.write(f"{c} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")


def ask(question, default="y"):
    hint = "[Y/n]" if default == "y" else "[y/N]"
    try:
        answer = input(f"{question} {hint} ").strip().lower()
    except EOFError:
        answer = ""
    return (answer or default).startswith("y")


def gpu_available():
    try:
        import torch
        return torch.cuda.is_available()
    except Exception:
        return False


def draw_labels(image, rows, classes):
    h, w = image.shape[:2]
    for c, cx, cy, bw, bh in rows:
        x1, y1 = int((cx - bw / 2) * w), int((cy - bh / 2) * h)
        x2, y2 = int((cx + bw / 2) * w), int((cy + bh / 2) * h)
        color = (248, 189, 56) if classes[c] == "person" else (11, 158, 245)
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        cv2.putText(image, classes[c], (x1 + 3, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, color, 2, cv2.LINE_AA)
    return image


def banner(image, lines):
    for i, text in enumerate(lines):
        y = 24 + 24 * i
        cv2.putText(image, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(image, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1,
                    cv2.LINE_AA)


# =============================================================================
# 1) COLLECT: save a picture every few seconds while you move things around
# =============================================================================
def cmd_collect(name, source=None, every=2.0, count=150):
    from smart_eye import FrameGrabber        # same camera code as the main app
    source = config.CAMERA_SOURCE if source is None else source
    if isinstance(source, str) and source.isdigit():
        source = int(source)
    folder = os.path.join(env_dir(name), "images")
    os.makedirs(folder, exist_ok=True)
    write_classes(name, read_classes(name))
    have = len(images_of(name))

    print(f"\nCOLLECT pictures for '{safe_name(name)}' from {source}")
    print("Tips for good pictures:")
    print("  - put the camera EXACTLY where it will stand on the day")
    print("  - walk around, sit, stand, leave bags in different places, take them away")
    print("  - include some pictures of the EMPTY room, and with the lights on and off")
    print(f"A picture is saved every {every:g} s. Keys: SPACE = save now, p = pause, q = stop.\n")

    grabber = FrameGrabber(source)
    grabber.start()
    window = "SmartEye - collect pictures (q = stop)"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    saved, paused, last_save = 0, False, 0.0
    try:
        while saved < count:
            frame, age, error = grabber.latest()
            key = cv2.waitKey(30) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("p"):
                paused = not paused
            if frame is None or age > 5:
                blank = np.zeros((480, 640, 3), np.uint8)
                banner(blank, ["Waiting for camera...", str(error)[:60]])
                cv2.imshow(window, blank)
                continue
            now = time.time()
            if key == ord(" ") or (not paused and now - last_save >= every):
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                cv2.imwrite(os.path.join(folder, f"{stamp}.jpg"), frame)
                saved += 1
                last_save = now
            view = frame.copy()
            banner(view, [f"saved {saved}/{count}  (total in room: {have + saved})",
                          "PAUSED - press p" if paused else "SPACE save  p pause  q stop"])
            cv2.imshow(window, view)
            if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        grabber.stop()
        cv2.destroyAllWindows()
    print(f"Saved {saved} new pictures -> {folder}  (total {have + saved})")
    return saved


# =============================================================================
# 2) LABEL: the big model draws the boxes for us
# =============================================================================
def cmd_label(name, teacher=None, conf=0.35, overwrite=False):
    from ultralytics import YOLO
    images = images_of(name)
    if not images:
        sys.exit(f"No pictures yet. Run first:  python train_new_environment.py collect --name {name}")
    if teacher is None:
        teacher = config.MODEL if gpu_available() else "yolo26s.pt"
    classes = read_classes(name)
    write_classes(name, classes)
    todo = [p for p in images if overwrite or read_labels(p) is None]
    print(f"\nLABEL {len(todo)} pictures with the teacher model {teacher} "
          f"(skipping {len(images) - len(todo)} already labelled)")
    print("Classes:", ", ".join(classes))
    if not todo:
        return 0
    model = YOLO(teacher)
    device = 0 if gpu_available() else "cpu"
    counts = {c: 0 for c in classes}
    for i, path in enumerate(todo, 1):
        result = model.predict(path, conf=conf, imgsz=config.IMAGE_SIZE, device=device,
                               verbose=False)[0]
        rows = []
        for (cx, cy, w, h), c in zip(result.boxes.xywhn.tolist(), result.boxes.cls.tolist()):
            label = result.names[int(c)]
            if label in classes:                       # keep only the objects we care about
                rows.append((classes.index(label), cx, cy, w, h))
                counts[label] += 1
        write_labels(path, rows)                       # an empty file = "nothing here" (also useful!)
        if i % 10 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)} done")
    print("Boxes found:", ", ".join(f"{n} {c}" for c, n in counts.items() if n) or "none")
    return len(todo)


# =============================================================================
# 3) REVIEW: look at every picture, delete the bad ones
# =============================================================================
def cmd_review(name):
    images = images_of(name)
    if not images:
        sys.exit("No pictures to review.")
    classes = read_classes(name)
    print("\nREVIEW keys:  SPACE/n = next (keep)   b = back   d = DELETE picture")
    print("              x = remove all boxes (mark as 'nothing here')   q = finish")
    window = "SmartEye - review labels"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    i, deleted = 0, 0
    while 0 <= i < len(images):
        path = images[i]
        image = cv2.imread(path)
        if image is None:
            i += 1
            continue
        rows = read_labels(path) or []
        draw_labels(image, rows, classes)
        banner(image, [f"{i + 1}/{len(images)}  {os.path.basename(path)}  boxes: {len(rows)}",
                       "SPACE next  b back  d delete  x no-boxes  q done"])
        cv2.imshow(window, image)
        key = cv2.waitKey(0) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord("b"):
            i = max(0, i - 1)
        elif key == ord("d"):
            os.remove(path)
            if os.path.exists(label_path(path)):
                os.remove(label_path(path))
            images.pop(i)
            deleted += 1
        elif key == ord("x"):
            write_labels(path, [])
        else:
            i += 1
        if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
            break
    cv2.destroyAllWindows()
    print(f"Review finished: {deleted} pictures deleted, {len(images)} left.")


# =============================================================================
# 4) IMPORT: pictures you labelled yourself (e.g. a NEW kind of object)
# =============================================================================
def cmd_import(name, folder):
    """Copies a YOLO-format dataset (data.yaml + images/ + labels/) into the room."""
    from ultralytics.utils import YAML
    if not os.path.isdir(folder):
        sys.exit(f"Folder not found: {folder}")
    their_names = None
    for f in ("data.yaml", "dataset.yaml"):
        p = os.path.join(folder, f)
        if os.path.exists(p):
            names = (YAML.load(p) or {}).get("names")
            their_names = list(names.values()) if isinstance(names, dict) else list(names)
    if not their_names:
        sys.exit("No data.yaml with 'names:' found. Export the dataset in YOLO format.")
    classes = read_classes(name)
    for n in their_names:
        if n not in classes:
            classes.append(n)                      # a brand-new object class
    write_classes(name, classes)
    remap = {i: classes.index(n) for i, n in enumerate(their_names)}

    out_images = os.path.join(env_dir(name), "images")
    os.makedirs(out_images, exist_ok=True)
    copied = 0
    for root, _, files in os.walk(folder):
        for f in files:
            if not f.lower().endswith(IMAGE_EXT) or os.sep + "labels" in root:
                continue
            src = os.path.join(root, f)
            src_label = os.path.join(root.replace("images", "labels"), os.path.splitext(f)[0] + ".txt")
            dst = os.path.join(out_images, f"import_{copied:05d}{os.path.splitext(f)[1].lower()}")
            shutil.copy(src, dst)
            rows = []
            if os.path.exists(src_label):
                with open(src_label, encoding="utf-8") as fh:
                    for line in fh:
                        parts = line.split()
                        if len(parts) == 5:
                            rows.append((remap[int(parts[0])], *map(float, parts[1:])))
            write_labels(dst, rows)
            copied += 1
    print(f"Imported {copied} labelled pictures. Classes now: {', '.join(classes)}")
    new = [n for n in their_names if n not in config.BELONGINGS and n != "person"]
    if new:
        print(f"Remember: add {new} to BELONGINGS in config.py if the rules should use them.")


# =============================================================================
# 5) TRAIN: fine-tune a small model on the room's pictures
# =============================================================================
def write_dataset(name, val_share=0.2, seed=0):
    images = [p for p in images_of(name) if read_labels(p) is not None]
    if len(images) < 10:
        sys.exit(f"Only {len(images)} labelled pictures - collect and label at least 10 "
                 "(100+ is much better).")
    random.Random(seed).shuffle(images)
    n_val = max(1, int(len(images) * val_share))
    folder = env_dir(name)
    for split, items in (("val", images[:n_val]), ("train", images[n_val:])):
        with open(os.path.join(folder, f"{split}.txt"), "w", encoding="utf-8") as f:
            # "./images/x.jpg" = relative to this list file (works on Windows and Linux)
            f.write("\n".join("./images/" + os.path.basename(p) for p in items) + "\n")
    classes = read_classes(name)
    with open(os.path.join(folder, "dataset.yaml"), "w", encoding="utf-8") as f:
        f.write(f"# made by train_new_environment.py for the room {safe_name(name)}\n")
        f.write(f"path: {folder.replace(os.sep, '/')}\ntrain: train.txt\nval: val.txt\n")
        f.write("names:\n" + "".join(f"  {i}: {c}\n" for i, c in enumerate(classes)))
    return os.path.join(folder, "dataset.yaml").replace(os.sep, "/"), len(images) - n_val, n_val


def cmd_train(name, base=None, epochs=40, imgsz=None, batch=None):
    from ultralytics import YOLO
    gpu = gpu_available()
    base = base or ("yolo26s.pt" if gpu else "yolo26n.pt")
    imgsz = imgsz or config.IMAGE_SIZE
    data, n_train, n_val = write_dataset(name)
    print(f"\nTRAIN '{safe_name(name)}': {n_train} training + {n_val} checking pictures, "
          f"base model {base}, {epochs} rounds (epochs) on {'the GPU' if gpu else 'the CPU'}")
    if not gpu:
        print("No NVIDIA GPU: this can take 10-40 minutes. Leave the laptop plugged in.")
    # The YOLO library removes apostrophes from paths ("Fatma's" -> "Fatmas") and then
    # can't find its own files, so the training run is written to a temporary folder
    # with a plain name and copied back into the room folder afterwards.
    work = os.path.join(tempfile.gettempdir(), f"smarteye_train_{safe_name(name)}")
    shutil.rmtree(work, ignore_errors=True)
    model = YOLO(base)
    model.train(
        data=data, epochs=epochs, imgsz=imgsz,
        batch=batch or (-1 if gpu else 8),   # -1 = as many as the GPU memory allows
        device=0 if gpu else "cpu",
        project=work, name="train", exist_ok=True,
        freeze=10,          # keep the first 10 layers (general "seeing" skills) as they are
        patience=15,        # stop early when it stops improving
        workers=2, plots=True, verbose=False, seed=0)
    best = os.path.join(work, "train", "weights", "best.pt")
    if not os.path.exists(best):
        sys.exit("Training finished without a model file - see the messages above.")
    run_dir = os.path.join(env_dir(name), "training_run")
    shutil.rmtree(run_dir, ignore_errors=True)
    shutil.copytree(os.path.join(work, "train"), run_dir)
    shutil.rmtree(work, ignore_errors=True)
    final = os.path.join(env_dir(name), "model.pt")
    shutil.copy(os.path.join(run_dir, "weights", "best.pt"), final)
    shutil.rmtree(os.path.join(run_dir, "weights"), ignore_errors=True)   # keep only model.pt
    print(f"\nNew model saved: laptop/{final.replace(os.sep, '/')}")
    print(f"Training charts: laptop/{run_dir.replace(os.sep, '/')}/results.png")
    return final


# =============================================================================
# 6) USE / RESET: switch smart_eye.py to the new model (edits config.py for you)
# =============================================================================
def set_config_value(key, value):
    path = "config.py"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    line = f'{key} = "{value}"'
    pattern = rf'^{key}\s*=\s*"[^"\n]*"'
    if re.search(pattern, text, flags=re.M):
        text = re.sub(pattern, line.replace("\\", "/"), text, count=1, flags=re.M)
    else:
        text = text.rstrip() + "\n" + line + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def cmd_use(name):
    model = os.path.join(env_dir(name), "model.pt")
    if not os.path.exists(model):
        sys.exit(f"No trained model for '{name}' yet. Run:  python train_new_environment.py train --name {name}")
    set_config_value("CUSTOM_MODEL", model.replace(os.sep, "/"))
    set_config_value("ENVIRONMENT_NAME", safe_name(name))
    print(f"config.py updated: SmartEye now uses {model.replace(os.sep, '/')}")
    print("Start SmartEye again to use it. Go back with:  python train_new_environment.py reset")


def cmd_reset():
    set_config_value("CUSTOM_MODEL", "")
    print("config.py updated: SmartEye uses the normal YOLO26 model again.")


def cmd_status():
    current = getattr(config, "CUSTOM_MODEL", "")
    print("Model in use by SmartEye:", current or f"normal YOLO26 ({config.MODEL} / {config.CPU_MODEL})")
    if not os.path.isdir(ENV_ROOT):
        print("No rooms yet.")
        return
    print(f"\n{'room':20} {'pictures':>8} {'labelled':>8}  trained")
    for name in sorted(os.listdir(ENV_ROOT)):
        if not os.path.isdir(os.path.join(ENV_ROOT, name)):
            continue
        imgs = images_of(name)
        labelled = sum(1 for p in imgs if read_labels(p) is not None)
        trained = "yes" if os.path.exists(os.path.join(env_dir(name), "model.pt")) else "no"
        print(f"{name:20} {len(imgs):8} {labelled:8}  {trained}")


# =============================================================================
# The step-by-step wizard (no arguments)
# =============================================================================
def wizard():
    print("=" * 66)
    print(" SmartEye - teach the detector a new room")
    print("=" * 66)
    try:
        typed = input(f"Name of the room [{default_env()}]: ").strip()
    except EOFError:
        typed = ""
    name = safe_name(typed or default_env())
    have = len(images_of(name))
    print(f"Room '{name}' has {have} pictures so far.")

    if ask(f"Collect new pictures now from {config.CAMERA_SOURCE}?", "y" if have < 100 else "n"):
        cmd_collect(name)
    if not images_of(name):
        sys.exit("No pictures - nothing to train on.")
    cmd_label(name)
    if ask("Look through the pictures and delete bad ones? (recommended)"):
        cmd_review(name)
    if not ask("Start training now?"):
        print(f"Later:  python train_new_environment.py train --name {name}")
        return
    cmd_train(name)
    if ask("Use the new model in SmartEye from now on?"):
        cmd_use(name)


def main():
    p = argparse.ArgumentParser(description="Teach SmartEye a new room (fine-tune YOLO).")
    sub = p.add_subparsers(dest="cmd")
    for cmd in ("collect", "label", "review", "train", "use", "import"):
        sp = sub.add_parser(cmd)
        sp.add_argument("--name", default=default_env(), help="room name (default from config.py)")
        if cmd == "collect":
            sp.add_argument("--source", help="camera (default CAMERA_SOURCE in config.py), 0 = webcam")
            sp.add_argument("--every", type=float, default=2.0, help="seconds between pictures")
            sp.add_argument("--count", type=int, default=150, help="stop after this many")
        if cmd == "label":
            sp.add_argument("--teacher", help="model that draws the boxes (default: the big one)")
            sp.add_argument("--conf", type=float, default=0.35)
            sp.add_argument("--overwrite", action="store_true", help="re-label everything")
        if cmd == "train":
            sp.add_argument("--base", help="starting model (default yolo26s on GPU, yolo26n on CPU)")
            sp.add_argument("--epochs", type=int, default=40)
            sp.add_argument("--batch", type=int)
        if cmd == "import":
            sp.add_argument("folder", help="YOLO-format dataset folder (with data.yaml)")
    sub.add_parser("reset")
    sub.add_parser("status")
    a = p.parse_args()

    if a.cmd is None:
        wizard()
    elif a.cmd == "collect":
        cmd_collect(a.name, a.source, a.every, a.count)
    elif a.cmd == "label":
        cmd_label(a.name, a.teacher, a.conf, a.overwrite)
    elif a.cmd == "review":
        cmd_review(a.name)
    elif a.cmd == "train":
        cmd_train(a.name, a.base, a.epochs, batch=a.batch)
    elif a.cmd == "use":
        cmd_use(a.name)
    elif a.cmd == "import":
        cmd_import(a.name, a.folder)
    elif a.cmd == "reset":
        cmd_reset()
    elif a.cmd == "status":
        cmd_status()


if __name__ == "__main__":   # needed on Windows: training starts helper processes
    main()

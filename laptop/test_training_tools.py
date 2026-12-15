"""
test_training_tools.py - checks the file handling of train_new_environment.py
WITHOUT a camera and WITHOUT training (fast, no GPU needed).

Run:  python test_training_tools.py
"""
import os
import shutil

import numpy as np
import cv2

import train_new_environment as tne   # (this also moves into the laptop/ folder)

ROOM = "zz_selftest_room"


def make_room(n):
    shutil.rmtree(tne.env_dir(ROOM), ignore_errors=True)
    folder = os.path.join(tne.env_dir(ROOM), "images")
    os.makedirs(folder)
    for i in range(n):
        cv2.imwrite(os.path.join(folder, f"img{i:03d}.jpg"), np.full((48, 64, 3), i, np.uint8))
    return tne.images_of(ROOM)


def test_safe_names():
    assert tne.safe_name("Lab B (2nd floor)") == "lab_b_2nd_floor"
    assert tne.safe_name("  ") == "my_room"
    assert tne.safe_name("Dr. Fatma's room") == "dr_fatma_s_room"


def test_label_files_round_trip():
    images = make_room(1)
    assert tne.read_labels(images[0]) is None                 # not labelled yet
    rows = [(0, 0.5, 0.5, 0.2, 0.4), (1, 0.25, 0.75, 0.1, 0.1)]
    tne.write_labels(images[0], rows)
    back = tne.read_labels(images[0])
    assert [r[0] for r in back] == [0, 1]
    assert all(abs(a - b) < 1e-6 for r1, r2 in zip(rows, back) for a, b in zip(r1, r2))
    tne.write_labels(images[0], [])                           # "nothing here" picture
    assert tne.read_labels(images[0]) == []


def test_default_classes_follow_config():
    classes = tne.read_classes("a_room_that_does_not_exist")
    assert classes[0] == "person"
    for item in tne.config.BELONGINGS:
        assert item in classes


def test_dataset_split():
    images = make_room(20)
    for p in images:
        tne.write_labels(p, [(0, 0.5, 0.5, 0.2, 0.2)])
    yaml_path, n_train, n_val = tne.write_dataset(ROOM)
    assert (n_train, n_val) == (16, 4)
    folder = tne.env_dir(ROOM)
    train = open(os.path.join(folder, "train.txt")).read().split()
    val = open(os.path.join(folder, "val.txt")).read().split()
    assert not set(train) & set(val)                          # no picture in both
    assert all(line.startswith("./images/") for line in train + val)
    text = open(yaml_path).read()
    assert "'" not in text and "0: person" in text            # relative path, no apostrophe


def test_config_switch():
    original = open("config.py", encoding="utf-8").read()
    try:
        tne.set_config_value("CUSTOM_MODEL", "environments/x/model.pt")
        assert 'CUSTOM_MODEL = "environments/x/model.pt"' in open("config.py").read()
        tne.set_config_value("CUSTOM_MODEL", "")
        assert 'CUSTOM_MODEL = ""' in open("config.py").read()
    finally:
        with open("config.py", "w", encoding="utf-8") as f:
            f.write(original)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    try:
        for test in tests:
            test()
            print(f"PASS  {test.__name__}")
    finally:
        shutil.rmtree(tne.env_dir(ROOM), ignore_errors=True)
        if os.path.isdir(tne.ENV_ROOT) and not os.listdir(tne.ENV_ROOT):
            os.rmdir(tne.ENV_ROOT)
    print(f"\nAll {len(tests)} training-tool tests passed.")

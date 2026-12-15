"""
test_decision_engine.py - checks the DSS rules WITHOUT any camera or AI model.

Run:  python test_decision_engine.py
It replays fake "scenes" second by second and checks the decisions.
"""
from decision_engine import ALERT, INFO, OK, WARNING, DecisionEngine, Detection


def person():
    return Detection("person", 0.9, (10, 10, 100, 300))


def bag():
    return Detection("backpack", 0.8, (200, 200, 260, 280))


def run(engine, scene, seconds, armed=False, start=0.0, step=0.5):
    """Feeds the same scene to the engine for `seconds`, returns the last state."""
    t, state, alerts = start, None, []
    while t <= start + seconds + 1e-9:
        state = engine.update(scene, armed, now=t)
        alerts += state.new_alerts
        t += step
    return state, alerts, t


def titles(state):
    return [d.title for d in state.decisions]


def test_normal_use():
    e = DecisionEngine(capacity=3)
    state, alerts, _ = run(e, [person(), person(), bag()], 20)
    assert titles(state) == ["NORMAL"], titles(state)
    assert state.people == 2 and state.items == {"backpack": 1}
    assert state.risk == 0 and alerts == []


def test_unattended_bag_escalates():
    e = DecisionEngine(unattended_after=10)
    state, alerts, t = run(e, [bag()], 9)
    assert "UNATTENDED ITEM" not in titles(state)          # not yet
    state, more, t = run(e, [bag()], 3, start=t)
    assert state.decisions[0].title == "UNATTENDED ITEM"
    assert state.decisions[0].level == WARNING
    state, more2, _ = run(e, [bag()], 10, start=t)
    assert state.decisions[0].level == ALERT                 # escalated after 2x limit
    sent = [(d.title, d.level) for d in alerts + more + more2]
    assert sent == [("UNATTENDED ITEM", WARNING), ("UNATTENDED ITEM", ALERT)], sent


def test_one_missed_frame_does_not_reset_timer():
    e = DecisionEngine(unattended_after=10, grace=1.0)
    _, _, t = run(e, [bag()], 6)
    e.update([], False, now=t)                       # YOLO "blinks" for one frame
    state, _, _ = run(e, [bag()], 5, start=t + 0.5)
    assert state.decisions[0].title == "UNATTENDED ITEM"


def test_intruder_only_when_armed():
    e = DecisionEngine(intruder_after=1.5)
    state, alerts, _ = run(e, [person()], 5, armed=False)
    assert "INTRUDER DETECTED" not in titles(state)
    e = DecisionEngine(intruder_after=1.5)
    state, alerts, _ = run(e, [person()], 5, armed=True)
    assert state.decisions[0].title == "INTRUDER DETECTED"
    assert state.risk >= 60
    assert len([a for a in alerts if a.key == "intruder"]) == 1   # cool-down works


def test_over_capacity_and_empty_room():
    e = DecisionEngine(capacity=2, crowd_after=3)
    state, _, _ = run(e, [person()] * 4, 5)
    assert state.decisions[0].title == "OVER CAPACITY"
    e = DecisionEngine(empty_after=15)
    state, alerts, _ = run(e, [], 16)
    assert state.decisions[0].title == "ROOM EMPTY" and state.decisions[0].level == INFO
    assert alerts == []                              # INFO is shown, not notified


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\nAll {len(tests)} decision-engine tests passed.")

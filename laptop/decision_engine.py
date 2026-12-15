"""
decision_engine.py - the Decision Support System (DSS) part of SmartEye.

The camera + YOLO only tell us WHAT is in the room (perception).
This file decides WHAT IT MEANS and WHAT THE HUMAN SHOULD DO (decision support).

It is a classic rule-based DSS with three parts:
    knowledge base   = the RULES R1..R5 inside DecisionEngine.update()
    inference engine = update() checks every rule on every video frame
    explanation      = every Decision carries the "reasons" that triggered it

It also computes one overall RISK score (0-100) with a Weighted Sum Model,
the simplest multi-criteria decision-analysis (MCDA) method:
    risk = w_intrusion * intrusion + w_unattended * unattended + w_crowding * crowding
where every criterion is first normalised to the range 0..1.

There is no machine learning in this file on purpose: anyone can read every rule.
"""

import time
from dataclasses import dataclass, field

# Severity levels, from calm to urgent
OK, INFO, WARNING, ALERT = "OK", "INFO", "WARNING", "ALERT"
LEVEL_RANK = {OK: 0, INFO: 1, WARNING: 2, ALERT: 3}


@dataclass
class Detection:
    """One object found by YOLO in one frame."""
    label: str          # e.g. "person", "backpack"
    confidence: float   # 0..1, how sure YOLO is
    box: tuple          # (x1, y1, x2, y2) in pixels


@dataclass
class Decision:
    """One conclusion of the DSS, shown to the human."""
    level: str          # OK / INFO / WARNING / ALERT
    title: str          # short headline, e.g. "UNATTENDED ITEM"
    advice: str         # recommended action for the human
    reasons: list       # WHY the rule fired (explainability)
    key: str            # which rule produced it (used for the alert cool-down)


@dataclass
class RoomState:
    """Everything the DSS concluded about the current frame."""
    people: int
    items: dict                     # e.g. {"backpack": 1, "laptop": 2}
    risk: int                       # 0..100 overall risk score
    risk_parts: dict                # contribution of each criterion to the risk
    decisions: list                 # list[Decision], most severe first
    new_alerts: list = field(default_factory=list)  # decisions to notify about NOW


class Timer:
    """Measures for how many seconds a condition has been continuously true.

    YOLO sometimes "blinks" (misses an object for a frame or two). The grace
    period stops one missed frame from resetting the timer to zero.
    """

    def __init__(self, grace=1.0):
        self.grace = grace
        self.since = None       # moment the condition became true
        self.last_true = None   # last moment we saw it true

    def update(self, is_true, now):
        if is_true:
            if self.since is None:
                self.since = now
            self.last_true = now
        elif self.since is not None and now - self.last_true > self.grace:
            self.since = None   # it has really gone -> reset
        return self.held(now)

    def held(self, now):
        """Seconds the condition has been true (0.0 if it is not true)."""
        return 0.0 if self.since is None else now - self.since


def risk_label(risk):
    if risk >= 60:
        return "HIGH"
    if risk >= 30:
        return "MEDIUM"
    return "LOW"


class DecisionEngine:
    def __init__(self, capacity=3,
                 belongings=("backpack", "handbag", "suitcase", "laptop", "cell phone"),
                 unattended_after=10, empty_after=15, intruder_after=1.5,
                 crowd_after=3, cooldown=30, notify_level=WARNING, grace=1.0,
                 weights=None):
        self.capacity = capacity
        self.belongings = set(belongings)
        self.unattended_after = unattended_after
        self.empty_after = empty_after
        self.intruder_after = intruder_after
        self.crowd_after = crowd_after
        self.cooldown = cooldown
        self.notify_level = notify_level
        self.weights = weights or {"intrusion": 60, "unattended": 30, "crowding": 10}

        self.t_person = Timer(grace)      # someone is in the room
        self.t_empty = Timer(grace)       # nobody is in the room
        self.t_unattended = Timer(grace)  # belongings visible but nobody around
        self.t_crowded = Timer(grace)     # more people than the capacity
        self.last_notified = {}           # rule key -> time of last notification

    # ------------------------------------------------------------------ rules
    def update(self, detections, armed, now=None):
        """Run every rule on the objects detected in the current frame."""
        now = time.time() if now is None else now

        # ---- 1. Facts: count what we see ---------------------------------
        people = sum(1 for d in detections if d.label == "person")
        items = {}
        for d in detections:
            if d.label in self.belongings:
                items[d.label] = items.get(d.label, 0) + 1
        item_text = ", ".join(f"{n} {name}" for name, n in items.items())

        # ---- 2. Facts over time: for how long has each situation lasted? --
        person_s = self.t_person.update(people > 0, now)
        empty_s = self.t_empty.update(people == 0, now)
        unattended_s = self.t_unattended.update(people == 0 and bool(items), now)
        crowded_s = self.t_crowded.update(people > self.capacity, now)

        decisions = []

        # R1 - Intruder: the system is armed (after hours) and a person stays in view
        if armed and person_s >= self.intruder_after:
            decisions.append(Decision(
                ALERT, "INTRUDER DETECTED", "Check the room now (snapshot sent)",
                ["System is ARMED (after-hours mode)",
                 f"{people} person(s) in view for {person_s:.0f}s"],
                "intruder"))

        # R2 - Unattended item: belongings visible while nobody is around
        if unattended_s >= self.unattended_after:
            level = ALERT if unattended_s >= 2 * self.unattended_after else WARNING
            decisions.append(Decision(
                level, "UNATTENDED ITEM", "Inspect it or return it to its owner",
                [f"{item_text} visible",
                 f"nobody around for {unattended_s:.0f}s (limit {self.unattended_after}s)"],
                "unattended"))

        # R3 - Over capacity: too many people for too long
        if crowded_s >= self.crowd_after:
            decisions.append(Decision(
                WARNING, "OVER CAPACITY", "Stop new entries or open another room",
                [f"{people} people in view, capacity is {self.capacity}"],
                "crowded"))

        # R4 - Energy saving: the room has been empty for a while
        if empty_s >= self.empty_after:
            decisions.append(Decision(
                INFO, "ROOM EMPTY", "Turn off lights and AC to save energy",
                [f"no person seen for {empty_s:.0f}s"],
                "empty"))

        # R5 - Default: nothing unusual
        if not decisions:
            if people:
                why = [f"{people} person(s), capacity {self.capacity}"]
            else:
                why = ["nobody in view (yet)"]
            if items:
                why.append(f"belongings: {item_text}")
            decisions.append(Decision(OK, "NORMAL", "No action needed", why, "normal"))

        decisions.sort(key=lambda d: LEVEL_RANK[d.level], reverse=True)

        # ---- 3. Overall risk score with a Weighted Sum Model --------------
        criteria = {
            "intrusion": 1.0 if (armed and person_s >= self.intruder_after) else 0.0,
            "unattended": min(1.0, unattended_s / (2 * self.unattended_after)),
            "crowding": min(1.0, max(0, people - self.capacity) / max(1, self.capacity)),
        }
        parts = {name: self.weights[name] * value for name, value in criteria.items()}
        risk = int(round(min(100, sum(parts.values()))))

        # ---- 4. Which decisions deserve a notification right now? --------
        # (rule, level) is used as the key so an escalation WARNING -> ALERT
        # is notified again, but the same alert is not repeated every frame.
        new_alerts = []
        for d in decisions:
            if LEVEL_RANK[d.level] < LEVEL_RANK[self.notify_level]:
                continue
            key = (d.key, d.level)
            last = self.last_notified.get(key)
            if last is None or now - last >= self.cooldown:
                self.last_notified[key] = now
                new_alerts.append(d)

        return RoomState(people, items, risk, parts, decisions, new_alerts)

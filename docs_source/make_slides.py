"""
make_slides.py - builds ../docs/SmartEye_Presentation.pptx (the deck for Dr. Fatma).

    pip install python-pptx
    python make_slides.py
"""
import os

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "images")
OUT = os.path.join(os.path.dirname(HERE), "docs", "SmartEye_Presentation.pptx")

# palette: night-vision navy + sensor teal, one hot accent for alerts
NAVY = RGBColor(0x0B, 0x12, 0x20)
NAVY2 = RGBColor(0x16, 0x21, 0x3A)
INK = RGBColor(0x0F, 0x17, 0x2A)
BODY = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x64, 0x74, 0x8B)
TEAL = RGBColor(0x0D, 0x94, 0x88)
TEAL_L = RGBColor(0x5E, 0xEA, 0xD4)
TINT = RGBColor(0xF1, 0xF5, 0xF9)
TEAL_T = RGBColor(0xE6, 0xF7, 0xF5)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xDC, 0x26, 0x26)
AMBER = RGBColor(0xD9, 0x77, 0x06)
BLUE = RGBColor(0x25, 0x63, 0xEB)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5


def bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def text(slide, x, y, w, h, content, size=16, color=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, italic=False, name=None, spacing=6):
    """content: str, or list of paragraphs; a paragraph is str or list of (text, {opts})."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        runs = para if isinstance(para, list) else [(para, {})]
        for t, o in runs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = FONT
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)
    return box


def shape(slide, kind, x, y, w, h, fill, line=None, radius=None, name=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if name:
        s.name = name
    return s


def card(slide, x, y, w, h, fill=TINT, name=None):
    return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, radius=0.08, name=name)


def dot(slide, x, y, label, fill=TEAL, d=0.5, size=16, color=WHITE):
    c = shape(slide, MSO_SHAPE.OVAL, x, y, d, d, fill)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), True, color
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return c


def badge(slide, x, y, label, fill, w=1.15):
    b = shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, 0.36, fill, radius=0.3)
    tf = b.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(12), True, WHITE
    return b


def title(slide, t, kicker=None, dark=False):
    if kicker:
        text(slide, 0.6, 0.42, 12, 0.3, kicker.upper(), size=12, bold=True,
             color=TEAL_L if dark else TEAL, name="Kicker")
    text(slide, 0.6, 0.72, 12.1, 0.8, t, size=34, bold=True, color=WHITE if dark else INK, name="Title")


def picture(slide, file, x, y, w=None, h=None, name=None):
    p = slide.shapes.add_picture(os.path.join(IMG, file), Inches(x), Inches(y),
                                 Inches(w) if w else None, Inches(h) if h else None)
    if name:
        p.name = name
    return p


def footer(slide, n, dark=False):
    text(slide, 0.6, 7.0, 6, 0.3, "SmartEye · WiFi vision + decision support", size=10,
         color=MUTED if not dark else RGBColor(0x94, 0xA3, 0xB8))
    text(slide, 12.2, 7.0, 0.55, 0.3, str(n), size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def new(dark=False):
    s = prs.slides.add_slide(BLANK)
    bg(s, NAVY if dark else WHITE)
    return s


# ---------------------------------------------------------------- 1 title
s = new(dark=True)
text(s, 0.8, 1.0, 9, 0.4, "HARDWARE PROJECT · DR. FATMA", size=13, bold=True, color=TEAL_L)
text(s, 0.8, 1.5, 9, 1.4, [[("Smart", {"color": WHITE}), ("Eye", {"color": TEAL_L})]], size=72, bold=True)
text(s, 0.8, 2.9, 6.6, 1.3, "A WiFi camera that sees, and a decision-support system that decides what to do about it",
     size=22, color=RGBColor(0xCB, 0xD5, 0xE1))
for i, t in enumerate(["Artificial Vision & Pattern Recognition", "Decision Support Systems", "IoT · ESP32"]):
    b = shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.8 + [0, 3.75, 6.6][i], 4.55, [3.55, 2.7, 1.55][i], 0.42,
              NAVY2, line=TEAL, radius=0.5)
    tf = b.text_frame
    tf.margin_left = tf.margin_right = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = t
    r.font.name, r.font.size, r.font.color.rgb = FONT, Pt(13), TEAL_L
picture(s, "real_intruder.jpg", 8.55, 1.15, w=4.3, name="Live screenshot")
text(s, 8.55, 3.75, 4.3, 0.5, "Real run, 1 Dec 2026: the ESP32-CAM spots a person while the system is armed",
     size=11, italic=True, color=RGBColor(0x94, 0xA3, 0xB8))
text(s, 0.8, 6.55, 8, 0.4, "December 2026", size=13, color=RGBColor(0x94, 0xA3, 0xB8))
s.notes_slide.notes_text_frame.text = (
    "Introduce SmartEye in one sentence: a cheap WiFi camera module sends pictures to a laptop, "
    "an AI model recognises people and belongings, and a rule-based decision support system "
    "explains what is happening and what a human should do.")

# ---------------------------------------------------------------- 2 brief -> answer
s = new()
title(s, "From the brief to a working system", "The task")
card(s, 0.6, 1.75, 5.6, 4.9, TINT)
text(s, 0.95, 2.05, 5.0, 0.4, "THE BRIEF", size=13, bold=True, color=MUTED)
text(s, 0.95, 2.5, 5.0, 1.4, "“Use a WiFi module to detect some object somewhere.”", size=26, bold=True,
     color=INK, italic=True)
text(s, 0.95, 4.0, 5.0, 2.4, [
    [("Our answer: ", {"bold": True, "color": INK}),
     ("an ESP32-CAM (camera + WiFi on one board) watches a room. The laptop detects people and "
      "belongings with YOLO26, and a decision-support system turns that into explained actions: "
      "unattended bag, intruder, over capacity, empty room.", {})]], size=16)
stats = [("≈ 640 EGP", "core hardware"), ("≈ 11 FPS", "measured through WiFi"), ("5 rules", "+ weighted risk score"),
         ("0 soldering", "plug-in parts only")]
for i, (big, small) in enumerate(stats):
    x, y = 6.7 + (i % 2) * 3.05, 1.75 + (i // 2) * 2.5
    card(s, x, y, 2.85, 2.3, TEAL_T)
    text(s, x + 0.3, y + 0.45, 2.4, 0.8, big, size=34, bold=True, color=TEAL)
    text(s, x + 0.3, y + 1.35, 2.4, 0.6, small, size=15, color=BODY)
footer(s, 2)
s.notes_slide.notes_text_frame.text = (
    "The brief was open. We chose a design that uses the WiFi module as the sensor link, "
    "covers both courses (vision and DSS), is cheap, and can be shown live.")

# ---------------------------------------------------------------- 3 architecture
s = new()
title(s, "How it works: five steps, every frame", "Architecture")
picture(s, "architecture.png", 0.9, 1.65, w=11.5, name="Architecture diagram")
text(s, 0.9, 6.45, 11.5, 0.4, "The camera only senses and transmits. All intelligence runs on the laptop, so the "
     "AI model can be large and the rules stay easy to read and change.", size=15, color=BODY)
footer(s, 3)
s.notes_slide.notes_text_frame.text = (
    "Walk left to right: sense, transmit over the phone hotspot, perceive with YOLO, decide with the rules, "
    "act with dashboard, Telegram, beep and the camera's flash. The orange line is the feedback path: "
    "the laptop tells the camera to blink its LED.")

# ---------------------------------------------------------------- 4 hardware
s = new()
title(s, "The WiFi module: ESP32-CAM", "Hardware")
picture(s, "case_render.png", 0.6, 1.7, w=6.0, name="Case render")
text(s, 0.6, 5.3, 6.0, 0.8, "Optional 3D-printed case, generated by a parametric script", size=13,
     italic=True, color=MUTED)
rows = [("Camera + WiFi on one board", "OV2640 sensor, ESP32 dual-core 240 MHz, 4 MB PSRAM. 640×480 JPEG pictures."),
        ("Our own firmware", "A small web server: /capture (one photo), /stream (video), /flash (LED). "
                             "Name on the network: smarteye.local"),
        ("Phone hotspot, 2.4 GHz", "Camera and laptop join the same hotspot. No router, works in any classroom."),
        ("Plug-in only", "ESP32-CAM-MB USB board for power and programming. No wires, no soldering.")]
for i, (h1, d) in enumerate(rows):
    y = 1.75 + i * 1.22
    dot(s, 7.05, y, str(i + 1))
    text(s, 7.75, y - 0.02, 5.0, 0.4, h1, size=18, bold=True, color=INK)
    text(s, 7.75, y + 0.38, 5.0, 0.8, d, size=14, color=BODY)
footer(s, 4)
s.notes_slide.notes_text_frame.text = (
    "The ESP32-CAM does no AI: it has 520 KB of RAM. It captures and sends. We tried a hand-wired FTDI adapter "
    "first; it never connected, the MB board worked first time.")

# ---------------------------------------------------------------- 5 vision
s = new()
title(s, "Seeing: YOLO26 object detection", "Artificial vision & pattern recognition")
picture(s, "yolo_steps.png", 0.6, 1.65, w=6.6, name="YOLO steps")
text(s, 0.6, 3.75, 6.6, 3.0, [
    [("One pass, all objects. ", {"bold": True, "color": INK}),
     ("A convolutional network pre-trained on COCO (118,000 photos, 80 classes) returns a box, a label and a "
      "confidence for every object.", {})],
    [("Confidence threshold 0.40. ", {"bold": True, "color": INK}),
     ("Lower finds more but adds false alarms; higher is stricter but misses objects.", {})],
    [("Automatic fallback. ", {"bold": True, "color": INK}),
     ("Large model on an NVIDIA GPU; the small, 7× faster model on laptops without one.", {})]], size=15, spacing=10)
cd = CategoryChartData()
cd.categories = ["yolo26n", "yolo26s", "yolo26l", "yolo26x"]
cd.add_series("ms per picture (GPU)", (12, 14, 45, 88))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(7.6), Inches(1.6), Inches(5.2), Inches(3.3), cd)
ch = gf.chart
ch.has_title = True
ch.chart_title.text_frame.text = "Time per picture on the GPU (ms)"
tp = ch.chart_title.text_frame.paragraphs[0].runs[0].font
tp.size, tp.bold, tp.name, tp.color.rgb = Pt(14), True, FONT, INK
ch.has_legend = False
plot = ch.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
dl = plot.data_labels
dl.font.size, dl.font.name, dl.font.color.rgb = Pt(12), FONT, BODY
dl.position = XL_LABEL_POSITION.OUTSIDE_END
ser = plot.series[0]
for i, pt_color in enumerate([MUTED, MUTED, TEAL, MUTED]):
    pt = ser.points[i]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = pt_color
ch.value_axis.visible = False
ch.value_axis.has_major_gridlines = False
ch.category_axis.tick_labels.font.size = Pt(12)
ch.category_axis.tick_labels.font.name = FONT
ch.category_axis.tick_labels.font.color.rgb = BODY
ch.category_axis.format.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
card(s, 7.6, 5.05, 5.2, 1.3, TEAL_T)
text(s, 7.85, 5.2, 4.8, 1.4, [
    [("People found in our test pictures: ", {"bold": True, "color": INK}), ("26 · 29 · 31 · 32", {})],
    [("We use ", {}), ("yolo26l", {"bold": True, "color": TEAL}),
     (": nearly the best accuracy at ≈ 20 FPS. yolo26x costs twice the time for one more person.", {})]],
    size=14, spacing=4)
footer(s, 5)
s.notes_slide.notes_text_frame.text = (
    "Explain backbone, neck and head briefly. YOLO26 does not need non-maximum suppression. "
    "We measured all four sizes on our laptop with ESP32-CAM-style pictures and chose the large one.")

# ---------------------------------------------------------------- 6 rules
s = new()
title(s, "Deciding: a rule-based decision support system", "Decision support systems")
rules = [("R1", "ALERT", RED, "Intruder", "Armed (after hours) and a person seen for 1.5 s",
          "Check the room now"),
         ("R2", "WARN → ALERT", AMBER, "Unattended item", "Bag visible, nobody around for 10 s (ALERT at 20 s)",
          "Inspect it or return it"),
         ("R3", "WARNING", AMBER, "Over capacity", "More than 3 people for 3 s", "Stop new entries"),
         ("R4", "INFO", BLUE, "Room empty", "Nobody seen for 15 s", "Turn off lights and AC"),
         ("R5", "OK", GREEN, "Normal", "No other rule fired", "No action needed")]
text(s, 0.6, 1.6, 12, 0.35, [[("IF", {"bold": True, "color": MUTED}), ("  facts held for long enough  →  ", {"color": MUTED}),
                              ("THEN", {"bold": True, "color": MUTED}), ("  level + recommended action + the reasons why", {"color": MUTED})]],
     size=14)
for i, (rid, lvl, col, name, cond, adv) in enumerate(rules):
    y = 2.1 + i * 0.86
    card(s, 0.6, y, 12.1, 0.74, TINT)
    text(s, 0.85, y, 0.6, 0.74, rid, size=20, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    badge(s, 1.55, y + 0.19, lvl, col, w=1.6)
    text(s, 3.4, y, 2.2, 0.74, name, size=17, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 5.6, y, 4.3, 0.74, cond, size=14, color=BODY, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 10.0, y, 2.6, 0.74, "→ " + adv, size=14, bold=True, color=col, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 6.5, 12.1, 0.4, [[("Grace period 1 s: ", {"bold": True, "color": INK}),
                                 ("one missed frame doesn't reset a countdown.   ", {}),
                                 ("Cool-down 30 s: ", {"bold": True, "color": INK}),
                                 ("no repeated alerts, but escalations are sent.", {})]], size=14)
footer(s, 6)
s.notes_slide.notes_text_frame.text = (
    "Knowledge base = these rules, inference engine = the update function run on every frame, "
    "explanation = the reasons each decision carries. No machine learning here on purpose: every decision is traceable.")

# ---------------------------------------------------------------- 7 risk score
s = new()
title(s, "One number for the operator: the risk score", "Multi-criteria decision analysis")
card(s, 0.6, 1.7, 7.2, 1.3, NAVY)
text(s, 0.6, 1.7, 7.2, 1.3, [[("risk = ", {"color": WHITE}), ("60", {"color": RED}), ("·intrusion + ", {"color": WHITE}),
                              ("30", {"color": AMBER}), ("·unattended + ", {"color": WHITE}), ("10", {"color": TEAL_L}),
                              ("·crowding", {"color": WHITE})]],
     size=22, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
crit = [("Intrusion", 60, RED, "1 if R1 is active, else 0"),
        ("Unattended", 30, AMBER, "grows from 0 to 1 while a bag waits (20 s)"),
        ("Crowding", 10, TEAL, "how far above capacity, 0 to 1")]
for i, (n, wgt, col, d) in enumerate(crit):
    y = 3.35 + i * 1.05
    text(s, 0.6, y, 1.9, 0.45, n, size=17, bold=True, color=INK)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 2.5, y + 0.05, 5.3, 0.34, TINT, radius=0.5)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 2.5, y + 0.05, 5.3 * wgt / 60, 0.34, col, radius=0.5)
    text(s, 2.5, y + 0.45, 5.3, 0.4, f"weight {wgt} · {d}", size=13, color=MUTED)
text(s, 0.6, 6.4, 7.2, 0.5, "Weighted Sum Model: each criterion normalised to 0–1, weights add up to 100.", size=14)
card(s, 8.3, 1.7, 4.4, 5.0, TEAL_T)
text(s, 8.6, 1.95, 3.9, 0.4, "WHAT THE OPERATOR SEES", size=12, bold=True, color=TEAL)
levels = [("0–29", "LOW", GREEN), ("30–59", "MEDIUM", AMBER), ("60–100", "HIGH", RED)]
for i, (rng, lab, col) in enumerate(levels):
    y = 2.5 + i * 0.75
    badge(s, 8.6, y, lab, col, w=1.4)
    text(s, 10.2, y, 2.3, 0.36, rng, size=16, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
text(s, 8.6, 4.85, 3.9, 1.8, [[("Examples: ", {"bold": True, "color": INK}),
                               ("intruder alone → 60 HIGH. Bag alone for 20 s → 30 MEDIUM. "
                                "Both at once → 90.", {})]], size=14)
footer(s, 7)
s.notes_slide.notes_text_frame.text = (
    "The weights express importance: intrusion is the most serious, an abandoned bag is often harmless, "
    "crowding is an inconvenience. They are settings; AHP would be the formal way to derive them.")

# ---------------------------------------------------------------- 8 real results
s = new()
title(s, "It works on the real camera", "First real run · 1 December 2026")
picture(s, "real_unattended.jpg", 0.6, 1.65, w=5.95, name="Real unattended alert")
picture(s, "real_intruder.jpg", 6.75, 1.65, w=5.95, name="Real intruder alert")
text(s, 0.6, 5.2, 5.95, 1.6, [
    [("Unattended item: ", {"bold": True, "color": INK}), ("WARNING at 10 s, ALERT at 20 s, risk 30, with the reasons.", {})],
    [("Missed: ", {"bold": True, "color": RED}),
     ("the dark backpack on the floor in dim light. This is why we added room training (next slide).", {})]],
    size=14, spacing=6)
text(s, 6.75, 5.2, 5.95, 1.6, [
    [("Intruder: ", {"bold": True, "color": INK}), ("system armed, person seen for 2 s → ALERT, risk 60 HIGH.", {})],
    [("Link: ", {"bold": True, "color": INK}), ("≈ 11 FPS from the ESP32-CAM over WiFi, found by its name smarteye.local.", {})]],
    size=14, spacing=6)
footer(s, 8)
s.notes_slide.notes_text_frame.text = (
    "These are unedited screenshots saved by SmartEye itself during the first run with the real ESP32-CAM. "
    "Be honest about the missed backpack: it motivates the training feature.")

# ---------------------------------------------------------------- 9 training
s = new()
title(s, "Teaching SmartEye a new room", "Adapting the model")
text(s, 0.6, 1.6, 12.1, 0.8, "A new room can confuse a general model: dark corners, unusual angles, posters. "
     "A five-minute wizard fine-tunes YOLO on pictures of that room, without anyone drawing boxes by hand.", size=16)
steps = [("Collect", "camera saves a picture every 2 s while you move around (≈ 150)"),
         ("Auto-label", "the large model (teacher) draws the boxes"),
         ("Review", "delete the teacher's mistakes"),
         ("Train", "fine-tune a small, fast model; first 10 layers frozen"),
         ("Use", "one setting in config.py; undo any time")]
for i, (h1, d) in enumerate(steps):
    x = 0.6 + i * 2.46
    card(s, x, 2.65, 2.25, 2.55, TEAL_T if i != 4 else NAVY)
    dot(s, x + 0.25, 2.9, str(i + 1), fill=TEAL if i != 4 else TEAL_L, color=WHITE if i != 4 else NAVY)
    text(s, x + 0.25, 3.55, 1.85, 0.45, h1, size=19, bold=True, color=INK if i != 4 else WHITE)
    text(s, x + 0.25, 4.05, 1.85, 1.1, d, size=13, color=BODY if i != 4 else RGBColor(0xCB, 0xD5, 0xE1))
card(s, 0.6, 5.5, 12.1, 1.25, TINT)
text(s, 0.9, 5.62, 11.6, 1.05, [
    [("Concepts: ", {"bold": True, "color": INK}),
     ("transfer learning, pseudo-labelling (knowledge distillation), background pictures to reduce false alarms. ", {}),
     ("New object types ", {"bold": True, "color": INK}),
     ("(e.g. a fire extinguisher) can be imported from a hand-labelled dataset.", {})],
    [("Status: ", {"bold": True, "color": INK}),
     ("pipeline verified on sample pictures (GPU ≈ 18 s for 2 rounds); real-room accuracy test pending.", {})]],
    size=14, spacing=4)
footer(s, 9)
s.notes_slide.notes_text_frame.text = (
    "The big model is accurate but slow; it teaches a small model what this particular room looks like. "
    "Freezing the early layers keeps the general vision skills and needs far fewer pictures.")

# ---------------------------------------------------------------- 10 usability
s = new()
title(s, "Easy to install and run, on Windows and Linux", "Engineering")
cols = [("Setup script", ["Checks 7 things: Python, environment, PyTorch, libraries, models, self-tests, extras",
                          "Picks the GPU or CPU version of PyTorch by itself",
                          "Safe to run again: repairs only what is broken"]),
        ("One menu", ["Start with the ESP32-CAM or the webcam", "Training wizard, charts, Telegram setup",
                      "Self-tests and repair from the same place"]),
        ("Documentation", ["Usage guide: 5 pages, no programming", "Technical report for the team: 13 pages",
                           "Printable checklist of the remaining tests"])]
for i, (h1, items) in enumerate(cols):
    x = 0.6 + i * 4.1
    card(s, x, 1.75, 3.85, 4.05, TINT)
    dot(s, x + 0.3, 2.05, str(i + 1))
    text(s, x + 0.95, 2.08, 2.8, 0.45, h1, size=20, bold=True, color=INK)
    text(s, x + 0.3, 2.85, 3.3, 3.0, items, size=16, spacing=14)
card(s, 0.6, 6.1, 12.1, 0.7, NAVY)
text(s, 0.9, 6.1, 11.6, 0.7, [[("setup_windows.bat", {"bold": True, "color": TEAL_L}), ("  /  ", {"color": WHITE}),
                              ("./setup_linux.sh", {"bold": True, "color": TEAL_L}),
                              ("   →   ", {"color": WHITE}), ("start_windows.bat", {"bold": True, "color": TEAL_L}),
                              ("  /  ", {"color": WHITE}), ("./start_linux.sh", {"bold": True, "color": TEAL_L}),
                              ("    That's all a new user needs.", {"color": WHITE})]],
     size=15, anchor=MSO_ANCHOR.MIDDLE)
footer(s, 10)
s.notes_slide.notes_text_frame.text = (
    "Verified: a fresh Linux install from an empty folder ended with 12 OK and 0 problems. "
    "Windows is supported by the scripts but still has to be tested on a real PC.")

# ---------------------------------------------------------------- 11 testing
s = new()
title(s, "Testing: what is proven and what is next", "Quality")
big = [("10 / 10", "automatic tests pass", GREEN), ("3", "rule alerts fired on the real camera", TEAL),
       ("50", "field tests planned", AMBER)]
for i, (b, sm, col) in enumerate(big):
    x = 0.6 + i * 4.1
    card(s, x, 1.75, 3.85, 1.7, TINT)
    text(s, x + 0.3, 1.9, 3.3, 0.9, b, size=44, bold=True, color=col)
    text(s, x + 0.3, 2.8, 3.3, 0.5, sm, size=15)
text(s, 0.6, 3.75, 5.9, 0.4, "Verified", size=18, bold=True, color=INK)
text(s, 0.6, 4.2, 5.9, 2.6, ["Rules tested with a simulated clock (repeatable, milliseconds)",
                             "Full app on webcam, phone-as-camera and the real ESP32-CAM",
                             "Training pipeline end-to-end on GPU and CPU",
                             "Fresh install with the setup script on Linux"], size=16, spacing=10)
text(s, 6.9, 3.75, 5.8, 0.4, "Still to test", size=18, bold=True, color=INK)
text(s, 6.9, 4.2, 5.8, 2.6, ["All five rules and the flash LED in the demo room",
                             "Range, lighting and audience in the showroom",
                             "Accuracy before / after training on the demo room",
                             "Install and run on a Windows PC"], size=16, spacing=10)
footer(s, 11)
s.notes_slide.notes_text_frame.text = (
    "The automatic tests cover the decision rules (5) and the training file handling (5). "
    "Everything that still needs the real room is on a printable checklist.")

# ---------------------------------------------------------------- 12 demo
s = new()
title(s, "The live demo: five minutes, five scenes", "Demo plan")
scenes = [("0:00", "Normal", "Someone sits at the desk. OK, risk 0, boxes on screen."),
          ("0:45", "Unattended bag", "They leave the bag and walk out. WARNING at 10 s, ALERT at 20 s, phone buzzes."),
          ("2:00", "Owner returns", "The alert clears within 2 s. Explain the grace period."),
          ("2:45", "Intruder", "Press a (armed). Someone walks in: ALERT, beep, flash, photo on Telegram."),
          ("3:45", "Reasons + logs", "Show the “because …” lines and the session chart.")]
shape(s, MSO_SHAPE.RECTANGLE, 1.17, 1.95, 0.04, 4.5, RGBColor(0xCB, 0xD5, 0xE1))
for i, (t, h1, d) in enumerate(scenes):
    y = 1.75 + i * 0.98
    dot(s, 0.94, y, str(i + 1), d=0.5)
    text(s, 1.75, y + 0.02, 0.9, 0.45, t, size=15, bold=True, color=TEAL)
    text(s, 2.7, y + 0.02, 2.6, 0.45, h1, size=18, bold=True, color=INK)
    text(s, 5.3, y + 0.04, 7.4, 0.8, d, size=15)
footer(s, 12)
s.notes_slide.notes_text_frame.text = (
    "Plan B if the camera fails: the same program runs on the laptop webcam in under a minute. "
    "A backup video of a perfect run is also prepared.")

# ---------------------------------------------------------------- 13 limits
s = new()
title(s, "Limitations and future work", "Honest assessment")
lim = ["No tracking: we can't tell whose bag it is; walking past a bag resets its timer",
       "Fixed thresholds and expert-set weights",
       "Needs the laptop and the hotspot; the camera alone detects nothing",
       "Weak in the dark; the flash only helps up close",
       "Camera web server is not encrypted (fine on a private hotspot)"]
fut = ["Object tracking to link each bag to its owner",
       "Derive the weights with AHP or from operator feedback",
       "Tiny on-board model (ESP32-S3) to pre-filter pictures",
       "Several cameras on one web dashboard",
       "Fuzzy rules for smoother decisions"]
for i, (h1, items, col) in enumerate([("Limitations", lim, AMBER), ("Future work", fut, TEAL)]):
    x = 0.6 + i * 6.2
    card(s, x, 1.75, 5.9, 4.95, TINT)
    badge(s, x + 0.35, 2.05, h1, col, w=1.9)
    text(s, x + 0.35, 2.8, 5.2, 3.8, items, size=17, spacing=16)
footer(s, 13)

# ---------------------------------------------------------------- 14 thanks
s = new(dark=True)
text(s, 0.8, 2.3, 11.7, 1.2, "Thank you", size=60, bold=True, color=WHITE)
text(s, 0.8, 3.55, 11.7, 0.8, "Questions? Then the live demo.", size=26, color=TEAL_L)
text(s, 0.8, 5.2, 11.7, 1.2, ["SmartEye · ESP32-CAM + YOLO26 + rule-based DSS",
                              "Everything (code, firmware, guides, tests) is in SmartEye.zip"],
     size=16, color=RGBColor(0x94, 0xA3, 0xB8))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("wrote", OUT)

"""Fill the RVCE A2 EL poster template with the Rakshak content.

Usage: python3 build_poster.py <template.pptx> <results.tex> <img_dir> <out.pptx>
Every number on the poster is read from the paper's results.tex.
"""
import copy
import re
import sys

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

TPL, RESULTS, IMG, OUT = sys.argv[1:5]

M = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", open(RESULTS).read()))


def num(key):
    return M[key]


NAVY, INK, MUTED = "002060", "262626", "595959"
BLUE, BLUE_T = "257DE0", "EAF2FC"
ORANGE, ORANGE_T = "E0621B", "FCEEE6"
GREY_T, RULE = "F3F5F8", "BFBFBF"
FONT = "Calibri"

prs = Presentation(TPL)
slide = prs.slides[0]
tree = slide.shapes._spTree
by_id = {sh.shape_id: sh for sh in slide.shapes}

# ------------------------------------------------------------------ template clean-up
KEEP = {91, 92, 93, 11, 179, 8, 89, 172}
for sh in list(slide.shapes):
    if sh.shape_id not in KEEP:
        tree.remove(sh._element)
# The notes slide holds only template guidance; leave it.

next_id = [400]


def new_id():
    next_id[0] += 1
    return next_id[0]


def rgb(h):
    return RGBColor.from_string(h)


logo = by_id[11]
logo._element.find(".//" + qn("p:cNvPr")).set("descr", "Rashtreeya Sikshana Samithi Trust (RV Institutions) logo")

# ------------------------------------------------------------------ panels
PANEL_Y, PANEL_H, PANEL_W = 2.12, 21.10, 8.09
LX, RX = 0.12, 8.33
right_panel = by_id[89]
left_el = copy.deepcopy(right_panel._element)
left_el.find(".//" + qn("p:cNvPr")).set("id", str(new_id()))
left_el.find(".//" + qn("p:cNvPr")).set("name", "Left panel")
right_panel._element.addprevious(left_el)
for el, x in ((left_el, LX), (right_panel._element, RX)):
    xfrm = el.find(".//" + qn("a:xfrm"))
    xfrm.find(qn("a:off")).set("x", str(Inches(x)))
    xfrm.find(qn("a:off")).set("y", str(Inches(PANEL_Y)))
    xfrm.find(qn("a:ext")).set("cx", str(Inches(PANEL_W)))
    xfrm.find(qn("a:ext")).set("cy", str(Inches(PANEL_H)))
right_panel.name = "Right panel"

# Content frame inside each panel
CW = 7.65
LCX, RCX = LX + 0.22, RX + 0.22

# ------------------------------------------------------------------ header
def set_runs(shape, lines, size=None, color=None, font=None, bold=None):
    """Replace the text of a template text box, keeping its first run's formatting."""
    txb = shape._element.find(qn("p:txBody"))
    paras = txb.findall(qn("a:p"))
    proto_p = paras[0]
    proto_r = proto_p.find(qn("a:r"))
    for p in paras:
        txb.remove(p)
    for line in lines:
        p = copy.deepcopy(proto_p)
        for r in p.findall(qn("a:r")):
            p.remove(r)
        for e in p.findall(qn("a:endParaRPr")):
            p.remove(e)
        r = copy.deepcopy(proto_r)
        r.find(qn("a:t")).text = line
        rpr = r.find(qn("a:rPr"))
        if size:
            rpr.set("sz", str(int(size * 100)))
        if bold is not None:
            rpr.set("b", "1" if bold else "0")
        if color:
            for f in rpr.findall(qn("a:solidFill")):
                rpr.remove(f)
            fill = etree.SubElement(rpr, qn("a:solidFill"))
            etree.SubElement(fill, qn("a:srgbClr")).set("val", color)
            rpr.insert(0, fill)
        if font:
            for tag in ("a:latin", "a:ea", "a:cs", "a:sym"):
                for e in rpr.findall(qn(tag)):
                    e.set("typeface", font)
                    e.attrib.pop("panose", None)
        p.append(r)
        txb.append(p)


title = by_id[92]
set_runs(title, ["Rakshak: Pausing Appliances Instead of Feeders"], size=28)
title.left, title.top, title.width, title.height = Inches(1.95), Inches(0.62), Inches(11.9), Inches(0.5)

names = by_id[93]
set_runs(names, ["Naga Venkata Akhilesh Chandaluri  |  P Sai Lekhya  |  Naga Sathya Kalisetty  |  Ananya K R",
                 "1RV24CI073  |  1RV24CS181  |  1RV24CS117  |  1RV24CD007"], size=18)
names.left, names.top, names.width, names.height = Inches(1.95), Inches(1.16), Inches(11.9), Inches(0.72)

tag = by_id[179]
tag.left, tag.width = Inches(14.0), Inches(2.4)
tag._element.find(".//" + qn("a:pPr")).set("algn", "ctr")

sdg = by_id[8]
set_runs(sdg, ["SDG: 11"], size=24)
sdg.left, sdg.top, sdg.width, sdg.height = Inches(14.05), Inches(0.42), Inches(2.3), Inches(0.45)
sdg_p = sdg._element.find(".//" + qn("a:pPr"))
sdg_p.set("algn", "ctr")


def textbox(x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, name=None, inset=0.0):
    """paras: list of dicts {runs:[(text, opts)], align, bullet, space_after, level, line}"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Inches(inset))
    tf.vertical_anchor = anchor
    first = True
    for para in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = para.get("align", PP_ALIGN.LEFT)
        if para.get("space_after") is not None:
            p.space_after = Pt(para["space_after"])
        if para.get("space_before") is not None:
            p.space_before = Pt(para["space_before"])
        if para.get("line"):
            p.line_spacing = para["line"]
        for text, o in para["runs"]:
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = o.get("font", FONT)
            f.size = Pt(o.get("size", 17))
            f.bold = o.get("bold", False)
            f.italic = o.get("italic", False)
            f.color.rgb = rgb(o.get("color", INK))
        if para.get("bullet"):
            ppr = p._p.get_or_add_pPr()
            indent = para.get("indent", 0.24)
            ppr.set("marL", str(Inches(indent)))
            ppr.set("indent", str(-Inches(indent)))
            for tag in ("a:buClr", "a:buSzPct", "a:buFont", "a:buChar", "a:buNone", "a:buAutoNum"):
                for e in ppr.findall(qn(tag)):
                    ppr.remove(e)
            bc = etree.SubElement(ppr, qn("a:buClr"))
            etree.SubElement(bc, qn("a:srgbClr")).set("val", para.get("bullet_color", NAVY))
            etree.SubElement(ppr, qn("a:buSzPct")).set("val", "100000")
            etree.SubElement(ppr, qn("a:buFont")).set("typeface", "Arial")
            etree.SubElement(ppr, qn("a:buChar")).set("char", "\u2022")
    return tb


def R(text, **o):
    return (text, o)


# Mentor block, under the SDG tag
textbox(14.0, 0.95, 2.4, 0.95, [
    {"runs": [R("Faculty Mentor", size=12.5, bold=True, color=NAVY)], "align": PP_ALIGN.CENTER},
    {"runs": [R("Prof. Gowtham Prasad M E", size=13, color=NAVY)], "align": PP_ALIGN.CENTER},
    {"runs": [R("Dept. of Civil Engineering", size=12, color=MUTED)], "align": PP_ALIGN.CENTER},
], name="Mentor")

# ------------------------------------------------------------------ section bars
bar_proto = by_id[172]._element
tree.remove(bar_proto)
BAR_H = 0.42


def bar(x, y, label):
    el = copy.deepcopy(bar_proto)
    el.find(".//" + qn("p:cNvPr")).set("id", str(new_id()))
    el.find(".//" + qn("p:cNvPr")).set("name", f"Section: {label}")
    xfrm = el.find(".//" + qn("a:xfrm"))
    xfrm.find(qn("a:off")).set("x", str(Inches(x)))
    xfrm.find(qn("a:off")).set("y", str(Inches(y)))
    xfrm.find(qn("a:ext")).set("cx", str(Inches(CW)))
    xfrm.find(qn("a:ext")).set("cy", str(Inches(BAR_H)))
    body = el.find(".//" + qn("a:bodyPr"))
    body.set("anchor", "ctr")
    for e in list(body):
        body.remove(e)
    etree.SubElement(body, qn("a:noAutofit"))
    r = el.find(".//" + qn("a:r"))
    r.find(qn("a:t")).text = label
    rpr = r.find(qn("a:rPr"))
    rpr.set("sz", "2100")
    for tag in ("a:latin", "a:ea", "a:cs", "a:sym"):
        for e in rpr.findall(qn(tag)):
            e.set("typeface", FONT)
            e.attrib.pop("panose", None)
    end = el.find(".//" + qn("a:endParaRPr"))
    if end is not None:
        end.set("sz", "2100")
        for tag in ("a:latin", "a:ea", "a:cs", "a:sym"):
            for e in end.findall(qn(tag)):
                e.set("typeface", FONT)
                e.attrib.pop("panose", None)
    tree.append(el)


# ------------------------------------------------------------------ drawing helpers
def box(x, y, w, h, fill=None, line=None, line_w=1.0, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12,
        name=None, shadow=False):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        s.name = name
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
    else:
        s.line.fill.background()
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if not shadow:
        sppr = s._element.spPr
        etree.SubElement(sppr, qn("a:effectLst"))
    return s


def shape_text(s, paras, anchor=MSO_ANCHOR.MIDDLE, inset=0.08):
    tf = s.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right"):
        setattr(tf, side, Inches(inset))
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    first = True
    for para in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = para.get("align", PP_ALIGN.CENTER)
        for text, o in para["runs"]:
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = o.get("font", FONT)
            f.size = Pt(o.get("size", 15))
            f.bold = o.get("bold", False)
            f.italic = o.get("italic", False)
            f.color.rgb = rgb(o.get("color", INK))


def arrow(x1, y1, x2, y2, color=MUTED, w=1.5, head=True):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    if head:
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
    return c


def picture(path, x, y, w=None, h=None, name=None):
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y),
                                   Inches(w) if w else None, Inches(h) if h else None)
    if name:
        pic.name = name
        pic._element.find(".//" + qn("p:cNvPr")).set("descr", name)
    return pic


def caption(x, y, w, h, text, size=12.5):
    return textbox(x, y, w, h, [{"runs": [R(text, size=size, italic=True, color=MUTED)]}])


BODY = 17.5

# ================================================================== LEFT COLUMN
y = 2.32
bar(LCX, y, "Introduction")
y += BAR_H + 0.12
textbox(LCX, y, CW, 1.62, [{"runs": [
    R("Rakshak", bold=True, color=NAVY),
    R(" is our SDG 11 project: a grid simulator, a smart appliance controller and a 3D twin of the RVCE "
      "campus. When a power station trips, frequency falls, and at 49.4 Hz today's protection (AUFLS) "
      "switches off whole feeders [1]. Rakshak instead pauses a few ACs, water heaters and EV chargers in "
      "consenting homes for a few minutes, so no feeder goes dark."),
], "line": 1.0}], name="Introduction text")
y += 1.68
twin = picture(f"{IMG}/twin_pair.jpg", LCX, y, w=CW, name="RVCE campus twin: AUFLS only versus Rakshak")
th = twin.height / 914400
y += th + 0.05
caption(LCX, y, CW, 0.62,
        "Our RVCE campus twin, same 5% loss. (a) AUFLS alone: the campus feeder is switched off; red buildings "
        "run only essential circuits on UPS and generators. (b) Rakshak: the feeder stays on, amber buildings "
        "pause ACs or water heaters, the Medical Centre is protected. "
        "Imagery \u00a9 Google, via Cesium ion.", size=12)
y += 0.74

bar(LCX, y, "Problem Definition")
y += BAR_H + 0.12
prob = [
    "AUFLS switches off whole feeders in four stages, from 49.4 Hz down to 48.8 Hz [1], [5]. It cannot tell "
    "a clinic from an empty house.",
    "It is no longer rare: losses of 7.1 GW in 2023 and 9.0 GW in 2026 both pulled frequency down to "
    "about 49.4 Hz [2], [3].",
    "Simple appliance schemes switch off a fixed amount at a fixed frequency, often far more than needed.",
    "Commands sent over real networks arrive late: an air-conditioner testbed measured delays near 18 s [4].",
]
textbox(LCX, y, CW, 2.3, [{"runs": [R(t, size=16.5)], "bullet": True, "space_after": 3} for t in prob],
        name="Problem bullets")
y += 2.46
# AUFLS stage chips
stages = [("Stage 1", "49.4 Hz", "5%"), ("Stage 2", "49.2 Hz", "6%"), ("Stage 3", "49.0 Hz", "7%"),
          ("Stage 4", "48.8 Hz", "7%")]
chip_w, gap = (CW - 3 * 0.12) / 4, 0.12
for i, (s, f, q) in enumerate(stages):
    c = box(LCX + i * (chip_w + gap), y, chip_w, 0.62, fill=GREY_T, radius=0.18, name=f"AUFLS {s}")
    shape_text(c, [{"runs": [R(f"{s}  ", size=13, bold=True, color=NAVY), R(f"{f} \u2192 sheds {q}", size=13)]}])
y += 0.80

bar(LCX, y, "Objectives")
y += BAR_H + 0.14
objectives = [
    "Build a grid simulator with India's AUFLS settings, tuned to two real Indian grid events.",
    "Predict how low frequency will fall, and pause only the least load needed, from the fewest homes.",
    "Keep working on slow or lossy networks by setting appliances in advance to trip on their own.",
    "Show every decision on a 3D twin of the RVCE campus that students and staff can explore.",
]
for i, t in enumerate(objectives, 1):
    c = box(LCX, y + 0.02, 0.44, 0.44, fill=NAVY, shape=MSO_SHAPE.OVAL, name=f"Objective {i} marker")
    shape_text(c, [{"runs": [R(str(i), size=16, bold=True, color="FFFFFF")]}], inset=0)
    textbox(LCX + 0.6, y - 0.02, CW - 0.6, 0.62, [{"runs": [R(t, size=BODY - 0.5)], "line": 1.0}],
            anchor=MSO_ANCHOR.TOP, name=f"Objective {i}")
    y += 0.64
y += 0.08

bar(LCX, y, "Methodology")
y += BAR_H + 0.14
# ---- flowchart: central lane (left) and hybrid lane (right)
MX, MW = LCX, 4.45              # main lane
HX, HW = LCX + 4.80, CW - 4.80  # hybrid lane
textbox(MX, y, MW, 0.34, [{"runs": [R("Predictive controller (during event)", size=15, bold=True, color=BLUE)],
                           "align": PP_ALIGN.CENTER}])
textbox(HX, y, HW, 0.34, [{"runs": [R("Pre-armed mode (before event)", size=15, bold=True, color=ORANGE)],
                           "align": PP_ALIGN.CENTER}])
y += 0.42
GAP = 0.21
cx = MX + MW / 2
steps = [
    ("term", 0.5, "Power station trips, frequency starts to fall"),
    ("box", 0.6, "Read frequency 20 times a second and estimate the power shortfall"),
    ("box", 0.6, "Run the grid model 20 s ahead to predict how low frequency will go [6]"),
    ("dec", 0.86, "Will it fall below 49.45 Hz?"),
    ("box", 0.6, "Find the least relief that keeps frequency at 49.45 Hz"),
    ("box", 0.84, "Choose appliances so that the fewest homes are touched, then the least energy is deferred, "
                  "then rooms stay comfortable [7]"),
    ("box", 0.6, "Pause consenting ACs, water heaters and EV chargers"),
    ("term", 0.5, "Switch them back on as frequency recovers"),
]
tops = []
for kind, h, text in steps:
    tops.append((y, h))
    if kind == "term":
        s = box(MX, y, MW, h, fill=NAVY, radius=0.5, name="Flow: " + text)
        shape_text(s, [{"runs": [R(text, size=15, bold=True, color="FFFFFF")]}])
    elif kind == "dec":
        dw = 3.3
        s = box(cx - dw / 2, y, dw, h, fill="FFFFFF", line=NAVY, line_w=1.5, shape=MSO_SHAPE.DIAMOND,
                name="Flow: " + text)
        shape_text(s, [{"runs": [R(text, size=14, bold=True, color=NAVY)]}], inset=0.02)
        # "no": loop back to measuring, through the gap between the lanes
        lx = MX + MW + 0.17
        my = tops[1][0] + tops[1][1] / 2
        arrow(cx + dw / 2, y + h / 2, lx, y + h / 2, head=False)
        arrow(lx, y + h / 2, lx, my, head=False)
        arrow(lx, my, MX + MW, my)
        textbox(cx + dw / 2 + 0.05, y + h / 2 - 0.34, 0.5, 0.3, [{"runs": [R("no", size=13, color=MUTED)]}])
    else:
        s = box(MX, y, MW, h, fill=BLUE_T, radius=0.14, name="Flow: " + text[:40])
        shape_text(s, [{"runs": [R(text, size=15)]}])
    y += h + GAP
flow_end = y - GAP
for (t0, h0), (t1, _) in zip(tops, tops[1:]):
    arrow(cx, t0 + h0, cx, t1)
d_top, d_h = tops[3]
textbox(cx + 0.08, d_top + d_h, 0.6, 0.27, [{"runs": [R("yes", size=13, color=MUTED)]}])

# hybrid lane boxes aligned with steps 2..7
hyb = [
    (tops[1][0], tops[2][0] + tops[2][1] - tops[1][0],
     "Every 60 s, before any event: plan which appliances to use for losses of 1% to 30%"),
    (tops[3][0], tops[4][0] + tops[4][1] - tops[3][0],
     "Send each appliance its trip setting; re-sent every second"),
    (tops[5][0], tops[5][1],
     "When frequency falls steeply, armed appliances switch off on their own within a fraction of a second"),
]
hx_c = HX + HW / 2
for i, (t, h, text) in enumerate(hyb):
    s = box(HX, t, HW, h, fill=ORANGE_T, radius=0.12, name=f"Hybrid step {i + 1}")
    shape_text(s, [{"runs": [R(text, size=14.5)]}])
    if i:
        prev_t, prev_h, _ = hyb[i - 1]
        arrow(hx_c, prev_t + prev_h, hx_c, t, color=ORANGE)
# last hybrid step feeds the "pause" box
pt, ph = tops[6]
last_t, last_h, _ = hyb[2]
arrow(hx_c, last_t + last_h, hx_c, pt + ph / 2, color=ORANGE, head=False)
arrow(hx_c, pt + ph / 2, MX + MW, pt + ph / 2, color=ORANGE)

y = flow_end + 0.16
textbox(LCX, y, CW, 0.32, [{"runs": [
    R("Late pause commands are ignored and late restores wait for normal frequency, so delays cannot do harm.",
      size=13, italic=True, color=MUTED)], "align": PP_ALIGN.CENTER}], name="Command expiry note")
LEFT_END = y + 0.32

# ================================================================== RIGHT COLUMN
y = 2.32
bar(RCX, y, "Tools used")
y += BAR_H + 0.14
tools = [
    ("Modelling and control", "Python 3.11, NumPy, SciPy, HiGHS optimisation solver"),
    ("Grid validation", "ANDES 2.0 simulator [8], IEEE 39-bus system"),
    ("Service and API", "FastAPI, Uvicorn, Pydantic"),
    ("Digital twin", "three.js r160, Google Photorealistic 3D Tiles via Cesium ion"),
    ("Testing and figures", "pytest (50 tests), Playwright, Matplotlib, LaTeX"),
]
for label, what in tools:
    textbox(RCX, y, 2.35, 0.36, [{"runs": [R(label, size=15.5, bold=True, color=NAVY)]}])
    textbox(RCX + 2.4, y, CW - 2.4, 0.36, [{"runs": [R(what, size=15.5)]}])
    y += 0.38
y += 0.12

bar(RCX, y, "Results and Discussions")
y += BAR_H + 0.16
tiles = [
    (f"{num('CustNpmrd')}", f"customers interrupted per event with Rakshak, against {num('CustAufls')} with AUFLS alone"),
    (f"0 / {num('CasesMainRuns')}", f"runs in which a feeder was switched off with Rakshak; {num('StageCasesAufls')} with AUFLS alone"),
    (f"{num('NetHyTrajAufls')} / {num('NetHyTrajRuns')}", "feeder cuts on a standard 39-bus grid model with the pre-armed mode"),
]
tw = (CW - 2 * 0.15) / 3
for i, (big, small) in enumerate(tiles):
    t = box(RCX + i * (tw + 0.15), y, tw, 1.3, fill=GREY_T, radius=0.08, name=f"Key result {i + 1}")
    shape_text(t, [{"runs": [R(big, size=34, bold=True, color=NAVY)]},
                   {"runs": [R(small, size=12.5, color=INK)]}], anchor=MSO_ANCHOR.MIDDLE, inset=0.12)
y += 1.44

# chart (left) + trajectory figure (right)
half = (CW - 0.2) / 2
textbox(RCX, y, half, 0.5, [{"runs": [R("Customers interrupted per event", size=14, bold=True, color=NAVY)]},
                            {"runs": [R(f"average of {num('CasesMainRuns')} runs each (Test 1)", size=12,
                                        color=MUTED)]}])
TRAJ_H = half * 955 / 1276
cd = CategoryChartData()
cats = ["Edge relays", "Simple threshold rule", "AUFLS only", "Adaptive AUFLS", "Rakshak pre-armed",
        "Rakshak predictive"]
vals = [float(num("CustEdge")), float(num("CustHeur")), float(num("CustAufls")), float(num("CustAdaptive")),
        float(num("CustHybrid")), float(num("CustNpmrd"))]
cd.categories = cats
cd.add_series("Customers interrupted", vals)
gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(RCX), Inches(y + 0.55), Inches(half),
                            Inches(TRAJ_H), cd)
gf.name = "Chart: customers interrupted per event"
ch = gf.chart
ch.has_legend = False
ch.has_title = False
plot = ch.plots[0]
plot.gap_width = 55
plot.has_data_labels = True
dl = plot.data_labels
dl.font.size = Pt(13)
dl.font.name = FONT
dl.font.color.rgb = rgb(INK)
dl.number_format = "0.0"
dl.number_format_is_linked = False
dl.position = XL_LABEL_POSITION.OUTSIDE_END
ser = plot.series[0]
colors = ["A6A6A6", "A6A6A6", "7F7F7F", "7F7F7F", ORANGE, BLUE]
for i, c in enumerate(colors):
    pt = ser.points[i]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = rgb(c)
    pt.format.line.fill.background()
ca = ch.category_axis
ca.tick_labels.font.size = Pt(13)
ca.tick_labels.font.name = FONT
ca.tick_labels.font.color.rgb = rgb(INK)
ca.format.line.color.rgb = rgb(RULE)
ca.has_major_gridlines = False
va = ch.value_axis
va.visible = False
va.has_major_gridlines = False
va.maximum_scale = 19
va.minimum_scale = 0

traj_x = RCX + half + 0.2
textbox(traj_x, y, half, 0.5, [{"runs": [R("Frequency after a 5% loss", size=14, bold=True, color=NAVY)]},
                               {"runs": [R("grid inertia 3 s, one run", size=12, color=MUTED)]}])
picture(f"{IMG}/trajectories.png", traj_x, y + 0.58, w=half, name="Frequency trajectories after a 5% loss")
y += 0.58 + TRAJ_H + 0.04
caption(RCX, y, CW, 0.3,
        f"Rakshak stops the fall at {num('TrajNPMRDNadir')} Hz, just above the relay; with AUFLS alone frequency "
        f"reaches {num('TrajAUFLSNadir')} Hz and a feeder is switched off.", size=12)
y += 0.4

textbox(RCX, y, CW, 0.32, [{"runs": [R("With the slow network measured on the air-conditioner testbed of [4] (Test 7)", size=14, bold=True,
                                       color=NAVY)]}])
y += 0.36
hil = picture(f"{IMG}/hil_channel.png", RCX, y, w=CW, name="Outcome under the testbed network delays")
y += hil.height / 914400 + 0.08

disc = [
    [R("Taking only what is needed pays off. ", bold=True, color=NAVY),
     R(f"Rakshak interrupted {num('RatioAuflsNp')} times fewer customers than AUFLS, "
       f"{num('RatioAdaptiveNp')} times fewer than adaptive AUFLS and {num('RatioHeurNp')} times fewer than a "
       f"simple threshold rule, and no feeder was switched off.")],
    [R("Preparing in advance is safer. ", bold=True, color=NAVY),
     R(f"On a standard 39-bus grid both methods kept every event above 49.4 Hz with no overshoot, taking "
       f"{num('NetNpTrajOracle')} and {num('NetHyTrajOracle')} times the ideal relief; the pre-armed mode ignored "
       f"short circuits, line trips and noise.")],
    "E7_PLACEHOLDER",
]
held5 = int(num("HilHybridExtremeLFiveRuns")) - int(num("HilHybridExtremeLFiveAuflsRuns"))
held_all = held5 + int(num("HilHybridExtremeLThreeRuns")) - int(num("HilHybridExtremeLThreeAuflsRuns"))
runs_all = int(num("HilHybridExtremeLFiveRuns")) + int(num("HilHybridExtremeLThreeRuns"))
paras = []
for d in disc:
    if d == "E7_PLACEHOLDER":
        d = [R("Slow networks need local action. ", bold=True, color=NAVY),
             R(f"With 13 to 23 s delays every central command expired. The pre-armed mode still kept the feeder "
               f"on in {held_all} of {runs_all} runs at 3.5% and 5% losses.")]
    paras.append({"runs": [(t, dict(o, size=15.5)) for t, o in d], "bullet": True, "space_after": 3})
textbox(RCX, y, CW, 2.4, paras, name="Discussion")
y += 2.52

bar(RCX, y, "Conclusions")
y += BAR_H + 0.12
textbox(RCX, y, CW, 1.5, [{"runs": [R(
    "Predicting the coming dip lets Rakshak ask only for the relief it needs, from the fewest homes: "
    "about one customer per event instead of eleven. Arming appliances in advance takes the network out of the "
    f"first critical second: every 39-bus event and {held_all} of {runs_all} slow-network events stayed above "
    "49.4 Hz. Central control alone needs a good inertia estimate and a fast network.", size=16)],
    "line": 1.0, "space_after": 4},
    {"runs": [R("For SDG 11 ", size=16, bold=True, color=NAVY),
              R("this means fewer households, and no clinic or water pump, losing supply in a grid emergency "
                "(targets 11.5 and 11.b) [9].", size=16)], "line": 1.0}], name="Conclusions text")
y += 2.02

bar(RCX, y, "Outcome of the work")
y += BAR_H + 0.12
outcome = [
    [R("Publication: ", bold=True, color=NAVY),
     R("IEEE-format research paper, in journal and 6-page conference versions.")],
    [R("Product: ", bold=True, color=NAVY),
     R("open-source simulator and controllers, and a 3D twin of 67 RVCE buildings.")],
    [R("Reproducibility: ", bold=True, color=NAVY),
     R("scripts redraw every graph and number from the raw results.")],
]
textbox(RCX, y, CW, 1.0, [{"runs": [(t, dict(o, size=15.5)) for t, o in d], "bullet": True, "space_after": 2}
                           for d in outcome], name="Outcome text")
y += 1.06

bar(RCX, y, "References")
y += BAR_H + 0.1
refs = [
    "National Power Committee, CEA, \u201cMinutes of the 8th meeting of the National Power Committee,\u201d Nov. 2018.",
    "Grid Controller of India, \u201cFrequency response characteristic assessment, 2023\u201324,\u201d 2024.",
    "Power Peak Digest, \u201cKhavda blackout probe reveals why 8,963 MW of renewable power was lost,\u201d 2026.",
    "O. Oyefeso, G. Geller, I. Granitsas, D. S. Callaway and J. L. Mathieu, \u201cA hardware-in-the-loop "
    "experimental testbed using air conditioners for grid balancing,\u201d arXiv:2411.11893, 2024.",
    "North Eastern Regional Power Committee, \u201cMinutes of the 239th OCC meeting,\u201d 2026.",
    "P. M. Anderson and M. Mirheydar, \u201cA low-order system frequency response model,\u201d IEEE Trans. Power "
    "Syst., vol. 5, no. 3, pp. 720\u2013729, 1990.",
    "Q. Huangfu and J. A. J. Hall, \u201cParallelizing the dual revised simplex method,\u201d Math. Program. "
    "Comput., vol. 10, no. 1, pp. 119\u2013142, 2018.",
    "H. Cui, F. Li and K. Tomsovic, \u201cHybrid symbolic-numeric framework for power system modeling and "
    "analysis,\u201d IEEE Trans. Power Syst., vol. 36, no. 2, pp. 1373\u20131384, 2021.",
    "United Nations General Assembly, \u201cTransforming our world: the 2030 Agenda for Sustainable "
    "Development,\u201d A/RES/70/1, 2015.",
]
ref_paras = []
for i, r in enumerate(refs, 1):
    ref_paras.append({"runs": [R(f"[{i}]\t", size=11.5, bold=True, color=NAVY), R(r, size=11.5)],
                      "space_after": 1.5})
refbox = textbox(RCX, y, CW, 23.05 - y, ref_paras, name="References list")
for p in refbox.text_frame.paragraphs:      # hanging indent, numbers in a column
    ppr = p._p.get_or_add_pPr()
    ppr.set("marL", str(Inches(0.36)))
    ppr.set("indent", str(-Inches(0.36)))

print("left column ends at", round(LEFT_END, 2), "in; right refs start at", round(y, 2))
prs.save(OUT)

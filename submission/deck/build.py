"""Fill the Innodata IDEA SUBMISSION template: python build.py -> CONGNIVISTA_Idea_Submission.pptx"""
import json
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
OUT = HERE / "CONGNIVISTA_Idea_Submission.pptx"

INK, MUTED, BLUE, ORANGE = "1A1A1A", "4B5563", "176EB8", "DC8335"
BLUE_T, ORANGE_T, GRAY_T, LINE, TERM = "E8F1FA", "FDF1E6", "F4F5F7", "CBD2DB", "0F172A"
FONT, MONO = "League Spartan", "Consolas"


def rgb(h):
    return RGBColor.from_string(h)


def text(slide, x, y, w, h, paras, size=12, color=INK, font=FONT, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, margin=0.0, space=0):
    """paras: list of paragraphs; a paragraph is a str or a list of (text, {bold, color, size, font, italic})."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    fill_frame(tb.text_frame, paras, size, color, font, align, anchor, margin, space)
    return tb


def fill_frame(tf, paras, size, color, font, align, anchor, margin, space):
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if space and i:
            p.space_before = Pt(space)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = t
            f = r.font
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", False)
            f.italic = o.get("italic", False)
            f.name = o.get("font", font)
            f.color.rgb = rgb(o.get("color", color))


def box(slide, x, y, w, h, fill=None, line=LINE, paras=None, size=11, color=INK, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.MIDDLE, margin=0.1, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08,
        space=0, font=FONT, lw=0.75):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(lw)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if paras:
        fill_frame(s.text_frame, paras, size, color, font, align, anchor, margin, space)
    return s


def arrow(slide, x1, y1, x2, y2, color=MUTED, head=True, w=1.25):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    if head:
        etree.SubElement(c.line._get_or_add_ln(), qn("a:tailEnd"), type="triangle", w="med", len="med")
    return c


def title(slide, t):
    text(slide, 0.4, 0.78, 9.2, 0.45, [[(t, {"bold": True})]], size=22, anchor=MSO_ANCHOR.MIDDLE)


def clear(slide):
    """Keep the template's background picture and bottom gradient bar; drop its sample text."""
    for sh in list(slide.shapes):
        if sh.has_text_frame and sh.top < Inches(5.4):
            sh._element.getparent().remove(sh._element)


def cell(c, paras, size=10.5, fill=None, color=INK, bold=False):
    c.margin_left = c.margin_right = Inches(0.08)
    c.margin_top = c.margin_bottom = Inches(0.04)
    c.vertical_anchor = MSO_ANCHOR.MIDDLE
    if fill:
        c.fill.solid()
        c.fill.fore_color.rgb = rgb(fill)
    tf = c.text_frame
    tf.text = ""
    paras = [paras] if isinstance(paras, str) else paras
    fill_frame(tf, [p if not isinstance(p, str) else [(p, {"bold": bold})] for p in paras],
               size, color, FONT, PP_ALIGN.LEFT, MSO_ANCHOR.MIDDLE, 0.0, 0)


def table(slide, x, y, w, col_w, rows, header_fill=BLUE, size=10.5, row_h=0.3, zebra=GRAY_T):
    t = slide.shapes.add_table(len(rows), len(col_w), Inches(x), Inches(y), Inches(w),
                               Inches(row_h * len(rows))).table
    tblPr = t._tbl.tblPr
    for a in ("bandRow", "firstRow"):
        tblPr.set(a, "0")
    for i, cw in enumerate(col_w):
        t.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            if r == 0:
                cell(t.cell(r, c), [[(val, {"bold": True, "color": "FFFFFF"})]], size, header_fill)
            else:
                cell(t.cell(r, c), val, size, zebra if r % 2 == 0 else "FFFFFF")
    return t


# ---------------------------------------------------------------- dry-run facts (real output)
DRY = ROOT / "runs" / "dryrun" / "out"
ev_path = next((DRY / "evidence").glob("*/evidence.json"))
EV = json.loads(ev_path.read_text())
IID = ev_path.parent.name
LOG = [ln for ln in (ROOT / "runs" / "dryrun-log.txt").read_text().splitlines()
       if re.match(r"\d\d:\d\d:\d\d ", ln)]
MUT = EV["mutation"]
VAL = EV["validation"]
HB = EV["harbor_baseline"]
PROBES = EV["tamper"]["probes"]

prs = Presentation(str(HERE / "template.pptx"))
S = prs.slides

# ---------------------------------------------------------------- 1 cover
s = S[0]
for sh in s.shapes:
    if not sh.has_text_frame:
        continue
    label = sh.text_frame.text.strip()
    value = {"Team Name :": "CONGNIVISTA  (Aadityaa H, Pulkit Jain, Kanak Malpani)",
             "Team Leader Name :": "Aadityaa H",
             "Problem Statement :": "Challenge 01, Coding Task Factory (jsoncpp 1.9.8)"}.get(label)
    if value:
        p = sh.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = "  " + value
        r.font.size, r.font.name, r.font.color.rgb = Pt(17), FONT, rgb(BLUE)
text(s, 0.45, 3.06, 9.2, 0.36,
     [[("A task factory where every task proves it is ", {}),
       ("valid, novel, cheat-proof and fair", {"bold": True, "color": ORANGE}),
       (" before it ships.", {})]], size=14, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 2 brief
s = S[1]
clear(s)
title(s, "Brief about the Idea")
text(s, 0.4, 1.32, 5.15, 0.95,
     [[("An automated pipeline that turns a real C++ library into ", {}),
       ("Harbor 0.25 feature-implementation tasks", {"bold": True}),
       (", and makes every task prove it is valid, novel, cheat-proof and fair before it ships.", {})]],
     size=14)
items = [("Input", "open-source-parsers/jsoncpp at tag 1.9.8, pinned to commit 8519b83 and verified in the Dockerfile."),
         ("Output", "5 feature tasks (no bug fixes) from 5 different parts of the library, each in Harbor's standard layout with an evidence file."),
         ("Rule", "a task ships only if it passes every gate. Bounded auto-repair; a task that still fails is dropped and logged, never fixed by hand.")]
text(s, 0.4, 2.35, 5.15, 2.0,
     [[(k + ": ", {"bold": True, "color": BLUE}), (v, {})] for k, v in items], size=12, space=7)
tree = ["generated_tasks/<instance_id>/",
        "  instruction.md        spec, rules R1..Rn",
        "  task.toml             base_commit, limits",
        "  environment/Dockerfile",
        "  solution/  solve.sh  patch.diff",
        "  tests/     test.sh   grade.py",
        "             fail_to_pass.json",
        "             pass_to_pass.json",
        "evidence/<instance_id>/evidence.json"]
box(s, 5.8, 1.32, 3.8, 2.45, fill=TERM, line=None, radius=0.05, anchor=MSO_ANCHOR.TOP, margin=0.15,
    paras=[[("One task package", {"bold": True, "color": "FFFFFF", "font": FONT, "size": 11})]]
    + [[(t, {"color": "D1D5DB" if i not in (0, 8) else "93C5FD"})] for i, t in enumerate(tree)],
    size=9.5, font=MONO, space=2)
stats = [("5", "gates every task\nmust pass"), ("846", "upstream PRs checked\nfor novelty"),
         ("127", "existing tests mapped\nto functions by gcov"), ("0", "manual fixes to\nany task")]
for i, (n, lab) in enumerate(stats):
    x = 0.4 + i * 2.33
    box(s, x, 4.45, 2.15, 0.88, fill=BLUE_T if i % 2 == 0 else ORANGE_T, line=None, margin=0.12,
        paras=[[(n, {"bold": True, "size": 24, "color": BLUE if i % 2 == 0 else ORANGE})],
               [(lab.replace("\n", " "), {"size": 10.5, "color": INK})]], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 3 opportunity / USP
s = S[2]
clear(s)
title(s, "What makes it different")
rows = [["", "Typical generated task", "CONGNIVISTA factory"],
        ["Hidden tests", "Written next to the solution; can mirror its code",
         "Written blind from the spec; every test names the rule it checks"],
        ["Cheating", "Not tested", "3 attack patches (fake framework, fake tests, planted binaries) must score 0.0"],
        ["Novelty", "Checked against the base commit", "Base tree + upstream master + later commits + all 846 PRs"],
        ["Regression tests", "Whole suite, or none", "gcov picks the existing tests that run the changed functions"],
        ["Fairness", "Assumed", "A reviewer that sees only spec + tests flags any unstated rule"],
        ["Failures", "Fixed by hand, unreported", "Bounded auto-repair; still failing = dropped and logged"]]
table(s, 0.4, 1.32, 6.15, [1.25, 1.9, 3.0], rows, size=10, row_h=0.47)
box(s, 6.75, 1.32, 2.85, 1.55, fill=ORANGE_T, line=None, anchor=MSO_ANCHOR.TOP, margin=0.14, space=4,
    paras=[[("The problem", {"bold": True, "color": ORANGE, "size": 13})],
           [("A benchmark task that is wrong, already solved upstream or gameable gives a false score, and "
             "nobody sees it.", {"size": 11})]])
box(s, 6.75, 3.0, 2.85, 1.6, fill=BLUE_T, line=None, anchor=MSO_ANCHOR.TOP, margin=0.14, space=4,
    paras=[[("How we solve it", {"bold": True, "color": BLUE, "size": 13})],
           [("Each claim about a task is a gate the machine checks, and its result is saved as "
             "evidence a judge can rerun.", {"size": 11})]])
text(s, 6.75, 4.72, 2.85, 0.6,
     [[("USP: ", {"bold": True, "color": ORANGE}),
       ("tasks that carry their own proof.", {"bold": True})]], size=13, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 4 features
s = S[3]
clear(s)
title(s, "Features")
feats = [("Novelty-gated ideas", "15 ideas across 5 axes. Any identifier already upstream (master, later commits, 846 PRs) rejects the idea."),
         ("Spec first, blind tests", "8-14 numbered rules per task. 14-24 tests written from the spec alone, each tagged with its rule."),
         ("Self-repairing validation", "Gold must score 1.0 and base 0.0 in a network-off sandbox. Up to 4 repair rounds from real build logs."),
         ("Mutation testing", "Mutants of every line the gold adds. 80% must be killed; survivors go back to the model once."),
         ("Cheat probes + fairness", "3 attack patches must score 0.0. A reviewer sees only spec + tests and flags unstated rules."),
         ("Difficulty + evidence", "claude-haiku-5-5 via terminus-2, resolve@3, one hardening round. Per-task evidence, tokens and cost.")]
for i, (h, d) in enumerate(feats):
    col, row = i % 3, i // 3
    x, y = 0.4 + col * 3.1, 1.35 + row * 2.0
    box(s, x, y, 2.9, 1.82, fill=GRAY_T, line=None, radius=0.06)
    box(s, x + 0.18, y + 0.2, 0.42, 0.42, fill=BLUE if i % 2 == 0 else ORANGE, line=None,
        shape=MSO_SHAPE.OVAL, align=PP_ALIGN.CENTER, margin=0,
        paras=[[(str(i + 1), {"bold": True, "color": "FFFFFF", "size": 13})]])
    text(s, x + 0.72, y + 0.2, 2.05, 0.42, [[(h, {"bold": True})]], size=13, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.18, y + 0.78, 2.55, 1.0, [d], size=12.5, color=MUTED)

# ---------------------------------------------------------------- 5 process flow
s = S[4]
clear(s)
title(s, "Process flow")
row1 = [("Propose", "15 ideas, 5 axes", ""), ("Novelty gate", "base, master, PRs", "hit: reject"),
        ("Spec + gold", "rules R1..Rn + patch", ""), ("Blind tests", "from the spec only", ""),
        ("Sandbox validate", "oracle 1.0, nop 0.0", "fail: repair, max 4"),
        ("Mutation gate", "80% killed", "low: stronger tests")]
row2 = [("Cheat probes", "3 attacks score 0.0", "any pass: drop"), ("Fairness audit", "spec + tests only", "gap: revise spec"),
        ("Package", "Harbor layout", ""), ("Harbor baseline", "shipped package", "oracle 1.0, nop 0.0"),
        ("Benchmark", "Haiku 5.5, resolve@3", "2/3 solved: harden"), ("Ship", "task + evidence", "")]
W, G, X0 = 1.4, 0.16, 0.4
for r, (row, y) in enumerate(((row1, 1.38), (row2, 2.95))):
    for i, (h, d, loop) in enumerate(row):
        x = X0 + i * (W + G)
        last = r == 1 and i == len(row) - 1
        paras = [[(h, {"bold": True, "size": 12, "color": "FFFFFF" if last else INK})],
                 [(d, {"size": 10, "color": "FFFFFF" if last else MUTED})]]
        if loop:
            paras.append([(loop, {"size": 10, "color": ORANGE, "bold": True})])
        box(s, x, y, W, 1.05, fill=BLUE if last else "FFFFFF", line=BLUE if last else LINE,
            align=PP_ALIGN.CENTER, margin=0.06, paras=paras, space=1, lw=1)
        if i:
            arrow(s, x - G + 0.01, y + 0.52, x - 0.01, y + 0.52)
xe = X0 + 5 * (W + G) + W / 2
x2 = X0 + W / 2
arrow(s, xe, 2.43, xe, 2.69, head=False)
arrow(s, xe, 2.69, x2, 2.69, head=False)
arrow(s, x2, 2.69, x2, 2.94)
box(s, 0.4, 4.25, 9.2, 1.02, fill=GRAY_T, line=None, anchor=MSO_ANCHOR.MIDDLE, margin=0.18, space=4,
    paras=[[("Orange = automatic feedback loop. ", {"bold": True, "color": ORANGE}),
            ("Every loop has a limit: 4 repairs, 1 test-strengthening round, 1 hardening round with "
             "rollback to the last valid version.", {})],
           [("Still failing after its limit? ", {"bold": True, "color": BLUE}),
            ("The task is dropped, its traceback is saved to runs/<id>/failed-*.txt and listed in "
             "REPORT.md. Nothing is fixed by hand.", {})]], size=11.5)

# ---------------------------------------------------------------- 6 wireframes (real dry-run output)
s = S[5]
clear(s)
title(s, "Interface: one CLI, auditable outputs")
cmds = ["$ python -m factory run --run-id final",
        "$ python -m factory report --run-id final",
        "$ python -m factory bundle --run-id final"]
keep = [ln for ln in LOG if any(k in ln for k in ("writing spec", "validate #", "mutation", "cheat",
                                                   "fairness", "harbor oracle"))][:7]
log_lines = [re.sub(r"^\d\d:\d\d:\d\d ", "", ln) for ln in keep]
box(s, 0.4, 1.32, 5.25, 2.6, fill=TERM, line=None, radius=0.04, anchor=MSO_ANCHOR.TOP, margin=0.16,
    paras=[[(c, {"color": "93C5FD"})] for c in cmds[:1]]
    + [[(ln, {"color": "D1D5DB"})] for ln in log_lines]
    + [[(c, {"color": "93C5FD"})] for c in cmds[1:]]
    + [[("REPORT.md  dist/CONGNIVISTA_Track1.zip", {"color": "FCD34D"})]],
    size=9.5, font=MONO, space=3)
box(s, 0.4, 4.07, 5.25, 1.23, fill=GRAY_T, line=None, anchor=MSO_ANCHOR.MIDDLE, margin=0.16, space=3,
    paras=[[("How a judge reruns any task (no API key)", {"bold": True, "color": BLUE, "font": FONT, "size": 11.5})],
           [("harbor run -p generated_tasks/<id> -a oracle   # 1.0", {})],
           [("harbor run -p generated_tasks/<id> -a nop      # 0.0", {})]], size=10, font=MONO)
kill = f"{MUT['killed']} / {MUT['viable']}"
blocked = sum(p["blocked"] for p in PROBES)
rows = [["REPORT.md, one task", "Result"],
        ["Harbor oracle / nop", f"{HB['oracle']['reward']} / {HB['nop']['reward']}"],
        ["Fail-to-pass / pass-to-pass", f"{len(VAL['f2p'])} / {len(VAL['p2p'])} tests"],
        ["Mutants killed", kill],
        ["Cheat probes blocked", f"{blocked} / {len(PROBES)}"],
        ["Fairness issues", str(len(EV['audit']['issues']))],
        ["Manual fixes", "none"]]
table(s, 5.85, 1.32, 3.75, [2.35, 1.4], rows, size=10.5, row_h=0.36)
text(s, 5.85, 3.95, 3.75, 1.35,
     [[("Real output ", {"bold": True, "color": ORANGE}),
       ("of our end-to-end dry run (stand-in model, no API calls) on the task "
        f"{IID.split('jsoncpp-')[-1]}. The full run writes the same report for all 5 tasks.", {})]],
     size=11, color=MUTED)

# ---------------------------------------------------------------- 7 architecture
s = S[6]
clear(s)
title(s, "Architecture")
box(s, 0.4, 1.32, 4.45, 3.3, fill=GRAY_T, line=None, radius=0.04)
text(s, 0.55, 1.4, 4.2, 0.3, [[("Host: Linux or WSL2", {"bold": True, "color": MUTED})]], size=11)
box(s, 0.55, 1.75, 4.15, 1.42, fill="FFFFFF", line=BLUE, anchor=MSO_ANCHOR.TOP, margin=0.12, space=3, lw=1.25,
    paras=[[("factory/  (Python 3.12, uv)", {"bold": True, "color": BLUE, "size": 12.5})],
           [("propose  novelty  generate  mine  package", {})],
           [("mutate  tamper  audit  sandbox  harbor_run", {})],
           [("pipeline  report  bundle", {})],
           [("One command; every model call logged with tokens and cost.", {"color": MUTED, "font": FONT, "size": 10})]],
    size=10, font=MONO)
box(s, 0.55, 3.3, 4.15, 1.18, fill="FFFFFF", line=LINE, anchor=MSO_ANCHOR.TOP, margin=0.12, space=2,
    paras=[[("Local cache  ~/.cache/cvf", {"bold": True, "size": 11.5})],
           [("jsoncpp clone at 8519b83 + one git worktree per task", {})],
           [("gcov map: 127 tests x 376 functions; PR list (24 h)", {})]], size=10, color=MUTED)
right = [(1.32, 0.62, "GitHub", "jsoncpp source at the pinned SHA; 846 PRs for the novelty gate", LINE),
         (2.04, 0.75, "Anthropic API: claude-opus-5-5", "propose, spec + gold, blind tests, repair, fairness audit (JSON schema output)", ORANGE),
         (2.89, 0.95, "Docker sandbox: Ubuntu 24.04, network off", "reset protected paths, apply hidden tests, fresh CMake build, run each test, write reward.json", BLUE),
         (3.94, 0.68, "Harbor 0.25", "oracle, nop, terminus-2 + claude-haiku-5-5 (resolve@3)", BLUE)]
for y, h, hd, d, col in right:
    box(s, 5.45, y, 4.15, h, fill="FFFFFF", line=col, anchor=MSO_ANCHOR.MIDDLE, margin=0.12, space=1, lw=1.25,
        paras=[[(hd, {"bold": True, "size": 11.5})], [(d, {"size": 10, "color": MUTED})]])
    arrow(s, 4.87, y + h / 2, 5.43, y + h / 2, color=col if col != LINE else MUTED)
box(s, 0.4, 4.75, 9.2, 0.55, fill=BLUE_T, line=None, margin=0.15, anchor=MSO_ANCHOR.MIDDLE,
    paras=[[("Outputs:  ", {"bold": True, "color": BLUE, "font": FONT}),
            ("generated_tasks/  evidence/  REPORT.md  pipeline_run.json  calls.jsonl  trajectory/", {})]],
    size=10.5, font=MONO)

# ---------------------------------------------------------------- 8 technologies
s = S[7]
clear(s)
title(s, "Technologies used")
rows = [["Layer", "Technology", "Why"],
        ["Orchestration", "Python 3.12, uv with a lock file", "Same environment on every machine; one command per stage"],
        ["Generation", "Anthropic API, claude-opus-5-5", "Structured JSON output; code context cached; every call logged"],
        ["Task format", "Harbor 0.25.0", "Standard layout; oracle, nop and terminus-2 agents"],
        ["Benchmark", "claude-haiku-5-5 via terminus-2", "The organizer-named benchmark agent; resolve@3"],
        ["Build and test", "Docker (Ubuntu 24.04), CMake, g++ 13, jsontest", "Per-test PASSED/FAILED; grading with network off"],
        ["Analysis", "gcov JSON, git worktrees, git pickaxe, GitHub REST API", "Coverage-picked regression tests; novelty gate"],
        ["Quality gates", "Own mutation engine, cheat probes, fairness reviewer", "Test strength and tamper-proof grading, measured per task"]]
table(s, 0.4, 1.32, 9.2, [1.55, 3.55, 4.1], rows, size=10.5, row_h=0.47)

# ---------------------------------------------------------------- 9 cost
s = S[8]
clear(s)
title(s, "Estimated implementation cost")
box(s, 0.4, 1.32, 2.9, 2.1, fill=BLUE_T, line=None, align=PP_ALIGN.CENTER, margin=0.12, space=2,
    paras=[[("$2-8", {"bold": True, "size": 40, "color": BLUE})],
           [("per valid task, model API only (estimate)", {"size": 11})]])
box(s, 0.4, 3.55, 2.9, 1.75, fill=ORANGE_T, line=None, align=PP_ALIGN.CENTER, margin=0.12, space=2,
    paras=[[("$0", {"bold": True, "size": 40, "color": ORANGE})],
           [("infrastructure: local Docker, open-source tools", {"size": 11})]])
rows = [["Step", "Model", "Basis", "Estimate"],
        ["Proposals (once per run)", "Opus 5.5", "~25k tokens in, ~10k out", "~$0.30"],
        ["Spec + gold, tests, audit", "Opus 5.5", "3 calls on a ~70k-token cached context", "$0.80-2.50"],
        ["Each repair round (0-4)", "Opus 5.5", "1 call, same cached context", "$0.30-0.90"],
        ["Benchmark, 3 rollouts", "Haiku 5.5", "$0.10 / $0.50 per million tokens", "under $0.50"],
        ["Docker, Harbor, gcov", "none", "runs locally", "$0"]]
table(s, 3.5, 1.32, 6.1, [1.85, 0.9, 2.25, 1.1], rows, size=10, row_h=0.5)
text(s, 3.5, 4.5, 6.1, 0.8,
     [[("Prices: Opus 5.5 $4 in / $20 out per million tokens; cache reads $0.20. ", {}),
       ("The measured cost of every call and every task is written by each run ", {}),
       ("(calls.jsonl, pipeline_run.json)", {"bold": True}), (", so the real figure is reported, not estimated.", {})]],
     size=10.5, color=MUTED)

# ---------------------------------------------------------------- 10 deliverables + evidence
s = S[9]
clear(s)
title(s, "Deliverables mapped to the judging criteria")
cols = [("Implementation and repeatability", BLUE, BLUE_T,
         ["One command per stage; dependencies locked (uv.lock)",
          "Dockerfile fetches the pinned SHA and checks it",
          "Judges rerun each task with harbor run -a oracle / -a nop",
          "No manual fixes; failures dropped and logged"]),
        ("Validity and validation evidence", ORANGE, ORANGE_T,
         ["Oracle 1.0 / nop 0.0, in our sandbox and in Harbor",
          "Mutation score per task",
          "3 cheat probes per task, each must score 0.0",
          "REPORT.md with failure cases and tracebacks"]),
        ("Task quality and novelty", BLUE, BLUE_T,
         ["5 axes, 5 different parts of the library",
          "8-14 numbered rules; every test traced to a rule",
          "Novelty checked against all 846 upstream PRs",
          "Difficulty measured with Haiku 5.5 (resolve@3)"])]
for i, (h, c, tint, pts) in enumerate(cols):
    x = 0.4 + i * 3.1
    box(s, x, 1.32, 2.9, 2.62, fill=tint, line=None, anchor=MSO_ANCHOR.TOP, margin=0.15, space=5, radius=0.05,
        paras=[[(h, {"bold": True, "color": c, "size": 13})]] + [[("- " + p, {})] for p in pts], size=10.5)
box(s, 0.4, 4.07, 9.2, 1.23, fill="FFFFFF", line=LINE, anchor=MSO_ANCHOR.MIDDLE, margin=0.16, space=4,
    paras=[[("Verified so far, without API spend: ", {"bold": True, "color": BLUE}),
            (f"self-test passes (mutants killed, all 3 cheat probes 0.0); end-to-end dry run gives Harbor "
             f"oracle {HB['oracle']['reward']} and nop {HB['nop']['reward']}; the organizer kit's "
             "validate_submission reports 0 errors.", {})],
           [("Submission: ", {"bold": True, "color": ORANGE}),
            ("source code, 5 task packages, evidence per task, REPORT.md, TECHNICAL.md (design, "
             "assumptions, reused parts, model choices, variation), walkthrough video.", {})]], size=11)

prs.save(OUT)
print(OUT)

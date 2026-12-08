"""Build docs/submission/TrustChain-AI.pptx from the screenshots and the recorded results.

Usage, from the repository root (python-pptx is run on demand and is not a project dependency):
    uv run --no-project --with python-pptx python scripts/build_deck.py
Every number on the slides comes from a record in docs/; change it there first.
"""
import re
from pathlib import Path

from pptx import Presentation
from pptx.enum.dml import MSO_LINE
from pptx.enum.dml import MSO_THEME_COLOR as T
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "submission" / "screenshots"
OUT = ROOT / "docs" / "submission" / "TrustChain-AI.pptx"

INK, WHITE, PAPER = T.TEXT_1, T.BACKGROUND_1, T.BACKGROUND_2
BLUE, GREEN, AMBER, RED, GREY, LINE = (T.ACCENT_1, T.ACCENT_2, T.ACCENT_3, T.ACCENT_4, T.ACCENT_5, T.ACCENT_6)
SCHEME = {"dk1": "19202C", "lt1": "FFFFFF", "dk2": "19202C", "lt2": "E9EDE8", "accent1": "2447C8",
          "accent2": "1F6B45", "accent3": "8A5A00", "accent4": "A3262E", "accent5": "505968",
          "accent6": "C5CCC6", "hlink": "2447C8", "folHlink": "505968"}


def apply_theme(prs):
    """Write the palette and fonts into the theme so the deck can be restyled in one place."""
    master = prs.slide_master.part
    part = next(r.target_part for r in master.rels.values() if r.reltype.endswith("/theme"))
    xml = part.blob.decode("utf-8")
    for name, hex_value in SCHEME.items():
        xml = re.sub(rf"<a:{name}>.*?</a:{name}>", f'<a:{name}><a:srgbClr val="{hex_value}"/></a:{name}>',
                     xml, flags=re.S)
    for tag, face in (("majorFont", "Cambria"), ("minorFont", "Calibri")):
        xml = re.sub(rf'(<a:{tag}>\s*<a:latin typeface=")[^"]*("[^>]*>)', rf"\g<1>{face}\g<2>", xml)
    part._blob = xml.encode("utf-8")


def color(fill_or_font_color, theme):
    fill_or_font_color.theme_color = theme


def text(slide, x, y, w, h, content, size=16, col=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, line in enumerate(content if isinstance(content, list) else [content]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(10)
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold = Pt(size), bold
        color(r.font.color, col)
    return box


def card(slide, x, y, w, h, fill=PAPER, line=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.shadow.inherit = False
    s.fill.solid()
    color(s.fill.fore_color, fill)
    if line is None:
        s.line.fill.background()
    else:
        color(s.line.color, line)
        s.line.width = Pt(1.5)
    return s


def arrow(slide, x1, y1, x2, y2, col=GREY, dashed=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    color(c.line.color, col)
    c.line.width = Pt(2)
    ln = c.line._get_or_add_ln()
    if dashed:
        dash = ln.makeelement(qn("a:prstDash"), {"val": "dash"})
        ln.append(dash)
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle"}))


def shot(slide, name, x, y, w=None, h=None, crop=None, alt=""):
    """Place a screenshot. crop is (left, top, right, bottom) in source pixels; w or h keeps the aspect."""
    pic = slide.shapes.add_picture(str(SHOTS / name), Inches(x), Inches(y))
    pw, ph = pic.image.size
    left, top, right, bottom = crop or (0, 0, pw, ph)
    pic.crop_left, pic.crop_top = left / pw, top / ph
    pic.crop_right, pic.crop_bottom = 1 - right / pw, 1 - bottom / ph
    ratio = (right - left) / (bottom - top)
    width = w if w is not None else h * ratio
    pic.width, pic.height = Inches(width), Inches(width / ratio)
    color(pic.line.color, LINE)
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def new_slide(prs, title, notes, dark=False):
    slide = prs.slides.add_slide(prs.slide_layouts[5])  # "Title Only"
    bg = slide.background.fill
    bg.solid()
    color(bg.fore_color, INK if dark else WHITE)
    t = slide.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.6), Inches(0.4), Inches(12.1), Inches(0.9)
    t.text = title
    tf = t.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    p.runs[0].font.size, p.runs[0].font.bold = Pt(34), True
    color(p.runs[0].font.color, WHITE if dark else INK)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def points(slide, x, y, w, items, gap=1.25):
    """Heading and one supporting line per item."""
    for i, (head, body, col) in enumerate(items):
        top = y + i * gap
        card(slide, x, top + 0.07, 0.22, 0.22, fill=col, shape=MSO_SHAPE.OVAL)
        text(slide, x + 0.4, top, w - 0.4, 0.4, head, size=19, bold=True)
        text(slide, x + 0.4, top + 0.42, w - 0.4, gap - 0.45, body, size=15, col=GREY)


def build() -> None:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    apply_theme(prs)

    s = new_slide(prs, "TrustChain AI", "Prototype on synthetic data. Outcomes are simulated.", dark=True)
    s.shapes.title.top = Inches(1.7)
    s.shapes.title.text_frame.paragraphs[0].runs[0].font.size = Pt(60)
    text(s, 0.6, 2.85, 11, 0.7, "Every decision keeps its receipts", size=28, col=PAPER)
    text(s, 0.6, 3.75, 11, 0.9, "A self-auditing decision engine, shown on loan applications", size=18, col=LINE)
    text(s, 0.6, 5.9, 11, 0.9, ["SNH hackathon, AI track, problem statement SNH-AI-05",
                                "Khushi Mehta (github.com/Khushimehta18)"], size=15, col=LINE)

    s = new_slide(prs, "An answer is not an audit trail",
                  "A bare label cannot be checked or corrected. These are the questions a reviewer asks.")
    card(s, 0.6, 1.7, 4.6, 4.9, fill=PAPER)
    text(s, 0.6, 3.1, 4.6, 1.2, "APPROVE", size=54, col=GREEN, bold=True, align=PP_ALIGN.CENTER)
    text(s, 0.9, 4.5, 4.0, 0.8, "What most systems return", size=16, col=GREY, align=PP_ALIGN.CENTER)
    points(s, 5.9, 1.75, 6.8, [
        ("On what evidence?", "Which documents, from which source, how old, how reliable", BLUE),
        ("What disagreed or was missing?", "Conflicts and gaps that should stop an automatic answer", RED),
        ("Which rules applied?", "Each policy result, with the version that was used", AMBER),
        ("Was it right?", "The later outcome, why it was wrong, and what changes next time", GREEN)])

    s = new_slide(prs, "Six components, all implemented as a prototype",
                  "These are the mandatory components of the problem statement.")
    parts = [("Decision Engine", "Versioned rules give APPROVE, REJECT or REFER, repeatably"),
             ("Evidence Graph", "Hashed, sourced documents with supports and contradicts edges"),
             ("Confidence Mechanism", "Reliability, coverage, freshness and consistency, shown separately"),
             ("Audit Trail", "Append-only, hash-chained record of every stage, with replay"),
             ("Outcome Feedback", "Later outcomes recalibrate confidence per bucket"),
             ("Error Attribution", "Replays with corrected inputs to find the cause of a wrong call")]
    for i, (head, body) in enumerate(parts):
        x, y = 0.6 + (i % 3) * 4.1, 1.7 + (i // 3) * 2.55
        card(s, x, y, 3.85, 2.3)
        card(s, x + 0.25, y + 0.25, 0.55, 0.55, fill=BLUE, shape=MSO_SHAPE.OVAL)
        text(s, x + 0.25, y + 0.25, 0.55, 0.55, str(i + 1), size=18, col=WHITE, bold=True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 0.25, y + 0.95, 3.4, 0.4, head, size=19, bold=True)
        text(s, x + 0.25, y + 1.4, 3.4, 0.8, body, size=14, col=GREY)

    s = new_slide(prs, "Rules decide, the record is kept at every step",
                  "Solid boxes run in the live API. The dashed box is built and tested with recorded answers "
                  "but is not called by the live app.")
    flow = ["Documents", "Verify", "Detect conflicts", "Apply rules", "Score confidence", "Decision"]
    for i, label in enumerate(flow):
        x = 0.6 + i * 2.07
        card(s, x, 2.0, 1.75, 1.0, fill=PAPER, line=BLUE)
        text(s, x + 0.08, 2.0, 1.59, 1.0, label, size=15, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        if i < len(flow) - 1:
            arrow(s, x + 1.75, 2.5, x + 2.07, 2.5)
        arrow(s, x + 0.875, 3.0, x + 0.875, 3.65, col=LINE)
    card(s, 0.6, 3.65, 12.1, 0.75, fill=INK)
    text(s, 0.6, 3.65, 12.1, 0.75, "SQLite, append-only, hash-chained audit trail", size=17, col=WHITE, bold=True,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    card(s, 0.6, 5.1, 5.6, 1.4, line=GREEN)
    text(s, 0.85, 5.25, 5.1, 1.2, ["Later: observed outcome (simulated)",
                                   "Judge it, recalibrate confidence, attribute the error"], size=15, bold=False)
    arrow(s, 3.4, 5.1, 3.4, 4.4, col=GREEN)
    dashed = card(s, 7.1, 5.1, 5.6, 1.4, fill=WHITE, line=GREY)
    dashed.line.dash_style = MSO_LINE.DASH
    text(s, 7.35, 5.25, 5.1, 1.2, ["Language model: extract fields, draft explanation",
                                   "Separate step, schema-checked, never decides"], size=15, col=GREY)
    text(s, 0.6, 6.8, 12.1, 0.4, "Python, FastAPI, Pydantic, SQLite, React, TypeScript. "
         "Provider-agnostic model interface (recorded or Gemini).", size=13, col=GREY)

    s = new_slide(prs, "Evidence keeps its source, and disagreement is visible",
                  "Scenario S2: payslip says 60000, bank statement says 38000. The detector drew the edge.")
    shot(s, "S2-evidence.png", 0.6, 1.65, w=5.8, crop=(30, 20, 920, 740),
         alt="Evidence list and graph where the payslip contradicts the bank statement")
    points(s, 6.7, 1.8, 6.0, [
        ("Provenance", "Source, reliability and its stated basis, dates and a content hash", BLUE),
        ("Raw, verified or rejected", "Only verified evidence reaches a decision", GREEN),
        ("Contradiction", "Payslip 60000 against bank statement 38000", RED),
        ("Untrusted text", "Document text is shown as data and no rule reads it", AMBER)])

    s = new_slide(prs, "A conflict leads to a person, not a guess",
                  "REFER means send to a human reviewer. Thresholds are the project's proposals, not a lender's.")
    shot(s, "S2-decision.png", 0.6, 1.55, h=5.5, crop=(30, 20, 1090, 1150),
         alt="REFER decision with confidence components and policy results")
    points(s, 6.4, 1.8, 6.3, [
        ("APPROVE, REJECT or REFER", "Conflict, stale or missing evidence refers before a hard rule", AMBER),
        ("Every rule result stored", "With its inputs and the rules version, so it can be replayed", BLUE),
        ("Confidence in parts", "S2 scores 14% mainly because consistency is 25%", RED),
        ("Honest label", "Marked as not calibrated until outcomes exist", GREEN)])

    s = new_slide(prs, "Every stage is on a chain that shows tampering",
                  "Tamper evidence only. It does not show that a decision was right.")
    shot(s, "S2-audit.png", 0.6, 1.55, h=5.4, crop=(30, 25, 740, 720),
         alt="Audit trail with a verified chain and one event per decision stage")
    points(s, 6.7, 1.8, 6.0, [
        ("Five events per decision", "Evidence, findings, rules, confidence, decision", BLUE),
        ("Hash chain and anchor", "Edits, deletions and reorders were detected 30 of 30 (measured)", GREEN),
        ("Replay and JSON export", "A stored decision can be rebuilt and handed to a reviewer", AMBER),
        ("The limit", "Rewriting every event and the anchor file is not detected", RED)])

    s = new_slide(prs, "Being wrong changes the next decision",
                  "S5: income overstated in every document, so it was approved. The default is simulated.")
    shot(s, "S5-outcome.png", 0.6, 1.6, w=7.3, crop=(30, 30, 920, 450),
         alt="Simulated default attributed to wrong or stale evidence")
    card(s, 8.4, 1.6, 4.3, 3.45)
    text(s, 8.7, 1.85, 3.8, 0.4, "Same application, decided again", size=16, bold=True)
    text(s, 8.7, 2.5, 3.8, 1.0, "56% → 54%", size=48, col=BLUE, bold=True)
    text(s, 8.7, 3.65, 3.8, 1.2, "Calibrated from 1 of 2 simulated outcomes in its bucket. "
         "The earlier decision is kept unchanged.", size=15, col=GREY)
    points(s, 0.6, 5.45, 6.0, [("Attribution by replay",
                                "Correct one input at a time and see whether the decision would change", GREEN)])
    points(s, 6.9, 5.45, 5.8, [("What it cannot see",
                                "Without the true facts supplied, 0 of 4 such errors were found (simulated)", RED)])

    s = new_slide(prs, "What was measured and what was simulated",
                  "Sources: docs/testing/ and docs/security/. Simulated rows say nothing about real lending.")
    rows = [("Result", "Value", "Kind"),
            ("Agreement with an independent calculation", "310 of 310, two seeds (majority baseline 55%, 52%)",
             "Simulated"),
            ("Decisions right against simulated outcomes", "91% and 93% (10% of outcomes flipped by design)",
             "Simulated"),
            ("Held-out Brier, before → after calibration", "0.433 → 0.080 and 0.417 → 0.071", "Simulated"),
            ("Same, constant base-rate forecast", "0.080 and 0.061: calibration did not beat it", "Simulated"),
            ("Attribution of planted, visible errors", "18 of 18 per seed", "Simulated"),
            ("Submit, verify and decide, 200 runs", "median 97.6 ms, p95 113.1 ms, one laptop", "Measured"),
            ("Automated tests, fresh clone", "520 backend, 23 gate, 35 frontend passed", "Measured")]
    table = s.shapes.add_table(len(rows), 3, Inches(0.6), Inches(1.65), Inches(12.1), Inches(4.8)).table
    for i, width in enumerate((4.8, 5.7, 1.6)):
        table.columns[i].width = Inches(width)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.fill.solid()
            color(cell.fill.fore_color, INK if r == 0 else (PAPER if r % 2 else WHITE))
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.text = value
            run = cell.text_frame.paragraphs[0].runs[0]
            run.font.size, run.font.bold = Pt(15), r == 0
            color(run.font.color, WHITE if r == 0 else INK)
    text(s, 0.6, 6.75, 12.1, 0.4, "Decision-engine agreement checks the wiring: both sides use the same "
         "proposed thresholds.", size=13, col=GREY)

    s = new_slide(prs, "A document cannot talk its way to approval",
                  "Injection regression suite. No live model was attacked. Security review is a self review.")
    for i, (big, small, col) in enumerate([
            ("144", "attacked runs gave the same decision as their clean twins", GREEN),
            ("0 / 32", "attacks turned a REFER into an APPROVE", GREEN),
            ("4 / 16", "attack phrasings caught by the review flag. It is not the defence", RED)]):
        x = 0.6 + i * 4.1
        card(s, x, 1.7, 3.85, 2.7)
        text(s, x, 2.0, 3.85, 1.1, big, size=54, col=col, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 0.35, 3.25, 3.15, 1.0, small, size=15, col=GREY, align=PP_ALIGN.CENTER)
    text(s, 0.6, 4.75, 12.1, 0.4, "Also in place", size=19, bold=True)
    text(s, 0.6, 5.3, 5.9, 1.6, ["Typed inputs, size and depth limits",
                                 "Optional API token and rate limit, both off by default",
                                 "Secrets scan of files and history in CI"], size=15)
    text(s, 6.8, 5.3, 5.9, 1.6, ["Content security policy on the built page",
                                 "Dependency audits found no known issue (6 December 2026)",
                                 "Parameterised SQL"], size=15)

    s = new_slide(prs, "What this prototype does not show",
                  "Say these before being asked.")
    limits = [("Synthetic and simulated", "No real applicants or defaults. No accuracy or fairness claim."),
              ("Model not in the live flow", "Extraction and explanation are not yet called by the API."),
              ("Proposed thresholds", "Not from any lender and not yet reviewed by a domain expert."),
              ("Consistent lies pass", "If all documents overstate income alike, it approves."),
              ("Confidence is unproven", "On simulated outcomes it did not beat the base rate."),
              ("Not production ready", "Open API by default, no TLS or user accounts, one process.")]
    for i, (head, body) in enumerate(limits):
        x, y = 0.6 + (i % 2) * 6.15, 1.7 + (i // 2) * 1.75
        card(s, x, y, 5.95, 1.5)
        text(s, x + 0.3, y + 0.25, 5.4, 0.4, head, size=19, bold=True)
        text(s, x + 0.3, y + 0.78, 5.4, 0.6, body, size=15, col=GREY)

    s = new_slide(prs, "Next steps", "Close with the repository link.", dark=True)
    text(s, 0.6, 1.8, 11.5, 3.0, ["Call model extraction and explanation from the API, labelled as model output",
                                  "Add model-judged contradiction detection, checked against the rules",
                                  "Review thresholds with a domain expert; test on real, consented outcomes",
                                  "Users and roles, TLS, and an externally anchored audit chain"],
         size=20, col=WHITE)
    text(s, 0.6, 5.2, 12, 0.5, "github.com/Khushimehta18/snh-ai-05", size=24, col=PAPER, bold=True)
    text(s, 0.6, 6.1, 12, 0.9, "Claude Code was used as an AI-assisted development tool. Decisions, outputs and "
         "deliverables were reviewed and verified by the project contributor.", size=13, col=LINE)

    prs.core_properties.title = "TrustChain AI"
    prs.core_properties.author = "Khushi Mehta"
    prs.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(prs.slides)} slides")


if __name__ == "__main__":
    build()

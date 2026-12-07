"""
Builds the Word (.docx) report from a finished job, using python-docx.

Sections: the question, the synthesizer's report, how it was checked
(verifier retries and any open gaps), and the numbered sources.
"""
import re
from datetime import date
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor

RED = RGBColor(0xC8, 0x22, 0x1A)
GREY = RGBColor(0x5F, 0x60, 0x68)


def build_docx(result: dict, path: Path) -> None:
    doc = Document()
    doc.core_properties.title = result["question"]
    doc.core_properties.author = "Research Owl (Team SE-3)"
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)

    doc.add_heading(result["question"], level=0)
    subtitle = doc.add_paragraph(f"Research Owl report · {date.today():%d %B %Y}")
    subtitle.runs[0].font.color.rgb = GREY

    doc.add_heading("Report", level=1)
    add_report_text(doc, result.get("final_report", ""), result["question"])

    doc.add_heading("How this report was checked", level=1)
    retries = result.get("retry_count", 0)
    max_retries = result.get("max_retries", 3)
    doc.add_paragraph(
        "Every source was checked by the verifier agent before this report was written. "
        f"Search was sent back for more sources {retries} of {max_retries} times."
    )
    gaps = open_gaps(result)
    if gaps:
        p = doc.add_paragraph()
        run = p.add_run("Questions still without a checked source:")
        run.bold = True
        run.font.color.rgb = RED
        for gap in gaps:
            doc.add_paragraph(gap, style="List Bullet")

    # Use the synthesizer's own reference list when it has one, so the [n] numbers in the text match
    _, references = parse_report(result.get("final_report", ""), result["question"])
    if not references:
        references = [(i, s.get("title", "Untitled"), s.get("url", ""))
                      for i, s in enumerate(result.get("sources", []), 1) if isinstance(s, dict)]
    doc.add_heading("Sources", level=1)
    if not references:
        doc.add_paragraph("No sources were cited.")
    for number, title, url in references:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.first_line_indent = Pt(-24)
        p.add_run(f"[{number}]\t").bold = True
        p.add_run(str(title or "Untitled"))
        if url:
            url_run = p.add_run(f"\n{url}")
            url_run.font.color.rgb = GREY
            url_run.font.size = Pt(9)

    doc.save(path)


# ---------- Reading the synthesizer's text ----------
# The synthesizer writes Markdown: "# title", "## Summary", "### sub-question", "- fact [1]", "**bold**",
# and a "## References" section with lines like "[1] Title - https://...".
# This turns it into blocks for Word (and the web page does the same in app.js).

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET = re.compile(r"^(?:[-*+]|\d+[.)])\s+(.*)$")
REFERENCE = re.compile(r"^\[(\d+)\]\s*(.*?)(?:\s+-\s+(https?://\S+))?$")


# Returns (blocks, references). Each block is ("heading", level, text), ("bullet", text) or ("para", text).
# References are (number, title, url) from the synthesizer's own "## References" list, or [] if it has none.
def parse_report(text: str, question: str = ""):
    blocks, references = [], []
    in_references = False
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or set(line) <= set("-*_="):          # blank lines and "---" dividers
            continue
        heading = HEADING.match(line)
        if heading:
            level, title = len(heading.group(1)), heading.group(2).strip().strip("#").strip()
            in_references = title.lower() in ("references", "sources")
            if in_references:
                continue
            # the "# Research report: <question>" line repeats the document's own title
            if level == 1 and (not blocks) and (question.lower() in title.lower() or title.lower().startswith("research report")):
                continue
            blocks.append(("heading", level, title))
            continue
        if in_references:
            ref = REFERENCE.match(line)
            if ref:
                references.append((int(ref.group(1)), ref.group(2).strip(), ref.group(3) or ""))
            continue
        if line.lower().startswith("report:"):         # older plain-text style
            continue
        bullet = BULLET.match(line)
        if bullet:
            blocks.append(("bullet", bullet.group(1)))
        elif line.endswith(":") and len(line) < 60:     # older plain-text style: "Findings:"
            blocks.append(("heading", 2, line[:-1]))
        else:
            blocks.append(("para", line))
    return blocks, references


# "**Bold** text with `code`" -> [("Bold", True), (" text with code", False)]
def inline_parts(text: str) -> list:
    parts = []
    pieces = re.split(r"(\*\*.+?\*\*|__.+?__)", text)
    for piece in pieces:
        if not piece:
            continue
        bold = (piece.startswith("**") and piece.endswith("**")) or (piece.startswith("__") and piece.endswith("__"))
        if bold:
            piece = piece[2:-2]
        piece = re.sub(r"`([^`]*)`", r"\1", piece)                  # `code` -> code
        piece = re.sub(r"(?<![\w*])\*([^*]+)\*(?!\w)", r"\1", piece)  # *italic* -> italic
        parts.append((piece, bold))
    return parts


def add_runs(paragraph, text: str) -> None:
    for piece, bold in inline_parts(text):
        # citations like [2] are shown small and grey so the sentence reads cleanly
        for bit in re.split(r"(\[\d+\])", piece):
            if not bit:
                continue
            run = paragraph.add_run(bit)
            run.bold = bold or None
            if re.fullmatch(r"\[\d+\]", bit):
                run.font.size = Pt(9)
                run.font.color.rgb = GREY


def add_report_text(doc, text: str, question: str) -> None:
    blocks, _ = parse_report(text, question)
    if not blocks:
        doc.add_paragraph("The report was empty.")
        return
    for block in blocks:
        if block[0] == "heading":
            # "## Summary" becomes a main heading under "Report", "### sub-question" one level below
            doc.add_heading(re.sub(r"\*\*|__|`", "", block[2]), level=min(max(block[1], 2), 4))
        elif block[0] == "bullet":
            add_runs(doc.add_paragraph(style="List Bullet"), block[1])
        else:
            add_runs(doc.add_paragraph(), block[1])


# "No source answers: 'X'; No source answers: 'Y'" -> ["X", "Y"], only when search ran out of retries
def open_gaps(result: dict) -> list:
    if result.get("retry_count", 0) < result.get("max_retries", 3):
        return []
    feedback = result.get("feedback", "") or ""
    gaps = re.findall(r"No source answers: '(.+?)'(?:;|$)", feedback)
    disputes = [p.strip() for p in feedback.split(";") if p.strip().startswith("Sources disagree")]
    return gaps + disputes
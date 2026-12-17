from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
MD = (ROOT / "REPORT.md").read_text(encoding="utf-8")
OUT = ROOT / "REPORT.pdf"

pdfmetrics.registerFont(TTFont("Arial", r"C:\Windows\Fonts\arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))

styles = getSampleStyleSheet()
styles["Title"].fontName = "Arial-Bold"
styles["Title"].alignment = TA_CENTER
styles["Heading1"].fontName = "Arial-Bold"
styles["Heading2"].fontName = "Arial-Bold"
styles["Heading3"].fontName = "Arial-Bold"
body = ParagraphStyle("body", parent=styles["BodyText"], fontName="Arial", fontSize=9, leading=12)
code_style = ParagraphStyle("code", parent=styles["Code"], fontName="Courier", fontSize=7, leading=9)


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("**", "")
    parts = text.split("`")
    return "".join(part if index % 2 == 0 else f"<b>{part}</b>" for index, part in enumerate(parts))


doc = SimpleDocTemplate(
    str(OUT),
    pagesize=A4,
    rightMargin=14 * mm,
    leftMargin=14 * mm,
    topMargin=14 * mm,
    bottomMargin=14 * mm,
    title="CSS4005 Transport routes Final Project Report",
)

story = []
lines = MD.splitlines()
index = 0
while index < len(lines):
    line = lines[index].rstrip()
    if line.startswith("```"):
        index += 1
        code_lines = []
        while index < len(lines) and not lines[index].startswith("```"):
            code_lines.append(lines[index])
            index += 1
        index += 1
        story.append(Preformatted("\n".join(code_lines), code_style))
        continue
    if line.startswith("|"):
        table_lines = []
        while index < len(lines) and lines[index].startswith("|"):
            table_lines.append(lines[index])
            index += 1
        rows = []
        for table_line in table_lines:
            separator = set(table_line.replace("|", "").replace("-", "").strip())
            if not separator:
                continue
            cells = [inline(cell.strip()) for cell in table_line.strip().strip("|").split("|")]
            rows.append(cells)
        if rows:
            table = Table(rows, repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9EAF7")),
                        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                        ("FONTNAME", (0, 0), (-1, 0), "Arial-Bold"),
                        ("FONTNAME", (0, 1), (-1, -1), "Arial"),
                        ("FONTSIZE", (0, 0), (-1, -1), 7),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            story.append(table)
            story.append(Spacer(1, 5))
        continue
    if line.startswith("# "):
        story.append(Spacer(1, 4))
        story.append(
            Paragraph(
                inline(line[2:].replace("CSS4005 Final Project Report", "CSS4005 - Transport routes")), styles["Title"]
            )
        )
    elif line.startswith("## "):
        story.append(Spacer(1, 7))
        story.append(Paragraph(inline(line[3:]), styles["Heading1"]))
    elif line.startswith("### "):
        story.append(Spacer(1, 5))
        story.append(Paragraph(inline(line[4:]), styles["Heading2"]))
    elif line.strip().startswith("- "):
        story.append(Paragraph("• " + inline(line.strip()[2:]), body))
    elif line.strip():
        story.append(Paragraph(inline(line), body))
    index += 1

doc.build(story)
print(OUT)

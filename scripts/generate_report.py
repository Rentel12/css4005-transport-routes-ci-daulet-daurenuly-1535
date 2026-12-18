import textwrap
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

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


class Network(Flowable):
    width = 500
    height = 238

    def wrap(self, availWidth, availHeight):
        return 500, 238

    def draw(self):
        c = self.canv

        def label(x, y, t, size=10, color="#153550"):
            c.setFillColor(colors.HexColor(color))
            c.setFont("Arial-Bold", size)
            c.drawCentredString(x, y, t)

        label(250, 224, "Internet  /  TCP 80 and 443   >   Application Load Balancer")
        for x, zone, items in [
            (125, "us-east-1a", ["0   Public ALB and NAT", "16   k3s server and agent", "32   MySQL primary"]),
            (375, "us-east-1b", ["1   Public ALB", "17   k3s agent", "33   MySQL replica"]),
        ]:
            label(x, 202, zone)
            for i, item in enumerate(items):
                n, t = item.split("   ")
                y = 155 - i * 53
                c.setFillColor(colors.HexColor(["#dfeef8", "#d4f3ea", "#f8ecd7"][i]))
                c.roundRect(x - 112, y, 224, 38, 5, stroke=0, fill=1)
                label(x, y + 22, t)
                label(x, y + 7, "10.184." + n + ".0/24", 9)
                if i < 2:
                    c.line(x, y, x, y - 11)
                    c.line(x - 3, y - 8, x, y - 11)
                    c.line(x + 3, y - 8, x, y - 11)
        label(250, 61, ">", 16)
        label(250, 30, "Traefik 30080   /   MySQL 3306   /   Asynchronous GTID replication from A to B", 9)
        label(
            250, 10, "Shared services     S3 attachments and backups     ECR images     SSM secrets     CloudWatch", 9
        )


def frame(c, doc):
    c.setFont("Arial-Bold", 8)
    c.setFillColor(colors.HexColor("#14796e"))
    c.drawString(46, 811, "CSS4005     /     AWS LEARNER LAB                                      TRANSPORT ROUTES")
    c.drawString(46, 24, "ci-daulet-daurenuly-1535")
    c.drawRightString(548, 24, f"DAURENULY DAULET     /     {doc.page:02}")


for key, size in [("Heading1", 15), ("Heading2", 12), ("Title", 22)]:
    h = styles[key]
    h.fontSize = size
    h.leading = size + 3
    h.spaceBefore = 5
    h.spaceAfter = 5
    h.textColor = colors.HexColor("#123451")
cell = ParagraphStyle("cell", fontName="Arial", fontSize=8, leading=10)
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
        if line == "```mermaid":
            story.append(Network())
        else:
            wrapped = [part for source_line in code_lines for part in textwrap.wrap(source_line, 112)]
            story.append(Preformatted("\n".join(wrapped), code_style))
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
            n = len(rows[0])
            widths = {2: [126, 370], 3: [112, 92, 292], 4: [90, 115, 106, 185], 5: [62, 65, 165, 125, 79]}[n]
            rows = [[Paragraph(v, cell) for v in row] for row in rows]
            table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9EAF7")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f7fa")]),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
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
        if line.startswith(("## 2.", "## 13.", "## 14.")):
            story.append(PageBreak())
        story.append(Spacer(1, 3))
        story.append(Paragraph(inline(line[3:]), styles["Heading1"]))
    elif line.startswith("### "):
        story.append(Spacer(1, 5))
        story.append(Paragraph(inline(line[4:]), styles["Heading2"]))
    elif line.strip().startswith("- "):
        story.append(Paragraph("• " + inline(line.strip()[2:]), body))
    elif line.strip():
        story.append(Paragraph(inline(line), body))
    index += 1

doc.build(story, onFirstPage=frame, onLaterPages=frame)
print(OUT)

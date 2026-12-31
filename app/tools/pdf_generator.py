"""Format research Markdown as a readable PDF without interpreting model HTML."""
import re
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle, HRFlowable, Preformatted

CITATION = re.compile(r"\[([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)\]|\(([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)\)|【([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)】|［([sS]\d+(?:\s*[,;–—-]\s*[sS]\d+)*)］")
INLINE = re.compile(r"(`[^`\n]+`|\[[^\]\n]+\]\([^\s)]+\)|" + CITATION.pattern +
                    r"|\*\*\*[^*\n]+\*\*\*|\*\*[^*\n]+\*\*|__[^_\n]+__|~~[^~\n]+~~|(?<!\w)\*[^*\n]+\*(?!\w)|(?<!\w)_[^_\n]+_(?!\w))")


def source_number(value):
    return str(value)[1:] if re.fullmatch(r"S\d+", str(value), re.I) else str(value)


def citation_numbers(value):
    ids = []
    for part in re.split(r"[,;]", value):
        match = re.fullmatch(r"\s*S(\d+)\s*[–—-]\s*S(\d+)\s*", part, re.I)
        if match and 0 <= int(match[2]) - int(match[1]) <= 30:
            ids.extend(str(k) for k in range(int(match[1]), int(match[2]) + 1))
        else:
            ids.extend(source_number(k) for k in re.findall(r"S\d+", part, re.I))
    return list(dict.fromkeys(ids))


def inline_markup(text, depth=0):
    """Escape arbitrary input; create only controlled ReportLab markup."""
    text = str(text or "")
    if depth > 5:
        return escape(text)
    result, start = [], 0
    for match in INLINE.finditer(text):
        result.append(escape(text[start:match.start()].replace("**", "")))
        raw = match.group(0)
        c = CITATION.fullmatch(raw)
        if c:
            numbers = citation_numbers(next(v for v in c.groups() if v))
            result.append('<font color="#3659a4">' + escape(" ".join(f"[{n}]" for n in numbers)) + "</font>")
        elif raw.startswith("`"):
            result.append('<font name="Courier">' + escape(raw[1:-1]) + "</font>")
        elif re.match(r"^\[[^\]]+\]\(", raw):
            # Render link labels as text. The numbered source list holds URLs.
            label = raw[1:raw.index("](")]
            result.append(inline_markup(label, depth + 1))
        elif raw.startswith("***"):
            result.append("<b><i>" + inline_markup(raw[3:-3], depth + 1) + "</i></b>")
        elif raw.startswith(("**", "__")):
            result.append("<b>" + inline_markup(raw[2:-2], depth + 1) + "</b>")
        elif raw.startswith("~~"):
            result.append("<strike>" + inline_markup(raw[2:-2], depth + 1) + "</strike>")
        else:
            result.append("<i>" + inline_markup(raw[1:-1], depth + 1) + "</i>")
        start = match.end()
    result.append(escape(text[start:].replace("**", "")))
    return "".join(result)


def cells(line):
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip().removeprefix("|").removesuffix("|"))]


def is_table(lines, i):
    return (i + 1 < len(lines) and "|" in lines[i] and "|" in lines[i+1]
            and len(cells(lines[i+1])) >= 2 and all(re.fullmatch(r":?-{3,}:?", c) for c in cells(lines[i+1])))


def report_blocks(report, styles, width):
    lines = str(report).splitlines()
    if len(lines)>1 and re.fullmatch(r"\s*```(?:markdown|md)\s*",lines[0],re.I) and re.fullmatch(r"\s*```\s*",lines[-1]):
        lines = lines[1:-1]
    story = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            story.append(Spacer(1, 5))
            i += 1
            continue
        if line.startswith("```"):
            code=[]
            i+=1
            while i<len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i+=1
            if i<len(lines):
                i+=1
            # Preformatted preserves source text without markup interpretation.
            story.append(Preformatted("\n".join(code), styles["ReportCode"], maxLineLength=84))
            continue
        if is_table(lines,i):
            headers=cells(lines[i])
            data=[[Paragraph(inline_markup(cell),styles["ReportTableHead"]) for cell in headers]]
            i+=2
            while i<len(lines) and lines[i].strip() and "|" in lines[i] and not is_table(lines,i):
                row=cells(lines[i]);i+=1
                data.append([Paragraph(inline_markup(row[j] if j<len(row) else ""),styles["ReportTableText"]) for j in range(len(headers))])
            # Keep all cells bounded by the page width, and repeat headers on subsequent pages.
            tab=LongTable(data,colWidths=[width/len(headers)]*len(headers),repeatRows=1,hAlign="LEFT")
            tab.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e8eefb")),
              ("VALIGN",(0,0),(-1,-1),"TOP"),("LINEBELOW",(0,0),(-1,0),0.75,colors.HexColor("#3659a4")),
              ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f5f7f7")]),
              ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),
              ("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
            story.extend([Spacer(1,6),tab,Spacer(1,8)])
            continue
        heading=re.match(r"^(#{1,6})\s+(.+)",line)
        bullet=re.match(r"^[-+*•]\s+(.+)",line)
        ordered=re.match(r"^(\d+)[.)]\s+(.+)",line)
        if heading:
            style=styles["ReportH1"] if len(heading[1])==1 else styles["ReportH2"]
            story.append(Paragraph(inline_markup(heading[2]),style))
        elif re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})",line):
            story.append(HRFlowable(width="100%",color=colors.HexColor("#dbe6e6"),spaceBefore=7,spaceAfter=7))
        elif bullet:
            story.append(Paragraph(inline_markup(bullet[1]),styles["ReportBullet"],bulletText="•"))
        elif ordered:
            story.append(Paragraph(inline_markup(ordered[2]),styles["ReportBullet"],bulletText=ordered[1]+"."))
        else:
            story.append(Paragraph(inline_markup(line.removeprefix("> ").strip()),styles["ReportText"]))
        i+=1
    return story


def make_pdf(task):
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=46, leftMargin=46, topMargin=48, bottomMargin=48,
                            title="AgentFlow AI Research Brief", author="AgentFlow AI")
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#1a2b52")
    styles.add(ParagraphStyle("ReportText", parent=styles["BodyText"], fontSize=10, leading=16, spaceAfter=5, splitLongWords=1))
    styles.add(ParagraphStyle("ReportBullet", parent=styles["ReportText"], leftIndent=14, bulletIndent=1, spaceAfter=4))
    styles.add(ParagraphStyle("ReportH1", parent=styles["Heading1"], fontSize=18, leading=23, textColor=colors.HexColor("#1a2b52"), spaceBefore=10, spaceAfter=9, keepWithNext=True))
    styles.add(ParagraphStyle("ReportH2", parent=styles["Heading2"], fontSize=13, leading=18, textColor=colors.HexColor("#3659a4"), spaceBefore=10, spaceAfter=5, keepWithNext=True))
    styles.add(ParagraphStyle("ReportTableText", parent=styles["BodyText"], fontSize=8.6, leading=12.5, splitLongWords=1))
    styles.add(ParagraphStyle("ReportTableHead", parent=styles["ReportTableText"], fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle("ReportCode", parent=styles["Code"], fontSize=8, leading=11))
    status = {"completed": "Structural checks passed", "unapproved": "Needs evidence or review", "failed": "Interrupted draft"}.get(task["status"], task["status"])
    story=[Paragraph("AgentFlow AI",styles["Title"]),
           Paragraph(escape(f"{status} | Local evidence edition | Reviews: {task['rounds']}"),styles["Normal"]),
           Paragraph(escape(f"Structural score: {task.get('score', 0)}/100 (not factual accuracy)" if task["rounds"] else "Structural score: Not reviewed"),styles["Normal"]),
           Spacer(1,10),Paragraph(escape(task["goal"]),styles["ReportText"]),Spacer(1,9)]
    story.append(Paragraph("Based on local study notes and supplied evidence; no live web research or independent factual verification.",styles["ReportText"]))
    story.extend(report_blocks(task["report"],styles,doc.width))
    story.extend([Spacer(1,12),Paragraph("Review",styles["ReportH2"]),Paragraph(inline_markup(task["review"] or "No review available.").replace("\n", "<br/>"),styles["ReportText"])])
    if task["sources"]:
        story.append(Paragraph("Sources",styles["ReportH2"]))
        for src in task["sources"]:
            story.append(Paragraph(escape(f"{source_number(src['id'])}. {src['title']} | {src.get('kind', 'Source')}"),styles["ReportH2"]))
            story.append(Paragraph(escape(src.get("snippet", "")),styles["ReportText"]))
    def decorate(canvas, document):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#1a2b52"))
        canvas.rect(0, A4[1]-9, A4[0], 9, fill=1, stroke=0)
        canvas.setStrokeColor(colors.HexColor("#d6deeb"))
        canvas.line(46, 35, A4[0]-46, 35)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#52617a"))
        canvas.drawString(46, 23, "AgentFlow AI / Local evidence brief")
        canvas.drawRightString(A4[0]-46, 23, f"Page {document.page}")
        canvas.restoreState()
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
    return output.getvalue()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the agent-facing tutorial PDF from equaliser_tutorial_agent.md.

Markdown subset supported: #, ##, ###, paragraphs, - bullets, N. numbered lists,
| tables | (pipes inside `code` allowed), ``` fenced code ```, > quotes, --- rules,
inline **bold**, *italic*, `code`.  YAML front matter is stripped before parsing.
"""
from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.flowables import HRFlowable
from reportlab.platypus.tableofcontents import TableOfContents

HERE = Path(__file__).resolve().parent
MD = HERE / "equaliser_tutorial_agent.md"
OUT = HERE / "HF_Equaliser_Tutorial_for_Agents.pdf"

FD = Path("/usr/share/fonts/truetype/liberation")
for name, fn in [("Serif", "LiberationSerif-Regular.ttf"),
                 ("Serif-Bold", "LiberationSerif-Bold.ttf"),
                 ("Serif-Italic", "LiberationSerif-Italic.ttf"),
                 ("Serif-BoldItalic", "LiberationSerif-BoldItalic.ttf"),
                 ("Sans", "LiberationSans-Regular.ttf"),
                 ("Sans-Bold", "LiberationSans-Bold.ttf"),
                 ("Sans-Italic", "LiberationSans-Italic.ttf"),
                 ("Sans-BoldItalic", "LiberationSans-BoldItalic.ttf"),
                 ("Mono", "LiberationMono-Regular.ttf")]:
    pdfmetrics.registerFont(TTFont(name, str(FD / fn)))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold",
                              italic="Serif-Italic", boldItalic="Serif-BoldItalic")
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold",
                              italic="Sans-Italic", boldItalic="Sans-BoldItalic")

NAVY = colors.HexColor("#1F4E79")
NAVY_LIGHT = colors.HexColor("#9DC3E6")
INK = colors.HexColor("#1B1B1B")
MUTED = colors.HexColor("#4A5560")
RULE = colors.HexColor("#C6D2DE")
CODE_BG = colors.HexColor("#F4F7FA")
QUOTE_BG = colors.HexColor("#EEF4FB")
TABLE_ALT = colors.HexColor("#F4F7FA")

PW, PH = A4
LM = RM = 52
TM = 60
BM = 50
CW = PW - LM - RM

S = {}
S["body"] = ParagraphStyle("Body", fontName="Serif", fontSize=9.4, leading=13.4,
                           alignment=TA_JUSTIFY, textColor=INK, spaceAfter=5.0)
S["bullet"] = ParagraphStyle("Bullet", parent=S["body"], leftIndent=15, bulletIndent=2,
                             spaceAfter=2.6, bulletFontName="Serif", bulletFontSize=9.4)
S["num"] = ParagraphStyle("Num", parent=S["bullet"])
S["h2"] = ParagraphStyle("H2", fontName="Sans-Bold", fontSize=13.2, leading=16.5,
                         textColor=NAVY, spaceBefore=13, spaceAfter=4, keepWithNext=1)
S["h3"] = ParagraphStyle("H3", fontName="Sans-Bold", fontSize=10.2, leading=13.0,
                         textColor=NAVY, spaceBefore=8.5, spaceAfter=2.5, keepWithNext=1)
S["code"] = ParagraphStyle("Code", fontName="Mono", fontSize=7.2, leading=9.1,
                           textColor=INK, spaceAfter=0, spaceBefore=0)
S["quote"] = ParagraphStyle("Quote", fontName="Serif", fontSize=9.2, leading=13.0,
                            textColor=MUTED, alignment=TA_JUSTIFY)
S["cell"] = ParagraphStyle("Cell", fontName="Serif", fontSize=7.6, leading=9.7, textColor=INK)
S["head"] = ParagraphStyle("Head", fontName="Sans-Bold", fontSize=7.4, leading=9.4,
                           textColor=colors.white)
S["toc0"] = ParagraphStyle("TOC0", fontName="Sans-Bold", fontSize=9.0, leading=12.0,
                           textColor=NAVY, spaceBefore=2.5)
S["toc1"] = ParagraphStyle("TOC1", fontName="Serif", fontSize=8.3, leading=10.0,
                           leftIndent=16, textColor=INK, spaceAfter=0)
S["toc_title"] = ParagraphStyle("TOCTitle", fontName="Sans-Bold", fontSize=13.5, leading=16.0,
                                textColor=NAVY, spaceAfter=0, keepWithNext=1)
S["cover_body"] = ParagraphStyle("CoverBody", fontName="Serif", fontSize=9.8, leading=13.6,
                                 textColor=INK, alignment=TA_LEFT)


# ------------------------------------------------------------------ inline markdown
def esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline(t: str) -> str:
    out = []
    i, n = 0, len(t)
    code = bold = ital = False
    while i < n:
        if not code and t.startswith("**", i):
            out.append("</b>" if bold else "<b>")
            bold = not bold
            i += 2
            continue
        if t[i] == "`":
            if code:
                out.append("</font>")
            else:
                out.append('<font name="Mono" size="8.0">')
            code = not code
            i += 1
            continue
        if t[i] == "*" and not code and not t.startswith("**", i):
            out.append("</i>" if ital else "<i>")
            ital = not ital
            i += 1
            continue
        out.append(esc(t[i]))
        i += 1
    if bold:
        out.append("</b>")
    if ital:
        out.append("</i>")
    if code:
        out.append("</font>")
    return "".join(out)


def plain(t: str) -> str:
    return re.sub(r"`|\*", "", t)


# ------------------------------------------------------------------ markdown parsing
def split_row(line: str):
    cells, cur, code = [], [], False
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    for ch in s:
        if ch == "`":
            code = not code
            cur.append(ch)
        elif ch == "|" and not code:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    cells.append("".join(cur).strip())
    return cells


SEP = re.compile(r"^:?-{2,}:?$")


def parse_md(text: str):
    lines = text.splitlines()
    blocks, i, n = [], 0, len(lines)
    while i < n:
        l = lines[i]
        if l.startswith("```"):
            i += 1
            code = []
            while i < n and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            blocks.append(("code", code))
            continue
        if l.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                row = split_row(lines[i])
                if not all(SEP.match(c.replace(" ", "")) for c in row if c):
                    rows.append(row)
                i += 1
            blocks.append(("table", rows))
            continue
        if l.startswith("### "):
            blocks.append(("h3", l[4:].strip()))
            i += 1
            continue
        if l.startswith("## "):
            blocks.append(("h2", l[3:].strip()))
            i += 1
            continue
        if l.startswith("# "):
            blocks.append(("h1", l[2:].strip()))
            i += 1
            continue
        if l.strip() == "---":
            blocks.append(("hr", None))
            i += 1
            continue
        if l.startswith(">"):
            q = []
            while i < n and lines[i].startswith(">"):
                q.append(lines[i].lstrip(">").strip())
                i += 1
            blocks.append(("quote", " ".join(q)))
            continue
        m_b = re.match(r"^(\s*)[-*] (.*)$", l)
        m_n = re.match(r"^(\s*)(\d+)\. (.*)$", l)
        if m_b or m_n:
            ordered = bool(m_n) and not bool(m_b)
            items = []
            while i < n:
                l2 = lines[i]
                mb = re.match(r"^(\s*)[-*] (.*)$", l2)
                mn = re.match(r"^(\s*)(\d+)\. (.*)$", l2)
                if ordered and mn:
                    items.append([mn.group(3), mn.group(2) + "."])
                    i += 1
                elif (not ordered) and mb:
                    items.append([mb.group(2), "\u2022"])
                    i += 1
                elif l2.strip() and l2.startswith(("  ", "\t")) and items and not mb and not mn:
                    items[-1][0] += " " + l2.strip()
                    i += 1
                else:
                    break
            blocks.append(("ol" if ordered else "ul", items))
            continue
        if l.strip() == "":
            i += 1
            continue
        para = [l.strip()]
        i += 1
        while i < n and lines[i].strip() and not re.match(
                r"^(#|\||```|>|[-*] |\d+\. |---)", lines[i]):
            para.append(lines[i].strip())
            i += 1
        blocks.append(("p", " ".join(para)))
    return blocks


# ------------------------------------------------------------------ renderers
def code_flow(code_lines):
    rows = []
    for cl in code_lines:
        cl = cl.replace("\t", "    ")
        if not cl.strip():
            rows.append(Paragraph("&nbsp;", S["code"]))
        else:
            txt = esc(cl).replace(" ", "&nbsp;")
            rows.append(Paragraph(txt, S["code"]))
    t = Table([[r] for r in rows], colWidths=[CW], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 2.0, NAVY_LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return [Spacer(1, 2), t, Spacer(1, 7)]


def table_flow(rows):
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    maxlen = [0] * ncol
    for r in rows:
        for k, c in enumerate(r):
            maxlen[k] = max(maxlen[k], len(plain(c)))
    w = [max(7.0, min(float(ml), 60.0)) ** 0.85 for ml in maxlen]
    tot = sum(w)
    colw = [max(CW * 0.075, min(CW * 0.5, CW * x / tot)) for x in w]
    scale = CW / sum(colw)
    colw = [c * scale for c in colw]
    data = []
    for ri, r in enumerate(rows):
        style = S["head"] if ri == 0 else S["cell"]
        data.append([Paragraph(inline(c), style) for c in r])
    t = Table(data, colWidths=colw, repeatRows=1, hAlign="LEFT")
    st = [("BACKGROUND", (0, 0), (-1, 0), NAVY),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B7C3D0")),
          ("LEFTPADDING", (0, 0), (-1, -1), 3.6),
          ("RIGHTPADDING", (0, 0), (-1, -1), 3.6),
          ("TOPPADDING", (0, 0), (-1, -1), 2.8),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2)]
    if len(rows) > 2:
        st.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TABLE_ALT]))
    t.setStyle(TableStyle(st))
    flows = [Spacer(1, 2), t, Spacer(1, 7)]
    if len(rows) <= 10 and sum(maxlen) < 260:
        return [KeepTogether(flows)]
    return flows


def quote_flow(txt):
    p = Paragraph(inline(txt), S["quote"])
    t = Table([[p]], colWidths=[CW], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), QUOTE_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 2.4, NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
    ]))
    return [t, Spacer(1, 7)]


# ------------------------------------------------------------------ cover + chrome
def draw_cover(canv, doc):
    canv.saveState()
    band_h = 336
    canv.setFillColor(NAVY)
    canv.rect(0, PH - band_h, PW, band_h, stroke=0, fill=1)
    canv.setFillColor(NAVY_LIGHT)
    canv.setFont("Sans-Bold", 8.4)
    canv.drawString(LM, PH - 62, "HF MODEM DSP  \u00b7  TUTORIAL FOR AN AI AGENT")
    canv.setFillColor(colors.white)
    canv.setFont("Sans-Bold", 27)
    canv.drawString(LM, PH - 122, "Practical HF equalisation")
    canv.drawString(LM, PH - 157, "for MIL-STD-188-110D")
    canv.drawString(LM, PH - 192, "Appendix D modems")
    canv.setFillColor(colors.HexColor("#D6E4F0"))
    canv.setFont("Sans", 11.2)
    canv.drawString(LM, PH - 228, "How to choose, implement and test a channel equaliser \u2014")
    canv.drawString(LM, PH - 246, "written for an AI agent that is about to change the receiver")
    canv.setFillColor(NAVY_LIGHT)
    canv.setFont("Sans", 8.4)
    canv.drawString(LM, PH - 298,
                    "Version 1.1  \u00b7  December 2026  \u00b7  companion code ref_eq.py  \u00b7  "
                    "measured on smodem-linux (70aaf49)")

    canv.setFillColor(INK)
    canv.setFont("Sans", 9.4)
    canv.drawString(LM, PH - 364, "Prepared for Charles  \u00b7  Hermes (WBHF profile)  \u00b7  December 2026")
    canv.setStrokeColor(RULE)
    canv.setLineWidth(0.8)
    canv.line(LM, PH - 376, PW - RM, PH - 376)

    items = [
        ("What this is",
         "A decision-oriented tutorial for the receive equaliser of a MIL-STD-188-110D Appendix D "
         "modem: what the probe-aided frame gives you, which equaliser to use on which channel, how "
         "the block-MMSE solver is built line by line, the FFT-based alternative (\u00a77), how to "
         "measure it, and the failure modes that cost the most time."),
        ("Who it is for",
         "An AI agent (or an engineer) about to implement, port, review or improve such a receiver. "
         "No prior HF background is assumed: every symbol is defined where it is first used and again "
         "in Appendix C. Every claim is tied to a file:line or to a measured number."),
        ("How to use it",
         "Read \u00a70 (quick-answer card), then \u00a73 to choose the engine, then the step in \u00a74 you "
         "are implementing. \u00a76\u2013\u00a79 are the worked examples, the FFT example, the measuring "
         "discipline and the baseline. \u00a710\u2013\u00a711 are the do-not list and the acceptance gates."),
    ]
    pad_x, pad_top, gap = 20, 15, 12
    inner_w = CW - 2 * pad_x
    blocks = []
    for title, body in items:
        tt = Paragraph(title.upper(), ParagraphStyle(
            "covtt", fontName="Sans-Bold", fontSize=8.0, leading=10.2,
            textColor=NAVY, spaceAfter=1.5))
        bp = Paragraph(body, S["cover_body"])
        _, h1 = tt.wrap(inner_w, 60)
        _, h2 = bp.wrap(inner_w, 600)
        blocks.append((tt, bp, h1, h2))
    content_h = sum(b[2] + 1.5 + b[3] for b in blocks) + gap * (len(blocks) - 1)
    box_h = content_h + 2 * pad_top
    box_top = PH - 396
    by = box_top - box_h
    canv.setFillColor(colors.HexColor("#F3F7FB"))
    canv.setStrokeColor(colors.HexColor("#D6E0EA"))
    canv.roundRect(LM, by, CW, box_h, 6, stroke=1, fill=1)
    ty = box_top - pad_top
    for tt, bp, h1, h2 in blocks:
        tt.drawOn(canv, LM + pad_x, ty - h1)
        bp.drawOn(canv, LM + pad_x, ty - h1 - 1.5 - h2)
        ty -= (h1 + 1.5 + h2 + gap)

    tiles = [("K \u2265 2L+1", "probe budget (K=32 \u2192 L \u2264 15)"),
             ("4.8 symbols", "2 ms of Poor-channel delay at 2400 Bd"),
             ("O(U\u00b7L\u00b2)", "banded LDL\u1d34 block MMSE, U=256, L=12"),
             ("1 probe / 120 ms", "CIR refresh interval at 3 kHz")]
    rule_y = by - 28
    canv.setStrokeColor(RULE)
    canv.setLineWidth(0.6)
    canv.line(LM, rule_y, PW - RM, rule_y)
    tw = CW / len(tiles)
    for k, (big, small) in enumerate(tiles):
        x = LM + k * tw
        canv.setFillColor(NAVY)
        canv.setFont("Sans-Bold", 14.5)
        canv.drawString(x, rule_y - 26, big)
        canv.setFillColor(MUTED)
        canv.setFont("Sans", 7.2)
        canv.drawString(x, rule_y - 39, small)
        if k:
            canv.setStrokeColor(colors.HexColor("#E2E8EF"))
            canv.setLineWidth(0.6)
            canv.line(x - 9, rule_y - 7, x - 9, rule_y - 43)
    canv.setFillColor(MUTED)
    canv.setFont("Sans", 7.6)
    canv.drawString(LM, 38,
                    "Line numbers refer to smodem/appd_rx.cpp at commit 70aaf49 of "
                    "G4GUO/smodem-linux (branch streaming-modem). Numbers in \u00a76\u2013\u00a77 come from ref_eq.py.")
    canv.restoreState()


def draw_chrome(canv, doc):
    canv.saveState()
    canv.setFont("Sans", 7.2)
    canv.setFillColor(MUTED)
    canv.drawString(LM, PH - 38,
                    "Practical HF equalisation for MIL-STD-188-110D Appendix D modems")
    canv.drawRightString(PW - RM, PH - 38, "Tutorial v1.1")
    canv.setStrokeColor(RULE)
    canv.setLineWidth(0.5)
    canv.line(LM, PH - 43, PW - RM, PH - 43)
    canv.setFont("Sans", 8.0)
    canv.drawCentredString(PW / 2, 30, str(doc.page))
    canv.restoreState()


class Doc(BaseDocTemplate):
    def _page(self, canv, doc):
        if doc.page == 1:
            draw_cover(canv, doc)
        else:
            draw_chrome(canv, doc)

    def __init__(self, filename, **kw):
        BaseDocTemplate.__init__(self, filename, **kw)
        frame = Frame(LM, BM, CW, PH - TM - BM, id="body",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=self._page)])
        self._last_h2 = ""

    # H3 entries are listed in the contents only for these top-level sections
    def _h3_in_toc(self):
        return self._last_h2[:2] in ("4.", "7.", "8.")

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("H2", "H3"):
            level = 0 if flowable.style.name == "H2" else 1
            text = flowable.getPlainText()
            key = "h%d" % id(flowable)
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=(level == 1))
            if flowable.style.name == "H2":
                self._last_h2 = text
                if text.strip() != "Sources":
                    self.notify("TOCEntry", (level, text, self.page, key))
            elif self._h3_in_toc():
                self.notify("TOCEntry", (level, text, self.page, key))


def build_story():
    md = MD.read_text(encoding="utf-8")
    if md.startswith("---"):
        end = md.find("\n---", 3)
        if end != -1:
            md = md[end + 4:].lstrip("\n")
    blocks = parse_md(md)
    start = next(i for i, b in enumerate(blocks) if b[0] == "h2")
    blocks = blocks[start:]

    story = [PageBreak()]
    story.append(Paragraph("Contents", S["toc_title"]))
    story.append(HRFlowable(width="100%", thickness=0.7, color=NAVY, spaceBefore=0, spaceAfter=1))
    toc = TableOfContents()
    toc.levelStyles = [S["toc0"], S["toc1"]]
    toc.dotsMinLevel = 0
    story.append(toc)
    story.append(PageBreak())

    for bi, (kind, payload) in enumerate(blocks):
        if kind == "h2":
            story.append(Paragraph(inline(payload), S["h2"]))
            story.append(HRFlowable(width="100%", thickness=0.6, color=NAVY_LIGHT,
                                    spaceBefore=0, spaceAfter=5))
        elif kind == "h3":
            story.append(Paragraph(inline(payload), S["h3"]))
        elif kind == "p":
            story.append(Paragraph(inline(payload), S["body"]))
        elif kind in ("ul", "ol"):
            for txt, bullet in payload:
                st = S["num"] if kind == "ol" else S["bullet"]
                story.append(Paragraph(inline(txt), st, bulletText=bullet))
            story.append(Spacer(1, 3))
        elif kind == "code":
            story.extend(code_flow(payload))
        elif kind == "table":
            story.extend(table_flow(payload))
        elif kind == "quote":
            story.extend(quote_flow(payload))
        elif kind == "hr":
            pass
    return story


def main():
    doc = Doc(str(OUT), pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
              title="Practical HF equalisation for MIL-STD-188-110D Appendix D modems",
              author="Hermes (WBHF profile) for Charles", subject="Equaliser tutorial for an AI agent")
    doc.multiBuild(build_story())
    print("wrote", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()

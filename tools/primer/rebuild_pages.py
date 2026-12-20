#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild primer pages 13 (5.4/5.5 + Figure 2) and 19 (start of section 6)
from scratch with reportlab so that no 'ghost' content is left behind."""
from __future__ import annotations

import json
from pathlib import Path

import pdfplumber
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

HERE = Path(__file__).resolve().parent
FD = Path("/usr/share/fonts/truetype/liberation")
for name, fn in [("Serif", "LiberationSerif-Regular.ttf"), ("Serif-Bold", "LiberationSerif-Bold.ttf"),
                 ("Serif-Italic", "LiberationSerif-Italic.ttf"),
                 ("Sans", "LiberationSans-Regular.ttf"), ("Sans-Bold", "LiberationSans-Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(name, str(FD / fn)))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold", italic="Serif-Italic",
                              boldItalic="Serif-Bold")
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans",
                              boldItalic="Sans-Bold")

NAVY = colors.HexColor("#1F4E79")
INK = colors.HexColor("#1B1B1B")
MUTED = colors.HexColor("#4A5560")
RULE = colors.HexColor("#C6D2DE")
PW, PH = A4
LM = RM = 54
TM = 64
BM = 54
CW = PW - LM - RM

S = {}
S["h1"] = ParagraphStyle("H1", fontName="Sans-Bold", fontSize=15.5, leading=19.5, textColor=NAVY,
                         spaceBefore=0, spaceAfter=4.7, keepWithNext=0)
S["h2"] = ParagraphStyle("H2", fontName="Sans-Bold", fontSize=11.0, leading=14.0, textColor=NAVY,
                         spaceBefore=12.7, spaceAfter=2.5)
S["body"] = ParagraphStyle("Body", fontName="Serif", fontSize=9.8, leading=14.0, alignment=TA_JUSTIFY,
                           textColor=INK, spaceAfter=5.5)
S["caption"] = ParagraphStyle("Caption", fontName="Sans", fontSize=7.9, leading=10.6, textColor=MUTED,
                              alignment=TA_JUSTIFY, spaceBefore=3, spaceAfter=10)


class Doc(BaseDocTemplate):
    def __init__(self, filename, pageno, **kw):
        BaseDocTemplate.__init__(self, filename, **kw)
        frame = Frame(LM, BM, CW, PH - TM - BM, id="body",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.pageno = pageno
        self.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=self._page)])

    def _page(self, canv, doc):
        canv.saveState()
        canv.setFont("Sans", 7.4)
        canv.setFillColor(MUTED)
        canv.drawString(LM, PH - 40, "Equalising the HF (Shortwave) Channel \u2014 an undergraduate primer")
        canv.drawRightString(PW - RM, PH - 40, "December 2026")
        canv.setStrokeColor(RULE)
        canv.setLineWidth(0.5)
        canv.line(LM, PH - 45, PW - RM, PH - 45)
        canv.setFont("Sans", 8.0)
        canv.setFillColor(colors.black)
        canv.drawCentredString(PW / 2, 32, str(self.pageno))
        canv.restoreState()


def figure(path, width, caption):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(str(path)).getSize()
    h = width * ih / iw
    img = Image(str(path), width=width, height=h)
    img.hAlign = "CENTER"
    wrap = Table([[img]], colWidths=[CW], hAlign="CENTER")
    wrap.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 4),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return [wrap, Paragraph(caption, S["caption"])]


def build_page13(out):
    t = json.load(open(HERE / "rebuild_text.json"))
    p54 = t["p54"].replace("uses NC-OFDM (non-contiguous", "uses <b>NC-OFDM</b> (non-contiguous")
    story = [
        Paragraph("5.4 Non-contiguous OFDM and probabilistic shaping for wideband HF", S["h2"]),
        Paragraph(p54, S["body"]),
        Paragraph("5.5 Iterative channel estimation and turbo equalisation in the frequency domain", S["h2"]),
        Paragraph(t["p55"], S["body"]),
    ]
    story += figure(str(HERE / "fig2.png"), 440.0, t["cap2"])
    Doc(str(out), 13, pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM).build(story)


def build_page19(out):
    t = json.load(open(HERE / "rebuild_text.json"))
    p61 = t["p61"].replace("Turbo equalisation iterates", "<b>Turbo equalisation</b> iterates")
    story = [
        Paragraph("6. Turbo equalisation: letting the decoder help the equaliser", S["h1"]),
        Paragraph("6.1 The idea", S["h2"]),
        Paragraph(p61, S["body"]),
    ]
    Doc(str(out), 19, pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM).build(story)


def report(path):
    with pdfplumber.open(str(path)) as pdf:
        p = pdf.pages[0]
        ws = p.extract_words(extra_attrs=["fontname", "size"])
        tops = {}
        for w in ws:
            if 50 < w["top"] < 400:
                tops.setdefault((round(w["top"], 1), w["fontname"].split("+")[-1], round(w["size"], 1)), []).append(w["text"])
        for k in sorted(tops)[:8]:
            print("   ", k, " ".join(tops[k])[:60])
        print("   images:", [(round(im["x0"]), round(im["top"]), round(im["x1"]), round(im["bottom"])) for im in p.images])


if __name__ == "__main__":
    build_page13(HERE / "page13.pdf")
    build_page19(HERE / "page19.pdf")
    print("page13:")
    report(HERE / "page13.pdf")
    print("page19:")
    report(HERE / "page19.pdf")

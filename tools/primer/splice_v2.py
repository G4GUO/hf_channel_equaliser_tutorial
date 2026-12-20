#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assemble the v1.1 primer: original pages with fresh TOC pages, rebuilt page 13
and 19, the inserted 5.6-5.10 pages, renumbered footers patched in the content
streams (no overlays, no ghost text), a colophon addendum and a new outline."""
from __future__ import annotations

import io
import json

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ByteStringObject, ContentStream, TextStringObject
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = "/home/hermes/.hermes/profiles/wbhf/cache/scratch/primer_fft"
SRC = "/mnt/hf/shared/documents/HF_Channel_Equalisation_Primer.pdf"
SECTION = f"{HERE}/fft_section.pdf"
PAGE13 = f"{HERE}/page13.pdf"
PAGE19 = f"{HERE}/page19.pdf"
DST = "/mnt/hf/shared/documents/HF_Channel_Equalisation_Primer_v1.1.pdf"

FD = "/usr/share/fonts/truetype/liberation"
for name, fn in [("Serif", "LiberationSerif-Regular.ttf"), ("Sans", "LiberationSans-Regular.ttf"),
                 ("Sans-Bold", "LiberationSans-Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(name, f"{FD}/{fn}"))

PW, PH = A4
LM = RM = 54
RIGHT = PW - RM
NAVY = (0.121569, 0.305882, 0.47451)
MUTED = (0.290196, 0.333333, 0.376471)
INK = (0.105882, 0.105882, 0.105882)
RULE = (0.776, 0.824, 0.871)
BASE = 0.789


def wrap_text(text, font, size, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(trial, font, size) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def chrome(c, pageno):
    c.setFont("Sans", 7.4)
    c.setFillColorRGB(*MUTED)
    c.drawString(LM, PH - 40, "Equalising the HF (Shortwave) Channel \u2014 an undergraduate primer")
    c.drawRightString(RIGHT, PH - 40, "December 2026")
    c.setStrokeColorRGB(*RULE)
    c.setLineWidth(0.5)
    c.line(LM, PH - 45, RIGHT, PH - 45)
    c.setFont("Sans", 8.0)
    c.setFillColorRGB(0, 0, 0)
    c.drawCentredString(PW / 2, 32, str(pageno))


def draw_toc_page(c, entries, pageno, with_title):
    chrome(c, pageno)
    if with_title:
        c.setFont("Sans-Bold", 15.5)
        c.setFillColorRGB(*NAVY)
        c.drawString(LM, PH - (67.3 + BASE * 15.5), "Contents")
    for level, title, page, top in entries:
        if level == 0:
            font, size, col, x0, sp = "Sans-Bold", 9.3, NAVY, LM, 7.7
        else:
            font, size, col, x0, sp = "Serif", 8.9, INK, 70.0, 6.68
        by = PH - (top + BASE * size)
        c.setFont(font, size)
        c.setFillColorRGB(*col)
        c.drawString(x0, by, title)
        tx = x0 + pdfmetrics.stringWidth(title, font, size)
        num_x0 = RIGHT - pdfmetrics.stringWidth(str(page), font, size)
        x = tx + 4.0
        while x < num_x0 - 4.2:
            c.drawString(x, by, ".")
            x += sp
        c.drawRightString(RIGHT, by, str(page))


# ------------------------------------------------------------------ TOC layout
toc = json.load(open(f"{HERE}/toc_entries.json"))
heads = json.load(open(f"{HERE}/fft_headings.json"))
SHIFT = 6
PART_B_PAGE = 19

new_toc = []
for level, title, page in toc:
    if page >= 14:
        p_new = page + SHIFT
    elif page == 13 and not title.startswith("5."):
        p_new = PART_B_PAGE
    else:
        p_new = page
    new_toc.append([level, title, p_new])
    if title.startswith("5.5 "):
        for k in ("5.6", "5.7", "5.8", "5.9", "5.10"):
            new_toc.append([1, heads[k]["title"], heads[k]["page"]])


def step(prev, level):
    if level == 0:
        return 32.5 if prev == 0 else 29.7
    return 21.4 if prev == 0 else 18.6


FIRST_P2, LIMIT_P2, FIRST_P3 = 110.157, 773.0, 80.0
pages, top, prev = [[]], FIRST_P2, None
for level, title, page in new_toc:
    cur = top if prev is None else top + step(prev, level)
    if cur > LIMIT_P2 and len(pages) == 1:
        pages.append([])
        cur = FIRST_P3
    pages[-1].append((level, title, page, cur))
    top, prev = cur, level
assert len(pages) == 2 and all(p[-1][3] < 782 for p in pages), [p[-1][3] for p in pages]

# build the two TOC pages as a PDF
buf = io.BytesIO()
c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
for k, entries in enumerate(pages):
    draw_toc_page(c, entries, 2 + k, k == 0)
    c.showPage()
c.save()
buf.seek(0)
toc_reader = PdfReader(buf)

# ------------------------------------------------------------------ assembly
orig = PdfReader(SRC)
sec = PdfReader(SECTION)
p13 = PdfReader(PAGE13)
p19 = PdfReader(PAGE19)
assert len(orig.pages) == 25 and len(sec.pages) == 5
assert len(p13.pages) == 1 and len(p19.pages) == 1

w = PdfWriter()


def add_patched_footer(page, read_from, old, new):
    cs = ContentStream(page.get_contents(), read_from)
    hits = []
    for i, (operands, op) in enumerate(cs.operations):
        if op == b"Tj" and len(operands) == 1 and str(operands[0]) == old:
            for j in range(i - 1, max(-1, i - 7), -1):
                if cs.operations[j][1] == b"Tm":
                    if abs(float(cs.operations[j][0][5]) - 32.0) < 0.01:
                        hits.append(i)
                    break
    assert len(hits) == 1, (old, hits)
    cs.operations[hits[0]] = ([TextStringObject(new)], b"Tj")
    page.replace_contents(cs)


# 1. cover, with "4 figures" -> "6 figures" patched inside the text operator
cover = orig.pages[0]
cs = ContentStream(cover.get_contents(), orig)
patched = False
for i, (operands, op) in enumerate(cs.operations):
    if op == b"Tj" and len(operands) == 1 and "4 figures" in str(operands[0]):
        txt = str(operands[0]).replace("4 figures", "6 figures")
        cs.operations[i] = ([TextStringObject(txt)], b"Tj")
        patched = True
assert patched
cover.replace_contents(cs)
w.add_page(cover)

# 2-3. fresh contents pages
for pg in toc_reader.pages:
    w.add_page(pg)

# 4-12. unchanged
for i in range(3, 12):
    w.add_page(orig.pages[i])

# 13. rebuilt (5.4, 5.5, Figure 2)
w.add_page(p13.pages[0])

# 14-18. new section
for pg in sec.pages:
    w.add_page(pg)

# 19. rebuilt (section 6 start)
w.add_page(p19.pages[0])

# 20-31. old pages 14-25 with their footer numbers patched
for i in range(13, 25):
    pg = orig.pages[i]
    add_patched_footer(pg, orig, str(i + 1), str(i + 1 + SHIFT))
    w.add_page(pg)

# ------------------------------------------------------------------ colophon addendum
def overlay(fn):
    b = io.BytesIO()
    cc = canvas.Canvas(b, pagesize=A4)
    fn(cc)
    cc.showPage()
    cc.save()
    b.seek(0)
    return PdfReader(b).pages[0]


def addendum(cc):
    txt = ("v1.1 (December 2026) adds Sections 5.6\u20135.10 with Figures 5a and 5b and Tables 5a\u20135c, "
           "computed with the companion simulator ref_eq.py (NumPy; BPSK, 3 kHz waveform geometry, 6 trials "
           "\u00d7 2 frames per point); everything above is unchanged from v1.0.")
    cc.setFont("Serif", 7.8)
    cc.setFillColorRGB(*MUTED)
    lines = wrap_text(txt, "Serif", 7.8, RIGHT - LM)
    y0 = PH - (523.0 + BASE * 7.8)
    for i, ln in enumerate(lines):
        cc.drawString(LM, y0 - i * 13.0, ln)
    print("addendum lines:", len(lines))


w.pages[-1].merge_page(overlay(addendum))

# ------------------------------------------------------------------ outline + metadata
parent = None
for level, title, page in new_toc:
    if level == 0:
        parent = w.add_outline_item(title, page - 1)
    else:
        w.add_outline_item(title, page - 1, parent=parent)

meta = orig.metadata or {}
w.add_metadata({
    "/Title": "Equalising the HF (Shortwave) Channel \u2014 an undergraduate primer (v1.1)",
    "/Author": meta.get("/Author", "Hermes (WBHF profile) for Charles"),
    "/Subject": "HF channel equalisation primer, v1.1: adds a worked FFT-equaliser example (5.6\u20135.10)",
    "/Creator": meta.get("/Creator", "reportlab + pypdf"),
})

with open(DST, "wb") as f:
    w.write(f)
print("wrote", DST, "pages:", len(w.pages))

import json
import re

import pdfplumber

SRC = "/mnt/hf/shared/documents/HF_Channel_Equalisation_Primer.pdf"


def page_lines(p, top_lo, top_hi, size=None, family=None):
    """Reconstruct logical lines of body text within a vertical band."""
    lines = {}
    for c in p.chars:
        if not (top_lo <= c["top"] <= top_hi):
            continue
        if size and abs(c["size"] - size) > 0.15:
            continue
        if family and family not in c["fontname"]:
            continue
        k = round(c["top"], 0)
        lines.setdefault(k, []).append(c)
    out = []
    for k in sorted(lines):
        cs = sorted(lines[k], key=lambda c: c["x0"])
        txt = ""
        for a, b in zip(cs, cs[1:]):
            txt += a["text"]
            if b["x0"] - a["x1"] > 0.6 and a["text"] != " ":
                txt += " "
        txt += cs[-1]["text"]
        out.append((k, re.sub(r"\s+", " ", txt).strip()))
    return out


with pdfplumber.open(SRC) as pdf:
    p = pdf.pages[12]
    l54 = page_lines(p, 80, 215, size=9.8, family="LiberationSerif")
    l55 = page_lines(p, 230, 340, size=9.8, family="LiberationSerif")
    cap = page_lines(p, 498, 540, size=None, family="LiberationSans")
    l61 = page_lines(p, 595, 700, size=9.8, family="LiberationSerif")

    def joined(ls):
        return " ".join(t for _, t in ls)

    data = {
        "p54": joined(l54),
        "p55": joined(l55),
        "cap2": joined(cap),
        "p61": joined(l61),
        "cap_lines": [t for _, t in cap],
        "p54_n": len(l54), "p55_n": len(l55), "p61_n": len(l61),
    }
    for k in ("p54", "p55", "cap2", "p61"):
        print("==", k, "==")
        print(data[k])
        print()
    print({k: data[k] for k in ("p54_n", "p55_n", "p61_n")})
    # check inline formatting in these paragraphs
    for label, pg, lo, hi in (("5.4", p, 80, 215), ("5.5", p, 230, 340), ("6.1", p, 595, 700)):
        fonts = {}
        for c in pg.chars:
            if lo <= c["top"] <= hi:
                n = c["fontname"].split("+")[-1]
                fonts[n] = fonts.get(n, 0) + 1
        print(label, fonts)
    json.dump(data, open("rebuild_text.json", "w"))
    # save Figure 2 image
    from pypdf import PdfReader
    r = PdfReader(SRC)
    im = r.pages[12].images[0]
    open("fig2.png", "wb").write(im.data)
    print("fig2 saved", len(im.data), im.name)

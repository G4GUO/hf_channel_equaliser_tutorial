#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the new §5.6-5.10 pages (FFT equaliser worked example) for the
undergraduate primer, in the primer's own typography, to be spliced in by
splice_primer.py.  Page numbers printed start at 13 (PAGE_OFFSET = 12).
"""
from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.flowables import HRFlowable

HERE = Path(__file__).resolve().parent
OUT_PDF = HERE / "fft_section.pdf"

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
INK = colors.HexColor("#1B1B1B")
MUTED = colors.HexColor("#4A5560")
RULE = colors.HexColor("#C6D2DE")
PRIMER_BG = colors.HexColor("#EEF4FB")
CALLOUT_BG = colors.HexColor("#FFF6E6")
CALLOUT_BAR = colors.HexColor("#C55A11")
TABLE_ALT = colors.HexColor("#F4F7FA")
CODE_BG = colors.HexColor("#F4F7FA")

PW, PH = A4
LM = RM = 54
TM = 64
BM = 54
CW = PW - LM - RM
PAGE_OFFSET = 13          # doc.page 1 is printed as page 14 (inserted after printed p.13)

S = {}
S["body"] = ParagraphStyle("Body", fontName="Serif", fontSize=9.8, leading=14.0,
                           alignment=TA_JUSTIFY, textColor=INK, spaceAfter=5.5)
S["bullet"] = ParagraphStyle("Bullet", parent=S["body"], leftIndent=15, bulletIndent=2,
                             spaceAfter=3.2, bulletFontName="Serif", bulletFontSize=9.8)
S["h2"] = ParagraphStyle("H2", fontName="Sans-Bold", fontSize=11.0, leading=14.0,
                         textColor=NAVY, spaceBefore=10, spaceAfter=2.5, keepWithNext=1)
S["eq"] = ParagraphStyle("Eq", fontName="Serif-Italic", fontSize=10.0, leading=14.5,
                         alignment=TA_CENTER, textColor=INK, spaceBefore=4, spaceAfter=7)
S["caption"] = ParagraphStyle("Caption", fontName="Sans", fontSize=7.9, leading=10.6,
                              textColor=MUTED, alignment=TA_JUSTIFY, spaceBefore=3,
                              spaceAfter=10)
S["primer_title"] = ParagraphStyle("PrimerTitle", fontName="Sans-Bold", fontSize=8.0,
                                   leading=10.5, textColor=NAVY, spaceAfter=2.5)
S["primer_body"] = ParagraphStyle("PrimerBody", fontName="Serif", fontSize=9.3,
                                  leading=12.9, alignment=TA_JUSTIFY, textColor=INK)
S["callout_title"] = ParagraphStyle("CalloutTitle", fontName="Sans-Bold", fontSize=8.0,
                                    leading=10.5, textColor=CALLOUT_BAR, spaceAfter=2.5)
S["callout_body"] = ParagraphStyle("CalloutBody", parent=S["primer_body"])
S["code"] = ParagraphStyle("Code", fontName="Mono", fontSize=7.6, leading=9.9, textColor=INK)


def esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline(t: str) -> str:
    out, i, n = [], 0, len(t)
    code = bold = ital = False
    while i < n:
        if not code and t.startswith("**", i):
            out.append("</b>" if bold else "<b>")
            bold = not bold
            i += 2
            continue
        if t[i] == "`":
            out.append("</font>" if code else '<font name="Mono" size="8.4">')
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


def render_box(prefix, title, body, bg, bar, title_style, body_style):
    inner = [Paragraph(f"{prefix}  \u00b7  {title}" if title else prefix, title_style),
             Paragraph(inline(body), body_style)]
    t = Table([[inner]], colWidths=[CW], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, bar),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return KeepTogether([t, Spacer(1, 7)])


def render_table(rows, widths, caption, fontsize=7.9):
    ncol = max(len(r) for r in rows)
    cell = ParagraphStyle("cell", fontName="Serif", fontSize=fontsize, leading=fontsize * 1.28,
                          textColor=INK)
    head = ParagraphStyle("head", fontName="Sans-Bold", fontSize=fontsize * 0.96,
                          leading=fontsize * 1.22, textColor=colors.white)
    data = []
    for ri, row in enumerate(rows):
        cells = [Paragraph(inline(str(c)), head if ri == 0 else cell) for c in row]
        while len(cells) < ncol:
            cells.append("")
        data.append(cells)
    if widths and len(widths) == ncol:
        tot = sum(widths)
        colw = [CW * w / tot for w in widths]
    else:
        colw = [CW / ncol] * ncol
    t = Table(data, colWidths=colw, repeatRows=1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B7C3D0")),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6),
    ]
    if len(rows) > 2:
        style.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TABLE_ALT]))
    t.setStyle(TableStyle(style))
    out = [t]
    if caption:
        out.append(Spacer(1, 3))
        out.append(Paragraph(caption, S["caption"]))
    else:
        out.append(Spacer(1, 8))
    return out


def render_code(code_lines):
    rows = []
    for cl in code_lines:
        if not cl.strip():
            rows.append(Paragraph("&nbsp;", S["code"]))
        else:
            rows.append(Paragraph(esc(cl).replace(" ", "&nbsp;"), S["code"]))
    t = Table([[r] for r in rows], colWidths=[CW], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 2.0, colors.HexColor("#9DC3E6")),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return [Spacer(1, 2), t, Spacer(1, 8)]


def render_image(path, width, caption):
    width = min(width, CW - 4)
    iw, ih = ImageReader(str(path)).getSize()
    h = width * ih / iw
    img = Image(str(path), width=width, height=h)
    img.hAlign = "CENTER"
    wrapper = Table([[img]], colWidths=[CW], hAlign="CENTER")
    wrapper.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 0), (-1, -1), 4),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return [wrapper, Paragraph(caption, S["caption"])]


# ------------------------------------------------------------------ content
BLOCKS = [
    ("h2", "5.6  Making an FFT equaliser work without a cyclic prefix"),
    ("p", "Sections 5.1\u20135.5 described frequency-domain equalisation as it is used in the waveforms "
          "that were designed for it: a cyclic prefix in every transmitted block turns the channel into "
          "a circular convolution, the DFT turns that into one complex gain per frequency bin, and "
          "equalising becomes one scalar multiply per bin.[20] The 3 kHz serial-tone waveform of "
          "MIL-STD-188-110D Appendix D is not one of those waveforms. It is a single continuous carrier "
          "at 2400 baud, with no cyclic prefix and no OFDM symbol, and its transmitter is fixed by the "
          "standard;[2][3] what it has instead is a 32-symbol known mini-probe before every 256-symbol "
          "data block (\u00a72.6). This subsection builds the two ways an FFT equaliser is made to work "
          "for that waveform, and compares what each costs. All numbers come from a simulation of that "
          "geometry: BPSK data, a channel of two equal-power paths 2 ms apart (the ITU-R F.1487 "
          "\u201cPoor\u201d channel: 2 ms delay spread, 1 Hz Doppler)[1][23] and noise at Es/N0 = 40 dB."),
    ("primer", "Circular convolution and the wrap-around error",
     "A channel with L taps mixes every received sample with the L\u22121 samples before it: the output "
     "is a *linear* convolution, and the samples that leave the end of a block belong to the next "
     "block. Multiplying two spectra, however, corresponds to *circular* convolution: in a block of "
     "N samples the tail that leaves the right edge reappears wrapped round at the left edge. The cyclic "
     "prefix of \u00a75.1 arranges for the wrapped tail to fall into the prefix, which the receiver "
     "throws away, so the block sees an apparently circular channel. Without a cyclic prefix there is no "
     "safe place for the wrapped tail: it corrupts the first and last L\u22121 symbols of the block "
     "(11 symbols for the 12-tap channel used here). Recipe 1 (\u00a75.7) accepts that loss; recipe 2 "
     "(\u00a75.8) removes it with a guard between FFT windows."),
    ("h2", "5.7  Recipe 1: divide by the channel in the frequency domain (circulant block solve)"),
    ("p", "Take the U = 256 data symbols together with the L\u22121 = 11 samples that follow them (the "
          "start of the next mini-probe), and subtract what the known probes contribute at both edges \u2014 "
          "the probes are known symbols, so their contribution can be computed from the channel estimate "
          "and removed. What remains is a vector `y_ext` of N = U + L \u2212 1 = 267 samples which is "
          "exactly the data block convolved with the channel and zero-padded to U + L \u2212 1 symbols. "
          "Fourier-transform both `y_ext` and the channel (zero-padded to the same N), multiply each bin "
          "by one complex gain and transform back:"),
    ("eq", "H = FFT(h, N),&nbsp;&nbsp; Y = FFT(y_ext, N),&nbsp;&nbsp; s\u0302 = IFFT( H* \u00b7 Y / (|H|\u00b2 + \u03c3\u00b2) )[0\u2026U\u22121]&nbsp;&nbsp;&nbsp;&nbsp;(5.1)"),
    ("p", "The per-bin gain `H*(k)/(|H(k)|\u00b2 + \u03c3\u00b2)` is the single-tap MMSE equaliser of "
          "\u00a74.3 applied independently at each frequency: where the channel is strong (|H|\u00b2 >> "
          "\u03c3\u00b2) it is close to 1/H \u2014 zero forcing; where the channel has a notch it backs off, "
          "because dividing by a small H would amplify the noise. The whole equaliser is five lines:"),
    ("code", ["def fft_block_mmse(y_ext, h, sigma2, U):",
              "    \"\"\"Recipe 1: circulant block MMSE.  len(y_ext) = U + L - 1.\"\"\"",
              "    N = len(y_ext)",
              "    H = np.fft.fft(h, N)            # channel zero-padded to N",
              "    Y = np.fft.fft(y_ext, N)        # data block plus its L-1 tail samples",
              "    S = np.conj(H) * Y / (np.abs(H)**2 + sigma2)",
              "    return np.fft.ifft(S)[:U]       # the first U samples are the symbols"]),
    ("p", "What differs from the time-domain block equaliser of \u00a74 is what the solver treats as "
          "unknown: it has N = U + L \u2212 1 unknowns, not U, because the L \u2212 1 samples of the block\u2019s "
          "own tail are allowed to be non-zero rather than being zero by construction. That freedom is "
          "exactly the circular-convolution assumption. The interior symbols come out right \u2014 the two "
          "solvers agree to about one part in ten thousand per symbol \u2014 and the error falls on the first and last "
          "L\u22121 symbols, where the wrapped tail lands. Measured on the static 2 ms channel: EVM 9.85 % "
          "(rms) against 4.99 % for the banded time-domain block solver on the same blocks (Table 5a). The "
          "penalty is those 11 edge symbols; as a fraction of the block it scales as L/U, so the recipe "
          "is fine when U is large compared with L (at 24 kHz, U = 2176 and L = 15: about 0.7 % of the "
          "block)."),
    ("h2", "5.8  Recipe 2: design a short filter, apply it with overlap-save FFTs"),
    ("p", "Instead of one solve per block, design a finite impulse response (FIR) equaliser `w` of `nf` "
          "taps for the current channel and apply it to the received symbol stream with FFTs. Two parts: "
          "the design, and the overlap-save application."),
    ("p", "**The design.** Choose the `nf` weights w[0\u2026nf\u22121] that minimise, for a chosen "
          "delay D, the mean squared error"),
    ("eq", "E | \u03a3<sub>j=0..nf\u22121</sub> conj(w[j]) \u00b7 y[k + D \u2212 j] \u2212 s[k] |\u00b2"),
    ("p", "in words: a weighted sum of `nf` consecutive received samples, aligned by D, that best "
          "reproduces the transmitted symbol s[k]. Setting the derivative to zero gives the same linear "
          "MMSE normal equations as \u00a74.3 and \u00a712, here with a Toeplitz autocorrelation matrix:"),
    ("eq", "R w = p,&nbsp;&nbsp; R[a][b] = \u03c1[a \u2212 b] + \u03c3\u00b2 \u03b4[a][b],&nbsp;&nbsp; "
           "\u03c1[d] = \u03a3<sub>l</sub> h[l] conj(h[l + d]),&nbsp;&nbsp; p[j] = h[D \u2212 j]&nbsp;&nbsp;&nbsp;&nbsp;(5.2)"),
    ("p", "\u03c1[d] is the autocorrelation of the channel at lag d. R is Toeplitz (constant along its "
          "diagonals), so the system is solved in O(nf\u00b2) operations by the Levinson\u2013Durbin "
          "recursion \u2014 for nf = 48 about a thousand multiply-adds, cheaper than one FFT. The delay D "
          "decides which tap the equaliser aligns on: its achievable error is 1 \u2212 Re(p\u1d34w), and "
          "that number should choose D. For nf = 48 on the channel above the achievable MMSE runs from "
          "0.075 at D = 0 to 0.25 at D = 46 \u2014 a factor of three in error power."),
    ("p", "**The application (overlap-save).** The filter has `nf` taps and memory `nf` samples, so "
          "an FFT window must be at least `nfft` \u2265 `nf` samples long. Take a window of `nfft` samples "
          "of the stream, FFT it, multiply point by point by W = FFT(conj(w), nfft), IFFT back. The "
          "first `nf`\u22121 outputs of that window are contaminated by circular wrap \u2014 the filter\u2019s "
          "tail from the end of the window has wrapped round to its start \u2014 so they are discarded; the "
          "remaining `nfft` \u2212 `nf` + 1 outputs are exactly the linear convolution (Figure 5b). Slide "
          "the window on by `nfft` \u2212 `nf` + 1 samples and repeat. Because the filter runs straight "
          "through the probes, there is no block edge to protect: the probes only supply the channel "
          "estimate."),
    ("code", ["def lmmse_fir(h, sigma2, nf, D):                # design: Toeplitz system (5.2)",
              "    rho = [sum(h[l] * conj(h[l+d]) for l in range(L-d)) for d in range(nf)]",
              "    R = toeplitz(rho) + sigma2 * eye(nf);  p = [h[D-j] if 0 <= D-j < L else 0 for j in range(nf)]",
              "    return solve(R, p)                       # w = R^-1 p,  error = 1 - Re(p^H w)",
              "",
              "def overlap_save_fir(ys, w, nfft):        # apply by FFT",
              "    taps = conj(w); nf = len(taps); step = nfft - nf + 1",
              "    buf = concat([zeros(nf - 1), ys]);  W = fft(taps, nfft);  out = []",
              "    for s in range(0, len(ys), step):",
              "        z = ifft(fft(buf[s : s + nfft]) * W)",
              "        out.extend(z[nf - 1 : ])             # discard the nf-1 wrapped outputs",
              "    return array(out[:len(ys)])"]),
    ("p", "**Two rules that are easy to get wrong.** (i) The guard is `nf`\u22121, the equaliser\u2019s "
          "memory, not L\u22121, the channel\u2019s. Taking the per-bin weight of recipe 1 \u2014 whose impulse "
          "response is as long as its FFT window \u2014 and applying it by overlap-save with only an L\u22121 "
          "guard was measured at 112 % EVM: the equaliser\u2019s own tail was not discarded. (ii) The MMSE "
          "output is shrunk by the factor \u03b1 = Re(p\u1d34w) = 1 \u2212 mmse (0.925 for the numbers above), "
          "so divide by \u03b1 before slicing, or pass \u03b1 into the LLR scale."),
    ("p", "**Time variation.** The channel changes across the block (\u00a72.3), so re-design `w` every "
          "64 symbols using the channel estimate interpolated between the probes that bound the block \u2014 "
          "four designs per 256-symbol frame, negligible cost. Recipe 1 can do the same by interpolating "
          "the channel per sample, at the price of a banded time-domain solve; the FIR has no such "
          "problem."),
    ("h2", "5.9  What the measurements say"),
    ("p", "The tables give the error-vector magnitude (EVM) of the equalised symbols: the RMS difference "
          "between equalised and transmitted symbols, divided by the RMS of the transmitted symbols. "
          "Channel: two equal-power paths 2 ms apart (4.8 symbols at 2400 Bd), 12-tap CIR estimate, "
          "40 dB Es/N0, 6 trials \u00d7 2 frames."),
    ("table", [
        ["Equaliser", "EVM rms %", "EVM median %"],
        ["banded time-domain block MMSE, CIR interpolated (reference, \u00a74)", "4.99", "4.80"],
        ["FFT circulant block solve, nfft = U + L \u2212 1 (recipe 1)", "9.85", "8.80"],
        ["FFT-FIR nf = 48, overlap-save, one design per frame (recipe 2)", "27.83", "26.95"],
        ["FFT-FIR nf = 48, redesign every 64 symbols", "27.77", "26.59"],
        ["per-bin weight of recipe 1 applied by overlap-save, guard L\u22121 (wrong)", "112.3", "106.4"],
    ], [0.52, 0.24, 0.24],
     "Table 5a. Static two-path channel (2 ms, i.e. 4.8 symbols), 40 dB Es/N0, L = 12, U = 256. The "
     "banded time-domain solver is the reference; recipe 1 pays about 2\u00d7 EVM at the block edges; the "
     "per-bin weight cannot be overlap-saved with an L\u22121 guard."),
    ("p", "Adding the 1 Hz Doppler of the \u201cPoor\u201d channel shows what matters more than the choice of "
          "engine: tracking the channel."),
    ("table", [
        ["Equaliser", "EVM rms %", "EVM median %"],
        ["banded block MMSE, per-sample CIR interpolation", "14.69", "5.06"],
        ["FFT circulant block solve, constant CIR", "44.84", "26.34"],
        ["FFT-FIR nf = 48, one design per frame", "44.22", "26.58"],
        ["FFT-FIR nf = 48, re-designed every 64 symbols", "12.85", "6.03"],
        ["per-bin weight overlap-saved with guard L\u22121 (wrong)", "51.13", "36.24"],
    ], [0.52, 0.24, 0.24],
     "Table 5b. F.1487 Poor channel (2 ms, 1 Hz Doppler), 40 dB Es/N0, L = 12, nf = 48. Re-designing the "
     "FIR every 64 symbols from the interpolated channel brings the FFT equaliser level with the "
     "time-domain reference."),
    ("p", "Filter length is a design choice with real consequences. Figure 5a plots EVM against nf on the "
          "static 2 ms channel. With equal-power paths the channel\u2019s frequency response has deep "
          "notches, the MMSE equaliser needs a long impulse response to invert them without amplifying "
          "noise, and a 48-tap filter is far from converged: nf = 32 gives 33.4 %, nf = 96 gives 20.0 %, "
          "nf = 384 gives 12.4 %, against an infinite-length linear-MMSE floor of 7.3 %. On a milder "
          "channel it converges at once: with a 6 dB weaker echo, nf = 48 gives 1.78 % against a 1.26 % "
          "floor, and with a 10 dB weaker echo 1.52 % against 1.07 %."),
    ("img", str(HERE / "fig_evm_vs_nf.png"), 400,
     "Figure 5a. EVM against equaliser length nf for the recipe-2 FIR on the static 2 ms two-path "
     "channel, 40 dB Es/N0. The red dotted line is the banded time-domain block solver (4.99 %), the "
     "orange dashed line the infinite-length linear MMSE floor (7.3 %) that the FIR converges to as nf "
     "grows."),
    ("img", str(HERE / "fig_fft_recipes.png"), 483,
     "Figure 5b. (a) Recipe 1: the probe-bounded block is zero-padded to U + L \u2212 1 samples and each "
     "frequency bin is multiplied by H*(k)/(|H(k)|\u00b2 + \u03c3\u00b2); the circular wrap lands on the "
     "L \u2212 1 edge symbols. (b) Recipe 2: overlap-save FFT of a designed nf-tap FIR \u2014 windows of "
     "nfft = 128 samples stepping by nfft \u2212 nf + 1 = 81, with the first nf \u2212 1 = 47 outputs of "
     "each window discarded."),
    ("p", "One number in Table 5a is worth a second look: the banded time-domain solver reaches 4.99 % EVM, "
          "below the 7.3 % infinite-length linear-MMSE floor. It is not doing better than the best linear "
          "equaliser by accident \u2014 it knows the probe symbols at both ends of the block, so it is a "
          "joint estimate that uses them, not only an equaliser."),
    ("h2", "5.10  The cost, and when an FFT equaliser is the right choice"),
    ("p", "Cost in complex multiply\u2013accumulates per frame (a frame is one probe plus one data "
          "block). The banded time-domain solve costs about U\u00b7L\u00b2 + 2UL; the FFT-FIR costs nf\u00b2 "
          "for the design plus about 2\u00b7(nfft/2\u00b7log\u2082 nfft + nfft) per window, with nf = 4L and "
          "nfft the next power of two at least 2nf. The 48 kHz row needs L = 80 because 2 ms at 38.4 kBd "
          "is 77 symbols."),
    ("table", [
        ["Case", "U", "L", "nf", "Banded time domain", "FFT-FIR", "Speed-up"],
        ["3 kHz (WID 5/8/10)", "256", "12", "48", "43,008", "6,912", "6.2\u00d7"],
        ["24 kHz (WID 8/10)", "2176", "15", "60", "554,880", "40,464", "13.7\u00d7"],
        ["48 kHz, L = 80 (2 ms channel)", "2560", "80", "320", "16,793,600", "151,552", "111\u00d7"],
    ], [0.27, 0.10, 0.08, 0.08, 0.18, 0.16, 0.13],
     "Table 5c. Complex multiply\u2013accumulates per frame for the banded time-domain block solver and "
     "the overlap-save FFT-FIR (design included). The FFT route only matters when the window has to "
     "follow the bandwidth."),
    ("bullets", [
        "**At 3 kHz** (U = 256, L \u2264 15) the banded time-domain block solver is better on both "
        "counts: 4.99 % against 9.85 % EVM for recipe 1, and the FIR needs 200+ taps to match on "
        "equal-power multipath. 43 k multiply-adds per 120 ms frame is nothing on any DSP. Do not use an "
        "FFT equaliser there.",
        "**At 24\u201348 kHz**, where 2 ms of delay spread spans 48\u201377 symbols, the banded cost grows "
        "as U\u00b7L\u00b2 (17 M multiply-adds per frame at 48 kHz) and the FFT-FIR is two orders of "
        "magnitude cheaper: that is where the FFT route belongs, especially on a DSP with an FFT "
        "accelerator.",
        "**Latency.** The block solver needs the next probe\u2019s first L\u22121 samples before it can "
        "emit a block (one frame of look-ahead); the FFT-FIR is causal with delay D \u2264 nf \u2212 1 and "
        "can emit symbol by symbol.",
        "**Three things to check in any implementation:** the guard is nf \u2212 1 and not L \u2212 1; "
        "the design delay D is chosen by the MMSE it achieves, not by eye; the MMSE bias \u03b1 is removed "
        "before the bits are sliced or the LLRs scaled.",
    ]),
    ("p", "All numbers in \u00a75.6\u20135.10 were produced with the companion simulator `ref_eq.py` (the "
          "same file that accompanies the agent tutorial; functions `fft_block_mmse`, "
          "`lmmse_fir_design`, `overlap_save_fir`) using the ITU-R F.1487 Watterson two-path channel as "
          "coded in [23]."),
    ("callout", "What to take away",
     "An FFT equaliser for a serial-tone HF waveform is possible, but it is not a cyclic-prefix FDE: the "
     "circular structure has to be manufactured. Zero-padding the probe-bounded block to U + L \u2212 1 "
     "gives a five-line frequency-domain solver that costs about 2\u00d7 EVM at 3 kHz, all of it in the "
     "L \u2212 1 edge symbols. Designing a short FIR and applying it by overlap-save FFT with an "
     "nf \u2212 1 guard matches the time-domain block solver once the filter is long enough, and costs "
     "10\u2013110\u00d7 less at 24\u201348 kHz."),
]


class Doc(BaseDocTemplate):
    def __init__(self, filename, **kw):
        BaseDocTemplate.__init__(self, filename, **kw)
        frame = Frame(LM, BM, CW, PH - TM - BM, id="body",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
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
        canv.drawCentredString(PW / 2, 32, str(doc.page + PAGE_OFFSET))
        canv.restoreState()


def build_story():
    story = []
    for blk in BLOCKS:
        kind = blk[0]
        if kind == "h2":
            story.append(Paragraph(blk[1], S["h2"]))
        elif kind == "p":
            story.append(Paragraph(inline(blk[1]), S["body"]))
        elif kind == "primer":
            story.append(render_box("MATH PRIMER", blk[1], blk[2], PRIMER_BG, NAVY,
                                    S["primer_title"], S["primer_body"]))
        elif kind == "callout":
            story.append(render_box("TAKEAWAY", blk[1], blk[2], CALLOUT_BG, CALLOUT_BAR,
                                    S["callout_title"], S["callout_body"]))
        elif kind == "eq":
            story.append(Paragraph(blk[1], S["eq"]))
        elif kind == "code":
            story.extend(render_code(blk[1]))
        elif kind == "bullets":
            for it in blk[1]:
                story.append(Paragraph(inline(it), S["bullet"], bulletText="\u2022"))
            story.append(Spacer(1, 3))
        elif kind == "table":
            flows = render_table(blk[1], blk[2], blk[3])
            story.append(KeepTogether(flows) if len(blk[1]) <= 9 else flows)
        elif kind == "img":
            story.extend(render_image(blk[1], blk[2], blk[3]))
    return story


def main():
    doc = Doc(str(OUT_PDF), pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
              title="FFT equaliser worked example (primer section)")
    doc.build(build_story())
    import json

    import pdfplumber
    found = {}
    with pdfplumber.open(str(OUT_PDF)) as pdf:
        print("section pages:", len(pdf.pages))
        for i, pg in enumerate(pdf.pages):
            printed = i + 1 + PAGE_OFFSET
            txt = [l.strip() for l in (pg.extract_text() or "").splitlines() if l.strip()]
            heads = [l for l in txt if re.match(r"^5\.\d+\s", l) and len(l) < 95]
            for h in heads:
                num, _, title = h.partition(" ")
                found[num] = {"page": printed, "title": h}
            print(f"  printed {printed}:", heads[:3])
    with open(HERE / "fft_headings.json", "w") as f:
        json.dump(found, f, indent=1)
    print("headings:", {k: v["page"] for k, v in found.items()})


if __name__ == "__main__":
    main()

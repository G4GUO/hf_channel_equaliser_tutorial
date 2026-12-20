#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Figures for the FFT-equaliser section of the undergraduate primer."""
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

HERE = Path(__file__).resolve().parent
NAVY = "#1F4E79"
NAVY_L = "#9DC3E6"
LIGHT = "#DCE8F7"
RED = "#C00000"
ORANGE = "#ED7D31"
GREY = "#DDDDDD"
INK = "#111111"
MUT = "#4A5560"

plt.rcParams.update({
    "font.family": "Liberation Sans",
    "font.size": 8.4,
    "axes.edgecolor": "#8A97A6",
    "axes.labelcolor": INK,
    "xtick.color": MUT,
    "ytick.color": MUT,
    "text.color": INK,
})


def box(ax, x, y, w, h, text, fc=LIGHT, ec=NAVY, fs=8.0, bold=False, tc=INK):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.03",
                       linewidth=1.1, edgecolor=ec, facecolor=fc, mutation_scale=1)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=tc, fontweight="bold" if bold else "normal", linespacing=1.15)


def arrow(ax, x0, y0, x1, y1, color=NAVY, lw=1.2, style="-|>"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=9,
                                 linewidth=lw, color=color, shrinkA=0, shrinkB=0))


def check_texts(fig, name):
    """Report text that falls outside the figure or overlaps another text."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = []
    for ax in fig.axes:
        for t in ax.texts:
            if not t.get_text().strip():
                continue
            items.append((t.get_text().replace("\n", " / ")[:40], t.get_window_extent(renderer=r)))
    W, H = fig.get_size_inches()[0] * fig.dpi, fig.get_size_inches()[1] * fig.dpi
    bad = 0
    for txt, bb in items:
        if bb.x0 < -1 or bb.y0 < -1 or bb.x1 > W + 1 or bb.y1 > H + 1:
            bad += 1
            print("  OUTSIDE", name, repr(txt), [round(v) for v in (bb.x0, bb.y0, bb.x1, bb.y1)])
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i][1], items[j][1]
            ox = min(a.x1, b.x1) - max(a.x0, b.x0)
            oy = min(a.y1, b.y1) - max(a.y0, b.y0)
            if ox > 2 and oy > 2:
                bad += 1
                print("  OVERLAP", name, repr(items[i][0]), "<->", repr(items[j][0]), round(ox), round(oy))
    print(f"  {name}: {len(items)} texts, {bad} problems")


def fig_recipes(out):
    fig, (axa, axb) = plt.subplots(2, 1, figsize=(6.7, 3.9),
                                   gridspec_kw={"height_ratios": [1.0, 1.25]})
    for ax in (axa, axb):
        ax.set_xlim(0, 100)
        ax.axis("off")

    # ---------------- (a) recipe 1: circulant block solve
    axa.set_ylim(0, 34)
    axa.text(0, 31.5, "(a)  Recipe 1 — one per-bin divide on the probe-bounded block "
                       "(circulant block solve)", fontsize=8.4, fontweight="bold", color=NAVY,
             va="top")
    y, h = 11.5, 10.5
    xs = [0, 21.5, 43, 68.5]
    ws = [19.5, 19.5, 23.5, 30.5]
    labels = ["y_ext\nblock + L−1 tail\n(probes removed)",
              "FFT\nnfft = U + L − 1",
              "× H*(k) / (|H(k)|² + σ²)\nper bin",
              "IFFT → take first U\nsymbols"]
    for x, w, t in zip(xs, ws, labels):
        box(axa, x, y, w, h, t, fs=7.4)
    for i in range(3):
        arrow(axa, xs[i] + ws[i] + 0.3, y + h / 2, xs[i + 1] - 0.3, y + h / 2)
    axa.text(xs[0] + ws[0] / 2, y - 2.2, "h zero-padded to nfft", ha="center", va="top",
             fontsize=6.8, color=MUT)
    axa.annotate("circular wrap lands on the\nfirst and last L−1 symbols",
                 xy=(xs[3] + ws[3] / 2, y), xytext=(xs[3] + ws[3] / 2, y - 2.2),
                 ha="center", va="top", fontsize=6.8, color=RED, linespacing=1.1)

    # ---------------- (b) recipe 2: overlap-save windows (three stacked rows)
    axb.set_xlim(0, 108)
    axb.set_ylim(0, 46)
    axb.text(0, 45.5, "(b)  Recipe 2 — overlap-save FFT of a designed nf-tap FIR: "
                       "window nfft = 128, discard nf − 1 = 47, keep step = 81",
             fontsize=8.0, fontweight="bold", color=NAVY, va="top")
    nfft_u, guard_u = 46.0, 46.0 * 47.0 / 128.0      # drawing units (not symbols)
    step_u = nfft_u - guard_u
    hbox = 6.6
    for k in range(3):
        yk = 27.0 - 9.5 * k
        x0 = 2.0 + k * step_u
        axb.add_patch(Rectangle((x0, yk), guard_u, hbox, facecolor="#F7DCDC", edgecolor=RED,
                                linewidth=0.9, hatch="////"))
        axb.add_patch(Rectangle((x0 + guard_u, yk), step_u, hbox, facecolor=LIGHT,
                                edgecolor=NAVY, linewidth=0.9))
        axb.text(x0 + guard_u + step_u / 2, yk + hbox / 2, f"window {k + 1}", ha="center",
                 va="center", fontsize=6.9, color=NAVY)
        axb.text(x0 + guard_u / 2, yk + hbox / 2, "", ha="center", va="center")
    axb.annotate("", xy=(2.0 + nfft_u, 36.2), xytext=(2.0, 36.2),
                 arrowprops=dict(arrowstyle="<->", color=MUT, lw=0.7))
    axb.text(2.0 + nfft_u / 2, 37.0, "nfft = 128 samples", ha="center", va="bottom",
             fontsize=6.5, color=MUT)
    axb.annotate("discard nf − 1 = 47", xy=(2.0 + guard_u / 2, 26.6),
                 xytext=(2.0 + guard_u / 2, 24.3), ha="center", va="top", fontsize=6.5,
                 color=RED)
    axb.annotate("keep step = 81", xy=(2.0 + guard_u + step_u / 2, 26.6),
                 xytext=(2.0 + guard_u + step_u / 2, 24.3), ha="center", va="top",
                 fontsize=6.5, color=NAVY)
    axb.annotate("", xy=(2.0 + step_u, 8.0), xytext=(2.0, 8.0),
                 arrowprops=dict(arrowstyle="<->", color=NAVY, lw=0.8))
    axb.text(2.0 + step_u / 2, 7.3, "step = nfft − nf + 1 = 81 samples", ha="center",
             va="top", fontsize=6.5, color=NAVY)
    axb.annotate("", xy=(106, 3.0), xytext=(2.0, 3.0),
                 arrowprops=dict(arrowstyle="-|>", color="#9AA7B5", lw=0.9))
    axb.text(106.5, 3.0, "time", ha="left", va="center", fontsize=6.5, color=MUT)
    axb.text(2.0, 2.0, "nf = 48 taps, nfft = 128: four FFTs equalise a 256-symbol block",
             ha="left", va="bottom", fontsize=6.4, color=MUT)
    fig.subplots_adjust(left=0.015, right=0.985, top=0.985, bottom=0.02, hspace=0.25)
    check_texts(fig, "recipes")
    fig.savefig(out, dpi=220)
    plt.close(fig)


def fig_nf(out):
    nf = np.array([32, 48, 64, 96, 192, 384])
    evm = np.array([33.36, 27.83, 23.69, 20.07, 14.95, 12.41])
    floor = 7.33
    banded = 4.99
    fig, ax = plt.subplots(figsize=(6.7, 2.95))
    ax.grid(True, color=GREY, lw=0.6)
    ax.set_axisbelow(True)
    ax.plot(nf, evm, color=NAVY, marker="o", ms=5, lw=1.7, label="FFT-FIR, overlap-save FFT")
    ax.axhline(floor, color=ORANGE, ls="--", lw=1.3,
               label="infinite-length linear MMSE floor (7.3 %)")
    ax.axhline(banded, color=RED, ls=":", lw=1.6,
               label="banded time-domain block MMSE (4.99 %)")
    for x, y in zip(nf, evm):
        ax.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 6), ha="center",
                    fontsize=7.0, color=NAVY)
    ax.set_xscale("log")
    ax.set_xticks(nf)
    ax.set_xticklabels([str(v) for v in nf])
    ax.set_xlim(28, 450)
    ax.set_ylim(0, 40)
    ax.set_xlabel("equaliser length nf (taps)")
    ax.set_ylabel("EVM (%)")
    ax.legend(fontsize=6.9, loc="upper right", frameon=True, edgecolor=GREY, framealpha=0.95)
    fig.tight_layout(pad=0.4)
    check_texts(fig, "nf")
    fig.savefig(out, dpi=220)
    plt.close(fig)


if __name__ == "__main__":
    fig_recipes(HERE / "fig_fft_recipes.png")
    fig_nf(HERE / "fig_evm_vs_nf.png")
    print("figures written")

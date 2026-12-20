#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add YAML front matter to the tutorial and split it into per-section markdown
files.  Writes:
  equaliser_tutorial_agent.md            (front matter + full text, in place)
  hf_equaliser_tutorial/index.md         (front matter + section map)
  hf_equaliser_tutorial/NN-slug.md       (one file per H2 section)
  hf_equaliser_tutorial/ref_eq.py, ref_eq_output.txt
"""
from __future__ import annotations

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
MD = HERE / "equaliser_tutorial_agent.md"
OUTDIR = HERE / "hf_equaliser_tutorial"

SECTIONS = [
    ("00-quick-answer.md", "0. Quick-answer card",
     "The seven rules and the engine-selection table; read this first."),
    ("01-what-to-equalise.md", "1. What the modem has to equalise",
     "Waveform numbers, frame structure (K, U, interleavers), delay in symbols, probe budget."),
    ("02-model-and-maths.md", "2. The model and the maths you actually need",
     "T-spaced model, LS CIR estimate, block MMSE, time-varying CIR, LLRs, phase tracker."),
    ("03-choosing.md", "3. Choosing the equaliser: taxonomy and decision rules",
     "Seven engines with verdicts and four decision rules."),
    ("04-implementation.md", "4. How to implement it, step by step",
     "Steps 0-7 with pseudocode and appd_rx.cpp line numbers."),
    ("05-cost.md", "5. Cost, memory, latency, numerics",
     "Operations per block, storage, latency, degeneracy handling, fixed point."),
    ("06-worked-example.md", "6. Worked example (`ref_eq.py`) — run it, then read the numbers",
     "Measured EVM tables from ref_eq.py: static, fading, AWGN."),
    ("07-fft-equaliser.md", "7. FFT-based equalisation of the serial-tone waveform: a practical example",
     "Circulant block solve, overlap-save FFT-FIR, measured comparison, cost, when to use."),
    ("08-testing.md", "8. Testing: what to measure, in which order, and how to read it",
     "Harness switches, measurement ladder, floor signatures, wideband caution."),
    ("09-baseline.md", "9. What the reference implementation achieves today (measured)",
     "Measured baseline of appd_rx.cpp and the ranked next steps."),
    ("10-failure-modes.md", "10. Failure modes to avoid (each one is a real, measured mistake)",
     "Twelve measured traps."),
    ("11-acceptance-gates.md", "11. Acceptance gates for an equaliser change on App D",
     "Numeric gates: the floor moved, no regressions, determinism."),
    ("A-reference-implementation.md", "Appendix A — the reference implementation (`ref_eq.py`)",
     "How to read the companion script and how it differs from the C++."),
    ("B-file-line-index.md", "Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`)",
     "What lives where in the reference equaliser."),
    ("C-glossary.md", "Appendix C — glossary for terms you must not guess",
     "CIR, probe budget, block MMSE, DD pass, decoder feedback, floor, rake, FDE."),
    ("sources.md", "Sources",
     "Standard tables, F.1487, and the reference code and documents."),
]

FRONT_MATTER = '''---
title: "Practical HF equalisation for MIL-STD-188-110D Appendix D modems"
subtitle: "A tutorial for an AI agent about to implement, port, review or improve a receive equaliser"
version: 1.1
date: 2026-12-20
audience: [ai-agent, engineer]
status: "complete; measured against commit 70aaf49"
applies_to:
  standard: "MIL-STD-188-110D Appendix D"
  reference: "G4GUO/smodem-linux, branch streaming-modem, commit 70aaf49"
  file: "smodem/appd_rx.cpp"
companion_files:
  - ref_eq.py
  - ref_eq_output.txt
  - HF_Equaliser_Tutorial_for_Agents.pdf
start_here: "Section 0 (quick-answer card), then section 3 (choose the engine), then the matching step in section 4"
core_claims:
  - "Implement block MMSE (T-spaced, banded LDL^H, CIR interpolated between the bounding mini-probes): APPDRX_EQ=2 in appd_rx.cpp."
  - "The shipped default APPDRX_EQ=0 is a one-tap zero-forcing gain, not the equaliser."
  - "Probe budget: K >= 2L + 1; for K=32 the CIR window is L <= 15."
  - "A DFE (APPDRX_EQ=1) fails on multipath: 30/30 bad blocks on the F.1487 Poor channel."
  - "The present floor is within-frame CIR drift; the next step is a decision-directed CIR update from re-encoded symbols."
  - "FFT equalisation is possible without a cyclic prefix (section 7): circulant block solve (edge wrap costs ~2x EVM at 3 kHz) or overlap-save FFT-FIR with an nf-1 guard (~110x cheaper at 48 kHz, nf~4L; needs nf>200 on equal-power nulls)."
sections:
'''


def section_map_yaml(folder: Path | None = None) -> str:
    out = []
    for k, (fn, title, desc) in enumerate(SECTIONS, start=1):
        rel = fn if folder is None else f"hf_equaliser_tutorial/{fn}"
        out.append(f'  - file: "{rel}"\n    title: "{title}"\n    part: {k}\n')
    return "".join(out) + "---\n"


def split_sections(text: str):
    """Return list of (heading, body) split at H2 lines."""
    lines = text.splitlines(keepends=True)
    if lines and lines[0].startswith("---"):
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
        lines = lines[end + 1:]
    idx = [i for i, l in enumerate(lines) if l.startswith("## ")]
    parts = []
    for k, i in enumerate(idx):
        j = idx[k + 1] if k + 1 < len(idx) else len(lines)
        head = lines[i][3:].strip()
        body = "".join(lines[i + 1:j]).strip("\n") + "\n"
        parts.append((head, body))
    return parts


def demote(body: str) -> str:
    """### x -> ## x inside a split file (not inside code fences)."""
    out, in_code = [], False
    for l in body.splitlines():
        if l.startswith("```"):
            in_code = not in_code
        if not in_code and l.startswith("###"):
            l = l[1:]
        out.append(l)
    return "\n".join(out) + "\n"


def main():
    text = MD.read_text(encoding="utf-8")
    if text.startswith("---"):
        lines = text.splitlines(keepends=True)
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
        text = "".join(lines[end + 1:]).lstrip("\n")

    parts = split_sections(text)
    assert len(parts) == len(SECTIONS), (len(parts), len(SECTIONS))
    for (head, _), (_, title, _) in zip(parts, SECTIONS):
        assert head == title, (head, title)

    MD.write_text(FRONT_MATTER + section_map_yaml() + "\n" + text, encoding="utf-8")

    if OUTDIR.exists():
        shutil.rmtree(OUTDIR)
    OUTDIR.mkdir()
    for k, ((head, body), (fn, title, desc)) in enumerate(zip(parts, SECTIONS), start=1):
        prev_fn = SECTIONS[k - 2][0] if k > 1 else None
        next_fn = SECTIONS[k][0] if k < len(SECTIONS) else None
        fm = [
            "---",
            f'title: "{title}"',
            'series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"',
            f"part: {k}",
            f"of: {len(SECTIONS)}",
            f'prev: "{prev_fn}"' if prev_fn else "prev: null",
            f'next: "{next_fn}"' if next_fn else "next: null",
            'index: "index.md"',
            'applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"',
            "---",
            "",
        ]
        nav = ["", "---", ""]
        if prev_fn:
            nav.append(f"Previous: [{prev_fn}]({prev_fn})")
        if next_fn:
            nav.append(f"Next: [{next_fn}]({next_fn})")
        nav.append("Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)")
        b = demote(body).strip("\n")
        if b.rstrip().endswith("---"):
            b = b.rstrip()[:-3].rstrip("\n")
        body2 = "# " + head + "\n\n" + b + "\n" + "\n".join(nav) + "\n"
        (OUTDIR / fn).write_text("\n".join(fm) + body2, encoding="utf-8")

    idx = [FRONT_MATTER, section_map_yaml(OUTDIR), "\n"]
    idx.append("# Practical HF equalisation for MIL-STD-188-110D Appendix D modems\n\n")
    idx.append("**A tutorial for an AI agent that is about to implement, port, review or improve one.**\n\n")
    idx.append("This folder is the same tutorial as `../equaliser_tutorial_agent.md`, split one file per "
               "section for agents with a small context budget. Read in the order below; each file "
               "carries `prev`/`next` in its front matter.\n\n")
    idx.append("## Section map\n\n| # | file | section | read it for |\n|---|---|---|---|\n")
    for k, (fn, title, desc) in enumerate(SECTIONS, start=1):
        idx.append(f"| {k} | `{fn}` | {title} | {desc} |\n")
    idx.append("\n## Companion files\n\n"
               "- `ref_eq.py` — runnable NumPy-only toy equaliser mirroring `appd_rx.cpp` "
               "(LS CIR estimate, threshold, adaptive L, banded LDL^H block MMSE, time-varying "
               "interpolation, one-tap ZF) plus the FFT-based examples of section 7 "
               "(circulant block solve, Toeplitz MMSE FIR design, overlap-save FFT).\n"
               "- `ref_eq_output.txt` — its captured output; the source of the numbers in sections 6 and 7.\n"
               "- `../HF_Equaliser_Tutorial_for_Agents.pdf` — rendered copy for human review.\n")
    (OUTDIR / "index.md").write_text("".join(idx), encoding="utf-8")

    for comp in ("ref_eq.py", "ref_eq_output.txt"):
        shutil.copy2(HERE / comp, OUTDIR / comp)

    print("single file:", MD.stat().st_size, "bytes;", len(SECTIONS), "sections;",
          len(list(OUTDIR.glob("*"))), "files in", OUTDIR.name)


if __name__ == "__main__":
    main()

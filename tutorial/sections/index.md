---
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
  - file: "hf_equaliser_tutorial/00-quick-answer.md"
    title: "0. Quick-answer card"
    part: 1
  - file: "hf_equaliser_tutorial/01-what-to-equalise.md"
    title: "1. What the modem has to equalise"
    part: 2
  - file: "hf_equaliser_tutorial/02-model-and-maths.md"
    title: "2. The model and the maths you actually need"
    part: 3
  - file: "hf_equaliser_tutorial/03-choosing.md"
    title: "3. Choosing the equaliser: taxonomy and decision rules"
    part: 4
  - file: "hf_equaliser_tutorial/04-implementation.md"
    title: "4. How to implement it, step by step"
    part: 5
  - file: "hf_equaliser_tutorial/05-cost.md"
    title: "5. Cost, memory, latency, numerics"
    part: 6
  - file: "hf_equaliser_tutorial/06-worked-example.md"
    title: "6. Worked example (`ref_eq.py`) — run it, then read the numbers"
    part: 7
  - file: "hf_equaliser_tutorial/07-fft-equaliser.md"
    title: "7. FFT-based equalisation of the serial-tone waveform: a practical example"
    part: 8
  - file: "hf_equaliser_tutorial/08-testing.md"
    title: "8. Testing: what to measure, in which order, and how to read it"
    part: 9
  - file: "hf_equaliser_tutorial/09-baseline.md"
    title: "9. What the reference implementation achieves today (measured)"
    part: 10
  - file: "hf_equaliser_tutorial/10-failure-modes.md"
    title: "10. Failure modes to avoid (each one is a real, measured mistake)"
    part: 11
  - file: "hf_equaliser_tutorial/11-acceptance-gates.md"
    title: "11. Acceptance gates for an equaliser change on App D"
    part: 12
  - file: "hf_equaliser_tutorial/A-reference-implementation.md"
    title: "Appendix A — the reference implementation (`ref_eq.py`)"
    part: 13
  - file: "hf_equaliser_tutorial/B-file-line-index.md"
    title: "Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`)"
    part: 14
  - file: "hf_equaliser_tutorial/C-glossary.md"
    title: "Appendix C — glossary for terms you must not guess"
    part: 15
  - file: "hf_equaliser_tutorial/sources.md"
    title: "Sources"
    part: 16
---

# Practical HF equalisation for MIL-STD-188-110D Appendix D modems

**A tutorial for an AI agent that is about to implement, port, review or improve one.**

This folder is the same tutorial as `../equaliser_tutorial_agent.md`, split one file per section for agents with a small context budget. Read in the order below; each file carries `prev`/`next` in its front matter.

## Section map

| # | file | section | read it for |
|---|---|---|---|
| 1 | `00-quick-answer.md` | 0. Quick-answer card | The seven rules and the engine-selection table; read this first. |
| 2 | `01-what-to-equalise.md` | 1. What the modem has to equalise | Waveform numbers, frame structure (K, U, interleavers), delay in symbols, probe budget. |
| 3 | `02-model-and-maths.md` | 2. The model and the maths you actually need | T-spaced model, LS CIR estimate, block MMSE, time-varying CIR, LLRs, phase tracker. |
| 4 | `03-choosing.md` | 3. Choosing the equaliser: taxonomy and decision rules | Seven engines with verdicts and four decision rules. |
| 5 | `04-implementation.md` | 4. How to implement it, step by step | Steps 0-7 with pseudocode and appd_rx.cpp line numbers. |
| 6 | `05-cost.md` | 5. Cost, memory, latency, numerics | Operations per block, storage, latency, degeneracy handling, fixed point. |
| 7 | `06-worked-example.md` | 6. Worked example (`ref_eq.py`) — run it, then read the numbers | Measured EVM tables from ref_eq.py: static, fading, AWGN. |
| 8 | `07-fft-equaliser.md` | 7. FFT-based equalisation of the serial-tone waveform: a practical example | Circulant block solve, overlap-save FFT-FIR, measured comparison, cost, when to use. |
| 9 | `08-testing.md` | 8. Testing: what to measure, in which order, and how to read it | Harness switches, measurement ladder, floor signatures, wideband caution. |
| 10 | `09-baseline.md` | 9. What the reference implementation achieves today (measured) | Measured baseline of appd_rx.cpp and the ranked next steps. |
| 11 | `10-failure-modes.md` | 10. Failure modes to avoid (each one is a real, measured mistake) | Twelve measured traps. |
| 12 | `11-acceptance-gates.md` | 11. Acceptance gates for an equaliser change on App D | Numeric gates: the floor moved, no regressions, determinism. |
| 13 | `A-reference-implementation.md` | Appendix A — the reference implementation (`ref_eq.py`) | How to read the companion script and how it differs from the C++. |
| 14 | `B-file-line-index.md` | Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`) | What lives where in the reference equaliser. |
| 15 | `C-glossary.md` | Appendix C — glossary for terms you must not guess | CIR, probe budget, block MMSE, DD pass, decoder feedback, floor, rake, FDE. |
| 16 | `sources.md` | Sources | Standard tables, F.1487, and the reference code and documents. |

## Companion files

- `ref_eq.py` — runnable NumPy-only toy equaliser mirroring `appd_rx.cpp` (LS CIR estimate, threshold, adaptive L, banded LDL^H block MMSE, time-varying interpolation, one-tap ZF) plus the FFT-based examples of section 7 (circulant block solve, Toeplitz MMSE FIR design, overlap-save FFT).
- `ref_eq_output.txt` — its captured output; the source of the numbers in sections 6 and 7.
- `../HF_Equaliser_Tutorial_for_Agents.pdf` — rendered copy for human review.

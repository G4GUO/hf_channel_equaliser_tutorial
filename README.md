# HF channel equalisation — primer and implementation tutorial

Two documents on equalising HF (shortwave) channels, written December 2026 and aimed at
MIL-STD-188-110D Appendix D (single-channel serial-tone) modems, together with the runnable
reference code that produced their figures and tables.

- **Primer** — 31 pp., for engineering undergraduates: the HF channel, the maths (introduced in
  plain language before use), the technique families from 1960s ZF/DFE to FDE, turbo, OTFS and
  neural receivers, 23 cited sources, and a worked FFT-equaliser example (§5.6–5.10).
- **Tutorial** — 16 sections in markdown, for an engineer or an AI agent about to implement,
  port or review a receive equaliser: the model, a taxonomy with decision rules, a step-by-step
  implementation, cost, testing ladder, failure modes and acceptance gates, all measured against
  the equaliser that is actually shipped in `smodem/appd_rx.cpp`.

## Contents

| Path | What it is |
|---|---|
| `primer/HF_Channel_Equalisation_Primer_v1.1.pdf` | Undergraduate primer, 31 pp. (adds §5.6–5.10 and Figures 5a/5b, Tables 5a–5c) |
| `primer/HF_Channel_Equalisation_Primer_v1.0.pdf` | First edition, 25 pp., without the FFT section |
| `tutorial/equaliser_tutorial_agent.md` | Tutorial, v1.1, 16 sections, YAML front matter (claims, companion files, start here) |
| `tutorial/HF_Equaliser_Tutorial_for_Agents.pdf` | PDF render of the tutorial, 16 pp. |
| `tutorial/sections/` | The same text split one file per section: `index.md`, `00`–`11`, `A`–`C`, `sources.md` |
| `tutorial/ref_eq.py` | NumPy-only reference simulator: LS CIR estimation, banded-LDL^H block MMSE (constant and time-varying CIR), one-tap ZF, circulant FFT block solve, Toeplitz LMMSE FIR, overlap-save FFT-FIR, cost and length sweeps |
| `tutorial/ref_eq_output.txt` | Output of `python3 ref_eq.py` (about 45 s) — the numbers quoted in the documents |
| `tools/md2pdf.py`, `tools/split_md.py` | Markdown → PDF renderer and front-matter/section splitter for the tutorial |
| `tools/primer/` | Figures and page-builder / splice scripts for primer v1.1 (`build_section.py`, `make_figs.py`, `rebuild_pages.py`, `splice_v2.py`) plus the intermediate PDFs and JSON they consume |

The build scripts under `tools/` contain absolute paths from the machine they were written on
(`/mnt/hf/shared/documents/...`); edit those paths before re-running them elsewhere.

## Headline numbers

Geometry: 3 kHz waveform, 2400 Bd, a 32-symbol mini-probe before every 256-symbol data block,
BPSK data. Channel: ITU-R F.1487 two-path, equal power, 2 ms delay (4.8 symbols); "static" or
with 1 Hz Doppler ("Poor"); 40 dB Es/N0; L = 12-tap CIR; EVM is the RMS error-vector magnitude
after equalisation.

| Equaliser | static 2 ms | F.1487 Poor |
|---|---|---|
| banded time-domain block MMSE, CIR interpolated between probes | 4.99 % | 14.69 % |
| FFT circulant block solve, nfft = U + L − 1 | 9.85 % | 44.84 % |
| overlap-save FFT-FIR, nf = 48, one design per frame | 27.83 % | 44.22 % |
| overlap-save FFT-FIR, nf = 48, re-designed every 64 symbols | 27.77 % | 12.85 % |
| per-bin weight overlap-saved with an L − 1 guard (wrong guard) | 112.28 % | 51.13 % |

Two results worth keeping:

- an FFT equaliser on a serial-tone waveform with no cyclic prefix must *manufacture* the
  circular structure: the circulant block solve pays about 2× EVM at the L − 1 wrapped edge
  symbols (a fraction L/U of the block); the overlap-save FIR route pays nothing extra but the
  overlap-save guard is the *filter* length nf − 1, not the channel length L − 1;
- the FFT-FIR costs 6.2× less than the banded solve at 3 kHz, 13.7× at 24 kHz and 111× at
  48 kHz with L = 80 — wideband is where the FFT route matters. At 3 kHz the banded solver is
  both cheaper and better.

## Provenance

- Equaliser under study: `G4GUO/smodem-linux`, branch `streaming-modem`, commit `70aaf49`
  (`smodem/appd_rx.cpp`: probe-aided block MMSE, T-spaced, banded LDL^H normal equations,
  optional decision-directed and decoder-feedback prior passes).
- Standards: MIL-STD-188-110D Appendix D; ITU-R F.1487 (Watterson channel model).
- Everything labelled "measured" was produced by `tutorial/ref_eq.py` on the described geometry.

## Licence

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Charles Brain. The licence covers the code,
the two documents (markdown and PDF) and the build scripts in this repository.

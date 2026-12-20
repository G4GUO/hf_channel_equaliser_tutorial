---
title: "Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`)"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 14
of: 16
prev: "A-reference-implementation.md"
next: "C-glossary.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`)

| what | function | lines |
|---|---|---|
| CIR length rule | `eq_cir_len` | 309–315 |
| LS CIR estimate + σ² | `eq_est_cir` | 320–364 |
| tap threshold | `eq_threshold_cir` | 369–377 |
| DFE design (FFE + post-cursor FBF) | `eq_dfe_design` | 387–452 |
| banded LDLᴴ solve | `eq_banded_solve` | 457–510 |
| diagonal of G^-1 (Takahashi) | `eq_banded_inv_diag` | 516–549 |
| block MMSE (constant CIR) | `appd_eq_block_solve` | 560–622 |
| block MMSE (time-varying) | `appd_eq_block_solve_tv` | 631–694 |
| T vs T/2 probe-fit diagnostic | `probe_model_residual` | 700–760 |
| adaptive CIR length | `estimate_cir_adaptive` | 767–796 |
| slicer (incl. scrambler offset) | `eq_decide` | 800–827 |
| max-log LLR | `demod_soft` | 836–880 |
| causal grid alignment | in `appd_rx_process_impl` | 2017–2067 |
| mode select (default 0) | | 2101–2102 |
| DFE/ CIR estimate per frame | | 2223–2239 |
| block solve + edges | | 2277–2412 |
| DD pass + gate | | 2420–2454 |
| decoder-feedback pass | | 2457–2463 |
| phase tracker (β=0.02) | | 2558–2562 |
| LLR frame normalisation | | 2604–2620 |

---

Previous: [A-reference-implementation.md](A-reference-implementation.md)
Next: [C-glossary.md](C-glossary.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

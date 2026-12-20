---
title: "Appendix A — the reference implementation (`ref_eq.py`)"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 13
of: 16
prev: "11-acceptance-gates.md"
next: "B-file-line-index.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# Appendix A — the reference implementation (`ref_eq.py`)

`ref_eq.py` is a self-contained transliteration of `appd_rx.cpp`'s estimator, thresholding,
adaptive length, banded block MMSE, time-varying interpolation and one-tap path.  It also carries the FFT-based examples of §7: `fft_block_mmse` (circulant block solve),
`lmmse_fir_design` / `best_lmmse_fir` (Toeplitz MMSE FIR design with delay search),
`overlap_save_fir` (overlap-save FFT application), `fir_fde_chunked` (sub-block CIR
re-interpolation), `overlap_save_fde` (the naive guard-`L−1` variant that fails) and
`fft_compare` / `fir_nf_sweep` (the §7 tables). Read it in this
order: `estimate_cir` (≈ `:320-364`) → `threshold_cir` → `estimate_adaptive` (≈ `:767-796`) →
`banded_ldlh` (≈ `:457-510`) → `block_mmse` (≈ `:560-622`) → `block_mmse_tv` (≈ `:631-694`) →
`run_case` (the frame loop → `appd_rx_process_impl`).

Things deliberately different: single constellation (BPSK data, QPSK probe), no decoder, no
phase tracker, no window function beyond the RRC, and `sps = 8` with a long RRC (span 24) to
keep the pulse truncation floor below 0.2 %. The output quoted in §6 is `ref_eq_output.txt`.

---

Previous: [11-acceptance-gates.md](11-acceptance-gates.md)
Next: [B-file-line-index.md](B-file-line-index.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

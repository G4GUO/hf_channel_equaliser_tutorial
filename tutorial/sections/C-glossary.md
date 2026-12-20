---
title: "Appendix C — glossary for terms you must not guess"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 15
of: 16
prev: "B-file-line-index.md"
next: "sources.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# Appendix C — glossary for terms you must not guess

- **CIR**: channel impulse response, the taps `h[0..L-1]`, T-spaced, including both RRCs.
- **Mini-probe**: the K known symbols preceding each data block; the estimator's observation.
- **T-spaced**: one sample per symbol; fractional delay is represented by sinc taps in `h`.
- **Probe budget**: K ≥ 2L+1 (rows K−L+1 ≥ L+2) — the maximum L a probe can support.
- **Block MMSE**: joint LS/MMSE solve over the U data symbols with ridge σ² (and optional
  prior λ); normal matrix Hermitian banded, solved by LDLᴴ in O(U L²).
- **DD pass**: re-solve with the sliced (decision-directed) symbols as a prior mean.
- **Decoder feedback**: re-solve with symbols re-encoded from a decoded payload as prior.
- **Floor**: EVM/BER that does not fall with SNR — a model error, not noise.
- **Rake**: matched-filter fingers per path — used for WID 0, which has no mini-probes.
- **Circulant matrix**: a Toeplitz matrix whose diagonals wrap round; it is diagonalised by
  the DFT, which is why a per-bin multiply is a circular convolution.
- **Cyclic prefix (CP)**: copied tail of a block appended to its head so that linear
  convolution behaves as circular; Appendix D has none and one cannot be inserted.
- **Overlap-save**: FFT filtering of a long stream by windows of `nfft` samples, discarding
  the `nf−1` outputs per window that carry circular wrap. The guard covers the *filter*
  length `nf`, not the channel length `L`.
- **FFT-FIR / overlap-save FDE**: a length-`nf` linear MMSE filter designed from the CIR
  (Toeplitz normal equations, `ρ[d] = Σ h[l] conj(h[l+d])`, `p[j] = h[D−j]`) and applied
  by overlap-save FFT; the practical FFT equaliser for a serial-tone waveform.
- **Toeplitz**: a matrix constant along its diagonals (the banded `HᴴH` of §2.3 is Toeplitz
  inside each row); not diagonalised by the DFT, hence the banded solve.

---

Previous: [B-file-line-index.md](B-file-line-index.md)
Next: [sources.md](sources.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

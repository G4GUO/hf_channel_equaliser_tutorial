---
title: "11. Acceptance gates for an equaliser change on App D"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 12
of: 16
prev: "10-failure-modes.md"
next: "A-reference-implementation.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 11. Acceptance gates for an equaliser change on App D

1. The floor moves: worst-channel bad-block count at high SNR at least halves, and the curve
   keeps improving with Eb/N0 instead of being flat.
2. On AWGN: no regression on any waveform (within one trial).
3. On the Table D-LXV static profiles: BER at the stated SNR reaches the first target
   (e.g. 3-path 4.5 ms: ≤ 5e-3 → stretch 1e-3) — and does not get worse at +3/+6 dB.
4. On Poor: the seed sweep (SAMPLE_CHAN_SEED 0..7) shows the same or fewer failing seeds; the
   failing seeds are reported and explained.
5. No regression on Moderate at its waterfall (0/30 bad at 16 dB stays 0/30).
6. Unit tests pass; add a known-CIR case if the estimator numerics changed.
7. Decode cost within +10 % at the same model order, measured serially.
8. Determinism: with the new flags off, the baseline reproduces exactly.

---

Previous: [10-failure-modes.md](10-failure-modes.md)
Next: [A-reference-implementation.md](A-reference-implementation.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

---
title: "5. Cost, memory, latency, numerics"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 6
of: 16
prev: "04-implementation.md"
next: "06-worked-example.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 5. Cost, memory, latency, numerics

| item | 3 kHz (U=256, L=12) | 48 kHz (U=2560, L=15 — if widened) |
|---|---|---|
| CIR estimate | L²·K ≈ 12k complex MACs per frame | ~L²·K ≈ 2.3 M |
| block solve | U·L² ≈ 37k complex MACs per block | ~4.6 M per block |
| memory | G band: U·L complex = 256·12·16 B ≈ 49 kB | 2560·15·16 B ≈ 614 kB |
| block latency | one frame (107 ms of symbols) + L−1 probe samples (~6 ms) | one frame |
| design rule | O(U L²); no FFT needed | same, but watch EQ_MAX_TAPS |

Wideband note: at `U = 2560`, `L = 80` the banded solve is ~17 M MAC per frame; the
FFT-FIR route of §7.5 is ~110× cheaper there. Measure both before choosing (§7.6).

- Normalise `G` by `||h||²` before factoring: entries become O(1) and the LDLᴴ pivot test
  `d ≤ 1e-12` is scale-free (the reference does this).
- Never invert `G`; factor it. Keep a `c_solve`-based dense fallback for tiny blocks/tests.
- Degenerate inputs: `||h||² = 0`, singular G, rows < L+2 → fall back to the previous frame's
  CIR if it exists, else to the one-tap path; never emit garbage decisions.
- Fixed point: the reference is float; if you port to fixed point, pre-scale by `1/√||h||²`
  and keep the banded solve in at least 24 fractional bits.

---

Previous: [04-implementation.md](04-implementation.md)
Next: [06-worked-example.md](06-worked-example.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

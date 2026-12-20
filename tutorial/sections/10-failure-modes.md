---
title: "10. Failure modes to avoid (each one is a real, measured mistake)"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 11
of: 16
prev: "09-baseline.md"
next: "11-acceptance-gates.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 10. Failure modes to avoid (each one is a real, measured mistake)

1. **Trusting the default path.** The default `APPDRX_EQ=0` is one-tap ZF; its "zero errors at
   24 blocks" bench result says nothing about equalisation.
2. **Believing the docs over the code.** `EQUALISER.md` says β = 0.1 and `L = eq_cir_len(bw)`
   clamped [8,20]; the code defaults β = 0.02 and runs an adaptive length search {6..15}. Grep
   the constant before quoting the document.
3. **Blaming sample spacing before checking the window.** With a T-spaced model a fractional
   delay needs window span; 4.8 symbols fits in L=12, not L=8.
4. **Lengthening without bound.** L=16 at K=32 makes the estimator reject the length (rows <
   L+2) → silently falls back; L=15 is the ceiling for K=32. Longer windows also fit more noise.
5. **Forgetting the probe tail.** The first L−1 samples of the probe carry the previous block's
   tail; skipping them is required. The first L−1 samples of the *data block* carry the probe's
   tail; subtracting them is required for a block solver.
6. **Not making the CIR causal.** If the timing grid locks on the delayed path, the leading
   path is at a negative lag and cannot be fitted (this is the "sync locks on the second path"
   failure in `PERFORMANCE.md`).
7. **Phase tracker gain too high.** β = 0.1 random-walks on decision errors: 256QAM 1.8e-3 →
   2.4e-2. Use 0.02; if you add a loop filter, re-measure the flat 256QAM case as a regression.
8. **Decision-directed passes in a fade.** Gate on EVM² > 0.25, or the pass reinforces the
   decisions it just got wrong.
9. **Unscaled LLRs across a fading frame.** Strong frames swamp Viterbi metrics; normalise to
   RMS 3.0 per frame, or weight per symbol from the posterior variance.
10. **Turbo/iterative machinery without an ablation.** Run passes 1/2/3 at fixed SNR and at
    the waterfall with several seeds before enabling anything; a latency increase with no gain
    is a removal candidate.
11. **Measuring with the transmitter running in the same process / benchmarking concurrently.**
    Wall times inflate 1.5–2× and results can be contaminated.
12. **Flipping a default in the same commit as the feature.** Put each change behind its own env
    flag, default off; a default flip is a separate, later, justified change.

---

Previous: [09-baseline.md](09-baseline.md)
Next: [11-acceptance-gates.md](11-acceptance-gates.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

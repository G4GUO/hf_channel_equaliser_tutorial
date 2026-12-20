---
title: "3. Choosing the equaliser: taxonomy and decision rules"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 4
of: 16
prev: "02-model-and-maths.md"
next: "04-implementation.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 3. Choosing the equaliser: taxonomy and decision rules

| # | Engine | What it does | Complexity | Verdict for App D |
|---|---|---|---|---|
| 1 | One-tap ZF gain (probe) | `g = Σ y p* / Σ|p|²`, `z = y conj(g)/|g|²` | O(K) per frame | **Fallback / flat channel only.** No ISI removal. Reference default (`:2102`) — do not mistake the default for the recommendation. |
| 2 | Adaptive time-domain DFE (LMS/RLS) | symbol-by-symbol filter driven by decisions | O(M) to O(M²) per symbol | Not needed when probes exist; slow convergence vs 120 ms frames; useful only when no probe is available. |
| 3 | Probe-aided MMSE-DFE | FFE Nf=L+8 MMSE, FBF Nb=L−1 exact post-cursor | O(Nf²) design per frame, O(Nf) per symbol | Implemented (`APPDRX_EQ=1`), **fails on multipath** (30/30 bad blocks, `PERFORMANCE.md`) because of decision-error propagation and a stale CIR. Useful as a diagnostic, not as the default. |
| 4 | **Block MMSE (T-spaced, banded LDLᴴ)** | joint LS/MMSE over the whole block with σ² ridge, time-varying CIR, optional prior passes | O(U L²) per block | **The engine to implement.** Matches the waveform's probe/block structure exactly. |
| 5 | Frequency-domain (FDE / SC-FDE / OFDM) | per-bin MMSE with cyclic prefix | O(N log N) | CP-OFDM is not available (no CP, TX fixed), but FFT equalisation **is** possible: a circulant block solve (edge wrap costs ~2× EVM at 3 kHz) or an overlap-save FFT-FIR (`nf ≈ 4L`, guard `nf−1`; 10–110× cheaper on wideband). Worked example and measurements: **§7**. |
| 6 | Turbo / decoder feedback | re-encode decoded payload as a prior, re-solve | one extra block solve | Optional second pass (`APPDRX_EQITER=1`), default off. Gains depend on the block being decodable in the first place; measure by ablation before enabling. |
| 7 | Rake (WID 0 only) | matched-filter fingers at the CIR taps from the preamble; re-estimate every 16 symbols from decided codewords | O(chips × paths) | The right tool for the Walsh mode, which has no mini-probes. |

**Decision rules (use these, in order):**

1. Compute the channel's delay spread in symbols: `D = delay_ms × Rs / 1000`.
   - `D < 0.2` and Doppler tiny → one-tap may be enough.
   - `0.2 ≤ D` → block MMSE. With K=32 (3 kHz) the representable D is ≤ ~L_max/2 to L_max, i.e.
     up to ~15 symbols = 6 ms at 2400 Bd; that covers Poor (2 ms → 4.8 symbols) and the 4.5 ms
     static profiles (10.8 symbols), but only just.
2. Compute the probe ceiling: `L_max = floor((K−1)/2)`. If the needed window exceeds it, the
   design cannot represent the channel with T-spacing — you need a different waveform
   assumption (fractionally spaced model) or you have a wideband problem (§8.4).
3. Check Doppler against block length: `U/Rs` vs `T_c ≈ 1/(4 f_d)`. If `U/Rs > 0.2 T_c`, you
   **must** interpolate the CIR across the block (and the next step beyond that is a mid-block
   CIR update from decisions).
4. Choose the prior passes: DD refinement one pass by default, but gate it: if the first pass's
   EVM² > 0.25 (EVM 50 %) the block is in a fade and sliced decisions reinforce errors
   (`:2437-2444`). Decoder feedback only if the ablation shows a gain at the operating point.
5. Only then think about LLR weighting and the phase tracker.

---

Previous: [02-model-and-maths.md](02-model-and-maths.md)
Next: [04-implementation.md](04-implementation.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

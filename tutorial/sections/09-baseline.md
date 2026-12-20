---
title: "9. What the reference implementation achieves today (measured)"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 10
of: 16
prev: "08-testing.md"
next: "10-failure-modes.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 9. What the reference implementation achieves today (measured)

From `PERFORMANCE.md` (3 kHz, medium interleaver, K=7, `APPDRX_EQ=2`, 30 trials); treat as the
baseline to reproduce before changing anything:

- **AWGN**: met for WID 0, 4–7, 10–13 at the standard's SNR; WID 2, 3, 8, 9 pass at +3 dB.
- **Moderate**: a normal waterfall for QPSK 3/4: 25 → 0 bad blocks between 8 and 16 dB.
- **Poor**: hard floor — QPSK 3/4 stops at 4/30 bad blocks from 20 to 40 dB (BER ~1.1e-3);
  64QAM sits at 1.9e-1 with 28/30 bad at 20–32 dB; after adaptive L: 64QAM 19/30 bad, 1.7e-1.
- **DFE (`APPDRX_EQ=1`)**: 30/30 bad blocks on Poor at 20–28 dB. **Do not use it on multipath.**
- **Interpolation off** (`APPDRX_EQTV=0`): 20× worse BER on Poor (7e-2, 23–25/30 bad).
- **Phase tracker**: β = 0.1 turned flat 256QAM 1.8e-3 into 2.4e-2; β = 0 gives 1.24e-3 flat
  and halves the Poor floor; 0.02 is the default.
- **4.5 ms 3-path static (WID 10)**: window 8 → 5.0e-1 BER, 13 → 7.4e-3, 16 → 5.0e-1 (16
  collapsed because the estimator rejects L=16 for K=32: need K−L+1 ≥ L+2, i.e. L ≤ 15).
- **Adaptive L**: static 3-path 4.5 ms 5.0e-1 → 2.2e-3 (5/30 bad); Poor QPSK 4/30 → 3/30;
  Poor 64QAM 28/30 → 19/30; no regression on Moderate/AWGN/noiseless sweep.
- **WID 0** (no probes) needs a rake and re-estimation from decided codewords; the reference
  has that in the same function (`:1810` onwards) — do not confuse it with the linear equaliser.
- **Remaining pole**: a *bounded* set of Poor realisations fails at any SNR (seed 1 gives 10/10
  bad, seeds 0, 2–7 give 0/10 at 30 dB); the EVM grows across the block (6 % → 16 %, 8 % → 28 %).

**Ranked next steps (from the measured evidence):**

1. **In-frame CIR adaptation**: re-estimate the CIR from re-encoded symbols part-way through the
   block (or a per-block LS update on the re-encoded blocks), then re-solve with the updated
   `hm` — the DFE's decision feedback is the wrong mechanism (unusable on multipath); the
   probe-aided block solver with an updated CIR is the right one.
2. **Per-probe frequency tracking**: today the only frequency estimate is the preamble's.
3. **Preamble read robustness** under a 4.5 ms spread (sync locks at 0.60 but the preamble read
   fails outright at 30 dB with no noise).
4. **Widen L candidates for wideband** (see §8.4) and make the window follow bandwidth.
5. **Fractional-delay modelling** only if the T/2 diagnostic (`APPDRX_T2`) says the model error
   is still there after the window is right — at 3 kHz the evidence was that doubling the
   window span fixed the model error (16.7 % → 0.1 %) while T/2 at the same span was worse.
6. Then the 1e-5 campaign with ~1e6 bits per point.

---

Previous: [08-testing.md](08-testing.md)
Next: [10-failure-modes.md](10-failure-modes.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

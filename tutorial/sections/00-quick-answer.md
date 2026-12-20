---
title: "0. Quick-answer card"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 1
of: 16
prev: null
next: "01-what-to-equalise.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 0. Quick-answer card

If you read nothing else, read this and then §3, then the step in §4 you are implementing.

1. **110D Appendix D is a single-carrier (serial-tone) waveform.** You cannot change the
   transmitter, the probe symbols, the frame layout or the pulse shape. Equalisation is a
   receiver-side problem and only a receiver-side problem.
2. **The channel is doubly selective**: 0.5–5 ms of multipath spread (0.5–5 Hz Doppler). At
   3 kHz the symbol rate is 2400 Bd, so 2 ms of delay is **4.8 symbols** — non-integer, which
   matters.
3. **The frame hands you a known mini-probe of K symbols before every data block of U symbols.**
   3 kHz: K = 32, U = 256. The probe is the channel estimator's only clean observation. Its
   length caps the channel impulse response (CIR) you can represent: **K ≥ 2L + 1** (K = 32
   gives L ≤ 15).
4. **The right default equaliser is a block MMSE solver in the time domain, one sample per
   symbol (T-spaced)**: estimate the CIR from the probe(s), then solve all U symbols jointly
   with `min ||H s − y||² + σ² ||s||²`, using the banded Hermitian structure of `HᴴH` (LDLᴴ,
   O(U L²)). Interpolate the CIR across the block between the probe at its start and the probe
   at its end. That is the design in `appd_rx.cpp` (`APPDRX_EQ=2`).
5. **Do not copy the shipped default.** In the reference implementation the default
   (`APPDRX_EQ=0`) is a one-tap zero-forcing gain that removes amplitude and phase but **not**
   ISI (code `appd_rx.cpp:2102`). It is fine on a flat channel and useless on two paths.
6. **A DFE is the wrong tool for the hard cases.** A symbol-spaced MMSE-FFE plus exact
   post-cursor feedback DFE (`APPDRX_EQ=1`) is implemented and fine on AWGN, but it failed on
   the Poor channel (30/30 blocks bad at 20–28 dB, `PERFORMANCE.md`). Decision errors propagate
   and the DFE has no time-varying CIR. Use block MMSE instead.
7. **What limits the present implementation is within-frame channel variation, not noise.**
   The CIR is re-estimated once per probe (every 120 ms at 3 kHz), and a 1 Hz Doppler channel
   decorrelates in a few hundred ms. The next thing to build is a decision-directed CIR update
   from re-encoded symbols part-way through the frame — with a probe-only equaliser you have
   already interpolated the best you can.
8. **An FFT-based equaliser is practical, with two caveats (§7).** There is no cyclic
   prefix, so either zero-pad the probe-bounded block to `U+L−1` and accept an edge wrap
   (measured 9.9 % EVM against 5.0 % for the banded solver at 3 kHz), or design a
   length-`nf` linear MMSE FIR per frame and apply it by overlap-save FFT with an `nf−1`
   guard (not `L−1`). On 24–48 kHz the FFT-FIR is 10–110× cheaper than the banded solve.

**When to pick which engine — one table**

| Situation (110D App D) | Engine to use | Why |
|---|---|---|
| AWGN / bench loopback / flat channel | one-tap ZF gain is adequate (and is the cheap fallback) | no ISI to remove; only phase and amplitude |
| 3 kHz, two-path F.1487 Quiet (0.5 ms) | block MMSE, L from the probe fit | 0.5 ms = 1.2 symbols: still ISI |
| 3 kHz, Moderate / Poor (1–2 ms, 0.5–1 Hz) | **block MMSE, time-varying CIR interpolation**, DD pass optional | 2 ms = 4.8 symbols, and the CIR moves within a frame |
| 3 kHz, static 4.5 ms (Table D-LXV) | block MMSE with adaptive L (13–15 for K=32) | 4.5 ms = 10.8 symbols; needs the whole probe budget |
| 6–48 kHz wideband App D | block MMSE in principle, **but the fixed L ≤ 15 candidate list is a 3 kHz design** — see §8.4 | 2 ms at 48 kHz is 76.8 symbols; the window must grow with the bandwidth |
| WID 0 (Walsh DSSS) | not a linear equaliser: a matched-filter "rake" with the CIR from the preamble and re-estimation every 16 symbols from decided codewords | there are no mini-probes in WID 0 |
| Need to beat the floor further | decision-directed CIR update inside the block, then decoder feedback (optional second pass) | measured: interpolation between probes does most of the work; what is left is within-frame drift |

---

Next: [01-what-to-equalise.md](01-what-to-equalise.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

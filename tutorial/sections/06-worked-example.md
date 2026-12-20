---
title: "6. Worked example (`ref_eq.py`) — run it, then read the numbers"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 7
of: 16
prev: "05-cost.md"
next: "07-fft-equaliser.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 6. Worked example (`ref_eq.py`) — run it, then read the numbers

The companion script simulates the 3 kHz geometry (Rs = 2400 Bd, K=32, U=256, RRC β=0.35 with
matched filtering, fractional-delay channel, block MMSE with banded LDLᴴ, linear CIR
interpolation between probes). No decoding: it measures EVM of the equalised symbols against the
transmitted symbols. `python ref_eq.py` → `ref_eq_output.txt`.

## 6.1 Static two-path, 40 dB Es/N0, EVM (%) of the equaliser output

| second-path delay (symbols) | L=8 | L=12 | L=15 | adaptive L (mean) | adaptive EVM | one-tap |
|---|---|---|---|---|---|---|
| 0.0 (single path) | 0.8 | 0.8 | 1.3 | 11.1 | 0.92 | 0.8 |
| 4.0 (integer) | 4.8 | 5.0 | 7.3 | 11.6 | 6.4 | 97.6 |
| 4.8 (fractional, = 2 ms) | 6.3 | 5.0 | 6.4 | 13.6 | 5.9 | 104.3 |
| 8.0 (at the L=8 edge) | 70.8 | 3.5 | 5.5 | 13.3 | 4.6 | 97.9 |

Read the table like this: (i) the one-tap path is 100 % wrong with two paths; (ii) at the
window edge L=8 fails catastrophically (70.8 %) while L=12/15 recover — **a tap beyond the
window does not degrade gracefully**; (iii) longer is not better at fixed delay (L=15 > L=12:
more taps fit more noise); (iv) the adaptive rule picks 11–13 for a 4.8-symbol channel, which
is the right order.

## 6.2 Fading: F.1487 Poor (2 ms, 1 Hz Doppler), L=12, 6 trials × 2 frames

| equaliser | EVM rms | EVM median |
|---|---|---|
| block MMSE, CIR held fixed per block | 44.4 % | 25.8 % |
| block MMSE, linear CIR interpolation between bounding probes | **14.7 %** | **5.1 %** |
| one-tap ZF | 332 % | 191 % |

Interpolation between the probes is doing the heavy lifting, and the residual is the
within-frame drift (the same signature `PERFORMANCE.md` reports: EVM grows 6 % → 16 % across a
block). This is why the next change is mid-block CIR adaptation, not more taps.

## 6.3 AWGN only, L=12

Es/N0 = 10 / 20 / 30 / 40 dB → block EVM = 35.1 / 11.6 / 3.7 / 1.18 %. Theory for BPSK gives
31.6 / 10 / 3.16 / 1.0: the gap (~0.9 dB) is the cost of a 12-tap model estimated from a
32-symbol probe (9 residual degrees of freedom). **If your EVM does not fall ~10 dB per 10 dB of
SNR, you are not noise-limited: look for a model error before touching the decoder.**

---

Previous: [05-cost.md](05-cost.md)
Next: [07-fft-equaliser.md](07-fft-equaliser.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

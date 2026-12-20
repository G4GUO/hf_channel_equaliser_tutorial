---
title: "1. What the modem has to equalise"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 2
of: 16
prev: "00-quick-answer.md"
next: "02-model-and-maths.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 1. What the modem has to equalise

## 1.1 The waveform in numbers

MIL-STD-188-110D Appendix D is a family of single-carrier serial-tone waveforms, 3–48 kHz wide in
3 kHz steps, 75 bit/s to 240 kbit/s. Two facts drive every equaliser decision:

- **Symbol rate is 0.8 × bandwidth**: 3 kHz → 2400 Bd, 6 kHz → 4800 Bd, 12 kHz → 9600 Bd,
  24 kHz → 19200 Bd, 48 kHz → 38400 Bd (table `sr_off` in `ctabs.cpp`; the waveform occupies
  3 kHz per 3 kHz of bandwidth around a suppressed carrier, with a sub-carrier offset per
  Table D-I, 1800 Hz at 2400 Bd).
- **The modulation is single-carrier** — BPSK, QPSK, 8PSK, 16/32/64/256QAM — so the receiver
  sees classic inter-symbol interference (ISI). There is no cyclic prefix and no OFDM. (OFDM was
  rejected in NATO standardisation because its PAPR cost 1.4–1.8 dB of amplifier back-off.)

## 1.2 Frame structure: the only clean channel observation you get

After the preamble, the burst is a repeat of

```
... | mini-probe (K known symbols) | data block (U symbols) | mini-probe (K) | data block (U) | ...
```

- Preamble: known sequence for sync, mode word and coarse carrier offset; in the reference
  receiver it is `10·winpre[bw]` symbols (320 symbols = 133 ms at 3 kHz).
- K = `ksym[bw][wn]`, U = `usym[bw][wn]` (Appendix D tables, coded in `ctabs.cpp`), number of frames per
  interleaver block = `iinfo[bw][wn][ilen].n_frames`.
- One mini-probe precedes **every** data block, so the CIR is observable once per frame.

Representative values (Appendix D values as coded in `ctabs.cpp`; bandwidth index 0..11):

| bandwidth | Rs (Bd) | WID 5 K / U | WID 10 K / U | frames (medium interleaver, WID 10) | frame time K+U |
|---|---|---|---|---|---|
| 3 kHz | 2400 | 32 / 256 | 32 / 256 | 16 | 120 ms |
| 6 kHz | 4800 | 68 / 544 | 68 / 544 | 16 | 127 ms |
| 12 kHz | 9600 | 128 / 1024 | 128 / 1024 | 16 | 120 ms |
| 24 kHz | 19200 | 272 / 2176 | 272 / 2176 | 16 | 127 ms |
| 48 kHz | 38400 | 512 / 2560 | 512 / 2560 | 16 | 80 ms |

**WID 0 (Walsh)** is the exception: it has no mini-probes. 32-chip (3–24 kHz) or 64-chip Walsh
symbols follow the preamble directly; its receiver is a rake / matched filter that re-estimates
the channel from decided codewords, not an ISI equaliser.

## 1.3 Why the numbers are awkward

- **Delay in symbols = delay_ms × Rs / 1000.** 2 ms at 2400 Bd is **4.8 symbols**. A
  T-spaced CIR can only put taps at integer symbol lags, so the fractional-delay response is a
  sinc sampled at lags 0..L−1: **the window length, not the sample spacing, is what decides how
  much of that sinc survives.** 4.8 symbols needs at least ~10–12 taps to be represented
  decently (measured §8.2), and 8 taps is at the edge.
- **Probe budget.** A probe of K symbols observed T-spaced gives K−L+1 rows of useful
  observations for L taps (rows 0..L−2 carry the tail of the previous data block and are
  skipped). The LS problem needs K−L+1 ≥ L+2, i.e. **K ≥ 2L+1**; with K=32 the ceiling is
  L=15. This is a hard ceiling, not a tuning choice: `eq_est_cir()` rejects `L > K/2`
  (`appd_rx.cpp:322`) and the reference checks `rows < L+2`.
- **Doppler vs frame length.** Coherence time T_c ≈ 1/(4 f_d): 1 Hz Doppler → ~0.25 s. A
  256-symbol block is 107 ms, and the probe-to-probe spacing is 120 ms. So the channel changes
  by of order 40 % of a coherence time *inside* one block. That is why the CIR must be
  interpolated across the block, and why a probe-only receiver has a floor at all.

---

Previous: [00-quick-answer.md](00-quick-answer.md)
Next: [02-model-and-maths.md](02-model-and-maths.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

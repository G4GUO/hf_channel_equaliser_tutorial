---
title: "8. Testing: what to measure, in which order, and how to read it"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 9
of: 16
prev: "07-fft-equaliser.md"
next: "09-baseline.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 8. Testing: what to measure, in which order, and how to read it

## 8.1 The harness and the switches

Reference harness in the repo (`tests/sample_loopback.cpp`, `make sampletest` / `eqtest`):

```
make RADIO=0 -j8 obj/sampletest obj/eqtest
./obj/eqtest
SAMPLE_CHAN=poor SAMPLE_EBN0=8 SAMPLE_TRIALS=30 APPDRX_EQ=2 ./obj/sampletest 0 5
```

| env | values | meaning |
|---|---|---|
| `SAMPLE_CHAN` | `awgn`, `quiet`, `moderate`, `poor`/`disturbed`, `nvis`, `lowlat`, `static3`, `static3b`, `static48a`, `static48b` | F.1487 Watterson two-path, or Table D-LXV static profiles (`hfchan.cpp:105-145`) |
| `SAMPLE_EBN0` | dB | Es/N0 (Eb/N0 for BPSK; the standard's in-band SNR converts by `Eb/N0 = SNR − 10 log10(m·R·Rs/B)`, Rs/B = 0.8) |
| `SAMPLE_TRIALS`, `SAMPLE_CHAN_SEED`, `SAMPLE_CFO`, `SAMPLE_DELAY_MS`, `SAMPLE_DOPPLER_HZ` | | trials, pin a fading realisation, carrier offset, override delay/Doppler |
| `APPDRX_EQ` | 0 / 1 / 2 | one-tap / DFE / block MMSE |
| `APPDRX_EQL`, `APPDRX_EQTH`, `APPDRX_EQTV`, `APPDRX_EQIT`, `APPDRX_EQITER`, `APPDRX_EQLW`, `APPDRX_EQPH`, `APPDRX_EQT2` | | force L, threshold, interpolation off, DD passes, decoder-feedback pass, per-symbol LLR weight, phase gain, T vs T/2 probe-fit diagnostic |

## 8.2 The measurement ladder (do not skip steps)

0. **Sanity gate.** Noiseless single path through the whole chain:
   `mean|rx − tx_symbols|² < 1e-3`. If it fails, nothing below is meaningful.
1. **Unit tests of the solvers** (`eqtest`): constant CIR (σ²=0 → 0/256 errors, σ²=0.01 →
   0/256), prior re-solve, time-varying interpolation (constant-CIR shows 84/256 errors,
   interpolated 0/256), posterior-variance diagonal vs finite differences (≤1.5e-7).
2. **Genie-CIR NMSE**: bypass sync, estimate the CIR from a known channel with integer taps,
   compare `H_hat(f)` to the analytic `H(f)`; report NMSE in dB per SNR. Healthy: ~1 dB per dB
   down to a floor set by `n_obs − n_taps`.
3. **Delay sweep at high SNR (30–40 dB)**: integer lags 0/2/5/8/10 symbols and the same at
   +0.25/+0.5/+0.75 fractional offsets, plus one delay just outside the window.
   - EVM flat with SNR, worst at mid-fractional delays → CIR truncation (window too short).
   - EVM ~70 % at one delay only → window edge; extend L or add fractional-delay awareness.
   - EVM floor only with equal-power paths → null filling; regularisation too weak / MMSE run
     as ZF.
4. **Static profiles** (`static3` = 3 paths 0/3/9 ms, `static3b` = 0/2/4.5 ms, `static48a` = 4 paths
   0/1.5/3/4 ms, `static48b` = 0/2.5/4 ms; `hfchan.cpp:126-145`): Doppler-free, so they separate
   model order from tracking. At 3 kHz the 9 ms path of `static3` is 21.6 symbols — beyond the
   K=32 ceiling L≤15, so it cannot be fully represented T-spaced. Expect ~5e-1 BER if the window
   is too short; `2.2e-3` after the adaptive-L change (`PERFORMANCE.md`).
5. **Fading waterfalls** (`moderate`, `poor`, 8/10/12/.../40 dB, 30 trials): block error count
   vs Eb/N0. A floor that does not move with SNR is a structural limit: suspect (a) within-frame
   CIR drift (interpolation already applied? then mid-block update), (b) stale/incorrect path
   alignment in a fading realisation (pin seeds to check), (c) fractional delay truncation.
6. **Conformance matrix**: every 3 kHz waveform 0–13 × interleavers (US/S/M/L) × {AWGN, Poor} at
   the Table D-LXIV required SNR for BER ≤ 1e-5. Reference results (ten bursts/cell): AWGN met
   for most modes; Poor met only for WID 1; WID 8–12 fail with EVM ~25 % where the constellation
   needs ~2 %.

## 8.3 Reading the result: the four signatures

| observation | cause | fix |
|---|---|---|
| EVM falls 10 dB per 10 dB SNR | noise-limited | LLR scaling / decoder, not the equaliser |
| EVM flat vs SNR, grows with delay fractionality | T-spaced truncation | longer/adaptive L; fractionally spaced model only if L is maxed out |
| EVM flat vs SNR, grows across the block | channel tracking | interpolate CIR (done), then mid-block DD CIR update |
| EVM exploded to >100 % at one seed/trial | path alignment / fade outage / window edge | pin the seed, log the CIR, check leading-path lag |

Never quote decision-directed EVM as link quality without saying so: when decisions are wrong
the "reference constellation" is wrong too and the number is optimistic.

## 8.4 Wideband caution (24–48 kHz)

The reference equaliser is a 3 kHz-derived design and its constants show it:

- adaptive L candidates stop at 15 (`appd_rx.cpp:771`), `EQ_MAX_TAPS = 32` (`:247`),
  `eq_cir_len()` clamps to [8, 20] (`:309-315`);
- but at 48 kHz (38400 Bd) the 2 ms Poor delay is **76.8 symbols**, and the 4.5 ms static
  profile is 154 symbols. The window cannot represent the standard's wideband channels.
- at 48 kHz a probe of K=512 allows L up to 255 — so the *probe* is not the limit; the
  hard-coded candidate list is. Widen candidates (`L` to ~`K/2` but bounded by `EQ_MAX_TAPS`)
  and re-measure before believing any wideband result.

---

Previous: [07-fft-equaliser.md](07-fft-equaliser.md)
Next: [09-baseline.md](09-baseline.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

---
title: "Practical HF equalisation for MIL-STD-188-110D Appendix D modems"
subtitle: "A tutorial for an AI agent about to implement, port, review or improve a receive equaliser"
version: 1.1
date: 2026-12-20
audience: [ai-agent, engineer]
status: "complete; measured against commit 70aaf49"
applies_to:
  standard: "MIL-STD-188-110D Appendix D"
  reference: "G4GUO/smodem-linux, branch streaming-modem, commit 70aaf49"
  file: "smodem/appd_rx.cpp"
companion_files:
  - ref_eq.py
  - ref_eq_output.txt
  - HF_Equaliser_Tutorial_for_Agents.pdf
start_here: "Section 0 (quick-answer card), then section 3 (choose the engine), then the matching step in section 4"
core_claims:
  - "Implement block MMSE (T-spaced, banded LDL^H, CIR interpolated between the bounding mini-probes): APPDRX_EQ=2 in appd_rx.cpp."
  - "The shipped default APPDRX_EQ=0 is a one-tap zero-forcing gain, not the equaliser."
  - "Probe budget: K >= 2L + 1; for K=32 the CIR window is L <= 15."
  - "A DFE (APPDRX_EQ=1) fails on multipath: 30/30 bad blocks on the F.1487 Poor channel."
  - "The present floor is within-frame CIR drift; the next step is a decision-directed CIR update from re-encoded symbols."
  - "FFT equalisation is possible without a cyclic prefix (section 7): circulant block solve (edge wrap costs ~2x EVM at 3 kHz) or overlap-save FFT-FIR with an nf-1 guard (~110x cheaper at 48 kHz, nf~4L; needs nf>200 on equal-power nulls)."
sections:
  - file: "00-quick-answer.md"
    title: "0. Quick-answer card"
    part: 1
  - file: "01-what-to-equalise.md"
    title: "1. What the modem has to equalise"
    part: 2
  - file: "02-model-and-maths.md"
    title: "2. The model and the maths you actually need"
    part: 3
  - file: "03-choosing.md"
    title: "3. Choosing the equaliser: taxonomy and decision rules"
    part: 4
  - file: "04-implementation.md"
    title: "4. How to implement it, step by step"
    part: 5
  - file: "05-cost.md"
    title: "5. Cost, memory, latency, numerics"
    part: 6
  - file: "06-worked-example.md"
    title: "6. Worked example (`ref_eq.py`) — run it, then read the numbers"
    part: 7
  - file: "07-fft-equaliser.md"
    title: "7. FFT-based equalisation of the serial-tone waveform: a practical example"
    part: 8
  - file: "08-testing.md"
    title: "8. Testing: what to measure, in which order, and how to read it"
    part: 9
  - file: "09-baseline.md"
    title: "9. What the reference implementation achieves today (measured)"
    part: 10
  - file: "10-failure-modes.md"
    title: "10. Failure modes to avoid (each one is a real, measured mistake)"
    part: 11
  - file: "11-acceptance-gates.md"
    title: "11. Acceptance gates for an equaliser change on App D"
    part: 12
  - file: "A-reference-implementation.md"
    title: "Appendix A — the reference implementation (`ref_eq.py`)"
    part: 13
  - file: "B-file-line-index.md"
    title: "Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`)"
    part: 14
  - file: "C-glossary.md"
    title: "Appendix C — glossary for terms you must not guess"
    part: 15
  - file: "sources.md"
    title: "Sources"
    part: 16
---

# Practical HF equalisation for MIL-STD-188-110D Appendix D modems

**A tutorial for an AI agent that is about to implement, port, review or improve one.**

Version 1.0, December 2026. Companion code: `ref_eq.py` (runnable, ~300 lines, no dependencies
beyond NumPy). Worked numbers come from that file (`ref_eq_output.txt`) and from the measured
results of a real implementation (`G4GUO/smodem-linux`, branch `streaming-modem`, commit
`70aaf49`, file `smodem/appd_rx.cpp`).

---

## 0. Quick-answer card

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

## 1. What the modem has to equalise

### 1.1 The waveform in numbers

MIL-STD-188-110D Appendix D is a family of single-carrier serial-tone waveforms, 3–48 kHz wide in
3 kHz steps, 75 bit/s to 240 kbit/s. Two facts drive every equaliser decision:

- **Symbol rate is 0.8 × bandwidth**: 3 kHz → 2400 Bd, 6 kHz → 4800 Bd, 12 kHz → 9600 Bd,
  24 kHz → 19200 Bd, 48 kHz → 38400 Bd (table `sr_off` in `ctabs.cpp`; the waveform occupies
  3 kHz per 3 kHz of bandwidth around a suppressed carrier, with a sub-carrier offset per
  Table D-I, 1800 Hz at 2400 Bd).
- **The modulation is single-carrier** — BPSK, QPSK, 8PSK, 16/32/64/256QAM — so the receiver
  sees classic inter-symbol interference (ISI). There is no cyclic prefix and no OFDM. (OFDM was
  rejected in NATO standardisation because its PAPR cost 1.4–1.8 dB of amplifier back-off.)

### 1.2 Frame structure: the only clean channel observation you get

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

### 1.3 Why the numbers are awkward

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

## 2. The model and the maths you actually need

### 2.1 T-spaced baseband model

After the receive front end (matched RRC, timing recovery), work at **one complex sample per
symbol**:

```
y[n] = Σ(l = 0..L-1) h[l] · s[n-l] + w[n]
```

`h[0..L-1]` is the complex CIR *including the TX RRC, the channel and the RX RRC*; `w` is
noise with variance σ² per complex sample. `L` is the window in symbols. Everything is causal:
`h[0]` is the earliest path. If the strongest path is the *delayed* one, the timing grid must
be advanced so that the leading path does not land at negative lags — a receiver that locks on
the delayed path sees a non-causal channel it cannot fit (`appd_rx.cpp:2017-2067`).

### 2.2 CIR estimation from the probe (least squares)

With probe symbols `p[0..K-1]` known and probe samples `y[0..K-1]`:

```
minimise  Σ(n = L-1 .. K-1) | y[n] − Σ(l) h[l] p[n-l] |²
```

Normal equations `G h = b`, with `G[i][j] = Σ_n conj(p[n-i]) p[n-j]` and
`b[i] = Σ_n conj(p[n-i]) y[n]` — a small L×L Hermitian system, solved by Gaussian elimination
with partial pivoting (`c_solve`, `appd_rx.cpp:271-302`). Add a ridge `1e-5 · tr(G)/L` to the
diagonal (the probe's autocorrelation is nearly identity but not exactly). The residual

```
σ² = Σ |y[n] − Σ_l h[l] p[n-l]|² / (rows − L)      rows = K − L + 1
```

is the noise-variance estimate used everywhere afterwards. **Do not skip the −L in the
denominator**: with K=32 and L=12 there are only 9 degrees of freedom, so σ² is a noisy
estimate by construction (that is why a 12-tap model from a 32-symbol probe is near the limit).

**Tap thresholding.** Taps whose magnitude is below `2.5 × sqrt(σ² / rows)` are set to zero
(`eq_threshold_cir`, `:369-377`): a tap that is 1 % of the main one, inverted by an equaliser,
only injects noise.

**Model order.** Do not fix L from the bandwidth alone. Choose it from evidence: fit the probe
at several candidate lengths and take the *smallest* whose residual is within 10 % of the best
(`estimate_cir_adaptive`, `:767-796`, candidates {6,8,10,12,13,14,15}). Longer windows fit
noise (measured: 3 kHz, L=12 costs about twice the errors of L=8 on a mild channel; in the toy
of §6 L=15 is worse than L=12 at every delay).

### 2.3 Block MMSE (the recommended engine)

The whole data block `s[0..U-1]` is estimated jointly from `y` of length `M = U + L − 1`:

```
minimise  ||H s − y||² + σ² ||s||²      (+ λ ||s − prior||²  for a prior pass)
```

`H` is the U×(U+L−1) Toeplitz convolution matrix, `H[m][j] = h[m−j]`. The normal matrix
`G = HᴴH + σ² I` is Hermitian and **banded with bandwidth L−1**:

```
G[i][i−d] = Σ_k conj(h[k]) h[k+d],     d = 0..L−1         (the same for every row, except edges)
b[i]      = Σ_l conj(h[l]) y[i+l]
```

so the whole solve is O(U·L²) with a banded LDLᴴ factorisation (no matrix inverse, no
iterative solver). With U=256, L=12 that is ~37 k complex multiply-accumulates per 120 ms
frame — microseconds of DSP. The diagonal of `G^-1` (posterior error variance per symbol) can
be had for the same order by Takahashi's recurrence (`eq_banded_inv_diag`, `:516-549`), which is
what lets you weight LLRs per symbol.

**Block edges are handled, not ignored.** The block samples `y[0..U-1]` contain the tail of the
preceding probe in their first L−1 entries; subtract it with the CIR you already have. Append
L−1 samples of the *following* probe to `y` (`y_ext`), subtract that probe's known contribution
using the CIR estimated at *that* probe, and the solver then sees the block's own convolution
tail rather than treating it as unknown. This is exact for the estimated channel.

### 2.4 Time-varying CIR across the block

The probe at the block start gives `h0`; the probe at the next frame gives `h1`. Build a CIR
per received sample:

```
hm[m][l] = h0[l] + λ[m]·(h1[l] − h0[l]),   λ[m] = clip( (m + (K−1)/2) / (U + K − 1), 0, 1 )
```

(linear), or a 3-point Lagrange fit through the previous, current and next probes for the QAM
modes where curvature matters (`:2376-2404`, default for 16/32/64/256QAM, `APPDRX_EQTQ=0`
disables). The normal matrix is still banded but no longer Toeplitz:
`G[i][i−d] = Σ_k conj(hm[i+k][k]) hm[i+k][k+d]`, `b[i] = Σ_a conj(hm[i+a][a]) y[i+a]`
(`appd_eq_block_solve_tv`, `:631-694`). This single change is worth a lot: measured 20×
lower BER on the Poor channel with interpolation off (`PERFORMANCE.md`), and in the toy
(§6.2) the EVM falls from ~26 % median to ~5 % median.

### 2.5 Post-equaliser bits

- **Slicing and LLRs.** Decide each equalised symbol against the *valid* constellation points
  (including the scrambler's phase offset); the max-log LLR for a bit is the difference of
  squared distances to the closest 0-point and the closest 1-point (`demod_soft`,
  `appd_rx.cpp:829-880`).
- **LLR scale.** Normalise each frame's LLRs to RMS = 3.0 unless per-symbol weighting is on;
  Viterbi metrics are only meaningful on a consistent scale across a fading frame
  (`:2604-2620`).
- **Residual phase.** A first-order decision-directed tracker after the equaliser:
  `θ += β · Im(z · conj(d)) / |d|²`, then rotate `z` by `−θ`, clamp |θ| ≤ 1.2 rad. **β = 0.02,
  not 0.1** (`:2558`): at 0.1 a few percent of decision errors on 256QAM random-walk the phase
  and turn 1.8e-3 BER into 2.4e-2; at 0.02 it halves the Poor-channel block error rate.

---

## 3. Choosing the equaliser: taxonomy and decision rules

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

## 4. How to implement it, step by step

Each step is written so you can write the code from it; the reference line numbers are in
`appd_rx.cpp` (commit `70aaf49`) and the companion `ref_eq.py` is a line-by-line Python
transliteration you can run and diff against.

### Step 0 — the receive front end and the probe grid

- Matched filter the `sps`-spaced stream with the RX RRC and sample at the symbol instant
  `sym_at_d(n, d)` with a fractional timing offset `d`; the equaliser works on those T-spaced
  symbols only.
- Per frame, find the best fractional timing offset over ±1.5 symbols in 0.05 steps by
  correlating the known probe (`appd_rx.cpp:2157-2170`). Slow timing drift across a long burst
  is real (resampler phase, filter group delay).
- At burst start, align the grid so the CIR is causal: shift the grid by the first offset whose
  probe residual is acceptable (otherwise a delayed strongest path lands at negative lags).
- Build the probe symbol vector `p[0..K-1]` from the standard's table (identical at every
  frame, except the long-interleaver variant where the long probe is used in the last frame).

### Step 1 — CIR estimate

```
for n = L-1 .. K-1:                       # skip the previous block's tail
    for i = 0 .. L-1:
        b[i]  += conj(p[n-i]) * y[n]
        for j:  G[i][j] += conj(p[n-i]) * p[n-j]
G += (1e-5 * tr(G) / L) * I
h = solve_with_partial_pivoting(G, b)     # c_solve
e = Σ_n |y[n] - Σ_l h[l] p[n-l]|²
σ² = e / (rows - L),  rows = K - L + 1
for l: if |h[l]| < thr * sqrt(σ² / rows): h[l] = 0      # thr default 2.5
```

Adaptive L (per frame): try L in {6,8,10,12,13,14,15}; take the smallest L whose σ² is within
10 % of the smallest σ² of the set; refit at that L; guard `L ≤ K/2` and `rows ≥ L+2`.
`APPDRX_EQL=<n>` overrides for experiments.

### Step 2 — block MMSE solve

Inputs: `yd` (U block samples), `y_tail` (first L−1 samples of the next probe), `h` (block-start
CIR), `σ²`, `U`, `L`.

```
y_ext[0 .. U-1]   = yd
y_ext[U .. U+L-2] = y_tail
for m = 0 .. L-2:                         # the preceding probe's tail into the first L-1 samples
    for l = m+1 .. L-1:  y_ext[m] -= h[l] * p[K + m - l]
for m = U .. U+L-2:                       # the following probe's head into the appended tail
    k = m - U
    for l = 0 .. min(k, L-1):  y_ext[m] -= h_next[l] * p_next[k - l]

# normal equations, banded
G[i][i-d] = Σ_k conj(h[k]) h[k+d]        # d = 0..L-1, band width L-1
b[i]      = Σ_l conj(h[l]) y_ext[i+l]
G /= ||h||²;  b /= ||h||²;  G[i][i] += σ² / ||h||²
s = banded_LDLH_solve(G, b, L)            # O(U L²), no inverse
```

Then the time-varying version: estimate `h1` from the next probe, interpolate `hm[m]` (linear
or 3-point Lagrange), and assemble the same `G`, `b` from `hm` instead of `h`
(`G[i][i-d] = Σ_k conj(hm[i+k][k]) hm[i+k][k+d]`, `b[i] = Σ_a conj(hm[i+a][a]) y_ext[i+a]`).
Keep one solver for both (`hm` constant = constant-CIR case) — or keep both as the reference
does.

LDLᴴ factorisation, per `eq_banded_solve` (`:457-510`): for j = 0..U−1 compute
`d = G[j][j] − Σ_k |L[j][k]|² D[k]`, bail if `d ≤ 1e-12`, then fill the band of column j;
forward-solve `L u = b`, divide by D, back-solve `Lᴴ s = u`. Validate against a dense
`np.linalg.solve` once (`ref_eq.py` does exactly this; max error 1e-15).

### Step 3 — prior passes

- **Decision-directed (default one pass).** Slice `s` to the nearest valid constellation point
  (with the scrambler's per-symbol offset), check the gate: if `Σ|s−d|² > 0.25·Σ|d|²`, skip
  the pass. Otherwise re-solve with `prior = d`, `λ = 8σ²` (default; `APPDRX_EQLAM` scales it).
  Re-solve means: add `λ` to the diagonal of G, add `λ·prior` to b.
- **Decoder feedback (optional, default off).** Decode the block (Viterbi), re-encode the
  recovered payload to symbols, and re-solve with `prior = re-encoded`, `λ = σ² · 1.0`
  (`APPDRX_EQILAM`). Guard: if decoding failed, do not use it. A useful experiment is the
  "oracle" variant: re-solve with the *true* transmitted symbols as prior to bound how much
  the feedback could ever be worth (`APPDRX_EQORACLE`).

### Step 4 — slicing, LLRs, scaling

- Slice, then max-log LLRs against the valid points.
- Default frame normalisation: scale LLRs so that the frame's RMS is 3.0.
- Optional: per-symbol weight `1/var[u]` from the posterior-variance diagonal (clamp at 1e4);
  skip the RMS normalisation when the per-symbol weighting is absolute.

### Step 5 — residual phase tracker (post-equaliser)

```
d  = nearest point to z
th += beta * Im(z · conj(d)) / |d|²        # beta = 0.02 (code default)
clip th to ±1.2 rad; rotate z by −th before slicing
```

Per symbol, after the equaliser. This absorbs residual carrier phase left by the preamble CFO
estimate. It does not track frequency (the slope is still the preamble's single estimate —
per-probe frequency tracking is an open item).

### Step 6 — the one-tap path (keep it as fallback)

```
g = Σ(i) y[i] conj(p[i]) / Σ(i) |p[i]|²
z[n] = y[n] conj(g) / |g|²
```

Corrects gain and phase only. Use it when: AWGN/flat bench, CIR estimation failed (singular G,
too few probe rows), or the payload is WID 0-style with no probes. Report the failure honestly
when the channel has multipath — this path is why the all-default bench hides the equaliser.

### Step 7 — DFE design (only if you need it as a diagnostic)

```
# feedforward: finite MMSE, R + σ²I
A[j][j2] = Σ_l h[l] conj(h[l−(j−j2)]) + σ² δ[j][j2]     (Nf × Nf)
rhs[0] = h[0];  w = solve(A + 1e-6 tr/L I, rhs)
normalise: c0 = Σ w[j] h[?] so wanted symbol has unit gain, zero phase
# feedback: post-cursor taps of the cascade c[m] = Σ_j conj(w[j]) h[m-j], m = 1..Nb
bb[k] = c[k+1]
# run: z[u] = Σ_j conj(w[j]) r[u-j] − Σ_k conj(bb[k]) d[u-1-k]
```

`Nf = L+8`, `Nb = L−1`. Initialise the history from the probe samples/symbols. This is not
the joint MMSE-DFE normal equations on purpose (they are ill-conditioned when the CIR has
near-zero taps). Expect error propagation; the reference has it as `APPDRX_EQ=1`.

---

## 5. Cost, memory, latency, numerics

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

## 6. Worked example (`ref_eq.py`) — run it, then read the numbers

The companion script simulates the 3 kHz geometry (Rs = 2400 Bd, K=32, U=256, RRC β=0.35 with
matched filtering, fractional-delay channel, block MMSE with banded LDLᴴ, linear CIR
interpolation between probes). No decoding: it measures EVM of the equalised symbols against the
transmitted symbols. `python ref_eq.py` → `ref_eq_output.txt`.

### 6.1 Static two-path, 40 dB Es/N0, EVM (%) of the equaliser output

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

### 6.2 Fading: F.1487 Poor (2 ms, 1 Hz Doppler), L=12, 6 trials × 2 frames

| equaliser | EVM rms | EVM median |
|---|---|---|
| block MMSE, CIR held fixed per block | 44.4 % | 25.8 % |
| block MMSE, linear CIR interpolation between bounding probes | **14.7 %** | **5.1 %** |
| one-tap ZF | 332 % | 191 % |

Interpolation between the probes is doing the heavy lifting, and the residual is the
within-frame drift (the same signature `PERFORMANCE.md` reports: EVM grows 6 % → 16 % across a
block). This is why the next change is mid-block CIR adaptation, not more taps.

### 6.3 AWGN only, L=12

Es/N0 = 10 / 20 / 30 / 40 dB → block EVM = 35.1 / 11.6 / 3.7 / 1.18 %. Theory for BPSK gives
31.6 / 10 / 3.16 / 1.0: the gap (~0.9 dB) is the cost of a 12-tap model estimated from a
32-symbol probe (9 residual degrees of freedom). **If your EVM does not fall ~10 dB per 10 dB of
SNR, you are not noise-limited: look for a model error before touching the decoder.**

---

## 7. FFT-based equalisation of the serial-tone waveform: a practical example

The engines in §2–§4 all live in the time domain. This section works the alternative —
equalising with an FFT. It is a real option for this waveform, with two caveats that
are easy to miss. Code: `fft_block_mmse()`, `lmmse_fir_design()`, `overlap_save_fir()`,
`fir_fde_chunked()`, `fft_compare()` and `fir_nf_sweep()` in `ref_eq.py`; the numbers
below are printed by `python ref_eq.py` (`ref_eq_output.txt`).

### 7.1 What "FFT-based" can mean here, and what Appendix D does not give you

Two different things go by the name:

1. **A frequency-domain block solver** — the DFT-domain version of §2.3: one FFT of the
   block, one complex multiply per bin, one IFFT. O(N log N) instead of O(U L²), five
   lines of code.
2. **An FFT-applied FIR equaliser** ("overlap-save FDE") — design a short linear
   equaliser `w[0..nf−1]` per frame from the CIR, then apply it to the received symbol
   stream by overlap-save FFT filtering: one forward FFT + one IFFT per `nfft − nf + 1`
   output symbols.

What the waveform does **not** give you is a cyclic prefix or an OFDM block, and you
cannot add one: the transmitter is fixed. A per-bin weight assumes circular
convolution; the serial-tone stream is linear convolution. Both recipes therefore have
to manufacture the missing structure — recipe 1 into the block solver's unknown vector,
recipe 2 into the guard between FFT windows.

### 7.2 Recipe 1: the circulant (per-bin) block solver

Use the same `y_ext` as §4 Step 2 (data block plus `L−1` samples of the next probe, both
probe contributions subtracted), zero-pad `h` and `y_ext` to `nfft = U + L − 1`, then

```
S_hat[k] = conj(H[k]) * Y[k] / (|H[k]|^2 + sigma2),   k = 0 .. nfft-1
s_hat    = IFFT(S_hat)[0 .. U-1]
```

The whole equaliser:

```python
def fft_block_mmse(y_ext, h, sigma2, U, nfft=None):
    N = nfft or len(y_ext)
    H = np.fft.fft(h, N)                        # CIR zero-padded to N
    Y = np.fft.fft(y_ext, N)                    # block + tail, zero-padded to N
    S = np.conj(H) * Y / (np.abs(H) ** 2 + sigma2)
    return np.fft.ifft(S)[:U]
```

The weight `conj(H)/(|H|² + σ²)` is the MMSE equaliser for unit-variance symbols and
noise variance σ². In matrix terms it solves the *circulant* normal equations
`(CᴴC + σ²I) s = Cᴴ y`, with `C` the circulant convolution matrix — not the Toeplitz
(banded) system of §2.3. Consequences:

- the unknown vector is implicitly `nfft` long: the trailing `L−1` samples (the block's
  convolution tail) are free unknowns instead of zeros, so the estimate wraps around
  the block edge;
- the interior agrees with the banded solver (mean |Δ| = 1.3e-4 per symbol on a
  noiseless 40 dB block); the **edge `L−1` symbols** carry the wrap.

Measured (static 2 ms channel = 4.8 symbols, 40 dB, `L = 12`, `U = 256`, 6 trials ×
2 frames): **9.85 % EVM rms for the FFT block against 4.99 % for the banded solver**.
The gap scales as `L/U`; at 24 kHz (`U = 2176`, `L = 15`) it is well under 1 %, which is
why recipe 1 is a sensible wideband answer and a poor 3 kHz one.

### 7.3 Recipe 2: design a short FIR in the time domain, apply it with FFTs

This is the structure behind single-carrier FDE ("overlap-save FDE") in systems with no
cyclic prefix. Three parts.

**(a) Design the FIR (once per frame, or per sub-block).** Find the `nf` taps `w`
minimising

```
E | sum(j=0..nf-1) conj(w[j]) * y[k + D - j]  -  s[k] |^2
```

with `D` a design delay you choose. The normal equations are Toeplitz:

```
R w = p,   R[a][b] = rho[a-b] + sigma2 * delta[a][b],   rho[d] = sum(l) h[l] conj(h[l+d])
           p[j] = h[D - j]   (for 0 <= D-j < L, else 0)
```

Solve with Levinson–Durbin (O(nf²); `nf = 48` is ~1 k multiply-adds, cheaper than one
FFT) or with FFT-based circulant embedding. **Choose `D` by evaluating the achievable
MMSE `1 − Re(pᴴ w)` over the candidate delays and taking the minimum** — not by eye:
for `nf = 48` on the 4.8-symbol channel the achievable MMSE varies from 0.075
(`D = 0`) to 0.25 (`D = 46`), a 3× spread that shows up directly as EVM.

**(b) Apply it by overlap-save.** With `taps = conj(w)` and `nfft ≥ 2·nf`:

```
step = nfft - nf + 1
buf  = [nf-1 zeros, ys]                    # ys = received T-spaced symbol stream
for w = 0, 1, ...:                         # window start = w * step
    seg = buf[w*step .. w*step + nfft - 1]
    z   = IFFT( FFT(seg) * FFT(taps, nfft) )
    keep z[nf-1 .. nfft-1]                 # nf-1 outputs are the guard, discard them
s_hat[m] = conv[K + m + D]                 # K = index of the first data symbol in ys
```

Two things to note. The filter runs **through** the probe — no probe subtraction and no
block edges at all; the probe only supplies `h`. And the guard is `nf − 1`, the
*equaliser's* memory — not `L − 1`, the channel's. Taking the per-bin weight of §7.2
(whose impulse response is as long as its FFT window) and overlap-saving it with an
`L−1` guard is the classic mistake: measured **112 % EVM** on the static 2 ms case,
because the wrap of the equaliser's own tail is not discarded.

**(c) Bias and LLRs.** The linear MMSE output is shrunk by `α = Re(pᴴ w) = 1 − mmse`.
Divide by `α` before slicing (unbiased), or pass `α` into the LLR scaling of §2.5.

**Filter length is a design choice with consequences.** Measured EVM rms (%) on the
static 2 ms (equal-power two-path) channel at 40 dB, `L = 12`:

| nf | 32 | 48 | 64 | 96 | 192 | 384 | infinite-length linear MMSE floor |
|---|---|---|---|---|---|---|---|
| EVM rms % | 33.4 | 27.8 | 23.7 | 20.0 | 15.0 | 12.4 | 7.3 |

Deep spectral nulls (two equal-power paths) make the MMSE equaliser's impulse response
long: `nf = 4L` is nowhere near converged on this channel. With a 6 dB weaker echo,
`nf = 48` gives 1.78 % against a 1.26 % floor; with a 10 dB weaker echo, 1.52 % against
1.07 %. So `nf ≈ 4L` is fine on typical multipath and not on a null.

**Time variation.** Re-design `w` every 64 symbols from the CIR interpolated between the
current and the next probe (`fir_fde_chunked`): four designs per frame, negligible cost.
Measured on F.1487 Poor (2 ms, 1 Hz Doppler, 40 dB, `nf = 48`): EVM **44.2 % rms** with
one design per frame → **12.9 % rms / 6.0 % median** with the re-design — the same
territory as the per-sample time-varying banded solver (14.7 % / 5.1 %).

### 7.4 Measured comparison

Static 2 ms (4.8 symbols), 40 dB, `L = 12`, `U = 256`, 6 trials × 2 frames:

| equaliser | EVM rms % | EVM median % |
|---|---|---|
| banded block MMSE, CIR interpolated (reference, §2.4) | 4.99 | 4.80 |
| FFT circulant block solve, `nfft = U+L−1` | 9.85 | 8.80 |
| FFT-FIR `nf = 48`, overlap-save, one design per frame | 27.83 | 26.95 |
| FFT-FIR `nf = 48`, re-designed every 64 symbols | 27.77 | 26.59 |
| naive overlap-save of the per-bin weight, guard `L−1` | 112.3 | 106.4 |

F.1487 Poor (2 ms, 1 Hz Doppler), 40 dB, `L = 12`, `nf = 48`:

| equaliser | EVM rms % | EVM median % |
|---|---|---|
| banded block MMSE, per-sample CIR interpolation | 14.69 | 5.06 |
| FFT circulant block solve, constant CIR | 44.84 | 26.34 |
| FFT-FIR `nf = 48`, one design per frame | 44.22 | 26.58 |
| FFT-FIR `nf = 48`, re-designed every 64 symbols | 12.85 | 6.03 |
| naive overlap-save of the per-bin weight | 51.13 | 36.24 |

Read the tables: (i) the circulant solver loses ~2× EVM at 3 kHz purely at the block
edges; (ii) the per-bin weight cannot be overlap-saved with an `L−1` guard; (iii) the
FIR route is 27 % at `nf = 48` on an equal-power two-path channel until either `nf`
grows past ~200 or the channel has no deep null; (iv) once the CIR is re-interpolated
every 64 symbols, the FFT-FIR matches the banded reference on the fading channel
(12.9 % against 14.7 % rms); (v) the banded block solver beats the infinite-length
linear MMSE floor (4.99 % against 7.3 %) because the probe symbols at both ends are
known: it is a joint estimate using the probes, not just an equaliser.

### 7.5 Cost: complex multiply–accumulates per frame

Formulas: banded ≈ `U·L² + 2UL`; FFT-FIR ≈ `nf²` (design) + `nwin · 2·(nfft/2 · log2 nfft
+ nfft)` with `nf = 4L`, `nfft` the next power of two ≥ `2·nf`, `nwin = ceil(U/(nfft−nf+1))`;
circulant block ≈ `3·(N/2 · log2 N + N)`, `N` the next power of two ≥ `U+L−1`.

| case | U | L | nf | nfft | windows | banded | FFT-FIR | ratio |
|---|---|---|---|---|---|---|---|---|
| 3 kHz (WID 5/8/10) | 256 | 12 | 48 | 128 | 4 | 43,008 | 6,912 | 6.2× |
| 24 kHz (WID 8/10) | 2176 | 15 | 60 | 128 | 32 | 554,880 | 40,464 | 13.7× |
| 48 kHz, L capped at 15 | 2560 | 15 | 60 | 128 | 38 | 652,800 | 47,376 | 13.8× |
| 48 kHz, L = 80 (2 ms channel) | 2560 | 80 | 320 | 1024 | 4 | 16,793,600 | 151,552 | 110× |

### 7.6 When to use which

- **3 kHz** (`U = 256`, `L ≤ 15`): keep the banded block MMSE. 43 k MAC per 120 ms
  frame is nothing; the FFT block costs 2× EVM (edge wrap) and the FIR needs 200+ taps
  to match on equal-power multipath. Use the 5-line FFT block only as a cross-check.
- **Wideband 24–48 kHz**, once §8.4's window and candidate-list limits are fixed so `L`
  can follow the delay spread (2 ms at 38.4 kBd is 77 symbols, so `L ≈ 80`): the banded
  solve is `U L² ≈ 17 M` MAC per frame; the FFT-FIR is ~110× cheaper and is the
  structure to use.
- **Latency**: the block solver needs the next probe's first `L−1` symbols before it can
  emit a block (one frame look-ahead); the FFT-FIR is causal with delay `D ≤ nf−1` and
  can emit symbol by symbol.
- **Hardware**: if the DSP has an FFT accelerator, the FFT-FIR application is the natural
  fit; keep the probe LS (a small `L×L` solve) in the time domain.
- **Do not** use the per-bin weight with an `L−1` overlap-save guard, and do not choose
  the FIR design delay by eye — both fail measurably.

## 8. Testing: what to measure, in which order, and how to read it

### 8.1 The harness and the switches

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

### 8.2 The measurement ladder (do not skip steps)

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

### 8.3 Reading the result: the four signatures

| observation | cause | fix |
|---|---|---|
| EVM falls 10 dB per 10 dB SNR | noise-limited | LLR scaling / decoder, not the equaliser |
| EVM flat vs SNR, grows with delay fractionality | T-spaced truncation | longer/adaptive L; fractionally spaced model only if L is maxed out |
| EVM flat vs SNR, grows across the block | channel tracking | interpolate CIR (done), then mid-block DD CIR update |
| EVM exploded to >100 % at one seed/trial | path alignment / fade outage / window edge | pin the seed, log the CIR, check leading-path lag |

Never quote decision-directed EVM as link quality without saying so: when decisions are wrong
the "reference constellation" is wrong too and the number is optimistic.

### 8.4 Wideband caution (24–48 kHz)

The reference equaliser is a 3 kHz-derived design and its constants show it:

- adaptive L candidates stop at 15 (`appd_rx.cpp:771`), `EQ_MAX_TAPS = 32` (`:247`),
  `eq_cir_len()` clamps to [8, 20] (`:309-315`);
- but at 48 kHz (38400 Bd) the 2 ms Poor delay is **76.8 symbols**, and the 4.5 ms static
  profile is 154 symbols. The window cannot represent the standard's wideband channels.
- at 48 kHz a probe of K=512 allows L up to 255 — so the *probe* is not the limit; the
  hard-coded candidate list is. Widen candidates (`L` to ~`K/2` but bounded by `EQ_MAX_TAPS`)
  and re-measure before believing any wideband result.

---

## 9. What the reference implementation achieves today (measured)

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

## 10. Failure modes to avoid (each one is a real, measured mistake)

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

## 11. Acceptance gates for an equaliser change on App D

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

## Appendix A — the reference implementation (`ref_eq.py`)

`ref_eq.py` is a self-contained transliteration of `appd_rx.cpp`'s estimator, thresholding,
adaptive length, banded block MMSE, time-varying interpolation and one-tap path.  It also carries the FFT-based examples of §7: `fft_block_mmse` (circulant block solve),
`lmmse_fir_design` / `best_lmmse_fir` (Toeplitz MMSE FIR design with delay search),
`overlap_save_fir` (overlap-save FFT application), `fir_fde_chunked` (sub-block CIR
re-interpolation), `overlap_save_fde` (the naive guard-`L−1` variant that fails) and
`fft_compare` / `fir_nf_sweep` (the §7 tables). Read it in this
order: `estimate_cir` (≈ `:320-364`) → `threshold_cir` → `estimate_adaptive` (≈ `:767-796`) →
`banded_ldlh` (≈ `:457-510`) → `block_mmse` (≈ `:560-622`) → `block_mmse_tv` (≈ `:631-694`) →
`run_case` (the frame loop → `appd_rx_process_impl`).

Things deliberately different: single constellation (BPSK data, QPSK probe), no decoder, no
phase tracker, no window function beyond the RRC, and `sps = 8` with a long RRC (span 24) to
keep the pulse truncation floor below 0.2 %. The output quoted in §6 is `ref_eq_output.txt`.

## Appendix B — file:line index (commit `70aaf49`, `smodem/appd_rx.cpp`)

| what | function | lines |
|---|---|---|
| CIR length rule | `eq_cir_len` | 309–315 |
| LS CIR estimate + σ² | `eq_est_cir` | 320–364 |
| tap threshold | `eq_threshold_cir` | 369–377 |
| DFE design (FFE + post-cursor FBF) | `eq_dfe_design` | 387–452 |
| banded LDLᴴ solve | `eq_banded_solve` | 457–510 |
| diagonal of G^-1 (Takahashi) | `eq_banded_inv_diag` | 516–549 |
| block MMSE (constant CIR) | `appd_eq_block_solve` | 560–622 |
| block MMSE (time-varying) | `appd_eq_block_solve_tv` | 631–694 |
| T vs T/2 probe-fit diagnostic | `probe_model_residual` | 700–760 |
| adaptive CIR length | `estimate_cir_adaptive` | 767–796 |
| slicer (incl. scrambler offset) | `eq_decide` | 800–827 |
| max-log LLR | `demod_soft` | 836–880 |
| causal grid alignment | in `appd_rx_process_impl` | 2017–2067 |
| mode select (default 0) | | 2101–2102 |
| DFE/ CIR estimate per frame | | 2223–2239 |
| block solve + edges | | 2277–2412 |
| DD pass + gate | | 2420–2454 |
| decoder-feedback pass | | 2457–2463 |
| phase tracker (β=0.02) | | 2558–2562 |
| LLR frame normalisation | | 2604–2620 |

## Appendix C — glossary for terms you must not guess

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

## Sources

- MIL-STD-188-110D and its Appendix D waveform tables (K, U, interleaver, D-LXIV points).
- ITU-R F.1487 (Watterson model, Quiet/Moderate/Poor/NVIS presets).
- `G4GUO/smodem-linux`, branch `streaming-modem`, commit `70aaf49`: `smodem/appd_rx.cpp`,
  `smodem/ctabs.cpp`, `smodem/hfchan.cpp`, `EQUALISER.md`, `PERFORMANCE.md`,
  `tests/sample_loopback.cpp`, `tests/eq_block_test.cpp`.

---
title: "2. The model and the maths you actually need"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 3
of: 16
prev: "01-what-to-equalise.md"
next: "03-choosing.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 2. The model and the maths you actually need

## 2.1 T-spaced baseband model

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

## 2.2 CIR estimation from the probe (least squares)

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

## 2.3 Block MMSE (the recommended engine)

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

## 2.4 Time-varying CIR across the block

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

## 2.5 Post-equaliser bits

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

Previous: [01-what-to-equalise.md](01-what-to-equalise.md)
Next: [03-choosing.md](03-choosing.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

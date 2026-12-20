---
title: "4. How to implement it, step by step"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 5
of: 16
prev: "03-choosing.md"
next: "05-cost.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 4. How to implement it, step by step

Each step is written so you can write the code from it; the reference line numbers are in
`appd_rx.cpp` (commit `70aaf49`) and the companion `ref_eq.py` is a line-by-line Python
transliteration you can run and diff against.

## Step 0 — the receive front end and the probe grid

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

## Step 1 — CIR estimate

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

## Step 2 — block MMSE solve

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

## Step 3 — prior passes

- **Decision-directed (default one pass).** Slice `s` to the nearest valid constellation point
  (with the scrambler's per-symbol offset), check the gate: if `Σ|s−d|² > 0.25·Σ|d|²`, skip
  the pass. Otherwise re-solve with `prior = d`, `λ = 8σ²` (default; `APPDRX_EQLAM` scales it).
  Re-solve means: add `λ` to the diagonal of G, add `λ·prior` to b.
- **Decoder feedback (optional, default off).** Decode the block (Viterbi), re-encode the
  recovered payload to symbols, and re-solve with `prior = re-encoded`, `λ = σ² · 1.0`
  (`APPDRX_EQILAM`). Guard: if decoding failed, do not use it. A useful experiment is the
  "oracle" variant: re-solve with the *true* transmitted symbols as prior to bound how much
  the feedback could ever be worth (`APPDRX_EQORACLE`).

## Step 4 — slicing, LLRs, scaling

- Slice, then max-log LLRs against the valid points.
- Default frame normalisation: scale LLRs so that the frame's RMS is 3.0.
- Optional: per-symbol weight `1/var[u]` from the posterior-variance diagonal (clamp at 1e4);
  skip the RMS normalisation when the per-symbol weighting is absolute.

## Step 5 — residual phase tracker (post-equaliser)

```
d  = nearest point to z
th += beta * Im(z · conj(d)) / |d|²        # beta = 0.02 (code default)
clip th to ±1.2 rad; rotate z by −th before slicing
```

Per symbol, after the equaliser. This absorbs residual carrier phase left by the preamble CFO
estimate. It does not track frequency (the slope is still the preamble's single estimate —
per-probe frequency tracking is an open item).

## Step 6 — the one-tap path (keep it as fallback)

```
g = Σ(i) y[i] conj(p[i]) / Σ(i) |p[i]|²
z[n] = y[n] conj(g) / |g|²
```

Corrects gain and phase only. Use it when: AWGN/flat bench, CIR estimation failed (singular G,
too few probe rows), or the payload is WID 0-style with no probes. Report the failure honestly
when the channel has multipath — this path is why the all-default bench hides the equaliser.

## Step 7 — DFE design (only if you need it as a diagnostic)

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

Previous: [03-choosing.md](03-choosing.md)
Next: [05-cost.md](05-cost.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

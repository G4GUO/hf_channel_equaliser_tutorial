---
title: "7. FFT-based equalisation of the serial-tone waveform: a practical example"
series: "HF equaliser tutorial for MIL-STD-188-110D Appendix D modems"
part: 8
of: 16
prev: "06-worked-example.md"
next: "08-testing.md"
index: "index.md"
applies_to: "G4GUO/smodem-linux streaming-modem, commit 70aaf49"
---
# 7. FFT-based equalisation of the serial-tone waveform: a practical example

The engines in §2–§4 all live in the time domain. This section works the alternative —
equalising with an FFT. It is a real option for this waveform, with two caveats that
are easy to miss. Code: `fft_block_mmse()`, `lmmse_fir_design()`, `overlap_save_fir()`,
`fir_fde_chunked()`, `fft_compare()` and `fir_nf_sweep()` in `ref_eq.py`; the numbers
below are printed by `python ref_eq.py` (`ref_eq_output.txt`).

## 7.1 What "FFT-based" can mean here, and what Appendix D does not give you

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

## 7.2 Recipe 1: the circulant (per-bin) block solver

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

## 7.3 Recipe 2: design a short FIR in the time domain, apply it with FFTs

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

## 7.4 Measured comparison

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

## 7.5 Cost: complex multiply–accumulates per frame

Formulas: banded ≈ `U·L² + 2UL`; FFT-FIR ≈ `nf²` (design) + `nwin · 2·(nfft/2 · log2 nfft
+ nfft)` with `nf = 4L`, `nfft` the next power of two ≥ `2·nf`, `nwin = ceil(U/(nfft−nf+1))`;
circulant block ≈ `3·(N/2 · log2 N + N)`, `N` the next power of two ≥ `U+L−1`.

| case | U | L | nf | nfft | windows | banded | FFT-FIR | ratio |
|---|---|---|---|---|---|---|---|---|
| 3 kHz (WID 5/8/10) | 256 | 12 | 48 | 128 | 4 | 43,008 | 6,912 | 6.2× |
| 24 kHz (WID 8/10) | 2176 | 15 | 60 | 128 | 32 | 554,880 | 40,464 | 13.7× |
| 48 kHz, L capped at 15 | 2560 | 15 | 60 | 128 | 38 | 652,800 | 47,376 | 13.8× |
| 48 kHz, L = 80 (2 ms channel) | 2560 | 80 | 320 | 1024 | 4 | 16,793,600 | 151,552 | 110× |

## 7.6 When to use which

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

---

Previous: [06-worked-example.md](06-worked-example.md)
Next: [08-testing.md](08-testing.md)
Index: [index.md](index.md) · Full text: [../equaliser_tutorial_agent.md](../equaliser_tutorial_agent.md)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ref_eq.py -- minimal T-spaced, probe-aided block-MMSE equaliser for a
MIL-STD-188-110D-App-D-like frame: [probe K][data U][probe K]...

Mirrors the algorithms in smodem/appd_rx.cpp:
  eq_est_cir     -> estimate_cir()      least squares on the known probe
  eq_threshold   -> threshold_cir()     zero taps below thr * stderr
  appd_eq_block_solve -> block_mmse()   banded normal equations, LDL^H
  one-tap ZF     -> one_tap()           g = sum y conj(p)/sum|p|^2

Run:  python ref_eq.py            (prints the learning table)
      python ref_eq.py --demo     (one worked frame, verbose)
"""
from __future__ import annotations

import numpy as np

SPS = 8          # samples per symbol in the front end
SPAN = 24        # RRC span in symbols (long: keeps the pulse truncation floor < 0.2 %)
BETA = 0.35      # RRC roll-off
K = 32           # mini-probe symbols (3 kHz, WID 2..10)
U = 256          # data symbols per frame (3 kHz, WID 5/8/10)
RS = 2400.0      # symbol rate, Hz (3 kHz bandwidth)
FS = RS * SPS


def rrc_taps(span=SPAN, sps=SPS, beta=BETA):
    """Root-raised-cosine pulse, length span*sps+1, unit energy."""
    t = (np.arange(span * sps + 1) - span * sps / 2) / sps
    h = np.zeros_like(t)
    for i, ti in enumerate(t):
        if abs(ti) < 1e-12:
            h[i] = 1.0 - beta + 4 * beta / np.pi
        elif abs(abs(ti) - 1 / (4 * beta)) < 1e-12:
            h[i] = (beta / np.sqrt(2)) * ((1 + 2 / np.pi) * np.sin(np.pi / (4 * beta)) +
                                          (1 - 2 / np.pi) * np.cos(np.pi / (4 * beta)))
        else:
            num = np.sin(np.pi * ti * (1 - beta)) + 4 * beta * ti * np.cos(np.pi * ti * (1 + beta))
            den = np.pi * ti * (1 - (4 * beta * ti) ** 2)
            h[i] = num / den
    return h / np.sqrt(np.sum(h ** 2))


H_RRC = rrc_taps()


def pulse_shape(symbols: np.ndarray) -> np.ndarray:
    """Upsample by SPS and filter with the TX RRC (delay = SPAN*SPS/2 samples)."""
    up = np.zeros(len(symbols) * SPS, dtype=complex)
    up[::SPS] = symbols
    return np.convolve(up, H_RRC, mode="full")


def channel(sig: np.ndarray, delays_ms, gains, doppler_hz=0.0, fs=FS, seed=0):
    """Apply the HF channel to a complex baseband stream at fs.
    Each path: fading gain (Gaussian Doppler PSD, 2-sigma = doppler_hz) *
    fractionally delayed copy.  n out = len(sig)."""
    out = np.zeros(len(sig), dtype=complex)
    n = len(sig)
    rng = np.random.default_rng(seed)
    for d_ms, g in zip(delays_ms, gains):
        tau = d_ms * 1e-3 * fs                       # fractional delay in samples
        i0 = int(np.floor(tau)); frac = tau - i0
        # sinc interpolation of the fractional delay (ideal delay line)
        if frac < 1e-9:
            d = np.concatenate([np.zeros(i0), sig])[:n]
        else:
            m = np.arange(-32, 33)
            w = np.sinc(m - frac)
            w /= w.sum()
            ds = np.convolve(sig, w, mode="same")
            d = np.concatenate([np.zeros(i0), ds])[:n]
        if doppler_hz > 0:
            # sum of sinusoids ~ Gaussian Doppler PSD with 2-sigma = doppler_hz
            t = np.arange(n) / fs
            nu = rng.normal(0.0, doppler_hz / 2.0, 200)
            ph = rng.uniform(0, 2 * np.pi, 200)
            a = rng.normal(0, 1, 200); a /= np.sqrt(np.sum(a ** 2))
            f = np.sum(a[None, :] * np.exp(1j * (2 * np.pi * nu[None, :] * t[:, None] + ph[None, :])), axis=1)
            d = d * f
        out += g * d
    return out / np.sqrt(np.sum(np.abs(gains) ** 2))


def downconvert(stream: np.ndarray, nsym: int, best_delay: float = 0.0):
    """Matched filter, then sample once per symbol at the pulse centre.
    Returns nsym complex symbols beginning at sample offset best_delay."""
    mf = np.convolve(stream, H_RRC[::-1], mode="full")    # matched filter (same h: RRC is symmetric)
    # TX RRC group delay = SPAN*SPS/2; the matched-filter convolution adds the same again
    # -> symbol k sits at SPAN*SPS + k*SPS (+ best_delay, which sync would provide)
    idx = SPAN * SPS + np.arange(nsym) * SPS + best_delay
    idx = np.round(idx).astype(int)
    idx = idx[(idx >= 0) & (idx < len(mf))]
    return mf[idx]


# ------------------------------------------------------------------ estimator
def estimate_cir(y: np.ndarray, p: np.ndarray, L: int, ridge=1e-5):
    """Least-squares CIR of length L from probe samples y and probe p.
    Rows n < L-1 are skipped (they carry the previous block's tail).  Dense
    normal equations G h = b, ridge on the diagonal, Gaussian elimination with
    partial pivoting.  Returns (h, sigma2)."""
    rows = len(y) - (L - 1)
    if L < 1 or L > K // 2 or rows < L + 2:
        return None, None
    G = np.zeros((L, L), dtype=complex)
    b = np.zeros(L, dtype=complex)
    for n in range(L - 1, len(y)):
        pv = p[n - L + 1: n + 1][::-1]           # [p[n], p[n-1], ... p[n-L+1]]
        G += np.outer(np.conj(pv), pv)
        b += np.conj(pv) * y[n]
    tr = np.real(np.trace(G))
    G += (ridge * tr / L) * np.eye(L)
    h = np.linalg.solve(G, b)                     # same answer as c_solve()
    # residual and noise variance (dof = rows - L)
    e = 0.0
    for n in range(L - 1, len(y)):
        acc = np.dot(h, p[n - L + 1: n + 1][::-1])
        e += abs(y[n] - acc) ** 2
    sig2 = e / (rows - L)
    return h, sig2


def threshold_cir(h: np.ndarray, sig2: float, rows: int, thr=2.5):
    nh = np.sqrt(sig2 / rows)
    h = h.copy()
    h[np.abs(h) < thr * nh] = 0.0
    return h


def estimate_adaptive(y, p, cand=(6, 8, 10, 12, 13, 14, 15)):
    """Smallest L whose probe residual is within 10% of the best (appd_rx.cpp
    estimate_cir_adaptive)."""
    best_L, best = None, None
    for L in cand:
        if L > K // 2:
            continue
        h, s2 = estimate_cir(y, p, L)
        if h is None:
            continue
        if best is None or s2 < best:
            best, best_L = s2, L
    if best_L is None:
        return None, None, None
    chosen = best_L
    for L in cand:
        if L > K // 2:
            continue
        h, s2 = estimate_cir(y, p, L)
        if h is not None and s2 <= best * 1.10:
            chosen = L
            break
    h, s2 = estimate_cir(y, p, chosen)
    return chosen, h, s2


# ------------------------------------------------------------------ solvers
def banded_ldlh(G: np.ndarray, b: np.ndarray, L: int):
    """Solve (G) s = b for Hermitian banded G of bandwidth L-1 (G[i, j] stored
    dense here).  LDL^H factorisation + forward/back substitution, O(N L^2)."""
    N = len(b)
    Lm = np.zeros((N, L), dtype=complex)   # Lm[i, i-k] = L[i, i-k]
    D = np.zeros(N)
    for j in range(N):
        d = G[j, j].real
        for k in range(max(0, j - L + 1), j):
            ljk = Lm[j, j - k]
            d -= D[k] * (ljk.real ** 2 + ljk.imag ** 2)
        if d <= 1e-12:
            return None
        D[j] = d
        for i in range(j + 1, min(N, j + L)):
            a = G[i, j]
            for k in range(max(0, i - L + 1), j):
                lik = Lm[i, i - k]
                ljk = Lm[j, j - k]
                a -= D[k] * lik * np.conj(ljk)
            Lm[i, i - j] = a / d
    # L u = b
    u = b.astype(complex).copy()
    for i in range(N):
        for k in range(max(0, i - L + 1), i):
            u[i] -= Lm[i, i - k] * u[k]
    u /= D
    # L^H s = u
    s = u.copy()
    for i in range(N - 1, -1, -1):
        for k in range(i + 1, min(N, i + L)):
            s[i] -= np.conj(Lm[k, k - i]) * s[k]
    return s


def block_mmse(y: np.ndarray, h: np.ndarray, sigma2: float, N: int,
               prior=None, lam: float = 0.0):
    """min_s ||H s - y||^2 + sigma2 ||s||^2 [+ lam ||s-prior||^2], y has N+L-1
    samples (the data block plus the tail of the next probe, probe already
    subtracted).  Returns s (length N)."""
    L = len(h)
    hn2 = float(np.sum(np.abs(h) ** 2))
    G = np.zeros((N, N), dtype=complex)
    b = np.zeros(N, dtype=complex)
    # H is the N x N Toeplitz convolution matrix, H[m, j] = h[m-j]; then
    # G = H^H H is Hermitian banded: G[i+d, i] = sum_k conj(h[k]) h[k+d].
    # b = H^H y: b[i] = sum_l conj(h[l]) y[i+l],  y has N+L-1 samples.
    for d in range(L):
        c = np.sum(np.conj(h[:L - d]) * h[d:])    # sum_k conj(h[k]) h[k+d]
        for i in range(N - d):
            G[i + d, i] = c
            G[i, i + d] = np.conj(c)
    for i in range(N):
        m = min(L, len(y) - i)
        b[i] = np.sum(np.conj(h[:m]) * y[i: i + m])
    if prior is not None and lam > 0:
        b += lam * prior
        G += lam * np.eye(N)
    G /= hn2
    b /= hn2
    G += (sigma2 / hn2) * np.eye(N)
    return banded_ldlh(G, b, L)


def block_mmse_tv(y: np.ndarray, hm: np.ndarray, sigma2: float, N: int,
                  prior=None, lam: float = 0.0):
    """Time-varying block MMSE (appd_eq_block_solve_tv): hm[m, l] is the CIR
    seen by received sample m, y has M = N+L-1 samples."""
    L = hm.shape[1]
    M = hm.shape[0]
    en = float(np.mean(np.sum(np.abs(hm) ** 2, axis=1)))
    if en <= 0:
        return None
    G = np.zeros((N, N), dtype=complex)
    b = np.zeros(N, dtype=complex)
    for i in range(N):
        amax = min(M - 1 - i, L - 1)
        for d in range(0, min(i, L - 1) + 1):
            k = np.arange(0, amax - d + 1)
            if len(k) == 0:
                continue
            a = np.sum(np.conj(hm[i + k, k]) * hm[i + k, k + d])
            G[i, i - d] = a
            if d:
                G[i - d, i] = np.conj(a)
        m = min(L, M - i)
        a_idx = np.arange(m)
        b[i] = np.sum(np.conj(hm[i + a_idx, a_idx]) * y[i:i + m])
    if prior is not None and lam > 0:
        b += lam * prior
        G += lam * np.eye(N)
    G /= en
    b /= en
    G += (sigma2 / en) * np.eye(N)
    return banded_ldlh(G, b, L)


def one_tap(yp: np.ndarray, p: np.ndarray, ydata: np.ndarray):
    """g = sum y conj(p) / sum |p|^2 ; z = y conj(g)/|g|^2."""
    g = np.sum(yp * np.conj(p)) / np.sum(np.abs(p) ** 2)
    return ydata * np.conj(g) / (abs(g) ** 2)


# ------------------------------------------------------------------ FFT-based equalisers
def fft_block_mmse(y_ext, h, sigma2, U, nfft=None):
    """Circulant (FFT) block MMSE equaliser -- the frequency-domain sibling of
    block_mmse().  H = FFT(h zero-padded to nfft); per-bin weight
    W[k] = conj(H[k]) / (|H[k]|^2 + sigma2); IFFT; keep the first U samples.
    nfft = U + L - 1 makes the forward model exact (the zero-padded block is a
    linear convolution), but the normal matrix is circulant, not banded: the
    equaliser wraps round the block edge."""
    M = len(y_ext)
    N = nfft or M
    H = np.fft.fft(h, N)
    Y = np.fft.fft(y_ext, N)
    S = np.conj(H) * Y / (np.abs(H) ** 2 + sigma2)
    return np.fft.ifft(S)[:U]


def lmmse_fir_design(h, sigma2, nf, delay):
    """Delay-D finite-length linear MMSE equaliser for the CIR h.
    Minimises E|sum_j conj(w[j]) y[k+D-j] - s[k]|^2.  R is Hermitian Toeplitz
    with first column rho[d] = sum_l h[l] conj(h[l+d]) (+ sigma2 on d=0) and
    p[j] = h[D-j].  Returns (w, mmse) with mmse = 1 - Re(p^H w) = the residual
    error power the filter achieves."""
    L = len(h)
    rho = np.zeros(nf, complex)
    for d in range(min(nf, L)):
        rho[d] = np.sum(h[:L - d] * np.conj(h[d:]))
    rho[0] = rho[0].real + sigma2
    T = np.empty((nf, nf), complex)
    for a in range(nf):
        for b in range(a + 1):
            T[a, b] = rho[a - b]
            T[b, a] = np.conj(rho[a - b])
    p = np.zeros(nf, complex)
    for j in range(nf):
        l = delay - j
        if 0 <= l < L:
            p[j] = h[l]
    w = np.linalg.solve(T, p)
    return w, float(1.0 - np.real(np.vdot(p, w)))


def best_lmmse_fir(h, sigma2, nf):
    """Pick the design delay that minimises the MMSE (do not choose it by eye)."""
    if nf <= 64:
        delays = list(range(nf))
    else:
        delays = sorted(set([0, nf // 8, nf // 4, nf // 3, nf // 2, 3 * nf // 4]))
    best = None
    for d in delays:
        w, mmse = lmmse_fir_design(h, sigma2, nf, d)
        if best is None or mmse < best[2]:
            best = (w, d, mmse)
    return best


def overlap_save_fir(ys, w, nfft):
    """Apply FIR taps conj(w) (length nf) to the stream ys by overlap-save:
    returns conv[t] = sum_j conj(w[j]) ys[t-j] for t = 0 .. len(ys)-1 (zero
    before t = 0), one forward FFT per nfft window, nfft - (nf-1) outputs kept
    per window.  This is the part that makes the equaliser 'FFT-based'."""
    taps = np.conj(w)
    nf = len(taps)
    step = nfft - (nf - 1)
    if step <= 0:
        raise ValueError("nfft must exceed nf - 1")
    W = np.fft.fft(taps, nfft)
    buf = np.concatenate([np.zeros(nf - 1, dtype=complex), ys])
    nwin = int(np.ceil(len(ys) / step))
    need = nwin * step + (nf - 1)
    if len(buf) < need:
        buf = np.concatenate([buf, np.zeros(need - len(buf), dtype=complex)])
    out = []
    for k in range(nwin):
        seg = buf[k * step: k * step + nfft]
        z = np.fft.ifft(np.fft.fft(seg) * W)
        out.extend(z[nf - 1:])
    return np.asarray(out[:len(ys)])


def fir_fde_stream(rs, off, h, sigma2, nf, nfft, delay=None):
    """Filter the received symbol stream rs (data block starts at index
    off = K) with the LMMSE FIR of length nf and return the U data estimates."""
    w, d, _ = best_lmmse_fir(h, sigma2, nf) if delay is None else (*lmmse_fir_design(h, sigma2, nf, delay), delay)
    if delay is not None:
        w, _, _ = lmmse_fir_design(h, sigma2, nf, delay)
        d = delay
    conv = overlap_save_fir(rs, w, nfft)
    return conv[off + d: off + d + U], d


def fir_fde_chunked(rs, off, h0, h1, sigma2, U, nf=48, nfft=128, blk=64):
    """FFT-FIR equaliser with the CIR re-interpolated every blk symbols: the
    cheap way to give an FFT equaliser time-variation (re-design w on each
    sub-block, apply by overlap-save)."""
    out = np.zeros(U, dtype=complex)
    for c in range(0, U, blk):
        b = min(blk, U - c)
        lam = (c + 0.5 * b) / float(U)
        hb = h0 + lam * (h1 - h0)
        w, d, _ = best_lmmse_fir(hb, sigma2, nf)
        conv = overlap_save_fir(rs, w, nfft)
        out[c:c + b] = conv[off + c + d: off + c + d + b]
    return out


def fft_compare(delay_ms=(0.0, 2.0), L_fixed=12, doppler=0.0, seed=1, nframes=2,
                ntrials=6, ebno_db=40.0, phase_deg=40.0, nf=48, nfft=128):
    """EVM (%) of the time-domain block MMSE against the FFT-based variants on
    the same frames."""
    g1 = np.exp(1j * np.deg2rad(phase_deg))
    keys = ("td_tv", "fft_block", "fir", "fir_tv", "os_naive")
    acc = {k: [] for k in keys}
    delays = []
    for t in range(ntrials):
        r2 = np.random.default_rng(seed + 1000 * t)
        probes, datas = [], []
        for f in range(nframes + 1):
            p_, d_ = make_frame(r2)
            probes.append(p_); datas.append(d_)
        syms = []
        for f in range(nframes):
            syms += [probes[f], datas[f]]
        syms.append(probes[nframes])
        syms = np.concatenate(syms)
        tx = pulse_shape(syms)
        glist = [1.0] if len(delay_ms) == 1 else [1.0, g1]
        rx = channel(tx, delay_ms, glist, doppler_hz=doppler, seed=seed + t)
        if ebno_db is not None:
            snr = 10 ** (ebno_db / 10)
            sig = np.sqrt(1.0 / (2 * snr))
            rx = rx + sig * (r2.normal(size=len(rx)) + 1j * r2.normal(size=len(rx)))
        rs = downconvert(rx, len(syms))[:len(syms)]
        off = 0
        for f in range(nframes):
            yp = rs[off: off + K]
            yd = rs[off + K: off + K + U]
            ytail = rs[off + K + U: off + K + U + K]
            p_ = probes[f]
            Lc = L_fixed
            h, s2 = estimate_cir(yp, p_, Lc)
            if h is None:
                off += K + U
                continue
            h = threshold_cir(h, s2, K - Lc + 1)
            yext = np.concatenate([yd, ytail[: Lc - 1]])
            for m in range(Lc - 1):
                for l in range(m + 1, Lc):
                    yext[m] -= h[l] * p_[K + m - l]
            prn = probes[f + 1]
            for m in range(U, min(len(yext), U + Lc - 1)):
                k = m - U
                for l in range(0, min(k + 1, Lc)):
                    yext[m] -= h[l] * prn[k - l]
            h1, s2b = estimate_cir(ytail, prn, Lc)
            if h1 is None:
                h1 = h
            h1 = threshold_cir(h1, s2b if s2b else s2, K - Lc + 1)
            M = U + Lc - 1
            lam = np.clip((np.arange(M) + 0.5 * (K - 1)) / (U + K - 1), 0.0, 1.0)
            hm = h[None, :] + lam[:, None] * (h1 - h)[None, :]
            # extend the stream with zeros so the last block's look-ahead taps exist
            rs_pad = np.concatenate([rs, np.zeros(nfft, dtype=complex)])
            est = {}
            est["td_tv"] = block_mmse_tv(yext, hm, s2, U)
            est["fft_block"] = fft_block_mmse(yext, h, s2, U, nfft=M)
            e_fir, d_fir = fir_fde_stream(rs_pad, off + K, h, s2, nf, nfft)
            est["fir"] = e_fir
            delays.append(d_fir)
            est["fir_tv"] = fir_fde_chunked(rs_pad, off + K, h, h1, s2, U, nf=nf, nfft=nfft)
            est["os_naive"] = overlap_save_fde(yext, h, s2, 128, U)
            for k, v in est.items():
                acc[k].append(np.mean(np.abs(v - datas[f]) ** 2) /
                              np.mean(np.abs(datas[f]) ** 2))
            off += K + U
    out = {}
    for k in keys:
        v = np.asarray(acc[k])
        out[k] = (100.0 * np.sqrt(np.mean(v)), 100.0 * np.median(np.sqrt(v)))
    out["mean_delay"] = float(np.mean(delays)) if delays else 0.0
    return out


def overlap_save_fde(y_ext, h, sigma2, nfft, U):
    """Naive overlap-save of the per-bin MMSE weight: multiply each nfft window
    by W = conj(H)/(|H|^2+sigma2) and discard only L-1 outputs.  Wrong (see the
    tutorial): the weight's impulse response is as long as the window."""
    L = len(h)
    step = nfft - (L - 1)
    H = np.fft.fft(h, nfft)
    W = np.conj(H) / (np.abs(H) ** 2 + sigma2)
    buf = np.concatenate([np.zeros(L - 1, dtype=complex), y_ext])
    nwin = int(np.ceil(U / step))
    need = nwin * step + (L - 1)
    if len(buf) < need:
        buf = np.concatenate([buf, np.zeros(need - len(buf), dtype=complex)])
    out = []
    for w in range(nwin):
        seg = buf[w * step: w * step + nfft]
        z = np.fft.ifft(np.fft.fft(seg) * W)
        out.extend(z[L - 1:])
    return np.asarray(out[:U])


# ------------------------------------------------------------------ frame simulation
def make_frame(rng, U=U):
    probe = rng.choice([1 + 0j, -1 + 0j, 1j, -1j], K)     # known QPSK probe
    data = rng.choice([1 + 0j, -1 + 0j], U)               # BPSK data
    return probe, data


def run_case(delay_ms=(0.0, 2.0), L_fixed=None, doppler=0.0, seed=1,
             nframes=2, ntrials=6, ebno_db=40.0, tv=True, phase_deg=40.0):
    """One configuration.  Returns RMS and median EVM (%) for the one-tap ZF
    path and the block-MMSE path, plus the mean CIR length used."""
    g1 = np.exp(1j * np.deg2rad(phase_deg))
    e1, eb, Ls = [], [], []
    for t in range(ntrials):
        r2 = np.random.default_rng(seed + 1000 * t)
        probes, datas = [], []
        for f in range(nframes + 1):
            p_, d_ = make_frame(r2)
            probes.append(p_); datas.append(d_)
        syms = []
        for f in range(nframes):
            syms += [probes[f], datas[f]]
        syms.append(probes[nframes])
        syms = np.concatenate(syms)
        tx = pulse_shape(syms)
        glist = [1.0] if len(delay_ms) == 1 else [1.0, g1]
        rx = channel(tx, delay_ms, glist, doppler_hz=doppler, seed=seed + t)
        if ebno_db is not None:
            snr = 10 ** (ebno_db / 10)
            sig = np.sqrt(1.0 / (2 * snr))
            rx = rx + sig * (r2.normal(size=len(rx)) + 1j * r2.normal(size=len(rx)))
        rs = downconvert(rx, len(syms))
        rs = rs[:len(syms)]
        off = 0
        for f in range(nframes):
            yp = rs[off: off + K]
            yd = rs[off + K: off + K + U]
            ytail = rs[off + K + U: off + K + U + K]
            p_ = probes[f]
            z1 = one_tap(yp, p_, yd)
            e1.append(np.mean(np.abs(z1 - datas[f]) ** 2) / np.mean(np.abs(datas[f]) ** 2))
            if L_fixed is not None:
                Lc = L_fixed
                h, s2 = estimate_cir(yp, p_, Lc)
            else:
                Lc, h, s2 = estimate_adaptive(yp, p_)
            if h is None:
                off += K + U
                continue
            h = threshold_cir(h, s2, K - Lc + 1)
            yext = np.concatenate([yd, ytail[: Lc - 1]])
            for m in range(Lc - 1):
                for l in range(m + 1, Lc):
                    yext[m] -= h[l] * p_[K + m - l]
            prn = probes[f + 1]
            for m in range(U, min(len(yext), U + Lc - 1)):
                k = m - U
                for l in range(0, min(k + 1, Lc)):
                    yext[m] -= h[l] * prn[k - l]
            if tv:
                h1, s2b = estimate_cir(ytail, prn, Lc)
                if h1 is None:
                    h1 = h
                h1 = threshold_cir(h1, s2b if s2b else s2, K - Lc + 1)
                M = U + Lc - 1
                t0 = -0.5 * (K - 1)
                span = U + K - 1
                lam = np.clip((np.arange(M) - t0) / span, 0.0, 1.0)
                hm = h[None, :] + lam[:, None] * (h1 - h)[None, :]
                sb = block_mmse_tv(yext, hm, s2, U)
            else:
                sb = block_mmse(yext, h, s2, U)
            if sb is not None:
                eb.append(np.mean(np.abs(sb - datas[f]) ** 2) / np.mean(np.abs(datas[f]) ** 2))
                Ls.append(Lc)
            off += K + U
    def stats(v):
        if not v:
            return float("nan"), float("nan")
        return 100.0 * np.sqrt(np.mean(v)), 100.0 * np.median(np.sqrt(v))
    r1, m1 = stats(e1)
    rb, mb = stats(eb)
    return {"evm_one": r1, "med_one": m1, "evm_block": rb, "med_block": mb,
            "meanL": float(np.mean(Ls)) if Ls else None}


def lin_mmse_infinite(h, sigma2, N=4096):
    """The infinite-length linear MMSE equaliser's MSE (the floor any FIR of
    length nf converges to as nf grows): mean_omega sigma2/(|H|^2 + sigma2)."""
    H = np.fft.fft(h, N)
    return float(np.mean(sigma2 / (np.abs(H) ** 2 + sigma2)))


def fir_nf_sweep(nfs=(32, 48, 64, 96, 192, 384), delay_ms=(0.0, 2.0), doppler=0.0,
                 seed=1, nframes=2, ntrials=6, ebno_db=40.0, phase_deg=40.0):
    """FIR EVM rms (%) vs filter length nf on the same frames (static or fading)."""
    g1 = np.exp(1j * np.deg2rad(phase_deg))
    res = {nf: [] for nf in nfs}
    mmse_inf = []
    for t in range(ntrials):
        r2 = np.random.default_rng(seed + 1000 * t)
        probes, datas = [], []
        for f in range(nframes + 1):
            p_, d_ = make_frame(r2)
            probes.append(p_); datas.append(d_)
        syms = []
        for f in range(nframes):
            syms += [probes[f], datas[f]]
        syms.append(probes[nframes])
        syms = np.concatenate(syms)
        tx = pulse_shape(syms)
        glist = [1.0] if len(delay_ms) == 1 else [1.0, g1]
        rx = channel(tx, delay_ms, glist, doppler_hz=doppler, seed=seed + t)
        if ebno_db is not None:
            snr = 10 ** (ebno_db / 10)
            sig = np.sqrt(1.0 / (2 * snr))
            rx = rx + sig * (r2.normal(size=len(rx)) + 1j * r2.normal(size=len(rx)))
        rs = downconvert(rx, len(syms))[:len(syms)]
        rs_pad = np.concatenate([rs, np.zeros(1024, dtype=complex)])
        off = 0
        for f in range(nframes):
            yp = rs[off: off + K]
            p_ = probes[f]
            h, s2 = estimate_cir(yp, p_, 12)
            if h is None:
                off += K + U
                continue
            h = threshold_cir(h, s2, K - 12 + 1)
            mmse_inf.append(lin_mmse_infinite(h, s2))
            for nf in nfs:
                w, d, _ = best_lmmse_fir(h, s2, nf)
                nfft = 1 << int(np.ceil(np.log2(2 * nf)))
                conv = overlap_save_fir(rs_pad, w, nfft)
                est = conv[off + K + d: off + K + d + U]
                res[nf].append(np.mean(np.abs(est - datas[f]) ** 2) /
                               np.mean(np.abs(datas[f]) ** 2))
            off += K + U
    out = {nf: 100.0 * float(np.sqrt(np.mean(res[nf]))) for nf in nfs}
    out["inf"] = 100.0 * float(np.sqrt(np.mean(mmse_inf)))
    return out


def main():
    print("Geometry: 3 kHz, Rs = 2400 Bd, K = 32, U = 256, BPSK data, QPSK probe")
    print("Static two-path channel (equal power), Es/N0 = 40 dB, 2 frames x 6 trials\n")
    print(f"{'delay sym':>9} {'L=8':>7} {'L=12':>7} {'L=15':>7} {'adaptL':>7} {'adapt EVM':>10} {'1-tap':>8}")
    for d_ms in (0.0, 1.6667, 2.0, 3.3333):
        vals = [run_case(delay_ms=(0.0, d_ms), L_fixed=L)["evm_block"] for L in (8, 12, 15)]
        ra = run_case(delay_ms=(0.0, d_ms), L_fixed=None)
        r1 = run_case(delay_ms=(0.0, d_ms), L_fixed=8)
        print(f"{d_ms * RS / 1000:9.2f} {vals[0]:7.1f} {vals[1]:7.1f} {vals[2]:7.1f} "
              f"{ra['meanL']:7.1f} {ra['evm_block']:10.2f} {r1['evm_one']:8.1f}")

    print("\nF.1487 Poor (2 ms, 1 Hz Doppler), L = 12, 6 trials x 2 frames:")
    r_static = run_case(delay_ms=(0.0, 2.0), L_fixed=12, doppler=1.0, tv=False)
    r_tv = run_case(delay_ms=(0.0, 2.0), L_fixed=12, doppler=1.0, tv=True)
    print(f"  fixed CIR per frame : block EVM rms {r_static['evm_block']:5.1f}%  median {r_static['med_block']:5.1f}%")
    print(f"  linear CIR interp   : block EVM rms {r_tv['evm_block']:5.1f}%  median {r_tv['med_block']:5.1f}%")
    print(f"  one-tap ZF          : EVM rms {r_tv['evm_one']:6.1f}%  median {r_tv['med_one']:5.1f}%")

    print("\nAWGN only, L = 12 (EVM should fall 10 dB per 10 dB of Es/N0):")
    for snr in (10, 20, 30, 40):
        r = run_case(delay_ms=(0.0,), L_fixed=12, ebno_db=float(snr), tv=False)
        print(f"  Es/N0 {snr:2d} dB : block EVM {r['evm_block']:5.2f}%")

    print("\nFFT-based equalisers vs the banded time-domain block MMSE (EVM %, L = 12, nf = 48, nfft = 128):")
    names = [("td_tv", "block MMSE, banded solve + CIR interp (reference)"),
             ("fft_block", "FFT block, nfft = U+L-1 (circulant), const CIR"),
             ("fir", "LMMSE FIR + overlap-save FFT, const CIR per frame"),
             ("fir_tv", "LMMSE FIR + overlap-save, CIR re-interpolated every 64"),
             ("os_naive", "naive overlap-save of per-bin W, guard L-1 (fails)")]
    r_static_f = fft_compare(delay_ms=(0.0, 2.0), L_fixed=12, doppler=0.0, ebno_db=40.0)
    print("  static 2 ms (4.8 symbols), 40 dB Es/N0, 6 trials x 2 frames, mean FIR delay %.1f" % r_static_f["mean_delay"])
    for k, label in names:
        print(f"    {label:58s} rms {r_static_f[k][0]:7.2f}  median {r_static_f[k][1]:6.2f}")
    r_poor_f = fft_compare(delay_ms=(0.0, 2.0), L_fixed=12, doppler=1.0, ebno_db=40.0)
    print("  F.1487 Poor (2 ms, 1 Hz Doppler), 40 dB Es/N0, 6 trials x 2 frames, mean FIR delay %.1f" % r_poor_f["mean_delay"])
    for k, label in names:
        print(f"    {label:58s} rms {r_poor_f[k][0]:7.2f}  median {r_poor_f[k][1]:6.2f}")

    print("\nFFT-FIR EVM vs filter length nf, static 2 ms (4.8 symbols), 40 dB, L = 12:")
    sw = fir_nf_sweep()
    for nf_ in (32, 48, 64, 96, 192, 384):
        print(f"  nf {nf_:3d}: FIR EVM rms {sw[nf_]:6.2f}%")
    print(f"  infinite-length linear MMSE floor for these CIRs: EVM {sw['inf']:5.2f}%")
    print("  (banded block MMSE on the same frames: EVM rms 4.99%)")


if __name__ == "__main__":
    main()

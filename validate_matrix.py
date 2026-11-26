"""Independent check of weil_matrix via the zero side of Weil's explicit formula.

On the zero side, QW(f, g) = sum over zeros 1/2 + i*gamma (gamma of both signs) of f_hat(gamma) conj(g_hat(gamma)), with
    V_n_hat(z) = 2 L^{-1/2} sin(zL/2) / (z - 2 pi n / L).
weil_matrix computes the same entries from the prime/Gamma side only, so agreement checks the implementation.
Zeros above T are replaced by the smooth density dN = log(t / 2pi) / 2pi dt. The remaining error is a constant
offset across all entries that decays like c/T, so it is extrapolated to T -> infinity.
"""
import json
import sys

import mpmath
import numpy as np
from scipy.integrate import quad

from weil_form import OUT, mp, weil_matrix
from zeros import load_zeros


def zero_side(lam2, N, n_zeros=300):
    L = np.log(lam2)
    a = 2 * np.pi * np.arange(-N, N + 1) / L
    gam = load_zeros(n_zeros + 1)
    g, T = gam[:n_zeros], (gam[n_zeros - 1] + gam[n_zeros]) / 2

    def vhat(z):  # rows: basis index, cols: z
        z = np.atleast_1d(z)
        return 2 / np.sqrt(L) * np.sin(z * L / 2) / (z[None, :] - a[:, None])

    M = vhat(g) @ vhat(g).T + vhat(-g) @ vhat(-g).T

    # tail: sin^2(zL/2) = (1 - cos(zL)) / 2 splits the integrand into a smooth and a cos-weighted part
    dens = lambda t: np.log(t / (2 * np.pi)) / (2 * np.pi)
    for i in range(2 * N + 1):
        for j in range(i, 2 * N + 1):
            r = lambda t: (4 / L) * (1 / ((t - a[i]) * (t - a[j])) + 1 / ((t + a[i]) * (t + a[j]))) * dens(t)
            smooth = quad(r, T, np.inf, limit=400)[0]
            osc = quad(r, T, np.inf, weight="cos", wvar=L, limlst=200)[0]
            M[i, j] += (smooth - osc) / 2
            M[j, i] = M[i, j]
    return M


if __name__ == "__main__":
    lam2 = int(sys.argv[1]) if len(sys.argv) > 1 else 13
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    mp.dps = 30
    T, _, _ = weil_matrix(mpmath.sqrt(lam2), N)
    P = np.array(T.tolist(), dtype=float)
    gam = load_zeros(301)
    # the zero side converges like c/T in the cutoff T; extrapolate the offset to T -> infinity
    rows = []
    for nz in (50, 100, 150, 200, 250, 299):
        D = P - zero_side(lam2, N, nz)
        rows.append({"n_zeros": nz, "T": float((gam[nz - 1] + gam[nz]) / 2), "offset": float(D.mean()), "spread": float(D.std())})
        print(rows[-1])
    Ts = np.array([r["T"] for r in rows])
    (c, d), *_ = np.linalg.lstsq(np.vstack([1 / Ts, np.ones_like(Ts)]).T, [r["offset"] for r in rows], rcond=None)
    print(f"offset ~ {c:.4f}/T + ({d:.2e}); entries up to {np.abs(P).max():.3f}")
    (OUT / "validation.json").write_text(json.dumps({"lambda2": lam2, "N": N, "max_entry": float(np.abs(P).max()),
                                                     "rows": rows, "c": float(c), "offset_at_infinity": float(d)}, indent=1))

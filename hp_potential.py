"""Hilbert-Polya experiment: find an even potential V(x) so that H = -d^2/dx^2 + V(x)
has eigenvalues gamma_1, gamma_2, ... (imaginary parts of the zeta zeros).

1. Smooth part: Abel-invert the WKB condition against the Riemann-von Mangoldt N(T).
2. Fluctuating part: Levenberg-Marquardt on the discretised operator to hit the first
   N_FIT zeros exactly (eigenvalue derivatives from Hellmann-Feynman).
3. Honest test: does the fitted operator predict the held-out zeros better than N(T) alone?
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import quad
from scipy.linalg import eigh_tridiagonal
from scipy.optimize import brentq

from zeros import load_zeros, n_smooth

N_FIT, N_TEST = 200, 300
DX, L = 0.01, 40.0
OUT = Path(__file__).parent / "out"

gam = load_zeros(N_TEST)
x = np.arange(0, L + DX / 2, DX)  # half line; V is even
xf = np.concatenate([-x[:0:-1], x])  # full line
mirror = np.concatenate([np.arange(len(x) - 1, 0, -1), np.arange(len(x))])  # full index -> half index


def turning_point(v):
    """Abel inversion of N(E) - 1/2 = (1/pi) * \\int sqrt(E - V) dx  (WKB, even well, hbar = 1)."""
    e0 = 2 * np.pi  # N_smooth'(E) = log(E/2pi)/2pi is negative below this; clip it
    if v <= e0:
        return 0.0
    return quad(lambda e: np.log(e / (2 * np.pi)) / (2 * np.pi) / np.sqrt(v - e), e0, v)[0]


def smooth_potential():
    vs = np.linspace(2 * np.pi, 4000, 400)
    xs = np.array([turning_point(v) for v in vs])
    return np.interp(x, xs, vs, right=vs[-1])


def spectrum(v_half, k):
    v = v_half[mirror]
    lam, psi = eigh_tridiagonal(2 / DX**2 + v, -np.ones(len(v) - 1) / DX**2, select="i", select_range=(0, k - 1))
    return lam, psi


def jacobian(psi):
    """d lambda_n / d V_half[j] = sum of |psi_n|^2 over the mirror images of j."""
    w = psi**2
    J = np.zeros((psi.shape[1], len(x)))
    np.add.at(J.T, mirror, w)
    return J


def hat_basis(x_max, h=0.04):
    """Piecewise-linear corrections on knots 0, h, ..., x_max; zero beyond x_max."""
    knots = np.arange(0, x_max + h / 2, h)
    return np.clip(1 - np.abs(x[:, None] - knots[None, :]) / h, 0, None)


def fit(v_half, target, iters=100, mu=1.0):
    # only correct V where the fitted states actually live (inside the top turning point + margin)
    B = hat_basis(np.interp(target[-1], v_half, x))
    D = np.diff(np.eye(B.shape[1]), 2, axis=0)  # second-difference smoothness penalty
    R = D.T @ D + 1e-6 * np.eye(B.shape[1])
    lam, psi = spectrum(v_half, len(target))
    r = lam - target
    cost = r @ r
    for it in range(iters):
        print(f"  iter {it:2d}  rms residual {np.sqrt(cost / len(r)):.3e}  mu {mu:.1e}")
        if np.sqrt(cost / len(r)) < 1e-9:
            break
        J = jacobian(psi) @ B
        JtJ, Jtr = J.T @ J, J.T @ r
        while mu < 1e12:
            trial = v_half + B @ np.linalg.solve(JtJ + mu * R, -Jtr)
            lam_t, psi_t = spectrum(trial, len(target))
            r_t = lam_t - target
            if r_t @ r_t < cost:
                v_half, psi, r, cost, mu = trial, psi_t, r_t, r_t @ r_t, max(mu / 5, 1e-10)
                break
            mu *= 10
        else:
            break
    return v_half


def smooth_prediction(n):
    """Baseline: solve N_smooth(t) = n - 1/2 for the n-th zero."""
    return np.array([brentq(lambda t: n_smooth(t) - (k - 0.5), 5, 2000) for k in range(1, n + 1)])


def main():
    OUT.mkdir(exist_ok=True)
    v0 = smooth_potential()
    lam0, _ = spectrum(v0, N_TEST)
    print(f"smooth WKB potential: rms error vs zeros 1..{N_FIT} = {np.sqrt(np.mean((lam0[:N_FIT] - gam[:N_FIT])**2)):.3f}")

    print(f"fitting to zeros 1..{N_FIT}")
    v = fit(v0.copy(), gam[:N_FIT])
    lam, _ = spectrum(v, N_TEST)

    spacing = 2 * np.pi / np.log(gam / (2 * np.pi))  # mean gap between zeros at height gamma
    base = smooth_prediction(N_TEST)
    held = slice(N_FIT, N_TEST)
    err_op = (lam[held] - gam[held]) / spacing[held]
    err_base = (base[held] - gam[held]) / spacing[held]
    err_wkb = (lam0[held] - gam[held]) / spacing[held]
    print(f"\nheld-out zeros {N_FIT + 1}..{N_TEST}, rms error in units of mean spacing:")
    print(f"  N(T) inversion only      : {np.sqrt(np.mean(err_base**2)):.3f}")
    print(f"  smooth WKB operator      : {np.sqrt(np.mean(err_wkb**2)):.3f}")
    print(f"  fitted operator          : {np.sqrt(np.mean(err_op**2)):.3f}")
    print(f"  correlation(fitted err, N(T) err) = {np.corrcoef(err_op, err_base)[0, 1]:.3f}")

    np.save(OUT / "v_fit.npy", np.stack([x, v0, v]))
    keep = x <= 25
    (OUT / "hp_potential.json").write_text(json.dumps({
        "n_fit": N_FIT, "x": x[keep][::5].round(3).tolist(), "v_smooth": v0[keep][::5].round(3).tolist(),
        "v_fit": v[keep][::5].round(3).tolist(), "err_fit": ((lam - gam) / spacing).round(4).tolist(),
        "err_counting": ((base - gam) / spacing).round(4).tolist(),
        "rms_heldout": {"counting": float(np.sqrt(np.mean(err_base**2))), "smooth_operator": float(np.sqrt(np.mean(err_wkb**2))),
                        "fitted_operator": float(np.sqrt(np.mean(err_op**2)))}}))
    fig, ax = plt.subplots(3, 1, figsize=(9, 11))
    ax[0].plot(x, v0, label="smooth (WKB / Abel)")
    ax[0].plot(x, v, lw=0.8, label=f"fitted to {N_FIT} zeros")
    ax[0].set(xlabel="x", ylabel="V(x)", title="Potential whose spectrum is the zeta zeros", xlim=(0, 25), ylim=(0, 700))
    ax[0].legend()
    ax[1].plot(x, v - v0, lw=0.6)
    ax[1].set(xlabel="x", ylabel="V - V_smooth", title="Fluctuating part (encodes S(T), i.e. the primes)", xlim=(0, 25))
    n = np.arange(1, N_TEST + 1)
    ax[2].plot(n, (lam - gam) / spacing, ".", ms=3, label="fitted operator")
    ax[2].plot(n, (base - gam) / spacing, ".", ms=3, label="N(T) inversion")
    ax[2].axvline(N_FIT + 0.5, color="k", ls="--", lw=0.8)
    ax[2].set(xlabel="n", ylabel="error / mean spacing", title="Fit (left of line) vs prediction (right)")
    ax[2].legend()
    fig.tight_layout()
    fig.savefig(OUT / "hp_potential.png", dpi=130)
    print(f"\nplot: {OUT / 'hp_potential.png'}")


if __name__ == "__main__":
    main()

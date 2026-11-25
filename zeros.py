"""Compute and cache the imaginary parts gamma_n of the first N non-trivial zeta zeros."""
import sys
from pathlib import Path

import mpmath
import numpy as np

CACHE = Path(__file__).parent / "data" / "zeros.npy"


def load_zeros(n):
    have = np.load(CACHE) if CACHE.exists() else np.array([])
    if len(have) < n:
        mpmath.mp.dps = 20
        new = [float(mpmath.zetazero(k).imag) for k in range(len(have) + 1, n + 1)]
        have = np.concatenate([have, new])
        CACHE.parent.mkdir(exist_ok=True)
        np.save(CACHE, have)
    return have[:n]


def n_smooth(t):
    """Riemann-von Mangoldt smooth counting function: number of zeros with 0 < gamma <= t."""
    t = np.asarray(t, dtype=float)
    return t / (2 * np.pi) * (np.log(t / (2 * np.pi)) - 1) + 7 / 8


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    g = load_zeros(n)
    print(f"{len(g)} zeros, gamma_1={g[0]:.6f}, gamma_{n}={g[-1]:.6f}")

"""Sweep the prime cutoff x = lambda^2 at fixed truncation N and record what the open steps of the
CCM programme (Sec. 8 of arXiv:2511.22755) are about:
  - mu_1: smallest eigenvalue of QW_lambda (RH <=> mu_lambda -> 0, Cor. 3.8),
  - mu_2 / mu_1: is the bottom eigenvalue simple?
  - asymmetry of xi_1: is its eigenvector even?
  - how many zeta zeros the eigenvector reproduces.
"""
import json
import sys

import mpmath
import numpy as np

from weil_form import OUT, mp, reference_zeros, run, zeros_of_xi_hat


def second_eigvec(T, v1, iters=200, tol_digits=30):
    """Inverse iteration deflated against v1, giving the second-smallest eigenpair."""
    LU, p = mp.LU_decomp(T.copy())
    v1 = mpmath.matrix(v1)
    v = mpmath.matrix([(-1) ** i for i in range(T.rows)])
    for _ in range(iters):
        v -= (v1.T * v)[0] * v1
        y = mp.U_solve(LU, mp.L_solve(LU, v.copy(), p))
        y -= (v1.T * y)[0] * v1
        y /= mpmath.norm(y)
        done = min(mpmath.norm(y - v), mpmath.norm(y + v)) < mpmath.mpf(10) ** (-tol_digits)
        v = y
        if done:
            break
    return (v.T * T * v)[0], [v[i] for i in range(T.rows)]


def main(N_of, dps_of, xs, name):
    rows = []
    for x in xs:
        N, dps = N_of(x), dps_of(x)
        mp.dps = dps  # reference zeros must be parsed at working precision
        exact = reference_zeros(130, 80)
        r = run(mpmath.mpf(x), N, dps)
        mu2, v2 = second_eigvec(r["T"], r["xi"])
        asym2 = max(abs(v2[N + j] - v2[N - j]) for j in range(N + 1)) / max(abs(v) for v in v2)
        roots = zeros_of_xi_hat(r["xi"], r["L"], N)
        diffs = [float(abs(z - g)) for z, g in zip(roots, exact)]
        good = next((i for i, d in enumerate(diffs) if d > 1e-6), len(diffs))
        row = {"x": x, "N": N, "mu1": float(r["mu"]), "mu2": float(mu2), "asym1": float(r["asymmetry"]),
               "asym2": float(asym2), "zeros_1e-6": good, "err_gamma1": diffs[0] if diffs else None,
               "n_primes": len(r["prime_powers"]), "dps": dps}
        rows.append(row)
        print(json.dumps(row), flush=True)
        (OUT / f"{name}.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    # usage: sweep.py N dps [shard shards]        fixed truncation, x = 2..40 step 0.5
    #        sweep.py scaled 0 [shard shards]     N = round(16 log x), x = 2..100 step 1
    mode = sys.argv[1] if len(sys.argv) > 1 else "40"
    shard, shards = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 1)
    part = f"_part{shard}" if shards > 1 else ""
    if mode == "scaled":
        xs = [float(v) for v in np.arange(2, 100.01, 1)][shard::shards]
        main(lambda x: max(8, round(16 * np.log(x))), lambda x: int(100 + 45 * np.log(x)), xs, f"sweep_scaled{part}")
    else:
        N, dps = int(mode), int(sys.argv[2]) if len(sys.argv) > 2 else 100
        xs = [float(v) for v in np.arange(2, 40.01, 0.5)][shard::shards]
        main(lambda x: N, lambda x: dps, xs, f"sweep_N{N}{part}")

"""Connes-Consani-Moscovici, "Zeta Spectral Triples" (arXiv:2511.22755), Sec. 4-5.

Restrict Weil's quadratic form QW to functions on [1/lambda, lambda] (log scale [0, L], L = 2 log lambda),
truncate to the Fourier basis U_n, |n| <= N, take the eigenvector xi of the smallest eigenvalue, and
read off the zeros of its Fourier transform. Inputs: only primes <= lambda^2 and the Gamma factor.
No zeta zeros are used except as the benchmark at the end.
"""
import json
import sys
from pathlib import Path

import mpmath
from mpmath.calculus.quadrature import GaussLegendre

mp = mpmath.mp
OUT = Path(__file__).parent / "out"
ZEROS_HP = Path(__file__).parent / "data" / "zeros_hp.json"


def von_mangoldt_terms(x):
    """(k, Lambda(k)) for prime powers 1 < k <= x."""
    out = []
    for p in range(2, int(x) + 1):
        if all(p % d for d in range(2, int(p**0.5) + 1)):
            k = p
            while k <= x:
                out.append((k, mpmath.log(p)))
                k *= p
    return out


def _gl_nodes(L, pieces, degree):
    """Composite Gauss-Legendre nodes/weights on [0, L]."""
    base = GaussLegendre(mp).calc_nodes(degree, mp.prec)
    h = L / pieces
    return [(h * (i + (t + 1) / 2), h / 2 * w) for i in range(pieces) for t, w in base]


def weil_matrix(lam, N, quad=(1, 6)):
    """Matrix of QW_lambda = W02 - W_R - sum_p W_p on the basis V_n, |n| <= N (Sec. 4, Eqs. 4.2-4.4, Lemma 2.3).

    quad = (pieces per basis frequency, mpmath Gauss-Legendre degree d, i.e. 3 * 2^(d-1) nodes per piece)
    for the archimedean integrals; (2, 12) gives the same mu as (1, 6) to all printed digits.
    """
    L = 2 * mpmath.log(lam)
    pi, th = mp.pi, 2 * mp.pi / L
    primes = von_mangoldt_terms(float(mpmath.exp(L)) * (1 + 1e-12))

    # archimedean integrals for all n at once:
    #   A_n = int sin(n th x) rho(x) dx,  C_n = int (e^{x/2} 2 (L - x) cos(n th x) / L - 2) / (e^x - e^-x) dx
    A, C = [mpmath.mpf(0)] * (N + 1), [mpmath.mpf(0)] * (N + 1)
    for x, w in _gl_nodes(L, quad[0] * max(N, 8), quad[1]):
        ex, sh = mpmath.exp(x / 2), mpmath.exp(x) - mpmath.exp(-x)
        rw, dw, cw = w * ex / sh, w * 2 * (L - x) / L * ex / sh, 2 * w / sh
        rot, z = mpmath.expj(th * x), mpmath.mpc(1)
        for n in range(N + 1):
            A[n] += rw * z.imag
            C[n] += dw * z.real - cw
            z *= rot
    c0 = mp.euler + mpmath.log(4 * pi * (mpmath.exp(L) - 1) / (mpmath.exp(L) + 1))

    # prime-power sums, same structure: P_n = sum c_k sin(n th y_k), Pd_n = sum c_k 2 (L - y_k) cos(n th y_k) / L
    P, Pd = [mpmath.mpf(0)] * (N + 1), [mpmath.mpf(0)] * (N + 1)
    for k, lk in primes:
        y, ck = mpmath.log(k), lk / mpmath.sqrt(k)
        for n in range(N + 1):
            P[n] += ck * mpmath.sin(n * th * y)
            Pd[n] += ck * 2 * (L - y) * mpmath.cos(n * th * y) / L

    B = lambda n: (A[n] + P[n]) if n >= 0 else -(A[-n] + P[-n])  # odd in n
    s2 = 32 * L * mpmath.sinh(L / 4) ** 2
    w02 = lambda n, m: s2 * (L**2 - 16 * pi**2 * m * n) / ((L**2 + 16 * pi**2 * m**2) * (L**2 + 16 * pi**2 * n**2))
    T = mpmath.matrix(2 * N + 1, 2 * N + 1)
    for i in range(2 * N + 1):
        n = i - N
        T[i, i] = w02(n, n) - (c0 + C[abs(n)]) - Pd[abs(n)]
        for j in range(i + 1, 2 * N + 1):
            m = j - N
            # off the diagonal, W_R + sum W_p = (B_m - B_n) / (pi (n - m))
            T[i, j] = T[j, i] = w02(n, m) - (B(m) - B(n)) / (pi * (n - m))
    return T, L, primes


def smallest_eigvec(T, tol_digits):
    """Inverse iteration (T is positive definite with a tiny, well-separated bottom eigenvalue)."""
    LU, p = mp.LU_decomp(T.copy())
    v = mpmath.matrix([1] * T.rows)
    for _ in range(300):
        y = mp.U_solve(LU, mp.L_solve(LU, v.copy(), p))
        y /= mpmath.norm(y)
        done = mpmath.norm(y - v) < mpmath.mpf(10) ** (-tol_digits)
        v = y
        if done:
            break
    mu = (v.T * T * v)[0]
    return mu, [v[i] for i in range(T.rows)]


def zeros_of_xi_hat(xi, L, N, step=mpmath.mpf("0.0137")):
    """Real zeros of xi_hat(z) ~ sin(zL/2) sum_j xi_j / (z - 2 pi j / L) on (0, 2 pi N / L) (Eq. 5.25)."""
    poles = [2 * mp.pi * j / L for j in range(-N, N + 1)]
    f = lambda z: mpmath.sin(z * L / 2) * mpmath.fsum(v / (z - a) for v, a in zip(xi, poles))
    roots, z = [], step / 3
    fz = f(z)
    while z + step < poles[-1]:
        z2 = z + step
        f2 = f(z2)
        if fz * f2 < 0:
            roots.append(mpmath.findroot(f, (z, z2), solver="anderson"))
        z, fz = z2, f2
    return roots


def reference_zeros(n, dps):
    have = json.loads(ZEROS_HP.read_text()) if ZEROS_HP.exists() else {"dps": 0, "zeros": []}
    if have["dps"] < dps or len(have["zeros"]) < n:
        start = 0 if have["dps"] < dps else len(have["zeros"])
        with mpmath.workdps(dps + 5):
            new = [mpmath.nstr(mpmath.zetazero(k).imag, dps) for k in range(start + 1, n + 1)]
        have = {"dps": max(dps, have["dps"]), "zeros": have["zeros"][:start] + new}
        ZEROS_HP.parent.mkdir(exist_ok=True)
        ZEROS_HP.write_text(json.dumps(have))
    return [mpmath.mpf(s) for s in have["zeros"][:n]]


def run(x, N, dps, quad=(1, 6)):
    mp.dps = dps
    T, L, primes = weil_matrix(mpmath.sqrt(x), N, quad)
    mu, xi = smallest_eigvec(T, dps - 20)
    asym = max(abs(xi[N + j] - xi[N - j]) for j in range(N + 1)) / max(abs(v) for v in xi)
    return {"x": x, "N": N, "dps": dps, "L": L, "prime_powers": [k for k, _ in primes],
            "T": T, "mu": mu, "xi": xi, "asymmetry": asym}


if __name__ == "__main__":
    x = mpmath.mpf(sys.argv[1]) if len(sys.argv) > 1 else 13  # use primes <= x, i.e. lambda = sqrt(x)
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    dps = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    r = run(x, N, dps)
    roots = zeros_of_xi_hat(r["xi"], r["L"], N)
    ref_dps = min(dps, 80)
    exact = reference_zeros(len(roots), ref_dps)
    mp.dps = dps
    print(f"x = {x}, prime powers {r['prime_powers']}, N = {N}, dps = {dps}")
    print(f"smallest eigenvalue {mpmath.nstr(r['mu'], 6)}, eigenvector asymmetry {mpmath.nstr(r['asymmetry'], 3)}, "
          f"{len(roots)} roots found (expect {N})")
    rows = []
    for n, (z, g) in enumerate(zip(roots, exact), 1):
        d = abs(z - g)
        rows.append({"n": n, "approx": mpmath.nstr(z, ref_dps), "exact": mpmath.nstr(g, ref_dps), "diff": mpmath.nstr(d, 4)})
        print(f"{n:>3} {mpmath.nstr(z, 25):>30} {mpmath.nstr(g, 25):>30} {mpmath.nstr(d, 3):>10}")
    OUT.mkdir(exist_ok=True)
    (OUT / f"weil_x{mpmath.nstr(x, 6)}_N{N}.json").write_text(json.dumps({
        "x": float(x), "N": N, "dps": dps, "prime_powers": r["prime_powers"], "mu": mpmath.nstr(r["mu"], 10),
        "asymmetry": mpmath.nstr(r["asymmetry"], 4), "reference_dps": ref_dps, "zeros": rows}, indent=1))

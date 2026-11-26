"""Smallest eigenvalue mu_1 as a function of the truncation N at fixed x = lambda^2.

Truncated minima on nested subspaces can only decrease with N, so each value bounds mu_lambda from above.
Precision follows the previous result: digits must exceed -log10 mu by a margin, or mu is noise.
"""
import json
import math
import sys
import time

import mpmath

from weil_form import OUT, run

MARGIN = 80


def main(x, Ns, check_every=3):
    path = OUT / f"n_series_x{x:g}.jsonl"
    done = [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []  # resume
    prev = [(r["N"], r["log10_mu1"]) for r in done]
    for i, N in enumerate(Ns):
        if N in {r["N"] for r in done}:
            continue
        if len(prev) >= 2:
            (n0, y0), (n1, y1) = prev[-2:]
            guess = y1 + (y1 - y0) / (n1 - n0) * (N - n1)
        else:
            guess = prev[-1][1] if prev else -60
        dps = int(-min(guess, -40) + MARGIN)
        t = time.time()
        r = run(mpmath.mpf(x), N, dps)
        y = float(mpmath.log10(r["mu"]))
        row = {"x": x, "N": N, "dps": dps, "log10_mu1": y, "mu1": mpmath.nstr(r["mu"], 15),
               "asym1": float(r["asymmetry"]), "seconds": round(time.time() - t, 1)}
        if i % check_every == check_every - 1:  # same N at more digits must give the same mu
            r2 = run(mpmath.mpf(x), N, dps + 60)
            row["check_rel_diff"] = float(abs(r2["mu"] / r["mu"] - 1))
        print(json.dumps(row), flush=True)
        with open(path, "a") as f:
            f.write(json.dumps(row) + "\n")
        prev.append((N, y))
        if y > -math.inf and -y > dps - 40:
            print("precision exhausted", flush=True)
            break


if __name__ == "__main__":
    x = float(sys.argv[1])
    Ns = [int(n) for n in sys.argv[2].split(",")]
    main(x, Ns)

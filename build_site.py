"""Collect experiment outputs from out/ into docs/data.json for the GitHub Pages site."""
import json
from datetime import date
from pathlib import Path

import mpmath
import numpy as np

from zeros import load_zeros

ROOT = Path(__file__).parent
OUT, DOCS = ROOT / "out", ROOT / "docs"


def load(name):
    p = OUT / name
    return json.loads(p.read_text()) if p.exists() else None


def merged(pattern):
    return sorted((r for f in OUT.glob(pattern) for r in json.loads(f.read_text())), key=lambda r: r["x"])


def critical_line(t_max=145.0, step=0.05):
    """Hardy Z(t) = zeta(1/2 + it) rotated to be real; its sign changes are the zeros on the critical line."""
    t = np.arange(0, t_max + step / 2, step)
    z = [float(mpmath.siegelz(v)) for v in t]
    gam = load_zeros(300)
    return {"t": t.round(3).tolist(), "z": np.round(z, 4).tolist(), "zeros": gam[gam <= t_max].round(6).tolist()}


def n_series(tol=0.5):
    """mu_1 against truncation N at fixed x; a series counts as converged when its last step moves < tol decades."""
    out = []
    for f in OUT.glob("n_series_x*.jsonl"):
        rows = sorted((json.loads(l) for l in f.read_text().splitlines()), key=lambda r: r["N"])
        if len(rows) < 2:
            continue
        last = rows[-1]["log10_mu1"]
        out.append({"x": rows[0]["x"], "points": [[r["N"], r["log10_mu1"]] for r in rows],
                    "last": last, "converged": abs(last - rows[-2]["log10_mu1"]) < tol,
                    "max_asym1": max(r["asym1"] for r in rows),
                    "max_check": max((r["check_rel_diff"] for r in rows if "check_rel_diff" in r), default=None)})
    return sorted(out, key=lambda s: s["x"])


def main():
    big = [r for x in (12, 13, 14) if (r := load(f"weil_x{x}.0_N120.json"))]
    data = {
        "generated": date.today().isoformat(),
        "weil": big,
        "sweep": merged("sweep_N40_part*.json"),
        "sweep_scaled": merged("sweep_scaled_part*.json"),
        "validation": load("validation.json"),
        "n_series": n_series(),
        "potential": load("hp_potential.json"),
        "critical": critical_line(),
    }
    DOCS.mkdir(exist_ok=True)
    (DOCS / "data.json").write_text(json.dumps(data, separators=(",", ":")))
    print(f"docs/data.json: {len(big)} big runs, {len(data['sweep'])} sweep points, "
          f"{len(data['sweep_scaled'])} scaled-sweep points, potential={'yes' if data['potential'] else 'no'}, "
          f"validation={'yes' if data['validation'] else 'no'}")


if __name__ == "__main__":
    main()

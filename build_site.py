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


def critical_line(t_max=145.0, step=0.05):
    """Hardy Z(t) = zeta(1/2 + it) rotated to be real; its sign changes are the zeros on the critical line."""
    t = np.arange(0, t_max + step / 2, step)
    z = [float(mpmath.siegelz(v)) for v in t]
    gam = load_zeros(300)
    return {"t": t.round(3).tolist(), "z": np.round(z, 4).tolist(), "zeros": gam[gam <= t_max].round(6).tolist()}


def main():
    big = [r for x in (12, 13, 14) if (r := load(f"weil_x{x}.0_N120.json"))]
    data = {
        "generated": date.today().isoformat(),
        "weil": big,
        "sweep": sorted((r for f in OUT.glob("sweep_N40_part*.json") for r in json.loads(f.read_text())), key=lambda r: r["x"]),
        "potential": load("hp_potential.json"),
        "critical": critical_line(),
    }
    DOCS.mkdir(exist_ok=True)
    (DOCS / "data.json").write_text(json.dumps(data, separators=(",", ":")))
    print(f"docs/data.json: {len(big)} big runs, {len(data['sweep'])} sweep points, "
          f"potential={'yes' if data['potential'] else 'no'}")


if __name__ == "__main__":
    main()

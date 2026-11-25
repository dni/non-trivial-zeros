# Zeta zeros from primes

Numerical experiments on constructing the non-trivial zeros of the Riemann zeta function.

- `hp_potential.py`: naive Hilbert–Pólya attempt. Fits a Schrödinger potential whose spectrum is the first
  200 zeros, then tests it on zeros 201–300. It predicts *worse* than the plain zero-counting formula.
- `weil_form.py`: the Connes–Consani–Moscovici construction ([arXiv:2511.22755](https://arxiv.org/abs/2511.22755)).
  A finite matrix built only from the prime powers ≤ λ² and the Gamma factor; the eigenvector of its smallest
  eigenvalue has a Fourier transform whose zeros approximate the zeta zeros. Reproduces the paper's Sec. 6 table
  (e.g. γ₁ to 10⁻⁶⁰ with primes ≤ 13, λ² = 14, N = 120, 200 digits).
- `sweep.py`: smallest eigenvalue, spectral gap and eigenvector evenness against the cutoff λ²: the quantities
  behind the paper's open steps.
- `build_site.py`: collects `out/*.json` into `docs/data.json` for the GitHub Pages site in `docs/`.

The Riemann Hypothesis remains unproved; these are numerical experiments, not a proof.

## Reproduce

```sh
python -m venv .venv && .venv/bin/pip install mpmath gmpy2 numpy scipy matplotlib
.venv/bin/python zeros.py 300
.venv/bin/python hp_potential.py
for x in 12 13 14; do .venv/bin/python weil_form.py $x 120 200; done
for k in 0 1 2 3; do .venv/bin/python sweep.py 40 120 $k 4 & done; wait
.venv/bin/python build_site.py   # then serve docs/ (e.g. python -m http.server --directory docs)
```

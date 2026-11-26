# Zeta zeros from primes

Numerical experiments on constructing the non-trivial zeros of the Riemann zeta function.

- `hp_potential.py`: naive Hilbert–Pólya attempt. Fits a Schrödinger potential whose spectrum is the first
  200 zeros, then tests it on zeros 201–300. It predicts *worse* than the plain zero-counting formula.
- `weil_form.py`: the Connes–Consani–Moscovici construction ([arXiv:2511.22755](https://arxiv.org/abs/2511.22755)).
  A finite matrix built only from the prime powers ≤ λ² and the Gamma factor; the eigenvector of its smallest
  eigenvalue has a Fourier transform whose zeros approximate the zeta zeros. Reproduces the paper's Sec. 6 table
  (e.g. γ₁ to 10⁻⁶⁰ with primes ≤ 13, λ² = 14, N = 120, 200 digits).
- `validate_matrix.py`: independent check of the matrix through the zero side of Weil's explicit formula
  (first 50–299 zeros plus the smooth zero density). The difference shrinks like 1/T and extrapolates to ~10⁻⁵.
- `sweep.py`: smallest eigenvalue, spectral gap and eigenvector evenness against the cutoff λ²: the quantities
  behind the paper's open steps. `sweep.py 40 120` keeps N = 40; `sweep.py scaled 0` uses N = 16 ln λ².
- `n_series.py`: smallest eigenvalue against the truncation N at fixed λ². Truncation can only raise μ, and μ
  converges in N far more slowly than the zeros do: it levels off at N ≈ 80 for λ² = 13, ≈ 200 for λ² = 30 and
  ≈ 300 for λ² = 40, and is still falling at N = 360 for λ² = 50. So both sweeps overstate μ_λ at large λ.
  The levelled-off values at λ² = 13, 20, 30, 40 fit log₁₀ μ_λ ≈ 11.4 − 5.37 λ² (μ_λ ≈ e^(−12.4 λ²)) to within
  0.11 decades: an empirical rate from four points, not a proof.
- `build_site.py`: collects `out/*.json` into `docs/data.json` for the GitHub Pages site in `docs/`.

The Riemann Hypothesis remains unproved; these are numerical experiments, not a proof.

## Reproduce

```sh
python -m venv .venv && .venv/bin/pip install mpmath gmpy2 numpy scipy matplotlib
.venv/bin/python zeros.py 300
.venv/bin/python hp_potential.py
for x in 12 13 14; do .venv/bin/python weil_form.py $x 120 200; done
.venv/bin/python validate_matrix.py 13 6
for k in 0 1 2 3; do .venv/bin/python sweep.py 40 120 $k 4 & done; wait
for k in 0 1 2 3; do .venv/bin/python sweep.py scaled 0 $k 4 & done; wait
for x in 13 20 30 40 50; do .venv/bin/python n_series.py $x 40,60,80,100,120,160,200,240 & done; wait   # hours
.venv/bin/python build_site.py   # then serve docs/ (e.g. python -m http.server --directory docs)
```

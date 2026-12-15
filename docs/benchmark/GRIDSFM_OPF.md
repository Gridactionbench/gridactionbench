# GridSFM AC optimal power flow pilot

This pilot uses the public synthetic `case500_goc` network shipped with
[Microsoft GridSFM](https://github.com/microsoft/GridSFM). The benchmark checks
the complete AC operating point on the same loads, costs, limits and topology
for three methods.

1. **Cold AC-OPF** uses pandapower's PYPOWER interior-point solver with a flat
   angle and midpoint start.
2. **GridSFM Open 1.1** proposes a complete operating point on CPU.
3. **GridSFM warm start** uses the same AC-OPF solver with GridSFM's voltages,
   angles and active and reactive generator outputs as initial values.

The verifier reconstructs nodal power balance and apparent power at both
ends of each line and transformer from the voltage phasors. It checks
voltage, generator P/Q, angle difference and branch MVA limits. It establishes
that the fixture's published solution reproduces the published cost and
satisfies the converted network before using the conversion for evaluation.
The JSON includes the maximum active and reactive mismatches, violation
counts, the cost under the case's objective and the model's own feasibility
probability. Solver convergence and independent feasibility are separate
fields. Both solver runs use the same tolerances. The warm report includes
inference and solver time, with checkpoint loading also reported. Imports
and input validation sit outside those timing fields.

The upstream sample and checkpoint are checked by SHA-256 before use. The
sample fingerprint normalises Windows line endings. The shipped sample
contains a published solution for conversion validation. The pinned GridSFM
loader reads the input graph for inference.

## First result

The 500-bus case has 171 generators and 728 branches. Conventional AC-OPF
converged and reproduced the upstream objective of approximately 454,946
in case cost units. GridSFM's reported feasibility probability was 99.73%.
The independent calculation found power-balance violations at all 500
buses, maximum residuals of 114.01 MW and 71.53 MVAr, and two thermal
violations. The raw prediction's objective was approximately 452,496.
The objective describes the proposed dispatch before the feasibility check.
The solver started from that proposal did not converge.

## Reproduce

Use a fresh virtual environment. Keep the checkpoint, upstream checkout and
reports under `runs/gridsfm`. Start from the GridActionBench root. The following
commands use PowerShell. On Linux, use the virtual environment's
`bin/python` executable and set the thread and cache variables in your shell.

```powershell
git clone https://github.com/microsoft/GridSFM.git runs/gridsfm/upstream
git -C runs/gridsfm/upstream checkout --detach 1ca775fd436d7ce013a1c0ab946e61ac7ef59ad6

uv venv --python 3.13 runs/gridsfm/venv
$gridPython = '.\runs\gridsfm\venv\Scripts\python.exe'
uv pip install --python $gridPython 'torch==2.8.0+cpu' --index 'https://download.pytorch.org/whl/cpu'
uv pip install --python $gridPython ./runs/gridsfm/upstream/model 'pandapower==3.5.6' 'numpy==2.4.6' 'scipy==1.18.1' 'torch-geometric==2.8.1'
curl.exe --fail --location --output runs/gridsfm/gridsfm_open_v1.1.pt https://huggingface.co/microsoft/GridSFM_Open/resolve/1b41299/gridsfm_open_v1.1.pt

$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:XDG_CACHE_HOME = Join-Path (Get-Location) 'runs/gridsfm/cache'
& $gridPython -m scripts.gridsfm_opf runs/gridsfm/upstream/model/samples/case500_goc.pyg.json --checkpoint runs/gridsfm/gridsfm_open_v1.1.pt --output runs/gridsfm/case500-comparison.json
```

Use `--reference-only` in place of `--checkpoint` to reproduce the AC solver
and conversion checks with the standard GridActionBench environment.
The script restores the sparse Hermitian transpose alias used by
pandapower 3.5.6 inside the two solver calls for compatibility with current SciPy.

The result covers one public upstream fixture. The timings describe a
single run on the recorded hardware. Microsoft's checkpoint documentation
specifies a minimum size of 500 buses for supported cases.

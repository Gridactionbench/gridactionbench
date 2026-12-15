# GraphKit GENCO AC optimal power flow pilot

This uses the released GENCO `case500_goc/seed42` OPFData checkpoint on the
same public 500-bus GOC network as the [GridSFM pilot](GRIDSFM_OPF.md).
The checkpoint was trained for this topology. The run measures performance
on one public fixture.

The adapter constructs GraphKit's bus, generator and directed branch
tables from the physical case. It leaves the solved voltages, generation
and flows blank. It uses the published normalisation statistics and
GraphKit's upstream OPF transforms. The saved normaliser converts between
the physical 100 MVA case base and a fitted base of about 178.467 MVA.
The adapter converts predicted MW and MVAr back to the case base before
verification. GraphKit predicts voltage magnitudes,
voltage angles, generator MW and reactive generation by bus. The adapter
allocates the reactive total to generators in proportion to their
declared reactive ranges. The allocation preserves the predicted total,
including totals outside the limits. If the aggregate range is zero, the
total's deviation from that fixed value is shared equally. The common
verifier recomputes AC balance and branch flows from the operating point.

Use the same solver, objective and tolerances for the cold AC-OPF run and
the run initialised from GENCO. Report convergence and independent
feasibility alongside the objective and time. Inference time includes
graph construction, transforms, prediction and reactive allocation.
The warm-start total adds inference and solve time. Model loading is a
separate field.

## First result

Both model outputs were checked on the same case using a power-balance
tolerance of 0.001 MW and 0.001 MVAr. Each run used the same solver and
physical limits.

| Operating point | Feasible | Buses outside balance tolerance | Max active mismatch (MW) | Max reactive mismatch (MVAr) | Thermal violations | Objective |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Conventional AC-OPF | Yes | 0 | 0.000032 | 0.000176 | 0 | 454,945.98 |
| Raw GridSFM Open 1.1 | No | 500 | 114.01 | 71.53 | 2 | 452,496.47 |
| Raw GENCO seed 42 | No | 493 | 0.168 | 0.114 | 1 | 456,559.82 |

The conventional solver converged in 30 iterations. It terminated with a
numerical failure after 33 iterations when initialised with GENCO and 10
when initialised with GridSFM. GENCO took 1.65 seconds for its proposal in
this run. Its inference and failed solver attempt totalled 14.61 seconds.
The cold solve took 9.49 seconds in the same process. Timing comparisons
between the two neural models would require repeated measurements in
matched environments.

## Reproduce

Use the pinned `case500_goc.pyg.json` file from the GridSFM pilot. From the
GridActionBench root, set up the GraphKit environment and checkpoint. These
commands use PowerShell.

```powershell
git clone --branch genco-paper-repro https://github.com/gridfm/gridfm-graphkit.git runs/graphkit/upstream
git -C runs/graphkit/upstream checkout --detach 4e7fbcf6aa33c09b5ec9f15e5952dbbff004b74e

uv venv --python 3.12 runs/graphkit/venv
$graphkitPython = '.\runs\graphkit\venv\Scripts\python.exe'
uv pip install --python $graphkitPython 'torch==2.8.0+cpu' 'torchvision==0.23.0+cpu' 'torchaudio==2.8.0+cpu' --index 'https://download.pytorch.org/whl/cpu'
uv pip install --python $graphkitPython 'torch-scatter==2.1.2+pt28cpu' --only-binary torch-scatter -f 'https://data.pyg.org/whl/torch-2.8.0+cpu.html'
uv pip install --python $graphkitPython ./runs/graphkit/upstream 'gridfm-datakit==1.1.0' 'pandapower==3.5.6' 'numpy==2.4.6' 'scipy==1.18.1' 'torch-geometric==2.8.1'

$graphkitArtifacts = 'runs/graphkit/checkpoint'
New-Item -ItemType Directory -Force -Path $graphkitArtifacts | Out-Null
$graphkitFiles = 'https://huggingface.co/gridfm/genco-opfdata/resolve/74e19e1e210a175aa17023f4db161f0ae9f753cb/case500_goc/seed42'
foreach ($artifact in @('best_model_state_dict.pt', 'normalizer_stats.pt', 'HGNSQ_penalty_11_OPFData_case500_default.yaml')) {
    curl.exe --fail --location --output (Join-Path $graphkitArtifacts $artifact) "$graphkitFiles/$artifact"
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
& $graphkitPython -m scripts.graphkit_opf runs/gridsfm/upstream/model/samples/case500_goc.pyg.json $graphkitArtifacts --output runs/graphkit/case500-comparison.json
```

The script verifies the case, checkpoint, configuration and normaliser
hashes. It loads the two PyTorch artifacts with `weights_only=True`.
[GENCO checkpoint release](https://huggingface.co/gridfm/genco-opfdata) ·
[GraphKit reproduction branch](https://github.com/gridfm/gridfm-graphkit/tree/genco-paper-repro)

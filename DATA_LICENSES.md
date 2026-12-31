# Data licences

The project's own code and synthetic scenarios are under [Apache 2.0](LICENSE). The sources below keep their own terms. Checked on 31 December 2026.

| Source | Used for | In this repository | Terms |
|---|---|---|---|
| National Grid Electricity Distribution (NGED), Long Term Development Statement, Table 1 Circuit | GB-PF circuit | Impedance and rating of individual 33 kV circuits. The dataset is not included | NGED Open Data Licence. Attribution: **Supported by NGED Open Data**. See the [provenance record](docs/data/DATA_PROVENANCE.md) |
| [Grid2Op](https://github.com/Grid2op/grid2op) and its [datasets](https://github.com/Grid2op/grid2op-datasets), by RTE and contributors | Outage-response tests on `l2rpn_case14_sandbox`, `l2rpn_neurips_2020_track1`, `l2rpn_icaps_2021` and `l2rpn_idf_2023` | Recorded results, including the load, generation and line values seen in each run. The source datasets are not included | Both repositories are under MPL 2.0. We found no separate licence for the time-series data |
| `case500_goc`, from [PGLib-OPF](https://github.com/power-grid-lib/pglib-opf), © 2020 A.B. Birchfield, H. Li, J. Wert, J. Yeo, T. Xu and T.J. Overbye | AC optimal power flow test | Results only. The copy we ran came from Microsoft GridSFM | CC BY 4.0 |

Third-party models are downloaded by the user and are not included:

| Model | Terms |
|---|---|
| [GridSFM](https://github.com/microsoft/GridSFM) code | MIT |
| [GraphKit](https://github.com/gridfm/gridfm-graphkit) code, used for GENCO | Apache 2.0 |
| [PPO submission](https://github.com/Aspirin96/L2RPN_NIPS_2020_a_PPO_Solution) | MPL 2.0 |
| [DDDQN submission](https://github.com/lujasone/NeurIPS_2020_L2RPN_Comp_An_Approach) | LGPL 3.0, as stated in its README |

Check the terms of any model weights before you download or redistribute them.

New data is added only once its licence is confirmed and its [provenance](docs/data/DATA_PROVENANCE.md) is recorded.

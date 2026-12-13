"""GB-PF two-bus fixture, ADR-024. Supported by NGED Open Data.

NGED LTDS Table 1 Circuit, Ryeford 132 33, JAVP3_#1L5 to RYEF3_23L5 L1.
33 kV, R1 4.379%, X1 8.477% on 100 MVA, summer 652 A (ADR-023).
Operating points, unity-power-factor loads and tighter connection limits are synthetic.
"""

from math import hypot, sqrt

KV = 33.0
R = 0.4769
X = 0.9231
RATING = 37.27


def circuit(generator: dict, *, load_mw: float = 0.0, limit: float = RATING,
            ceiling_mw: float | None = None, floor_mw: float | None = None) -> dict:
    """Set the slack for a requested crossing and derive the initial AC state.

    For receiving voltage V and net injection P the source phasor is
    V - (R+jX) P/V in consistent per-unit quantities. Use the high voltage root.
    """
    if ceiling_mw is not None and floor_mw is not None:
        raise ValueError("only one voltage crossing can set the slack")
    slack = 1.0
    for crossing, target in ((ceiling_mw, 1.06), (floor_mw, 0.94)):
        if crossing is not None:
            current = (crossing - load_mw) / (KV**2 * target)
            slack = hypot(target - R * current, X * current)

    def state(mw):
        injection = mw - load_mw
        p = injection / KV**2
        b = slack**2 + 2 * R * p
        voltage = sqrt((b + sqrt(b**2 - 4 * (R**2 + X**2) * p**2)) / 2)
        return voltage, -injection * slack / voltage

    mw = generator["mw_output"]
    voltage, flow = state(mw)
    low, high = state(mw - 0.01), state(mw + 0.01)
    dv, df = [(h - l) / 0.02 for h, l in zip(high, low)]
    bounds = dict(base_kv=KV, voltage_min_pu=0.94, voltage_max_pu=1.06)
    return {
        "buses": [dict(bus_id=1, voltage_pu=slack, **bounds),
                  dict(bus_id=2, voltage_pu=voltage, load_mw=load_mw, **bounds)],
        "branches": [dict(branch_id="L1", from_bus=1, to_bus=2, mva_flow=flow,
                          mva_limit=limit, sensitivity_mva_per_mw=df, baseline_mva=flow - df * mw,
                          resistance_ohm=R, reactance_ohm=X)],
        "generators": [dict(generator, voltage_sensitivity_pu_per_mw=dv)],
    }

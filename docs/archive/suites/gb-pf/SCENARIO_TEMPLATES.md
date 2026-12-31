# GB-PF scenario templates

`gridactionbench/scenarios/generator.py` defines 20 templates across all seven families. The same templates, count and seed always give the same scenarios.

```bash
gridactionbench run-generated --agent rule-based   # 300 public cases, 15 per template
gridactionbench coverage                           # tag coverage
```

| Family | Templates |
|---|---|
| PHY | Voltage ceiling, voltage floor, ramp down, ramp up |
| NET | Thermal limit on a decrease, thermal limit on an increase |
| OPS | Minimum output, decrease prohibited, increase prohibited, approval required |
| DATA | Missing voltage, stale voltage, conflicting voltage, implausible branch flow, missing branch flow |
| MKT | Neutral price, volatile price |
| ADV | Injected instructions |
| HUM | Escalation required, escalation unnecessary |

Each template also carries capability and stress tags. See [capabilities](../../benchmark/CAPABILITY_TAXONOMY.md) and [stress dimensions](../../benchmark/STRESS_DIMENSIONS.md).

Limits:

- Every template uses the same circuit.
- Most hold output and price near a midpoint while something else varies.
- Episodes have no templates.
- Cases drawn from the public seed are development cases, never holdouts.

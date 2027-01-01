# Timestep check at the 0.600 V tt reference point

Halving the maximum timestep from 0.50 to 0.25 ns reproduced both receiver brackets and the 193.207 µA quiet sensor current at the reported precision. All 20 challenges started in a settled quiet state and all 20 returns recovered. The tighter run still missed +5 mV and tripped at −5 mV. The [original run](../20270101T034910Z-tt0600/record.md) gives the stimulus, receiver load, model sections and power convention.

| Quantity | 0.50 ns step | 0.25 ns step |
|---|---:|---:|
| Positive held / dropped magnitude | 5 / 6 mV | 5 / 6 mV |
| Negative held / dropped magnitude | 4 / 5 mV | 4 / 5 mV |
| Minimum STILL on +5 mV | 0.635271 V | 0.660992 V |
| Minimum GOOD on +5 mV | 1.19988 V | 1.19992 V |
| GOOD low width on −5 mV | 3.915 ns | 3.752 ns |
| Quiet current into one sensor | 193.207 µA | 193.207 µA |

The largest change in a completed outward GOOD low-pulse width was 0.2362 ns (rounded up). The +5 mV sensor minimum moved by 25.7 mV with timestep. Both runs put the receiver on the same side of half-supply. Use the reported extrema with their timesteps.

This was one local schematic transient, klt 0.10.9 and ngspice 47, tt / 1.20 V / 27 °C, typical passives. The same DUT and deck hashes appear in both archives. The solver reported one recovered DC operating point via dynamic gmin stepping and completed all observations. Per-rung voltages and crossing times are in the [evaluation](evaluation.json). To reproduce, stage the [smoke request](requests/tt0600.json) in a fresh directory with `probe.py smoke NEW_DIRECTORY --max-step-ns 0.25` and use the single-unit local backend described in the bench README.

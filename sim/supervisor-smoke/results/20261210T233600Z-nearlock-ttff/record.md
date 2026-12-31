# tt and ff periodic near-lock probe of the false-reset band (issue #389 step 4)

**PROBE, not a graded spec result.** Open-loop, tt 1.200 V 27 C and ff 1.320 V -40 C,
SG13G2 v0.3.0 `cornerMOSlv.lib` + `res_typ`, ngspice 47, batch fleet. Simulated, never
measured. ss is #321's and was not run.

## Result

On the stated grid (d = 0.80 T to 1.20 T in 0.05 T steps, nine values, nothing wider)
**RST is sustained at exactly one d at both corners, 0.95 T**, and released at every other
d, including 0.80 T.

| corner | lowest d with sustained RST | highest d with sustained RST | 0.80 T | 0.90 T | 1.00 T |
|---|---|---|---|---|---|
| tt | 0.95 T | 0.95 T | released | released | released |
| ff | 0.95 T | 0.95 T | released | released | released |

Both edges of the band lie inside the 0.05 T grid cells (0.90, 0.95) T and (0.95, 1.00) T.
At 0.95 T `RST` spans 1.19978–1.20019 V at tt and 1.31976–1.32022 V at ff.
OVER spans 1.19930–1.20060 V at tt and 1.31941–1.32054 V at ff. The
corresponding `set` ranges are 1.19999–1.20001 V and 1.31999–1.32001 V.
At every other d `RST` stays between -0.65 mV and
+0.51 mV and `set` below 16 uV. At 0.95 T `b_up`, `a_up` and `a_dn_n` are all high
(`b_up` min 1.156 V tt / 1.271 V ff), the stale-high `b_up` signature of the ss record.
Unlike ss (`../20261203T171313Z-near-lock`, RST asserted at 0.9 T), **0.9 T does not assert at tt or ff**;
the band is narrower than 0.1 T there.

## Method

- Deck `decks/nearlock.spice` (SHA-256 `7eef2cc46a8238fcd01a056d504a1ed6fcde929765984f70f13edd59142e9a49`)
  = committed `design/netlist/supervisor.spice` (verbatim) + the near-lock bench body: REF 1 ns,
  30 ps edges, 50 % duty, base delay 0.5 ns; TAPN lags REF by d, TAPH by d/2; EN rises at
  3 ns to a fixed 1.20 V at both corners. The ff sweep therefore tests EN at
  1.20 V with VDD at 1.32 V. EN feeds the reset-set logic. The bench uses a
  20 kohm / 0.05 pF loop model holding VCTRL at half rail; 4 fF `REFM` load.
- One d per unit: `Vd` (d in units of T = 1 ns) is swept by alter through `corners.supply_v`. TAPN and
  TAPH are periodic behavioural trapezoids (`floor()`-wrapped) instead of the ss deck's
  per-phase PULSEs, so `d` needs no deck rebuild. Edge timing is the same: 30 ps edges, high from
  rise start +30 ps for 0.47 ns.
- Score: min and max of each signal over 12-20 ns (eight full cycles after EN and start-up);
  "sustained" = `rst_min` above half rail. `t_ref_r`, `t_tapn_r` and `t_taph_r`
  (14th rise) record the pin timing per unit. `tran 2p 22n`.
- Jobs: tt `klt-sim-cfdf0473f484`, ff `klt-sim-66f2a4bf72f4`. Two earlier submissions
  (`klt-sim-0109b5631a54`, `klt-sim-39a6e3cd4db6`) failed before any analysis
  (`unknown subckt rppd`: the request lacked the `res_typ` section) and are not results.
  `tab.py` prints the per-unit table from `nearlock_<corner>.envelope.json/report.json`.

## What this does not show

- Ideal TAPN/TAPH sources with 30 ps edges, as in the ss deck; not the real delay line or tap buffers
  (the closed loop is `sim/false-lock`, #41).
- The loop bias is `0.5 VDD` here (0.6 V / 0.66 V), the ss deck used 0.6 V absolute. The
  behavioural-source stimulus was not cross-checked against the ss PULSE deck, because ss
  belongs to #321.
- Nominal devices, no Monte Carlo; the band edges are not resolved below 0.05 T.

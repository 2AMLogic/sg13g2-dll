# Slow-corner supervisor capture near lock

**The revised supervisor falsely asserts reset at d = 0.9 T.** At 0.8 T and
T it releases reset, and at 1.8 T it detects the intended fault. These are
simulated, open-loop observations at one process, voltage and temperature.

## Stimulus and scoring

The full supervisor drives the smoke bench's 4 fF REFM load. REF has a 1 ns
period, 50% duty and 30 ps linear edges. TAPN and TAPH are periodic copies
delayed by d and d/2. EN rises at 3 ns, and a 20 kΩ / 0.05 pF loop model
holds the external bias at 0.6 V throughout. Each phase lasts 10 ns.
Changing phase can itself produce an edge. The minimum and maximum for
each signal are taken over two complete cycles starting 7 ns into each
plateau, away from startup and phase switching. Logic high and low below
refer to 0.54 V, half the 1.080 V supply.

| d/T | Window (ns) | `b_up` | `a_up` | `a_dn_n` | OVER | RST (V, min to max) |
|---|---|---|---|---|---|---|
| 0.8 | 7–9 | L | H | H | L | −0.00043 to 0.00041 |
| 0.9 | 17–19 | H | H | H | H | 1.07983 to 1.08015 |
| 1.0 | 27–29 | H | L | L | L | −0.00044 to 0.00038 |
| 1.8 | 37–39 | H | H | H | H | 1.07984 to 1.08015 |

At 0.9 T, TAPH falls 50 ps before REF rise and TAPN rises 100 ps before
it. The stale high at `b_up` enables the other two high inputs. OVER stays
above 1.0796 V and `set` above 1.0799 V. This is a sustained level at a
legal delay. A closed-loop acquisition failure would also depend on how the
real line traverses this phase.

At T, REF falls and TAPH rises at 28.0150 ns. Inside `XBUP`, the master
enable `ckb` rises at 28.0774 ns and the slave enable `ckd` falls at
28.1183 ns. Both are above half rail for 40.9 ps. The two low TAPN
predicate inputs keep OVER low. Since `b_up` is already high here, this
case cannot bound a low-to-high feedthrough glitch. At 0.8 T it does hold
a low sample, and its peak is 9.493 mV over two falling edges. Neither
value provides a hold-time specification or a worst-case overlap.

## Baseline control and interpretation

The PR base, with `dffr_lv` at XBUP, receives the identical periodic
stimulus. Its RST stays above 1.0798 V at **both 0.8 and 0.9 T**, falls
below 0.4 mV at T, and stays above 1.0798 V at the 1.8 T fault. The
variant recovers 0.8 T and still fails 0.9 T. The common failure precedes
the introduction of the delayed slave. These four points do not locate
either edge of the false-reset band.

## Reproduction

Each request is a single local `klt sim` transient, `2p 40n`, using
ngspice 47, klt 0.9.2.dev111+g978f7464fae1, SG13G2 v0.3.0 MOS ss,
typical resistors, 1.080 V and 125 °C. Each deck contains the unmodified
supervisor export followed by the same probe body. The base export is from
`f77c41bf` (SHA-256 `281ab16ce9c1c1d432221f3a423401d14bef63f03540a40dd0a3779c3a49d773`).
The revised export is from `3813c46a` (SHA-256
`567be887ad74152b5b9991f6b93573106e341e03bed6110ba552b5f68613a884`).

The submitted requests, staged decks, generated corner decks and envelopes
are archived here. To replay, copy the directory, set `PDK_ROOT` for your
SG13G2 installation, and change only the prefix of `options.osdi_preload`
in each copied request to the installed model directory. From the copy run
`klt sim requests/near-lock.json --backend local --report-out replay.json`.
Use `requests/baseline.json` for the shared-cell control. Its slave clock
is REF, so it has no `t_ckd` measurement.

The envelopes include the model hashes and the extrema for every signal.
The baseline reported a dynamic gmin warning at initialization. Source
stepping completed and all 51 measurements returned. The revised run
returned all 52 measurements without diagnostics. Neither request sets
grading limits. A successful simulator exit includes the false reset.

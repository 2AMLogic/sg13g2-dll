# Endpoint replay, partial collection: one of 42 units graded

**#496 is not complete.** Three of the 42 units reached a terminal simulation outcome. One is graded, one is a solver failure and one waveform was rejected by the start readback. The other 39 have no terminal outcome: the shared batch fleet had no vCPU room for them, and their jobs were cancelled so that nothing starts unattended. No endpoint decision record is written on this evidence. All values are simulated schematic results, never measured.

## The graded unit: 0.8 GHz, tt / 1.20 V / 27 °C, s1 (alias s4a)

**The supervisor resets the loaded line repeatedly at about 0.80 T, and it does not reach one period in 2 µs.** T = 1.25 ns. s1 presets VCTRL to VDD, the minimum-delay end.

| Quantity | Observed |
|---|---|
| Traced launches | 1600 completed, 0 untraceable |
| Same-edge REF-to-T8 delay | 0.747–0.997 ns (0.597–0.798 T) |
| OVER and RST | 15 assertions each, first OVER at 129.09 ns, last at 1966.59 ns; neither high at time zero |
| Delay of the launch in flight at OVER (arrives after the assertion) | 0.798 T |
| Delay sampled from the last T8 rise at or before that REF | 0.794–0.795 T |
| VCTRL at OVER | 0.650–0.651 V |
| EN / PT / LOCK | EN high throughout; no PT pulse; LOCK never rises |
| Ideal-tap band, entry (0.920, 0.924] T to release (0.976, 0.980] T | never entered or crossed, in all 16 enabled reset-free intervals |
| Locked predicate at the end | fails: delay outside 2 % of T and VCTRL 560 mV peak-to-peak over the last 64 cycles |

- **Band entry before reset: absent.** The resets come about 0.12 T (150 ps) below the ideal-tap entry bracket of [decision 0027](../../../../spec/decisions/0027-supervisor-near-lock-across-row-2.md).
- **Interruption below T:** the last launch of all 15 reset-terminated intervals has a delay below T, and every delay completed before a reset is at most 0.795 T. The reducer's strict `interrupted_below_T` is null (indeterminate) for all of them, because that last launch had not reached T8 when RST rose.
- **Reaching one period: no,** within this 2 µs run.
- **Rail park or wrong-period settling:** neither. The run ends in a repeating ramp and reset.
- **Delay range:** 0.798 T is where reset cut the ramp off. It is not the line's upper limit.
- The maximum transient step is 20 ps and crossings are interpolated between saved points. No step-convergence study was run, so the numerical uncertainty of these delays is not established.

The stored trace holds every cycle, assertion and transition. This is one start at one corner and frequency. It says nothing about the other 41 units. The cause of an assertion this far below the ideal-tap band is not probed here; [decision 0026](../../../../spec/decisions/0026-real-tap-reset-region-ttff.md) reports stale samples on the real taps at 1 GHz.

## The two other collected units (0.8 GHz, tt)

- **s2 (alias none): solver failure, ungraded.** ngspice aborted at startup with `timestep too small`; source stepping failed and no initial operating point was found. Not retried, so no solver setting differs from the staged request.
- **s3 (alias s4b): ungraded.** The run completed, but `ic_seen` reads 0.52191 for a requested preset of 0.5, outside the harness's 0.02 tolerance. The check is unchanged. Whether other s3 units read the same is not known; look at this before spending fleet time on the rest of the s3 units.

## All 42 units

`G` graded, `S` solver failure, `R` waveform rejected, `–` no terminal outcome. s4a is the same unit as s1, and s4b the same unit as s3. Job IDs and reasons per unit are in [units.json](units.json).

| Start | 0.8 GHz ss | 0.8 GHz tt | 0.8 GHz ff | 1.2 GHz ss | 1.2 GHz tt | 1.2 GHz ff |
|---|---|---|---|---|---|---|
| s1 (= s4a) | – | G | – | – | – | – |
| s2 | – | S | – | – | – | – |
| s3 (= s4b) | – | R | – | – | – | – |
| s5a | – | – | – | – | – | – |
| s5b | – | – | – | – | – | – |
| s5c | – | – | – | – | – | – |
| s5d | – | – | – | – | – | – |

The ss corner is 1.08 V / 125 °C and ff is 1.32 V / −40 °C.

## Submission history

1. `--submit-only --max-units-per-job 1 --wait-for-capacity 600` for the four requests. The f080 loop was stopped by the session's background time limit; the other three exited 1. Refusals named the shared `BATCH_MAX_VCPU=1024` budget.
2. Six rows left `launching` (unconfirmed) were cancelled, because `--resume` does not replace an unconfirmed job.
3. A first `--resume` with `--capacity-retries` added was refused, since the flag changes the request fingerprint. It launched nothing.
4. `--resume` without it, repeated per group. It assigned new job IDs to the unlaunched units. No unit beyond the first three launched in over an hour.
5. The clients were terminated and all 39 uncollected jobs cancelled. An EC2 listing right after showed no instance of these jobs.

`units.json` lists for each unit its first-submission ID and, where different, its `--resume` ID.

## Provenance

- DUT: the staged identity of the [staging record](../20261231T141258Z-endpoints-staged/record.md), `staged_dut_sha256` `68239540fbd9658fe6308ae306169c4dc1b5fe3d2cb5b2377208ea873daeabc3`; source netlist and wrapper hashes are in [manifest.json](manifest.json). Regenerated at `e57146495dde768e94c80ce91fc70dbd338ae07e` with `near_lock_starts.py --endpoints`; `sim/check-pins.sh` passed.
- Client klt `0.10.18.dev19+gfea19da94d5e`; the collected jobs ran on runner klt `0.10.9` with ngspice 47. Per-job worker environment and model hashes are in the f080 envelope.
- Corner sections: the envelope reports `batch_process_sections_unconfirmed` for all three jobs, because the runner returned no `process_sections` readback. The per-job corner decks, collected from the jobs, select `mos_tt` (`cornerMOSlv.lib`), `res_typ` (`cornerRES.lib`) and `cap_typ` (`cornerCAP.lib`), so the tt comparison with the ideal-tap band rests on the decks, not on a runner readback. In their `.include` line, the local collection directory is replaced by `<collection>`.
- Waveform SHA-256: s1 `b1b3684b0a9b04e8250f27d279840b47b87e7ef38600c3b88279b110c34cee22`, s3 `6fdbb8ad8191da8d181b4b3a58b6b5a1940c5be79286fbae2e3a508c792bca5b`. The raw waveforms are not committed.
- [artifacts](artifacts) holds, gzipped: the f080 envelope and reducer trace, ngspice logs and corner decks of the three units, the last `--resume` envelope of each group (a lost or unlaunched shard appears as an errored corner there), shard maps before `--resume` and before the final cancel, submit and resume logs, and cancel receipts. AWS account and bucket identifiers are redacted.
- The first commit of the trace was unreadable: the account-ID redaction also replaced digits inside 21 timing values. The three completed or failed jobs' results were collected again, without launching a simulation; both waveform hashes matched the values above, and the unchanged reducer regenerated the trace from them and the stored envelope.

[Requests](requests) · [Decks](decks) · [Replay and collection](../../README.md#loaded-line-acquisition-at-the-frequency-endpoints)

# Decision 0033 bypass on the 0035 sensor · staged 2027-01-01

**No batch unit launched.** This is the input record for #557, a simulated
mixed-model diagnostic at the three reduced corners. The assertion comparison
has no result yet. The timings from [#554](../20270101T071638Z/record.md) were
obtained with a different sensor and start-up circuit. No spec row, decision
or schematic changes on this evidence.

## Pair

Both detectors start from `design/netlist/lock_detector.spice` at `b275b2a5`.
Both clear `XS1` with `active`. The candidate adds a phase NAND, the `TRACK`
pin, a local inverter and a complementary LV switch across `XRL1` through
`XRL5`. The NAND senses only `s1` and `s2_n`.

| Source | SHA-256 |
|---|---|
| [Control detector](control/lock_detector.spice) | `c1ad68d5953903b20fda0420dc20ef8ce7f1cee137d36af8633785e18936416c` |
| [Experimental detector](bypass/lock_detector.spice) | `7f5ae20f7012ca1a302ef506417041a86df427f01a5f6a48c2f863ba011bbb44` |
| [Common testbench](control/loop/decks/tb_f100.spice) | `7c7b59165ca71089b961bb316baddd4ea26b20601d664257cd7615158407878a` |
| [Control mixed DUT](control/loop/decks/dut/mixed_lock.spice) | `f2f846383ac7374752ac57706325f461411f42eab56759347a549e2e051dd713` |
| [Bypass mixed DUT](bypass/loop/decks/dut/mixed_lock.spice) | `de50864590333f4eaa01defeec151faf1c2e5ad0a2178ca5954166910de521a4` |

Both loop requests apply 1 GHz for 2 µs with 20 fF on LOCK, disable at
800 ns and re-enable at 900 ns. The 5,024 measurement cards are identical.
The candidate saves additional solver vectors for the switch. Both nominal
sensor requests use the five original slew cases with the filter in circuit.
The actual trajectory decks require the loop captures.

## Validation and submission

The PDK pin check passed with IHP-Open-PDK v0.3.0 and the four models
built by `sim/harness/common/build-osdi.sh`. Both `dllbench.py check` runs
passed. Client klt `0.9.2.dev111+g978f7464fae1` validated each request with
`--backend batch --wait-for-capacity 600 --dry-run --format json` for
tt / 1.20 V / 27 °C, ss / 1.08 V / 125 °C and ff / 1.32 V / −40 °C,
with typical resistors and capacitors. Its only warning was that it ignores
the `_comment` field.

| Batch dry run | Control | Bypass |
|---|---|---|
| Mixed loop | [3 valid units](control/loop/dry-run.json) | [3 valid units](bypass/loop/dry-run.json) |
| Nominal sensor | [3 valid units](control/sensor/dry-run.json) | [3 valid units](bypass/sensor/dry-run.json) |

The first control loop submission [stopped before staging](control/loop/f100.stderr)
because the client could not locate the fleet provision script. The
[retry](control/loop/f100.retry.stderr) supplied the fleet checkout's script via
`KLT_BATCH_PROVISION_SCRIPT`. klt exited 4 with three `lost_shard` errors.
It could not spawn `aws` to upload the netlist. The submitting container
also lacked the `batch-runner-submit` profile. The
[shard map](control/loop/batch-shards.json) has three preassigned IDs, all
pending with null submit and launch timestamps. There was no capacity
decision, simulator run or lock verdict. No further grids were submitted.

The [compressed error envelope](control/loop/f100.failed.envelope.json.gz)
includes the model hashes and per-corner diagnostics. Inspect it from this directory with

```bash
gzip -dc control/loop/f100.failed.envelope.json.gz | jq '.corners[].diagnostics'
diff -u control/lock_detector.spice bypass/lock_detector.spice
```

## Next run

Use the [paired replay commands](../../README.md#paired-bypass-experiment) on a
batch-capable host with a fresh output directory. The archived absolute
model paths belong to the staging worker. Both acquisitions, the switch
and lag traces, the isolated trajectory replays and the design decision
remain outstanding. The 41 and 26 mV allowances from
[0033](../../../../spec/decisions/0033-vmov-cmp-track-until-phase-flags-pass.md)
are estimates for the previous sensor.

# Re-trace of the 2026-12-22 tt/ff waveforms with the one-to-one tracer

**The ff delays at OVER quoted from the [2026-12-22 record](../20261222T000300Z-near-lock-ttff/record.md) are unconfirmed.** That record used a tracer (`3534b0ff`) that can award two launches the same tap rise. With the current tracer (`ac0382be`), the latest REF launch at every ff OVER rise is untraced.

No new simulation. The nine waveforms of the 2026-12-22 runs were collected again from the batch fleet (`klt sim --attach --collect-partial` on the committed [shard maps](../20261222T000300Z-near-lock-ttff/artifacts/)), and all nine match the committed [hashes](../20261222T000300Z-near-lock-ttff/artifacts/waveform.sha256). Schematic simulations at 1 GHz, nominal devices: tt / 1.200 V / 27 °C and ff / 1.320 V / −40 °C. Simulated, never measured; no row is graded.

## Results

**tt** (s1, s3, s5b; [trace-tt.json](trace-tt.json)): every launch is traced, and the delays at OVER reproduce the old values (0.7523 T; 0.7529–0.9366 T on s3).

**ff** ([trace-ff.json](trace-ff.json) for the tracer's own output, [prior_launch.json](prior_launch.json) for the launch before):

| Start | Untraced / REF edges | OVER rises | Delay of the latest launch at OVER | Delay of the launch before it (T = 1 ns) |
|---|---|---|---|---|
| s2 | 53 / 2000 | 21 | untraced, all 21 | 0.807–0.809 T |
| s3 | 44 / 2000 | 22 | untraced, all 22 | 0.807–0.809 T |
| s5a | 0 / 2000 | 0 | none | none |
| s5b | 38 / 2000 | 19 | untraced, all 19 | 0.807–0.817 T |
| s5c | 22 / 2000 | 11 | untraced, all 11 | 0.807–0.818 T |
| s5d | 81 / 1800 | 20 | untraced, all 20 | 0.807–0.809 T on 18; the first 2 are untraced too |

- The old 0.794–0.797 T (s2, s3, s5b, s5c) and 0.654–1.024 T (s5d) come from pairings the current tracer rejects. They are neither confirmed nor shown to be wrong.
- s5d launches from 200.05 to 244.05 ns are untraced. The old record's statements that this start begins above one period and passes through it, with a first OVER at 1.024 ns, are unconfirmed.
- The largest uniquely traced ff delay is 0.8176 T, on s5c. This says nothing about the untraced launches.
- The launch before the latest one is a different quantity from the old table's. It is not asserted to be the delay the sampler captured; [0026](../../../../spec/decisions/0026-real-tap-reset-region-ttff.md) probes that directly for some s2/s3 assertions.

## Reproduce

From a collection directory `$c` holding `f100/` and `f100c200/`, with `$old` the 2026-12-22 result directory. `trace.py` keys its output by start state, so give it one corner at a time.

```bash
for x in tt ff; do
  grep "/mos_${x}_" "$old/artifacts/waveform.sha256" > "$x.sha256"
  python3 -I trace.py "$old/manifest.json" "$x.sha256" "$c" > "trace-$x.json"
done
python3 -I prior_launch.py "$old/artifacts/waveform.sha256" "$c" > prior_launch.json
```

`trace.py` is a byte copy of the one in the [ss record](../20261225T192024Z-near-lock-ss/record.md).

## Tool gap

The ss record's s2 envelope reads `pass` although `perr`, an optional measurement with a limit, produced no value: [2AMLogic/klayout-tools#11903](https://github.com/2AMLogic/klayout-tools/issues/11903).

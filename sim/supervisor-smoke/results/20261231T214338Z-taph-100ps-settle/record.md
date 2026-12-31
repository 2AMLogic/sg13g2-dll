# win_det TAPH setup at the 100 ps lead: ss MOS mismatch count settled (issue #509)

**PROBE, not a graded spec result.** ss / 1.080 V / 125 C only, SG13G2 v0.3.0, ngspice 47,
batch fleet. Simulated, never measured. Deck, stimulus, loads, scoring, seed and draws are
those of the [baseline](../20261229T193656Z-taph-100ps/record.md) (deck copied verbatim).

## Result

At a 100 ps falling-TAPH **pin** lead, with 32 shared MOS mismatch draws (seed `20261211`,
`vary: mismatch`, `seed_scope: shared`): **16 fail, 16 pass, 0 unresolved**. This is a
simulated sample count at one corner, not a yield.

The [draw table](mc_tab_settle.txt) gives, per draw, the last stale-high and first
low-capture pin leads and the bracket width. A draw fails when a stale-high point is above
100 ps and passes when a low-capture point is below 100 ps.

**Crossing precision.** The reports give each crossing to six significant digits, so a TAPH
fall near 1.4 ns is resolved to 0.01 ps (+/-0.005 ps); the REF rise is the ideal source
edge at 1.515 ns. A lead printed as 100.00 ps is not used to decide a draw. The closest
deciding points in the table are 99.97 ps (draw 21, pass) and 100.10 ps (draws 14 and 22,
fail).

The nominal result is unchanged: the baseline's 100.01 ps stale-high point stands, and
nominal ss fails.

## The run

One request, [`requests/settle.request.json`](requests/settle.request.json): 37 source
leads x 32 draws = 1184 units, all completed. [`gen.py`](gen.py) aims leads near
99.90, 99.97, 100.03 and 100.10 ps at each of the nine draws the baseline left open
(their offsets from source to pin differ), and adds the original grid's 265 ps source
point. The collected report is [`out/settle/report.json`](out/settle/report.json).

Batch jobs (`klt-sim-599de41ba7aedf4e...`, suffixes): `42bdac37216e`, `1b1626d31f99`,
`e9318ca100a8`, `65a965a257cb`, `b8aa62f12adf`, `0438ef7b530d`, `c31865d59bb8`,
`64de113c0e59`, `29c395b362dd`, `41dfa6df9770`, `f00eb157ed44`, `f426942ec25d`,
`09a5324b43c7`. The first invocation left three shards unlaunched for lack of fleet
capacity; a second with `--resume` ran them.

**Worker build.** All 13 shards ran ngspice binary SHA-256 `8b94cdad49b3...`, as did the
baseline reports. The original grid ran `e12148baf532`. The 265 ps source point repeats on
all 32 draws; the archived reducer (`mc_tab.py`) requires identical pin lead and capture
there and found no difference. The #389 refinement reports are not pooled.

## Reproduce

From this directory:

```bash
python3 -I mc_tab_settle.py
```

To rerun the fleet units, from the repository root (into a new result directory):

```bash
python3 -I <dir>/gen.py
klt sim <dir>/requests/settle.request.json --backend batch --wait-for-capacity 600 \
  -o <dir>/out/settle --report-out <dir>/out/settle/report.json
```

## What this does not show

MOS mismatch at one corner only; `mos_sf` not run; tt and ff not rerun; ideal 30 ps source
into `tap_buffer`, not the real delay-line tap.

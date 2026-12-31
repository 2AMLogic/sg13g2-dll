# Loaded-line endpoint replay staging

**All 42 units are ungraded.** The batch client validated the four requests. Submission of the first 0.8 GHz late-clock shard stopped during its first input upload because this worker lacked the `batch-runner-submit` profile. The shard map assigned three IDs in advance. Every `submitted_at` and `launch_started_at` field is null. Zero jobs launched. There are no endpoint waveforms or solver outcomes in this record. [Submission log](artifacts/f080c200.submit.stderr) · [Shard map](artifacts/f080c200.batch-shards.json)

## Simulation inputs

| Target-column frequency | Period | Ordinary-clock units | Clock delayed 200 ns | Launched |
|---|---:|---:|---:|---:|
| 0.8 GHz | 1.25 ns | 18 | 3 | 0 |
| 1.2 GHz | 0.833333333 ns | 18 | 3 | 0 |

Each row covers ss / 1.08 V / 125 °C, tt / 1.20 V / 27 °C and ff / 1.32 V / −40 °C with nominal devices and typical passives. Each unit requests 2 µs with a 20 ps maximum step, a 100 ps rise/fall REF at 50% duty, 20 fF on each tap and LOCK, 141 measurements and 16 saved vectors. The 1 GHz target column sets the duration and 2% delay tolerance for both frequencies. [Requests](requests) · [Decks](decks)

| Row-8 starts at each frequency and corner | Staged stimulus |
|---|---|
| s1 and s4a | VCTRL preset to VDD for 100 ps. The nominal 0.5 T preset clips to s1. |
| s2 | VCTRL preset to 0 V for 100 ps. |
| s3 and s4b | VCTRL preset to VDD/2 for 100 ps. The nominal 1.5 T preset clips to s3. |
| s5a | Free VCTRL, EN high, clock from power-up. |
| s5b | Free VCTRL, EN asserted at 200 ns while REF runs. |
| s5c | Free VCTRL, EN deasserted at 800 ns and reasserted at 900 ns while REF runs. |
| s5d | Free VCTRL, EN high, clock starts at 200 ns. |

DUT revision `685fb9f7c8f136e4c2f9e29fec884c36d419da2c`. The supervisor sees real T4 and T8. The manifest identifies the source netlist and wrapper by SHA-256. Their staged deck hashes to `68239540fbd9658fe6308ae306169c4dc1b5fe3d2cb5b2377208ea873daeabc3`. The request paths identify the staging worker's OSDI installation. The pinned PDK check passed. The MOS library and four OSDI hashes match the ideal-tap sweep. [Manifest](manifest.json) · [Ideal-tap sweep provenance](../../../supervisor-smoke/results/20261227T161521Z-near-lock-f0/record.md#provenance)

The structural check and `klt sim --backend batch --max-units-per-job 1 --dry-run` validated 18, 3, 18 and 3 units respectively with klt `0.9.2.dev111+g978f7464fae1`. Issue #496 still needs the simulated trajectories, their comparison with the ideal-tap brackets, and a decision on the implications for rows 2 and 8. Regenerate on a batch-capable worker so the requests point to that worker's installed models. [Replay and collection](../../README.md#loaded-line-acquisition-at-the-frequency-endpoints)

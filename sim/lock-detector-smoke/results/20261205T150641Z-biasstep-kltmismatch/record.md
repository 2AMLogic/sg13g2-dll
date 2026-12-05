# lock-detector-smoke record (vmov_cmp bias step probe: first submission, refused by the fleet runner)

**No unit ran; nothing was simulated.** Kept as the evidence for why `../20261205T145942Z-biasstep/`
names a different `klt` client from the one this worker provisions.

## What was submitted

The five requests of `../20261205T145942Z-biasstep/requests/` (unchanged since), through `sim_submit` in
`sim/harness/preflight.sh` with `--backend batch --wait-for-capacity 600`, from the worker's provisioned
`klt` 0.10.1.dev441+g94d56d7a3049, between 15:06:41Z and 15:11:29Z on 2026-12-05:

| centre | batch job | launched (UTC) | state |
|---|---|---|---|
| 0.600 V | `klt-sim-4b7da6e65fbd` | 15:07:03 | failed, exit 87 |
| 0.783 V | `klt-sim-397d876569c4` | 15:07:58 | failed, exit 87 |
| 0.850 V | `klt-sim-2a7f04ea0e0f` | 15:08:55 | failed, exit 87 |
| 0.895 V | `klt-sim-0ba3a705920c` | 15:09:55 | failed, exit 87 |
| 1.000 V | `klt-sim-46df2a2ddcc3` | 15:10:56 | failed, exit 87 |

## What came back

Each job launched on the fleet image `ami-09c14f55df4958cbd` (runner `klt` 0.9.0), ran about 7 s and
failed; `klt sim` exited 4 with every unit `error`, `code: batch_job_failed`. The 0.600 V envelope is kept
(`vmov_step_0600.envelope.json`); its diagnostic, verbatim:

> batch job klt-sim-4b7da6e65fbd finished 'failed' (job command exited 87): the job's klt reported: the
> fleet runner runs klt 0.9.0 but the submitting client is 0.10.1.dev441+g94d56d7a3049 -- the request was
> not run (update the runner image or use a compatible client)

with `runner_code: batch_runner_version_mismatch` and `runner_compatibility: mismatch`. The other four
envelopes carried the same error and were not kept; their `stderr` files and `artifacts/*/batch-receipt.json`
are. The `klt sim` stderr of each carries the client's own warning that it could not read the runner's
version before launch.

## Consequence

The recorded run was resubmitted with the same requests and decks from a throwaway `klt` 0.9.2
(`uvx --from "klayout-tools==0.9.2"`, the runner's major.minor). While the worker's `klt` (0.10.x) and the
fleet image's runner (0.9.0) differ in major.minor, the provisioned client cannot submit a batch job to this
fleet image.

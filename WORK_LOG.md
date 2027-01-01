# Work Log

Chronological record of merged PRs and closed issues. Maintained by the Guide role.

## Entries

## Archives

- [2026-11](work_log/WORK_LOG_2026-11.md)
- [2026-10](work_log/WORK_LOG_2026-10.md)

### 2027-01-01

- **PR #569**: chore(loom): resync installed Loom to v0.20.217
- **PR #567**: test(sim): stage the 0035 LOCK bypass comparison and sensor replay
- **PR #565**: Redraw vmov_cmp for the decision 0035 sensor and restore top-level LVS (#562)
- **PR #558**: Row 12: LOCK asserts late after a rail-to-lock VCTRL excursion in a mixed-model probe (#554)
- **PR #563**: vmov_cmp: make the movement threshold flat over VCTRL so ±6 mV ramps release at 0.895 V (#542)
- **PR #559**: Draw the lock detector start-up clear and restore DLL LVS and power evidence
- **PR #560**: Bracket the lock detector's phase window with the 100 ps REF edge (#556)
- **PR #550**: Hold LOCK low until the detector qualifies the input clock
- **PR #548**: Redraw the decision 0031 lock detector and restore DLL signoff evidence
- **PR #551**: win_det: sample TAPH on a delayed clock so ss captures at the 100 ps lead (#511)
- **PR #544**: fix(lock-detector): release LOCK on slow VCTRL ramps (row 12, ADR 0019)
- **Issue #562** (closed): Redraw vmov_cmp for the decision 0035 sensor and restore top-level LVS
- **Issue #554** (closed): Row 12: vmov_cmp may settle too slowly after a large VCTRL slew to assert LOCK within 128 cycles
- **Issue #542** (closed): Row 12: ±6 mV slow ramps at VCTRL = 0.895 V are still missed at tt and ff (decision 0031)
- **Issue #553** (closed): Layout: redraw lock_detector and dll_top with the #545 start-up clear
- **Issue #556** (closed): Row 12: bracket lock_detector's phase window with the spec's 100 ps input edge
- **Issue #545** (closed): lock_detector: LOCK can start high before any qualifying window (ff, VCTRL 0.895 V)
- **Issue #543** (closed): Layout: redraw vmov_cmp, lock_detector and dll_top for the decision 0031 lock detector
- **Issue #511** (closed): win_det: change the TAPH sampling path so ss captures at the 100 ps lead
- **Issue #539** (closed): Row 12: LOCK release misses the 128-cycle deadline on slow VCTRL ramps (ADR 0019)

### 2026-12-31

- **PR #541**: sim: settle win_det ss mismatch count at the 100 ps TAPH lead (16 fail / 16 pass)
- **PR #354**: test(sim): repeat the five-bias step probe on the #340 vmov_cmp
- **PR #512**: sim: win_det TAPH 100 ps lead: nominal ss fails; mismatch 14 fail / 9 pass / 9 unresolved; decision 0029
- **PR #537**: sim: partial endpoint collection at 0.8 GHz (1 of 42 units graded)
- **PR #535**: feat(sim): stage and trace row-8 acquisition at the frequency endpoints
- **PR #517**: test: independent ss rest-state starts and front-detector disposition (#481)
- **PR #498**: test(sim): bound the supervisor near-lock false reset across row 2's lock range
- **PR #524**: layout: build sub-cells and dll_top through one loop and reuse each verified GDS hash
- **PR #531**: Group coverage attempts by frequency and PVT corner
- **PR #530**: Share duplicate measurement detection with the delay-sizing grader
- **PR #529**: sim: build the one-stage delay record from the validated envelopes
- **PR #527**: sim: drop placeholder draw index from mc-spacing corner keys
- **PR #526**: Remove redundant mirror check and unused layout generator code
- **PR #525**: Stage row-8 acquisition requests with waveform capture in one pass
- **PR #523**: sim: build open-loop delay requests without generating closed-loop measurements
- **Issue #509** (closed): win_det: settle TAPH setup at the 100 ps lead (nominal ss capture and ss mismatch fail count)
- **Issue #364** (closed): Remove the per-archive vmov_cmp step-probe script pair: keep one tool at bench level, as ramp_probe.py does
- **Issue #346** (closed): Repeat #276 bias-step probe on the #340 vmov_cmp interface
- **Issue #481** (closed): ss rest states uncorrected: supervisor silent above 2 T, and the loop holds VCTRL against the 0008 sign argument
- **Issue #478** (closed): Supervisor near-lock exposure at 0.8 f0 and 1.2 f0: bound the false-reset interval across row 2's lock range
- **Issue #515** (closed): Build sub-cells and dll_top through one loop and reuse each verified GDS hash
- **Issue #520** (closed): Remove repeated attempt scans from the characterization report
- **Issue #518** (closed): Share duplicate-measurement checks with the delay-sizing MC grader
- **Issue #522** (closed): Reuse validated simulation envelopes in the one-stage delay grader
- **Issue #519** (closed): Remove placeholder draw indices from mc-spacing corner keys
- **Issue #513** (closed): Remove dead helper, redundant mirror pre-check and unused layer constant from the vmov_cmp and vbp_gen generators
- **Issue #503** (closed): Write row-8 acquisition requests with waveform capture in one pass
- **Issue #502** (closed): Build open-loop delay requests without generating closed-loop measurements

### 2026-12-30

- **PR #508**: sim: one-stage buffered-tap candidate; slow delay endpoint unresolved (#357)
- **PR #514**: test: trace slow-corner DLL rest states and reset recovery

### 2026-12-29

- **PR #480**: test(sim): run the ss row-8 starts and retry the tt/ff solver failures (#321)
- **PR #510**: chore(loom): resync installed Loom to v0.20.203
- **PR #442**: sim: win_det dffr_fast review findings (tap_buffer setup, MC, tt/ff near-lock, rising TAPH)
- **Issue #321** (closed): Bound and remedy the supervisor's false reset at 0.9 T at the slow corner
- **Issue #389** (closed): win_det dffr_fast: slave-clock reorder, real-drive setup re-bracket, tt/ff periodic probes, MC (PR #211 EE findings F1,F2,F4,F5,F6)
- **PR #506**: chore(loom): resync installed Loom to v0.20.200
- **PR #505**: chore(loom): resync installed Loom to v0.20.199

### 2026-12-28

- **PR #497**: test(sim): isolate the real-tap tt/ff false reset and record the reset region (#477)
- **PR #504**: sim(cp): record the decision 0025 charge-pulse grade (DUT fails, UP-open control detected)
- **PR #484**: feat: grade charge-pump pulse gain and overlap charge
- **PR #501**: chore: resync installed Loom surfaces
- **PR #500**: refactor(sim): read the reduced corner set once per DLL bench build
- **Issue #477** (closed): Real-tap tt/ff false reset: OVER asserts below 0.8 T and holds tt at its minimum delay. Own the remedy or the accepted limit
- **Issue #473** (closed): Grade the charge pump's charge per pulse with the corrected stimulus and fixed criteria
- **Issue #499** (closed): Read the reduced corner set once per DLL bench build

### 2026-12-27

- **PR #493**: refactor(sim): share the envelope-mutation helpers between the evidence tests
- **Issue #492** (closed): Share the duplicated envelope-mutation helpers across the four evidence-grading test modules

### 2026-12-26

- **PR #491**: chore(loom): resync installed Loom to v0.20.187
- **PR #490**: fix(sim): read the delay-closure area table from the run's saved deck
- **PR #487**: refactor: one 1 nm grid conversion for placement, matching and dll_top routing (#485)
- **PR #488**: fix(sim): build delay-closure request paths before writing JSON
- **PR #486**: chore(loom): resync installed Loom to v0.20.186
- **PR #483**: refactor: remove unused imports, parameters and bindings in layout generators and delay-closure code
- **Issue #489** (closed): Read delay-closure area from the saved candidate deck
- **Issue #485** (closed): Use one 1 nm layout grid conversion for placement, matching and dll_top routing
- **Issue #482** (closed): Build delay-closure request paths before writing JSON
- **Issue #479** (closed): Remove unused imports, parameters and bindings in three layout generators and delay-closure code

### 2026-12-25

- **PR #437**: test(sim): bound the slow-corner supervisor false-reset interval
- **PR #475**: chore(loom): resync installed Loom to v0.20.184

### 2026-12-24

- **PR #471**: chore(loom): resync installed Loom to v0.20.176

### 2026-12-22

- **PR #469**: chore(loom): resync installed Loom to v0.20.165
- **PR #468**: test: retire the migration-test pin and restore the release copy
- **PR #465**: chore(loom): resync installed Loom to v0.20.164
- **Issue #466** (closed): Retire the migration-test pin that causes 13 false failures

### 2026-12-21

- **PR #463**: docs: drop the README repo-layout claim that the spec is ratified
- **PR #460**: docs: drop the README's claim that agents work from a ratified spec
- **PR #458**: docs: correct the README's account of the full DLL layout status
- **PR #456**: docs: refresh the roadmap to 2026-12-21
- **Issue #461** (closed): README repo-layout block still calls the proposed spec ratified
- **Issue #459** (closed): README claims a ratified spec while the spec is proposed
- **Issue #457** (closed): Correct the root README’s full DLL layout status

### 2026-12-19

- **Issue #342** (closed): Batch klt sim from the worker's provisioned klt is refused by the fleet runner (client 0.10.1, runner 0.9.0)

### 2026-12-17

- **PR #455**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-16

- **PR #453**: chore(loom): resync installed Loom to v0.20.144
- **PR #452**: chore(loom): resync installed Loom to v0.20.136

### 2026-12-13

- **PR #444**: chore(loom): resync installed Loom to v0.20.125
- **PR #451**: feat(sim): add lock and phase coverage report against corner grid
- **Issue #450** (closed): T1 item 8 — report lock and phase coverage against the declared corner grid

### 2026-12-12

- **PR #447**: fix: unify sim envelope diagnostic screening across graders
- **PR #448**: fix: count expanded request units in mc-spacing fleet guard
- **Issue #74** (closed): Consolidate klt sim envelope screening onto evidence.basic_problems: five graders disagree on what a diagnostic is
- **Issue #446** (closed): Use one request-unit calculation for the mc-spacing fleet guard and coverage report
- **PR #440**: docs: index delay-line decisions 0021 and 0022
- **Issue #438** (closed): spec/README.md decision index is missing the 0021 and 0022 rows

### 2026-12-11

- **PR #381**: refactor(sim): share the five-bias step probe across archives
- **PR #443**: Stage the one-stage DLL candidate and verify its buffered feedback path

### 2026-12-10

- **PR #439**: fix(layout): verify the fast TAPH sampler through dll_top
- **PR #436**: docs(sim): dated erratum beside the Nov 23 supervisor setup record
- **PR #211**: supervisor: sample win_det b_up with a local dffr_fast to restore ss reset release
- **PR #435**: sim(mc-spacing): record four unlocked draws and sampled delay ranges
- **PR #432**: sim(mc-spacing): record ss negative control on extracted dll_top (unlocked, n=2)
- **PR #431**: refactor(layout): share the mos_array request and pad_centre in common.py
- **PR #427**: feat(layout): commit dll_top DRC envelope, cite as T1 item 3
- **PR #425**: feat(sim): mc-spacing bench scaffold and dll_top extraction (Part of #173)
- **PR #429**: fix(signoff): derive the T1 item-1 pin in check-signoff.sh --write
- **PR #424**: feat(layout): klt erc supply spec and report for dll_top (T1 item 11)
- **PR #426**: fix(signoff): pin T1 item 1 to the committed design-sources inventory hash
- **PR #423**: feat(layout): anchor top-level pins in all per-cell LVS requests
- **PR #421**: feat(layout): commit dll_top LVS match envelope, cite as T1 item 4
- **PR #417**: fix(layout): move cp's DN pin label onto its track; re-attest dll_top
- **PR #414**: feat(layout): assemble dll_top GDS and attest T1 item 2 (slice 3 of #25)
- **PR #413**: feat(sim): no sizing change to the 0020 delay cell closes the ss range (decision 0022)
- **Issue #336** (closed): Scale lock-detector probe stimulus to the corner supply (ss runs overdrive inputs by 120 mV)
- **Issue #433** (closed): Re-verify LVS after decision 0018: 146-device win_det, supervisor and dll_top (restores T1 items 4 and 11)
- **Issue #148** (closed): Supervisor and lock detector fail at ss / 1.080 V / 125 C: win_det mis-sample and vmov_cmp still-sensor (remedy for #145)
- **Issue #251** (closed): Add a dated erratum to the November 23 supervisor setup record
- **Issue #275** (closed): Supervisor evidence records cite spec/decisions/0017 for a record renumbered to 0018
- **Issue #213** (closed): Record and bound dffr_fast's falling-edge master/slave transparency overlap in decision 0017
- **Issue #195** (closed): Restore supervisor reset release at ss with adequate TAPH sampler setup margin
- **Issue #430** (closed): Layout generators hand-copy the klt gen mos_array request four times: move it into layout/common.py
- **Issue #26** (closed): T1 item 3 (DRC clean): klt drc on dll_top and its sub-cells, with the coverage disclosure
- **Issue #428** (closed): scripts/check-signoff.sh --write does not re-pin the item-1 inventory hash, so a design-source change silently demotes T1 item 1 with CI green
- **Issue #29** (closed): T1 item 11 (power delivery): klt erc supply spec for dll_top, with supplies paired in LVS
- **Issue #420** (closed): T1 item 1 grades stale_evidence: the block manifest pins an older item-1 inventory hash
- **Issue #422** (closed): LVS: per-cell requests leave anchor_top_level_pins unset, so delay_line tap-to-pin identity is unverified
- **Issue #27** (closed): T1 item 4 (LVS clean): klt lvs of dll_top against the schematic netlist
- **Issue #415** (closed): layout/cp: the DN pin label sits on no metal (x=16.0, y=32.1)
- **Issue #25** (closed): T1 item 2 (layout): dll_top GDS with a regular delay-line array, built by a committed script
- **Issue #367** (closed): Assemble dll_top GDS, extend build script, attest T1 item 2 (slice 3 of #25)

### 2026-12-09

- **PR #412**: feat(layout): vbp_gen delay-line bias cell, DRC clean and LVS match
- **PR #409**: feat(layout): lock_detector block from leaf streams, DRC clean and LVS match
- **PR #410**: ci: install klayout and fail on skips in layout unit tests
- **PR #406**: feat(design): vbp_gen generates the delay line's PMOS-head bias inside dll_top
- **PR #407**: feat(layout): drawn-geometry mirror check for hand-planned Cells
- **PR #404**: feat(layout): vmov_cmp VCTRL-ripple sensor, DRC clean and LVS match
- **Issue #411** (closed): Layout vbp_gen, the delay-line bias cell (T1 item 2, prerequisite of #367)
- **Issue #366** (closed): Layout the PFD, supervisor and lock detector with their leaf cells (T1 item 2, slice 2 of #25)
- **Issue #378** (closed): Layout lock_detector from its leaves (follow-up of #366, blocked by #377)
- **Issue #408** (closed): layout/tests: 14 klayout-dependent tests are skipped in CI, including every drawn-geometry guard
- **Issue #356** (closed): No cell generates the delay line's VBP bias (VDD - VCTRL): dll_top exposes it as a port
- **Issue #405** (closed): layout: give a hand-planned Cell a drawn-geometry mirror check (vmov_cmp's matched-pair assert is transform arithmetic only)
- **Issue #377** (closed): Layout vmov_cmp: the VCTRL ripple sensor with its rppd low-pass and MiM (follow-up of #366)

### 2026-12-08

- **PR #402**: feat(layout): delay_cell, tap_buffer and the delay_line array, DRC clean and LVS match
- **Issue #365** (closed): Layout the regular delay-line array: delay_cell, tap_buffer, delay_line (T1 item 2, slice 1 of #25)
- **PR #400**: feat(layout): supervisor block from its leaves, DRC clean and LVS match
- **PR #399**: feat(layout): rail_cmp comparator layout (DRC clean, LVS match)
- **PR #398**: chore(loom): resync installed Loom to v0.20.112
- **PR #397**: fix(sim): fail a graded envelope whose corners array holds no sample
- **PR #395**: fix(sim): diagnose a Monte Carlo envelope whose corners array is empty
- **PR #393**: fix(sim): check a graded Monte Carlo envelope's samples, not only its rollups
- **PR #391**: fix(sim): validate control envelopes before the repeat comparison
- **PR #359**: fix(sim): grade delay-sizing MC controls via the shared repeat check
- **Issue #379** (closed): Layout supervisor from its leaves, with the XMRST pull-up (follow-up of #366, blocked by #376)
- **Issue #376** (closed): Layout rail_cmp: the 24-unit rppd ladder and the two rail OTAs (follow-up of #366)
- **Issue #396** (closed): evidence.py grades PASS for a PVT / IC envelope with an empty corners array (the non-MC half of #394)
- **Issue #394** (closed): evidence.py grades PASS for a Monte Carlo envelope with an empty corners array (the residual of #382/#392)
- **Issue #392** (closed): evidence.py reports PASS for a graded MC envelope truncated to one sample (the #382 hole on the graded path)
- **Issue #382** (closed): evidence.py --control reports PASS for a truncated or duplicate-ID control pair
- **Issue #240** (closed): Use the shared repeat check for delay-sizing Monte Carlo controls

### 2026-12-07

- **PR #388**: chore(loom): resync installed Loom to v0.20.108
- **PR #387**: fix(sim): name unevaluated corners; say which ngspice figure is which
- **PR #384**: feat(sim): run the DLL row benches against the item-1 netlist
- **PR #373**: docs: amend 0014 so method item 5 names the two-reading refinement
- **PR #380**: feat(layout): lay out the PFD and its thirteen logic leaves
- **PR #362**: refactor(sim): build reduced-set units with passives once in gridspec
- **PR #375**: refactor: replace layout build's temp run summary with a Bash array
- **PR #374**: chore(loom): resync installed Loom to v0.20.103
- **Issue #386** (closed): sim/README.md states two ngspice versions; the absent-figure verdict line does not name its corners
- **Issue #363** (closed): Decision 0014 method item 5 still says one refinement run; the bench averages two
- **Issue #385** (closed): Pin a Ruff configuration (line length) so "format checks passed" claims are reproducible
- **Issue #361** (closed): Build the reduced set's passive sections in gridspec once: the edgedet-srlatch-ss runner and the ramp probe each carry a copy
- **Issue #370** (closed): Keep layout build run summaries in memory

- **PR #372**: feat(signoff): derive the item-1 inventory from design/ and BLOCKS
- **PR #371**: chore(loom): resync installed Loom to v0.20.101
- **Issue #58** (closed): T1 item 1 (dll_top): draw dll_top schematic, export netlist, attest item 1
- **Issue #369** (closed): Derive the item-1 inventory from design/ and netlist.sh's BLOCKS: the hand-kept list attests 78/78 with PR #211's four new design sources unlisted
- **Issue #352** (closed): Read the slow-ramp probe’s three PVT corners from sim/corners.json
- **Issue #350** (closed): Declare each netlist export once with its required subcircuits
- **Issue #276** (closed): Locate the vmov_cmp movement threshold at the in-lock VCTRL, not only at the 0.600 V bench point
- **Issue #250** (closed): Describe refinement runs once in the row 6 noise report
- **PR #360**: fix: state the noise report's calibration procedure in one place
- **PR #358**: feat(design): add dll_top, resize the delay cell per 0020, attest item 1

### 2026-12-06

- **PR #353**: refactor(sim): read ramp-probe corners from sim/corners.json
- **PR #351**: refactor: fold netlist.sh expected_subckts into its BLOCKS rows
- **PR #343**: docs(sim): vmov_cmp step threshold at candidate in-lock VCTRL biases
- **PR #349**: chore(loom): resync installed Loom to v0.20.95

### 2026-12-05

- **PR #345**: feat(sim): add the lock-detector slow-ramp release probe
- **Issue #320** (closed): Check lock-detector release on a slow VCTRL ramp across the 64-cycle predicate window
- **PR #344**: fix: raise vmov_cmp ss quiet margin via per-flag inv_lv + NOR2
- **Issue #340** (closed): vmov_cmp: raise the sa/sb quiet margin into nand2_lv at ss (11 mV at the low-VCTRL flag minimum)
- **PR #341**: docs(sim): nand2_lv trip measured; sa/sb quiet margin thin at ss
- **Issue #230** (closed): Measure the vmov_cmp stillness flags' logic-level margin into nand2_lv (sa/sb are analog mid-rail levels)
- **PR #229**: feat: replica-referenced threshold stage restores vmov_cmp STILL at ss
- **Issue #196** (closed): Restore lock-detector VCTRL movement sensing at the ss smoke operating point
- **PR #338**: chore(loom): resync installed Loom to v0.20.92
- **PR #337**: fix(sim): scale lock-detector bench clocks with the corner supply

### 2026-12-04

- **PR #334**: chore(loom): resync installed Loom to v0.20.87
- **PR #333**: chore(loom): resync installed Loom to v0.20.86
- **PR #331**: chore(loom): resync installed Loom to v0.20.84

### 2026-12-03

- **Issue #325** (closed): Count row 7 and row 12 failures directly in the DLL bench grader
- **PR #327**: refactor: accumulate row 7/12 failure totals directly in dllbench
- **Issue #329** (closed): Draw each two-track charge-pump connection with one call
- **PR #330**: refactor: replace vrun/via/via triplets with Cell.vlink in cp layouts
- **Issue #324** (closed): Reuse the delay-sanity stimulus deck in delay-sizing
- **PR #328**: refactor: take the delay-sizing bench body from the delay-sanity template
- **Issue #318** (closed): Remove unused pad_s/pad_d/pad_g/unit_x and PAD_W from layout Part helper

### 2026-12-02

- **PR #313**: test: deduplicate harness test fixtures and avoid extra corpus scans
- **Issue #312** (closed): Remove duplicate loader/fixture setup, superseded latency test, and redundant corpus scans in sim/harness/tests
- **PR #310**: refactor: drop unused layout state and redundant JSON reads in graders
- **PR #308**: test: move the corners-file fixture writer into a test-less base class
- **Issue #309** (closed): Remove unused Cell/Part state and drawing return values in layout/common.py and redundant JSON/envelope reads in sim graders
- **Issue #306** (closed): Stop running the four full-grid tests twice under ReducedSet
- **PR #304**: refactor: drop unread grader slots, duplicate Symbol.order, and unclosed inline JSON I/O
- **Issue #303** (closed): Remove unread tuple/dict slots in sim graders, duplicate Symbol.order, and remaining inline json.load(open()) calls
- **PR #300**: docs: drop duplicate October 17 PR bullet from WORK_LOG.md
- **PR #299**: refactor: drop unused grader state and schematic symbol metadata
- **Issue #296** (closed): Remove write-only fields in sim graders, unused Symbol.note in mksch.py, and unused json import
- **Issue #295** (closed): Remove the spurious PR #10 entry from the October work log
- **Issue #262** (closed): Guide WORK_PLAN ticks cannot earn the docs-only fast path: installed surfaces predate the #15220 render-hash receipt
- **Issue #290** (closed): Remove the retired worktree:return npm script
- **PR #292**: chore: remove dangling worktree:return npm script
- **Issue #285** (closed): Remove duplicate JSON loaders left after #283: gridspec.load_json and inline json.load(open()) in summarizers
- **PR #291**: refactor: route sim summarizers and gridspec through evidence.load()
- **Issue #288** (closed): Remove dead code in sim bench scripts: unused render() ok flag, deck/body params, delay-sizing tuple fields, and json import
- **PR #289**: refactor: remove dead code from sim bench generators and graders
- **Issue #281** (closed): Remove unused layout helpers, write-only Cell ledgers, and phantom cp track constants
- **PR #287**: refactor: remove dead layout helpers, write-only Cell ledgers, and phantom cp tracks
- **PR #284**: refactor: share one environment formatter and loader in sim/harness
- **Issue #283** (closed): Remove inline environment formatter in evidence.render() and duplicate loader/header slice in sim/harness/dllbench.py

### 2026-12-01

- **PR #273**: chore(loom): resync installed Loom to v0.20.59

### 2026-11-30

- **Issue #271** (closed): Unit-test sim/delay-sizing/summarize.py: dead-zone boundary and rail-margin independence
- **PR #272**: test: pin the delay-sizing dead zone derivation with in-memory envelopes
- **Issue #73** (closed): Row 4 Monte Carlo phase spacing has no limit: decide whether the spec states a statistical limit or a budgetable σ (from #72 item 3)
- **PR #174**: docs: record commit-later decision for a row 4 Monte Carlo spacing limit
- **PR #260**: chore: resync installed Loom surfaces

### 2026-11-29

- **Issue #267** (closed): Derive the delay-sizing dead-zone boundary while writing the tap table
- **PR #270**: refactor: derive delay-sizing dead zone in the tap table writer
- **Issue #263** (closed): Remove private provenance and loader helpers in sim/pfd-fit/grade.py: route through sim/harness/evidence.py
- **PR #264**: refactor: route pfd-fit grade.py provenance, tag and loader through evidence helpers
- **Issue #265** (closed): evidence.environment_lines renders an unrecorded engine as "None None", not "unrecorded"
- **PR #266**: fix: render an unrecorded engine as "unrecorded" in evidence.environment_lines

### 2026-11-27

- **Issue #257** (closed): Compute row 7 lock time directly from the final settled samples
- **PR #258**: refactor: derive row 7 lock time by a reverse scan of the samples

### 2026-11-26

- **Issue #254** (closed): Clean up temporary directories created by DLL bench tests
- **PR #255**: test: clean up DLL bench test scratch directories with addCleanup
- **Issue #252** (closed): Grade DLL bench rows from the saved run manifest
- **PR #253**: fix: grade DLL benches from the saved manifest, not live bench.json
- **Issue #247** (closed): Use relative paths to identify readers in the bench namespace guard
- **PR #249**: fix: identify bench namespace readers by their sim-relative paths
- **Issue #245** (closed): Use the deck calibration calculation in the noise-method report
- **PR #246**: fix: use staged deck amplitudes in the noise-method report
- **PR #243**: fix: serialize osdi_dir in dllbench base_request, drop the post-write JSON rewrite
- **Issue #242** (closed): Remove post-write @OSDI_DIR@ rewrite loops in sim/harness/dllbench.py: pass osdi_dir into base_request()

### 2026-11-24

- **PR #237**: refactor: route delay-sanity corner headings through evidence.corners_of
- **Issue #236** (closed): Remove corner_of() in sim/delay-sanity/summarize.py: route through evidence.corners_of()
- **PR #234**: refactor: remove the unwired srlatch_fast cell
- **Issue #203** (closed): Remove srlatch_fast: unwired since the srlatch_buf rewire (#151)
- **PR #232**: refactor: route loop_filter layout through common.Cell
- **PR #228**: test: run overlapping build.sh invocations in concurrent summary test
- **PR #227**: fix: report missing LOCK latency samples apart from wrong LOCK timing
- **PR #225**: fix: report a missing lock_end as such in the row-12 verdict
- **PR #222**: layout: publish DRC/LVS reports atomically, guard stub window and part dbu
- **Issue #231** (closed): Remove inline klayout.db boilerplate in layout/loop_filter/generate.py: route through common.Cell
- **Issue #226** (closed): layout/tests: test_concurrent_summary_isolated passes on the pre-fix build.sh, so it does not guard the clobber it names
- **Issue #224** (closed): dllbench row-12 latency verdict: missing ls_* samples are reported as 'wrong LOCK timing'
- **Issue #221** (closed): layout/: build-script hardening and two disclosure corrections carried over from #194 review
- **Issue #219** (closed): dllbench row-12 verdict: a missing lock_end is reported as 'LOCK inconsistent', and has no regression test

### 2026-11-23

- **PR #194**: feat(layout): lay out cp, cp_bias and loop_filter with per-cell klt drc and klt lvs
- **Issue #190** (closed): T1 item 2 (first slice): lay out cp, cp_bias and loop_filter with per-cell klt drc and klt lvs
- **PR #217**: feat: grade row 7 lock time and row 12 LOCK in the benches
- **Issue #91** (closed): Make the row 7 and row 12 verdicts grade something: dllbench computes lock time and LOCK consistency, then reports a pass without reading them
- **PR #208**: docs(pfd-fit): drop stale --require-pass from grade usage, restate run.sh no-local-fallback as fleet policy
- **Issue #207** (closed): pfd-fit bench: grade.py documents a --require-pass flag that does not exist, plus three retained-record/comment inaccuracies
- **PR #215**: docs: index decisions 0015 and 0016 in spec/README.md
- **Issue #212** (closed): spec/README.md index is missing rows for decisions 0015 and 0016
- **PR #209**: docs: correct the ctl_1g rest-state record to two states (0016)
- **PR #202**: fix: make the pfd-fit control state why its lanes are dead
- **PR #205**: test: decouple the noise-method record reproduction test from the live PDK pin
- **PR #193**: sim: diagnose the ss failures of win_det and vmov_cmp (setup margin, DC quiet window, one-shot/latch pair)
- **PR #200**: feat: rewire the PFD latch to srlatch_buf per 0015 and close the ss/1 GHz fit gate
- **Issue #204** (closed): Decisions 0008/0011 describe the sibling-polarity control as "held in reset"; the probed run shows two dead rest states (stuck set at tt and ff)
- **Issue #206** (closed): Decisions 0008/0011 and design/NOTES.md call the pfd-fit control "held in reset"; the probes show two dead rest states
- **Issue #201** (closed): pfd-fit control arm (ctl_1g) produces zero crossings on both lanes — a broken deck and the documented polarity failure are indistinguishable
- **Issue #199** (closed): noise-method record reproduction test couples a committed record to the live sim/pdk.json pin
- **Issue #189** (closed): Diagnose the ss failures of supervisor win_det and lock-detector vmov_cmp: measurement-only slice of #148
- **Issue #151** (closed): Redesign the PFD latch to srlatch_buf per 0015 and re-run the full fit gate

### 2026-11-22

- **PR #198**: fix: read noise-method record provenance from the envelope, not host disk
- **PR #152**: spec(0015): ratifiable buffered-lane-output PFD latch record with retained ss headroom probe
- **Issue #197** (closed): Remove disk OSDI re-hashing and duplicate envelope helpers in sim/noise-method
- **Issue #140** (closed): Operator ruling: closing the PFD fit gate at ss/1 GHz (C2, issue #136)

### 2026-11-19

- **PR #176**: docs: index decision records 0008-0012 and 0014 in spec README
- **Issue #175** (closed): spec/README.md decision-record index omits 0008-0012 and 0014
- **PR #185**: docs: correct the schematic-authoring docs and gate mksch staleness from netlist.sh --check
- **Issue #101** (closed): Correct the contradictory design-authoring docs and run mksch.py --check from design/netlist.sh --check
- **PR #181**: chore: re-vendor build-osdi.sh and read OpenVAF pins from --print-pins
- **Issue #179** (closed): Re-vendor build-osdi.sh at the new owner hash and read pins from --print-pins

### 2026-11-18

- **PR #180**: chore: ignore klt .spiceinit scratch in sim results
- **PR #178**: chore: drop vendored T1 checklist and --tiers-doc override
- **PR #168**: ci: run signoff and unit workflows on merge-group checks_requested
- **Issue #116** (closed): Stop vendoring design-evidence-tiers.md: the pinned klayout-tools 0.8.0 wheel already ships the identical 1053 lines
- **Issue #107** (closed): Stop committing klt's .spiceinit scratch file: 429 byte-identical copies are 19% of the repo's tracked files
- **Issue #167** (closed): Merge queue: add the merge_group trigger to the required-check workflow(s)

### 2026-11-17

- **PR #162**: chore(loom): resync installed Loom to v0.19.1306

### 2026-11-16

- **PR #154**: chore(loom): resync installed Loom to v0.19.1302
- **Issue #156** (closed): WORK_PLAN's operator merge-risk-hold section under-reports: #154 held since 06:51Z was absent from a 09:50Z Guide write

### 2026-11-15

- **PR #149**: sim: re-run supervisor and lock-detector smoke on the 3-stage edgedet; record ss probe failures
- **PR #147**: test: assert every read guarded knob is named in its Env block
- **PR #141**: design: 3-stage edgedet chain + sized srlatch_fast; gate still fails ss C2, two-knob refutation measured
- **Issue #145** (closed): Shared edgedet shortened 5 -> 3 stages: supervisor and lock_detector smoke evidence is now stale and unverified
- **Issue #142** (closed): Extend test_bench_env_namespaces.py with a documentation assertion: every *_RESULTS_DIR reader carries an # Env: line
- **Issue #136** (closed): PFD fit gate: C2 is still open at ss/1 GHz after the reset-path redraw (decision 0011 follow-up)
- **PR #143**: docs: document NOISE_METHOD_RESULTS_DIR knob in noise-method runner header
- **PR #144**: test: harden the bench env-namespace guard against silent coverage loss
- **PR #139**: fix: read recorded PVT corners from the envelope in cp-currents and delay-sizing headers
- **PR #133**: test: pin the committed envelope corpus to klt's backend provenance shape
- **PR #135**: fix: give each sim bench its own env-knob namespace
- **PR #132**: ci: gate the sim harness and pfd-fit unit suites in GitHub Actions
- **Issue #134** (closed): sim/noise-method/run.sh reads NOISE_METHOD_RESULTS_DIR with no # Env: header line
- **Issue #137** (closed): test_bench_env_namespaces guard: hardcoded helper list and nested-default parser blind spots
- **Issue #119** (closed): Two record writers still hand-copy the reduced_set corner triple that #99 removed from the other three
- **Issue #130** (closed): Pin the envelope backend shape, not just backend_of's reaction to a bad one: a klt pin bump can still crash a summarizer mid-record
- **Issue #120** (closed): Give each bench its own env-knob namespace: DS_VC and DS_RESULTS_DIR are read by two benches, SS_RESULTS_DIR by two more
- **Issue #118** (closed): CI never runs sim/harness/tests: the 83 harness unit tests are executed only by hand
- **Issue #111** (closed): Row benches document exit 6 for "a corner fails its row", but a real failing corner reaches exit 1 first
- **PR #131**: fix: grade a failed corner as exit 6 and an errored corner as exit 1
- **Issue #113** (closed): Redraw the PFD reset path so the fit gate's C2 passes at 1 GHz (decision 0011)
- **PR #129**: design(pfd): redraw the reset path on PFD-local cells; ss/1GHz fit-gate C2 stays open (0011)
- **Issue #115** (closed): Write the row 6 noise-method decision record and validate it on a known case
- **PR #128**: feat: row 6 noise-method decision record (0014) and its known-case validation bench
- **Issue #125** (closed): Deduplicate evidence.backend_of and dllbench.mvals: three backend spellings, one of which raises AttributeError
- **PR #127**: refactor: deduplicate backend_of and mvals into sim/harness/evidence.py
- **Issue #121** (closed): Collapse the two single-unit smoke runners onto one shared smoke_main: 23 of 31 lines are byte-identical
- **PR #126**: refactor(sim): collapse both single-unit smoke runners onto one smoke_main
- **PR #112**: docs: roadmap as of 2026-11-13

### 2026-11-14

- **Issue #114** (closed): Run delay-tap candidate B at 3x widening over the full grid and compare with the 4x result
- **PR #124**: sim: record delay-tap candidate B at 3x widening and compare with 4x
- **Issue #109** (closed): Consolidate the second reduced-set corner reader: sim/pfd-fit/make_bench.py rebuilds corners.units inline instead of gridspec.load_reduced_set
- **PR #122**: refactor(sim): read pfd-fit corners through gridspec, not a second json reader
- **Issue #99** (closed): Remove the hardcoded run-condition literals from the sim record writers: backend, simulator version, corner and unit are printed as constants while the envelope records them
- **PR #106**: refactor(sim): read run conditions from the envelope instead of printing them as constants
- **Issue #94** (closed): Power bench run.sh would exit 0 (documented as pass) on a DUT where row 10 is NOT GRADED
- **PR #110**: fix: exit 6, not 0, when a bench row gets no verdict
- **Issue #96** (closed): Remove the hv and HBT legs of the PDK pin and device smoke: decision 0007 dropped both families, but every bench preflight still requires their model files
- **PR #103**: refactor(sim): drop the hv and HBT legs from the PDK pin and device smoke
- **Issue #85** (closed): Remove the noise-method grep gate in sim/jitter/run.sh: it matches decision 0001 and reports a record that does not exist
- **PR #88**: fix(jitter): refuse unconditionally instead of reporting a record that does not exist
- **Issue #104** (closed): Remove the markdown-table scrape in cp-currents: K4 re-parses delay-sanity record.md instead of reading its envelopes
- **PR #105**: refactor: read K_dl from the delay-sanity envelopes, pin the source run
- **Issue #92** (closed): bug: grade() always reports a harness FAIL on the single-start-state benches (phase, power), because check_ic_applied demands >= 2 start states
- **PR #100**: fix(harness): expect per-axis start-state arity from the manifest, not a hard 2
- **Issue #89** (closed): Give klt one true version statement: scripts/klt.sh pins 0.8.0 for one caller while every bench and netlist.sh use the klt on PATH
- **PR #97**: docs: scope the klt 0.8.0 pin claim to the signoff records

### 2026-11-13

- **Issue #87** (closed): Make the stand-in DUT flags do something: supply_current and attestable are read by nothing, so the power bench passes at 0 mW
- **PR #93**: fix(harness): withhold the row-10 power limit on a DUT that draws no supply current
- **Issue #95** (closed): Remove design/inventory.json: an unreferenced partial item-1 inventory that attests a pass for three of nine tops
- **PR #98**: chore: delete the unreferenced partial item-1 attestation inventory
- **Issue #81** (closed): Remove ten copies of the klt sim submit block: add sim_submit to sim/harness/preflight.sh
- **PR #84**: refactor(sim): replace ten copies of the klt sim submit block with sim_submit
- **Issue #83** (closed): Remove the stale hand-written status paragraphs in design/README.md and design/NOTES.md: they say nothing was simulated while committed results show two failed gates
- **PR #86**: docs(design): replace the stale status prose with pointers to the evidence
- **Issue #82** (closed): Remove nine copies of the klt sim submit block: one sim_submit in sim/harness/preflight.sh
- **Issue #76** (closed): Remove the six per-bench reduced-corner files: read reduced_set from sim/corners.json instead of four hand copies
- **PR #80**: refactor(sim): read reduced-set corners from sim/corners.json, not per-bench copies
- **Issue #71** (closed): Remove the netlist.sh --check skip in delay-sizing: make the staleness gate ignore the klt header line
- **PR #79**: fix: strip klt's provenance header in netlist.sh so --check grades content
- **Issue #72** (closed): Consumer requirements from sg13g2-aib, re-compared at 381d989: 250 MHz, 4-vs-16 phases at 500 MHz, unbounded MC spacing, 5 ps rms jitter
- **PR #75**: spec: record 0013 disposing the re-compared aib requirements

### 2026-11-12

- **PR #69**: Bump Repo Skills 0.25.10 -> 0.26.1

### 2026-11-07

- **Issue #67** (closed): Delay-tap sizing comparison: one stage per tap (0010) vs widened two-stage, at ss/1 GHz, before ratifying 0010 (r7-q57)
- **PR #68**: sim: compare one-stage and widened two-stage delay taps at ss/1 GHz
- **PR #66**: Bump Repo Skills 0.25.1 -> 0.25.10

### 2026-11-06

- **Issue #63** (closed): Merge sim/lock-range into sim/false-lock: identical 2025-unit fleet grid simulated twice
- **PR #65**: refactor(sim): fold lock-range bench into false-lock to drop duplicate fleet grid
- **Issue #62** (closed): Redraw cp_bias and the CP dump follower to pass K1 and K5, then re-run sim/cp-currents
- **PR #64**: feat(design): redraw cp_bias and dump buffer to pass K1-K6; fix cp bench pwl extrapolation

### 2026-11-05

- **Issue #59** (closed): Dedupe copy-pasted smoke-bench summarize.py (lock-detector / supervisor)
- **PR #61**: refactor(sim): share one smoke-bench record grader
- **Issue #30** (closed): T1 item 1 (remainder of #24): run PFD fit gate, simulate CP, lock detector and supervisor
- **PR #60**: feat(sim): PFD fit gate and CP currents simulated; both fail, decision records 0011/0012
- **Issue #54** (closed): Draw the lock detector for spec row 12 (LOCK within 128 cycles, 20 fF load) and export it
- **PR #57**: feat(design): lock detector with window sampler, VCTRL movement sensor and 128-cycle filter
- **Issue #23** (closed): T1 item 1 (design sources): current-starved delay-line schematics, tap buffers and netlist on sg13_lv
- **PR #56**: docs: record delay-line sanity bench and propose one-stage tap fallback
- **Issue #53** (closed): Draw the false-lock supervisor (0005 parts 1 and 3, 0008 first-REF-edge mask) and export it
- **PR #55**: feat: draw false-lock supervisor with start-up REF mask and smoke bench


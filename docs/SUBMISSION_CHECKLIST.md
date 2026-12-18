# Final submission checklist — evidence, not a blanket completion certificate

Authority: uploaded *Semester Project – Computer Networks (Fall 2026)*, Submission 2, pages 3–4, plus the group's project plan. The instructor PDF requires one organized package per group; it does not specify an archive filename, a slide count or the actual portal upload fields. Confirm portal-specific instructions separately.

## Submit together

- Complete repository snapshot: `src/`, `scripts/`, `experiments/`, `tests/`, configuration, dependency files, README and documentation.
- `docs/final-group-report.pdf` (editable `.docx` is also supplied).
- `docs/final-presentation.pptx` and PDF reading copy.
- Raw measurements, per-run logs, utilization CSVs, summary tables and five figures in `results/`; offline/live evidence in `docs/verification/`.
- Working live demonstration; a prerecorded backup is useful but not a replacement for implementation or individual understanding.
- Identify external tools/references and individual contributions. Do not submit virtual environments, Git credentials, Office lock files or private keys.

## Instructor rubric coverage

| Requirement | Artifact/status |
|---|---|
| Source, configurations, dependencies, experiments | Present; `requirements-controller-py39.txt` adds reviewed controller pins; Linux tools remain system prerequisites |
| Technical report: objectives/scope/background/design/implementation/methods/results/limitations/references/contributions | Existing six-page results report retained; matching supplement added to DOCX/PDF for missing context, mechanisms, citations and checks |
| Setup/user documentation | README + SETUP_AND_DEMO.md, isolated controller recipe; full clean Ubuntu live reproduction NOT certified |
| Evaluation evidence and baseline | Historical 60 trials, 70 flow rows, 2,100 samples, five plots; report explains trade-offs and route-selection confound |
| Short presentation | Draft PPTX/PDF supplied; all members must rehearse and verify |
| Startup, normal operation and changed/failure condition live | Prior VM evidence exists; UPDATED build still needs live rehearsal |
| All members' overall/individual understanding | Cannot be replaced by code/files; rehearsal and viva preparation remain |

## Approved plan implementation versus acceptance evidence

| Feature | Implementation/evidence status |
|---|---|
| F1 topology / O1 reachability and alternate paths | Config and validator present; 10 switches, 8 hosts, 17 trunks, 8 host links; offline path checks pass; prior live pingall recorded separately |
| F2 discovery / O2 graph updates | Ryu discovery, down/up handlers implemented; prior live initial graph; fresh down/up rehearsal required on updated build |
| F3 host tracking | Host-facing-port classification and tracker implemented; final eight-host table cross-check should be shown in demo if asked |
| F4 custom heap/Dijkstra | 12 regression tests pass; unit-level algorithm evidence |
| F5 directional utilization | Counter delta / actual elapsed interval / capacity implemented and tested; no new live calibration in review sandbox |
| F6 flow installation / O4 forwarding | Destination-to-source sends, bidirectional cookies, idle timeout, flow-removal cleanup; prior one-pair OVS/PacketIn evidence; exact expiry instant was not captured |
| F7 recovery / O5 failover | Event-driven affected-pair reroute + barrier acknowledgement implemented; simulated tests pass; new structured timing requires new live evidence |
| F8 view / O6 status | Two-second refresh now matches the plan target; graph/routes/utilization/events; updated live view rehearsal remains |
| F9 evaluation / O7 comparison | Supplied batch/graphs preserved; measured improvement is NOT assumed |
| O3 lower maximum utilization with load-aware route choice | NOT demonstrated by historical S2 (both peak at 100%); fresh per-flow route decision under current load was not verified |
| Shared pinned VM / clean setup | Historical laptop and Rabiya VM differ; full shared clean-image acceptance is NOT met merely by new dependency pins |
| Ping gap versus controller timing side-by-side | Instrumentation and comparison tool now present and unit tested; actual new measured pair of values remains pending a fresh S3 run |

## Changes made in submission review

- No old traffic/results were edited, backfilled or fabricated.
- Dashboard refresh changed from five to two seconds.
- First physical up-to-down notification is logged once per outage as `RECOVERY_EVENT` JSON, with epoch and monotonic timestamps, event source and affected-direction count.
- Successful per-pair completion is logged only after all installation barriers; unaffected, partitioned or cancelled attempts are not successes. Notification-to-barrier time is not end-to-end delivery time.
- New S3 injection request is bracketed in `failure_injection.json`; the historical ping-gap boundary definition is retained and labeled.
- `compare_recovery.py` prints controller and ping intervals side by side for new logs; missing historical timing remains missing.
- Test runner includes separately located flow-manager tests; controller-review environment pins added.
- Environment capture defaults to a timestamped new file, not overwriting historical `docs/environment.txt`.
- Added report supplement, numbered references, demo/setup instructions and slide draft.

## Review verification

Baseline latest main reviewed: `ee41134` (merge PR #9). Review sandbox: CPython 3.9.25 / Ryu 4.34 / eventlet 0.30.2. All **48 tests passed, zero skips** using `scripts/run_tests.py --require-ryu`; this includes 11 separately located flow-manager tests. Ryu started and listened on an isolated OpenFlow port; no Mininet/OVS switches or live packets were connected in the review sandbox. Topology definition validator passed. See saved review output.

## Must do before claiming a fully demonstrated final build

1. Coordinate/freeze teammate edits. Apply/review the changes on a branch, not over unsaved work.
2. On the known-working VM, run the updated strict test suite with its compatible Ryu interpreter. Do not reinstall packages just to run it.
3. Rehearse startup -> pingall -> finite traffic -> fail an actually used hop-count link -> show alternate route and continuing replies -> restore link -> clean shutdown.
4. If time permits, run one fresh isolated S3 trial and save side-by-side timing. Do not relabel old ping gaps as new controller times.
5. Confirm report/PDF/slides layout, names/registration numbers and source acknowledgements. Each member must confirm code attribution and course AI-assistance rules.
6. Prepare a local recording as backup and ensure all members can explain the complete packet/failure journey.
7. Upload ONE organized package through the actual portal, with report/slides separately only if portal fields request them. A GitHub link alone is not a substitute unless instructor explicitly accepts it.

Do not hide remaining gaps by deleting the checklist, claiming every objective passed, or rebuilding the entire system just before the deadline. Optional extensions are excluded by the project plan.

## PR11 reconciliation follow-up

The reviewed PR11 integration preserves traffic-window peak selection (S2 uses
the transfer intersection), refuses run-directory collisions, removes redundant
preparation notes and keeps both injection metadata formats. Useful CSV/environment
contract details now live in RABIYA_CONTROLLER_INTERFACES.md. Eight new tests bring
the strict reviewed suite to 56 passing tests, zero skips; see
`docs/verification/pr11-review-tests.txt`. Saved-data window calculations accepted
all 60 unique trials and matched supplied summary peaks within 0.01 percentage
points, without rewriting them. This does not supply fresh S2 decision evidence,
new live recovery measurements, or a clean-machine install verification. The
original 48-test review statement remains a record of that earlier review.

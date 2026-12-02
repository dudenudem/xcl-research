# Pipeline-creation memory during title preparation

Write-up for review. No host, user, or title identifiers; code pointers are
repository-relative. Revised after an external review (2026-11-30); corrections are
integrated below. Implementation and adoption guide: `preparation-memory-bounds.md`.
Known holes and their symptoms: `known-edge-cases.md`.

## 1. System and phases

- A console title runs under an emulator on Linux. The guest's D3D12 pipeline state is
  translated to a Vulkan driver through a D3D12-to-Vulkan layer in the same process.
- "Preparation" runs before the title's first frame so that pipeline creation does not
  happen during gameplay: a creation takes hundreds of milliseconds to seconds in the
  driver, a visible hitch when it lands mid-scene.
- Preparation has two phases:
  1. Shader preparation: translate shader programs and cache compiled results on disk.
     Runs on worker threads inside the main title process.
  2. Pipeline check: for each recorded pipeline recipe, build the pipeline in a worker
     process so the driver's compiled pipeline is available. Runs on N spawned worker
     processes, each with a slice of the recipe list.
- Corpus in this case: 26,503 records; a used-shader list of 1,566; the pipeline check
  covers the full recipe list.
- Preparation must stay complete. Deferring recipes to on-demand creation moves driver
  compiles into the title and is exactly the hitch class being eliminated.

## 2. Observed failure

- During the **pipeline-check phase**, worker processes grow to 10–21 GB despite a
  3,072 MB per-worker budget. Two of four workers shed at the budget (a fresh process
  continues their slice); another reached ~20 GB (21 GB high-water mark observed).
- With several workers in that phase the preparation sum exceeds available RAM plus swap.
  The host became unresponsive and needed a forced reboot. Earlier kernel logs show
  out-of-memory kills of the supervising process (7.4–24.7 GB anonymous RSS each), always
  preferring the supervisor (OOM score adjustment 200) over the desktop.
- A run was killed by a RAM guard when host swap use had grown 5 GiB, at 23,166 of 26,503
  recipes checked (23 minutes in). The guard behaves as designed; the budget it stands in
  for does not.
- The shader phase itself did not OOM; its only anomaly was one record taking ~10 minutes
  (a slow compile, tracked separately).

## 3. Measurements

| Observation | Value |
|---|---|
| One worker, 1/20 slice (1,326 records), cold | 2,530 MiB peak |
| Average over that slice | ≈1.9 MB per record |
| One worker, 1/6 slice (≈4,417 records) | ≈13 GB |
| Pipeline-check run, 4 workers | two shed at 3,072 MB; ~20 GB worker; 21 GB HWM |
| Preparation sum at the kill | host swap +5 GiB over baseline, RAM available 8 GiB |
| Desktop session peak during the incident | ≈60 GB RAM, ≈20–31 GB swap; unresponsive |

The distribution has a heavy tail, so the average is not a scheduler input:

- 4,417 records × 1.9 MB would be ≈8.4 GB, but the 1/6 slice measured ≈13 GB.
- About 730 MB was retained for five large compute pipelines (500–670 KB of shader
  intermediate each), ≈146 MB per pipeline.
- One program's driver build took 5 minutes within 6 GB; its HLSL form did not finish at
  40 GB on a different driver stack. Those numbers are not from this stack.

Live verification after the bound landed: one record's build transient measured **13.9 GB**
(commit 6.97 GB); workers peaked 10.6–14.3 GB working set / 5.6–7.5 GB commit before the
budget ended the generation; the run's cgroup peaked at **30.9 GiB of a 40 GiB cap with
zero swap**. The record had no prior measurement, so it ran in the parallel phase — the
first-run gap described in §8.

Worker count does not change retained memory (each process's allocations die with it), but
it does multiply transient peaks, which is why scheduling matters.

## 4. What is not the owner (ruled out or measured)

- Pipeline objects: each built pipeline is released immediately after creation.
- Recipe index: stores only names and metadata stamps, not blobs.
- Driver blobs: written to disk (the "kept" counter counts writes), not retained in RAM.
- Translation and link caches: attribution on the compute path showed the growth is in
  per-record build memory, not these caches.
- Current Mesa's driver-level pipeline cache uses weak references: entries are dropped when
  the pipeline is destroyed, so it is not the retainer in current versions. The
  translation layer's own in-memory cache is the leading untested owner.

Relevant Wine semantics (they decide what the budget can see):

- `WorkingSetSize` is resident size (`VmRSS`).
- `PagefileUsage` / `PrivateUsage` is anonymous resident plus swapped (`RssAnon + VmSwap`).
- `PeakPagefileUsage` is set to the current value, not a true peak; high-water marks must
  come from `/proc/<pid>/status` (`VmHWM`, `VmSwap`) or the cgroup's `memory.peak`.

## 5. The budget and its four defects

Design: a worker may reach `budget` (default 3,072 MB) before its next record; when it
does, it drops caches and hands the rest of its slice to a fresh process ("generation"),
with a 512 MB reserve for the build in flight.

1. **Incomplete coverage.** The budget exists only for a spawned worker with a slice and a
   parent marker. The title process's own preparation phase satisfies none of these, and
   the graphics/mesh record worker has no budget, shed or resume at all.
2. **Intra-record transient.** The budget is checked between records. The 512 MB reserve
   was sized for a produced pipeline of ~200 MB, not the compiler's transient peak. A
   single large record can spike by many GB inside one build, invisible to the check.
   Several translation/compile threads run per worker and each checks only before taking a
   record; driver builds are serialized, translation is not, so the reserve covers one
   build while several may be in flight.
3. **Measure fidelity.** The budget reads resident working set. Under host paging the
   resident size shrinks while committed memory grows, so the check under-reports exactly
   when the machine is under pressure. `PagefileUsage` (anonymous resident + swapped) is
   the correct quantity and is already in the struct the code reads.
4. **Budget disabled at start.** If a worker's baseline working set is already within the
   reserve of the budget, the code logs "continuing unbounded" and disables the budget for
   that process. A worker that starts large then runs with no limit. (This line does not
   appear in the logs of the incident described above, so it is not that run's cause, but
   the behaviour is a real hole.)

For this incident the 20 GB worker is therefore either an unbudgeted spawn (graphics worker
or another path) or a single-record spike inside one build; the steady growth and the
resident-size measure cannot explain it.

## 6. Root-cause hypotheses

- **H1 — provider retention.** The translation layer and driver keep per-pipeline
  compilation artifacts alive until the device or process is destroyed. Confidence: high
  for compute (measured); the translation layer's cache is the untested owner; current
  driver versions use weak references and are unlikely retainers.
- **H2 — emulator-side compile transient (DXC).** The compiler that translates shaders to
  the driver's intermediate form has its own multi-GB peak; the ~10-minute compile is this
  component. Needs its own measurement, separate from the driver build.
- **H3 — driver build transient.** The driver's code generator and register allocator peak
  per record; measured separately from H2.
- **H4 — scheduling amplification.** N workers each starting a large record multiply the
  transient. Not a root cause, but it decides whether the sum fits.

## 7. Experiments

1. **Per-process, per-phase high-water marks** from `/proc/<pid>/status` (`VmHWM`,
   `VmSwap`) and the cgroup's `memory.peak`, so a run names the process and phase holding
   the 20 GB.
2. **Per-record peak**: sample at 1 s while building each record; record DXC peak and
   driver-build peak separately. This is the scheduler's input.
3. **Destroy experiment**: build N pipelines of one family, release each, measure RSS after
   every release. Confound: glibc keeps freed memory in its arenas — call `malloc_trim`
   or cap arenas before reading, or the result says nothing about the provider.
4. **Cache matrix**: same build set with the translation layer's cache off
   (`VKD3D_SHADER_CACHE_PATH=0`) and the driver's cache off (`RADV_DEBUG=nocache`); split
   owner from scheduler.
5. **Generation-of-one**: one record per process for the largest records; measure total and
   peak. Validates the scheduling without redesigning the budget.

## 8. Proposed design and order

Order matters: containment and coverage are cheap and independent of the diagnosis.

1. **Contain first.** Run preparation in a transient cgroup scope with `memory.max`,
   `memory.swap.max` and `memory.oom.group=1` (without the last, exceeding the limit kills
   one process — likely the supervisor — and leaves workers running). Guards kill the
   scope, never processes by shared name.
2. **Close the coverage holes.** Give the graphics/mesh record worker the same budget and
   generations; make a worker whose baseline is over the limit exit with an error instead
   of running unbounded; audit every spawn.
3. **Switch the measure** to `PagefileUsage`; take peaks from `/proc` or the cgroup.
4. **Attribute** with the cache matrix and per-record peaks (DXC vs driver).
5. **Then schedule.** Build size-aware scheduling from measured per-record peaks: records
   above a threshold build with global concurrency 1 in a process that exits afterwards;
   small records keep the per-worker budget and full parallelism. Peak becomes
   `max(single-record peak) + k × small-worker budget` for k parallel small workers.
   Until a record has a measurement, build it with concurrency 1 — otherwise the first run
   pays its transient in the parallel phase (measured: 13.9 GB for one record).

Complete preparation, no deferral, is a constraint throughout.

## 9. Acceptance criteria

- Full preparation completes inside the scope with no host swap growth.
- Per-process peak: parallel workers ≤3 GB; a one-record generation ≤ its measured peak.
- The 20–21 GB process is named: unbudgeted spawn, disabled-at-start budget, or
  intra-record transient.
- Unit tests: commit-based measure switch; one-record generation; spawn coverage;
  baseline-over-budget exits. Each test names the mutation it catches.
- No behavior change to runtime memory budgets.

## 10. Open questions for review

1. What is the right unit of containment for an opaque single build whose peak cannot be
   interrupted? Per-record process isolation is assumed; is there a better lever in the
   translation layer or driver?
2. How to estimate a record's peak before its first build (shader size, stage, instruction
   count)? First-run scheduling needs a heuristic; later runs have the database.
3. Can provider-retained memory be reclaimed without process exit, and does a persistent
   pipeline cache help or hurt?
4. Is `PagefileUsage` sufficient under all allocation paths, or is a high-water check
   between records needed as well?
5. What breaks in the size-aware scheduler (ordering, failure handling, determinism)?

## 11. Non-goals

- No deferral of preparation to gameplay.
- No thread/worker reduction as a fix (retained memory is invariant; transients are not).
- No second, independent budget knob.
- No relaxation of the no-swap-during-gameplay policy; swap is a crash cushion only.
- No changes to runtime residency or title memory budgets.

## 12. Code pointers (paths relative to the source tree)

- `hle/d3d12x/present/preparation.rs` — history/used-shader preparation on the title
  thread; the 5 s progress line and the phase split.
- `shaders.rs` — worker budget (`WORKER_BUDGET_MB = 3072`, `WORKER_BUDGET_RESERVE_MB = 512`);
  the precondition that enables it (spawned worker + slice + parent marker); the
  baseline-within-reserve "continuing unbounded" branch; shed/resume of the remaining
  slice in a fresh process; the `--graphics-records` worker, which has no budget.
- `ram_budget.rs` — `working_set()` via `K32GetProcessMemoryInfo` (Wine maps
  `WorkingSetSize` to `VmRSS`; `PagefileUsage` is anonymous resident + swapped).
- `shaders/warm_replay.rs` — the recipe index stores `{name, stamp}` only.
- `hle/d3d12x/real.rs` — `prepare_graphics` releases the PSO immediately after creation.
- `gpu/recomp/pso.rs` — the "enormous" program note (30 MB HLSL, ~10 min compile at -O1)
  and the direct-DXIL fallback path.

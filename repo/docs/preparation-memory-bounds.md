# Preparation memory bounds

How the preparation memory bound works, what it guarantees, and how to adopt it in another
fork or upstream. Problem background and the review that shaped it: see
`pipeline-creation-memory.md`. Known holes and their symptoms: `known-edge-cases.md`.

Status: budget and scheduling landed (T-161 `e447b47e`, T-172 `867dc614`); stage markers
land with T-174; the first-run scheduling gap is open (see §8).

## 1. What it does

Preparation builds the title's pipelines before launch. A worker process keeps the
driver's per-pipeline allocations until it exits, and one large record can spike the
compiler by many GB inside a single build. The bound therefore works at two levels:

- **Between records:** a worker has a memory budget; when it reaches it, it drops its
  caches and hands the rest of its slice to a fresh process (a *generation*). This is the
  only way to return driver-retained memory without ending the device.
- **Within one record:** a record whose measured peak is large is built alone, in a
  process that exits afterwards, under a global mutex. The transient still happens, but
  the peak becomes `max(single-record peak)`, not `workers × peak`.

Everything is still prepared. Nothing is deferred to gameplay.

## 2. Controls

| Variable | Default | Meaning |
|---|---|---|
| `XCL_PREPARE_WORKERS` | cores−4, capped at 4, further capped by free commit / 3072 MB | Worker processes; `1` runs preparation in-process, routed through the budgeted constructor |
| `XCL_PREPARE_WORKER_MB` | 3072 | Per-worker budget; `0` disables the budget; clamped 256…1,048,576 |
| `XCL_PRECOMPILE_SLICE` | — | `i/n`: the slice this worker owns (set by the parent) |
| `XCL_PRECOMPILE_PARENT` | — | Parent marker; a worker without it is not budgeted |
| `XCL_PRECOMPILE_SKIP` | 0 | Slice positions an earlier generation already built (resume point) |
| `XCL_PREPARE_ALL` | off | Prepare every record instead of the earlier-used list |

## 3. How it works

**Measure.** The budget reads `PROCESS_MEMORY_COUNTERS_EX.PagefileUsage` — the process's
commit. Resident size (`WorkingSetSize`) shrinks when pages go to host swap and
under-reports exactly under pressure; `PeakPagefileUsage` is not portable (Wine sets it to
the current value; Windows has a real peak), so peaks are sampled high-water marks
(`PeakWorkingSetSize` plus periodic samples) instead.

**Generation.** Each loop thread checks the budget before taking its next record. At
budget the worker writes its resume position, exits with code 75, and the parent starts a
fresh process at that position. A worker whose baseline is already inside the 512 MB
reserve ends the generation immediately instead of running unbounded.

**Large records.** Records above 4 MB of translated DXIL, or with a measured marginal peak
above 1024 MB, take a generation of one: a named global mutex admits one at a time, the
process builds exactly that record and exits. Preparation workers otherwise process one
record at a time, so translation is serialized and only one driver build is in flight.

**Peaks.** Every record's marginal peak is recorded to `<cache>/preparation-peaks.txt`,
split into translation and build phases, with the record's identity. Later runs use the
database to classify records before building them.

**Coverage.** One constructor (`worker_command(parent, slice)`) sets the parent marker and
slice for every preparation path: compute pipeline workers, the graphics/mesh record
worker, corpus workers, the offline supervised `pso-precompile` child, and the in-process
`XCL_PREPARE_WORKERS=1` path (which is routed to the budgeted constructor).

**Stage markers** (T-174, landing): `xcl: [STAGE] prepare/shader begin|end`,
`prepare/pipelines begin|end`, `title begin`, plus `[STAGE]` on generation exits. Until
they land, the phase signal is the `records processed` vs `checked for pipelines` wording.

## 4. What the numbers look like

| Observation | Value |
|---|---|
| One worker, 1/20 slice (1,326 records), cold | 2,530 MiB peak |
| One worker, 1/6 slice (≈4,417 records) | ≈13 GB |
| One pipeline record's build transient | 13.9 GB (commit 6.97 GB) |
| Workers before the generation ends | 10.6–14.3 GB working set, 5.6–7.5 GB commit |
| Whole-run scope peak during that run | 30.9 GiB of a 40 GiB cap, swap 0 |

The average (~1.9 MB/record) is not a scheduler input; the tail is what matters.

## 5. Adopting it

Port in this order; each step is useful on its own.

1. **Measure switch** — add a commit reading next to the working-set reading
   (`ram_budget.rs`), and use it for the budget and for any high-water checks.
2. **One worker constructor** — parent marker + slice in one place; route every
   preparation spawn through it (`shaders.rs`, and the graphics/corpus paths).
3. **Budget loop and generation** — check before each record; on hit write the resume
   position and exit with a dedicated code; the parent restarts at that position.
   Baseline-inside-reserve must end the generation, never disable the budget.
4. **Peaks and large records** — record the marginal peak per record (translation vs
   build); classify large records into a generation of one under a global mutex.
5. **Stage markers** — ordered begin/end lines from the phase owner.
6. **Tests** — one per behaviour, each naming the mutation it catches: measure switch,
   baseline-over-budget exit, one-record generation, spawn carries parent+slice, stage
   markers.

Operational containment is separate from the code change and recommended: run
preparation in a cgroup scope with `memory.max`, `memory.swap.max` and
`memory.oom.group=1`. The scope is the backstop if a bound is ever bypassed; without
`oom.group`, exceeding the limit kills one process (often the supervisor) and leaves the
workers running.

Portability notes: `PagefileUsage` is commit on Windows as well; the Wine caveats
(`WorkingSetSize` = host RSS, `PagefileUsage` = anonymous resident + swap,
`PeakPagefileUsage` = current) only decide which peak source to sample under Wine.

## 6. Verification recipe

- Build with the release profile; run a preparation probe under a scope with the limits:
  `xcl pso-precompile <game folder> --records <file of hashes>`.
- Expect exit 0, worker peaks ≤ budget + one record, and no swap growth. Inspect
  `<cache>/preparation-peaks.txt` for the largest entries; a record above the threshold
  must appear as a generation of one.
- Grep the log for the budget/generation lines and (once T-174 lands) the `[STAGE]`
  begin/end pairs.

A measured probe on the development corpus: 100 used hashes, 74 compute pipelines in 24 s,
peak 990 MB working set / 816 MB commit, no swap. That slice contained no large record, so
it did not exercise the generation-of-one path.

## 7. Why not fewer workers

Retained memory is per process and dies with it, so the sum over slices is roughly
constant; fewer workers only make each slice (and each process's peak) larger. Worker
count is a concurrency knob, not a memory bound.

## 8. Known gaps

- **First-run scheduling gap.** A record with no prior measurement and small DXIL runs in
  the parallel phase and pays its transient there. The follow-up makes unmeasured records
  build with global concurrency 1 until a peak is recorded. Until then, two unknown large
  records can spike concurrently; the cgroup scope contains the damage.
- **A single record's transient cannot be interrupted.** The bound can only isolate it.
- **Thresholds are tuned to this corpus** (4 MB DXIL, 1024 MB marginal); expect to retune
  for another title.
- **Peaks file format** is an implementation detail and may change; do not depend on it
  outside the emulator.
- **Cached driver blobs** can hang the translation layer at run start (known issue); the
  cache is off by default.

## 9. References

- `pipeline-creation-memory.md` — problem, measurements, review corrections.
- `known-edge-cases.md` — symptom-first risk register (P-01…P-05).
- Commits: T-161 `e447b47e`, T-172 `867dc614`, stage markers T-174.
- Code: `shaders.rs` (worker constructor, budget loop, generations, peaks),
  `ram_budget.rs` (measure), `hle/d3d12x/present/preparation.rs` (phases and markers),
  `shaders/pso_corpus.rs` (worker construction).

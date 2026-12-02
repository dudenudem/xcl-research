# 13 — Engineering standards: uniformity, stability, performance, leak-free

These are project-wide requirements. Every task in `12-work-breakdown.md` cites
the standards it must satisfy. A change that violates one is not done, even if
it passes its feature test.

IDs are stable; cite them in reviews and commit messages. All standards apply
project-wide; a task cites the ones most at risk for its change.

---

## 1. Uniformity (U)

**U1 — Module layout.** One module per instruction family under
`gpu/recomp/emit/` (`valu.rs`, `salu.rs`, `memory.rs`, `ds.rs`, `mimg.rs`,
`exp.rs`, `branch.rs`, …). No new instruction semantics in a catch-all file.

**U2 — One lowering per mnemonic.** Each mnemonic has exactly one lowering
function and one test. A second path (fast/direct, fallback) must share the
semantic helper, not copy it.

**U3 — Cache keys are complete.** Every input that changes output goes into the
cache key: translator version, DXC version, compiler flags (`-Gis`, `-O*`),
root layout, static samplers, memory-window count, split mode. A missing key is
a correctness bug.

**U4 — Naming.** `lower_<mnemonic>` for one instruction; `emit_<family>` for a
family; `Test<Feature>` / `gpu_<feature>` for tests; `xcl_` prefix for HLSL
helpers. No abbreviations that are not in the ISA docs.

**U5 — Logging and report schema.** New diagnostics go through the existing
`report.json` sections; add fields, never rename or repurpose them. Every
fallback is logged once per site and counted.

**U6 — No dead code, aliases, or shims.** Migrate every caller; delete the old
path in the same change. A temporary shim needs a task ID and an expiry.

**U7 — Generated tables.** Opcode/format/swizzle tables are generated from the
AMD machine-readable ISA, LLVM, or Mesa addrlib; never hand-edited. The
generator and its input version are recorded.

**U8 — Documentation.** A new subsystem gets a short `docs/` page: inputs,
invariants, failure modes, test command.

---

## 2. Errors and failure (E)

**E1 — `Result` with a reason.** Translation returns
`Result<Translation, String>` (or `&'static str`) with a specific reason. No
`unwrap`/`expect` on data derived from the title.

**E2 — Fail closed.** An unsupported instruction becomes a counted comment and
a reported refusal, never a plausible-looking wrong value. A skipped draw is
logged with its shader hash.

**E3 — No panic in translation.** A panic is a process kill and a lost run.
Catch at the module boundary, convert to a refusal with the instruction and
program identity.

**E4 — Timeouts are errors.** A wait that expires is a failure, never “assume
completed”. Report the address, expected value, mask and writer if known.

**E5 — Fault containment.** A bad shader, descriptor or page affects one draw/
dispatch; the device and the run continue where the API allows it. Device
removal is reported with DRED/breadcrumbs, not retried blindly.

**E6 — No silent catch.** `catch_unwind`/`except` is allowed only at a
documented boundary, with a counter and a log line.

---

## 3. Resources and leaks (R)

**R1 — One owner per GPU object.** Every D3D12/Vulkan object, heap, pipeline,
texture and shader blob has exactly one owning wrapper. Shared references are
explicit and counted.

**R2 — RAII and refcounts.** Release in the owner's destructor; never rely on
process exit. Audit `AddRef`/`Release` pairs; no cycles between wrappers.

**R3 — Bounded registries.** Texture, pipeline, descriptor and page registries
have a cap and an eviction policy. An unbounded map keyed by title data is a
leak.

**R4 — Per-frame rings are bounded.** Upload/readback/descriptor rings have a
fixed slot count and are reused only after the fence passes.

**R5 — Caches evict.** DXIL, driver blobs, translated shaders and texture
uploads have a size cap and an LRU or generation policy.

**R6 — Release order.** Wait for the GPU past an object before releasing it;
retire in generations, not immediately after the last CPU use.

**R7 — Leak test.** T-010 runs a 30-minute session and asserts object counts and
commit/VRAM return to a bounded band. A monotonic count fails the gate.

---

## 4. Stability (S)

**S1 — Never block a title thread on compilation or I/O.** Use a stand-in PSO/
resource and a background job; the title's watchdog is part of the contract.

**S2 — Bounded loops.** Every translated loop has a guard; every wait has a
timeout; every queue has a depth cap.

**S3 — Bounded memory.** Code, HLSL, DXIL, page tables and caches have budgets.
A budget breach is a logged failure, not an OOM kill.

**S4 — Device removal.** Drain, report (DRED, last lists, bound pipelines),
stop the run cleanly. No retry loop, no silent restart.

**S5 — Fault injection.** T-011 injects OOM, timeout, stale page, null view and
device removal; the layer must fail closed and report.

**S6 — Soak.** T-006 runs 30–60 minutes; zero removals, zero watchdog kills,
bounded memory.

---

## 5. Performance (P)

**P1 — Measure before and after.** Every performance task records the metric
and the command. “Looks faster” is not a result.

**P2 — Budgets.** Frame time, code MB per submission, compile p99, cross-domain
bytes/frame, VRAM/commit peak. A task that moves a budget records the delta.

**P3 — No hot-path allocation or lock.** Per-draw/per-dispatch paths use
preallocated rings and lock-free reads. A mutex in the submit path needs a
measured justification.

**P4 — Batch and cache.** Batch barriers, indirect arguments, descriptor
writes and uploads; cache translations, pipelines and blobs.

**P5 — Known anti-patterns are forbidden.** No per-Map GPU drain, no
`VirtualQuery` per lookup, no whole-texture upload per view, no sorting the
whole registry per registration, no full-pool mirror without write marks.

**P6 — Code-size and compile budget.** Split large programs; prefer the smaller
direct form where correct; keep the largest DXIL and the p99 compile under the
caps in `11`.

---

## 6. Testing (T)

**T1 — Tests land with the change.** A correctness fix without a test that
**fails before it and passes after it** is not done. The test names the failure
(task, review finding or incident) and the mutation it catches. A fix of a known
failure without a regression test is not mergeable; if the failure cannot be
reproduced in a test (host-only, timing, driver, unavailable hardware), the task
note says why and names the manual check that replaces it, and the gap is
recorded as a task rather than left silent.

**T2 — Deterministic fixtures.** Synthetic inputs, fixed seeds, no wall-clock
or GPU-timing dependence in correctness tests.

**T3 — No game data.** Tests use synthetic fixtures or the user's own files via
environment variables; nothing from the title or SDK is committed.

**T4 — GPU tests.** Instruction and program tests run on a real GPU (AMD and
NVIDIA where the behaviour differs); a skipped GPU test is reported, not
counted as a pass.

**T5 — Corpus gate.** `scripts/corpus-gate` runs the retail pack and fails on
coverage regression; the baseline snapshot is checked in.

**T6 — Program differential.** Captured inputs → translated vs reference
interpreter; compare every output lane and memory word.

**T7 — Frame replay.** A captured frame replays standalone; per-pass pixel
comparison.

**T8 — Soak and leak.** The 30–60 minute run is part of the gate for stability
changes.

---

## 7. Review checklist

- [ ] Task ID and work item in the title/description.
- [ ] Fix of a known failure: a regression test that fails before and passes after, or the task note records why one is impossible and what manual check replaces it.
- [ ] Files match the task's `files` list; no drive-by edits.
- [ ] One lowering per mnemonic; no duplicated semantics.
- [ ] Cache key updated for every new flag/input.
- [ ] Unsupported path fails closed and is counted.
- [ ] No new unbounded registry/cache/queue.
- [ ] Owner/release path for every new GPU object.
- [ ] Tests added; corpus subset run; metric recorded.
- [ ] No game data, keys, or SDK headers.
- [ ] Docs/report schema updated if the surface changed.

---

## 8. Definition of done for a task

1. Acceptance in `12` is demonstrated.
2. The cited standards are satisfied.
3. Tests are merged and pass; the corpus gate is green.
4. The metric is recorded before/after (performance tasks).
5. No new leak or unbounded growth in the soak.
6. Status in `backlog.json` is `done` with the PR/commit reference.

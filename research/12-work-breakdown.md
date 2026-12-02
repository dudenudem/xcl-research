# 12 — Work breakdown: initiatives, tasks, and parallel execution

Generated from `11-implementation-plan.md` and governed by
`13-engineering-standards.md` on 2026-11-28. This is the development backlog:
initiatives (epics), tasks (tickets), lanes, dependency levels, and the rules
for running tasks in parallel with agents.

Machine-readable form: `backlog.json` (same IDs, specs and fields, plus
per-task `notes`; see §8.1).

**Target:** XCL (`xcl-dev/xcl`). The test worktree is
`$SRC` (branch `xcl-main-amd-linux`); T-001 rebases it
onto `origin/main`. File paths are XCL paths.

---

## 1. Principles

1. **One task per agent.** The task's spec and acceptance are the contract.
2. **One lane owns a file set.** Tasks in the same lane run one at a time;
   different lanes run in parallel.
3. **Shared files are serialized.** `recomp/emit.rs` is one lane until T-002
   splits it; after that each family module has one owner.
4. **Dependencies are hard.** Start only when every `depends` is merged and
   its gate is green.
5. **Every task names a work item and a gate.** No orphan work.
6. **Harness first.** The tooling and gate tasks are the first level; feature
   work starts after them.
7. **Tests land with the change.** A correctness task without a differential
   is not done.
8. **The corpus gate is the floor.** A task that lowers coverage is reverted.
9. **Standards are mandatory.** Each task cites the `13` IDs it must satisfy.
10. **Workers commit under an identifiable identity.** Set the repo-local
    `user.name`/`user.email` to the owner's username plus the initiative's
    worker role, `DudeNudem (XCL I<n> worker) <xcl-i<n>@localhost>` — e.g.
    `DudeNudem (XCL I0 worker) <xcl-i0@localhost>`
    (`git config user.name "DudeNudem (XCL I0 worker)"; git config user.email xcl-i0@localhost`,
    in `$SRC`). Never commit as a personal identity or
    reuse an upstream author's; the author line is how a handover tells worker
    commits from upstream ones.

---

## 2. Initiatives

| ID | Initiative | Scope |
|---|---|---|
| I0 | Foundation & Harness | Rebase, harnesses, CI, metrics, leak/fault tooling. Front-loaded; no feature work before this is green. |
| I1 | Pixel Semantics | Helper lanes, FMA/modifiers, cube arrays, cross-lane, interpolation. |
| I2 | Memory & Residency | 4 GiB addressing, page state, dirty tracking, VRAM tiers, async readback, leak audit. |
| I3 | Mesh & Divergence | Barrier proof, wave rendezvous, mesh EXP, lane-mask analysis, direct mesh. |
| I4 | Compute & Direct Path | Per-lane instruction coverage, indirect control, huge-program budget. |
| I5 | RT Correctness | Metadata parity, 40-bit discipline, TLAS/BLAS, traversal, RT harness. |
| I6 | Performance & Stability | Batching, shader-heap budget, compile scheduling, present/pacing, release policy. |
| I7 | Streaming & Formats | BCPack, tiling/detile, DirectStorage scatter, format coverage. |

---

## 3. Lanes

| Lane | Owns | Tasks | Rule |
|---|---|---|---|
| `integration` | git, Cargo.toml/lock, merge queue | T-001,T-009,T-094 | One owner; merges, rebases, updates backlog status; no feature work. |
| `shader-core` | recomp/emit/* and its split modules | T-002,T-020..T-024,T-030,T-032,T-041,T-042,T-053,T-063 | Serial within the lane; one emit editor at a time. |
| `direct` | recomp/lower_dxil.rs, recomp/dxil/*, recomp/lane_masks.rs | T-043,T-050..T-052 | Parallel if it does not touch emit.rs. |
| `memory` | gpu/uma.rs, hle/d3d12x/residency.rs, sparse.rs, vram.rs | T-031,T-033,T-036 | Owns page-state contracts; others consume them. |
| `rt` | gpu/bvh.rs, hle/d3d12x/rt_parity.rs | T-060..T-062 | Depends on memory contracts and shader-core prelude. |
| `host` | `crates/xcl/src/hle/d3d12x/{real.rs,present/,pso_library.rs,gfx_records.rs}`, `crates/xcl/src/gpu/recomp/{dxc.rs,pso.rs}`, `crates/xcl/src/shaders.rs` | T-034,T-054,T-070,T-072,T-073,T-076,T-077,T-090,T-091 | Owns submission, pipeline, preparation and present code. |
| `formats` | gpu/texture.rs, gpu/tiling.rs, hle/bcpack/* | T-080..T-083 | Independent of shader translation. |
| `verification` | tests/*, scripts/*, report schema | T-003..T-008,T-010..T-012,T-025,T-035,T-044,T-064,T-075,T-092,T-093 | Owns gates; GPU tests are serialized at runtime. |

---

## 4. Dependency levels

Levels are computed from each task's `depends` array in `backlog.json`
(`python3 tools/levels.py`). **A level is not a batch.** Two tasks at the same
level run concurrently only if they are in different lanes (§3), and a task
starts the moment its own `depends` are merged and green — not when the level
completes. Never launch a level wholesale.

| Level | Tasks |
|---|---|
| L0 | T-001 |
| L1 | T-002, T-003, T-004, T-006, T-031, T-061, T-070, T-073, T-076, T-080, T-081 |
| L2 | T-005, T-007, T-008, T-009, T-010, T-011, T-020, T-021, T-022, T-023, T-030, T-032, T-034, T-040, T-050, T-053, T-060, T-063, T-082, T-083, T-093 |
| L3 | T-012, T-024, T-025, T-036, T-041, T-042, T-043, T-051, T-052, T-054, T-062, T-075, T-090, T-092, T-094 |
| L4 | T-026, T-033, T-035, T-044, T-064, T-077, T-091 |
| L5 | T-072 |

Deferred tasks (§11) are excluded. `backlog.json` is authoritative: if this
table and the JSON disagree, the JSON is right and the table is stale.

### 4.1 Reference material by task

External artifacts to read before writing code. All from
`trustno1-coder/VIctory-NVIDIA` (GPL-3.0-or-later) unless marked; `07` §7 says
what each establishes. **Read for findings, formats and test shapes, not for
code** — its crate layout is a different architecture.

| Task | Read | For |
|---|---|---|
| T-001 | `docs/linux-proton.md` | `cargo-xwin` MSVC build; vkd3d-proton 3.1.0 crash |
| T-003 | `apps/victory/src/census.rs` | import classification, ranked missing list; their 25,760 shader count against our 26,698 |
| T-006 | `docs/linux-proton.md` | `PROTON_LOG='-seh,-unwind'`; 290 MB log without it |
| T-008, T-075 | `docs/findings.md` method | medians not means; keep a window only where `draws/frame` agrees within 5 % |
| T-011 | `crates/victory-gpu/src/faultbook.rs` | a fault book: every fix records its symptom and the run that proved it |
| T-020, T-024 | `docs/findings.md` "Faults found" | AMD helper lanes take no part in quad wave reads → square holes, dashed shadow edges |
| T-021, T-022 | same | DXIL `Log` is base 2; normalized buffer codes one step off → blurred cubes, wrong materials |
| T-031 | `docs/fork-ray-tracing.md` "Known gaps" | their failure mode: a missing page loses the access silently |
| T-032, T-036 | `crates/victory-gpu/src/heap_marks.rs`, `docs/findings.md` | read-back of compute-written maps (boats sank); guard-reset cost |
| T-033 | `docs/windows-memory.md` | VRAM budget headroom for frame generation |
| T-042, T-044 | `docs/findings.md` | indirect dispatch cut at 65,535 groups → blocky patches |
| T-050..T-052 | `docs/findings.md` "Measured and not worth it" | instruction-level lowering bought **under 1 ms** on this card |
| T-060, T-062 | `docs/fork-ray-tracing.md` "The structures" | 64-byte header, 128-byte instance, node kinds, builder count |
| T-063 | `crates/victory-shader/src/bvh.rs` | a Rust node-test reference and **311 bit-exact GPU cases** — the RT oracle we lacked |
| T-072 | `docs/findings.md`, `docs/linux-proton.md` | `victory warm`; 88,605 pipelines; cache-write contention under `--preload` |
| T-073 | `docs/findings.md` | 30 fps is the title's own interval, found and lifted |
| T-076, T-077 | `xcl-dev/xcl` issues #1269, #1598, #2088, #2443, #2512; this tree at `0fc6a2d2` | cache identity (adapter key, stub blobs, NodeMask/sampler mismatch); measured cold driver times; ordered start-up manifest |

---

## 5. Tasks

### I0 — Foundation & Harness

Rebase, harnesses, CI, metrics, leak/fault tooling. Front-loaded; no feature work before this is green.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-001 | Rebase the Linux stack onto origin/main and port the Prime picks | H1 | `integration` | — | N | V1,V6 |
| T-002 | Split recomp/emit.rs by instruction family (no output change) | U1,U2 | `shader-core` | T-001 | N | V1,V3 |
| T-003 | Corpus gate CLI and checked-in baseline | V1 | `verification` | T-001 | Y | V1 |
| T-004 | Instruction differential harness | V2 | `verification` | T-001 | Y | V2 |
| T-005 | Program differential harness (translated vs interpreter) | V3 | `verification` | T-004 | Y | V3 |
| T-006 | Soak harness: 30-60 min stability run | V6 | `verification` | T-001 | Y | V6 |
| T-007 | Frame capture/replay and per-pass pixel diff | V5 | `verification` | T-006 | Y | V5 |
| T-008 | Metrics dashboard: frame time, code MB, compile p99, cross-domain bytes | V7 | `verification` | T-003 | Y | V7 |
| T-009 | CI wiring: per-PR corpus subset, nightly full corpus, weekly soak | V1,V6 | `integration` | T-003 | N | V1,V6 |
| T-010 | Leak and refcount detector | R1,R2,R3,R7 | `verification` | T-006 | Y | V6 |
| T-011 | Fault-injection harness | S5 | `verification` | T-006 | Y | V6 |
| T-012 | RT differential harness skeleton | V4 | `verification` | T-004, T-005 | Y | V4 |
| T-093 | Synthetic memory-budget probe (Q19) | H6 | `verification` | T-003 | Y | V8 |
| T-094 | Rebase onto origin/main and port the Linux stack (investigate, then integrate) | H1 | `integration` | T-005 | N | V1,V6 |

#### T-001 — Rebase the Linux stack onto origin/main and port the Prime picks

**Spec.** Bring `xcl-main-amd-linux` up to `origin/main`. **This is not a blind rebase.** Measured 2026-11-28 by running the merge, not by estimating it: 425 behind, 346 ahead, 9 commits patch-equivalent (`git cherry`), 304 unique; a linear rebase conflicts on commit 1 of 304; `git merge origin/main` conflicts on **47 files / 588 hunks**.

| Hunks in file | Files |
|---|---|
| 1–2 | 16 |
| 3–10 | 18 |
| 11–50 | 11 |
| >50 | 2 |

1. **Reconcile.** For each of the 304 unique commits, `git log origin/main -- <files>` and mark it *already fixed / partially fixed / open*. C1, C5, C6, C7, P3 and T-003 are expected to be *already fixed* upstream and drop out here.
2. **Integrate.** Merge `origin/main` and resolve the 47 files by subsystem. Merging is right: one conflict pass instead of 304, and the Linux stack is preserved.
   - `hle/d3d12x/` — 12 of the 15 heaviest files, and **bilateral**, so neither side can be taken wholesale: `pso_async.rs` upstream +10,719 / local +2,054 lines, `sparse.rs` +5,871 / +2,405, `bind.rs` +2,244 / +6,664, `real.rs` +3,904 / +5,076.
   - `gpu/recomp/` — light: `emit.rs` is **5 hunks**, `pso.rs` 28, `mod.rs` 6, `runner.rs` 4, `dxc.rs` 4. The 7,823-vs-7,090 line gap on `emit.rs` is mostly non-overlapping edits.
   - `gpu/dxil/` — `kernel.rs` 11, `module/opt.rs` 5, `module.rs` 4.
   - `linux/`, `Cargo.toml`, `Cargo.lock` — trivial.
3. **Verify.** Build the Windows target and run the corpus gate on the merged tree.

**A `--ours` resolution is not a merge.** Taking the local side of every conflict builds with exactly **12 errors**, all of one shape: upstream's *non-conflicted* code calls symbols that live in files the local side won — `flush_indirect_split_records`, `known_writable`, `real_lds_access`, `ComputeCoalescingStats`, `RankedPreloadStats`, `AllocatorSubmitStats`, `compute_coalescing_stats`, `ranked_preload_stats`, `allocator_submit_stats`, `Module::referenced_bindings`, `Partner::Unsupported`. Those 12 are only the *compiler-visible* floor. The rest of upstream's hunks in those 47 files are behaviour fixes the compiler will never report, so **a green build is not evidence of a correct merge — the corpus gate is.**

Record the new base commit and the per-commit reconciliation table in the PR and in `backlog.json`.

**Edge cases.** Commits that are patch-equivalent but not identical (`git cherry` misses them); upstream's new direct-DXIL backend (`gpu/recomp/dxil/*`) that this branch lacks; the Linux port commits, which must survive; the 12 symbol gaps above, which must be filled by taking upstream's definition, not by stubbing. `xcl-main-amd-linux` already contains `amd-dev` and is 44 commits ahead of it, so it is the authoritative Linux line — do not rebase `amd-dev` instead.

**Tests.** `cargo build --release --locked -p xcl --target x86_64-pc-windows-gnu` (green on the pre-rebase tree in 40 s, 2026-11-28); corpus gate; 10-minute soak.

**Standards.** U6, E1, R2

**Files.** `git`, `Cargo.toml`, `Cargo.lock`, `linux/`

**Acceptance.** V1,V6 — see the table above.

#### T-002 — Split recomp/emit.rs by instruction family (no output change)

**Spec.** Move the per-family lowering into `emit/{valu,salu,memory,ds,mimg,exp,branch}.rs`; keep `Mods`, operand helpers and the public `translate` in shared modules. This is a pure move: no semantic change, no new instruction.

**Edge cases.** Any accidental semantic change; duplicated helpers; module-private state that must become `pub(crate)`.

**Tests.** Corpus gate diff must be byte-identical; `cargo test -p xcl --lib`.

**Standards.** U1, U2, U6, T5

**Files.** `crates/xcl/src/gpu/recomp/emit.rs`, `crates/xcl/src/gpu/recomp/emit/`

**Acceptance.** V1,V3 — see the table above.

#### T-003 — Corpus gate: adopt and extend the existing gate

**Spec.** `scripts/coverage_gate.py` already exists upstream and does this job: it sweeps `xcl shaders <pack> --direct --sample 0 --json`, compares per-stage outcome counts against `tests/data/coverage-baseline.json`, fails on any stage that translated fewer programs or gained validator failures/panics/timeouts, and supports `--update` and `--run-json`. **Do not write a second gate.** The task is to (a) verify it runs under Wine against the retail pack, (b) extend it to also record baseline-path (`--recomp`) counts, and (c) check in a fresh baseline from the merged tree.

**Edge cases.** Pack path via env; no game data in the repo; Windows/Wine invocation; baseline drift caused by T-001.

**Tests.** Run on the retail pack; deliberately break one lowering and confirm the gate fails; `--run-json` on a saved sweep.

**Standards.** T5, U5

**Files.** `scripts/coverage_gate.py`, `tests/data/coverage-baseline.json`, `crates/xcl/src/shaders.rs`

**Acceptance.** V1 — see the table above.

#### T-004 — Instruction differential harness

**Spec.** Assemble an instruction sequence with `rdna2::encode`, run it on the GPU through the existing runner, and compare registers/memory against a reference. One test per mnemonic family; new instructions land with their test.

**Edge cases.** Wave32/64, partial EXEC, helper lanes; AMD and NVIDIA differences.

**Tests.** GPU tests; a skipped test is reported, not counted as a pass.

**Standards.** T4, T1, T2

**Files.** `crates/xcl/src/gpu/recomp/tests/`, `crates/xcl/tests/`

**Acceptance.** V2 — see the table above.

#### T-005 — Program differential harness (translated vs interpreter)

**Spec.** Capture a program's inputs (SGPR/VGPR/LDS/memory), run translated vs the reference interpreter, and compare every output lane and memory word. Provide a CLI to add a captured case.

**Edge cases.** Divergent branches, loops at the guard, helper lanes, wave64 on 32-lane hosts.

**Tests.** Sample per stage; one known-bad case must fail.

**Standards.** T6, T2

**Files.** `crates/xcl/tests/`, `crates/xcl/src/gpu/recomp/runner.rs`

**Acceptance.** V3 — see the table above.

#### T-006 — Soak harness: 30-60 min stability run

**Spec.** Run the title for 30–60 minutes and record presents, device removals, watchdog kills, peak commit/VRAM, object counts, and the last lists/pipelines on failure.

**Edge cases.** Clean stop via `XCL_RUN_SECONDS`; Wine wineserver cleanup; leftover processes.

**Tests.** 10-minute smoke; 30-minute gate run.

**Standards.** S6, R7, T8

**Files.** `scripts/`, `crates/xcl/src/report.rs`

**Acceptance.** V6 — see the table above.

#### T-007 — Frame capture/replay and per-pass pixel diff

**Spec.** Capture command lists and resources for one frame, replay standalone, and compare per-pass pixels. Store a manifest with hashes so a regression is attributable to a pass.

**Edge cases.** Resource aliasing, transient targets, readbacks, swap-chain format.

**Tests.** Replay a captured menu frame; pixel diff threshold.

**Standards.** T7, U5

**Files.** `scripts/`, `crates/xcl/src/gpu/recomp/runner.rs`

**Acceptance.** V5 — see the table above.

#### T-008 — Metrics dashboard: frame time, code MB, compile p99, cross-domain bytes

**Spec.** Parse `report.json` and logs into frame p50/p99, code MB per submission, compile p99, cross-domain bytes/frame, and VRAM/commit peak. Diff two runs and fail on budget breach.

**Edge cases.** Missing fields are explicit, not zero; driver caches are recorded as uncontrolled.

**Tests.** Two synthetic reports diff correctly.

**Standards.** P1, P2, U5

**Files.** `scripts/`, `crates/xcl/src/report.rs`

**Acceptance.** V7 — see the table above.

#### T-009 — CI wiring: per-PR corpus subset, nightly full corpus, weekly soak

**Spec.** Wire the gates into CI: corpus subset on every PR, full corpus nightly, soak weekly. Block merges on failure; cache DXIL/blob caches; keep runs offline.

**Edge cases.** No network; no game data; Windows target under Wine.

**Tests.** A PR that lowers coverage is blocked.

**Standards.** T5, P1

**Files.** `scripts/`, `crates/xcl/src/shaders.rs`

**Acceptance.** V1,V6 — see the table above.

#### T-010 — Leak and refcount detector

**Spec.** Count D3D12 objects, heaps, pipelines, textures, shader blobs and registry entries per interval; fail if a count is monotonic or above its cap. Add a debug env var and a report section.

**Edge cases.** Stand-in PSOs, retired-but-in-flight objects, per-frame rings.

**Tests.** 30-minute run; a deliberately leaked object fails the gate.

**Standards.** R1, R2, R3, R7

**Files.** `crates/xcl/src/hle/d3d12x/`, `crates/xcl/src/gpu/recomp/pso.rs`, `scripts/`

**Acceptance.** V6 — see the table above.

#### T-011 — Fault-injection harness

**Spec.** Inject OOM, device removal, timeout, stale page and null view; assert the layer fails closed, reports the reason, and stops cleanly without touching the title's files.

**Edge cases.** Injection must not corrupt saves or the game folder; no retry loop.

**Tests.** Each injection produces the expected report and exit.

**Standards.** E4, E5, S5

**Files.** `scripts/`, `crates/xcl/src/hle/d3d12x/`

**Acceptance.** V6 — see the table above.

#### T-012 — RT differential harness skeleton

**Spec.** Build a BVH, trace random rays on the CPU, run translated `image_bvh*`, and compare t/primitive/barycentrics. Add hooks for metadata assertions (instance/material parity).

**Edge cases.** Instance transforms, box16, misses, NaN/Inf.

**Tests.** Random rays vs brute force.

**Standards.** T4, T6

**Files.** `crates/xcl/tests/`, `crates/xcl/src/gpu/bvh.rs`

**Acceptance.** V4 — see the table above.

#### T-093 — Synthetic memory-budget probe (Q19)

**Spec.** Minimal loader that logs every memory/device query and lets the harness set reported capacity, device type and profile; record every guest budget write. No rendering. This is the instrument for Q19 and A1, not a shim. Known query sites to drive first: `XMemGetWorkingSetStatistics` at `0x142216008`/`0x142216042` (selector `0x2000000a`, 0x60-byte buffer) and `0x14247454e` (`0x20000001`, upscaler), `XMemTransferMemory` at `0x14221608e`, and the 23 `XMemVirtualAlloc` sites in `analysis/raw_xmem_sites.txt`. It ships a 0x50/0x60/0x78-byte canary fixture: the current code once wrote 0x78 bytes over a smaller caller (EOSSDK cookie, `0xC0000409`).

**Edge cases.** Query paths that fail; unknown selectors; multiple query sites; profile changes mid-run; a 0x50-byte stats buffer; selector with no known layout.

**Tests.** Report changes produce a monotonic, recorded ceiling; type changes select different profiles; table keyed by (report, type, profile).

**Standards.** E1, U5, T8

**Files.** `scripts/`, `crates/xcl/src/hle/`, `crates/xcl/src/report.rs`

**Acceptance.** V8 — see the table above.

#### T-094 — Rebase onto origin/main and port the Linux stack (investigate, then integrate)

**Spec.** Move the base from `rf/linux/stack-amd-dev` (`caf9bdd1`, frozen since 2026-11-27) to `origin/main` (`7db2f391` at measurement, +514 commits since `10d27297`) by replaying the stack commit by commit — not by merging main (forbidden by the wrapper) and not by waiting for the amd-dev stack. **This is an investigation first**: the decision is evidence-driven.

Measured 2026-11-28:

- of the 36 non-merge stack commits (`origin/amd-dev..rf/linux/stack-amd-dev`), **every one merges onto origin/main with 0 textual conflicts** (`git merge-tree` per commit);
- 14 of the 42 are stack-local Linux README/docs;
- `b3e67617` (#3090) is already in main, `f00e1c4f` (#3092) is not → `.xcl-picks` shrinks to one;
- the cost is **semantic**: the stack sits on files upstream rewrote — `12826b25` vtable/fences on 10 files (+33,067/−3,847), `11321091` assert-checked vtables (+6,618/−663), `a25450d5` allocator retire (+7,405/−795), `c0848173` node-mask compute (+6,817/−668), `fc71b08a` allocator reset guard (+2,535/−222), `86c8aeac` 3-D texture sizing (+3,194/−126), `9c2edf76` `s_getpc_b64` loads (+4,983/−599), `6708106c` CFG v_interp/movrel/MS barrier (+3,227/−411).

**Steps.** (1) `git switch -c task/rebase-main rf/linux/stack-amd-dev; git rebase --onto origin/main origin/amd-dev`, dropping the doc commits or keeping them as notes. (2) Review the eight hot commits by hand against upstream's rewrite — guard/lock placement, vtable slot numbers, retire ordering — not by whether it compiles. (3) Replay our own 13 commits (`caf9bdd1..xcl-main-amd-linux`): the scripts, `interp` and `progcase` are additive; the emit split must be **re-run** with the name-based splitter against upstream's `emit.rs` (+1,489), not replayed as a patch. (4) Teach the wrapper's `update-xcl.sh` the new base (`XCL_BASE=origin/main`) and shrink `.xcl-picks`. (5) Verify. (6) Once acceptance passes, push the rebased branch to the fork `https://github.com/dudenudem/xcl`: `git remote add dudenudem https://github.com/dudenudem/xcl; git push -u dudenudem task/rebase-main`. That fork branch is the PR head for `xcl-dev/xcl`; no force-push, and the worker does not open the PR.

**Edge cases.** Textual cleanliness is not semantic compatibility: a guard added to a function that now runs under a different lock, or a vtable patched in a file that gained 33k lines, compiles and is wrong. The doc commits must not overwrite main's README. Keep the backup refs until acceptance.

**Tests.** Build; corpus gate (direct 22,445/22,445, recomp 26,698/26,698); `run-xcl.sh` 300 s reaches `present: first game frame shown` and ends on `XCL_RUN_SECONDS` with no device removal; the five known-red GPU tests (fma contraction, depth twin sync, promoted UAV clear, queue page mapping, fuzz) do not grow.

**Stop conditions.** A green build is not acceptance (T-001 §4.0). If the 300 s run fails and the cause is in the vtable/allocator commits, abandon the rebase, keep the amd-dev base and cherry-pick only `1ae1a17e` (queue `CopyPageMappingsBatchX` maps pages into GPU views, absent here, 0 conflicts). Time-box: one working day before the stop decision.

**Standards.** U6, E1, R2, T5

**Files.** `git`, `linux/`, `Cargo.toml`, `Cargo.lock`

**Acceptance.** V1,V6 — see the table above. Plus: `task/rebase-main` is pushed to `dudenudem/xcl`, and the pushed SHA and fork URL are recorded in `backlog.json` under T-094.

**Edge case (push).** The fork push is the only outbound git operation this task permits. Keep the branch named `task/rebase-main` so the XCL PRs track it; do not force-push and do not push any other branch.

---

### I1 — Pixel Semantics

Helper lanes, FMA/modifiers, cube arrays, cross-lane, interpolation.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-020 | Helper lanes and WQM | C1 | `shader-core` | T-002 | N | V2,V3 |
| T-021 | FMA, CLAMP, OMOD and DX9 multiply | C2 | `shader-core` | T-002 | N | V2,V3 |
| T-022 | Cube arrays and array slices | C4 | `shader-core` | T-002 | N | V2,V3 |
| T-023 | Cross-lane semantics: readlane/readfirst/DPP/swizzle/permlane | C5 | `shader-core` | T-002 | N | V2,V3 |
| T-024 | PS interpolation and derivatives | C1,C5 | `shader-core` | T-020 | N | V2,V3 |
| T-025 | Publish the ranked PS failure list | V3 | `verification` | T-005 | Y | V3 |
| T-026 | Fix the ranked failures from T-025 | V3 | `shader-core` | T-025 | N | V3 |
| T-092 | Upscaler input fidelity gate (depth/normal/motion/jitter) | V9 | `verification` | T-020, T-030 | Y | V9 |

#### T-020 — Helper lanes and WQM

**Spec.** SM 6.6 `WaveActiveBallot` excludes helper lanes; console `s_wqm` activates them. Use the quad-read `ballot_px`/`rla` reconstruction, keep EXEC per lane, and `mask_live` for loops. Do not use `[WaveOpsIncludeHelperLanes]` (device hang).

**Edge cases.** First lane is a helper; loop back-edge loses helper registers on RDNA2; wave32/64 halves; derivatives at primitive edges.

**Tests.** `PS_Octa_60c60b2c`, `PS_PedTextured_*`, synthetic triangle edge; AMD + NVIDIA; pixel diff.

**Standards.** U2, E2, T4, T6

**Files.** `crates/xcl/src/gpu/recomp/emit/pixel.rs`, `crates/xcl/src/gpu/recomp/emit.rs`

**Acceptance.** V2,V3 — see the table above.

**Reference.** `docs/findings.md` records this exact failure on the 7900 XTX:
"Square holes and dashed edges in shadows: pixel shaders that read their quad's
neighbours with wave reads; on AMD helper lanes take no part in them." That is
the target-GPU signature for this task, and it surfaced in a **shadow** pass —
make sure the test set holds a shadow-mask PS, not only the two named PS
programs.

#### T-021 — FMA, CLAMP, OMOD and DX9 multiply

**Spec.** Keep explicit `mad`/`mad_nf`/`mul_legacy` semantics; verify every CLAMP/OMOD form; pass `-Gis` where DXC can still reassociate; put compiler flags in the cache key. Fix `saturate(double)` and integer saturation gaps.

**Edge cases.** `v_mul_legacy_f32(0, x) = 0`; double clamp narrows; OMOD on f16/int; cache invalidation.

**Tests.** Instruction test per modified form; corpus sample differential.

**Standards.** U3, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/valu.rs`, `crates/xcl/src/gpu/recomp/dxc.rs`

**Acceptance.** V2,V3 — see the table above.

**Reference, and an expectation to reset.** The same 7900 XTX run measured wave
sizes, fused multiply-adds, fast reciprocals, raw picked buffers and omitted
barriers at "nothing to 0.1 ms each", and exact RDNA float rules at 0.8 ms.
**This is correctness work, not a performance win** — no frame-time claim in
its ticket. They also found DXIL `Log` is base 2 and normalized buffer codes
were one step off; check both while in `valu.rs`.

#### T-022 — Cube arrays and array slices

**Spec.** Keep `TextureCubeArray`, `cube_slice(face)` and `get_resinfo` depth `* 6`; support `NumCubes > 1`, mips, `SampleLevel` and `Gather`.

**Edge cases.** Slice > 0, mip > 0, cube array with one cube, sRGB/typeless formats.

**Tests.** GPU test samples slice > 0 and mip > 0; CPU reference matches.

**Standards.** U2, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/mimg.rs`, `crates/xcl/src/gpu/desc.rs`

**Acceptance.** V2,V3 — see the table above.

#### T-023 — Cross-lane semantics: readlane/readfirst/DPP/swizzle/permlane

**Spec.** Cover `v_readlane`, `v_readfirstlane`, DPP16/8, `ds_swizzle`, `ds_bpermute`, `v_permlane` for wave32/64 and partial EXEC. Document the helper-lane first-lane rule and the half-wave mapping.

**Edge cases.** Lane >= 32 on a 32-lane host; lane from an SGPR; partial EXEC; wave64 graphics.

**Tests.** Synthetic wave tests on AMD and NVIDIA; real PS with derivatives and DPP.

**Standards.** U2, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/valu.rs`, `crates/xcl/src/gpu/recomp/lower.rs`

**Acceptance.** V2,V3 — see the table above.

**Reference.** `docs/findings.md` also reports cube reflections too blurred and
wrong materials from normalized buffer codes one step off, and "every ray
missed" from a dispatch flag counting threads instead of groups — cross-lane
and dispatch-plumbing faults of the kind this task owns. Their
`VICTORY_HOST_WAVE=32` run found 22 of 25,760 programs with a wave64 form and
no wave32 lowering; our host is wave64-native, so expect that class to be rare
here and do not size this task from their number.

#### T-024 — PS interpolation and derivatives

**Spec.** Cover centroid/sample interpolation, linear/noperspective, implicit LOD and derivatives with helper lanes. Use `SPI_PS_INPUT_ENA` to map I/J to VGPRs.

**Edge cases.** Primitive edges, helper lanes, `discard`, early depth.

**Tests.** Interpolation/LOD differential at triangle edges.

**Standards.** U2, T4, T6

**Files.** `crates/xcl/src/gpu/recomp/emit/pixel.rs`, `crates/xcl/tests/`

**Acceptance.** V2,V3 — see the table above.

#### T-025 — Publish the ranked PS failure list

**Spec.** Run the PS corpus through the program differential (T-005) on the **merged, unfixed** tree and publish a ranked list: program name, failing instruction, expected/actual, and how many programs each distinct cause accounts for. This is a measurement task, not a fix. It is the input to T-026 and to the ordering of any remaining fix work.

**Why it is not sequenced after the fixes.** The L2 fixes (T-020..T-024) are justified by the *census* (`10` §2: WQM 38.7%, `mul_legacy` 91.1%, CLAMP 92.0%). The census predicts which *features* matter, not which *programs* compute the wrong value. T-025 supplies the second half. It cannot run before T-005 exists, so it lands at L3 and overlaps the L2 fixes by design — that is the correct shape, not a dependency inversion.

**Edge cases.** Large PS with loops; helper-lane edges; cube arrays; programs that translate cleanly but compute the wrong value, which the census cannot see.

**Tests.** Checked-in ranked report; every mismatch has a named cause or is listed as unexplained.

**Standards.** T6, U5

**Files.** `crates/xcl/tests/`, `scripts/`

**Acceptance.** V3 — see the table above.

#### T-026 — Fix the ranked failures from T-025

**Spec.** Work the T-025 list in descending program count. Each fix names the failure cause, the programs it recovers, and the differential that proves it. A fix that turns out to belong to an L2 task is folded into it rather than duplicated.

**Edge cases.** A cause that needs a new instruction lowering; a title-side data bug (record it and close, do not patch the title).

**Tests.** The programs named in the list pass the program differential; the corpus gate does not regress.

**Standards.** T6, U2, U5

**Files.** `crates/xcl/src/gpu/recomp/emit.rs`, `crates/xcl/tests/`

**Acceptance.** V3 — see the table above.

#### T-092 — Upscaler input fidelity gate (depth/normal/motion/jitter)

**Spec.** On a fixed capture, compare depth, normal, motion and jitter buffers against a reference before comparing the presented frame. Include motion in the program-differential inputs where the program writes one. This is the check that TAA/PSSR2/FSR 4 depend on.

**Edge cases.** Jitter sequence phase; exposure; depth encode precision; 4 GiB boundaries in motion vectors; helper-lane derivatives.

**Tests.** V9 under three sabotages: 4 GiB boundary flip, one-frame jitter shift, dropped helper lanes. Baseline green.

**Standards.** T4, T6, U5

**Files.** `crates/xcl/tests/`, `scripts/`, `crates/xcl/src/report.rs`

**Acceptance.** V9 — see the table above.

---

### I2 — Memory & Residency

4 GiB addressing, page state, dirty tracking, VRAM tiers, async readback, leak audit.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-030 | 64-bit carry across 4 GiB windows | C3 | `shader-core` | T-002 | N | V2,V3 |
| T-031 | Page-state and dirty-tracking contract | P7 | `memory` | T-001 | Y | V3,V6 |
| T-032 | Write marks emitted by translated shaders | P7 | `shader-core` | T-031, T-002 | N | V3,V7 |
| T-033 | VRAM tiers, eviction and headroom | H3 | `memory` | T-031, T-090 | Y | V6,V7,V8 |
| T-034 | Async readback on a private queue | P8 | `host` | T-031 | Y | V6,V7 |
| T-035 | Residency and guest-budget metrics and gate | V7 | `verification` | T-031, T-090 | Y | V7,V8 |
| T-036 | Page-store and heap leak audit | R1,R2,R3 | `memory` | T-031, T-010 | Y | V6 |
| T-090 | Report a controlled guest memory budget | H6 | `host` | T-093 | Y | V8 |
| T-091 | Device-profile adaptation from headroom | H6 | `host` | T-090 | Y | V5,V8 |

#### T-030 — 64-bit carry across 4 GiB windows

**Spec.** Compute the full 64-bit address before selecting the window in `smem`, `mubuf`, `buffer_atomic`, `flat`, `flat_atomic`, and geometry prefetch. Keep the single-window HLSL unchanged for cache stability.

**Edge cases.** Addresses at ±4 bytes of a window; negative 12-bit offset; stride*index carry.

**Tests.** Synthetic boundary load/store/atomic; real multi-window buffer.

**Standards.** U3, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/memory.rs`, `crates/xcl/src/gpu/uma.rs`

**Acceptance.** V2,V3 — see the table above.

#### T-031 — Page-state and dirty-tracking contract

**Spec.** Define per-64 KiB page state: host frame, optional VRAM block, CPU/GPU ownership, generation, last use. Provide `map/unmap/remap/upload/download` and invalidation hooks; no page faults. This is the contract every memory feature consumes.

**Edge cases.** Aliased pages; remap under a live view; generation wrap; zeroing freed pages.

**Tests.** Synthetic migration test; leak audit.

**Standards.** U1, R1, R3, E1

**Files.** `crates/xcl/src/hle/d3d12x/residency.rs`, `crates/xcl/src/gpu/uma.rs`

**Acceptance.** V3,V6 — see the table above.

#### T-032 — Write marks emitted by translated shaders

**Spec.** Emit a per-64 KiB page mark on every store/UAV write; keep the bitmap in VRAM; read it after the fence and download only marked pages. Prefer a per-wave OR over per-thread atomics.

**Edge cases.** Stores through computed pointers; atomics; partial dword writes; bitmap cost.

**Tests.** A frame's marked pages are read back; unmarked pages are not downloaded; cost measured.

**Standards.** P2, P3, E2

**Files.** `crates/xcl/src/gpu/recomp/emit.rs`, `crates/xcl/src/gpu/dxil/prelude.rs`, `crates/xcl/src/gpu/recomp/lower_dxil.rs`

**Acceptance.** V3,V7 — see the table above.

#### T-033 — VRAM tiers, eviction and headroom

**Spec.** Implement the **24 GB tier** for iteration 1 (7900 XTX): LRU/generation eviction and a 1 GiB headroom. The guest ceiling must also stay ≤ headroom − 1 GiB (T-090/T-035). Never evict a page a bound pipeline still reads; retire in generations. Keep the policy table parameterised by tier so the 8/12/16 GB tiers can be enabled later (§11), but do not gate iteration 1 on them. A forced Series S profile must work on the 24 GB host.

**Edge cases.** Device-local vs non-local budget; shared heaps; cross-adapter restrictions.

**Tests.** Policy tests at the 24 GB tier; the world loads without OOM; a forced-eviction test proves a bound page is never evicted.

**Standards.** R3, R5, R6, P2

**Files.** `crates/xcl/src/hle/d3d12x/vram.rs`

**Acceptance.** V6,V7 — see the table above.

#### T-034 — Async readback on a private queue

**Spec.** Move readback to a private copy queue; allow one frame of latency; never drain the main queue at `Map`. Preserve ordering with a fence and a generation.

**Edge cases.** Small 1x1/5x1 readbacks; UI readbacks; a title that waits immediately.

**Tests.** No per-Map drain in the profile; readback one frame late at most.

**Standards.** P3, P5, S1

**Files.** `crates/xcl/src/hle/d3d12x/real.rs`, `crates/xcl/src/hle/d3d12x/present.rs`

**Acceptance.** V6,V7 — see the table above.

#### T-035 — Residency and guest-budget metrics and gate

**Spec.** Report cross-domain bytes/frame, dirty pages, evictions, stale-page warnings, **guest budget ceiling, used, high-water, evictions and evict stall ms**, and pages resident. Add a `strmem`-equivalent dump. Gate the budget: ceiling ≤ headroom − 1 GiB and evict stall p99 < 100 ms on a fixed capture.

**Edge cases.** Missing fields explicit; driver caches uncontrolled; counters must not perturb the frame.

**Tests.** A run with a known migration pattern reports the expected bytes; lowering the reported budget moves the counters; freezing the ceiling high fails V8.

**Standards.** P1, P2, U5

**Files.** `scripts/`, `crates/xcl/src/report.rs`

**Acceptance.** V7,V8 — see the table above.

#### T-036 — Page-store and heap leak audit

**Spec.** Audit every allocation in the page store and heaps: owner, release path, cap. Add counts to the leak detector and a stress test that maps/unmaps/remaps for 30 minutes.

**Edge cases.** Aliased reservations; sections > 1 GiB; retired buffers.

**Tests.** Object and byte counts return to a bounded band.

**Standards.** R1, R2, R3, R7

**Files.** `crates/xcl/src/gpu/uma.rs`, `crates/xcl/src/hle/d3d12x/residency.rs`, `scripts/`

**Acceptance.** V6 — see the table above.

#### T-090 — Report a controlled guest memory budget

**Spec.** Intercept every memory/device-query path; report `min(profile_default, host_headroom - 1 GiB)` with separate physical and virtual budgets, one clamped by the other. Cap the guest ceiling at `reported × formula` and never above headroom − 1 GiB. `XMemGetWorkingSetStatistics` is the source the title uses (`kernelx.rs:1046`: +0 limit, +8 used), and `title_memory_budget_mb` already defaults 8192 MB S / 13824 MB X (`config.rs:118`); reconcile that 13.5 GiB X default with this task's 10 GiB and drive both through one `budget_controlled()` value. Log caller RVA, selector, value and consumer once; unknown selectors fall through and are logged.

**Edge cases.** Query before device creation; repeated queries; title re-reads after profile change; 24 GiB host still reserves 1 GiB; selector `0x20000001` (upscaler, 128-byte buffer) vs `0x2000000a`.

**Tests.** The Q19 probe shows the ceiling following the report; a 24 GiB report keeps headroom; sabotage (report host capacity) fails V8; the 0x50-byte caller keeps its cookie.

**Standards.** R3, R5, E1, U5

**Files.** `crates/xcl/src/hle/`, `crates/xcl/src/hle/d3d12x/real.rs`, `crates/xcl/src/report.rs`

**Acceptance.** V8 — see the table above.

#### T-091 — Device-profile adaptation from headroom

**Spec.** Read the title's device-type query, map to X or S explicitly and log it. `GetConsoleType` and `config.is_series_s` already exist; the selection is the missing half. Select the profile from usable headroom (S below 12 GiB, X at or above) unless forced; emit a settings diff (name, requested, applied). Never silently upgrade S to X on a small card.

**Edge cases.** Forced profile; device type disagrees with headroom; profile change mid-run; unknown type.

**Tests.** Forced S on the 24 GB host selects S tiers; forcing X below 12 GiB does not OOM; diff emitted.

**Standards.** E1, R5, U5

**Files.** `crates/xcl/src/hle/`, `crates/xcl/src/hle/d3d12x/`, `scripts/`

**Acceptance.** V5,V8 — see the table above.

---

### I3 — Mesh & Divergence

Barrier proof, wave rendezvous, mesh EXP, lane-mask analysis, direct mesh.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-040 | Barrier-uniformity analysis | C6,P1 | `shader-core` | T-002 | N | V2,V3 |
| T-041 | Mesh wave rendezvous for multi-wave groups | P1 | `shader-core` | T-040 | N | V3,V6 |
| T-042 | Mesh EXP target mapping | P1 | `shader-core` | T-040 | N | V2,V3 |
| T-043 | Lane-mask analysis: M subset EXEC, ff1/bcnt/mbcnt | C8 | `direct` | T-040 | Y | V3,V7 |
| T-044 | Mesh direct-path tests and corpus gate | V3 | `verification` | T-041, T-042, T-005 | Y | V3,V5 |

#### T-040 — Barrier-uniformity analysis

**Spec.** Classify every `s_barrier` as uniform, one-wave, or multi-wave by walking the structured CFG and tracking the wave set on each path. Return a proof or a refusal with the block and reason.

**Edge cases.** Divergent branches, loops, early `s_endpgm`, wave64 halves.

**Tests.** Synthetic divergent barrier; census over the MS corpus.

**Standards.** U1, E1, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/barrier.rs`

**Acceptance.** V2,V3 — see the table above.

#### T-041 — Mesh wave rendezvous for multi-wave groups

**Spec.** Lower a proven multi-wave barrier with a groupshared rendezvous (counter + wave flags), or split into one-wave groups. Keep `GroupMemoryBarrierWithGroupSync` only where all waves reach it.

**Edge cases.** Wave64 split; LDS exchange; a wave that ends early; timeout on a missing wave.

**Tests.** A multi-wave mesh group completes without hang; LDS data is correct.

**Standards.** S2, E4, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/branch.rs`, `crates/xcl/src/gpu/recomp/lower_dxil.rs`

**Acceptance.** V3,V6 — see the table above.

#### T-042 — Mesh EXP target mapping

**Spec.** Map every mesh export target seen in the corpus (`0xc,0xd,0x14,0x20,0x21..0x26`) including `VM`/`COMPR`. Emit `SetMeshOutputCounts`, position/primitive/parameter exports, and cull flags.

**Output budget.** D3D12 caps mesh shader outputs at **32 KiB per group**; the console allows more (VIctory hit this: `Marvisak/VIctory#459`). Compute the per-group output size from the target map and **split the group, or refuse the direct path with a logged reason**, when it exceeds the cap. A silently over-budget export is a device removal, not a visual bug.

**Edge cases.** Out-of-range vertex/primitive indices; degenerate primitives; NVIDIA cull semantics; a program whose output size is only known at runtime.

**Standards.** U2, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/exp.rs`

**Acceptance.** V2,V3 — see the table above.

#### T-043 — Lane-mask analysis: M subset EXEC, ff1/bcnt/mbcnt

**Spec.** Extend the analysis to prove `M ⊆ EXEC` / `M ∩ EXEC = ∅`, treat `s_ff1`/`s_bcnt1`/`v_mbcnt` as mask ops, and split at the branch when unproven. Report the analysed count and guarded-instruction ratio.

**Edge cases.** Saved masks across loops; scalar SCC reads; indirect jumps.

**Tests.** Synthetic loop patterns; analysed count rises; newly direct programs pass the differential.

**Standards.** U1, E1, P2

**Files.** `crates/xcl/src/gpu/recomp/lane_masks.rs`, `crates/xcl/src/gpu/recomp/lower.rs`

**Acceptance.** V3,V7 — see the table above.

#### T-044 — Mesh direct-path tests and corpus gate

**Spec.** Add a mesh differential: one program per export/barrier shape, rendered and compared; gate MS direct coverage and skipped draws.

**Edge cases.** Multi-wave groups; LDS exchange; primitive culling.

**Tests.** MS direct coverage > 0; no skipped mesh draws in a frame.

**Standards.** T4, T6, T7

**Files.** `crates/xcl/tests/`, `scripts/`

**Acceptance.** V3,V5 — see the table above.

---

### I4 — Compute & Direct Path

Per-lane instruction coverage, indirect control, huge-program budget.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-050 | Direct f16/SDWA lowering | P2 | `direct` | T-002 | Y | V2,V3 |
| T-051 | Direct image load/sample/store (LOD, mip, gather, A16/D16) | P2 | `direct` | T-050 | Y | V2,V3 |
| T-052 | Direct buffer/DS atomics with return values | P2 | `direct` | T-050 | Y | V2,V3 |
| T-053 | Indirect control flow: remaining setpc/swappc patterns | C7 | `shader-core` | T-002 | N | V1,V3 |
| T-054 | Huge-program split and compile budget | P3 | `host` | T-001, T-008 | Y | V7 |

#### T-050 — Direct f16/SDWA lowering

**Spec.** Implement `V_CVT_F16_F32`, `V_PK_MUL_F16`, and the SDWA forms in the direct path; share the semantic helpers with the EXEC path.

**Edge cases.** Half selection, `op_sel`, `dst_sel`, denormals, NaN.

**Tests.** Instruction tests; direct CS coverage rises.

**Standards.** U2, T4

**Files.** `crates/xcl/src/gpu/recomp/lower_dxil.rs`, `crates/xcl/src/gpu/dxil/`

**Acceptance.** V2,V3 — see the table above.

#### T-051 — Direct image load/sample/store (LOD, mip, gather, A16/D16)

**Spec.** Implement `IMAGE_LOAD`, `IMAGE_SAMPLE_L/LZ`, `IMAGE_LOAD_MIP`, `IMAGE_GATHER4_LZ`, `IMAGE_STORE` in the direct path with the console's LOD/clamp/format semantics.

**Edge cases.** A16/D16, NSA addresses, cube arrays, integer formats, OOB.

**Tests.** Texture tests per form; refusals fall.

**Standards.** U2, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/lower_dxil.rs`, `crates/xcl/src/gpu/recomp/emit/mimg.rs`

**Acceptance.** V2,V3 — see the table above.

#### T-052 — Direct buffer/DS atomics with return values

**Spec.** Implement `BUFFER_ATOMIC_ADD/UMIN`, `DS_ADD_RTN`, `DS_WRXCHG_RTN`, `DS_OR` in the direct path, including 64-bit and partial-dword forms.

**Edge cases.** Return values, compare-exchange, LDS bank conflicts, wave divergence.

**Tests.** Atomics tests; refusals fall.

**Standards.** U2, T4

**Files.** `crates/xcl/src/gpu/recomp/lower_dxil.rs`

**Acceptance.** V2,V3 — see the table above.

#### T-053 — Indirect control flow: remaining setpc/swappc patterns

**Spec.** Resolve long jumps, the fetch-shader call, and the remaining `s_setpc`/`s_swappc` patterns; fail closed with a logged reason and a program identity.

**Edge cases.** Indirect targets from SGPR pairs; dead jump registers; irreducible graphs.

**Tests.** Every indirect-jump program translates or is listed with a reason.

**Standards.** E1, E2, T5

**Files.** `crates/xcl/src/gpu/recomp/emit/branch.rs`, `crates/xcl/src/gpu/recomp/cfg.rs`

**Acceptance.** V1,V3 — see the table above.

#### T-054 — Huge-program split and compile budget

**Spec.** Split programs at ~12,500 instructions; keep loops whole; choose `-O1`/`-O0` by size; cap DXIL; never compile on a title thread. Record the largest DXIL and p99 compile. The launch preparation path honours the same cap: no program over `XCL_PIPELINE_MAX_KB` is compiled before the title starts; it is left to the runtime's huge-program lane.

**Edge cases.** Strongly connected components; barriers across split pieces; cache identity. One cap policy for the CLI and for preparation — preparation must not clear `Pipelines.max_dxil`.

**Tests.** The 88,863-instruction CS is split; no title-thread compile > 100 ms; a program over `XCL_PIPELINE_MAX_KB` is not compiled by preparation.

**Standards.** P6, S1, S3

**Files.** `crates/xcl/src/gpu/recomp/dxc.rs`, `crates/xcl/src/gpu/recomp/pso.rs`, `crates/xcl/src/shaders.rs`

**Acceptance.** V7 — see the table above.

---

### I5 — RT Correctness

Metadata parity, 40-bit discipline, TLAS/BLAS, traversal, RT harness.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-060 | RT metadata parity assertions | R1 | `rt` | T-031 | Y | V4,V5 |
| T-061 | 40-bit AS address discipline | R2 | `rt` | T-001 | Y | V6 |
| T-062 | TLAS/BLAS console layout and builder integration | R3 | `rt` | T-060, T-061 | Y | V4 |
| T-063 | BVH traversal semantics | C9 | `shader-core` | T-002 | N | V4,V5 |
| T-064 | RT differential harness integration | R4 | `verification` | T-012, T-062, T-063 | Y | V4 |

#### T-060 — RT metadata parity assertions

**Spec.** At every RT dispatch assert TLAS generation == instance-table generation == material-table stamp; preserve instance/geometry user data byte-for-byte; never renumber primitives/instances. Add a debug mode that logs the first mismatch.

**Edge cases.** Two-frame rings; material shader ID at `word0 >> 22`; frame stamps; aliased tables.

**Tests.** A deliberately desynchronised ring is detected; the real frame's bounce light is correct.

**Standards.** U5, E1, T4

**Files.** `crates/xcl/src/hle/d3d12x/rt_parity.rs`

**Acceptance.** V4,V5 — see the table above.

**Reference.** `docs/fork-ray-tracing.md` publishes the layout this task
asserts against: 64-byte header — dword 0 version 6 low and marks high
(`0x8000` bottom level, `0x4` compacted, `0x2` rehydrated, `0x100` still
packed); dword 1 size in 64-byte nodes; dword 3 element count; dwords 4–9
bounds; dword 10 box-node offset; dword 12 root pointer; dword 13 element
offset; dword 14 parent table. Use it as the assertion source instead of
re-deriving offsets.

#### T-061 — 40-bit AS address discipline

**Spec.** Link without high-entropy VA; cap write-watched/GPU-view reservations below 2^40; guard `MEM_TOP_DOWN`; log any fallback loudly.

**Edge cases.** Allocations above the ceiling; `VirtualAlloc(NULL)` placement; 24 GiB views.

**Tests.** No 40b error in a 30-minute run; an above-ceiling allocation is refused loudly.

**Standards.** E2, S4, T8

**Files.** `build.rs`, `crates/xcl/src/gpu/uma.rs`, `crates/xcl/src/hle/kernelx.rs`

**Acceptance.** V6 — see the table above.

#### T-062 — TLAS/BLAS console layout and builder integration

**Spec.** Build the console node layout (root @ +0x30, instance type 6, 128 B, transform at +64), run the title's builder or a compatible one, and verify instance transforms and rehydration.

**Edge cases.** Box16, instance masks, contribution-to-hit-group, TLAS refit.

**Tests.** CPU brute-force traversal matches; instance transform tests pass.

**Standards.** U2, T4, T6

**Files.** `crates/xcl/src/gpu/bvh.rs`, `crates/xcl/src/hle/d3d12x/rt.rs`

**Acceptance.** V4 — see the table above.

**Reference.** Same document: an instance is 128 bytes, 3×4 matrix in dwords
0–11, id and mask, flags, root pointer with bit 30 set for static structures,
bottom-level address in 256-byte units. The static world ships packed and is
unpacked in place by `DecompressHeader`, `Box32/Box16Rehydration` and
`LeafRehydration` (3,000 in the opening). Builder: 52 programs from
`XboxBvhBuilder.dll`, 53 pipelines created by the title.

#### T-063 — BVH traversal semantics

**Priority note:** P1 from 2026-11-28. RTGI and RT reflections run on every console and Pro adds RT shadows, so traversal is on the critical path, not breadth.

**Spec.** Implement watertight ray-triangle, exact NaN/Inf, box16, instance nodes, and all return modes. Keep the HLSL prelude and the CPU reference in lockstep.

**Edge cases.** Silhouette edges, degenerate triangles, misses, ray flags.

**Tests.** Random-ray differential on real BVHs; shadow/GI image comparison.

**Standards.** U2, E2, T4

**Files.** `crates/xcl/src/gpu/recomp/emit/mimg.rs`, `crates/xcl/src/gpu/bvh.rs`

**Acceptance.** V4,V5 — see the table above.

**Reference — and this is the oracle we said we did not have.** Their
`crates/victory-shader/src/bvh.rs` is a plain-Rust node test, and their tests
run the emitted DXIL **on the GPU over 311 ray/node cases and compare bit for
bit**. Adopt that shape: a Rust reference, a fixed case list, bit-exact
comparison on the target GPU. Four slab tests plus a sorting network for box
nodes; a watertight ray/triangle test for triangle nodes. It pins the
intersection only, not shading — which is the part that can be pinned without
console captures. Record as `[INFERENCE]` and claim no parity on the
instruction's rounding, the order of two boxes entered at the same distance,
or a ray exactly through an edge.

#### T-064 — RT differential harness integration

**Spec.** Wire the RT harness into CI: build a BVH, trace random rays, compare, and assert metadata. Add a frame-level shadow/GI comparison.

**Edge cases.** Synthetic BVH and real BVH; instance transforms; box16.

**Tests.** The harness detects a deliberately introduced parity slip.

**Standards.** T4, T6, T7

**Files.** `crates/xcl/tests/`, `scripts/`

**Acceptance.** V4 — see the table above.

---

### I6 — Performance & Stability

Batching, compile scheduling, present/pacing. Shader-heap budget and release policy are deferred to the NVIDIA tier (§11).

The preparation pass (`XCL_PREPARE=1`) runs before any title code and is gated on its own: it must be **warm** (T-076) and **bounded** (T-077) before scheduling work (T-072) can be measured. T-076 is a cache-correctness defect; T-077 bounds the pass. T-076 depends only on T-001.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-070 | Command and barrier batching | P6 | `host` | T-001 | Y | V5,V7 |
| T-072 | Compile scheduling: AOT, background, caches | P5 | `host` | T-054, T-076, T-077 | Y | V6,V7 |
| T-073 | Present and frame pacing | H5 | `host` | T-001 | Y | V5,V7 |
| T-075 | Performance and leak regression gate | V7 | `verification` | T-006, T-008 | Y | V6,V7 |
| T-076 | Preparation cache correctness: one library writer, blob reuse | P5 | `host` | T-001 | Y | V7 |
| T-077 | Bounded, resumable preparation | P5 | `host` | T-054, T-076 | Y | V6,V7 |

#### T-070 — Command and barrier batching

**Spec.** Batch indirect arguments and resource transitions; keep resources in a home state; split lists only at real waits. Measure on a captured scene.

**Edge cases.** Enhanced vs legacy barriers; UAV barriers; list splits at waits.

**Tests.** Frame time improves on the capture; debug layer reports no state errors.

**Standards.** P1, P2, P4

**Files.** `crates/xcl/src/hle/d3d12x/real.rs`, `crates/xcl/src/hle/d3d12x/cmdlist.rs`

**Acceptance.** V5,V7 — see the table above.

#### T-072 — Compile scheduling: AOT, background, caches

**Spec.** Translate the pack ahead of time, prebuild pipelines, use stand-ins for unknown PSOs, and keep disk caches warm. Never block a title thread. Consumes T-076 (preparation cache identity and blob reuse) and T-077 (bounded, resumable pass); this task adds the ordered start-up manifest and the warm-start schedule on top of them.

**Edge cases.** Cache identity; DXC version; huge-program lane; warm vs cold runs. A warm second pass over the same record set must be strictly cheaper than the first and must not rebuild what the title will load.

**Tests.** No watchdog kill at world load; p99 compile stall < 100 ms after the first frame; a second preparation pass reuses the recorded driver blobs (`driver blobs: N from disk`, N == made) and finishes inside its budget.

**Standards.** S1, P4, P6

**Files.** `crates/xcl/src/gpu/recomp/dxc.rs`, `crates/xcl/src/gpu/recomp/pso.rs`, `crates/xcl/src/shaders.rs`

**Acceptance.** V6,V7 — see the table above.

**Reference.** `victory warm` prebuilds pipelines and records 88,605 known;
their first run of a new build still stutters while the driver compiles, so a
warm cache is necessary but not sufficient. Under Proton, `--preload` failed
with `Failed to open stream archive write file exclusively` when several
processes compiled at once — **serialise cache writes across processes, not
just threads.**

#### T-073 — Present and frame pacing

**Spec.** Implement `PresentX` + frame events/tokens with a flip-model swap chain; support 60/120 Hz and uncapped; do not drain at present. The title's own interval is 33,333 µs, so the gate basis is 33.3 ms; ≥30 fps means that cap has been lifted.

**Edge cases.** Frame-interval divider; token reuse; window resize; vsync; 4K UI composite after upscale.

**Tests.** Frame-time histogram stable; no extra drain.

**Standards.** S1, P5, T7

**Files.** `crates/xcl/src/hle/d3d12x/present.rs`

**Acceptance.** V5,V7 — see the table above.

**Reference, and it reframes the target.** `docs/findings.md`: "The 30 frames a
second were the title's own frame interval, not the layer's limit: found, and
lifted." So ≥30 fps means the title's own cap has been removed; a measurement
that stops at 30 fps is the cap, not the ceiling. Confirm the interval
mechanism (`PresentX` token cadence) before treating 33 ms as a performance
result.

#### T-075 — Performance and leak regression gate

**Spec.** Gate a captured run on frame p50/p99, code MB, compile p99, cross-domain bytes, object counts, peak VRAM, **guest ceiling, evict stall p99 and applied profile**. Also gate preparation: wall time, time to the first presented frame, driver blobs reused at preparation (`from disk / made`), `.plib` hits, and any budget remainder. Compare against the baseline with explicit thresholds. One run per gate uses the Series S profile.

**Edge cases.** Noise from driver caches and thermal state; missing fields; profile-forced run on a 24 GB host. Preparation runs before the title, so the soak gate does not cover it; a cold preparation cache must be reported, not averaged into a warm result.

**Tests.** A synthetic regression is caught; a clean run passes; a 24 GiB report fails the stall threshold; a run whose preparation rebuilt cached blobs is flagged.

**Standards.** P1, P2, R7

**Files.** `scripts/`, `crates/xcl/src/report.rs`

**Acceptance.** V6,V7 — see the table above.

#### T-076 — Preparation cache correctness: one library writer, blob reuse

**Spec.** A preparation pass that produced driver blobs must be cheaper on the next launch, and everything it writes must be what the title reads. Measured in the wrapper tree (`0fc6a2d2`, 2026-11-28): (1) graphics preparation resolves `ID3D12PipelineLibrary` through `real::library_for`, which keys off `ADAPTER`; `ADAPTER` is set only by `real::init`, and preparation calls `prepare_device` instead, so every worker opens and stores `pso-library/<fnv64("default")>` — a directory the title never reads; (2) N worker processes each open the same latest generation, add only their slice and serialize it back, and D3D12 has no merge, so the last writer leaves the title one slice; (3) graphics hands a disk blob to `CreateGraphicsPipelineState` only when it is ≥ 4 KiB (`cached_blob_has_isa`), which discards AMD's ~1 KiB references, so the graphics blob cache is written and never read; compute already hands back any blob.

Fix: preparation does not write a pipeline library at all (the title's save worker keeps it), or exactly one writer owns it; the library identity is the same adapter string `real::init` uses; a disk blob is always handed back when one exists, its size deciding only whether the attempt takes a cold-compile slot; a refused blob is retried without it, as `create_graphics_pso_cached` already does.

**Edge cases.** The adapter name must match `real::init` exactly (`<name> (<MiB> MiB VRAM)`) or the hit is a miss; AMD blobs are references into the driver's cache, not ISA, and must not be treated as gated hits; stale generations and a driver-rejected library; `XCL_PSO_LIBRARY=0` and `XCL_PSO_DISK_CACHE=0` behave as today; several processes on one directory; a blob rejected for NodeMask/static-sampler/device-flag mismatch (#2443) falls back to a cold build once, not every launch.

**Tests.** Two consecutive passes over a fixed record set: the second reports `driver blobs: N from disk` with N == made and its wall time collapses; a 1 KiB stub blob is handed back and counted reused while still taking a cold slot; `pso-library/` contains only the adapter-keyed directory after a pass; cold-path output and counters unchanged.

**Standards.** U3, P1, P4, R1

**Files.** `crates/xcl/src/shaders.rs`, `crates/xcl/src/hle/d3d12x/real.rs`, `crates/xcl/src/hle/d3d12x/pso_library.rs`

**Acceptance.** V7 — see the table above.

**Reference.** `xcl-dev/xcl` issues #1598 (compute pipeline build memory), #2088 (cold PSO swarm), #2443 (blobs rejected for NodeMask/static samplers/device flags), #2512 (AMD `GetCachedBlob` references); wrapper tree `0fc6a2d2`.

#### T-077 — Bounded, resumable preparation

**Spec.** Preparation must be a bounded prefix, not the union of everything earlier runs used. Measured in the wrapper tree: `prepare_for_launch` clears `XCL_PIPELINE_MAX_KB` when a title starts it (`Pipelines.max_dxil = 0`), so the programs the CLI cap leaves to the runtime enter the pass and hold a worker for minutes to hours; `graphics_in_workers` builds every record in `used-graphics-pipelines.bin` (64 MB cap, ~300k entries) with no recency filter while compute gets `--used-only`; and no pass has a deadline.

Fix: honour the DXIL cap in preparation; give the pass a wall-clock budget (`XCL_PREPARE_BUDGET_S`, default 600 s), stop launching new builds at expiry, report the remainder and let the runtime build it on demand; prepare only the last K sessions or the recorded start-up prefix (bounded lookahead, largest-first inside the window, request order preserved for the prefix); version the record format when recency is added.

**Edge cases.** Budget expiry between a claim and a build; in-flight builds at expiry; cancellation from the launcher; resuming after a partial pass; a record `VERSION` bump makes old files read as none; `XCL_PREPARE_ALL=1`; a record whose shaders are not in the title's files (left to the title); a fully warm pass must be a no-op.

**Tests.** A program over `XCL_PIPELINE_MAX_KB` is not compiled by preparation; a budget exhausted mid-pass starts the title and logs the remainder; a record older than K sessions is not built; a second pass skips everything the first completed; cancellation leaves no worker process behind.

**Standards.** S1, S3, R3, P2

**Files.** `crates/xcl/src/shaders.rs`, `crates/xcl/src/hle/d3d12x/gfx_records.rs`, `crates/xcl/src/hle/d3d12x/present/preparation.rs`

**Acceptance.** V6,V7 — see the table above.

**Reference.** `xcl-dev/xcl` issues #1269, #1598 and #2088: single programs at 457 s, 951 s and 8,586 s of driver time; the ordered start-up manifest is #2088 workstream 1; wrapper commit `971f857b` "precompile a bounded recorded startup prefix".

---

### I7 — Streaming & Formats

BCPack, tiling/detile, DirectStorage scatter, format coverage.

| ID | Task | Work item | Lane | Depends | Par | Gate |
|---|---|---|---|---|---|---|
| T-080 | BCPack BC2 and hardware shuffle | H4 | `formats` | T-001 | Y | V2,V5 |
| T-081 | Texture tiling and detile coverage | H4 | `formats` | T-001 | Y | V2,V5 |
| T-082 | DirectStorage scatter into frame lists | H4 | `formats` | T-031 | Y | V3,V6 |
| T-083 | Format coverage: depth planes, sRGB/UINT/typeless | C4,H4 | `formats` | T-081 | Y | V2,V5 |

#### T-080 — BCPack BC2 and hardware shuffle

**Spec.** Add BC2 and the hardware shuffle to the BCPack decoder; keep the generated tables and reference blocks.

**Edge cases.** All modes present in the title; malformed streams; partial blocks.

**Tests.** Byte-identical decode for every mode; shuffle matches the reference.

**Standards.** U2, E2, T4

**Files.** `crates/xcl/src/hle/bcpack/`

**Acceptance.** V2,V5 — see the table above.

#### T-081 — Texture tiling and detile coverage

**Spec.** Cover every swizzle mode the title uses, mip chains/tails, arrays, cubes and 3D. Detile into the host layout and test round-trip.

**Edge cases.** Unknown pipe/packer config; mip tail; 3D thick modes.

**Tests.** All modes round-trip; no black textures.

**Standards.** U2, T4

**Files.** `crates/xcl/src/gpu/texture.rs`, `crates/xcl/src/gpu/tiling.rs`

**Acceptance.** V2,V5 — see the table above.

#### T-082 — DirectStorage scatter into frame lists

**Spec.** Implement a request whose destination is a frame list (one frame number per 64 KiB page) plus a byte offset; write into the page store's frames and mark/invalidate.

**Edge cases.** Unmapped pages; partial first page; request ordering.

**Tests.** Data lands in the right pages; no CPU copy.

**Standards.** E1, R3, T4

**Files.** `crates/xcl/src/hle/d3d12x/`, `crates/xcl/src/hle/kernelx.rs`

**Acceptance.** V3,V6 — see the table above.

#### T-083 — Format coverage: depth planes, sRGB/UINT/typeless

**Spec.** Map the console's depth-plane, sRGB, UINT and typeless formats to host views; preserve the format family and cast rules.

**Edge cases.** D16_UNORM_S8_UINT, plane views, sRGB UAV, typeless RT.

**Tests.** Every format the title uses has a host mapping; no device removal from a view.

**Standards.** U2, E2, T4

**Files.** `crates/xcl/src/gpu/desc.rs`, `crates/xcl/src/gpu/texture.rs`

**Acceptance.** V2,V5 — see the table above.

---

## 6. Merge protocol

1. The **integration** lane owns `Cargo.toml`, `Cargo.lock`, the merge queue
   and the daily rebase.
2. Each task is a branch `task/<ID>-<slug>`; one logical change; tests with it.
3. Merge order follows the dependency levels (§4). A task may merge as soon as
   its own `depends` are merged and green; it does not wait for its level. A
   task touching a shared file still waits for the lane owner to finish.
4. Before merge: task tests + corpus subset + the task's metric.
5. After merge: the verification lane runs the full corpus gate and the soak
   when the change can affect stability.
6. A failed gate blocks the lane, not the board; a single merge may be
   reverted by the integration owner.

---

## 7. Agent contract

Each agent receives one task and must return:

```
ID: T-0xx
Files changed: ...
Tests run: ... (exact commands)
Gate moved: Vx (before -> after)
Metric: ...
Standards: ...
Risks / follow-ups: ...
```
Rules:
- Read `AGENTS.md`, `CONTRIBUTING.md`, `11`, `12`, `13`.
- Before starting, read the `notes` of your task and of every task in its
  `depends` chain in `backlog.json` (§8.1); they carry decisions, blockers and
  caveats that the spec does not. While you work, re-read your own task's notes
  before you change direction.
- Do not touch files outside the task's `files` list without the lane owner's
  agreement; never touch `Cargo.toml`/`Cargo.lock` (integration only).
- Do not add game data, keys or SDK headers.
- Do not push or open PRs unless the user asks in that session.
- Run only the task's tests and the corpus subset; do not run the whole suite
  mid-flight.
- If blocked, return the blocker and evidence; do not narrow acceptance silently.
- Hand off with a dated note on the task in `backlog.json` (§8.1): what is
  merged, what was measured, what the next agent must do.

---

## 8. Status and notes

`backlog.json` carries `status` (`todo`, `doing`, `blocked`, `review`, `done`).
The integration lane updates it on merge. `done` requires the acceptance, the
gate and the standards to be recorded in the PR.

### 8.1 Task notes

Each task may carry an append-only `notes` array. A note is what the next agent
must read but that is not acceptance evidence: a decision taken, a blocker hit,
a caveat on a measurement, or where the log/PR is. Durable outcomes belong in
`result` and the PR; notes are dated commentary.

```json
"notes": [
  {"date": "2026-11-29", "time": "14:05",
   "text": "Corpus subset green (direct 22,445/22,445). Full sweep deferred: box busy with T-001. Re-run before closing."}
]
```

Rules:

- **Read them before you start — yours and your dependencies'.** Read the
  notes of the task you are picking up *and* of every task in its `depends`
  chain; a dependency's note can change what you inherit, and a task's notes
  carry the last agent's decisions, blockers and caveats. `backlog.json` is the
  source; no viewer is needed.

  ```bash
  jq -r '.tasks[] | select(.id=="T-0xx") | "\(.id) [\(.status)]", (.notes[]? | "  \(.date) \(.time): \(.text)")' backlog.json
  ```

  Repeat for each id in `.depends` (the spec lists them too).

- **Append, never rewrite.** Add one object to the end of that task's array and
  leave every existing note and every other field untouched. Do not edit,
  reorder or delete notes you did not write.
- **One note per event.** Several short dated entries beat one edited summary.
  If a note becomes wrong, append the correction; do not overwrite it.
- **Format.** `date` is `YYYY-MM-DD`, `time` is `HH:MM` (24 h, local), `text`
  is plain UTF-8. The file stays 2-space indented JSON with a trailing newline
  and literal UTF-8 (no `\uXXXX` escapes).
- **Be specific.** Command, counts, exact error, next step. "Blocked" without
  the error is not a note.
- **Mechanical append.** A text edit that inserts the object is preferred. If
  you use `jq`, check that `diff` shows only your note, and do not run it while
  another writer (the owner's GUI) has the file open:

  ```bash
  jq --arg d "$(date +%F)" --arg t "$(date +%H:%M)" --arg n "your note" \
    '(.tasks[] | select(.id=="T-0xx").notes) += [{"date":$d,"time":$t,"text":$n}]' \
    backlog.json > backlog.tmp && mv backlog.tmp backlog.json
  ```

- The owner reads and writes notes in `tools/backlog_gui.py`; `tools/backlog.html`
  renders them read-only. Agents edit the JSON directly — the GUI is not part of
  an agent's toolset.

---

## 9. Definition of ready / done

**Ready:** work item named; files listed; dependencies merged; acceptance and
gate written; test fixture available; standards cited; the task's and its
dependencies' notes read.

**Done:** code + tests merged; acceptance demonstrated; gate measured before/
after; metric recorded; no corpus regression; no new leak; status updated; the
handoff note in `backlog.json` records the gate numbers and anything the next
task must know.

---

## 10. Map to the long-term plan

| Initiative | Work items |
|---|---|
| I0 — Foundation & Harness | H1, V1–V9 |
| I1 — Pixel Semantics | C1, C2, C4, C5, V9 |
| I2 — Memory & Residency | C3, P7, P8, H3, H6 |
| I3 — Mesh & Divergence | C6, C8, P1 |
| I4 — Compute & Direct Path | C7, P2, P3 |
| I5 — RT Correctness | C9, R1–R4 |
| I6 — Performance & Stability | P5, P6, H5 (P4 deferred, §11) |
| I7 — Streaming & Formats | H4 |

---

## 11. Deferred: NVIDIA and low-VRAM tier (iteration 2+)

Iteration 1 targets **one machine: AMD RX 7900 XTX (RDNA3, 24 GB) on RADV +
vkd3d-proton under Wine.** The following is real work, deliberately out of
scope until the AMD path is correct, and must not gate iteration 1.

| Item | Why deferred | Re-entry condition |
|---|---|---|
| **P4** — shader-heap instrumentation | NVIDIA keeps bound-pipeline code in one 512 MB heap (XCL #2403); AMD has no equivalent wall | An NVIDIA GPU or a ≤16 GB AMD card is a target |
| **T-071** — heap budget metric | same | same |
| **T-074** — heap release policy | same | same |
| **T-075** 400 MB assertion | same | same; keep the leak and frame-time halves now |
| **T-033** 8/12/16 GB tiers | 24 GB has no capacity pressure | A ≤16 GB card is a target. **Series S profile is not deferred**: it is forced on the 24 GB host for V8/V5 |
| **C5 / T-023** NVIDIA half | RDNA3 is wave64-native and RADV honours per-pipeline subgroup size, so the "32-lane host" hazard class (`readlane` ≥ 32, lane-from-SGPR, `ds_bpermute`) largely disappears | An NVIDIA or 32-lane host is a target |
| **T-004, T-020, T-063** NVIDIA halves | same | same |
| **P3** 512 MB-driven split policy | the wall is NVIDIA's, not the ISA's | NVIDIA target; keep the huge-program compile-time work now |

**Deferred is not optional.** These return as soon as a second GPU class is a
target. Policy tables and metrics are written parameterised by tier so enabling
them is configuration, not a rewrite.

**One caution.** RDNA3 is *closer* to Arden than NVIDIA is, so a wrong lowering
produces a plausible image instead of an obvious artifact. On AMD the
differential gates matter **more**, not less: there is no vendor mismatch to
make a bug loud.

**Deferred tasks keep their `backlog.json` entries** (`"status": "deferred"`)
but have no spec section in §5 until they re-enter. `tools/levels.py` excludes
them and refuses any active task that depends on one, so a deferred task cannot
silently block the board.

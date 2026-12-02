# Agent learnings (this machine, 2026-11-29)

Hard-won facts from the I0/I1 sessions. Read with `orchestrator-instructions.md`; these
are the traps, not the process.

## Harness vs platform: prove which one before reporting a skip

- A GPU test that "returns zeros" is not automatically vkd3d's fault. The arena store
  tests loaded their V# into `s[8:12]` while `SRSRC 8` selects `s[32:36]`, so
  `base = num_records = 0`, the translated MUBUF bounds guard dropped every store, and
  loads through the same binding still saw host bytes — which looked exactly like a
  driver defect. Two agents repeated "fails on base" before the third proved the base
  passes and the test was wrong.
- Rule: a test that can skip must first probe the path it needs (load host bytes, store,
  read back) and **fail** when the probe shows the harness works but the feature does
  not. A skip must be a platform fact, not a harness bug.
- Rule: before claiming "fails on base", run it on the base binary and quote the result.

## Preparation and caches

- `XCL_RUN_SECONDS` does not bound the title's preparation pass. A cold pass is ~25-100
  min (26,503 records; phase 1 ~11/s at 20 workers, phase 2 slower); the timer starts
  after it. Budget a run accordingly.
- A preparation pass now bounds each record (`XCL_PIPELINE_TIMEOUT_S`, parent watchdog
  `XCL_PREPARE_STALL_SECS`), persists refused hashes in `pipeline-refused.txt`, and a
  second pass routes them through HLSL (T-101). Each pass advances and stops on a new
  driver fault by design.
- Blob reuse is observable and the proof is two passes: pass N logs `driver blobs: 0
  from disk, 6 kept`; pass N+1 logs `6 from disk, 0 kept`. Do not claim a warm-cache win
  from one pass.
- vkd3d-proton 3.1.0 **faults inside `vkCreateComputePipelines`** on large direct DXIL
  (e.g. 1,010,020 B `CS_RaytracingResolve`; page fault at 0x110). It is a driver bug:
  the same record through HLSL builds. Never let it stall a pass; refuse by hash and
  route to HLSL at runtime.
- A 2 MB worker stack overflows on a 2.5 MB DXIL (`thread 'pipeline-record' has
  overflowed its stack`). Worker stacks are 64 MB (`WORKER_STACK`).

## Toolchain limits: scope the test, not the truth

- `v_fma_f32` cannot stay fused through the HLSL path on this stack: dxil-spirv maps
  DXIL FMad to GLSLstd450 `Fma`, Mesa splits `ffma_weak` into `fmul`+`fadd`, and RADV
  re-fuses only without a competing non-fused MAD on the same product. The *mixed*
  shader fails on both routes; an uncontested direct FMad stays fused.
- Rule: keep the strict assertion where the product path is (direct), make the
  toolchain-limited half a **skip with the exact reason**, never a relaxed pass.

## Merging upstream

- Audit the delta before resolving: `git diff <merge-base>..origin/main --stat`, and
  check `Cargo.toml/lock`, `build.rs`, `scripts/`, `.github/`, plus any new
  `Command::new`/network code. A 50-commit delta was 34 files, +2,815/−277, no deps,
  no scripts — the scary-looking 41k/25k diff was the wrong direction.
- Our HLE port (stack lineage) and upstream's `d3d12x` have **diverged in the module
  graph**: upstream declares ~20 modules we leave undeclared, and those modules call
  helpers our files lack (`present::half_float`, `bind::view_span`,
  `pso_async::is_at_submit`, `list_x::bound_render_targets`). Declaring them gives 65
  errors. Converging is a port of helpers, not a merge of files.
- **Never take upstream's `real.rs`/`list_x.rs` wholesale** — that is the Wine path.
  Take upstream's support modules; copy only the helpers from upstream's versions of
  the same files.
- Upstream's retained-PSO shader interning (`shader_blobs`, `Arc<[u8]>`) supersedes the
  stack's weak `BaseShaderIndex`; prefer upstream's and delete ours.
- Our emit split means conflicts in `emit.rs` are placement-only: compare the moved
  body before resolving (upstream did not change `sopp`; only the visibility differed).

## Runs, evidence and identity

- `run-xcl.sh` already synthesises the A press: `XCL_PRESS_A_AT=20,24,30,45`. With the
  FTUE save in place, the world is reachable unattended; do not ask a human for input
  until this has been tried.
- MangoHud is wired in (`MANGOHUD=1`, CSV in `logs/`, overlay off by default). Its CSV
  is written when the app exits; a run that never presents produces none.
- `report.json` is written at teardown; after a crash it can show `presents: 0`. The
  log is the record of the counters (draws, frames, texture residency).
- A glibc `free(): invalid pointer` is host-heap corruption, not a shader or a device
  loss. Capture the abort under gdb/`MALLOC_CHECK_=3`; a growing `views without a
  resource: N textures kept` is the counter to A/B first.
- Commit identity: repo config `DudeNudem (XCL I0 worker) <xcl-i0@localhost>`, and the
  shell is persistent — `unset GIT_AUTHOR_* GIT_COMMITTER_*` or an old `export` silently
  keeps the wrong author. Never `--reset-author` a range containing an upstream commit.
- Worktrees and target dirs per task (`$WORKTREE`, `target-<task>`); at most two
  builds and one GPU run at a time. Corpus sweeps take `shaders.rpf`, never the dump
  directory (19 GB, OOM).

## A crash inside the driver is a version question first

- The world crash (`0xC0000005` in vkd3d's tree walk, same 260-byte RTS0) was **vkd3d-proton
  3.1.0**, not our heap. The prefix's `WINEDLLOVERRIDES` native override loads
  `d3d12core.dll` from `system32` — so check `strings prefix/.../d3d12core.dll | grep -E
  '^[0-9]+\.[0-9]+\.[0-9]+$'` **before** blaming XCL, and compare with what GE ships
  (`files/lib/wine/vkd3d-proton/x86_64-windows/`). Ours was 3.1.0; GE had 3.2.0.
- Reproduce the world with the title's own save and `XCL_PRESS_A_AT=20,24,30,45`; the
  crash lands at ~6–10k presents.
- `ptrace_scope=1` and Wine's 32-bit preloader block gdb; a preloaded `SIGABRT` handler
  that writes raw stack addresses + `/proc/self/maps` is the cheap substitute.
- `MALLOC_CHECK_=3` slows preparation ~4x and the glibc `free()` check is unconditional
  anyway; do not use it for a one-off abort.
- The crashing root signature is built in memory (not in `shaders.rpf`, `data.rpf` or
  `levels.rpf`); `XCL_DUMP_SHADERS=1` is the way to capture it.

## Memory: sweeps are the OOM source, not the build

- Six concurrent `xcl shaders` sweeps (a gate retry loop plus leftovers) reached ~17 GB RSS
  plus 26 GB of swap on a 62 GB machine and OOM'd it. One sweep at a time, `--threads 4`,
  and `free -g` before launching; direct and recomp sweeps are never concurrent. A sweep of
  the *dump directory* instead of `shaders.rpf` adds another ~19 GB by itself.
- The title run (~10-15 GB), a build (2-4 GB) and a sweep can coexist only if nothing else
  is running; three agents each building is already at the edge.

## Session 2026-11-29 (afternoon): convergence, review and prep

### Harness and tests

- **A hand-built fixture hides the production builder's defaults.** The RT harness wrote
  descriptors ending in `0` (triangle return mode 0) while its CPU model expected mode 1;
  `desc::bvh_words` sets bit 24. Route every fixture through the production builder, or the
  test proves a path nothing uses. (T-106, T-113)
- **Möller–Trumbore is not watertight.** On random shared-edge rays ~13% hit neither
  triangle; Woop/Benthin/Wald gives exact negatives on shared edges (0 cracks in 19,584).
  There are three implementations to keep in lockstep: the CPU model, the HLSL prelude and
  the direct-DXIL lowering. (T-063)
- **ISA details that bite:** CLAMP saturates scalar 16-bit and the 32-bit u24/i24/u16/i16
  multiply/mad forms (64-bit intermediate); `v_xad_u32` does not saturate; OMOD flushes
  `-0` to `+0` (f32/f64/f16, only when OMOD != 0); DX9 multiply returns `+0` for a zero
  factor and `0.0 + c` for legacy FMA. Change both translators. (T-021)
- **A layout test is a contract.** The 260-byte RTS0 is now an executable 24/12/52-byte
  header/param/sampler decode with wrong-offset, wrong-width and stride mutants; the same
  for the 40-bit BVH SRSRC. Mutants are what make the test real. (T-060)
- **`XCL_DXC_DIR` must be set** when running the Windows test binary, or DXC tests fail
  with `dxcompiler.dll not found` — a false failure, not a code fault.

### Review: the dead-code question comes first

- `frame_list::write`, `report::publish_residency`, `ResidencySummary::measure/check`,
  `VramResidency` and `PageStore` all had **no production caller**. Tested infrastructure
  with no consumer is not a feature. Before merging, name the callers of every new public
  item, or record the wiring task (T-108/T-110/T-111). The root cause was no live
  `PageStore` and no tier driver.
- Test quality question that works: *what mutation does this test catch?* If the feature
  can be removed and the test still passes, it is an echo test.

### Gate mechanics

- `xcl shaders <pack> --direct --sample 0 --json` is the **full** sweep (`--sample 0` =
  all); without it the sweep samples ~200 programs and reports tiny totals. A cold full
  sweep takes ~10+ minutes; give the gate a long timeout. `--run-json <saved>` compares a
  saved sweep without the pack. Exit 2 with "no JSON report" means the sweep timed out or
  died — not a baseline problem.
- Baseline numbers: direct **13,365 translated / 22,445 total** (VS 2,184/2,184,
  PS 9,427/9,511, CS 1,559/1,636, GS 195/390, MS 0/8,724); recomp 26,698/26,698.

### Preparation throughput (measured, not assumed)

- Our cold pass: 26,503 records at ~5.3/s (~83 min), with only **4 of 31** `xcl-dxc`
  workers busy. The **memory gate is not the limiter**: a tiny mingw probe under Wine
  reports `ullAvailPageFile` 84 GB and `ullAvailPhys` 53 GB, so `wait_for_memory` admits.
  The limiter is the phase-1 precompile loop's feed. Phase 2 (`pipelines_in_workers`)
  spawns 8–20 `xcl.exe` processes separately.
- Probe memory with a 20-line mingw program before blaming a gate; Wine's numbers differ
  from the host's `free`.

### vkd3d-proton and session stability

- **"3.2.0" in the prefix is an unreleased dev snapshot** (3.1 is the latest release). It
  resets the GPU during in-process pipeline preparation and **crashes the host session**
  (Hyprland restart); 3.1.0 only kills the process. Keep `vkd3d-3.1-backup/`, snapshot
  before any swap, and restore 3.1.0 as the first action after a session crash.
- The world fault is external: `d3d12core+0x28c726` (3.2.0) / `+0x1afd58` (3.1.0), a
  null-link walk in a C++ container (the statically linked dxil-spv). The "XCL frame" in
  the log was SEH bookkeeping (`rust_eh_personality+0x1b`, `cpp_exception_logger`).
  Upstream lead: dxil-spv `42537c68` (end()-deref of `llvm_composite_meta`) + `4096eb8d`.
- After a session crash, agents are parked, not lost: revive with a message, re-check
  `git status`, and commit often so the last batch is not lost.

### Upstream convergence

- Upstream moves fast and rewrites the files our tasks target (`lower_geom.rs`,
  `lower_valu.rs`, `lower_wide.rs`, `shaders.rs`). Check
  `git diff --name-only <last-sync>..origin/main` against our recent commits **before**
  dispatching a task in that area; sync first.
- Upstream's `emit.rs` edits must be **ported into our split files** (`emit/branch.rs`,
  `emit/valu.rs`, `emit/ds.rs`, `emit/memory.rs`); a delete/modify conflict there is not
  a reason to drop their change.
- `git rerere` was empty before the merge; if it is not, read every reused resolution —
  autoupdate applies them silently.

### Upstream's cold preparation is not a benchmark to beat (2026-11-29)

- Upstream `0fe06eb0` cold full pass on this machine: phase 1 **~38 min at 11.7 records/s**
  (4 dxc threads from the old wrapper), then phase 2 **wedges**: 20 worker processes, 17
  exit, 3 hang at 0 % CPU in futex, because the driver faults building
  `CS_RaytracingResolve` (1.36 MB DXIL, 0xC0000005) and upstream's `in_workers` has no
  per-build timeout or refusal (`shaders.rs:3259-3305`). It never reaches a first frame.
  `XCL_PREPARE_WORKERS=1` kills the whole process instead.
- The "~10 min upstream" figure is the **warm/used-only** path (`only = earlier_used_shaders()`
  in `present/preparation.rs:59-62`), not a cold pass. A warm phase 1 here is 12 s.
- Our bounded build, `XCL_PIPELINE_TIMEOUT_S`, `pipeline-refused.txt` and the supervisor are
  what get past the same driver fault. Do not trade them for upstream's simpler wait.

### Public information (standing)

Never name the title or its developer in commits, PRs, documents, task texts or
comments; say "new retail game" and "the developer". Scrub new text before it is
committed or posted; the research docs were scrubbed on 2026-11-29.

### Preparation throughput measured (2026-11-29)

- `scripts/prep-bench.sh` runs a 1/20 slice (1,326 records) from a fresh private
  cache in 40-93 s. Curve: 4 threads 14.3-17.3 records/s, 8 = 28.9, 12 = 32-34,
  23 = 29.8-33.6. Saturation at the 12 physical cores; SMT adds nothing.
- The limiter is memory stalls in the DXC compiles, not a lock: identical
  instruction counts at 4 and 23 threads (2.68e12), cycles 1.475e12 -> 3.258e12,
  IPC 1.82 -> 0.82; 67% dxcompiler.dll, 15% ntdll heap, 11% our BTreeSet-heavy
  translation. Peak RSS 3.9 GiB at 23 threads (~170 MiB/compile).
- tmpfs vs disk for the DXIL cache: no difference. The per-key cache mutexes and
  the DXC queue are not the bottleneck.

### Two Wine stacks share one wineserver name (2026-11-29)

- A stale `/usr/lib/wine/../../bin/wineserver` (system Wine) left running makes
  every GE-Proton client fail with `wine client error: version mismatch
  988/938`. `pkill -9 wineserver` clears it; the GE client then starts.
- Before a title/GPU run: check `ps | grep wineserver` for a wineserver outside
  the GE stack, and kill it. `run-xcl.sh` uses the GE stack; `prep-bench.sh`
  and other direct invocations may use the system one. Do not let the two
  stacks share a wineserver.

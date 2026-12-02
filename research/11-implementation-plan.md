# 11 — Long-term implementation plan

This is the working plan for turning the current compatibility layer into a
**correct and performant** translation layer. Every change must name a work item
from this file and the gate it moves. Work that cannot name one is out of scope
until it can.

Evidence for every item is in `01`–`10`; the corpus measurements are in `10`.
This file is the plan and the definition of done. Execution is broken into
initiatives and tasks in `12-work-breakdown.md`; the mandatory engineering
standards are in `13-engineering-standards.md`.

## Target repository

The implementation target is **XCL** (`https://github.com/xcl-dev/xcl`), not
VIctory and not a new codebase. XCL already has the loader, HLE, D3D12.X,
shader recompiler and the measured corpus; the plan improves it in place.

- Upstream: `xcl-dev/xcl`, branch `main`.
- Test worktree: `$SRC`, branch `xcl-main-amd-linux`
  (425 commits behind `origin/main`, 346 ahead; **304 unique** after `git
  cherry`, and the merge conflicts on **47 files / 588 hunks**). It contains
  `amd-dev` and is 44 commits ahead of it, so it is the authoritative Linux
  line. T-001 brings it up to date.
- Shared git dir: `$WORK/xcl` is the `amd-dev` worktree.
- File paths in `12` are XCL paths (`crates/xcl/src/...`).
- Upstream already contains a **direct RDNA2 → DXIL backend**
  (`crates/xcl/src/gpu/recomp/dxil/{assemble,prelude}.rs`, `xcl shaders
  --direct`) that bypasses HLSL and DXC. Any task that assumes the HLSL-only
  pipeline is stale.
- VIctory is prior art and a measurement source; its findings are cited in
  `07`/`09`, but its code is not the target.
- Contributions follow XCL's `AGENTS.md`/`CONTRIBUTING.md` and
  GPL-3.0-or-later; no game data, keys or SDK headers.

---

## 1. End goal

Run a retail Xbox Series title, from the user's own unpacked files, on **one
reference machine**: AMD RX 7900 XTX (RDNA3, 24 GB) on RADV + vkd3d-proton
under Wine, x86-64 Linux.

- **Correct:** every shader program the title uses translates and executes with
  the console's semantics on the paths that matter; RT shadows/GI and material
  composition match a reference within tolerance; no skipped draws or
  dispatches that change the image.
- **Stable:** 30–60 minutes of gameplay with no device removal, no watchdog
  kill, and no unbounded memory growth.
- **Fast:** at least 30 fps at 1080p, with no compile stall over 100 ms after
  the first world frame.
- **Bounded:** every GPU address used by RT stays under 2^40, and VRAM stays
  inside the 24 GB tier.

NVIDIA and ≤16 GB cards are a **second tier**, not part of this iteration: see
`12` §11. Their constraints — the 512 MB driver shader heap, 32-lane hosts,
8/12/16 GB VRAM tiers — are real and deferred, not dropped.

These are gates, not aspirations. A phase is done only when its gate passes.

---

## 2. Baseline (measured 2026-11-28)

| Metric | Value | Source |
|---|---:|---|
| Programs | 26,698 | `10` |
| Baseline translation | 100% | `10` |
| Direct/per-lane CS | 579 / 2,689 | `10` |
| Direct MS (any form) | 0 / 9,282 | `10` |
| Lane-mask analysed | 4,317 / 26,698 | `10` |
| Generated HLSL | 10,099 MB | `10` |
| Largest program | 88,863 instr, 15.3 MB DXIL, 81.5 s | `10` |
| Shader code at world load | 436 MB (NVIDIA wall 512 MB) | `10` |
| World frame (one title) | ~1 fps (VIctory) / ~5 fps (XCL) | `07` |
| Measured wins available | 20–28% from batching; 25–280× locality | `05`, `10` |

The baseline is a complete translator with a large, slow output. The plan is
about closing the gap between "translates" and "correct and fast".

**Reproducibility.** Only the census is checked in (`tools/features.tsv.gz`).
The outcome rows — direct CS 579, direct MS 0, lane-mask 4,317, 10,099 MB HLSL,
81.5 s, 436 MB — come from `--recomp`/`--direct` runs with no archived JSON, on
a tree that has since moved 425 commits. T-003 and T-025 **re-measure** them.
Until they do, treat those numbers as a previous session's observation, not as
a baseline to validate against.

---

## 3. Work items

Each item has: evidence, change, test/gate, payoff. IDs are stable; use them in
commit messages and PR descriptions.

### 3.1 Correctness (C)

#### C1 — Pixel helper lanes and WQM

- **Evidence:** WQM in 38.7% of programs (78.8% of PS); WQM+`v_cmpx` 34.4%;
  `ballot`/`rla` helper reconstruction exists but has hardware-specific edge
  cases (RDNA4 compiler crash on the first form, `[WaveOpsIncludeHelperLanes]`
  device hang). See `09` §1.1, `10` §2.
- **Change:** merge the quad-read `ballot_px`/`rla` path everywhere helper lanes
  can appear; handle `v_readfirstlane` picking a helper lane; keep EXEC correct
  per lane; test derivatives/DPP on primitive edges.
- **Test/gate:** GPU differential on `PS_Octa_60c60b2c`, `PS_PedTextured_*`,
  and a synthetic triangle-edge shader; AMD + NVIDIA; pixel-exact against a
  reference within ULP tolerance.
- **Payoff:** removes the largest visible-artifact class in PS.

#### C2 — FMA, CLAMP, OMOD, and DX9 multiply

- **Evidence:** `v_mul_legacy_f32` 91.1%, CLAMP 92.0% (743,825 instr), OMOD
  46.6% (102,225 instr), `v_fma_mix` 49.7%. The translator emits explicit
  `mad`/`mad_nf`/`mul_legacy`, but the local branch does not pass `-Gis` in
  production. See `10` §2, §4 W4.
- **Change:** per-instruction differential for every modified form; pass `-Gis`
  where DXC can still reassociate; include compiler flags in the cache key;
  verify `saturate(double)` and integer saturation.
- **Test/gate:** instruction-level GPU tests for every `CLAMP`/`OMOD` form and
  `mul_legacy(0, x)`; compare translated vs reference on the corpus sample.
- **Payoff:** removes silent precision divergence in most programs.

#### C3 — 64-bit carry across 4 GiB windows

- **Evidence:** ~1,448 programs, 31,225 carry instructions; the window was
  selected before adding the offset in several emitters (#138). See `09` §1.6.
- **Change:** compute the full 64-bit address, then select the window; cover
  `smem`, `mubuf`, `buffer_atomic`, `flat`, `flat_atomic`, geometry prefetch.
- **Test/gate:** synthetic buffers at ±4 bytes around a window boundary, load/
  store/atomic; real program with a multi-window buffer.
- **Payoff:** prevents wrong reads/writes near 4 GiB boundaries.

#### C4 — Cube arrays and array slices

- **Evidence:** 2,335 programs, 19,612 cube MIMG; `TextureCubeArray` fixed in
  #149 but slice > 0 and `get_resinfo` depth need tests. See `09` §1.3.
- **Change:** keep `TextureCubeArray`, `cube_slice(face)`, `depth *= 6`; test
  `NumCubes > 1`, cube arrays with mips, `SampleLevel`/`Gather`.
- **Test/gate:** GPU test sampling slice > 0 and mip > 0; compare with CPU
  reference.
- **Payoff:** fixes cube-array materials and reflection probes.

#### C5 — Cross-lane semantics

- **Evidence:** `v_readfirstlane` 63.5%, `ds_swizzle` 23.6%, `v_readlane`
  11.4%, `v_permlane` 8.6%, `ds_bpermute` 0.02%; wave64 hazards 57 programs.
  See `09` §1.4, `10` §2.
- **Change:** per-lane/wave32/wave64/partial-EXEC tests for `readlane`,
  `readfirstlane`, DPP16/8, `ds_swizzle`, `ds_bpermute`, `v_permlane`;
  document the helper-lane first-lane rule.
- **Test/gate:** synthetic wave tests on AMD and NVIDIA; real PS with
  derivatives and DPP; compare lane values exactly.
- **Payoff:** removes wrong-lane values and hangs in wave64 graphics.

#### C6 — Barrier semantics

- **Evidence:** `s_barrier` in 9,683 programs (9,282 MS, 195 ES, 206 CS);
  desktop barriers wait for all threads, console only for live waves. See
  `09` §1.5, `10` §3.
- **Change:** wave-liveness accounting; keep the fence where not every lane
  reaches it; mesh rendezvous (see P1).
- **Test/gate:** divergent-barrier synthetic; multi-wave mesh; no hang over a
  60 s soak.
- **Payoff:** correctness and stability in compute/mesh.

#### C7 — Indirect control flow

- **Evidence:** `s_getpc/setpc/swappc` in 1,665 programs; 983 programs blocked
  from lane-mask analysis by an indirect jump. See `09` §1.5, `10` §3.
- **Change:** resolve long jumps (already partly done), the fetch-shader call,
  and the remaining `s_setpc` patterns; fail closed with a logged reason.
- **Test/gate:** every indirect-jump program either translates or is listed
  with a reason; no silent wrong output.
- **Payoff:** coverage and debuggability.

#### C8 — Lane-mask analysis

- **Evidence:** 21,376 programs not analysed; blocker is “a branch on whether
  any lane of a mask is set, with lanes in EXEC without its bit”. See `10` §3.
- **Change:** mask algebra (`M ⊆ EXEC`, `M ∩ EXEC = ∅`, saved masks), treat
  `s_ff1`/`s_bcnt1`/`v_mbcnt` as mask ops, split at the branch when unproven.
- **Test/gate:** the analysed count rises; the guarded-instruction ratio falls;
  every newly direct program passes the program differential.
- **Payoff:** smaller, faster code for a large share of PS/VS/MS.

#### C9 — BVH traversal semantics

- **Evidence:** 716 `image_bvh*` instructions in 64 programs; approximations
  for watertightness, NaN/Inf, box16, instance nodes, return modes. See `09`
  §2.5.
- **Change:** watertight ray-triangle, exact NaN/Inf behaviour, box16, instance
  transforms, all return modes; CPU brute-force reference.
- **Test/gate:** random-ray differential vs brute force (hit t, primitive,
  barycentrics) on real BVHs; shadow/GI image comparison.
- **Payoff:** RT shadows/GI correctness.

### 3.2 Performance (P)

#### P1 — Mesh direct path

- **Evidence:** 9,282 MS, 0 direct; per-instruction refused for non-uniform
  `s_barrier`; per-lane refused for `EXP` (9,103). See `10` §3.
- **Change:** barrier-uniformity proof + wave rendezvous; map every mesh `exp`
  target (POS/PRIM/PARAM, `VM`/`COMPR`); test one program per target.
- **Test/gate:** MS direct coverage > 0 and rising; a mesh frame renders with
  no skipped draws; code size per program falls.
- **Payoff:** the largest single code-size and performance win.

#### P2 — Per-lane instruction coverage

- **Evidence:** CS refusals: `V_CVT_F16_F32` 718, `IMAGE_SAMPLE_L` 374,
  `IMAGE_LOAD` 308, `IMAGE_SAMPLE_LZ` 154, `BUFFER_ATOMIC_ADD` 91,
  `IMAGE_STORE` 75, `IMAGE_LOAD_MIP` 37, `IMAGE_GATHER4_LZ` 26,
  `DS_ADD_RTN_U32` 25, `V_PK_MUL_F16` 24, `DS_WRXCHG_RTN_B32` 22,
  `DS_OR_B32` 18; `IMAGE_BVH*` 64, `IMAGE_BVH64*` 24. See `10` §4 W3.
- **Change:** implement each in the direct lowering; keep the EXEC path as
  fallback.
- **Test/gate:** per-instruction GPU tests; direct CS coverage rises from 579.
- **Payoff:** smaller code, faster compute, less heap pressure — **not frame
  time.** The one public 7900 XTX measurement of instruction-level lowering
  (`07` §7.3) found wave size, FMA, reciprocal, raw-picked-buffer and
  barrier-elision changes worth "nothing to 0.1 ms each", and exact RDNA
  float rules 0.8 ms. Justify P2 by coverage and code size only.

#### P3 — Code-size and huge-program budget

- **Evidence:** 10.1 GB HLSL; one 88,863-instruction CS → 15.3 MB DXIL, 81.5 s;
  512 MB driver wall. See `10` §3, §4 W6.
- **Change:** split at ~12,500 instructions; `-O1`/`-O0` size tradeoff; strip
  dead code; cache DXIL and driver blobs; background huge builds; never compile
  on a title thread; the launch preparation honours the same DXIL cap instead of
  clearing it.
- **Test/gate:** largest program under a size cap; no title-thread compile over
  100 ms; no over-cap program compiled by preparation; total bound code under
  400 MB at world load.
- **Payoff:** removes the hard device-removal wall.

#### P4 — Shader-heap instrumentation

- **Evidence:** NVIDIA 512 MB heap; 436 MB at world load; removal at 439–449 MB.
  See `07` §4, `10` §4 W6.
- **Change:** log the sum of `GetCachedBlob` for bound pipelines per submission;
  identify the top 20; release unused pipelines; budget per list.
- **Test/gate:** the metric is visible in every run; the world load stays under
  400 MB on a 32-lane GPU.
- **Payoff:** stability on NVIDIA.

#### P5 — Compilation scheduling

- **Evidence:** DXC 0.6 s median, 50–160 s for large MS, 81.5 s for the largest
  CS; console watchdogs kill on stalls. Single programs have measured 457 s,
  951 s and 8,586 s in the driver. See `05` §4.2, `10` §3.
- **Evidence, preparation pass:** it runs before title code and is currently
  unbounded. The graphics workers key their pipeline library to the literal
  `"default"` (`ADAPTER` is set only in `real::init`), so the title never reads
  it; N workers each serialize a partial generation to the same directory;
  graphics refuses blobs under 4 KiB, which is every AMD reference; and launch
  preparation clears the DXIL cap. Recorded sets reach ~82k pipelines.
- **Change:** AOT translate the pack; prebuild pipelines; stand-in PSOs; disk
  caches; warm the cache before world entry. Before scheduling: a preparation
  pass must be warm (same adapter identity, one library writer, every disk blob
  handed back) and bounded (cap honoured, wall-clock budget, recency or
  start-up prefix). Only then add the ordered manifest and the warm-start
  schedule.
- **Test/gate:** no watchdog kill during world load; p99 compile stall < 100 ms
  after the first world frame; a second preparation pass reports
  `driver blobs: N from disk` with N == made, finishes inside its budget, and
  `pso-library/` holds only the adapter-keyed directory.
- **Payoff:** playability. The prep pass is the difference between a launch and
  a multi-hour wait; the cache half depends only on H1, not on the whole
  scheduling design.

#### P6 — Command and barrier batching

- **Evidence:** 20–28% frame-time win from batching indirect clamps and
  transitions; passes are serialization-bound. See `05` §4.1.
- **Change:** batch indirect arguments, reduce transitions, keep home states,
  split lists only at real waits.
- **Test/gate:** frame-time improvement on a captured scene; no state errors
  under the debug layer.
- **Payoff:** the cheapest frame-time win.

#### P7 — Residency and dirty tracking

- **Evidence:** imported system memory is 25–280× slower for first-touch/
  random; full mirroring fails without write marks; 36.8 GiB readbacks and
  113 s waits in the measured attempt. See `03`, `05`.
- **Change:** per-page state; VRAM cache for GPU-written/reused pages; write
  marks from translated shaders; upload/download deltas at guest fences; never
  mirror the whole pool.
- **Test/gate:** cross-domain bytes/frame measured; frame time improves on a
  residency-bound scene; no stale-page device removal over 30 min.
- **Payoff:** performance on first-touch-bound passes.

#### P8 — Async readback and present

- **Evidence:** 12–89 ms GPU idle and up to 117 ms thread wait from per-Map
  drains. See `05` §4.5.
- **Change:** private copy queue, one frame of latency, no drain at Map.
- **Test/gate:** no per-frame drain in the profile; frame pacing stable.
- **Payoff:** removes a large stall class.

### 3.3 RT data contracts (R)

#### R1 — Instance/material metadata parity

- **Evidence:** hit shader reads instance desc +52 (24-bit), material record
  `word0 >> 22`; a two-frame ring; 9/10 launches dark; parity slip hypothesis.
  See `09` §2.2, `10` §4 W5.
- **Change:** preserve instance/geometry user data byte-for-byte; assert TLAS
  generation == instance-table generation == material stamp at every RT
  dispatch; never renumber primitives/instances.
- **Test/gate:** assertion fires on a deliberately desynchronised ring; real
  frame's bounce light matches a reference.
- **Payoff:** fixes the dark-bounce-light class.

#### R2 — 40-bit AS address discipline

- **Evidence:** `XboxBvhBuilder` rejects >2^40; high-entropy VA placed
  allocations near 2 TiB. See `09` §2.4, `10` §4 W5.
- **Change:** link without high-entropy VA; cap write-watched/GPU-view
  reservations below 2^40; guard `MEM_TOP_DOWN`; log any fallback.
- **Test/gate:** no `40b of address set` in a 30-minute run; a synthetic
  allocation above the ceiling is refused loudly.
- **Payoff:** removes an RT-only crash.

#### R3 — TLAS/BLAS layout and builder

- **Evidence:** console node layout (root @ +0x30, instance type 6, 128 B,
  transform at +64); title's `XboxBvhBuilder` can be run. See `09` §2.5.
- **Change:** build in the console layout; run the title's builder or a
  compatible one; verify instance nodes and transforms.
- **Test/gate:** CPU brute-force traversal of the built BVH; instance
  transform tests; rehydrated BVH loads.
- **Payoff:** correct RT geometry.

#### R4 — RT differential harness

- **Change:** capture TLAS + tables for one frame; replay with a one-frame
  delay; compare pixels and hit data; assert metadata.
- **Test/gate:** the harness detects a deliberately introduced parity slip.
- **Payoff:** makes R1/R3 testable.

### 3.4 Host and platform (H)

#### H1 — Rebase and port upstream

- **Evidence:** worktree 425 behind `origin/main`; 304 unique commits after
  `git cherry`; the merge conflicts on 47 files / 588 hunks. Upstream already has quad-ballot (#2872),
  wave64 fail-closed (#2964), group barriers (`2ca91276`), geometry `s_setpc`
  (#1873), huge-program + direct-DXIL default (#1809, `afec444f`) and
  `scripts/coverage_gate.py`. See `12` T-001.
- **Change:** reconcile each unique commit as already-fixed / partial / open,
  then merge `origin/main` and resolve by subsystem, or rebase the survivors in
  topic groups. Do not rebase blind: it conflicts on the first of 304 commits.
- **Test/gate:** the full corpus gate and the stability gate pass on the merged
  tree.
- **Payoff:** avoids reimplementing work upstream already landed.

#### H2 — Driver heap budget

- **Change:** per-submission code accounting, release policy, split policy.
  (Overlaps P3/P4.)
- **Test/gate:** the budget metric is enforced in CI on a captured run.

#### H3 — VRAM/capacity tiers

- **Change:** the 24 GB tier for iteration 1 — eviction, generations, 1 GiB
  headroom. The 8/12/16 GB policies stay in the table but are not gates
  (`12` §11).
- **Test/gate:** the world loads on the 7900 XTX without OOM; a bound page is
  never evicted.

#### H4 — Texture tiling, detile, BCPack

- **Change:** complete the swizzle modes used by the title; BCPack BC2 and the
  hardware shuffle; DirectStorage scatter into frames.
- **Test/gate:** byte-identical detile/BCPack tests; no black textures.

#### H5 — Present and frame pacing

- **Change:** frame clock, tokens, no drain, stable pacing.
- **Test/gate:** frame-time histogram; no judder.

#### H6 — Guest budget reporting and profiles

- **Evidence:** the title derives its `resource-cache` ceiling from reported
  VRAM (3 GB base × slider, 80-entry threshold table), evicts only on demand,
  and stalls 1.6–1.7 s at 100%; Series S ships Low streaming, Low BVH, Low hair
  budget, `MipBias -1.5`, zero vehicle HD at 720p. See `03` §1.6, `08`
  Q14/Q19, `ADDENDUM-2026-11-28.md` A1/A3/A7.
- **Change:** synthetic budget probe; report a derived budget (profile default,
  host headroom − 1 GiB) and a physical/virtual split; adapt the profile from
  headroom and `XSystemGetDeviceType`; log every query and applied tier.
- **Test/gate:** V8; the ceiling follows the report; an S profile is selected
  below 12 GiB; 1 GiB headroom survives a 24 GiB report.
- **Payoff:** stops guest over-commit before residency work starts.

### 3.5 Verification (V)

#### V1 — Corpus gate

- `xcl shaders <pack> --recomp`: 100% baseline translation, 0 errors, and a
  checked-in summary of per-stage counts and unsupported forms.
- Fail the gate if any program regresses.

#### V2 — Instruction differential

- Every instruction family has a GPU test against a reference (assembler +
  reference interpreter or hand-computed).
- New instruction support lands with its test.

#### V3 — Program differential

- Captured inputs → translated vs reference interpreter; compare every output
  lane and memory word.
- Run on a sample of each stage, including helper-lane and wave64 cases.

#### V4 — RT differential

- Random rays vs brute force; hit t/primitive/barycentrics; instance
  transforms; metadata assertions.

#### V5 — Frame capture/replay

- Capture a frame's command lists, replay standalone, compare pixels; detect
  regressions per pass.

#### V6 — Stability soak

- 30–60 minutes of world; no device removal, no watchdog, memory bounded.

#### V7 — Performance gates

- Frame time on a fixed capture; shader code MB per submission; compile p99;
  cross-domain bytes/frame.
- Preparation: wall time, time to the first presented frame, driver blobs
  reused (`from disk / made`), `.plib` hits, and any budget remainder. A cold
  preparation cache is reported, never averaged into a warm result.

#### V8 — Guest budget adherence

- The guest's ceiling never exceeds `host_headroom - 1 GiB`; the ceiling follows
  the reported budget monotonically; evict stall p99 < 100 ms on a fixed capture
  at the 33.3 ms interval.
- Sabotage: report host capacity, or freeze the ceiling high; the gate fails.

#### V9 — Upscaler input fidelity

- On a fixed capture, compare depth, normal, motion and jitter buffers against a
  reference before comparing the presented frame.
- Sabotage set: 4 GiB boundary flip, one-frame jitter shift, dropped helper
  lanes. Each must fail.

---

## 4. Phases and exit criteria

| Phase | Scope | Exit gate |
|---|---|---|
| 0 | T-001, T-002, harness (T-003..T-012) | V1 + V6 pass on the merged tree; T-003 and T-025 have recorded their **own** numbers, replacing the stale baseline |
| 1 | C1–C4, R1–R2 | PS differential: **≥95%** of sampled PS programs match within ULP tolerance; **0** `40b of address set` in a 30-minute run |
| 2 | P1, C6, C8 | MS direct **≥25%** of 9,282 (≥2,321); lane-mask analysed **≥60%** of 26,698 (≥16,019); **0** barrier hangs in a 60 s soak |
| 3 | P2, C5, C7, C9 | CS direct **≥80%** of 2,689 (≥2,151); **100%** of cross-lane synthetic tests pass; RT differential **0** mismatches |
| 4 | P7, P8, H3, H4, H6 | residency-bound scene **≥20%** faster; **0** stale-page removals in 30 min; the 24 GB tier loads; V8 green |
| 5 | P3, P5, P6, H5, V9 | **≥30 fps** at 1080p; p99 stall **<100 ms** after the first world frame; V9 green |

**These numbers are provisional.** T-003 and T-025 replace them with targets
derived from the re-measured baseline. The rule they must keep: a gate is a
number, never "rising" or "improving" — `14` §6 is explicit about this.

Phases may overlap only when their gates are independent. A phase does not
close on “it looks better”; it closes on its gate.

T-076 is a cache-correctness defect inside P5, not new scheduling: it depends
only on H1, so it may run beside the phase-0 harness work and does not wait for
phase 5. T-077 (the pass's cap, budget and recency) follows T-054 and T-076.

---

## 5. Rules for every change

1. **Name the work item.** Commit/PR: `C3: compute 64-bit address before
   window select`. No ID, no merge.
2. **Name the gate.** Which V gate moves, and by how much.
3. **Add the test with the change.** A correctness fix without a differential
   is not done.
4. **No orphan refactors.** A refactor must be required by a work item and
   must not change output.
5. **No silent fallbacks.** An unsupported instruction is a logged, counted
   comment, never a plausible-looking wrong value.
6. **No game data in the repo.** Tests use synthetic fixtures or the user's
   own files via environment variables.
7. **Measure before and after.** The metric is in the PR description.
8. **Keep the corpus gate green.** A change that lowers coverage is reverted
   or fixed in the same PR.

---

## 6. Metrics to track per run

| Metric | Where | Target |
|---|---|---|
| Programs translated / total | `report.json` / V1 | 26,698 / 26,698 |
| Direct-path programs by stage | `--direct` | MS ≥2,321; CS ≥2,151 |
| Lane-mask analysed | `--direct` | ≥16,019 (60%) |
| Unsupported forms by mnemonic | `--direct` | 0 forms that change the image |
| Generated HLSL MB | `--recomp` | ≤5,000 (from 10,099) |
| Largest DXIL / compile ms | `--recomp`, logs | ≤8 MB DXIL; ≤10 s |
| Shader code MB bound per submission | instrumentation (deferred, `12` §11) | reported, not gated |
| Frame time p50/p99 | capture | 33 ms / <100 ms |
| Evict stall p99 / guest ceiling | profile (`strmem`-style) | <100 ms; ceiling ≤ headroom − 1 GiB |
| Reported profile / applied tiers | log | S below 12 GiB; diff emitted |
| Cross-domain bytes/frame | profile | <50 MB |
| Device removals / watchdog kills | soak | 0 |
| VRAM / commit peak | activity log | within the 24 GB tier |
| RT metadata assertion failures | new harness | 0 |

---

## 7. Risk register

| Risk | Impact | Mitigation |
|---|---|---|
| Driver shader-code heap (512 MB) | device removal on NVIDIA only | P4 budget/release, deferred (`12` §11); not an AMD risk |
| Watchdog vs compile latency | process kill | P5 AOT/background |
| Preparation pass cold and unbounded | multi-hour launch before any title code | T-076 warm cache, T-077 cap/budget/recency, V7 hit-rate gate |
| 40-bit AS addresses | RT crash | R2 |
| Helper-lane edge cases | visible artifacts | C1 + V2/V3 |
| Metadata parity | dark RT | R1/R4 |
| VRAM capacity | OOM | H3/P7 |
| Budget misreport | guest sizes cache for host capacity; evict stalls, OOM | H6/V8, 1 GiB headroom cap |
| Rebase conflicts | lost work | H1, one integration owner |
| Anti-tamper/encryption | blocked titles | out of scope, documented |
| vkd3d-proton 3.1.0 compute-pipeline crash | device loss at pipeline creation | pin ≥3.2.0; record the exact version in every measurement (`07` §7.6) |
| Best public 7900 XTX result is 15–22 fps | the ≥30 fps DoD is unreachable by lowering work | attack submission serialisation (P5/P6); re-baseline before phase 5 |

---

## 8. Work-item template

```
ID: C3
Title: 64-bit carry across 4 GiB windows
Evidence: 09 §1.6; 10 §2 (1,448 programs, 31,225 instructions)
Change: compute full address before window select in smem/mubuf/atomic/flat
Test: synthetic boundary load/store/atomic; program differential
Gate: V2/V3; no wrong reads at ±4 bytes
Metric: failing cases 0
Risk: window selection in geometry prefetch
Status: open
```

---

## 9. Where the evidence lives

| Topic | File |
|---|---|
| Platform, PE, OS, libraries | `01-executable-and-platform.md` |
| D3D12.X device, lists, descriptors, roots | `02-graphics-and-d3d12x.md` |
| Unified memory, duplication analysis | `03-unified-memory.md` |
| ISA, containers, compute/mesh/GS/RT | `04-shaders-and-compute.md` |
| Measured bottlenecks | `05-performance.md` |
| Architecture proposal | `06-architecture-proposal.md` |
| Prior art, current status | `07-prior-art.md` |
| Open questions/experiments | `08-open-questions.md` |
| Shader/RT correctness taxonomy | `09-shader-and-rt-correctness.md` |
| Corpus measurements and work items | `10-getting-the-last-5-percent.md` |
| Per-program feature data | `tools/features.tsv.gz` |
| Scanner source | `tools/feature_scan.rs` |

---

## 10. Definition of done (project)

1. A retail title boots, loads the world, and runs 30 minutes with **0 device
   removals** and **0 watchdog kills** on the 7900 XTX.
2. **100%** of its shader programs translate; **0** unsupported forms that
   affect the image.
3. RT shadows/GI and material composition match the reference within the
   agreed tolerance — **or the clause is withdrawn with a reason**, because
   there is no console capture to compare against (`14` §5).
4. **≥30 fps at 1080p** on the 7900 XTX (RADV + vkd3d-proton); **no stall
   >100 ms** after the first world frame. Calibration: the best public 7900 XTX
   result on this title is **46–65 ms (15–22 fps) at 1440p**
   (`trustno1-coder/VIctory-NVIDIA`, `docs/findings.md`), where the submitting
   thread — not the GPU — was the wall. This target is **above the public state
   of the art on the same card** and is reachable only by attacking submission
   serialisation; P1/P2/P3 will not get there alone.
5. All RT addresses **<2^40**; VRAM within the 24 GB tier and guest ceiling
   ≤ headroom − 1 GiB. One 30-minute run uses the Series S profile and passes
   V8; V9 is green. The 400 MB shader code budget is an NVIDIA-tier gate
   (`12` §11), not an iteration-1 gate.
6. Every work item in this file is either **done with a gate** or **explicitly
   withdrawn with a reason**.

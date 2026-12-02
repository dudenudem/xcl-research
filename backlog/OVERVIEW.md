# XCL backlog overview (sanitized snapshot)

Plan generated 2026-11-28 · data exported 2026-12-02 · notes through 2026-12-01 · source `11-implementation-plan.md` · 155 tasks.

The full per-task data (spec, dated notes, tests, files, gate, result) is in `backlog.sanitized.json`. This overview is the reading map.

Titles and specs are the original task statements; the dated notes carry later
corrections (e.g., T-191's title names a present-path hypothesis the diagnosis
disproved - the real cause was a RADV page fault in a cold compute PSO build).

## By status

| Status | Tasks |
|---|---|
| review | 4 |
| todo | 48 |
| blocked | 3 |
| deferred | 2 |
| cancelled | 2 |
| done | 96 |

## By initiative

| Initiative | Name | Total | Done | Open |
|---|---|---|---|---|
| I0 | Foundation & Harness | 69 | 39 | 30 |
| I1 | Pixel Semantics | 12 | 12 | 0 |
| I2 | Memory & Residency | 14 | 10 | 4 |
| I3 | Mesh & Divergence | 9 | 7 | 2 |
| I4 | Compute & Direct Path | 5 | 5 | 0 |
| I5 | RT Correctness | 6 | 4 | 2 |
| I6 | Performance & Stability | 31 | 13 | 18 |
| I7 | Streaming & Formats | 9 | 6 | 3 |

## Open work

### Review (4)

| ID | Title | Lane | Initiative | Gate |
|---|---|---|---|---|
| T-114 | Build vkd3d-proton master with dxil-spirv >= 4096eb8d and test the world crash | stability | I6 | V6 |
| T-128 | Prep micro-benchmark: fixed slice, thread scaling, find the serial bottleneck | preparation | I6 | V6,V7 |
| T-168 | Netoff: ConnectEx BOOL contract, trampoline, getnameinfo ordinal 131→132 | runtime | I0 | V1,V6 |
| T-191 | Title exits status 3 at the first present (present path / SetDisplaySurface1) | runtime | I0 | V1,V6 |

### Todo (48)

| ID | Title | Lane | Initiative | Gate |
|---|---|---|---|---|
| T-006 | Soak harness: 30-60 min stability run | verification | I0 | V6 |
| T-007 | Frame capture/replay and per-pass pixel diff | verification | I0 | V5 |
| T-010 | Leak and refcount detector | verification | I0 | V6 |
| T-011 | Fault-injection harness | verification | I0 | V6 |
| T-034 | Async readback on a private queue | host | I2 | V6,V7 |
| T-036 | Page-store and heap leak audit | memory | I2 | V6 |
| T-042 | Mesh EXP target mapping | shader-core | I3 | V2,V3 |
| T-044 | Mesh direct-path tests and corpus gate | verification | I3 | V3,V5 |
| T-064 | RT differential harness integration | verification | I5 | V4 |
| T-070 | Command and barrier batching | host | I6 | V5,V7 |
| T-075 | Performance and leak regression gate | verification | I6 | V6,V7 |
| T-077 | Bounded, resumable preparation | host | I6 | V6,V7 |
| T-091 | Device-profile adaptation from headroom | host | I2 | V5,V8 |
| T-108 | Residency: publish and gate from a live run, p99 via StallKind | memory | I2 | V7,V8 |
| T-110 | Route DirectStorage frame-list destinations through frame_list::write | streaming | I7 | V3,V6 |
| T-119 | Cache hit/miss accounting with a miss-reason taxonomy | preparation | I6 | V6,V7 |
| T-121 | Preparation throughput parity with upstream | preparation | I6 | V6,V7 |
| T-134 | Adopt #2798/#2799: sparse placement waits for tiles and GPU-only buffers land in windows | streaming | I7 | V2,V6 |
| T-136 | Adopt #3076: command lists apply the quad sample mask | formats | I7 | V2,V3 |
| T-137 | Adopt #3232 thread sampler or retire T-128's ad-hoc sampler | verification | I0 | V6 |
| T-139 | Load-time page-watch cost: GetWriteWatch scans 2 GB per 2 s window | performance | I6 | V6,V7 |
| T-140 | Texture-select scan: 1.2M visits and 0 matches per look window | performance | I6 | V6,V7 |
| T-141 | World load stalls in a yield loop for ~3 min, then the title dies silently | stability | I6 | V6,V7 |
| T-143 | Runtime pipeline creation costs ~300 ms even on a prepared blob | performance | I6 | V6,V7 |
| T-144 | Skipped dispatches: pipeline with no translated console shader (0x0) | stability | I6 | V2,V6 |
| T-145 | Full backlog review against upstream (every open task, one table) | integration | I0 | V1 |
| T-147 | Triage the fork's open issues against the backlog | triage | I0 | V1 |
| T-148 | Audio coverage: XAudio2/XMA path has no task or test | audio | I5 | V2,V6 |
| T-149 | Define 'playable': acceptance criteria and gate for the retail title | product | I0 | V1,V6 |
| T-151 | Prepared driver blob for the 996 KB compute PSO hangs vkd3d at the menu (record 9eb0518a) | integration | I0 | V1 |
| T-165 | Feature toggles and the stability/performance/memory matrix | integration | I0 | V1,V6 |
| T-166 | Bound the graphics/mesh preparation worker memory | integration | I0 | V1,V6 |
| T-167 | Keep the Wine/vkd3d notes current | integration | I0 | V1,V6 |
| T-170 | Port upstream's destroyed-resource view nulling and the kernelx lazy-scatter change | runtime | I0 | V1,V6 |
| T-171 | Isolate the pipeline-preparation hang at record 22,875 on the master build | runtime | I0 | V1,V6 |
| T-173 | Keep the edge-case and risk register current | integration | I0 | V1,V6 |
| T-174 | Mark preparation stages in the log | runtime | I0 | V1,V6 |
| T-175 | Upstream the preparation memory bound as a stacked feature PR | integration | I0 | V1,V6 |
| T-178 | Evaluate class-based memory placement on the Linux stack (Nova reference) | runtime | I0 | V1,V6 |
| T-179 | Timeline-correct page mappings for sparse and the page store | runtime | I0 | V1,V6 |
| T-180 | Per-target pixel probes and draw/dispatch markers in the run report | runtime | I0 | V1,V6 |
| T-182 | Full-corpus warm-cache verification run, default workers | runtime | I0 | V1,V6 |
| T-183 | Guard the zero-exit budget path and cover the failed-with-summary completion | runtime | I0 | V1,V6 |
| T-184 | Scope the netoff ordinal table per host and test the ConnectEx trampoline | runtime | I0 | V1,V6 |
| T-187 | Assess and bound the fork's Windows/NVIDIA regressions | integration | I0 | V1,V6 |
| T-188 | Evaluate the xcl-linux next vkd3d patch series on our build | runtime | I0 | V1,V6 |
| T-189 | Trace prep and title memory with the vkd3d memory log | runtime | I0 | V1,V6 |
| T-190 | Title phase exceeds the 40G run scope during world load | runtime | I0 | V1,V6 |

### Blocked (3)

| ID | Title | Lane | Initiative | Gate |
|---|---|---|---|---|
| T-093 | Synthetic memory-budget probe (Q19) | verification | I0 | V8 |
| T-102 | World load crashes with heap corruption after the world renders | stability | I6 | V6, V7 |
| T-146 | Complete unattended run into the world (no human input) on the vkd3d master build | stability | I6 | V6,V7 |

### Deferred (2)

| ID | Title | Lane | Initiative | Gate |
|---|---|---|---|---|
| T-071 | Shader-heap budget instrumentation | host | I6 | V7 |
| T-074 | Shader-heap release policy | host | I6 | V6,V7 |

## Done (compact)

**I0 — Foundation & Harness** (39)

- T-001 — Bring xcl-main-amd-linux up to origin/main (reconcile, integrate, verify)
- T-002 — Split recomp/emit.rs by instruction family (no output change)
- T-003 — Corpus gate: adopt and extend the existing gate
- T-004 — Instruction differential harness
- T-005 — Program differential harness (translated vs interpreter)
- T-008 — Metrics dashboard: frame time, code MB, compile p99, cross-domain bytes
- T-009 — CI wiring: per-PR corpus subset, nightly full corpus, weekly soak
- T-012 — RT differential harness skeleton
- T-094 — Rebase onto origin/main and port the Linux stack (investigate, then integrate)
- T-095 — Integrate the Linux stack into the rebased main line
- T-098 — Restore main's test-facing HLE helpers on the HLE-only port
- T-099 — Port main's GPU-view reservation pairing in kernelx (VirtualAlloc -> Uma::view_reserve)
- T-103 — Arena stores read back as zeros under wine/vkd3d (pre-existing)
- T-104 — Sync with origin/main after the d3d12x module-graph divergence
- T-105 — Upstream convergence: frontload the sync, re-derive, re-validate
- T-106 — Update the RT harness to upstream's BVH triangle-return mode
- T-113 — T-106 nits: CPU ray-validity test and fold the duplicate mode-0 probe
- T-115 — Feature trace: what the retail title actually uses
- T-138 — Sync upstream 1bd9cee1..5b0d5fa3 (25 commits: multi-wave barrier, depth twins, GPU awake, RAM cap)
- T-142 — Synthetic A presses do not reach the title (GameInput scripted input)
- T-150 — Sync upstream 5b0d5fa3..53e85fb1 (15 commits: compact DXIL for giant shaders, SSA fixes, stand-in dedupe)
- T-152 — Feature profile: wire draw/dispatch shader-family attribution and skip reasons (live fields empty)
- T-154 — Preparation diagnostics: forward a failed worker's stderr instead of only exit code 2
- T-155 — Do not record capture/target dumps during preparation (crash correlation, 20 workers)
- T-156 — Audit and port the upstream fixes the T-095 port reverted beyond the AS-slot MS
- T-157 — 3.1.0 graphics preparation fails: 4 workers die in ~700 KB graphics PSO compiles, title exits 0x2
- T-158 — Capture: restore b85c3161 operation-recording call sites (frame.jsonl) lost in T-095
- T-159 — Sync upstream 53e85fb1..d52ff48c (116 commits: DXIL IR cuts, split-wave64 mesh, cache-hit/commit-aware compiles, empty-B
- T-160 — Verify no run path gives the title or XCL network access (bwrap --unshare-net + XCL_NETWORK=0)
- T-162 — Network isolation hardening: prep-bench outside bwrap, netoff Winsock gaps, /sys and /run exposure
- T-163 — Sync upstream d52ff48c..9dfbe3ea (8 commits: kernelx free-physical-pages lazy unmark, VFS lazy file pages, SMEM offset u
- T-164 — Audit the wineserver view lookup for the title's mapping count
- T-169 — Late release: hold the pipeline at the title's release points
- T-172 — Root-cause mesh pipeline creation memory (beyond worker generation)
- T-176 — Make preparation progress cumulative and monotonic
- T-177 — Fix mesh review findings: edge flags, 32-row limit, DXIL dword, 0xd gate
- T-181 — Fix the T-172 follow-up review findings
- T-185 — Restore the RT/sparse wiring the Linux port dropped (black world)
- T-186 — Investigate dropped copies to non-UMA destinations

**I1 — Pixel Semantics** (12)

- T-020 — Helper lanes and WQM
- T-021 — FMA, CLAMP, OMOD and DX9 multiply
- T-022 — Cube arrays and array slices
- T-023 — Cross-lane semantics: readlane/readfirst/DPP/swizzle/permlane
- T-024 — PS interpolation and derivatives
- T-025 — Publish the ranked PS failure list on the merged tree
- T-026 — Fix the ranked failures from T-025
- T-092 — Upscaler input fidelity gate (depth/normal/motion/jitter)
- T-096 — Restore the stack's direct MS/GS lowering on main
- T-097 — Keep v_fma_f32 fused and make the DXIL cache key cover compiler flags
- T-126 — Port PR #3455: PS carry ballot reads its quad lane by lane, not through quadOp
- T-153 — Restore upstream 70f91859: a console MS in the AS slot is translated as mesh (fixes preparation failure and 25,479 runti

**I2 — Memory & Residency** (10)

- T-030 — 64-bit carry across 4 GiB windows
- T-031 — Page-state and dirty-tracking contract
- T-032 — Write marks emitted by translated shaders
- T-033 — VRAM tier: 24 GB eviction and headroom
- T-035 — Residency and guest-budget metrics and gate
- T-090 — Report a controlled guest memory budget
- T-109 — Residency gate consistency: tier ceiling, one implementation, Python tests, metrics diff
- T-111 — Drive the page store and VRAM tier from the dispatcher
- T-135 — Adopt #3096/#3097: heap-window shaders reach 16 slots, GPU-view memory maps into windows
- T-161 — Profile and bound preparation worker memory (13+ GB per worker)

**I3 — Mesh & Divergence** (7)

- T-040 — Barrier-uniformity analysis
- T-041 — Mesh wave rendezvous for multi-wave groups
- T-043 — Lane-mask analysis: M subset EXEC, ff1/bcnt/mbcnt
- T-116 — Phase-boundary barrier classifier for AS/MS/GS
- T-117 — Correct multi-wave group-barrier lowering for provable MS/GS
- T-118 — Mesh output cap and cull flags in the HLSL path
- T-124 — Direct wave64 graphics: writelane spill and lane 32-63 reads

**I4 — Compute & Direct Path** (5)

- T-050 — Direct f16/SDWA lowering
- T-051 — Direct image load/sample/store (LOD, mip, gather, A16/D16)
- T-052 — Direct buffer/DS atomics with return values
- T-053 — Indirect control flow: remaining setpc/swappc patterns
- T-054 — Huge-program split and compile budget

**I5 — RT Correctness** (4)

- T-060 — RT metadata parity assertions
- T-061 — 40-bit AS address discipline
- T-062 — TLAS/BLAS console layout and builder integration
- T-063 — BVH traversal semantics

**I6 — Performance & Stability** (13)

- T-072 — Compile scheduling: AOT, background, caches
- T-073 — Present and frame pacing
- T-076 — Preparation cache correctness: one library writer, blob reuse
- T-100 — Preparation stalls at 22,376/26,503 records
- T-101 — Route driver-faulting direct-compute records to the HLSL path at runtime
- T-107 — Resolve the XCL frame in the d3d12core world crash and capture the 260-byte RTS0
- T-122 — Measure upstream's shader preparation on this machine
- T-123 — Warm key: exclude diagnostic and runtime knobs, keep only semantic inputs
- T-125 — Restore the used-only preparation default lost in the T-095 port
- T-129 — Sync upstream's shader-cache architecture (0fe06eb0..1bd9cee1, 14 commits)
- T-130 — Migrate our fork's v1 cache receipts (legacy ids) instead of failing closed
- T-131 — Port PR #3442: startup preparation builds a split program's whole, not its chain
- T-132 — Tester smoke and the used-only preparation confirmation

**I7 — Streaming & Formats** (6)

- T-080 — BCPack BC2 and hardware shuffle
- T-081 — Texture tiling and detile coverage
- T-082 — DirectStorage scatter into frame lists
- T-083 — Format coverage: depth planes, sRGB/UINT/typeless
- T-112 — Harden frame_list: bounded arena, one-pass index, fail-closed writes
- T-133 — Adopt #3290: depth UAV twins on by default, stencil twins copied with the plane

## Cancelled

- T-120 — Startup phase profile: where the preparation time goes
- T-127 — Tester iteration time: cold, used-only and per-change cycles

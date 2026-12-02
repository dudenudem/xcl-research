# 10 — Getting the last 5%: measurements and work items

Corpus: the retail dump at `$WORK/$GAME_DUMP`, `shaders.rpf`
(392.6 MB, 26,503 records), scanned with XCL's own parser and recompiler on
2026-11-28. Title build `1.0.2.1`, Series X|S GDK. Read-only; the title was not
modified.

Tools used:

- `xcl shaders <pack> --top 500` — mnemonic histogram, stage counts.
- `xcl shaders <pack> --iface` — stage interfaces, PS interpolation, MS/CS
  threadgroup and wave data.
- `xcl shaders <pack> --recomp` — translate every program, report refusals.
- `xcl shaders <pack> --recomp --example name=…` — per-program disassembly and
  translation result.
- A temporary `feature_scan` bin (source kept in `tools/feature_scan.rs`) that
  decodes every program and records per-program feature flags; raw output
  `features.tsv.gz`.

## 1. The shape of the corpus

| Quantity | Value |
|---|---|
| Shader records | 26,503 |
| Programs (FSSM) | 26,698 |
| RDNA2 instructions | 44,422,713 |
| Distinct mnemonics | 452 |
| PS / MS / CS / VS / GS+ES | 12,101 / 9,282 / 2,689 / 2,236 / 195+195 |
| Baseline translation | 26,698 / 26,698 (100%) |
| Generated HLSL (baseline) | 10,099 MB |
| Detected wave32 | 2,608 |
| World programs translated by VIctory (mesh / VS+PS / CS) | 8,191/8,506 · 10,617/12,346 · 1,643/2,539 **[E?]** |
| RT programs (`image_bvh*`) | 64 (716 instructions) |

The baseline (EXEC-emulation) path translates everything. The "5%" is not a
translation-coverage hole; it is four different things:

1. **Semantic fidelity** — programs compile but can compute a different value.
2. **Fast-path coverage** — the direct-DXIL path applies to only a minority;
   the rest use the larger, slower EXEC-emulation form.
3. **RT data contracts** — traversal is implemented, but the metadata around it
   is title-specific.
4. **Host limits** — driver shader-code heap, GPU address width, VRAM.

## 2. Feature prevalence (programs, n = 26,698)

RT is live on every console: RTGI and reflections are mandatory; Pro adds RT
shadows. The shader count is small but each program gates a visible system and
its denoiser, so the 64 BVH programs are P0 despite 0.24% prevalence. **[E]**

| Feature | Programs | % | Notes |
|---|---:|---:|---|
| `v_mul_legacy_f32` | 24,327 | 91.1 | DX9 `0·x = 0` semantics |
| CLAMP modifier | 24,560 | 92.0 | 743,825 instructions |
| wave64 | 24,036 | 90.0 | 2,608 wave32 |
| `v_cmpx*` | 22,661 | 84.9 | 1.78 M instructions |
| `s_*_saveexec*` | 17,981 | 67.3 | |
| 16-bit cvt/pack | 17,749 | 66.5 | |
| `v_readfirstlane` | 16,963 | 63.5 | 221,978 instructions |
| `v_fma_mix*` | 13,273 | 49.7 | |
| OMOD modifier | 12,452 | 46.6 | 102,225 instructions |
| `s_wqm*` | 10,333 | 38.7 | 9,533 PS (78.8% of PS) |
| `v_mbcnt*` | 10,270 | 38.5 | |
| `v_interp*` | 10,277 | 38.5 | 84.9% of PS |
| `s_barrier` | 9,683 | 36.3 | 9,282 MS + 195 ES + 206 CS |
| `s_and_saveexec_b64` | 15,474 | 58.0 | |
| WQM + `v_cmpx` | 9,176 | 34.4 | the helper-lane hazard set |
| `ds_swizzle` | 6,296 | 23.6 | 50.7% of PS |
| `ds_*` (LDS) | 7,174 | 26.9 | |
| `v_readlane` | 3,050 | 11.4 | |
| `v_permlane*` | 2,293 | 8.6 | |
| cube MIMG (`DIM=3`) | 2,335 | 8.7 | 19,612 instructions |
| `s_getpc/setpc/swappc` | 1,665 | 6.2 | |
| atomics | 1,669 | 6.3 | |
| 64-bit carry | ~1,448 | 5.4 | 31,225 instructions |
| `image_bvh*` | 64 | 0.24 | 716 instructions |
| wave64 + lane hazard | 57 | 0.2 | |

Per stage:

| Stage | Programs | wave64 | WQM | cmpx | readfirst | barrier | BVH | interp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| PS | 12,101 | 90.7% | 78.8% | 82.1% | 42.9% | – | – | 84.9% |
| MS (NGG) | 9,282 | 100% | – | 100% | 100% | 100% | – | – |
| CS | 2,689 | 42.9% | 29.8% | 86.8% | 71.4% | 7.7% | 2.4% | – |
| VS | 2,236 | 100% | – | 49.7% | 25.6% | – | – | – |
| ES/GS | 390 | 100% | – | – | – | 100% | – | – |

**Hard-feature count per program** (0…10): 314 / 1,920 / 2,607 / 2,246 / 4,706 /
4,386 / 4,201 / 2,657 / 3,610 / 50 / 1. The median program has 4–5 of the hard
features. This is not a 5% tail of programs; it is a 5% tail of *forms* spread
through most programs.

## 3. Two translation paths

XCL has two ways to turn a program into DXIL:

1. **EXEC emulation** (baseline): every lane is an HLSL invocation, EXEC is a
   per-lane bool, masks are ballots. Handles every program; larger and slower.
2. **Direct/per-lane DXIL**: removes EXEC where the analysis proves it can;
   smaller and faster.

Measured on this corpus:

| Stage | Programs | Baseline complete | Per-lane ok | Per-instruction ok |
|---|---:|---:|---:|---:|
| CS | 2,689 | 2,689 | 579 | 2,689 |
| MS | 9,282 | 9,282 | **0** | **0** |
| PS/VS/GS | 14,727 | 14,727 | not applicable | not applicable |

- **All 9,282 mesh programs use the baseline path only.** The per-instruction
  form is refused for "non-uniform `s_barrier` in multi-wave mesh shader"; the
  per-lane form is refused for `EXP` (9,103) and other mesh exports. This is the
  single largest performance lever: mesh is 35% of programs and 100% wave64.
- **21,376 of 26,698 programs are not analysed for lane masks** because of
  "a branch on whether any lane of a mask is set, with lanes in EXEC without
  its bit". Only 4,317 are analysed; 3,786 leave no guard.
- For CS where both forms work (579), per-lane DXIL is **14,203 KB** vs
  **9,505 KB** per-instruction — the per-instruction form is smaller, which
  matters for the 512 MB driver heap.
- Total generated HLSL is **10.1 GB**; one program alone
  (`CS_ScreenProbes_ActivateProbes_9083c094`, 88,863 instructions) produces
  **15.3 MB of DXIL** and takes **81.5 s** in DXC.

## 4. The work items

### W1. Mesh fast path: non-uniform barrier and EXP (9,282 programs)

**Evidence.** `MS programs, every refusal: 9282 tried (9282 wave64); per-lane ok
0, per-instruction ok 0`. The per-instruction form refuses every mesh program
for a barrier that is not uniform across the group; the per-lane form refuses
`EXP` in 9,103.

**Root cause.** A console mesh shader can execute `s_barrier` in divergent
control flow; a desktop mesh shader's barrier is group-wide. Lowering it
requires either
(a) proving the barrier is uniform, (b) splitting the group into one-wave
subgroups with an explicit rendezvous in groupshared memory, or (c) refusing
and using the EXEC form.

**What to build.**
1. A barrier-uniformity analysis over the structured CFG: if every path from
   the entry to the barrier has the same wave set, keep the barrier.
2. For the rest, the wave64 split already has a rendezvous mechanism
   (`xcl_xs`/`xcl_xc` groupshared); extend it to mesh and emit
   `GroupMemoryBarrierWithGroupSync` only where all waves reach it, otherwise a
   wave-level counter + spin.
3. Map every mesh `exp` target: `POS` (0x8/0x9/0xc?), `PRIM` (0x20?), `PARAM`
   (0x21–0x26?), `VM`/`COMPR` variants. The disassembly shows targets
   `0xc, 0xd, 0x14, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26`.
4. Test: one real MS program per target, rendered and compared against a CPU
   reference; a synthetic divergent-barrier case; a multi-wave group.

**Payoff.** Moves 9,282 programs to the direct path; smaller DXIL (the 512 MB
heap), faster compile, less per-frame code. This is worth more than every other
item.

### W2. Lane-mask analysis: the 21,376 (mostly PS/VS/MS)

**Evidence.** `not analysed: {"a branch on whether any lane of a mask is set,
with lanes in EXEC without its bit": 21376, "a scalar read of the SCC of a mask
op…": 2, "indirect jump": 983, "irreducible control flow": 20}`.

**Root cause.** The analysis cannot prove that a branch on "any lane of mask M"
is uniform when EXEC contains lanes outside M. That pattern is exactly how
console compilers implement loops over a subset of lanes (waterfall loops,
per-material binning).

**What to build.**
1. Track the mask algebra: `EXEC`, `VCC`, saved masks, and the relation
   `M ⊆ EXEC` / `M ∩ EXEC = ∅` per block.
2. When a branch tests "any lane of M" and `M ⊆ EXEC`, the branch is wave-wide
   and can be treated as uniform; when not, split the block at the branch and
   keep the guard.
3. Handle `s_ff1`/`s_bcnt1`/`v_mbcnt` as mask operations, not scalars.
4. Test: synthetic loops with `s_andn2` + `s_cbranch_scc1` and real
   `CS_ScreenProbes_*` / `PS_PedTextured_*` programs.

**Payoff.** Converts a large share of PS/VS/MS from EXEC emulation to direct
DXIL; smaller code, fewer ballots, faster frames.

### W3. Per-lane instruction coverage

Top refusals (CS, per-lane): `V_CVT_F16_F32` 718, `IMAGE_SAMPLE_L` 374,
`IMAGE_LOAD` 308, `IMAGE_SAMPLE_LZ` 154, `BUFFER_ATOMIC_ADD` 91, `IMAGE_STORE`
75, `IMAGE_LOAD_MIP` 37, `IMAGE_GATHER4_LZ` 26, `DS_ADD_RTN_U32` 25,
`V_PK_MUL_F16` 24, `DS_WRXCHG_RTN_B32` 22, `DS_OR_B32` 18.

**What to build.** The per-lane (direct) lowering for:
- 16-bit converts and packed f16 (`V_CVT_F16_F32`, `V_PK_MUL_F16`, SDWA forms);
- image load/sample/store with LOD/mip/gather and `A16`/`D16`;
- buffer/DS atomics with return values (`_RTN`) and compare-exchange;
- `VOP3` modifiers on `V_ADD/V_FMAC/V_MUL_LEGACY` (abs/neg/omod/clamp);
- `V_MOVRELS/MOVRELD` with a bounded index;
- `IMAGE_BVH*` (64 programs) and `IMAGE_BVH64*` (24).

**Payoff.** Each item is a small, testable win; together they remove the
remaining CS/PS refusals and shrink the code.

### W4. Semantic fidelity (baseline compiles, value may differ)

| Item | Evidence | Fix |
|---|---|---|
| FMA/modifier precision | `mad`/`mad_nf`/`mul_legacy` emitted explicitly; `-Gis` only in tests on this branch | verify per-instruction; pass `-Gis` where the expression can still be reassociated; include flags in the cache key |
| Helper lanes | WQM 38.7%, WQM+cmpx 34.4%, PS 78.8% | merge the quad-read `ballot_px`/`rla` path; test helper-lane first-lane, derivatives, DPP on primitive edges |
| Cube arrays | 2,335 programs, 19,612 MIMG; `TextureCubeArray` fixed in #149 | test slice > 0, `get_resinfo` depth, cube-array sampling on AMD/NVIDIA |
| 64-bit carry | 1,448 programs, 31,225 instructions | compute the full 64-bit address before selecting the window (#138); test addresses at window boundaries |
| Cross-lane | readfirst 63.5%, `ds_swizzle` 23.6%, `v_permlane` 8.6% | per-lane/wave32/partial-EXEC tests; DPP and `ds_swizzle` on edges |
| Barriers | 9,683 programs | wave-liveness semantics; mesh barrier (W1) |
| BVH | 716 instructions in 64 programs | watertight ray-triangle, NaN/Inf, box16, instance node, return modes; brute-force reference |

### W5. RT data contract (the visible-artifact class)

The traversal is implemented (`bvh_intersect` in the prelude; 24
`image_bvh_intersect_ray` in one shadow-trace program). The failures are around
it:

- The hit shader reads the **instance descriptor** (`+0x34`/`+52` masked to 24
  bits) and a **material table** (a 0x74-byte record; shader ID at
  `word0 >> 22`; a frame stamp). If the layer's instance/geometry user data or
  table parity is wrong, the title stores zero and the bounce light goes dark.
- The tables are a **two-frame ring**; the TLAS build and the resolve must read
  the same half. A parity slip is timing-dependent (9/10 launches dark, more
  often bright when frames are slow).
- `XboxBvhBuilder` rejects `Dest/Source/Scratch` above 2^40; the fix is to keep
  the title's allocations below 2^40 (no high-entropy VA, cap write-watched
  reservations, avoid `MEM_TOP_DOWN`).

**What to build.**
1. A debug mode that, at every RT dispatch, asserts: TLAS generation ==
   instance-table generation == material-table stamp; instance count and
   material IDs match the CPU-side tables.
2. Preserve instance/geometry user data byte-for-byte; never renumber
   primitives or instances.
3. Build the TLAS in the console node layout (root @ +0x30, instance type 6,
   128 B, transform at +64) and test against a CPU brute-force trace.
4. Keep all AS addresses < 2^40 and log any fallback that goes above.

### W6. Host limits

| Limit | Measured | Fix |
|---|---|---|
| NVIDIA shader-code heap | 512 MB; title reaches **436 MB** at world load; device removed at 439–449 MB | code-size budget per submission, release unused pipelines, split large programs, prefer wave64 (AMD), cache blobs, `-O1`/`-O0` size tradeoff |
| Huge programs | one CS: 88,863 instructions, 15.3 MB DXIL, 81.5 s | split at ~12.5k instructions; background; never compile on a title thread |
| GPU address width | 40-bit AS limit | no high-entropy VA; cap reservations; `MEM_TOP_DOWN` guard |
| VRAM | 12–16 GB cards; world needs ~10 GB + code | streamed textures, sparse mips, eviction; keep 1 GiB headroom |
| HLSL volume | 10.1 GB total | per-program cache, `-O0` above 256 KB, disk cache |

### W7. Branch hygiene

This worktree is **425 commits behind `origin/main`** (and 346 ahead with Linux
ports). Upstream already has `-Gis` tests, quad-ballot work, wave64 fail-closed
and mesh/geometry fixes. Before writing new code:

1. Diff `origin/main` against the worktree for `recomp/emit.rs`, `dxc.rs`,
   `lower*.rs`, `mesh_*`.
2. Port the correctness fixes (helper lanes, wave64 rendezvous, mesh
   barrier/EXP) rather than reimplementing them.
3. Keep the Linux port commits; rebase the two Prime picks.

## 5. Priority

| Priority | Item | Why |
|---|---|---|
| P0 | W1 mesh fast path (barrier + EXP) | 9,282 programs, 100% of MS, biggest code-size and perf lever |
| P0 | W4 helper lanes + 4 GiB carry + cube arrays | visible artifacts in the majority of PS |
| P0 | W5 RT parity assertions + 40-bit cap | the dark-bounce-light class; device removal |
| P1 | W2 lane-mask analysis | 21,376 programs; unlocks the direct path |
| P1 | W3 per-lane instruction coverage | CS/PS refusals; code size |
| P1 | W6 shader-heap budget | hard device removal at world load |
| P2 | W4 BVH watertightness / return modes | 64 programs; visual correctness |
| P2 | W7 rebase/port upstream | avoid duplicating fixed work |

## 6. Experiments to run next

1. **Barrier uniformity census**: for every MS program, classify each
   `s_barrier` as uniform / one-wave / multi-wave; measure how many would pass
   a proof.
2. **Mask-branch census**: count the 21,376 by exact pattern (`s_andn2`,
   `s_cbranch_scc1`, `s_ff1`, `v_mbcnt`) and pick the top three.
3. **Helper-lane differential**: run `PS_Octa_60c60b2c` and the `PedTextured`
   family on AMD and NVIDIA, compare against a CPU reference at primitive
   edges.
4. **RT parity harness**: capture one frame's TLAS + instance/material tables,
   replay with a one-frame delay, and check the shader-ID/stamp predicates.
5. **Code-size budget**: per submission, sum `GetCachedBlob` of bound
   pipelines; log the top 20; test releasing unused pipelines.
6. **4 GiB boundary test**: synthetic buffer crossing a window, load/store/
   atomic at ±4 bytes.

## 7. What not to do

- Do not "just disable the watchdog". It hides a real stall; the title's state
  is then wrong.
- Do not mirror the pool to fix RT; the measured cost is worse than the
  problem.
- Do not lower mesh barriers to a plain fence; a multi-wave group will hang or
  read stale LDS.
- Do not renumber instances/primitives to fit a host BVH; the title's material
  IDs are part of the contract.
- Do not chase the 512 MB heap with more VRAM; it is a driver code heap.

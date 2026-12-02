# 04 — Shaders, compute, and the translation pipeline

## 1. What the guest actually ships

Retail titles ship **precompiled GPU programs**, not DXIL. The container has
four layers: **[E?]**

```
DXIL bitcode ("NOBC")
  └─ XDAT   (+0x18; offsets from the program header)
       └─ XBCH v3   (compressed size +8, unpacked +0x10, zlib from +0x18)
            └─ FSSM v0x101
                 ├─ code offset/size u64 at +0xC0/+0xC8 (from +0x10)
                 ├─ stage descriptors from +0x100, stride 0x88
                 │    signature 0x000000C0_0002_AAHH
                 │    HH = PAL stage: 2 ES, 3 GS, 4 VS, 5 PS, 6 CS, 7 MS/NGG
                 │    AA = API stage: 0 VS, 1 PS, 2 GS, 3 CS, 6 MS
                 ├─ constant blocks: s_endpgm | N | N dwords | s_endpgm
                 ├─ PC→source-line table
                 └─ shader name
```

One pack: 26,503 records → **26,698 programs**, **44,422,713 instructions**,
**452 mnemonics**, 0 parse errors. **[E]** Reproducible from
`tools/features.tsv.gz`; per-stage and per-feature counts are in `10` §2.

The code starts with two `v_nop` (VOP3 + literal) that hide an MD5 in their
fields/literals; a vertex shader then calls its **fetch shader** with
`s_swappc_b64 s[4:5], s[4:5]`. **[E?]**

Stage split in this pack: 12,101 PS, 9,282 MS, 2,689 CS, 2,236 VS, 195 GS and
195 ES. The MS share (35%) is why the mesh fast path is the top performance
lever (`10` W1). **[E]**

Adjacent payloads a shim will meet in the same archives:

- `.ttpf` textures with **BCPack** entropy coding and **Gfx10** tile/swizzle
  layouts. Public decoders cover BC1/3/4/5/6H/7; BC2 and the hardware shuffle
  are open (`08` Q13). One project reports all 108,605 chunks across 57
  archives decoding against PS5 blocks. **[E?]**
- `SGD5` shader-effect resources (browsable), `PSIN` binary XML with a schema
  census of 6,710 structs / 1,132 enums, and `XboxBvhBuilder.dll` for GPU BVH
  builds. These are validation corpora, not just modding trivia. **[E?]**

The upscaler is shipped code too: FSR 4 on Series S and PSSR2 on Pro are
pipeline stages with their own shaders/weights. Translation coverage must
include them, and their inputs are depth/normal/motion — see `09` §2.6. **[E]**

## 2. The ISA

Arden is RDNA2 (gfx10.3-class) **plus four gfx10.1 leftovers** that were removed
from gfx10.3: `v_mac_f32` (VOP2 0x1F / VOP3 0x11F), `v_madmk_f32` (0x20),
`v_madak_f32` (0x21), `v_mad_f32` (VOP3 0x141). **[E?]**

Quirks that matter:

- A VALU literal is fetched when **any** SRC0/1/2 field is 255, even one the
  opcode does not use (compilers hide data in `v_nop` this way).
- Wave32 and wave64 both occur; the program does not always declare which.
- EXEC is the per-lane mask; scalar branches (`s_branch`, `s_cbranch_*`,
  `s_setpc`, `s_swappc`) are uniform across the wave.
- LDS is 64 KiB per CU; D3D12 compute exposes 32 KiB of groupshared per group,
  so a translated program may need splitting or scratch emulation.
- DPP, SDWA, `v_permlane*`, `ds_bpermute`, `ds_swizzle` are all cross-lane
  operations that do not map 1:1 to HLSL and need care.

Corpus frequency: `v_mul_legacy_f32` (13.3%, DX9 semantics: `0·x = 0`),
`v_fmac_f32`, `s_waitcnt`, `v_fma_f32`, `v_mov_b32`. **[E?]**

## 3. Execution-model translation

### 3.1 Registers and masks

The working model (five-star, matched against real programs):

- one HLSL invocation = one GPU lane;
- every SGPR/VGPR is a `uint` variable (`s4`, `v7`, `s_vcc`, `s_m0`, `s_exec`);
- EXEC is a per-lane `bool active`;
- a VALU result is `v = select(active, value, v)` when the operation is pure,
  otherwise guarded by `if (active)`;
- a lane mask in SGPRs is a per-lane bool `m_sN`;
- a mask used as an integer is rebuilt with `WaveActiveBallot` /
  `WaveActiveCountBits`, and tested with `lane_bit(lo, hi)`;
- SCC is a bool; carries/shifts/comparisons set it exactly.

The hard part is **mask form analysis**: a register may be a mask on one path
and an integer on another. A two-pass translation records the form each read
assumed and each write left, then propagates it along branches. Without this,
lanes leave EXEC and loops never terminate. **[E?]**

### 3.2 Control flow

- Every branch condition is scalar or a wave-wide reduction, so the whole wave
  follows one path; divergence is only in `active`.
- Two emitters:
  - **structured** (default): natural loops, if/else to post-dominators, entry
    guards for irreducible graphs, copied blocks when arms do not join;
  - **dispatch loop**: `switch (pc)` over basic blocks, exact for any graph but
    slower and larger.
- Measured: the dispatch form costs the driver ~3× the compile time and up to
  7× the memory of the structured form; only ~1 in 900 sampled programs needs
  irreducible-graph handling. **[E?]**
- **Loop guards are mandatory.** A wrong input makes a console loop run until
  the driver removes the device. Caps: 4,096 iterations for VS/PS/GS/MS,
  65,536 for CS; rounds for mesh. Every hit is counted and reported. **[E?]**

### 3.3 Waves and cross-lane

- A wave32 program in a 64-wide host wave runs as two halves; lane reads must be
  half-aware.
- A wave64 program in a 32-wide host wave breaks on `readlane` of lane ≥ 32, a
  lane from an SGPR, and `ds_bpermute`. A hazard scan reports these. **[E?]**
- Mesh shaders assume wave64; DXC does not allow `WaveSize` in a mesh shader,
  so a two-pass compute + passthrough is used. **[E?]**

## 4. Compute shaders

### 4.1 Interface

From the stage descriptor:

- `COMPUTE_PGM_RSRC2` at +0x38: USER_SGPR bits 5:1, TGID_X/Y/Z bits 7/8/9,
  TG_SIZE bit 10, TIDIG_COMP_CNT bits 12:11.
- numthreads at +0x3C/+0x40/+0x44 (matches PSV0 in all checked cases).
- Group IDs come after the user SGPRs; `v0..v2` are the thread ID.

Translation: `[numthreads(x,y,z)]`, group IDs from `SV_GroupID`, thread ID from
`SV_GroupThreadID`, LDS from `groupshared`, `s_barrier` from
`GroupMemoryBarrierWithGroupSync`, atomics from `Interlocked*`, buffer formats
from the V# word. **[E?]**

### 4.2 What breaks

| Construct | Problem | Fix |
|---|---|---|
| `s_barrier` inside divergent flow | desktop barrier waits for all threads; console waits only for live waves | keep the fence, bound rounds |
| LDS > 32 KiB | desktop limit | split the program or emulate in global memory |
| `image_bvh*_intersect_ray` | no desktop instruction | emit traversal code (see §6) |
| `ds_bpermute` / DPP | no direct HLSL | `WaveReadLaneAt` with computed index |
| 64-bit atomics | partial-dword writes | mask/merge with atomics |
| `s_memtime` / `s_memrealtime` | timing | map to host clock |
| scratch/private | console scratch is in memory | local arrays / scratch buffer |

### 4.3 Compute performance

- Compute is usually **not** the bottleneck in a port; the frame is bound by
  graphics passes and synchronization. Captured compute passes replayed alone
  took 0.004–0.012 ms, while their in-frame timestamps showed 5–38 ms because
  the timestamp window included drains. **[E]**
- The real costs are: pipeline compilation (see §7), descriptor indirection,
  and barrier serialization.
- Keep group size and LDS within desktop limits; avoid forcing wave64 where the
  host is wave32.

## 5. Geometry: VS, GS, mesh

### 5.1 Vertex

- Inputs are not bound by the desktop IA; the console fetch shader writes
  attributes into VGPRs according to the `ISG1` signature (`v4 + 4r` layout for
  most, `v[4+4r]`; instance ID in `v8` for instanced draws).
- Translate: read `SV_VertexID`/`SV_InstanceID`, fetch from the V#s, feed the
  program's initial VGPRs.
- The `s_swappc_b64` fetch-shader call is ignored in kernel mode and replaced by
  explicit attribute loads.

### 5.2 Geometry (on-chip ES/GS)

- ES and GS of one pipeline form one compute program (`[WaveSize(64)]`,
  group = up to 21 triangles = 63 ES vertices).
- ES writes to LDS, `s_setpc` jumps to GS; GS emits via `s_sendmsg`
  (emit/cut/done); 64 B per vertex, base `s2 + ([s8+0xB8] << 8)`.
- Output is a triangle strip; odd triangles are swapped. **[E?]**

### 5.3 Mesh (NGG)

- Two programmable stages: amplification (optional) + mesh.
- Mesh: `DispatchMesh(x,y,z)`; each group has up to 128 threads, ≤128
  vertices/triangles; outputs exported with `exp pos/param/prim`, allocation via
  `s_sendmsg 9` (`GS_ALLOC_REQ`, `M0 = prim << 12 | vert`).
- Console ABI measured on 8,765 programs: `v5 = group·128 + thread`,
  `s3[27:24] = wave in group`, user data from s16. **[E?]**
- Translation: either
  - **native** mesh shader (`[outputtopology("triangle")]`, `SetMeshOutputCounts`),
  - **two-phase** compute + `mesh_passthrough` (compute writes a group record,
    a pass-through mesh shader rasterizes it),
  - **superstep** (state machine over barrier-delimited regions).
- NVIDIA/WARP quirks: a `while (pc < PC_YIELD)` loop is required by WARP's
  compiler; an uninitialised primitive can hang NVIDIA's mesh pipeline, so start
  every primitive as a degenerate culled triangle. **[E?]**

## 6. Ray tracing

- Console uses `image_bvh(64)_intersect_ray` instructions, not DXR calls.
- BVH node formats: header 256 B with root at +0x30; box32/box16 nodes; triangle
  leaf (t, denom, i, j); instance nodes (type 6, 128 B) with a 3×4 transform.
- Translation: emit Möller–Trumbore traversal in HLSL, or use DXR
  (`RayQuery`) where the semantics match.
- BVH building: the title may ship `XboxBvhBuilder.dll`, which builds on the GPU
  through compute pipelines; the shim can run it (XCL does) or substitute DXR
  builds.
- Known approximations: NaN/equality edge cases, watertightness, non-IJ return
  modes. **[E?]**

## 7. Compilation cost and scheduling

Measured: **[E?]**

| Case | Time |
|---|---|
| Median program, DXC | ~0.6 s |
| Large MS with DS/VS wrapper, 0.7–1.2 MB HLSL, `-O1..-O3` | 50–160 s |
| Same at `-O0` | ~5 s |
| Whole corpus HLSL if emitted naively | ~5.6 GB |
| Pipeline blob worth caching | ≥250 ms |
| Huge-pipeline gate | 3 GB free commit, one at a time |
| DXIL size cap for precompile | 8 MiB |

Rules that work:

1. Auto-select `-O0` above 256 KB of HLSL; the driver optimizes anyway.
2. Translate ahead of time where possible; cache on disk keyed by translator +
   DXC version + shader hash + options.
3. Create a stand-in PSO immediately and build in the background; never block a
   title thread on an unknown shader.
4. Split large compute programs at ~12,500 instructions; keep loops whole;
   give strongly connected components their own piece.
5. Save driver blobs for expensive pipelines; separate lanes for medium/huge.

## 8. Translation strategy options

| Strategy | Pros | Cons |
|---|---|---|
| Use DXIL part if present | standard validator, no ISA work | DXIL may be absent/stripped; still needs console container surgery |
| RDNA2 → HLSL → DXIL | mature toolchain, portable to D3D12 | DXC cost, HLSL size, wave mapping |
| RDNA2 → SPIR-V | Vulkan/Metal path, no DXC | must implement SPIR-V semantics yourself; less tooling |
| Interpreter | exact, good for validation | far too slow for games |

Recommended: **RDNA2 → IR → HLSL/DXIL** as the primary path, with a SPIR-V
backend behind the same IR for Linux/Metal, and an interpreter for shader tests.

## 9. Coverage reality check

Public numbers: 24,064/24,064 programs translate (100% PS/MS, 99.9%+ VS/CS);
one title's 105,506 shaders translated; 26,698/26,698 in another. **[E?]**
A runtime-level census in this title reports 8,191/8,506 mesh, 10,617/12,346
vertex+pixel and 1,643/2,539 compute **world** programs translated by one
project — i.e. the static corpus is solved and the runtime still meets new
programs. **[E?]**
Translation coverage is *not* the risk. The risks are:

- ABI details (user SGPR/root signature),
- descriptor/format edge cases,
- device removal from a single wrong barrier or stale descriptor,
- compile-time stutter,
- anti-cheat/DRM (out of scope).

## 10. Test strategy

1. **Decoder differential**: compare against `llvm-objdump` for every instruction
   (29,522 unique encodings; 100% length, ~84% byte-identical names in one
   cross-check — differences are naming, not decoding). **[E?]**
2. **Per-instruction GPU tests**: assemble a known instruction sequence, run on
   a real GPU, compare registers/memory.
3. **Program-level replay**: capture a shader's inputs, run translated and
   reference-interpreted, compare outputs bit-for-bit (or within tolerance).
4. **Corpus translation**: every program in a retail pack must translate without
   error; count unsupported mnemonics and fix by frequency.
5. **Frame-level**: capture a draw/dispatch, replay standalone, compare pixels.

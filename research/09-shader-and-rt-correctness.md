# 09 — Shader and RT correctness

Two different failure classes that are often lumped together:

- **Shader correctness** is *semantic fidelity*: the translated program computes
  what the console program computes, on every lane, at every precision.
- **RT correctness** is mostly *data contracts and timing*: the traversal is the
  easy part; the instance/geometry user data, material IDs, frame stamps and
  double-buffering that the title's own hit shaders read are the hard part.

Both projects have high translation coverage and low semantic coverage. That is
the expected shape: coverage is countable, correctness is not.

## 1. Shader correctness — the defects that actually bite

### 1.1 Helper lanes and WQM

Console pixel shaders use `s_wqm_b64` to activate helper lanes for derivatives
and implicit LOD. In HLSL SM 6.6, `WaveActiveBallot` returns 0 for helper lanes.
XCL's `ballot()` therefore drops them, after which:

- `v_cmp_*` / `v_cmpx_*` clear helper-lane mask bits;
- `v_add_co_u32` / `v_sub_co_u32` lose 64-bit carries on helper lanes;
- `v_cndmask_b32` picks the false branch for them;
- `s_and_saveexec_b64` kills them before subsequent DPP/swizzle/derivatives.

**Symptom:** wrong shading and wrong derivatives at triangle edges; visible
seams, incorrect mip selection, edge artifacts.

**Status:** open in XCL (#105 item 1). `rla()` has a `QuadReadLaneAt` workaround;
`ballot()` does not. `[WaveOpsIncludeHelperLanes]` was tried and hung the device.
A quad-read reconstruction (two `WaveActiveBitOr` over four `QuadReadLaneAt`
values) is the direction. **[E?]**

### 1.2 Fast-math, FMA contraction, and modifiers

- DXC contracts and reassociates floating point by default. XCL does not pass
  `-Gis` (IEEE strictness), so translated float ops may not match the console.
  The flag also has to enter the disk-cache hash. **[E?]**
- VIctory's README states plainly: "fused multiply-adds follow the host GPU."
  That is an acknowledged, unresolved precision divergence. **[E]**
- `CLAMP`/`OMOD` handling: `saturate(double)` narrows to `float` and loses 29
  bits; `omod` is ignored; integer saturation is implemented on some ops
  (`v_add_nc_i32`) and dropped on others (`v_add_nc_u32`, `v_add3_u32`,
  `v_pk_add_u16`, `v_dot4_i32_i8`). **[E?]**

**Symptom:** small color/precision differences; occasionally a different branch
or a different ray hit; shadow acne or self-intersection in RT.

### 1.3 Texture and descriptor semantics

- **Cube arrays:** `DIM == 3` was emitted as `TextureCube`, discarding the array
  slice, and `get_resinfo` hardcoded depth 1. Fixed by XCL #149. **[E?]**
- **Static samplers:** baked S# words must be materialised in a sampler heap
  keyed by a hash; a trilinear stand-in loses clamp/border/point and depth
  compare. **[E?]**
- **Format casts:** sRGB vs UNORM, UINT vs FLOAT, typeless vs typed. A view the
  host cannot represent becomes a null view; a wrong one removes the device.
  **[E?]**
- **DST_SEL / channel mapping** and 78 GFX10 buffer formats must be reproduced
  exactly; DXC divides floats approximately, so UNORM/SNORM range endpoints need
  separate exact handling. **[E?]**

### 1.4 Wave width

- A wave32 program in a 64-wide host wave runs as two halves; lane reads must be
  half-aware.
- A wave64 program in a 32-wide host wave breaks on `readlane` of lane ≥ 32, a
  lane taken from an SGPR, and `ds_bpermute`. XCL's corpus reports 1,127 wave32
  VS/PS handled and 749 wave64 at risk (447 lane ≥ 32, 353 lane from SGPR).
  **[E?]**
- Mesh and compute programs written for wave64 can hang a 32-lane host until the
  driver removes the device. VIctory's open fixes: refuse unsupported wave64
  mesh/compute, or split into 32-lane halves. **[E]**

**Symptom:** wrong values for lanes 32–63; hangs; device removal; black frames.

### 1.5 Control flow and barriers

- Irreducible graphs need entry guards or a dispatch loop. ~1 in 900 sampled
  programs needs it, but those are large (8.2 s vs 22.4 s compile, 245 KB vs
  482 KB DXIL in one case). **[E?]**
- A console `s_barrier` waits only for waves that have not ended; a desktop
  `GroupMemoryBarrierWithGroupSync` waits for all threads. A dispatch-loop form
  can deadlock. The fix is to keep the fence and bound the rounds, or to
  restructure so every lane reaches the barrier. **[E?]**
- Loop guards are mandatory: a wrong input keeps a console loop running until
  the driver removes the device. Caps: 4,096 (VS/PS/GS/MS), 65,536 (CS), plus
  round bounds for mesh. **[E?]**

### 1.6 Address arithmetic

- 64-bit pointer adds must carry across 4 GiB windows. XCL computed the window
  from the high dword before adding the offset, so addresses near a window
  boundary wrapped into the previous window. Affects `smem`, `mubuf`,
  `buffer_atomic`, `flat`, `flat_atomic`, and geometry prefetch. **[E?]**
- The fix is to compute the full 64-bit address first, then select the window.

### 1.7 Small but real

- Packed `ISG1` inputs sharing a register emitted duplicate field names.
- Wave32 `src_vccz`/`src_execz` tested `(lo | hi) == 0` instead of `lo == 0`.
- SDWA passed `f16 = false` to `code32`.
- Compute `tg_size` used truncating division instead of `div_ceil`.
- `v_mul_legacy_f32` needs DX9 semantics (`0 · x = 0`).
- `v_readfirstlane` semantics under partial EXEC.

**[E?]** for the list; each is individually small and collectively decisive.

## 2. RT correctness — the defects that actually bite

Scope in the target title: **RTGI and RT reflections on all four consoles**, RT
shadows only on PS5 Pro (directional, local and LOD-light variants); BVH tier
Ultra/High/High/Low. The corpus has 64 `image_bvh*` programs and 716 such
instructions (`10` §2), each feeding title-side denoisers. RT is not an optional
path here. **[E]**

### 2.1 The console RT model is not DXR

A Series title does not call `TraceRay`. It:

1. builds a BVH in a proprietary layout (often with its own
   `XboxBvhBuilder.dll`),
2. traverses it with `image_bvh_intersect_ray` / `image_bvh64_intersect_ray`,
3. reads **instance and geometry user data** from the node itself to decide what
   was hit,
4. resolves material and lighting in its own compute passes.

So correctness requires reproducing the traversal *and* the data contract
around it. A perfect Möller–Trumbore is not enough.

### 2.2 Case study: VIctory's dark prison cell

Documented diagnosis (VIctory #3750): **[E]**

- The opening cell loses bounce light in ~9 of 10 launches; it can flip
  mid-run. Walls go grey, under-bunk black, the console's pink/red cast gone.
- The hit shader takes the material record of the wave's **first lane**:
  instance desc `+52` masked to 24 bits, plus the geometry index.
- It shades only if:
  - the record's shader ID (`word0 >> 22`, in a 0x74-byte table at `s4+0x480`)
    equals the dispatch's shader ID, **and**
  - the record's stamp equals the frame stamp.
- In dark frames the **shader-ID check fails**; the stamp check holds. The
  shader stores zero and exits. FinalGather/Inject/TemporalResolve propagate it.
- Two sides name different materials for the same hit:
  - rays are binned per material from the **TLAS** (instance contribution + leaf
    geometry),
  - the resolve recomputes the material from the title's **instance-desc table**
    read through buffer views.
  - Example: one wall instance binned as `0xd0`, resolved as `0xc1`–`0xc4`.
- The instance tables are a **two-frame ring**, double-buffered; the TLAS stage
  reads them by address, and `CS_InstanceRotationFixup` rotates them in place
  after the build is recorded.
- Leading hypothesis: a **parity slip** — the TLAS was built from one half of
  the ring while the resolve read the other.
- Timing correlation: runs with multi-second frames near the camera cut came out
  bright more often (5/14 vs 0/9). The bug is timing-dependent.

**Why this is the archetype:** the traversal works; the *metadata contract*
between TLAS build, instance table, and resolve is wrong. No amount of ray
math fixes it.

### 2.3 Case study: VIctory's black patio floor

Documented (VIctory #3741): **[E]**

- At pixel (360, 621), the indirect draw with PS `3ec62ecabb36f1d2` overwrites a
  marker with zero in two consecutive frames.
- Base texture color is nonzero; final multiplier is near unit; RGB is already
  zero **after the material-layer blend**.
- A local workaround (use base RGB when blended RGB is exactly zero) restores
  wood grain/leaves/shadows, but other dark surfaces remain.
- Root cause unresolved: why the material layer contributes zero at that pixel.

**Class:** material/layer composition, not texture sampling. It is a
shader-semantics bug that only a pixel-level trace localises.

### 2.4 Case study: XCL's 40-bit BVH address

Documented (XCL #585): **[E]**

- `XboxBvhBuilder.dll` rejects `DestAccelerationStructureData` above 2^40 with
  `0x80070057`; the title throws `0xe06d7363`.
- The address came from a **write-watched reservation** placed around 2 TiB, not
  from the UMA slot search. `xcl.exe` linked with high-entropy VA made Windows
  place bottom-up allocations at 1–2.5 TiB.
- Fix: link without high-entropy VA (#631), which keeps the title's memory under
  2^40. Residual risk: allocations made with `MEM_TOP_DOWN` can still go high.
- The builder also checks `Source` (+0x20), `Scratch` (+0x28), and a 2 GB size
  limit (+0x58).

**Class:** host allocator/ASLR interacting with a title-side address-width
assumption. Not a shader bug; a global placement bug with an RT-only symptom.

### 2.5 Other RT gaps

| Gap | Effect | Evidence |
|---|---|---|
| Ray-triangle not watertight | cracks at shared edges | five-star notes hardware watertight variant approximated |
| NaN/Inf and equality edge cases | missing/spurious hits | five-star |
| Return modes other than IJ | wrong hit data | five-star |
| box16 nodes, instance nodes | wrong traversal/transform | five-star, XCL |
| TLAS instance masks / contribution-to-hit-group | wrong culling/material | inferred from console layout |
| Opacity / any-hit semantics | wrong transparency | inferred |
| Ray flags / tmin/tmax / culling | wrong hits | inferred |
| Denoiser inputs (depth/normal/motion) precision | ghosting, darkening | inferred |
| BVH build vs. resolve ordering | frame-dependent wrong lighting | VIctory #3750 |

### 2.6 Upscaler input contract

The reconstruction stage is part of the title's pipeline and consumes the same
buffers the RT passes write: depth, normals, motion vectors, jitter, exposure.
TAA, PSSR2 (Pro) and FSR 4 (Series S) all reproject from history. **[E]**

New defect class, distinct from ray math:

- a wrong 4 GiB carry or cube slice changes motion vectors → smeared edges;
- a shifted jitter sequence or exposure → ghosting, pumping;
- FMA/precision divergence in depth/normal encode → halos, lost thin geometry;
- a dropped helper lane → derivative/LOD errors feed the upscaler as texture
  crawl. **[I]** (mechanism; not yet observed end-to-end)

An upscaler can hide small errors and amplify structural ones. Validate the
inputs, not just the final image, or a wrong frame can look plausibly sharp.

## 3. Why these are structurally hard

1. **The error budget is zero and the failure is a cliff.** One wrong lane mask
   or one null descriptor is a device removal, not a slightly wrong pixel.
2. **Precision differences change control flow.** An FMA contraction can flip a
   comparison that selects a material or terminates a ray. "Close enough" is not
   a valid correctness criterion.
3. **RT correctness is a distributed data contract.** The BVH, the instance
   table, the material table, the frame stamps, and the resolve shader must
   agree. The emulator sits in the middle and must preserve identities it cannot
   see.
4. **Timing is part of semantics.** Double-buffered rings and watchdogs make
   correctness depend on submission order and frame time. A faster or slower
   host changes the result.
5. **The console has affordances the host lacks.** 64-lane waves, 32-byte
   descriptors, 64-bit GPU addresses, identity memory, cache attributes. Each
   substitute loses information, and the losses interact.

## 4. What verification works

1. **Per-instruction GPU tests** against a reference interpreter or a
   hand-computed result (five-star, AnyXboxX).
2. **Decoder differential** against `llvm-objdump` (29,522 unique encodings;
   100% length agreement; name differences only).
3. **Program-level differential**: same inputs, translated vs. interpreted,
   compare every output lane and memory word.
4. **Pixel-level traces** for material/composition bugs (VIctory #3741 did this
   correctly: locate the draw, the shader hash, the pixel, the layer).
5. **Frame-parity tests**: run the same capture twice with different submission
   timing and compare; timing-dependent bugs show up as divergence.
6. **Brute-force RT reference**: CPU traversal over the same triangles for
   random rays, compare hit t/primitive/barycentrics.
7. **Metadata assertions**: at every RT dispatch, check that instance/material
   tables, stamps, and TLAS generation match; fail loudly on mismatch.

## 5. Status

| Area | VIctory | XCL |
|---|---|---|
| Shader translation coverage | 24,387 programs; <300 untranslated in world | 26,698/26,698 (100%) |
| Helper lanes / WQM | not reported | open (#105) |
| Fast-math / FMA | acknowledged ("follow the host GPU") | `-Gis` missing (#105) |
| CLAMP/OMOD | not reported | open (#105) |
| Cube arrays | not reported | fixed (#149) |
| 4 GiB carry | not reported | open (#138) |
| Wave64 on 32-lane host | open (#3711) | hazard scan + fixes; **NVIDIA only** — RDNA3 is wave64-native (`12` §11) |
| RT structures built | **no** (no RT shadows/GI) | yes, with BVH builder |
| RT metadata correctness | open (#3750) | partially |
| 40-bit AS address | not reported | **fixed upstream (#631)**; re-verify on the merged tree (R2 becomes a regression guard, not a fix) |
| Material/layer composition | open (#3741) | not reported |
| Mesh descriptor/null-view faults | open (#3711) | open |

The pattern: **translation is solved; semantics is not.** The remaining work is
in the 5% of programs that use wave-sensitive, precision-sensitive, or
metadata-sensitive features — and those 5% are exactly the ones that produce
visible artifacts or device removal.

# 07 — Prior art

Six public projects have already built large parts of this. They agree on the
architecture; the differences are maturity and language. **Read their docs
before writing code.** Reuse *findings*, not code, unless the licence allows it.

## 1. Comparison

| Project | What it is | Language | Licence | Notable results |
|---|---|---|---|---|
| **XCL** (`xcl-dev/xcl`) | Series X\|S → Windows compatibility layer; no CPU emulation; RDNA2 → HLSL → DXIL | Rust | GPL-3.0-or-later | 26,698/26,698 shaders translate; 100% corpus; mesh/GS/RT; D3D12.X compute + graphics; UMA via `OpenExistingHeapFromAddress`; 370+ tests |
| **five-star-recomp** (`ThatRecompDev/five-star-recomp`) | C# loader + D3D12.X shim + RDNA2 translator; deep instrumentation | C# | check repo | most detailed public measurements; page store; address map; write marks design; barrier/list-split handling |
| **ScarlettVI** (`zsy-miao/ScarlettVI`) | sparse 1:1 GPU VA + `D3D12ConfigureVirtualMemoryX` bridge | C++ | check repo | 44/40-bit host VA limits; 4 GiB segments; 16/24 GiB windows; tile mapping |
| **TomBox / omonkeyz/xbox-emulator** | Rust platform layer; replacement console DLLs; `tombox-xshader` | Rust | GPL-3.0-or-later (since 2026-11-22) | 671/671 imports; 185/200 D3D12X methods; 573/721 instructions; 105,506 shaders |
| **AnyXboxX** (`LooperSalty/AnyXboxX`) | independent verifier; public-sources-only | Rust | check repo | 29,522 LLVM encodings cross-check; reference interpreter; decoder differential |
| **WinDurango** | Xbox One (XDK/D3D11.X) layer | C++ | LGPL-3.0 | kernelx/XMA reference; different generation |
| **xvalkyrie** (`sammwyy/xvalkyrie`) | D3D12X runtime module | C++ | check repo | device wrapper details |
| **rebox** (`puffnfresh/rebox`) | D3D12X docs (now 404) | — | — | was a useful interface/unified-memory writeup |

Supporting projects:

| Project | Role | Licence |
|---|---|---|
| AnyPS5 (`boykopovar/AnyPS5`) | RDNA → SPIR-V recompiler for PS5 | GPL-2.0-only |
| shadPS4 | GCN → SPIR-V, PS4 | GPL-2.0 |
| vkd3d-proton | D3D12 → Vulkan | LGPL-2.1 |
| DXVK | D3D8–11 → Vulkan | Zlib |
| Mesa ACO / addrlib | RDNA semantics, tiling patterns | MIT |
| AMD machine-readable ISA | opcode tables | MIT |
| DirectXShaderCompiler | HLSL → DXIL, validator | NCSA/MS |
| libHttpClient | XTaskQueue/XAsync reference | MIT |
| FFmpeg | XMA2/Opus decoders | LGPL-2.1+ |
| a community pack-format project | the pack format container, TOC crypto/key families, PSIN schema census, RDNA2 disassembler | MIT |
| ttpfl-viewer / bcpack-rs | `.ttpf` Gfx10 unswizzle, BCPack BC1–BC7 decode | MIT |
| SixNG / OpenSix / PercyStar | archive/asset extraction, shader-effect (`SGD5`) browsing, rigged model export | GPL-3.0 / mixed |

## 2. What each established

### XCL

- A manual PE loader with TLS, C++ exceptions, delay-load and auto-stubs is
  viable and is the right architecture for a general layer.
- The console shader container is XDAT/XBCH/FSSM; the code is RDNA2 plus four
  gfx10.1 leftovers.
- A UMA window opened with `OpenExistingHeapFromAddress` works: 4 GiB-aligned,
  fully committed, ≤4095 MB; partial commit and 4 GiB are rejected.
- Mesh programs use `v5 = group·128 + thread`, `s3[27:24] = wave`, `s_sendmsg 9`.
- GS is an ES/GS compute program with LDS and `s_sendmsg` emit/cut.
- BVH layout is the RDNA2 format; `image_bvh_intersect_ray` can be emulated.
- D3D12.X uses extended vtables with internal virtuals behind the public ones;
  guard by "call from game image ⇒ console method".

### five-star-recomp

- The physical-page model in detail: 64 KiB pages, 4 KiB frames, 21-bit index,
  two-window pattern, pagefile sections, placeholders, aliases.
- `D3D12ConfigureVirtualMemoryX` record shape and 16/24 GiB modes.
- Console command lists can be recorded inline; zero the ring to force slots.
- Descriptor heaps are 32-byte records; root args are user SGPRs; tables are
  32-bit heap offsets.
- The performance data in `05` — locality, twins, indirect batching, readback
  stalls, texture refresh costs.
- Failure catalogue: stale pages, remap under live buffers, texture packing,
  device removal.

### ScarlettVI

- Lazy placeholder splitting is mandatory: 24 GiB = 393,216 slots; pre-splitting
  is unusable.
- Host GPU VA limits: 44 bits/process, 40 bits/resource (RTX 5060 Ti); 4 GiB
  segments; 16/24 GiB windows fit.
- `CreateReservedResource` + tile mapping is a viable foundation, but reserved
  resources are not CPU-mappable and are not coherent with XMem sections.

### TomBox / AnyXboxX

- Independent confirmation of the import and method surface counts.
- Mesh ABI details; shader translation coverage.
- A decoder differential against LLVM is the right way to validate an ISA
  decoder (29,522 encodings; 24,831 identical, remaining differences are
  naming/coverage, not length).

### WinDurango

- The Xbox One path (XDK, D3D11.X, ESRAM, XMA) is a different problem. Useful
  only as a reference for `kernelx` semantics and XMA.

## 2.5 Title-specific corpus (the one under test)

Public work on this exact build supplies reusable facts, not architecture:

- `shaders.rpf` census: 26,503 records, 26,698 programs, stage split
  12,101 PS / 9,282 MS / 2,689 CS / 2,236 VS / 195 GS+ES; 64 BVH programs.
- the pack format is a column-store TOC encrypted with a table cipher (22 keys, 7
  families, key material in the executable) plus zlib-chained payloads in
  16-byte units; a 64-byte plaintext header and an unparsed trailer. **[E?]**
- `.ttpf` textures are BCPack + Gfx10 swizzle; decoders cover BC1/3/4/5/6H/7,
  BC2 and the shuffle are open.
- `XboxBvhBuilder.dll` builds BVH on the GPU; `SGD5`/`PSIN` are shader-effect
  and schema payloads usable as validation corpora.

Caveat: several of these tools were written against the leaked build and are
days old. Treat counts as reproducible (we reproduced the shader census), and
crypto/layout claims as single-source until re-checked.

## 3. Lessons that generalize

1. **The loader is the easy 20%.** It is necessary and well-understood, but it
   does not determine playability.
2. **The D3D12.X ABI is the hard 60%.** Slot maps, struct-return conventions,
   descriptor records, root signatures, inline command recording.
3. **The shader recompiler is the hard 20% that is at least measurable.** Public
   projects reach 100% coverage; correctness on edge cases is the long tail.
4. **Memory policy is where correctness bugs live.** Every project has a
   catalogue of stale-page, aliasing, and device-removal bugs. Design for
   invalidation from day one.
5. **Instrument before optimizing.** The published data shows serialization
   dominating, not bandwidth — the opposite of the intuitive answer.
6. **Licences differ.** GPL-3 (XCL), GPL-2 (AnyPS5), LGPL (WinDurango,
   vkd3d-proton), MIT (Mesa/AMD tables). Pick a licence before borrowing logic.

## 4. Status snapshot (2026-11-28)

### VIctory (`Marvisak/VIctory`, GPL-3.0, Rust)

- Boots, runs menus at the title's 30 fps, loads the world (~1 min), plays the
  intro cutscene and reaches the prologue. **[E]**
- **World runs at ~1 fps** on an RX 6700 XT 12 GB; ~33 GB Windows commit, ~10 GB
  VRAM. **[E]**
- 24,387 shader programs; fewer than 300 untranslated in the world (195 merged
  ES/GS plus <100 others). Shader cache ~1.3 GB; ~27,000 host pipelines in a
  ~4 MB library. **[E]**
- Missing: the title's ray-tracing structures (no RT shadows/GI), some texture
  metadata planes, real queries/HDR/scaling, six FSR passes. **[E]**
- Design choices that work: AOT `translate --cache`, prebuilt pipeline library,
  "only changed title memory is copied", host mesh/indirect/descriptor-heap
  paths, offline by design. **[E]**

### XCL (`xcl-dev/xcl`, GPL-3.0-or-later, Rust)

- Menus at 20–30 fps at 1080p; world load collapses to 0–4 fps; 16 GB cards reach
  ~15 GB VRAM. **[E]**
- **NVIDIA hard wall:** the driver keeps machine code of in-use pipelines in a
  **512 MB heap**. A submission needing more removes the device
  (`0x887a0005`) with no page fault and no DRED. Reproduced at 251–262
  pipelines / 439–449 MB on RTX 2070S, 3070 Ti, 3080, 4060 Ti, 5090; the title
  reaches 436 MB at world load. **[E]**
- **Watchdog wall:** the title's own fatal-error routine (`+0x23cf683`) fires
  when a thread stops checking in — typically while blocked on a large pipeline
  build. Patching it out only hides the symptom. **[E]**
- **Address wall:** the BVH builder rejects addresses with more than 40 bits set
  (`DestAccelerationStructureData`). **[E]**
- Other blockers: BCPack refusals (2,048 in one run), tiling race in
  `detile_level`, world-load memory, write-watch cost on slower CPUs. **[E]**

**Interpretation:** both projects have crossed the "boot and render" line. The
remaining blockers are platform-contract limits (driver shader-code heap, GPU
address width, VRAM capacity) and the title's timing assumptions (watchdogs,
frame pacing), not shader translation. Those are the "larger issues".

## 5. What not to redo

- Do not write a CPU emulator.
- Do not write a PE parser from scratch if a maintained one exists (but a manual
  loader is still needed for control).
- Do not write an ISA table by hand: generate from AMD's machine-readable ISA.
- Do not write a texture swizzle from scratch: Mesa addrlib patterns are MIT.
- Do not write an XMA2 decoder: FFmpeg has one.
- Do not invent a new D3D12→Vulkan layer: vkd3d-proton exists.

## 6. What is still genuinely open

- A complete, versioned D3D12.X vtable map across OS builds.
- A public, tested root-signature/`RTS0` specification.
- A validated CPU/GPU coherence design with write marks at production quality.
- A real shipping title at console-equivalent performance.
- Any public treatment of anti-tamper or encrypted packages (by design).

## 7. VIctory-NVIDIA and the 7900 XTX measurement set (2026-11-23 → 28)

`trustno1-coder/VIctory-NVIDIA` (GPL-3.0-or-later, Rust, ~6.2k stars) is the
current head of the VIctory family: Marvisak's VIctory → fxceless's fork →
`readmet3xt-lab/foxhound` (base since 2026-11-26) → this fork. Its
`docs/findings.md` **opens with measurements on the RX 7900 XTX** — our exact
target GPU — taken three days before this review. It is the most useful
external artifact found so far, and it is prior art for four of our
initiatives at once.

### 7.1 What it establishes on our GPU

One PC: i9-12900K, 64 GB, **RX 7900 XTX 24 GB**, Windows 11, 1440p, Series X
profile, diagnostics builds. Frame time over the prologue: 280 ms → 124 → 103
→ 75 → **46–65 ms**; on the water 46–53 ms.

- **The title needs 33 ms.** "The 30 frames a second were the title's own frame
  interval, not the layer's limit: found, and lifted." So 30 fps is the
  title's native cadence; a run that stops at 30 fps is hitting the cap, not
  the ceiling. Our DoD "≥30 fps at 1080p" therefore means *remove the cap and
  still hold the frame*.
- **The submitting thread is the wall, not the GPU.** Of a 55 ms water frame:
  preparing submissions **48 ms**, card busy ~41 ms. Steps: list steps 18
  (host-copy refreshes 10), card-side steps 7, descriptor-record waits 6,
  write-watch asks 5, in-card copies 4, title bytes under shader writes 4.
- **List volume:** 36,000 calls a frame (230 ms across 8 threads); 67,000
  calls (430 ms) in a street chase.
- **Descriptor records:** 400,000 slots examined, 40,000 mirrored per frame,
  most of them empty.
- **Landing shader writes:** 16 MB a frame, as dwords, on their own thread.

Their optimisation table — descriptor records deferred to the draws 280 → 124
ms; card-side hash passes 79 → 66; a dedicated preparing thread 103 → 75;
eight threads translating list calls 75 → 68; joined submissions 68 → 63;
AVX2 title-byte compares 14 → 4–7 ms; guard resets 69 → 6 ms of thread time —
is the best public evidence for what moves a frame on this title, and it
agrees with `05`: serialisation, not bandwidth.

**Calibration this forces on us.** 46–65 ms is 15–22 fps. Our phase-5 gate of
≥30 fps at 1080p is *above the best public result on the same card*. It is not
unreachable — they were at 1440p, on a base two generations older, and their
own "what is next" names the submitting thread as the remaining lever — but it
will not be reached by shader work. See `11` §10 item 4.

### 7.2 Faults they hit on AMD, with causes

Observed symptoms on the target GPU, mapped to our tasks:

| Symptom | Cause they established | Our task |
|---|---|---|
| Square holes, dashed shadow edges | PS reading its quad's neighbours with wave reads; **on AMD helper lanes take no part** | T-020, T-024 |
| Cube reflections blurred, wrong materials | DXIL `Log` is base 2; normalized buffer codes one step off | T-021, T-022 |
| Every ray missed | dispatch flag says counts are threads, not groups | T-063 |
| Blocky patches | indirect dispatch cut at 65,535 groups | T-042, T-044 |
| Boats sank, sea plane under water | compute-written height/displacement maps never read back to title memory | T-032, T-036 |
| Device loss ~every 16 min | page fault in a texture created in the same tenth of a second; a slot showed it before its upload ran | T-033, T-031 |
| Rare lost write (6 of 200 runs) | a view mapped between the guard look and the lock | T-031 |

### 7.3 Negative results — do not re-spend these

Measured on the 7900 XTX and **not worth it**: unordered early pipelines for
everything (AMD's compiler crashed); Series S profile; smaller textures; a
second drawing queue; `ASYNC_SUBMIT` off; mapping pages on 16 threads (no more
pages, longer frames); scalar buffer loads four dwords at a time; and — the one
that constrains us — **wave sizes, fused multiply-adds, fast reciprocals, raw
picked buffers and leaving out barriers: "nothing to 0.1 ms each". Exact RDNA
float rules: 0.8 ms.**

> "Running the console's shader code natively on the card: the Windows driver
> takes no raw code, the two generations differ, and a Vulkan host layer ends
> at the same compiler. What is left to gain from shader code was guessed at
> under 1 ms."

**This constrains P2/P3, not C-series correctness work.** The direct
RDNA2→DXIL path (T-050..T-052) must be justified by *coverage and code size*,
never by frame time. It does not weaken those tasks — they exist because HLSL
round-tripping loses semantics, which is a different claim — but a ticket that
promises a speed win from instruction-level lowering is contradicted by
measurement on our own card.

### 7.4 Ray tracing: a working design and a real oracle

`docs/fork-ray-tracing.md` is the most detailed public description of this
title's RT, and it settles a question our `09` left open.

- **The title uses no ray-tracing API.** Traversal is ordinary compute-shader
  code: a per-thread stack in LDS, loads through raw 40-bit addresses of title
  memory. Only the per-node test is hardware — `image_bvh64_intersect_ray` and
  `image_bvh_intersect_ray`.
- **Mapping onto DXR is not practical.** The layer would need the geometry
  behind structures the title never describes, and the traversal loops live in
  64 of the title's own programs. Their conclusion, on their hardware.
- **Node format:** 64-byte nodes — box nodes with four children and 16-bit
  float bounds; 128-byte box nodes with 32-bit float bounds; triangle nodes;
  instance nodes. The static world ships *packed* and is unpacked in place by
  `DecompressHeader`, `Box32/Box16Rehydration`, `LeafRehydration` (3,000 in
  the opening).
- **Structure header, 64 bytes:** dword 0 version 6 low / marks high (`0x8000`
  bottom level, `0x4` compacted, `0x2` rehydrated, `0x100` still packed);
  dword 1 size in 64-byte nodes; dword 3 element count; dwords 4–9 bounds;
  dword 10 box-node offset; dword 12 root node pointer; dword 13 element
  offset; dword 14 parent-table offset. Instance is 128 bytes: 3×4 matrix in
  dwords 0–11, id and mask, flags, root pointer (bit 30 set for static),
  bottom-level address in 256-byte units.
- **Builder:** 52 compute programs from `XboxBvhBuilder.dll`; the title creates
  53 builder pipelines. They pass buffer addresses in a spilled parameter
  table rather than in descriptors.
- **Emulation:** four slab tests plus a sorting network for box nodes; a
  watertight ray/triangle test for triangle nodes; both instruction forms.

**The oracle we said did not exist.** `14` §5 and `11` §10 item 3 record that
RT has no reference without console captures. They built one:
`crates/victory-shader/src/bvh.rs` is a plain-Rust node test, and their tests
run the emitted DXIL **on the GPU over 311 ray/node cases and compare bit for
bit**. That is a differential oracle for the intersection that needs no
console. Adopt the shape in T-063 and T-012. It does not settle shading — only
the node test — and that is exactly the part we can pin.

**Their known gaps, which we will hit too:**

- Dynamic structures overlap: 8 of 65 good in one run, 48 of 275 in another.
  Cause: the title asks for a compacted size, reads it one or two frames later
  without checking it arrived, and copies into memory of that size. Waiting
  for the submission (`VICTORY_BVH_SIZES_WAIT=1`) did not fix it and cost ~20
  ms a frame. **Open in their tree** — and it is a submission-latency bug,
  which is ours too.
- Five shadow-mask trace programs do not translate: a structure's address out
  of a descriptor picked from the heap by a computed index; the host would
  need a table of addresses by slot.
- "An access to a page that is not there is lost: a read gives zero, a store is
  dropped." Our T-031 contract must forbid that or make it loud.
- Undocumented and assumed: the instruction's rounding, the order of two boxes
  entered at the same distance, and the result for a ray exactly through an
  edge. Mark these `[INFERENCE]`; do not claim parity on them.
- Cost: `VICTORY_BVH_BUILDER=1` added ~40 ms of card time a frame on the 7900
  XTX (dorm: 75 of 90 ms busy against 34 of 64). On an RTX 5080, 35 → 23.5 fps
  and the picture was *worse* — "blown-out light and black patches". **Their
  RT path is not correct either.** Our DoD item 3 should not assume a working
  reference exists to converge on.

### 7.5 Harness details worth copying

- **Medians, never means.** "The same run's own fps average has read 7.76
  where its median read 2.44." A rule for T-008 and T-075.
- **Comparability rule:** windows aligned by index and kept only where
  `draws/frame` agrees within 5 %. Comparing frame rates across windows that
  draw different amounts is not a comparison.
- **`victory warm`** prebuilds pipelines; 88,605 known, all made ahead. The
  first run of a new build still stutters while the driver compiles, so a warm
  cache is necessary but not sufficient (T-072).
- **`victory census`** classifies every `dll!function` import as ours / host /
  title / missing, with `--list-missing` ranked by how many images use it. The
  same shape as our T-003 gate, and a second opinion on import coverage.
- **`victory translate`** runs every shader it can find and lists what it
  cannot handle — our T-005 differential in simpler form.
- **Shader count cross-check:** `victory shaders` with `VICTORY_HOST_WAVE=32`
  reports **25,760** programs in the cache, of which 225 do not translate (198
  containers with no VS/PS/CS/MS program, 22 wave64 programs with no wave32
  lowering, 5 with a descriptor read only as data). Our census says 26,698.
  The difference is scope — cache versus pack — not a contradiction, but it is
  an independent count of the same corpus and worth reconciling in T-003.

### 7.6 Linux and Proton: the closest thing to our platform

`docs/linux-proton.md` is a first run under Proton on CachyOS, kernel **7.3.6**
— the kernel this workstation runs. It is short and explicitly not a stability
claim, but three facts are actionable:

- **Build:** they cross-compile with `cargo-xwin` to
  `x86_64-pc-windows-msvc`. We build `--target x86_64-pc-windows-gnu` (mingw).
  MSVC via `cargo-xwin` is the more faithful target for the D3D12 and Windows
  SDK headers, and is worth a build-only check in T-001.
- **vkd3d-proton 3.1.0 crashes.** `proton-cachyos` 11.0-20261015 (vkd3d-proton
  3.1.0) died within a minute with `Exception 0xc000001d` inside
  `libnvidia-gpucomp` at `vkCreateComputePipelines`; Proton Experimental
  11.0-20261123b (vkd3d-proton 3.2.0) got past it. **Pin vkd3d-proton ≥ 3.2.0
  and record the exact version in every measurement.** They could not isolate
  which of the two setup differences mattered, so treat 3.1.0 as suspect
  rather than proven-bad.
- **Pipeline cache contention:** under `--preload`, vkd3d-proton failed with
  `Failed to open stream archive write file exclusively` when several
  processes compiled at once. T-072 must serialise cache writes across
  processes, not just threads.
- **Log volume:** `PROTON_LOG=1` reached 290 MB in one short run;
  `PROTON_LOG='-seh,-unwind'` keeps it small. Use the second form in T-006.

### 7.7 What we take, and what we do not

**Take:** the 7900 XTX frame breakdown and its negative results; the RT node
format and the 311-case bit-exact oracle shape; the helper-lane and `Log` fault
causes; the measurement discipline; the vkd3d-proton version pin; `victory
census` as a cross-check.

**Do not take:** their code. GPL-3.0-or-later permits it, but it is a different
architecture — `victory-shader` emits HLSL from a separate crate and
`victory-gpu` wraps host D3D12 directly, whereas XCL has its own DXIL backend
and its own D3D12X. Porting across would be a rewrite wearing a diff's
clothes. Take findings, formats and test shapes.

**Do not assume:** that their RT works. It does not, by their own account.

**Licence note.** `avatarmanz/VIctory-7900XTX`, named in their credits as the
7900 XTX fork, returns 404 as of 2026-11-28. The 7900 XTX findings survive in
`docs/findings.md`; the fork itself does not.

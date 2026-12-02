# 08 — Open questions and experiments

Everything here is either unconfirmed in public sources or confirmed by only one
project. Each item has a proposed experiment and an acceptance criterion.

## Priority 1 — blocks a working renderer

### Q1. Complete, versioned D3D12.X vtable maps

Known: device slots 0–43 follow desktop order; 44+ are console-specific;
queues shift by +2; lists shift by +4 in places; some struct-returning slots
swap `rcx`/`rdx`. Different OS builds differ (a slot 49 appeared on
26100.9628+).

**Experiment:** for each interface, dump the vtable from a real `d3d12_xs.dll`
object; for each slot, log its first call with arguments and caller RVA; run a
title until every slot is seen or times out. Freeze the map per build string.

**Acceptance:** every slot a title calls is mapped or explicitly logged as
unknown; no crash from a mis-typed slot.

### Q2. Is a usable DXIL part always present?

Known: containers carry DXIL + hardware code; XCL classifies both; titles may
strip DXIL.

**Experiment:** scan N retail packs; count containers with a valid DXIL
validator pass; compare the DXIL program's semantics with the hardware program
on a sample.

**Acceptance:** a number: % of titles where DXIL alone suffices. If < 100%, the
RDNA2 recompiler is mandatory (it is anyway for coverage).

### Q3. Root signature (`RTS0`) encoding and user-SGPR packing

Known: parameters map to user SGPRs (graphics from s8, compute from s4); tables
are 32-bit heap offsets; constants one SGPR each; descriptors two.

**Experiment:** serialize a known root signature on a dev kit (if available) or
derive from several titles' `RTS0` blobs; compare predicted SGPR layout with
captured draws.

**Acceptance:** a parser that reproduces the layout for ≥3 titles and binds
correctly in a captured draw.

### Q4. `D3D12ConfigureVirtualMemoryX` semantics

Known: 32-byte record, `+4 = ceil(size/16 GiB)+2`; called before device
creation; the same size is reserved with `XMemVirtualAlloc`.

**Unknown:** does it install a page table? Set allocation granularity? Change
descriptor address width? Affect `CreateResourceAtGpuAddress`?

**Experiment:** vary the record and observe which later calls fail; inspect the
runtime's behaviour with a synthetic title.

**Acceptance:** a documented contract good enough to implement a host
equivalent (or a justified no-op).

### Q5. CPU/GPU cache-attribute semantics of the two-window pattern

Known: CPU range is `PAGE_READWRITE`; alias is `PAGE_GRAPHICS_*`
(`NOACCESS`, `READONLY`, `READWRITE`, `COHERENT`, `NOCACHE`, `WRITECOMBINE`).

**Unknown:** which titles rely on `COHERENT`/`NOCACHE`/`WRITECOMBINE`, whether
`PAGE_GRAPHICS_*` counts as a cache attribute, and whether a single host mapping
can satisfy both. Docs already constrain it: protections may differ, cache
attributes must match.

**Experiment:** instrument `XMemVirtualAlloc`/`MapPhysicalPages` flags across
titles; correlate with readback/write patterns.

**Acceptance:** a flag histogram and a decision on whether to emulate cache
attributes with copies or ignore them.

### Q19. Guest memory-budget source and formula

Known: the PC build derives `resource-cache` from reported VRAM — 3 GB base
times `(slider/12)+1`, written to an 80-entry threshold table; eviction is
demand-only and saturates at 100%. **[E?]** Console formula and API unknown.

**Experiment:** synthetic title that logs every memory/device query and every
budget write; vary the reported adapter memory, device type and profile; diff
the title's ceiling and allocation behaviour.

**Status (2026-11-28).** The input API is `XMemGetWorkingSetStatistics`
(selectors `0x2000000a` twice, `0x20000001` in the FSR upscaler); the title
compares two snapshots at `+0x4c`, and the upscaler guards on
`limit(+0) - used(+8) > 100 MiB`. XCL already answers both fields from
`title_memory_budget_mb` (8 GiB S / 13.5 GiB X), so the API is reproduced; the
**console formula from those fields to the ceiling is still open**. Details:
`analysis/R9-budget-stats.md`.

**Acceptance:** unchanged for the formula; the probe must now cover the 0x50,
0x60 and 0x78-byte buffers. Tracked as T-093 (probe), T-090 (reporting), T-091
(profile).

## Priority 2 — blocks performance

### Q6. Dirty-page rate per frame

This single number decides whether VRAM shadowing pays.

**Experiment:** implement write marks in the translator; count marked 64 KiB
pages per frame and bytes uploaded/downloaded.

**Acceptance:** < ~50 MB/frame total cross-domain traffic at 60 fps; otherwise
shadowing is not worth it.

### Q7. Remap-under-live-descriptor frequency

Known: 33 replacements in one boot; pages remapped ~57,000 times in 10 s.

**Experiment:** log every page remap and every live view/descriptor over the
range; count conflicts.

**Acceptance:** a policy (retire, rewrite views, or wait) that never produces a
device removal over a 30-minute run.

### Q8. Host VA and tile-mapping limits per vendor

Known: RTX 5060 Ti 44 bits/process, 40 bits/resource; 4 GiB segment boundary;
16/24 GiB windows fit.

**Experiment:** repeat on RDNA3/RDNA4, Intel Arc, and older NVIDIA; test
`CreateReservedResource` counts and tile mapping sizes.

**Acceptance:** a capability matrix; a fallback path per tier.

### Q9. Imported-heap texture restrictions

Known: heaps opened from file mappings accept row-major textures only.

**Unknown:** whether any host path accepts the console's swizzle (e.g. Vulkan
DRM format modifiers, D3D12 tiled resources with custom layouts).

**Experiment:** try `VK_IMAGE_TILING_DRM_FORMAT_MODIFIER`, `CreateTiledResource`
with the console's layout, and `StandardSwizzle64KBSupported`.

**Acceptance:** either a zero-copy tiled path or a measured detile cost budget.

### Q10. `CopyPageMappingsBatchX` ordering semantics

Known: queue slot 31; kinds 0–3 (pool pages, single page repeated, unmapped,
unchanged); five-star waits for prior queue work then remaps on the CPU.

**Unknown:** exact ordering with respect to later submissions and to
DirectStorage writes.

**Experiment:** synthetic title that remaps and immediately reads/writes through
the new mapping.

**Acceptance:** matches console semantics without a full drain.

### Q20. `ConfigStreamingEngine` physical vs virtual buffers

Known: the engine carries separate physical and virtual streaming budgets
(252/1000 and 2424/0 in two PC profiles, MB inferred). **[E?]**
Unknown: console values, whether they are compile-time or runtime, and whether
the title derives them from the same budget as Q19.

**Experiment:** scan the title's config and code for both keys; log their reads;
vary reported memory and observe.

**Acceptance:** both values are explained, and the shim knows whether to
translate them or leave them to the title. Tracked as T-090.

### Q21. Upscaler path under translation

Known: Series S uses AMD FSR Upscaling 4 (720p→1080p), PS5 Pro PSSR2, base
consoles the developer TAA; all composite a 4K UI. **[E]** FSR 4 is an ML upscaler
with its own shaders and weights.

**Experiment:** enumerate the upscaler programs in the corpus; translate and run
them; compare TAA vs FSR4 output on a fixed frame; check depth/normal/motion
inputs for precision loss under translation.

**Acceptance:** the title's own upscaler runs without substitution; no
device removal; output matches a reference within tolerance. Tracked as T-092 (gate V9).

## Priority 3 — coverage and fidelity

### Q11. Amplification shader ABI

Mesh is well studied; amplification payload/payload size and dispatch counts are
less so.

**Experiment:** decode `s_sendmsg` variants and payload exports from a corpus;
compare with D3D12 `DispatchMesh`.

**Acceptance:** at least one AS+MS pipeline renders correctly.

### Q12. GS copy shader

Known: the FSSM has GS + VS descriptors but one program; the copy shader is
produced outside the container.

**Experiment:** find a title that uses a GS with a stream-out/copy path; locate
the copy shader.

**Acceptance:** geometry pipeline without a missing stage.

### Q13. BCPack completeness

Known: BC1/BC3/BC4/BC5/BC6H/BC7 decoded; BC2 and the hardware swizzle refused in
one project.

**Experiment:** collect BCPack streams per mode from retail content; implement
BC2 and the shuffle.

**Acceptance:** byte-identical decode for all modes present in a title.

### Q14. Series S differences

Known: 10 GB, 8+2 split; 20 CUs; same OS. Observed profile: 720p base → 1080p
FSR 4, Medium textures, Low texture streaming, `MipBias -1.5`, vehicle HD count
0, Low hair GPU-memory budget, Low BVH, Low particle lighting, fewer
shadow/reflection tiers; BVH memory does not scale with resolution. **[E]**

**Unknown:** whether titles use different page sizes, heap budgets, or shader
variants; whether the 24 GiB mode is devkit-only; which differences are driven
by `XSystemGetDeviceType` versus reported memory.

**Experiment:** run the same title on both profiles; diff memory calls, budget
writes, shader packs and setting tiers; vary device type and memory separately.

**Acceptance:** one binary that adapts from `XSystemGetDeviceType`; profile
differences reproduced without patching the title.

### Q15. Present/composition semantics

Known: `PresentX` + frame events + tokens; MPO tier 3 on console composites ERA
and SystemOS without a blit.

**Experiment:** capture present sequences and frame-event timings; reproduce
with a flip-model swap chain and a frame clock.

**Acceptance:** stable frame pacing at the title's chosen interval, no extra
latency.

## Priority 4 — legal/ethical, answered by policy

- **Q16.** Can a title be loaded from an encrypted XVC? No public path; do not
  build one.
- **Q17.** Does anti-tamper block a compatibility layer? Assume yes for some
  titles; document as unsupported.
- **Q18.** Can Xbox Live features work? Offline subset only.

## Experiment log template

For each experiment record:

```
id: Qn
build: <commit>
host: <CPU/GPU/driver/OS>
title/build: <id or synthetic>
method: <commands, env vars>
result: <numbers>
artifacts: <logs, captures>
conclusion: <confirmed/refuted/open>
```

## What would change the design

| Finding | Consequence |
|---|---|
| DXIL present in all titles | drop the ISA recompiler for most work; keep it as fallback |
| Dirty-page rate > 100 MB/frame | abandon VRAM shadowing; stay imported |
| Host accepts console tiling natively | remove the detile cost; big win |
| D3D12.X slots stable across builds | hard-code the map; remove probing |
| Amplification shaders rare | deprioritize AS; ship MS-only |
| Residency APIs expose per-page control | use driver policy instead of our own |

# Xbox Series X|S emulation — research notes

Date: 2026-11-28. Scope: running Xbox Series X|S (GDK / "Scarlett") titles on a
PC with a discrete GPU, with emphasis on the unified-memory model,
shader/compute translation, and measured performance bottlenecks.

**Iteration-1 reference machine:** AMD RX 7900 XTX (RDNA3, 24 GB), RADV +
vkd3d-proton under Wine on x86-64 Linux. NVIDIA and ≤16 GB cards are a
deliberately deferred second tier (`12` §11), not out of scope.

Method: public Microsoft GDK documentation (docs.xbox.com, learn.microsoft.com),
plus several independent public research/reimplementation projects that have
already done the reverse engineering (`07-prior-art.md`). Numbers labelled **measured** come from
those projects' published logs; numbers labelled **inferred** are our
extrapolations from architecture.

Confidence legend: **[E]** established by public documentation or reproducible
measurement; **[E?]** established by one project's reverse engineering (not
independently replicated); **[I]** inference, needs verification.

**Before starting any I2, I5 or I6 task, read `ADDENDUM-2026-11-28.md`.** It
carries the applied deltas (T-090–T-093, T-076/T-077) and amendments.

---

## 0. Verdict on the working assumption

> "Xbox executable which is mostly Windows + Xbox libraries and a custom D3D12."

**Confirmed at the ABI level, with three corrections.**

1. A Series title is an ordinary **x64 PE32+** (`IMAGE_FILE_MACHINE_AMD64`)
   built with the GDK's console target (`GDKX`). Its imports are ordinary PE
   imports resolved against console DLLs. **[E]**
2. The APIs are Windows-shaped: `kernelx.dll` mirrors kernel32 semantics,
   `xmem.dll` mirrors `VirtualAlloc`, `d3d12_xs.dll` is D3D12 with Xbox
   extensions, `xaudio2_9.dll` is XAudio2, `gameinput.dll` is GameInput. There
   is no CPU emulation to do: the guest is x86-64 and runs natively. **[E]**
3. It is **not** desktop Windows. The title runs in the **ERA (GameOS)
   partition** of a Hyper-V-derived hypervisor, on a stripped Windows
   derivative, with a custom kernel surface (`kernelx`), no Win32 desktop, no
   standard Windows loader, and a signed/encrypted package. `D3D12.X` is a
   distinct runtime with extra interfaces, shifted vtable slots, and
   console-only memory semantics. **[E]**

So the correct model is **Wine/Proton for a console**, not "run the exe on
Windows". D3D12.X is close enough to D3D12 that a shim can forward most calls to
the desktop runtime, but the memory model, command recording, and shader
container are console-specific.

Corollary: **the hard problems are graphics translation and memory placement,
not CPU emulation.** That is why the memory question the user asks about is the
central design problem.

---

## 1. Top findings

1. **Console GPU addresses are CPU addresses.** On the console, a page mapped
   at `A` is at `A` for both CPU and GPU. Every title-visible GPU virtual
   address is a CPU pointer. This single fact drives the whole porting problem.
   **[E]** (five-star, ScarlettVI, XCL all agree)
2. **Titles manage physical pages explicitly.** 64 KiB GPU pages allocated as
   groups of 4 KiB frames, mapped into two reservations of the same size: a
   CPU-accessible range and a GPU-only alias with different cache attributes.
   A 6 GiB streaming pool and a 2.2 GiB graphics heap are typical; ~57,000 page
   maps in ten seconds has been observed. **[E?]**
3. **D3D12.X hands you explicit coherence points.** `Map`/`Unmap`, resource
   states, fences, `Write*BottomOfPipeX`, `Wait*ValueX`, and the heap type of
   every resource are all declared by the guest. You do not need page faults to
   know what the GPU will read. This is the single biggest architectural
   advantage over a PS5/GNM emulator. **[E]**
4. **Full duplication of the 16 GB pool into VRAM + RAM is a trap.** It is
   correct in principle but costs \~0.57 s per full copy at PCIe 4.0 x16, and
   without dirty tracking it costs a full copy per frame. Measured attempts at
   "VRAM twin" heaps produced 36.8 GiB of readbacks and 113.8 s of waits in one
   session, lost the device when twins were not synced, and did not beat the
   barrier-bound baseline. Duplication only pays as a **dirty-tracked cache**,
   not as a memory model. **[E]**
5. **Imported host memory is 25–280× slower than VRAM for first-touch and
   random access.** Measured on an RTX 4090: 67 M random 4-byte loads take
   224 ms from imported system memory vs 8 ms from VRAM; random stores 242–274
   vs 9 ms; atomics 283–321 vs 18 ms. Sequential first reads are 22 vs 0.3 ms.
   The gap is the residency policy's whole reason to exist. **[E]**
6. **Write-combined CPU access to GPU memory is asymmetric.** Measured 21 GB/s
   for sequential CPU writes into a `GPU_UPLOAD` mapping and **14 MB/s** for
   reads. Never read GPU memory from the CPU one element at a time. **[E]**
7. **The shaders are precompiled RDNA2 machine code, not DXIL.** Retail
   containers (`XDAT` → `XBCH` → `FSSM`) carry both a DXIL part and the Arden
   hardware program; titles ship the hardware program because the console
   compiler (`newbe_xs.dll` / `xbsc_xs.dll`) runs offline. A PC driver accepts
   neither, so an RDNA2 → HLSL/DXIL (or SPIR-V) recompiler is mandatory. **[E]**
8. **The ISA is tractable.** The measured pack decodes to **26,698 programs and
   44,422,713 instructions across 452 mnemonics**, and all 26,698 translate on
   the baseline path. Translation coverage is not the risk: the *direct* path
   covers 579/2,689 compute programs and **0/9,282 mesh** programs, and 21,376
   programs are not analysed for lane masks (`10` §3). Vertex shaders need the
   fetch-shader call convention (`s_swappc_b64`); geometry uses the on-chip
   ES/GS pair. **[E]** (reproducible from `tools/features.tsv.gz`)
9. **Shader compilation, not translation, is the stutter source.** DXC is
   superlinear on large programs: 0.7–1.2 MB of HLSL takes 50–160 s at `-O1`
   and 5 s at `-O0`. Projects cap or background huge PSOs, auto-select `-O0`
   above 256 KB, and cache driver blobs for pipelines over 250 ms. **[E]**
10. **Heritage matters less than the interface.** A 7900 XTX is RDNA3, not
    RDNA2, and no retail API accepts raw GFX10 ISA. PS4 emulators on RDNA2/3
    still translate GCN to SPIR-V. Matching the ISA saves codegen quality, not
    the command/descriptor/ABI translation. **[E]**
11. **The field is no longer empty.** As of late 2026 there are at least six
    public Series-layer projects (XCL, five-star-recomp, ScarlettVI, TomBox,
    AnyXboxX, WinDurango for Xbox One). They agree on the architecture and
    differ mainly in maturity. Reuse their *findings*, respect their licences.
    **[E]**
12. **Legal boundary:** retail packages are encrypted (XVC/MSIXVC) and signed
   (XCI rewrites PE headers). No public project decrypts them; all operate on
   already-unpacked, owned files. Any emulator design must assume the same.
   **[E]**
13. **The guest runs its own hard-budget VRAM cache above the page table.**
   The title's `resource-cache` ceiling is derived from reported VRAM
   (3 GB base × an "Extended Texture Budget" multiplier, indexed through an
   80-entry VRAM threshold table), evicts only under demand, and pins itself at
   100% once saturated — 1.6–1.7 s synchronous stalls on ≤12 GB hosts. The shim
   must report a *budget*, not the host's 24 GB, or the guest over-commits and
   evicts hard. **[E]** (`03` §1.6)
14. **Per-console profiles change memory, not just pixels.** Series S lowers
   texture streaming, hair GPU budget, BVH tier and particle lighting, forces
   `MipBias -1.5`, and drops vehicle HD textures to zero at 720p. A single host
   profile will not exercise the paths the title ships. **[E]**
   (`08` Q14, `10`)

---

## 2. Key numbers

| Quantity | Value | Source |
|---|---|---|
| XSX memory | 16 GB GDDR6, 10 GB @ 560 GB/s + 6 GB @ 336 GB/s | public |
| XSS memory | 10 GB GDDR6, 8 GB @ 224 GB/s + 2 GB @ 56 GB/s | public |
| PS5 memory | 16 GB GDDR6 @ 448 GB/s | public |
| XSX GPU | 52 CU RDNA2, 1.825 GHz, 12.15 TFLOPS | public |
| XSS GPU | 20 CU RDNA2, 1.565 GHz, 4.0 TFLOPS | public |
| GPU page | 64 KiB; allocated as 16 × 4 KiB frames; 21-bit page index | five-star |
| GPU VA windows | two, 16 GiB (retail) or 24 GiB (mode 4), CPU + GPU alias | ScarlettVI |
| PCIe 4.0 x16 | ~28 GB/s effective per direction | standard |
| PCIe 5.0 x16 | ~55 GB/s effective per direction | standard |
| DDR5-6000 2ch | ~96 GB/s | standard |
| VRAM (4090 / 7900 XTX) | ~1008 / 960 GB/s | public |
| CPU WC write to VRAM | ~21 GB/s | five-star |
| CPU read from VRAM | ~14 MB/s (uncached) | five-star |
| Imported system heap, random load | 224 ms / 67 M accesses | five-star |
| VRAM, random load | 8 ms / 67 M accesses | five-star |
| Full 16 GB copy @ 28 GB/s | ~0.57 s | arithmetic |

---

## 3. Files

| File | Contents |
|---|---|
| `01-executable-and-platform.md` | What a Series title is; OS/partition model; libraries; security; what "Windows" means here |
| `02-graphics-and-d3d12x.md` | D3D12.X device, command lists, descriptors, root signatures, pipelines, presentation |
| `03-unified-memory.md` | Console memory model; host strategies; the duplication question with measurements |
| `04-shaders-and-compute.md` | RDNA2 ISA, containers, translation strategies, mesh/GS/compute, DXC cost |
| `09-shader-and-rt-correctness.md` | Concrete shader/RT correctness defects and their root causes |
| `10-getting-the-last-5-percent.md` | Measured corpus analysis of the retail title; concrete work items for the last 5% |
| `11-implementation-plan.md` | Long-term plan: work items, gates, phases, definition of done |
| `12-work-breakdown.md` | Initiatives, tasks with technical specs, lanes, waves, merge protocol |
| `13-engineering-standards.md` | Uniformity, failure handling, leak-free resources, stability, performance, testing |
| `14-validation-strategy.md` | Gate hierarchy, traceability matrix, sabotage checks, oracles, confidence ledger |
| `tools/` | `feature_scan.rs` and `features.tsv.gz` (corpus census) |
| `05-performance.md` | Measured bottlenecks, frame budgets, ranked mitigations, anti-patterns |
| `06-architecture-proposal.md` | A concrete emulator design: components, data structures, sync protocol, milestones |
| `07-prior-art.md` | XCL, five-star-recomp, ScarlettVI, TomBox, AnyXboxX, WinDurango, PS5 side; licences |
| `08-open-questions.md` | What we could not confirm; experiments to run |
| `sources.md` | Annotated links |
| `ADDENDUM-2026-11-28.md` | Applied task deltas: budget reporting (T-090/T-093), profiles (T-091), upscaler gate (T-092), preparation cache and bounds (T-076/T-077), RT priority |
| `RESEARCH-AGENDA-2026-11-28.md` | What to answer before those deltas can be specified; P0 is the current boot stop |

---

## 4. Recommended reading order

1. `01` for the platform model (30 min).
2. `03` for the memory design — this is the decision that constrains everything
   else.
3. `02` and `04` for the graphics pipeline; `09` and `10` for what still fails and how to finish it.
4. `05` before writing any code: it tells you which optimizations are real.
5. `06` as the design baseline; `07` to know what not to redo; `11` for the plan; `12` for the tasks; `13` for the standards; `14` for how we know.

---

## 5. One-paragraph recommendation

Build a **Wine-style compatibility layer**, not an emulator: native x64
execution, an own PE loader, HLE implementations of `kernelx`/`xmem`/
`XGameRuntime`/`d3d12_xs`, and a D3D12.X → desktop-D3D12 (or Vulkan) backend.
Model the guest's 16/24 GiB GPU virtual space as a sparse 1:1 reservation backed
per 64 KiB page by either an imported host allocation or a VRAM placed resource;
drive residency from decoded command buffers and D3D12's own explicit signals,
never from page faults. Translate RDNA2 to HLSL/DXIL ahead of time, cache
aggressively, and treat large-PSO compilation as a background scheduling
problem. Do **not** mirror the whole pool: make VRAM a dirty-tracked cache for
pages the GPU actually touches, with write marks emitted by the translated
shaders. Expect the first playable frame long before the first correct frame,
and expect the remaining work to be dominated by descriptor/ABI details, not by
bandwidth. `11-implementation-plan.md` turns this into work items, gates and
phases; every change must name one.

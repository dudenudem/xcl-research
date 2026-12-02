# 03 — Unified memory: the core problem

## 1. The console model

### 1.1 One address space

On the console, a GPU virtual address **is** a CPU virtual address. There is no
translation layer visible to the title: if the CPU writes `*(u32*)0x1ce1f4c000`,
the GPU reading address `0x1ce1f4c000` sees those bytes. **[E]** (five-star,
ScarlettVI and XCL independently state this; it is also implied by
`D3D12ConfigureVirtualMemoryX` reserving one range used by both.)

This is stronger than "shared memory". It is *identity*: pointer arithmetic,
descriptor addresses, and shader constants are all valid on both sides.

### 1.2 Pages, frames, aliases

| Unit | Size | Notes |
|---|---|---|
| GPU page | 64 KiB | mapping granularity |
| Physical frame | 4 KiB | 16 frames per page; page index = frame >> 4 |
| Page index | 21 bits | 2^21 × 64 KiB = 128 GiB of page space |

Titles allocate physical pages (`XMemAllocatePhysicalPages`), then map them at
chosen addresses (`XMemMapPhysicalPages`, `XMemMapPhysicalPagesScatter`).
Mapping the same frame at two addresses aliases it. **[E?]**

### 1.3 The two-window pattern

A typical title reserves **two** ranges of the same size:

```
CPU-accessible reservation   xmemFlags 0x21, PAGE_READWRITE
  [ 0x...0000 .. +16/24 GiB )        ← pages are mapped here

GPU-only alias reservation   xmemFlags 0x3, PAGE_NOACCESS|PAGE_GRAPHICS_NOACCESS
  [ 0x...0000 .. +16/24 GiB )        ← same physical pages, GPU cache attributes
```

The title maps pages only into the CPU range and addresses the GPU at the same
offset in the alias (`gpu = cpu - cpu_base + gpu_base`). **[E?]**

Consequences:

- The CPU sees the bytes normally.
- The GPU sees them with `PAGE_GRAPHICS_*` cache behaviour (coherent, no-cache,
  write-combined variants).

The two ranges have different *protections* for the same physical memory.
Public GDK docs refine the rule: the same pages may be mapped multiple times
with different protections, but the mappings must specify identical caching
attributes — `PAGE_NOCACHE` or `PAGE_WRITECOMBINE`, with coherent implied when
neither is given. So the alias must not differ in cache policy. Whether
`PAGE_GRAPHICS_*` is itself a cache attribute is Q5. **[E]**
([`XMemMapPhysicalPages`](https://docs.xbox.com/reference/system/xmem/functions/xmemmapphysicalpages))

```mermaid
flowchart LR
  subgraph Guest["Guest GPU VA (identity)"]
    C["CPU range (PAGE_READWRITE)"]
    G["GPU alias (PAGE_GRAPHICS_*)"]
  end
  C -->|same 64 KiB page| P[(physical frame)]
  G -->|same 64 KiB page| P
```

### 1.4 What titles do with it

Observed in one retail title: **[E?]**

- A **6.1 GiB streaming pool** (99,776 pages) reserved, then mapped piecewise.
- A **2.2 GiB graphics heap** for render targets/UAVs, committed directly.
- A **~3.5 GiB resource reservation** where streamed textures live; pages are
  chosen by the title, not necessarily contiguous.
- ~57,000 `XMemMapPhysicalPages` calls in the ten seconds after a load point.
- ~250,000 textures created over reused streaming memory.
- DirectStorage requests whose destination is a **list of frame numbers** (one
  per 64 KiB page) and a byte offset — i.e. scatter directly into the pool.
- The 6.1 GiB pool is the same pool the title exposes as **Texture Streaming
  Quality** (Low on Series S, Medium elsewhere); the 2.2 GiB heap backs render
  targets, the BVH and the 4K UI composite. **[E]**
- Streamed payloads are **the resource format resources**: two page-layout words (system and
  graphics), a 512-byte base shifted 0–15 bits, and up to 127 pages in each of
  nine size classes. The title allocates whole pages and inflates DEFLATE
  directly into them; a body may end inside its last page, which is
  zero-filled. PC builds address system pages at `0x5000_0000` and graphics
  pages at `0x6000_0000`; the console bases differ but the split is the same
  idea. **[E]** (`resource.rs`)

Why: memory budget, defragmentation, aliasing (a texture and its mips, or two
views of one buffer), streaming without copies, and avoiding TLB shootdowns.
On a console this is cheap because the GPU page tables are the only translation
and the CPU can maintain them directly.

### 1.5 What the guest tells you (the important part)

Because the guest is D3D12, it declares its memory intent explicitly:

| Signal | What it tells you |
|---|---|
| Heap type / flags | GPU-local vs CPU-visible vs readback |
| `Map` / `Unmap` | CPU is about to write / has finished writing |
| Resource state / barrier | which side will read or write next |
| `Write*BottomOfPipeX` | GPU writes a value the CPU may poll |
| `Wait*ValueX` | queue depends on a CPU-written value |
| Fence signal/wait | submit boundary |
| `CreateResourceAtGpuAddress` | this resource lives at this guest address |
| `CopyPageMappingsBatchX` | page table changes, ordered after prior queue work |
| Root descriptor / V# | exact address range the shader will touch |

### 1.6 The guest's own budget manager

The page table is not the top of the guest's memory stack. The title also runs
`resource-cache`, a VRAM budget in front of resource creation:

- ceiling derived from reported VRAM: **3 GB base**, multiplied by the
  "Extended Texture Budget" slider as $(value/12)+1$, written into an 80-entry
  VRAM-threshold table; **[E?]**
- **demand-only eviction**: nothing is released by distance, age, or idleness;
  standing still leaves the pool pinned at 99.7–100%; **[E]**
- saturated pool on 10–12 GB cards → **1.6–1.7 s synchronous evict/load stalls**
  (66-minute trace; 9,093 → 10,486 MB working set); **[E]**
- `ConfigStreamingEngine` exposes separate `PhysicalStreamingBuffer` and
  `VirtualStreamingBuffer` values (252/1000 in one profile, 2424/0 in another;
  MB, **[I]**), so physical and virtual residency are budgeted separately.
  **[E?]**
- Fixed object pools (`atPoolBase`) are the other hard cap; exhaustion is a
  named fatal (`"<name> Pool Full, Size == N"`), sized from `gameconfig.xml`.
  **[E]**

**Console budget source (2026-11-28).** The console build asks
`XMemGetWorkingSetStatistics` (`0x2000000a` twice, comparing field `+0x4c`
between snapshots; FSR's `0x20000001`). The upscaler reads `+0` as the limit
and `+8` as used and proceeds only while the difference exceeds 100 MiB
(`[rdi]-[rdi+8] > 0x6400001`). XCL answers both fields from
`title_memory_budget_mb` (8 GiB S / 13.5 GiB X). The console formula from those
fields to the `resource-cache` ceiling is still unknown; the PC slider formula
above is not the console one. See `analysis/R9-budget-stats.md`.

Consequence for the shim: **expose a plausible, controlled VRAM budget** (and
the console's physical/virtual split), not the host's full capacity. A guest
told it has 24 GB will size its cache for 24 GB and then fight the host for it.

### 1.7 What this changes about the signal table

The table in §1.5 is not theoretical. In the observed title, the streaming pool
is remapped ~57,000 times in ten seconds, resources are created at
title-chosen GPU addresses inside the pool, and GPU-written indirect arguments
and BVH refits use `Write*BottomOfPipeX`. The residency prepass in §5.3 has a
real, enumerable consumer.

**This is the central advantage over PS5/GNM emulation.** You never need a page
fault to discover a dependency; you decode the command buffer and the API calls.
Residency becomes a scheduling problem with perfect foresight.

## 2. The host reality

On a PC:

- GPU and CPU have separate physical memories (discrete) or a shared pool with
  different properties (APU).
- There is no identity mapping between CPU pointers and GPU VAs.
- CPU access to VRAM is write-combining at best: **21 GB/s sequential writes,
  14 MB/s reads** (measured). **[E]**
- GPU access to system memory goes over PCIe: ~28 GB/s (Gen4 x16) or ~55 GB/s
  (Gen5 x16), with ~1 µs latency.

So the console's one-pool model must be *simulated* with two pools plus a
placement policy. There is no way to make it transparent and fast at the same
time.

## 3. Four host strategies

### A. Import the game's memory directly (`OpenExistingHeapFromAddress`)

Open the section/allocation backing the guest pages as a D3D12 heap, place
buffers/resources over it, and let the GPU read system memory over PCIe.

- **Correctness:** perfect. One copy; CPU and GPU see the same bytes.
- **Implementation:** simplest. Five-star and XCL both use it.
- **Cost:** first-touch and random access are 25–280× slower than VRAM.
- **Hard limits:** section views > 1 GiB are refused (`E_INVALIDARG`); use
  per-1-GiB windows. Heaps from file mappings are **system-memory heaps**; the
  GPU's non-local budget is ~half of RAM (8 GB on a 16 GB machine). Textures in
  such heaps are restricted to **row-major layouts**, so tiled console textures
  need a detile copy into a default heap either way.
- **GPU caching:** memory the driver owns is cached by the GPU after first read;
  imported memory is not. Repeated reads stay expensive. **[E]**

### B. Shadow into VRAM (the "duplicate the pool" idea)

Keep a VRAM copy of pages the GPU uses, keep the authoritative bytes in system
memory (or vice versa), and synchronise.

- **Correctness:** requires bidirectional dirty tracking. Without it you get
  stale reads, and the failure mode is `DEVICE_HUNG`, not a wrong pixel.
- **Capacity:** a 16 GB pool plus a 16 GB shadow does not fit on 8–12 GB cards;
  even a 24 GB card has ~16–18 GB usable after the swap chain, caches, and
  driver overhead.
- **Cost:** every dirty page needs a copy. The question is only how many pages
  are dirty per frame.

### C. Sparse 1:1 GPU VA reservation

Reserve the guest's 16/24 GiB as host GPU VA (`CreateReservedResource`), split
into 4 GiB native segments, and map 64 KiB tiles on demand.

- **Benefit:** a stable guest→host VA mapping, so descriptor addresses and
  shader constants do not need per-draw rewriting.
- **Host limits measured on an RTX 5060 Ti:** 44 bits per process, 40 bits per
  resource; two 16 GiB windows (8 × 4 GiB segments) and two 24 GiB windows
  (12 segments) both fit; 0 GiB of VRAM is allocated until tiles are mapped.
  The host tile-mapping boundary was 4 GiB. **[E?]**
- **Limits:** reserved resources cannot be CPU-mapped; Windows GPU VA is still
  not the guest VA, so a translation table is needed; tile mappings onto
  cross-adapter heaps are refused; CPU/GPU coherence is not provided.

### D. Hybrid per-page policy (recommended)

Back each guest 64 KiB page with one of: imported host memory, a VRAM placed
buffer, or both (shadowed). Choose per page from observed access pattern, and
migrate on command-buffer evidence. Details in §5.

## 4. The duplication question, with measurements

The user's hypothesis: *duplicate the entire pool in VRAM + RAM, trading memory
for performance.*

**Verdict: right skeleton, wrong policy.** Duplication is a cache, not a model.

### 4.1 The arithmetic

- One full 16 GB copy at 28 GB/s = **~0.57 s**.
- At 60 fps the per-frame budget is 16.6 ms; at 28 GB/s that is **~415 MB per
  frame per direction**.
- A naive mirror that re-uploads the pool per frame = **~570 ms/frame**. Dead.
- A delta-based mirror moves only dirty pages. Typical AAA per-frame uploads are
  5–50 MB, streaming 20–60 MB, readbacks 1–10 MB. That fits comfortably.

So the design is sound **only if** dirty tracking is exact and cheap. The hard
part is not allocation; it is knowing what changed.

### 4.2 What happens without tracking (measured)

Five-star implemented `--gpu-memory-vram` (image game memory into VRAM) and
`--vram-twin-ceiling` (unsynced VRAM twins for measurement):

- The imaging path moved only 21–32 buffers (162–379 MiB); the game's 480–540
  graphics-heap buffers (457–592 MiB), the streaming pool, and every
  shader-computed address stayed in system memory — i.e. it imaged the wrong
  things.
- Because the game marks nearly all memory `PAGE_GRAPHICS_READWRITE`, nothing
  says which pages the GPU wrote; any CPU access to such a page triggered a
  **512 KiB readback after draining every queue**: **36,835 MiB read back and
  113,775 ms waited** in one session. An earlier form waited 271,640 ms. **[E]**
- Unsynced twins produced a **`DEVICE_HUNG` 30 s after the first world frame**:
  programs read counts and arguments the GPU had written up to 60 presents
  earlier. **[E]**
- Correctly synced twins were **not faster**: 149.7 → 161.6 ms (worse) in one
  scene and 303.9 → 291.8 ms (noise) in another, because the frame was bound by
  serialization, not by memory bandwidth. **[E]**

### 4.3 Where the time actually goes

In that workload:

- GPU time per world frame: ~240 ms of queue work.
- Removing ~5 M indirect-argument clamps (each with three resource transitions)
  and replacing them with ~340 K batch passes: **303.9 → 241.7 ms** and
  **149.7 → 119.9 ms**. **[E]**
- A pass's timestamp-to-timestamp time includes the drain of earlier work at a
  barrier, so "program cost" is mostly **serialization**.

**Conclusion:** at this level of emulation, VRAM residency is a second-order
optimization relative to command/binding/barrier overhead. It becomes
first-order only when a program's first-touch reads dominate, which the
measurements show is not the common case in a mature renderer.

### 4.4 When duplication *does* pay

- GPU-written data read back by the CPU every frame (readback targets, culling
  results) — but the right fix is usually to avoid the readback, not to mirror.
- Small, hot, CPU-written constant buffers — but these are better written
  directly into a persistent `GPU_UPLOAD` mapping (21 GB/s) than mirrored.
- Data sampled many times per frame from VRAM after one upload — a standard
  upload-and-resident pattern, not a pool mirror.

## 5. Recommended memory architecture

### 5.1 Guest physical space

```
Guest GPU VA (16/24 GiB, identity)
  └─ per 64 KiB page:
       state = { host_frame, vram_block?, dirty_cpu, dirty_gpu, last_use, gen }
```

- `host_frame`: a pagefile-backed section (4 KiB frames grouped into 64 KiB
  pages) or the game's own committed allocation.
- `vram_block`: an optional placed buffer in a VRAM heap, same size.
- `gen`: bumped on remap; invalidates stale descriptors/views.

### 5.2 Backing policy

| Page class | Backing | Sync |
|---|---|---|
| CPU-only (code, data, never on GPU) | host memory | none |
| GPU-only, read-mostly (textures, meshes) | VRAM | upload on first use; evict LRU |
| GPU-written (RT, UAV, indirect args) | VRAM + host shadow | download dirty pages at the guest's own fence; upload dirty pages before next GPU use |
| CPU-written per frame (constants, dynamic VB) | `GPU_UPLOAD` mapping | write directly; no copy |
| Shared read-mostly (CPU physics + GPU draw) | both | upload on CPU dirty; invalidate on GPU write |
| Aliased/reused pages | one backing, generation counter | invalidate all views on remap |

### 5.3 Coherence protocol

There is no page-fault requirement. Use the guest's own boundaries:

1. **Before a submission**, decode the command buffers; collect the address
   ranges of every bound resource, root descriptor, V#, and indirect argument.
   Upload dirty host pages in those ranges. This is a pre-pass over the recorded
   commands, not a fault.
2. **After the submission's fence**, for ranges the CPU will read (indicated by
   the next `Map`/readback/`Wait*ValueX`), download the dirty VRAM pages. Only
   those pages.
3. **On `Map`**, return the host shadow pointer; mark the range CPU-dirty on
   `Unmap`.
4. **On `CopyPageMappingsBatchX`/`XMemMapPhysicalPages`**, update the page table
   and invalidate views for the affected range; wait for the queue if the API
   is queue-ordered.

### 5.4 GPU write tracking (the missing piece)

CPU writes are trackable with page guards (64 KiB units) or `MEM_WRITE_WATCH`
(only for `VirtualAlloc` memory, not mapped views). GPU writes are not visible
to the CPU without help.

The only scalable mechanism is **write marks emitted by the translated
shaders**: every store/UAV write sets a bit in a GPU-visible bitmap for its
64 KiB page. After the submission, copy the bitmap back with the fence and
download only marked pages. Measured marking cost in one prototype: **~9 ms**
for a frame's writes, with the bitmap in system memory; keeping the bitmap in
VRAM would reduce that. **[E?]**

Without write marks, the alternatives are:

- snapshot-and-compare (costs more than it saves on large ranges),
- drain-and-read-everything (the 113 s failure above),
- never write back (wrong rendering / device hang).

### 5.5 Capacity tiers

| Host VRAM | Policy |
|---|---|
| 8 GB | streaming textures in VRAM, everything else imported; aggressive eviction |
| 12–16 GB | + render targets and indirect buffers resident; shadow only hot pages |
| 24 GB+ | full working set resident; shadow CPU-visible ranges; keep 1–2 GiB headroom |
| 32 GB+ | allow full-pool shadow for debugging/validation |

Always keep ~1 GiB free: D3D12 returns `E_OUTOFMEMORY`/device-removed otherwise,
and the driver may already be over budget from the swap chain and caches.

### 5.6 Why not just use the desktop's residency APIs?

`MakeResident`/`Evict`/`SetResidencyPriority` operate on *whole resources* the
driver owns, not on guest pages. The guest's resources are its own 64 KiB page
table, so the driver cannot make those decisions. You must own the policy.

## 6. Failure modes seen in practice

| Failure | Cause | Symptom |
|---|---|---|
| Stale VRAM | GPU wrote, CPU read shadow | wrong pixels, garbage counts, `DEVICE_HUNG` |
| Stale host | CPU wrote, GPU read VRAM | missing geometry/UI, black textures |
| Remap under live buffer | page reused while a descriptor still names it | GPU writes land in the new owner; corruption |
| Texture packing | small mips kept, next texture over large levels | views go null; albedo black |
| Device removal | `Map` readback every frame drains the queue | 12–89 ms GPU idle, 117 ms thread wait |
| Over-budget | imported heaps + upload buffers exceed non-local budget | `E_OUTOFMEMORY`, process abort |
| Guest over-commit | shim reports host VRAM, not a budget; guest sizes cache for it | evict/load stalls, then host OOM |
| Budget mismatch | guest's `resource-cache` ceiling exceeds host headroom | 1.6–1.7 s stalls at 100%, device loss under pressure |
| Overrun | desktop allocation size used instead of XG size | heap exhausted mid-load |
| Aliased descriptor | 32-bit descriptor pointer into the wrong heap | UI collapses to a diagonal line |
| Format mismatch | sRGB/UINT/typeless UAV/SRV mismatch | device removed |

All of these are documented with reproductions in five-star's `docs/`. They are
the real specification of the problem.

## 7. Open questions

1. Does any title rely on **cache-attribute differences** between the CPU range
   and the GPU alias (e.g. write-combined vs coherent)? If so, a single host
   mapping cannot reproduce it.
2. How often do titles **remap a page while a descriptor still references it**?
   The observed answer (33 times in one boot) determines how much generation
   tracking is needed.
3. Is a **GPU-side page table** (shader reads `gpu_page(addr)`) cheaper than
   per-draw descriptor rewriting? Five-star's address map suggests yes for
   shader-built pointers; XCL's flat-UMA buffer suggests a simpler win when the
   working set fits 4 GiB.
4. What is the actual **dirty-page rate** per frame in a shipping title? This
   single number decides whether shadowing is viable. Instrument before
   designing further.
5. **Which API does the title use to read its memory budget**, and what does it
   do with each value (`XMemGetMemoryBudget`? `XSystemGetDeviceType`? a DXGI
   adapter query?)? The observed 3 GB base + slider formula is a PC build; the
   console formula is unknown. See `08` Q19.

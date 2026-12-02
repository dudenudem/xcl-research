# 06 — Architecture proposal

A concrete design for a Series compatibility layer. Target: Windows 10/11 x64,
D3D12 backend (Vulkan optional). No CPU emulation.

## 1. Components

```mermaid
flowchart TB
  EXE["game.exe (PE32+ x64)"] --> LOADER["PE loader<br/>relocations, TLS, .pdata, imports"]
  LOADER --> RESOLVER["Import resolver<br/>HLE → game DLL → Windows → stub"]
  RESOLVER --> HLE["HLE modules"]
  RESOLVER --> CPU["native execution"]
  HLE --> KX["kernelx"]
  HLE --> XM["xmem / page store"]
  HLE --> XG["xg (tiling, BVH, DCC)"]
  HLE --> XR["XGameRuntime"]
  HLE --> GFX["d3d12_xs"]
  HLE --> AUD["xaudio2"]
  HLE --> INP["gameinput"]
  GFX --> CMD["command translator"]
  CMD --> DS["descriptor + root-sig layer"]
  CMD --> SH["shader pipeline"]
  CMD --> MEM["guest memory manager"]
  SH --> DXC["RDNA2 → HLSL → DXIL"]
  MEM --> IMP["imported heaps"]
  MEM --> VR["VRAM placed buffers"]
  MEM --> SP["sparse reserved VA"]
  DXC --> D3D["desktop D3D12 / Vulkan"]
```

## 2. Guest memory manager

### 2.1 Structures

```c
struct Page {                 // one 64 KiB guest page
  uint64_t key;               // guest address >> 16
  HostFrame* host;            // pagefile section + offset, or committed alloc
  VramBlock* vram;            // optional placed buffer
  uint32_t gen;               // remap generation
  uint8_t  dirty_cpu, dirty_gpu;
  uint64_t last_gpu_use;      // frame number
  uint8_t  policy;            // HOST | VRAM | BOTH | UPLOAD
};

struct Reservation {          // one XMemVirtualAlloc range
  uint64_t base, size;
  uint8_t  kind;              // CPU | GPU_ALIAS | COMMITTED
  Reservation* pair;          // CPU↔GPU alias pairing
  RangeMap<Page*> pages;      // 64 KiB granularity
};
```

- Guest VA reservation: one `VirtualAlloc2` placeholder per window; split one
  64 KiB slot lazily with `VirtualFree(MEM_RELEASE|MEM_PRESERVE_PLACEHOLDER)`
  and `MapViewOfFile3(MEM_REPLACE_PLACEHOLDER)`. Never pre-split 393,216 slots.
- Physical frames: 64 MiB pagefile-backed sections, 1,024 pages per section;
  a read-write view of each whole section is what the GPU heap is opened from.
- Aliases: `TryLocate(addr) → {section, offset}`; `CpuAddress(alias)` maps the
  GPU-only range to its CPU twin.

### 2.2 Backing decisions

| Condition | Backing |
|---|---|
| allocation has `MEM_GRAPHICS` / `PAGE_GRAPHICS_READWRITE` | eligible for VRAM |
| `Map` called every frame, small | persistent `GPU_UPLOAD` |
| written by GPU (RT/UAV) | VRAM + host shadow |
| read-only texture, streamed | VRAM, upload on first view, evict LRU |
| code/data, never bound | host only |
| page remapped while views live | bump `gen`, invalidate views |

### 2.3 Residency pass (per submission)

```
for each command in list:
    for each bound range R (VB/IB/SRV/UAV/CBV/root/indirect):
        for each page P in R:
            if P.dirty_cpu and P not in VRAM: upload(P)
            if P.dirty_cpu and P in VRAM:     upload(P)
            if P.gen != view.gen:             invalidate(view)
        mark P.last_gpu_use = frame
for each GPU-written range:
    ensure VRAM backing; record for post-fence download
```

This is O(pages touched), not O(pool). It uses the command stream, not faults.

### 2.4 Coherence protocol

| Event | Action |
|---|---|
| `Unmap` on a mapped resource | mark range CPU-dirty; no copy yet |
| next draw/dispatch binding it | upload dirty pages |
| `Map` for read | wait the producing fence; download dirty pages |
| fence signal | release host shadow pages, advance frame |
| `Write*BottomOfPipeX` | translate to `WriteBufferImmediate`; mirror the value to host memory when the guest polls it |
| `Wait*ValueX` | translate to a fence + watcher thread, or `SetEventOnCompletion` |
| `CopyPageMappingsBatchX` | wait prior queue work; remap; invalidate views |
| `XMemMapPhysicalPages` | remap; invalidate views; zero freed pages |

**Rule:** never infer coherence from elapsed time. A timeout is an error, not a
completion.

## 3. Command translation

### 3.1 Entry points

1. Vtable wrappers for every console interface (device, queue, list, resource,
   heap, descriptor heap, fence, query heap, command signature, PSO).
2. **Force slow path**: zero the wrapper's write pointer/limits so inline PM4
   recording falls back to vtable slots. (Alternative: parse the ring.)
3. Slot maps are data tables, versioned per OS build; unknown slots log
   `interface.slotN` and return `E_NOTIMPL`.

### 3.2 Recording model

Option A (recommended): **record to desktop D3D12 immediately**, translating
addresses and descriptors at call time. Simple, low latency, but per-draw CPU
cost.

Option B: **record to an internal IR**, then replay in batches. Better for
batching, list splitting, and multi-threaded translation; more code.

Start with A, keep the IR boundary so B is possible.

### 3.3 Descriptor layer

- Game descriptor heaps are 32-byte records in title memory.
- Maintain a desktop shader-visible heap; write the desktop index into record
  dword 0; mirror records into a GPU-visible window when shaders read them.
- For shader-built pointers, expose a **descriptor window** at a fixed GPU VA so
  a 32-bit heap offset indexes the record directly.
- Static samplers: hash S# words → sampler slot; build sampler heap entries.
- Raw buffer views: if a program reads a record as `ByteAddressBuffer`, write a
  raw SRV/UAV over the same bytes (typed views are a type mismatch in D3D12).

### 3.4 Root signatures

Parse `RTS0` → `RootLayout { param → SGPR offset/size }`. At each draw:
write the user SGPR block (via a 512-byte ring or 32 root constants), bind the
fallback descriptor table, set the bindless root signature.

## 4. Shader pipeline

```
container → XDAT → XBCH → FSSM
  → decode (AMD ISA tables)
  → CFG + structurize
  → IR (per-lane registers, masks, memory ops)
  → HLSL (structured, loop-guarded, write-mark instrumented)
  → DXC → DXIL → PSO
```

- **Cache key**: shader hash + translator version + DXC version + options +
  root layout + static sampler set.
- **AOT**: translate the whole pack at install/first-run; store DXIL and blobs.
- **Background**: unknown shader → stand-in PSO + job; never block the title.
- **Write marks**: every UAV/store emits `mark(page, gen)` into a bitmap; the
  residency pass reads it after the fence.
- **Fallbacks**: missing mnemonic → log + `unsupported` counter + safe no-op;
  never emit invalid HLSL silently.

## 5. Streaming

- DirectStorage: file/memory sources; zlib + BCPack (BC1/3/4/5/6H/7; BC2 and
  hardware swizzle need work).
- Destination can be a **frame list**: copy into the page store's frames
  directly, then mark pages dirty and invalidate views over them.
- GPU decompression: compressed bytes cross PCIe, decompression writes locally.
  Keep the decompressed output in VRAM.
- `XGShuffleTextureBufferForDirectStorage` equivalent: detile on upload or
  produce the console layout directly.

## 6. Presentation

- Own window (the title creates one via `user32`, which on PC is fine).
- `PresentX` → flip-model swap chain.
- `SetFrameIntervalX`/`ScheduleFrameEventX`/`WaitFrameEventX` → a frame clock
  with tokens; support 60/120 Hz and uncapped.
- Do not drain the queue at present; throttle to N frames in flight.
- Readback: async on a private queue, one frame late.

## 7. Milestones

| Stage | Deliverable | Acceptance |
|---|---|---|
| M0 | PE loader, resolver, stubs, VFS, logging | a test PE with console imports loads and runs; every missing import reported |
| M1 | kernelx + xmem + page store + null D3D12.X | title reaches its first frame with a cleared window; no crash on unknown calls |
| M2 | D3D12.X device/queues/lists/resources | a test triangle renders through the shim |
| M3 | Shader container + RDNA2→HLSL + PSO | 100% of a retail pack translates; a captured VS/PS pair draws correctly |
| M4 | Descriptors + root signatures + textures | a real draw samples a real texture with correct format/swizzle |
| M5 | Memory residency + streaming | a real level loads and renders without device removal for 10 min |
| M6 | Compute/mesh/GS/RT | all stages of the pack translate and at least one draw of each renders |
| M7 | Performance | frame time within 2× of the console-equivalent GPU; no >100 ms stalls |

## 8. Risk register

| Risk | Impact | Mitigation |
|---|---|---|
| D3D12.X vtable maps are wrong/incomplete | crash | data-driven tables, log unknown slots, per-build overrides |
| Hardware-only shaders (no DXIL) | graphics blocked | RDNA2 recompiler (already required) |
| Root signature/user SGPR layout unknown | nothing binds | parse `RTS0`; derive from title exe; test with captured draws |
| Descriptor ABI mismatch | wrong resources, device removal | 32-byte records + bindless + raw views; validate with debug layer |
| Texture aliasing/streaming edge cases | corruption | generation counters, view rewriting on release, grace periods |
| VRAM budget | OOM/device removal | policy tiers, headroom, eviction |
| Compile-time stutter | unplayable | AOT + background + `-O0` + caches |
| Anti-tamper | blocked | out of scope; document |
| Encryption | cannot load retail | require unpacked owned files |

## 9. Non-goals

- Decrypting XVC/MSIXVC or bypassing DRM.
- Xbox Live services (offline subset only).
- Xbox One (XDK/D3D11.X) — separate layer.
- Bit-exact GPU behaviour (cache attributes, DCC, precise tile swizzle) where
  the host cannot express it.
- CPU emulation.

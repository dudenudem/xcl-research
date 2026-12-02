# 02 — Graphics: D3D12.X in practice

## 1. Device creation

`D3D12XboxCreateDevice(adapter, params, riid, out)` with a 0x50-byte parameter
block. Observed values from one retail title: **[E?]**

| Offset | Field | Value |
|---|---|---|
| 0x00 | Version | 0x00020004 |
| 0x08 | GraphicsCommandQueueRingSizeBytes | 1 MiB |
| 0x10 | pOffchipTessellationBuffer | null |
| 0x18/0x1C | Graphics/ComputeScratchMemorySizeBytes | 0 |
| 0x20/0x24 | DisableGeometryShaderAllocations / DisableTessellationShaderAllocations | runtime bytes |
| 0x28 | DisableDXR | 1 |
| 0x30/0x38 | pDXRStackBuffer / DXRStackBufferOverrideSizeBytes | null/0 |
| 0x3C | CreateDeviceFlags | 0x20 |
| 0x40/0x44 | AutoHDRPaperWhiteLevelNits / DisableAutomaticCommandSegmentChaining | 0 |

Two things matter for a shim:

- **The title sizes the command ring and scratch memory.** On PC these are
  driver-owned; the shim accepts them and allocates its own.
- **`D3D12ConfigureVirtualMemoryX` is called before device creation**, with a
  32-byte record whose dword at +4 is `ceil(size / 16 GiB) + 2`: 3 for 16 GiB,
  4 for 24 GiB. The same size is then reserved twice with `XMemVirtualAlloc`.
  **[E]** (two independent disassemblies agree; ScarlettVI and five-star)
- Slot 49 is called with `(0x11F, 1)` on newer OS builds; slot 26
  (`GetCustomHeapProperties`) is queried for heap types 1, 2, 3. **[E?]**

## 2. Memory semantics exposed by the API

D3D12.X gives the title far more control than desktop D3D12:

| Mechanism | Meaning |
|---|---|
| `D3D12ConfigureVirtualMemoryX` | reserve the console GPU VA space (16/24 GiB) |
| `XMemVirtualAlloc` with `MEM_64K_PAGES` | reserve/map 64 KiB pages |
| GPU-only alias reservation | second VA range over the same physical pages, `PAGE_GRAPHICS_*` cache attributes |
| `CreateResourceAtGpuAddress` (slot 133) | a resource whose GPU address the title chooses |
| `RegisterPagePool` (slot 74) | tell the runtime about a page pool |
| `CopyPageMappingsBatchX` (queue slot 31) | remap pages as queue work |
| `Map`/`Unmap` on a placed resource | CPU-visible pointer to the resource's own memory |
| `Write32/64BitValueBottomOfPipeX` | GPU writes a value at a GPU address |
| `Wait32/64BitValueX` | queue waits on a memory value |
| Enhanced barriers (list slot 146) | layout/access transitions |

Observed consumers in one retail title, all inside the 6.1 GiB pool:
`CreateResourceAtGpuAddress` places streamed resources at title-chosen
addresses; `CopyPageMappingsBatchX` remaps pages (~57,000 calls in ten seconds
after a load point); `Write*BottomOfPipeX` publishes indirect arguments and BVH
refit data the CPU or a later pass reads; `PresentX` follows a 4K UI composite
even when the scene is 720p. These are what the shim's prepass must enumerate.
**[E?]**

This is why a Series compatibility layer does **not** need page faults to learn
what the GPU touches: the title tells you, and the command stream enumerates
the rest.

## 3. Command lists

### 3.1 Slot shifts

Console command-list methods are not in desktop order. One measured mapping:
queries at 28–30 (desktop 52–54), `SetDescriptorHeaps` at 32 (desktop 28),
root signature at 33/34 (29/30), root arguments at 35–46 (31–42), index/vertex
buffers at 47/48 (43/44), `OMSetRenderTargets` at 50 (46), `ExecuteIndirect` at
61 (59), enhanced `Barrier` at 146. **[E?]**

A shim needs a **slot map per interface**, not a generic forwarder. Getting one
wrong corrupts state or crashes.

### 3.2 Inline recording

The title compares the list's write pointer (`+0x18`) against limits (`+0x28`
before draws, `+0x30` otherwise) and, when there is room, writes PM4 packets
itself; the vtable slot is called only when there is not. **[E?]**

Consequences:

- Hooking only vtable methods **misses most commands**.
- Five-star's fix: the wrapper is 4 KiB and zeroed, so the write pointer and
  limits stay 0 and every inline command falls back to a slot. **[E?]**
- The alternative is to parse the PM4 ring directly. That is more faithful but
  far more work; no public project does it end-to-end for graphics.

### 3.3 List lifetime

- Lists may be reset on an allocator that still backs another recording list;
  the desktop rejects this (`E_INVALIDARG`), so the shim keeps a spare allocator
  per game allocator. **[E?]**
- A list whose `Close` failed is refused by later `Reset`; the shim swaps in a
  new desktop list behind the wrapper. **[E?]**
- A memory wait recorded after work **splits the list**: close the desktop
  list, start another on the same allocator, replay the binding state
  (heaps, roots, pipeline, topology, buffers, targets, viewports, scissors,
  blend, stencil, depth bounds). **[E?]**

## 4. Descriptors

On the console, a descriptor is a **32-byte hardware record** (T#/S#/V#) in
title memory, and a CPU or GPU handle is simply the address of that record.
`GetDescriptorHandleIncrementSize` returns 32 for the main heap; console-only
type 4 may return 0. **[E?]**

This breaks the desktop model, where descriptors are opaque driver memory. Two
workable approaches:

1. **Translate on write.** The shim writes a desktop descriptor into its own
   heap and stores the desktop index in dword 0 of the game's 32-byte record.
   Copies of records carry the index. Programs that read a record directly must
   be translated to read the index instead. **[E?]**
2. **Bindless mirror.** Keep a GPU-visible mirror of the records and translate
   descriptor loads in the shader to indirect lookups. XCL uses SM 6.6
   `ResourceDescriptorHeap` with a bindless root signature. **[E]**

The second is cleaner for shaders that build their own V#s from 32-bit
addresses; the first is closer to the console ABI and avoids shader-side
indirection.

Observed details:

- The game's shader-visible heap can hold **1,245,184 descriptors**.
- Textures use tiled console layouts; a texture's allocation size is the **XG
  layout size**, not the desktop driver's size. Using the desktop size overruns
  the game's fixed 2.2 GiB heap and aborts the load. **[E?]**
- Static samplers are baked into the shader's S#; the shim must materialise
  them in a sampler heap keyed by a hash of the S# words. **[E?]**

## 5. Root signatures

The console serialises a versioned root signature with an `RTS0` block;
`D3D12SerializeVersionedRootSignature` drops console flag bits above 0xFFF
before forwarding. **[E?]**

The runtime then maps parameters into **user SGPRs**:

- graphics: starting at s8; compute: starting at s4;
- a descriptor table occupies one SGPR (a 32-bit heap offset);
- root constants occupy one SGPR per 32-bit value;
- a root CBV/SRV/UAV occupies two SGPRs (64-bit address).

Translated shaders expect exactly this layout. The shim must parse `RTS0` into a
`RootLayout`, write the user SGPRs at each draw/dispatch, and pass them as a
root constant buffer or a user-data ring. **[E?]**

Observed cost: user data via a 512-byte ring block costs ~130 ns per draw; via
32 root constants, 30–47 ns. **[E?]** This is a real per-draw cost at millions
of draws.

## 6. Pipelines

- Multiple console-only create variants (five seen in one title), plus
  serialization/deserialization.
- The console compiler emits Arden ISA; on PC the shim must translate the
  shader and create a desktop PSO.
- **Non-blocking creation is mandatory.** A pipeline whose shaders are not
  compiled yet needs a stand-in immediately and a background build; otherwise
  the title stalls or times out. XCL does exactly this. **[E]**
- Cache: disk cache keyed by shader/translation identity; driver blobs saved
  for pipelines that take ≥250 ms; huge pipelines get a one-wide lane and a
  3 GB free-commit gate. **[E]**

## 7. Barriers

The title uses **enhanced barriers** (`D3D12_BARRIER_GROUP`, list slot 146) and
queues them in its context, flushing 1024 buffer + 1024 texture barriers at a
time. **[E?]**

Translation strategy that works:

- Give every desktop resource a **home state** derived from its flags/initial
  layout (depth → `DEPTH_WRITE`, RT → `RENDER_TARGET`, UAV → `UNORDERED_ACCESS`).
- On a barrier, transition from the state the resource is in *on this list* to
  the guest's after-state; ignore the guest's before-state.
- Buffer transitions become UAV barriers; layout-preserving access changes
  become UAV barriers only when either side has UAV access.
- At `Close`, move every texture the list moved back home, so lists can run in
  any order.
- Desktop enhanced barriers are hard to mix with legacy-created resources; the
  debug layer rejects them. Legacy `ResourceBarrier` calls are the safe target.

**[E?]** for the whole scheme (it passes debug-layer validation on a 45 s boot).

## 8. Presentation and frame pacing

- `PresentX` on the queue (slot 32) with a frame object; the shim presents a
  DXGI flip-model swap chain.
- `SetFrameIntervalX` (device slot 78), `ScheduleFrameEventX` (79),
  `WaitFrameEventX` (80) implement a frame clock with tokens.
- Observed: a title picks a refresh divider (1–4) and sets 33,333 µs at 60 Hz,
  i.e. a deliberate 30 fps cap; `WaitFrameEventX` is called three ways (wait for
  origin, take token without waiting, wait for event 2 before present).
  **[E?]**
- The shim must not drain the GPU at every `Map` or present; doing so produced
  12–89 ms of GPU idle per frame and up to 117 ms of game-thread wait. **[E?]**
- The reconstruction stage is per-console and is part of the title's own
  pipeline: base PS5 and Series X use the developer's in-house TAA at 1440p→4K, PS5
  Pro uses PSSR2, Series S uses AMD FSR Upscaling 4 at 720p→1080p. All four
  composite a 4K UI. A shim must run the title's upscaler path, not substitute
  one and assume parity. **[E]**

## 9. Shader containers (overview; details in `04`)

```
DXIL bitcode (NOBC)
  └─ XDAT  (+0x18, offsets from program header)
       └─ XBCH v3  (zlib from +0x18)
            └─ FSSM v0x101
                 ├─ code (u64 at +0xC0/+0xC8, offset from +0x10)
                 ├─ stage descriptors at +0x100, stride 0x88
                 │    HH = PAL stage: 2 ES, 3 GS, 4 VS, 5 PS, 6 CS, 7 MS/NGG
                 ├─ constant blocks: s_endpgm | N | N dwords | s_endpgm
                 └─ PC→line table, then the shader name
```

**[E]** One retail pack: 26,503 records → **26,698 FSSM programs** (12,101 PS,
9,282 MS, 2,689 CS, 2,236 VS, 195 GS, 195 ES), **44,422,713 RDNA2
instructions**, **452 mnemonics**, 0 parse errors. A 24,064-program /
28.97 M-instruction figure in earlier notes came from an older parser
generation and is superseded.

## 10. Console vs desktop: the difference table

| Area | Console D3D12.X | Desktop D3D12 |
|---|---|---|
| Address space | GPU VA == CPU VA | separate GPU VA |
| Memory | title-owned physical pages | driver-owned heaps |
| Descriptors | 32-byte hardware records in title memory | opaque driver memory |
| Root args | user SGPRs | root signature + descriptor tables |
| Command recording | vtable + inline PM4 | API only |
| Shader input | precompiled Arden ISA | DXIL |
| Presentation | `PresentX` + frame events | swap chain |
| Barriers | enhanced, console layouts | legacy/enhanced |
| PSO creation | console compiler | driver compiler |
| Queues | extra X variants | standard |

## 11. What to verify next

1. Full device/queue/list slot maps across OS builds (they shift; five-star saw
   slot 49 appear on 26100.9628+).
2. Whether every retail title contains a usable DXIL part, or whether the
   hardware program is always the only path. XCL reports both; five-star
   translates ISA.
3. `D3D12ConfigureVirtualMemoryX` semantics beyond the observed record (does it
   install a page table? affect allocation granularity?).
4. The exact `RTS0` encoding and user-SGPR packing for graphics vs compute.
5. Which console-only Create* variants map to which desktop `Create*3` calls.

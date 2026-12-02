# VIctory-xmem: reference verdict (2026-11-30)

Read-only review of `lobomfz/VIctory-xmem` (Rust, GPL-3.0-or-later) at tree
`cd811c1b`, in three passes: the GPU memory model, the driver patches, and the
app budgets/preparation. **Nothing was copied.** The code is GPL, heavily
`unsafe`, Windows-only, full of `shortcut:` compromises and constants tuned to
one title on one machine. Only ideas are recorded here, each mapped to a task.

## What it is

A D3D12-on-D3D12-on7 runtime (its own `victory-gpu` shim over host D3D12 =
vkd3d-proton under Wine) plus a **side-channel Vulkan device** (`um.rs`) and a
**patched RADV** exposing a private `VkMemoryAliasInfoRADV` ABI. The title's
64 KiB pages become `VkDeviceMemory`, CPU-mapped at the guest's own virtual
addresses, and mapped into the GPU page tables at those **same addresses**, so
shaders read guest memory in place. A per-DRM-cookie "unified memory" manager
shares alias state across every `VkDevice` in the process; each submit flushes
dirty ranges and adds every UM BO to the BO list.

## The mechanism, honestly

- Identity mapping removes per-frame copies **for mapped pages only**; the
  shadow-copy path (host copies, write-watch, guard-page faults) is the fallback
  and the in-place path is gated.
- A second, software page store (`memory.rs`) handles shaders that compute raw
  addresses (BVH): a 2^21-entry 64 KiB directory, 64 MiB arenas, a fault queue
  bounded at 128 pages/frame, and a 3 GiB cap. This is the same shape as our
  T-111, independently arrived at.
- No D3D12 residency API: resources are resident at creation. VRAM admission is
  "BAR reachable − 12 GiB, floor 1 GiB"; eviction is a percentage-band idle-time
  policy (80/86/92 % → 600/4/2/1.2 s, caps 192/384/512 MiB); a pool moves to
  VRAM before its first write-combined map.
- Preparation is a resumable, process-isolated, per-pipeline warm of ~84,000
  pipelines (done/bad lists, 45 s hang timeout, memory-derived worker count:
  10 during play, 21 standalone). The ~6 GiB cache is on disk, not VRAM.

## Against our long-term plan

| Concern | VIctory-xmem | Our plan / task |
|---|---|---|
| Guest VA identity | Enforced by a patched driver | T-121/T-090: guest budget + shared path on stock vkd3d |
| Sparse/at-address memory | 64 KiB directory + fault queue + arenas (`memory.rs`) | T-111: drive the page store from the dispatcher |
| Residency/eviction | Band idle-time eviction, no D3D12 API | T-108 (wire publish/gate), T-033 (tier, done) |
| Copy ordering | Copies placed in the list; snapshot-at-prepare | T-070: batching, home state, real waits |
| Preparation | Bounded prefix, resumable, process-isolated | T-077, T-121, T-161 (worker memory bound) |
| Console budgets | 13.5 GiB X / 7,776 MiB S reported | T-090 (done), T-091 (profile adaptation) |
| Driver | Private RADV ABI, fork | **Not adopted**: stock vkd3d is the product constraint |

## What is useful (tasked or noted)

1. **Address-stable guest VAs** confirm T-121/T-090: keep guest addresses
   stable and translate at the descriptor/ABI boundary; do not turn guest RAM
   into BAR memory (every CPU access would become a write-combined PCIe access).
2. **64 KiB page directory + bounded fault queue + fixed arenas** is the T-111
   shape; implement independently, with our own granularity and cap, and the
   zero-page fallback (reads zero, stores dropped) for unmapped guest pages.
3. **Eviction bands with hysteresis** inform T-108's pressure curve; our
   explicit budgets remain stronger than their DXGI-query model.
4. **Copies at their command-list position and snapshot-at-prepare** are the
   T-070 concerns; evaluate on the captured scene, not by porting code.
5. **Resumable, process-isolated preparation with hang timeouts and a
   memory-derived worker count** is T-077/T-161's target; their done/bad lists
   and 45 s timeout are the right shape.
6. **Wine view-lookup rbtree**: if our title creates many mappings, audit the
   wineserver's linear view scan (the `viewtree` Wine name suggests it is
   already carried); measure before doing anything.

## What is not adopted

- The private RADV ABI, `MAP_FIXED` over the guest range, the shared
  per-cookie UM state, and the global L2-writeback change: incompatible with
  stock vkd3d, a maintenance and safety trap, and exactly the driver fork our
  architecture avoids.
- The shadow-copy runtime and its heuristics (run-number-tuned constants),
  the D3D12-on-D3D12on7 shim as a base, and the "residency by DXGI query"
  model (our evidence-based residency is strictly richer).
- Any code or patch text (GPL-3.0-or-later; the Mesa patch is MIT but
  inseparable from the GPL design).

## Direction

The reference **confirms the architecture** (address-stable guest memory, a
64 KiB page store, explicit budgets, bounded resumable preparation) and
**validates avoiding the driver fork**: VIctory pays for identity mapping with
a private ABI, a pinned Mesa, a ≥4 GiB ReBAR requirement and one-machine
heuristics. The next useful work is unchanged: make memory live (T-111 →
T-108), bound the preparation (T-161 → T-077/T-121), then the run (T-146) and
the mesh path (T-042/T-044/T-118) on the synced base.

# Royalflamejlh/xcl-linux `next` — investigation (2026-11-30)

Read-only review. The repo is GPL-3.0; the vkd3d patches target LGPL-2.1 vkd3d-proton.
Nothing copied into our tree.

## What it is

- "Unofficial Linux test branch of XCL (Wine + vkd3d-proton)", default branch `next`.
- `linux/stack` is the safer branch (only what is known to work); `next` is `linux/stack` plus:
  - **528 open upstream pull requests merged at once** (every one that still merged and compiled
    on 2026-11-30), not individually tested;
  - ports from other projects behind switches (compile budget, texture release, title PSO cache,
    image patches);
  - **its own vkd3d-proton**: submodule `third_party/vkd3d-proton` at **`71cae091`** — the same
    commit our vkd3d build uses — plus six patches in `linux/vkd3d/`, built by
    `linux/build-vkd3d.sh` (mingw-w64 + meson, installs `d3d12.dll`/`d3d12core.dll`).
- Claimed status (RTX 4060 Ti 16 GB, Wine 11.21, NVIDIA 615.71.09): the world loads and is
  visible with artifacts at **1–2 fps**; translated shaders take 400–900 ms of GPU time a frame;
  most runs end in a GPU hang (Xid 109) and device removal. AMD untested.

## The six vkd3d-proton patches (all off by default unless noted)

| # | What | Why | Risk / verification |
|---|---|---|---|
| 0001 | `from_iface` helpers no longer compare `lpVtbl` with their own tables | XCL adopts D3D12 objects by replacing their vtable; stock asserts on heaps/resources/descriptor heaps/root sigs/PSOs/query heaps/command signatures/fences/meta commands and refuses command lists/allocators at submit | Their kit: XCL's replaced-vtable list test passes; stock faults. Bundles/fences still told apart by their tables |
| 0002 | `VKD3D_COMMAND_POOL_RELEASE=1`: every pool reset passes `VK_COMMAND_POOL_RESET_RELEASE_RESOURCES_BIT` | a pool keeps the largest recording's memory: **10+ GB of driver memory by 121 s on the title, 2.1 GB with the release** | Off by default: one 850 s run had a thread stuck in `vkResetCommandPool` for 230 s (cause not shown); costs an allocation per recording |
| 0003 | device `SetPrivateData` of a pointer places the next heap's CPU mapping at that address (`VK_EXT_map_memory_placed`) | XCL's unified memory wants driver memory at the title's addresses (`XCL_UMA_DRIVER`); stock maps wherever the driver likes, under Wine never in the window | Relies on Wine 11.21 passing `vkMapMemory2KHR` flags/pNext through while hiding the extension — outside the Vulkan spec |
| 0004 | a compute blob with the `XSPV` header is used as the pipeline's SPIR-V as-is (dxil-spirv skipped) | a supported way for XCL to hand vkd3d-proton SPIR-V for compute | Verified same output as the DXIL it came from |
| 0005 | `VKD3D_PIPELINE_TIMING=<file>`: per compute pipeline, hash, bytecode/SPIR-V bytes, µs in dxil-spirv, µs in `vkCreateComputePipelines` | split the compile cost before deciding on a direct SPIR-V path | Diagnostic only |
| 0006 | `VKD3D_MEMORY_LOG=<file>`: per `vkAllocateMemory`/`vkFreeMemory`, per heap/resource with its memory, per sparse bind, per `SetName`, budget per heap once a second | join with XCL's resource table (`XCL_MEM_MAP`) to see where each object lives (card or system) | Diagnostic only; `VK_EXT_device_memory_report` unsupported under Wine 11.21 |

## Their measurements that matter to us

- **dxil-spirv is 1.3–2.0 % of compute pipeline time**; the driver is the cost (median 785 ms,
  p90 8.7 s, slowest 148 s; 101 pipelines ≥ 256 KB of DXIL took 61 % of driver time). A direct
  SPIR-V path saves little; the driver dominates.
- vkd3d-proton's cache held 231 KB for 1,210 pipelines — it keeps shader module identifiers, not
  SPIR-V; with the driver's cache empty every pipeline is converted and compiled again.
- **Command pools retained 10+ GB of driver memory by 121 s** on the title; the release bit cut
  it to 2.1 GB (with a hang risk).
- Placed heap mapping works on their Wine/NVIDIA, enabling driver memory at title addresses.

## Relevance to our fork

| Patch | Our problem it touches |
|---|---|
| 0006 memory log | The blind spot in every memory investigation (prep workers, page store, title): per-allocation placement. Highest diagnostic value |
| 0002 command pool | Driver memory retention (10+ GB) — a candidate for title-side memory and pressure, separate from prep |
| 0003 placed heap | The view-window/UMA path (T-185): whether driver memory can sit at the title's addresses under Wine |
| 0001 vtable acceptance | Whether our stock vkd3d build accepts XCL's adopted objects at all; our runs work, so either our HLE does not replace those vtables or the checks differ |
| 0004/0005 SPIR-V + timing | Prep/compile cost; their numbers say the driver, not dxil-spirv, is the cost |

## Caveats

- `next` is explicitly a test branch: 528 untested PRs merged; a regression can come from any.
- NVIDIA-only measurements; AMD/RADV untested. Our host is AMD/RADV.
- 0003 depends on Wine behavior outside the Vulkan spec; our Wine build differs from theirs.
- The world being "visible" there is at 1–2 fps with GPU hangs — the claim is real but narrow.
- Licenses: vkd3d-proton patches are LGPL-2.1; the repo is GPL-3.0. Carry attribution for anything
  ported; the XCL-side `mem_map.rs` is a GPL-3.0 port and needs the author's attribution.

## Decision (owner, 2026-11-30): no vendoring

We do **not** vendor vkd3d or carry a patched vkd3d build — it is a project we do not want to
take on. The six patches are a **reference**: for each one, decide whether the effect can be
achieved on our side, must be upstreamed to vkd3d-proton, or is dropped.

- Memory log (0006): external tracing instead (amdgpu per-process fdinfo, `/proc` smaps,
  MangoHud, RADV `VK_EXT_memory_budget`, our own counters).
- Command-pool retention (0002): our side — allocator/pool reset or recreation policy.
- Vtable acceptance (0001): if stock refuses our adopted objects, change our adoption.
- Placed heap (0003) and SPIR-V blob (0004): need a vkd3d patch; drop unless upstreamed.
- Timing (0005): our own instrumentation.

## Tasks opened

- **T-188** Apply the six-patch series to our vkd3d build (same base `71cae091`) behind switches;
  measure command-pool memory, vtable acceptance, placed heap, timing, memory log on our stack.
- **T-189** Use the memory log (and an `XCL_MEM_MAP` equivalent) to trace prep/title memory and
  place the 20 GB worker and the page store in driver memory.

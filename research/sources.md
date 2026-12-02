# Sources

All links checked 2026-11-28. Where a project's documentation is the primary
evidence, the specific doc is named.

## Microsoft — official

- GDK introduction (D3D12.x only on Xbox):
  https://learn.microsoft.com/en-us/gaming/gdk/docs/gdk-dev/intro/introduction
- GDK public repository: https://github.com/microsoft/GDK
- Console-specific GDK features:
  https://devdocs.xbox.com/build/console-features/console-features-overview
- D3D12 API reference (console):
  https://docs.xbox.com/_llms/en/apis/gdk-apis/graphics-api-reference/d3d12.txt
- Mesh shader pipeline overview:
  https://docs.xbox.com/build/core-features/graphics/newfeatures/ms/ms-overview
- Sampler Feedback / SFS:
  https://docs.xbox.com/build/core-features/graphics/newfeatures/sfs/why-sf
- Ray tracing with XDXR:
  https://docs.xbox.com/build/core-features/graphics/newfeatures/raytracing
- Packaging (XVC/MSIXVC, signing, encryption):
  https://learn.microsoft.com/en-us/gaming/gdk/docs/features/common/packaging/title-packaging-streaming-install-testing
- `MakePkg`:
  https://learn.microsoft.com/en-us/gaming/gdk/docs/features/common/packaging/deployment/makepkg
- HLSL/DXC for GDK:
  https://docs.xbox.com/tools/tools-console/shadercompiler
- Xbox Wire, Velocity Architecture:
  https://news.xbox.com/en-us/2020/07/14/a-closer-look-at-xbox-velocity-architecture/
- Xbox Wire, full RDNA2:
  https://news.xbox.com/en-us/2020/10/28/a-closer-look-at-how-xbox-series-xs-integrates-full-amd-rdna-2-architecture/
- Digital Foundry, Series X specs:
  https://www.digitalfoundry.net/articles/digitalfoundry-2020-inside-xbox-series-x-full-specs
- Hot Chips 2020, Xbox Series X architecture (PDF):
  https://hc32.hotchips.org/assets/program/conference/day1/HotChips2020_GPU_Microsoft_Jeff_Andrews_v2.pdf
- IEEE Micro, "The Xbox Series X System Architecture":
  https://www.computer.org/csdl/magazine/mi/2021/02/09354509/1reXye1VpFC

## Microsoft — Windows/D3D12 background

- `D3D12_HEAP_TYPE`: https://learn.microsoft.com/en-us/windows/win32/api/d3d12/ns-d3d12-d3d12_heap_type
- `D3D12_GPU_VIRTUAL_ADDRESS`:
  https://learn.microsoft.com/en-us/windows/win32/direct3d12/d3d12_gpu_virtual_address
- `D3D12_FEATURE_DATA_GPU_VIRTUAL_ADDRESS_SUPPORT`:
  https://learn.microsoft.com/en-us/windows/win32/api/d3d12/ns-d3d12-d3d12_feature_data_gpu_virtual_address_support
- Memory management strategies:
  https://learn.microsoft.com/en-us/windows/win32/direct3d12/memory-management-strategies
- Sampler Feedback spec:
  https://microsoft.github.io/DirectX-Specs/d3d/SamplerFeedback.html

## Reverse-engineering / reimplementation projects

### XCL — Series X|S → Windows compatibility layer

- Repository: https://github.com/xcl-dev/xcl
- Design spec: https://github.com/xcl-dev/xcl/blob/main/docs/specs/2026-11-20-xcl-design.md
- Handoff / measurements: https://github.com/xcl-dev/xcl/blob/main/HANDOFF.md
- Key sections: 5.7 (D3D12.X), 5.7a (shader container), 5.7b (recompiler
  status); README "What works".

### five-star-recomp — detailed loader and D3D12.X shim

- Repository: https://github.com/ThatRecompDev/five-star-recomp
- `docs/d3d12x-shim.md` — device, queue, command list, descriptors
- `docs/physical-memory.md` — pages, frames, aliases, measured locality table
- `docs/gpu-resources.md` — textures at console addresses, barriers, formats
- `docs/shader-translation.md` — execution model, control flow, loop guards
- `docs/rt.md` / raytracing docs — BVH

### ScarlettVI — sparse GPU VA and virtual-memory configuration

- Repository: https://github.com/zsy-miao/ScarlettVI
- `docs/GPU_VIRTUAL_MEMORY.md`:
  https://github.com/zsy-miao/ScarlettVI/blob/main/docs/GPU_VIRTUAL_MEMORY.md
- `docs/XBOX_DEVICE11.md`:
  https://github.com/zsy-miao/ScarlettVI/blob/main/docs/XBOX_DEVICE11.md

### TomBox / omonkeyz xbox-emulator

- TomBox: https://github.com/drycheetah84/TomBox
- Continuation: https://github.com/omonkeyz/xbox-emulator
- Cross-check notes in AnyXboxX:
  https://github.com/LooperSalty/AnyXboxX/blob/main/docs/research/tombox.md

### AnyXboxX

- Repository: https://github.com/LooperSalty/AnyXboxX
- Research docs: `docs/research/` (tombox.md, decoder differentials)

### WinDurango (Xbox One)

- https://github.com/WinDurango/WinDurango

### xvalkyrie

- https://github.com/sammwyy/xvalkyrie

### Xbox One Research Wiki

- Operating system / partitions:
  https://xboxoneresearch.github.io/wiki/operating-system/xbox-operating-system
- Wiki repository: https://github.com/xboxoneresearch/wiki

### kipters/XboxSeries — 2026 Series S architecture analysis

- https://github.com/kipters/XboxSeries
- Sections used: 2 (OS identity), 4 (hypervisor), 13 (XVIO/SRA), 15 (GPU
  shader pipeline), 16 (`xg_xs.dll`), 21 (graphics configuration)

## Tooling and reference implementations

- AMD machine-readable ISA (MIT):
  https://gpuopen.com/machine-readable-isa/
- Mesa (addrlib tiling, ACO): https://gitlab.freedesktop.org/mesa/mesa
- LLVM AMDGPU backend: https://github.com/llvm/llvm-project
- DirectXShaderCompiler: https://github.com/microsoft/DirectXShaderCompiler
- vkd3d-proton: https://github.com/HansKristian-Work/vkd3d-proton
- DXVK: https://github.com/doitsujin/dxvk
- AnyPS5 (RDNA → SPIR-V): https://github.com/boykopovar/AnyPS5
- shadPS4: https://github.com/shadps4-emu/shadPS4
- libHttpClient (XTaskQueue/XAsync): https://github.com/microsoft/libHttpClient
- FFmpeg (XMA2/Opus): https://ffmpeg.org
- Detours / retour (hooking): https://github.com/microsoft/Detours

## Title-specific (public sources; links retained locally)
- The public sources for this section name the title and its developer, so the links are not reproduced here; they are retained locally with the research notes. The claims they support are marked [E] in the documents above.
## GDK memory / ABI research

- Game OS memory manager (VirtualAlloc/heap identity, 64 KiB pages, cache rule):
  https://docs.xbox.com/build/console-features/memory/system-memory-working
- `XMemMapPhysicalPages` (flags, multi-map cache rule, 2 MiB clusters):
  https://docs.xbox.com/reference/system/xmem/functions/xmemmapphysicalpages
- `XMemVirtualQuery` (tags, commit tracking):
  https://docs.xbox.com/reference/system/xmem/functions/xmemvirtualquery
- `XMemGetWorkingSetStatistics` (partitions, structure):
  https://docs.xbox.com/reference/system/xmem/functions/xmemgetworkingsetstatistics
- Xbox `D3D12_CPU_DESCRIPTOR_HANDLE` (ptr is the descriptor address):
  https://docs.xbox.com/reference/graphics/d3d12/structs/d3d12_cpu_descriptor_handle_public
- Xbox `CreateDescriptorHeap`:
  https://docs.xbox.com/reference/graphics/d3d12/interfaces/id3d12device/methods/id3d12device_createdescriptorheap_public
- Retail `xmem.dll` call-site census:
  https://github.com/Cappi1998/LONDBackup/blob/main/docs/xmem_exe_calls.md
- Retail boot chain, stop by stop:
  https://github.com/luizwidmer/palmetto/blob/main/docs/retail_boot_chain.md
- `XMemTransferMemory` budget ledger research:
  https://github.com/zsy-miao/ScarlettVI/blob/main/docs/XMEM_TITLE_SYSTEM_TRANSFER.md
- Working-set statistics failure research:
  https://github.com/zsy-miao/ScarlettVI/blob/main/docs/XMEM_WORKING_SET_FAILURE.md

## Performance references
- `vkd3d-proton` issue #299, CPU-bound overhead:
  https://github.com/HansKristian-Work/vkd3d-proton/issues/299
- `vkd3d-proton` issue #1922, NVIDIA D3D12 performance:
  https://github.com/HansKristian-Work/vkd3d-proton/issues/1922
- Vulkan portability overhead analysis:
  http://kvark.github.io/api/3d/vulkan/2017/08/10/gfx-overhead.html
- `xcl-dev/xcl` issue #1269, huge programs and cold compile times:
  https://github.com/xcl-dev/xcl/issues/1269
- `xcl-dev/xcl` issue #1598, compute pipeline build memory and wall time:
  https://github.com/xcl-dev/xcl/issues/1598
- `xcl-dev/xcl` issue #2088, cold PSO compilation to first playable frame
  (ordered start-up manifest, workstream 1):
  https://github.com/xcl-dev/xcl/issues/2088
- `xcl-dev/xcl` issue #2443, `--precompile --pipelines` blobs rejected for
  NodeMask/static-sampler/device-flag mismatches:
  https://github.com/xcl-dev/xcl/issues/2443
- `xcl-dev/xcl` issue #2512, AMD `GetCachedBlob` references (~1 KiB):
  https://github.com/xcl-dev/xcl/issues/2512

## Notes on source quality

| Claim | Confidence | Basis |
|---|---|---|
| PE32+ x64 titles | E | loader implementations on real titles |
| D3D12.x only on Xbox | E | Microsoft GDK docs |
| GPU VA == CPU VA | E | three independent projects |
| 64 KiB pages / 4 KiB frames | E? | five-star, reproduced with Windows placeholders |
| 16/24 GiB windows | E? | two independent disassemblies |
| Inline PM4 recording | E? | one title's disassembly |
| Shader container format | E? | two projects, same layout |
| Measured performance tables | E | one project's logs (RTX 4090) |
| Host VA limits | E? | one GPU (RTX 5060 Ti) |
| Slot maps | E? | one title, one OS build |
| Preparation cache defects (adapter key, one-writer, 4 KiB gate) | E? | code read at one tree (`0fc6a2d2`); blob sizes and cold times from issue reports, not reproduced |
| ~82k pipelines rebuilt per launch | ? | title's object count (`standin.rs`) + record cap (`gfx_records.rs`); the reporter's own `N` in the preparation line is the missing fact |

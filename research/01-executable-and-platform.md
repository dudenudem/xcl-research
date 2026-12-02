# 01 — What an Xbox Series title is

## 1. Executive summary

A Series title is an **ordinary x64 PE executable** built for the GDK's console
target. It runs natively on the console's **ERA (GameOS) partition**, a
Hyper-V guest of a Windows-derived host, against a set of console DLLs. The
import surface is deliberately Windows-shaped (`kernelx`, `xmem`, `d3d12_xs`,
`xaudio2_9`, `gameinput`), which is what makes a Wine-like compatibility layer
viable.

**"Mostly Windows + Xbox libraries + a custom D3D12" is accurate at the ABI
level and misleading at the OS level.** There is no CPU emulation to do. There
is a large amount of *interface* translation to do.

## 2. Evidence

### 2.1 Binary format

- PE32+, `IMAGE_FILE_MACHINE_AMD64`; relocations, TLS directory, `.pdata`
  exception tables, delay-load imports. **[E]** (XCL's loader implements all of
  these against real titles; five-star reads the same structures.)
- Import names are ordinary PE names; ordinals occur. Resolvers need a
  data-driven alias/ordinal database because console-only exports are not in
  public headers. **[E?]**
- Signing: `MakePkg`/XCI scans and signs files and **modifies PE headers** in
  the package. **[E]** (Microsoft docs)
- Retail packages: `.xvc` (console) / `.msixvc` (PC), encrypted with a key tied
  to the testing/submission workflow. **[E]** (Microsoft docs). No public
  project decrypts them.

### 2.2 OS and partition model

Xbox One/Series run multiple OS instances under a **custom Hyper-V-derived
hypervisor**:

| Partition | Role | Basis |
|---|---|---|
| Host OS | hardware drivers, VM management, boot | stripped Windows 8-era LNM derivative |
| SystemOS (SRA) | dashboard, apps, shell | Windows OneCoreUAP derivative |
| ERA / GameOS | the running title | stripped Windows derivative, minimal |

**[E]** for the partition model (Microsoft statements since 2013; Xbox One
Research wiki; kipters' 2026 analysis). **[E?]** for build details: a 2026
Series S in dev mode reports build `26100.7010.amd64fre.xb_flt_2602ge`, i.e. a
Windows 11 24H2-era fork, with registry identity deliberately scrubbed
(`CurrentVersion` = 6.3, `EditionID` = SystemOS).

Notable consequences:

- `kernelx.dll` is the title's kernel API, not `kernel32`. It is Win32-shaped
  but not Win32.
- There is no Win32 desktop, no `user32` window manager in the PC sense; the
  title creates a window through the console's own path and presents through
  `PresentX`/frame events.
- Cross-partition I/O is hypervisor-mediated: XVIO ring buffers, GPA
  translation for shared memory, HvSocket IPC, ALPC sections for zero-copy
  framebuffer delivery. **[E?]**
- The GPU driver stack is split: `umd12ddi_arden.dll` (user mode) +
  `srakmd_arden.sys` (kernel), with shader compilation in
  `newbe_xs.dll`/`xbsc_xs.dll` and texture layout in `xg_xs.dll`. **[E?]**

**Implication for emulation:** you do not emulate the OS. You load the PE,
provide the DLLs it imports, and implement their semantics on the host. That is
the Wine model.

### 2.3 The console libraries

Observed imports across real titles and public research:

| DLL | Role |
|---|---|
| `kernelx.dll` | memory, threads, files, modules, system info |
| `xmem.dll` | `XMemVirtualAlloc`, physical pages, mapping, working-set stats |
| `d3d12_xs.dll` | D3D12.X device/queues/lists/resources/PresentX |
| `xg_xs.dll` | texture tiling/swizzle, BVH layout, DCC encode/decode, DirectStorage shuffle |
| `xaudio2_9.dll` | XAudio2, XMA2/Opus |
| `gameinput.dll` | GameInput |
| `XGameRuntime` | XTaskQueue, XAsync, XUser, XGameSave, XPackage, XSystem, XStore |
| middleware | Bink2 (`Bink2Scarlett`), XCurl, libHttpClient.GDK, AMD FidelityFX (FSR), `XboxBvhBuilder` |

**[E?]** for the exact list (from published import dumps and DLL analyses).
**[E]** that `D3D11.X` does not exist on Series: Microsoft's GDK documentation
states "On Xbox, GDK supports only D3D12.x. D3D11.x is not supported."

### 2.4 What "custom D3D12" means

D3D12.X is not a different API family. It is D3D12 with:

1. **Extra interfaces and methods** (`ID3D12DeviceX`, `ID3D12CommandQueueX`,
   `ID3D12GraphicsCommandListX`, …), appended after the desktop vtable slots.
2. **Shifted slots** in several objects; a static vtable map is required
   (five-star publishes slot tables and warns that some interface layouts are
   NDA).
3. **Console-only entry points**: `D3D12XboxCreateDevice`,
   `D3D12ConfigureVirtualMemoryX`, `PresentX`, `SetFrameIntervalX`,
   `ScheduleFrameEventX`, `WaitFrameEventX`, `CreateResourceAtGpuAddress`,
   `RegisterPagePool`, `CopyPageMappingsBatchX`, `Write32/64BitValueBottomOfPipeX`,
   `Wait32/64BitValueX`, `FlushGpuCacheRangeX`.
4. **Different calling convention for struct returns** on some slots (return
   buffer in `rcx`, object in `rdx` — the reverse of desktop). **[E?]**
5. **Application-managed GPU memory**: the title provides command-queue ring
   size and tessellation/compute scratch buffers at device creation, and
   committed resources take their memory from the title's `XMemAlloc` hook.
   **[E?]**
6. **A single GPU/CPU address space** (see `03-unified-memory.md`).

The public desktop IIDs are often reused: one title passes
`5405c344-d457-444e-b4dd-2366e45aee39`, the desktop `ID3D12Device11` IID, to
`D3D12XboxCreateDevice`. **[E?]** That is convenient: forward-the-same-IID
works for many objects, but vtable slots beyond the desktop range are console
only.

### 2.5 Shader compilation in the OS

The retail OS ships the compiler stack on the `M:` overlay:

- `newbe_xs.dll` (26 MB): Arden backend, 6 exports (`NB_CompileShader`,
  `NB_CompilePipeline`, `NB_CreateOptimizer`, `NB_GetRegPressure`,
  `NB_GetShaderStats`, `NB_CreatePixDwarfApi`).
- `xbsc_xs.dll`: 41 exports for pipeline compile, assemble/disassemble,
  serialize, cache compression.
- `dxcompiler_xs.dll`: Xbox DXC fork; also `CreateXdxrCompiler` (Xbox IR).
- `dxbc2dxil_xs.dll`: DXBC → DXIL for legacy shaders.

**[E?]** The chain is: HLSL/DXBC → DXIL → `xbsc`/`newbe` → Arden ISA → UMD →
KMD. The title ships the resulting ISA in its shader containers.

### 2.6 Security and DRM

- UEFI secure boot reported `NotCapable` in dev mode; trust is by catalog.
- HVCI deliberately disabled in the game partition (`IsSecureKernelRunning =
  0`) for performance; the hypervisor partition is the security boundary.
- `XVIO.SYS` and `XSraFlt.sys` are loaded by the Host OS before SystemOS and
  are not on any accessible volume.
- Retail packages are encrypted; XCI signs and rewrites PE headers.
- Anti-tamper is out of scope for an emulator.

**Boundary:** every public project works on already-unpacked, user-owned files
and explicitly refuses to implement decryption or DRM circumvention. Design the
same way.

## 3. Why this shape is good news

1. **No CPU emulation.** No JIT, no MMU emulation, no instruction-level
   correctness work. The guest runs at native speed.
2. **No OS emulation.** Only the imported DLL surface matters; unimplemented
   functions can be logged stubs.
3. **Standard graphics IR.** DXIL is a documented IR with a public validator;
   the console's native ISA is documented by AMD (machine-readable ISA XML,
   MIT).
4. **The guest declares its memory intent.** D3D12 heap types, `Map`/`Unmap`,
   barriers, and fences are explicit (see `03`).

## 4. Why this shape is still hard

1. **The D3D12.X vtable layout is partly NDA.** Slot maps must be recovered
   from binaries; a wrong slot is a crash, not an error code.
2. **The command stream can be recorded inline.** Titles write PM4 packets
   directly into the command-list ring when space allows, and only call the
   vtable slot when it does not. A shim that only hooks vtable methods misses
   most commands. Five-star's solution: give the wrapper a zero write pointer
   and zero limits so every command takes the slow path through a slot. **[E?]**
3. **Root signatures and user SGPRs.** The console runtime maps root
   parameters into user SGPRs; translated shaders need that mapping
   reconstructed from the title's root signature (`RTS0` block).
4. **Texture layouts.** Console textures are tiled/swizzled (14 2D modes, 6 3D
   modes) and may be DCC-compressed. PC heaps imported from game memory accept
   only row-major layouts, so tiled textures need a detile copy.
5. **Frame pacing is an API.** `PresentX` + `SetFrameIntervalX` +
   `ScheduleFrameEventX`/`WaitFrameEventX` with tokens. Getting this wrong
   produces a 30 fps cap, judder, or a drained GPU.

## 5. Deliverable model

```
game.exe (PE32+ x64)
  ├─ native CPU execution (no JIT)
  ├─ imports → HLE modules (kernelx, xmem, d3d12_xs, xg_xs, XGameRuntime…)
  ├─ D3D12.X → desktop D3D12 (Windows) or Vulkan (Linux/Metal via MoltenVK)
  ├─ RDNA2 ISA → HLSL/DXIL (or SPIR-V) → driver
  └─ DirectStorage/BCPack → host I/O + GPU decompression
```

Everything else is fidelity work.

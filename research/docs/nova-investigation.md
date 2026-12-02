# Nova investigation (ImperialSpy/Nova)

Read-only reference review, 2026-11-30. Nothing copied; the project is GPL-3.0-or-later with
an extra section 7(b) attribution term.

## What it is

- An experimental Direct3D 12.X layer for Xbox Series (GDK) titles on Windows PCs, written
  from scratch in Rust (created 2026-11-30, ~208 KB, 16 stars, no forks).
- It is not a fork: it replaces VIctory's `victory-gpu` entirely, and runs inside VIctory's
  loader/HLE with `victory-shader` (RDNA2→DXIL) and `victory-formats`.
- Status: incomplete; **no correct image yet**. NVIDIA-only, untested on AMD/Intel. Working:
  memory aliasing, DirectStorage writes, async submission with fences, mirrored descriptor
  heaps, shader translation + disk cache, pipelines with a D3D12 pipeline library on disk,
  draws/dispatches/mesh dispatches, placed textures detiled on the GPU, two-plane present.
  Missing: correct image, ExecuteIndirect (~2,300/frame dropped), depth views (~200k null),
  CPU-written textures, raytracing, GDS; loading is very slow (per-detile staging).

## The memory model (the reason to read it)

Every PC layer must bridge the console's unified memory and the PC's split CPU/GPU memory.
Three approaches now exist:

| Project | Bridge | Cost |
|---|---|---|
| VIctory | copies (shadows) + change detection | write watching/hashing + copies per submission |
| xcl | GPU reads system RAM | PCIe reads of hot data (its README reports ~5 fps in a newer title's 3D world) |
| **Nova** | **placement at reservation by the class the title declares** | none for graphics memory; only CPU-cached classes are tracked |

Nova's mapping from the title's protection word to a host backing
(`crates/nova-mem/src/class.rs`, `Backing::for_class`):

| Declared class | Backing | CPU→GPU |
|---|---|---|
| CPU only | plain RAM | none |
| GPU only (no CPU access) | reserved resource + tile mappings | UpdateTileMappings on the queue |
| Garlic (CPU write-combined, GPU non-coherent) | CPU-mapped card memory (GPU upload heap / ReBAR) | direct writes, no copy, no detection |
| Cached garlic / Onion (CPU cached, GPU non-coherent/coherent) | PC memory + card copy per submission ("tracked") | the only class that needs change tracking |
| Physical pages | numbered 4 KB frames / 64 KB pages; storage where first mapped (arena tile, page-heap tile, or RAM pool); CPU aliases via pagefile sections | page mappings queued on the GPU timeline |

Two details worth keeping:

- **Page mappings are timeline-correct.** `CopyPageMappings` batches are queued with the
  submission counter they follow and take effect only when the queue reaches them
  (`crates/nova-mem/src/mapping.rs`, `PageMappings::queue/reached`); the host turns each
  applied op into `UpdateTileMappings` on the same queue. A mapping never lands before the
  GPU is done with the old pages.
- **Descriptors are slot for slot.** The title's descriptor heap is the host heap, same
  indices; `Create*View` writes the host slot directly; slots the title fills by copying
  itself carry a tag, and only the slots a draw's shaders read are pulled from the tag
  source before the draw. (Their measurements: 40k descriptors/frame read by VIctory vs
  none per draw here.)

## Measurements they report (NVIDIA/Windows, 30 fps cap, incomplete frame)

- Submission: ~1 ms CPU/frame, asynchronous fence-based (was ~14 ms while it waited).
- Moving CPU-read regions out of video memory: 12 → 30 fps.
- Warm start: 718 pipelines from the disk library; compile time 1,400 → 280 CPU seconds.
- Not proven: GPU-side frame performance (image incorrect), AMD/Intel.

## Relevance to this project (xcl on Linux/Wine/vkd3d)

| Topic | Nova | Our state | Verdict |
|---|---|---|---|
| Placement by declared class | reservation-time class → backing | UMA windows + GPU-reads-system-RAM + page store (T-111); no per-class placement decision | **Adopt as an evaluation**: per-class placement is the missing lever; measure one class on our stack before designing |
| Page mappings on the GPU timeline | queued batches applied when the queue reaches them | sparse tile mapping / page store / T-134 restoration | **Adopt the semantics**: check our mappings cannot land before the GPU is done with the old pages |
| Descriptor slot mirroring + tags | title heap = host heap; tags for self-copied slots | descriptor heaps exist; self-copied slot handling is ad hoc | **Evaluate** against our descriptor path and cache accounting (T-119) |
| Warm-start pipeline library | disk cache + earlier-used prep; credits xcl and dudenudem/xcl | T-125 used-only prep, PSO disk cache (T-151 hang) | **Validation**: an independent project reached the same design; T-151 is our blocker |
| Diagnostics | per-target pixel probes every 150 frames, DRED + marker before every draw/dispatch, slot dumps | run report, stall/thread dumps | **Adopt ideas**: a pixel probe + draw marker would localize visual anomalies |
| Host/API | Windows D3D12, VIctory loader, victory-shader | Linux/Wine/vkd3d, our own HLE | Not portable; ideas only |

## What not to do

- Do not copy code: GPL-3.0-or-later with a 7(b) attribution requirement, and it depends on
  VIctory internals.
- Do not treat its performance numbers as a target: measured on an incomplete frame, one
  NVIDIA machine, 30 fps cap.
- Do not assume its class table transfers as-is: our title's XMem classes and our host
  placements (RADV ReBAR, coherent windows) differ.

## Tasks opened

- **T-178** Evaluate class-based placement on our Linux stack (one class, measured).
- **T-179** Timeline-correct page mappings for the sparse/page-store paths.
- **T-180** Per-target pixel probes + draw/dispatch markers in the run report.

## Sources

README; `docs/plano.md` (build order and the 2026-11-29 pivot); `crates/nova-mem/src/class.rs`,
`mapping.rs`; `crates/nova-gpu/src/memory.rs`; `bench/src/lib.rs`.

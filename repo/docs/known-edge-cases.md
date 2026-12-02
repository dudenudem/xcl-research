# Known edge cases and risk register

Central place for assumptions, judgment calls, and known holes that can surface as visual
anomalies or runtime failures. When something looks wrong, start here: find the symptom,
check the entries that could produce it, run the listed diagnostic before changing code.

Related: `pipeline-creation-memory.md` (problem and review), `preparation-memory-bounds.md`
(implementation and adoption guide).

Rules:
- Every change that makes a semantic judgment call, or leaves a known hole, adds an entry
  here in the same commit. The entry names the symptom it can cause and how to test it.
- Status is one of: **assumed** (unproven, watch it), **validated** (tested on the title or
  the corpus gate), **known hole** (not fixed), **reverted** (kept for history).
- Keep it current: update the status when a gate or title run confirms or refutes it.

## Symptom index

| Symptom | Check |
|---|---|
| Mesh geometry disappears / overdraw | R-01, R-05 |
| Layered, VR, or multiview output in the wrong layer/viewport | R-02, R-04 |
| Mesh primitives clipped or missing at high primitive counts | R-03 |
| World dark/black while the UI draws | P-06, P-07 |
| Wrong texture data, UVs, or sampling | R-06, R-10, R-11, R-13 |
| Artifacts at wave boundaries, derivatives or AA | R-07 |
| Shading sign/abs errors | R-08 |
| Corruption or hang after a pipeline/resource is destroyed | R-09, R-10 |
| Hang at run start with the pipeline disk cache | R-12 |
| Run exits status 3 inside a Vulkan call, no crash report | R-16 |
| Preparation memory blow-up or OOM | P-01 … P-05 |

## Rendering and codegen

**R-01 — Mesh cull/edge bits 9/19/29** (T-118 review, 2026-11-30)
Reference evidence (Mesa `ac_nir_lower_ngg.c`, `emit_ngg_nogs_prim_export`): bits 9/19/29
are **per-corner edge flags**, not cull bits; the index is 9 bits when they are in use.
CullPrimitive on the console is null bit 31, which the code already tests. The branch that
dropped primitives on 9/19/29 was not merged; the fix reverts to ignoring those bits while
keeping null-bit-31 and out-of-range culls. Symptom of the wrong reading: legitimate
geometry disappears for point/line polygon-mode draws and NGG programs that write edge
flags. Status: corrected; branch fix pending (T-177).

**R-02 — Mesh per-primitive layer/viewport** (T-118 review, 2026-11-30)
RDNA2 takes per-primitive layer/viewport from the **primitive export's second dword**
(GFX10.3: viewport `[23:20]`, layer `[19:17]`; GFX11: layer `[12:0]`), not from the
per-vertex `pos1` misc vector — that is the VS path (`ac_nir_export_position`). This tree
does not parse `PSG1`, where a mesh shader's primitive outputs live, so the branch's 0xd
mapping is inert for real signatures. Do not merge it without a real console mesh program
and a GPU gate. Symptom of a wrong mapping: layered/multiview output lands in layer 0 /
viewport 0. Status: unproven, gated on evidence (T-177).

**R-03 — Mesh 32 KiB output budget counts vertices and primitives** (T-118, `03c49111`)
The fit test and split count now include primitive index and attribute bytes. Symptom if
the accounting is wrong: primitives clipped (undercount) or excessive splitting
(overcount) near the limit. Diagnostic: records with large primitive counts; check the
split decision against the produced size.
Status: assumed (unit-tested; no GPU gate yet).

**R-04 — Mesh layer/viewport provoking vertex** (T-118, `03c49111`)
Layer/viewport are taken from the primitive's first vertex (D3D mesh provoking-vertex
rule). Symptom if wrong: per-primitive layer/viewport off by one. Diagnostic: mesh output
with differing layer per primitive.
Status: assumed.

**R-05 — Console MS in the AS slot is mesh** (T-153, `4df3fcbc`)
The console puts mesh shaders in the amplification-shader slot; they are classified as
mesh. Symptom if misclassified: mesh draws missing or executed as amplification. Status:
validated (the graphics-preparation failure it fixed no longer occurs).

**R-06 — Pixel-shader sampler base 0 and stage ABI** (post-sync review)
Sampler base and root-argument ABI are chosen per stage; PS sampler base 0 is assumed.
Symptom if wrong: textures sample the wrong descriptor or UVs shift. Diagnostic: compare a
known textured draw against the expected binding.
Status: assumed.

**R-07 — Wave32 WQM and derivative behaviour** (post-sync port)
Whole-quad-mode and derivative instructions are translated for wave32. Symptom if wrong:
artifacts at wave boundaries, AA or derivative-based effects. Diagnostic: a scene with
derivative-heavy shading.
Status: assumed.

**R-08 — VOP3 abs/neg modifiers** (post-sync port)
Operand modifiers are folded into the value. Symptom if wrong: sign or magnitude errors in
shading. Status: assumed.

**R-09 — Pipeline released while a recorded list can bind it** (T-169, known hole)
`standin_released`, `pso_release`, `TwoPassPso::drop` and `standin::Shared::drop` release
synchronously; a list recorded before the last release can still bind the pipeline. Symptom:
GPU fetches a destroyed pipeline — corruption or a hang after a scene transition.
Diagnostic: the late-release hold migration is the fix; until then treat corruption after
pipeline churn as this.
Status: known hole.

**R-10 — Destroyed resource's shared-heap views not nulled** (T-170, known hole)
Upstream nulls the destroyed resource's descriptors in the shared view heap; the merged
tree dropped that. Symptom: a stale descriptor samples unmapped memory — garbage after a
resource is destroyed. Diagnostic: look for garbage that appears after resource
destruction; the fix is the `resource_ending` port.
Status: known hole.

**R-11 — Page store granularity is 64 KiB** (T-111)
The tiled page store maps whole 64 KiB pages; sub-page "extra" tiles are outside the
contract. Symptom: stale texels for sub-page updates that the store treats as whole-page.
Status: documented limitation.

**R-12 — Pipeline disk cache blob hang** (T-151)
A ~996 KB cached PSO blob hangs the translation layer, so the cache is off by default.
Symptom: hang at run start if the cache is enabled. Status: known workaround.

**R-13 — D16 IMAGE_STORE lanes for SINT textures** (upstream PR #1194, ready)
Upstream sign-extends the lanes for signed 16-bit texture stores; this tree does not.
Symptom if a title writes signed D16 data: the stored values are wrong (unsigned or
clamped). Diagnostic: compare the store path against the PR; adopt at the next sync.
Status: known gap (upstream fix ready).

**R-14 — Mesh output 32-row packing limit** (T-118 review, 2026-11-30)
D3D12 mesh output has a second limit beside the 32 KiB byte budget: vertex and primitive
attributes must pack into 32 four-component rows in total, without mixing the two. The
branch's fit test checked bytes only, so a wide signature at the row limit would pass here
and fail pipeline validation. Symptom: the mesh pipeline fails to create for a legal-looking
record. Diagnostic: count `1 + elements + ceil(primitive_components/4) <= 32` in the fit
predicate. Status: fix pending (T-177).

## Preparation and memory

**P-01 — Budget measure must be commit, not resident** (T-172)
Under host paging, `WorkingSetSize` (resident) shrinks while committed memory grows, so a
resident-based budget under-reports. Now measured as `PagefileUsage` (anonymous resident +
swapped); never `PeakPagefileUsage` (it is the current value). Status: fixed.

**P-02 — Intra-record compiler transient** (T-172)
A single pipeline record can spike far above the 512 MB reserve inside one build; the first
live verification measured one procedural batch compute record at **13.9 GB** (commit
6.97 GB), with workers peaking 10.6–14.3 GB before exiting at the budget. Records above
4 MB DXIL or a measured 1024 MB peak build alone under a global mutex in a process that
exits. First-run gap: an unmeasured record with small DXIL runs in the parallel phase and
pays the spike; the follow-up makes unmeasured records build with concurrency 1 until a
peak is recorded. Status: fixed in part; first-run gap open.

**P-03 — Baseline inside the reserve** (T-172)
A worker whose baseline is within the reserve of its budget now ends the generation instead
of running unbounded. Status: fixed.

**P-04 — Unbudgeted preparation paths** (T-166, T-172)
The `--graphics-records` worker and the `XCL_PREPARE_WORKERS=1` title-process path had no
budget; both now route through the budgeted worker constructor. Status: fixed.

**P-05 — Run containment** (operational)
Every run executes in a user scope with `memory.max`, `memory.swap.max`, and
`memory.oom.group=1` written directly into the cgroup (the user manager rejects the
property). Guards kill the scope, never processes by shared name. Status: enforced.

**D-01 — Stage boundaries are not marked** (T-174, pending)
Until the `[STAGE]` markers land, the log does not state when preparation changes phase;
a per-thread translation-layer cache flush ("stopped creating new PSOs") was misread as
"preparation finished" during a live run. Symptom: wrong diagnosis of where a run is.
Diagnostic: use the `records processed` vs `checked for pipelines` wording and the worker
processes; once T-174 lands, grep `[STAGE]`.
Status: known gap.

**P-06 — Copies to non-UMA destinations were dropped** (T-186, branch)
`CopyMemoryToMemoryX` required both addresses inside the UMA aperture; otherwise it warned
"not in unified memory – not done" and copied nothing. The diagnosed copy is title data: a
GPU-view source (`0x119bb70000`, CPU view `0xb9bb70000`) into ordinary title memory
(`0xaa1d04f0`). Symptom: streamed textures/geometry silently missing. Fix (branch 9d6cb91e +
review fixes): translate the source, carry the copy on the CPU after the GPU fence. Status:
fix pending merge.

**P-07 — Mirror batch dropped at the 4 GiB cap** (T-185, branch)
`map_mirrors` drained an ask batch and, when a tile could not get video memory (the default
`XCL_MIRROR_MB=4096` against 24 GiB of view windows), kept only the failing tile and dropped
the rest; those tiles stayed in `MIRROR_ASKED` and never got re-queued. Symptom: permanent
zero reads through the view window — the black-world symptom. Fix (branch 7ca0c75e): keep the
whole unprocessed batch. Status: fix pending merge.

**P-08 — Driver command-pool retention** (xcl-linux `next`, reference)
An external test branch measured vkd3d-proton command pools retaining **10+ GB of driver
memory by 121 s** on the title, cut to 2.1 GB by a pool-reset release bit. Not verified on our
stack; no patched vkd3d (no vendoring). Candidate explanation for title-side memory growth.
Diagnostic: per-process amdgpu fdinfo, RADV `VK_EXT_memory_budget`. Status: unverified.

**R-15 — Stock vkd3d acceptance of adopted objects** (xcl-linux `next`, reference)
That branch patches vkd3d-proton because its `from_iface` checks reject XCL's replaced-vtable
objects on heaps/resources/descriptor heaps/root signatures/PSOs/query heaps/command
signatures/fences and refuse lists/allocators at submit. Our stock build runs, so either our
HLE does not replace those vtables or the checks differ. If stock ever refuses, change our
adoption — do not vendor vkd3d. Status: unverified.

**R-16 — A driver page fault inside a Vulkan call ends the process with status 3** (T-191, 2026-12-01)
Wine runs a Vulkan call on the thread's 1 MiB unix-call stack. A page fault there is turned
into that call's status (`handle_syscall_fault` writes the exception code to `RAX`), and
winevulkan's loader thunk treats any non-zero status as fatal (`UNIX_CALL_CHECKED` →
`ExitProcess(3)`; Wine 11.0 asserts first). The process ends on the thread that was calling
the driver — in the t146m run, `xcl-pso-pre-1` building a compute PSO — and XCL sees no
unhandled exception (`report.json`'s `crash` stays null). The run log's "on the stack" is a
heuristic scan of raw stack words, not a backtrace; a `d3d12core.dll` value inside `.data`
there (e.g. `+0x5be547`) is not a frame, and `Present` is not on the path.
The `DxgiOutput::SetDisplaySurface1: Not implemented` lines are DXVK's copy-pasted message
from `GetDisplaySurfaceData1`; the title tolerates the `E_NOTIMPL` and they are not fatal.
Symptom: a run presents normally for many frames, then exits 3 while a background PSO is
compiled; VRAM and host memory are not at a limit.
Diagnostic: `WINEDEBUG=err+winevulkan XCL_PSO_TRACE=1 XCL_PSO_MANIFEST=1`; the log must show
`Exception <NTSTATUS> in Unix call.` and the `driver compile start` line in flight on the
terminating thread. Status 0xc0000005 means a page fault in the driver (RADV), not an XCL bug.
Mitigation: the termination hook names the cold compute record in flight and appends its hash
to `pipeline-refused.txt`; the next run compiles it through the HLSL path (T-100/T-101 code
path, same as preparation refusals). A new record can fault at a new point on the following
run and is refused the same way; this converges but does not fix the driver fault itself
(upstream vkd3d-proton/RADV; no vendored build). Status: known hole, mitigated.

## Template

```
**R-NN — title** (task, commit)
Assumption / edge case:
Symptom if wrong:
Diagnostic:
Status: assumed | validated | known hole | reverted
```

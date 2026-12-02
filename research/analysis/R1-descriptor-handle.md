# R1 — descriptor-heap handle identity

## Question
Does the title place descriptor heaps at a VA it holds, and assert that
`GetCPUDescriptorHandleForHeapStart` returns that VA?

## Evidence
- Xbox `D3D12_CPU_DESCRIPTOR_HANDLE.ptr` is documented as "the address of the
  descriptor"; `GetDescriptorHandleIncrementSize` is the stride. `CreateDescriptorHeap`
  has no placement parameter. So the handle is an address, and the only way an
  equality assert passes is if the heap's storage is at the expected address.
- The tree already implements this contract: `console_heap.rs:583` takes the
  heap's bytes from the title's own allocation hook
  (`kernelx::runtime_alloc(bytes, D3D_DESCRIPTOR_HEAP)`), and registers the
  returned address as the console handle (`Heap.shadow`).
- Run log: `console descriptor heap 0x2306f0d8: 1245184 view slots at the
  title's memory 0x4c610000, shader visible` — the view heap is at title
  memory and the boot passes the assert.
- The same code rejects a sampler heap at `0x463810000`:
  `the title's memory 0x463810000 (0x800 bytes) not used (window Some(0),
  committed false)` (`last-run.log:1554`, `:1556`, `:1658`). It falls back to
  sparse VRAM and still boots, so sampler handles are not asserted.

## Why `committed false`
`title_memory` (`console_heap.rs:583`) requires `shader::readable(p, bytes)`.
`readable` (`gpu/shader.rs:206`) consults `uma.in_committed_window` then
`VirtualQuery`; `is_committed` (`gpu/uma.rs:376`) only accepts a *committed
window kind*, not a sparse page that is mapped but lazily committed. The
sampler heap allocation is in window 0, mapped, not yet committed; the view
heap happened to be committed.

## Acceptance test
For window 0, accept a range when it is `u.is_sparse(p)` and every 64 KiB page
is inside `sparse::mapped_ranges()`; a mapped sparse page is already backended,
so CPU writes need no explicit commit. Then the sampler heap stays in the
title's memory and the handle equals the expected VA. Sabotage: allocate the
view heap from sparse VRAM instead and confirm the title's equality assert
fires.

## Artifact
`$WORK/logs/last-run.log:1552-1558`, `:1658`;
`xcl/crates/xcl/src/hle/d3d12x/console_heap.rs:583-650`.

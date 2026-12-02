# R1–R9 research result (2026-11-28)

Static analysis of `title.exe` plus the local XCL tree. The
headline: **most P0 semantics are already implemented in this tree**, so the
research changes from "find out" to "verify, close the gaps, and record the
contract". Evidence below is file/line in `$SRC` and
addresses in the retail PE (image base `0x140000000`).

| Item | Status | Evidence | Residual gap |
|---|---|---|---|
| R1 descriptor handle identity | **Implemented** | `console_heap.rs:580-650` allocates console slots in title memory (`runtime_alloc(D3D_DESCRIPTOR_HEAP)`); handle == slot address; log line `console descriptor heap 0x2306f0d8: … at the title's memory 0x4c610000` | Sampler heap at `0x463810000` is rejected (`committed false`) and falls back; view/heap assert path needs a committed-title-memory acceptance |
| R2 XMemVirtualAlloc words | **Not decoded** | 23 sites, table in `R2-xmem-attribute-words.md`; `XMemVirtualAlloc` decodes with the `XMemAlloc` bit layout and ignores attrs (`kernelx.rs:919-925`) | Attribute bits `0x1/0x2/0x20/0x27/0x283/0x7/0x181` unmapped; cache/protection meaning unverified |
| R3 multi-map cache rule | **Implemented** | `kernelx.rs:216-260` CPU/GPU mirror pairing; docs: protections may differ, cache attributes must match | `NOCACHE`/`WRITECOMBINE` conflicts not detected; attrs 0x27 group mixes 0x1004/0x1404/0x2404/0x8404/0x2004 |
| R4 placeholder split | **Implemented + tested** | `kernelx.rs:3026-3045`; `placeholders.rs` | None known; keep the test |
| R5 physical pages | **Partially** | `kernelx.rs:2023-2050`, 64 KiB pages | `XMemAllocatePhysicalPages` ignores attrs (`0x180/0x280/0x380`) and has no 2 MiB cluster path |
| R6 slot 133 placed resource | **Implemented + tested** | `device_x.rs:1124`, `:1271`; alias/accounting tests `title_textures.rs:3113` | No CPU-write→GPU-read-at-alias pixel test |
| R7 TLS slot zero | **Implemented** | `loader.rs:241-246`, `tls.rs:310-349`; title reads `_tls_index` at `0x146e08b2c` (`141e1d04b`) | None; the exchange is documented and covered |
| R8 struct-return order | **Implemented** | `real.rs:880-905` `this_first`; `device_x.rs:980` | Heuristic; no fuzz corpus of struct-returning slots |
| R9 working-set stats | **Partially** | `kernelx.rs:1040-1054` writes limit (+0) and used (+8); budget 8192 S / 13824 X MB (`config.rs:117-123`) | Selector meanings (`0x2000000a`, `0x20000001`) and fields past +8 unverified; versioned size unknown |

## What this means for the tasks

- T-093's probe can drive known call sites: stats at `0x142216008/42` and
  `0x14247454e`, transfer at `0x14221608e`, virtual-alloc sites in the table.
- T-090's budget already exists as `title_memory_budget_mb`; the task is to
  cap it by headroom and log consumers, not to invent a value.
- T-091 has device type (`config.is_series_s`) already; the S/X settings diff is
  the missing half.
- V8 remains meaningful: the current code reports a fixed console budget, not a
  headroom-derived one.

## Next experiments, in order

1. Commit/accept title descriptor-heap memory: reproduce the sampler reject,
   then decide `mapped` vs `committed` as the acceptance test.
2. Decode the attribute word against one accepted site at a time; confirm
   dropping it is safe for 0x21/0x3/0x27.
3. Physical attrs: log `0x180/0x280/0x380`, implement `XMEM_2MB_CLUSTERS`.
4. Stats: selector table and canary sizes; fill the struct beyond +8 only where
   a caller reads it.
5. Transfer ledger (2 MiB units, direction 1, persistence).

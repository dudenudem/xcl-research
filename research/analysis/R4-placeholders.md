# R4 — placeholder split semantics

## Call sequence (0x141e86440)
1. `XMemVirtualAlloc(0, size, 0x42000, 7, PAGE_NOACCESS)` — reserve a
   placeholder (`0x42000` = `MEM_RESERVE_PLACEHOLDER`).
2. `VirtualFree(base, 0x10000, 0x8002)` — split (`MEM_RELEASE|MEM_PRESERVE_PLACEHOLDER`).
3. Five `XMemVirtualAlloc(addr, size, 0x20406000, 0x27, protect)` — replace each
   piece (`MEM_REPLACE_PLACEHOLDER|MEM_PHYSICAL|MEM_LARGE_PAGES`), protects
   `0x1004/0x1404/0x8404/0x2404/0x2004`.
4. Physical pages are allocated and mapped at those addresses.

Two invariants follow: a replacement must match exactly one placeholder, and a
replacement stays a placeholder after split.

## Current code
`placeholders.rs`, with the retail-shaped test at `kernelx.rs:3014`:
`xmem_placeholder_split_replace_and_coalesce` checks split without release,
replacement at the same base, refusal of a two-piece replacement, GPU visibility
of the replacement, return to placeholder via `0x8002`, and coalescing of
adjacent placeholders.

## Gap
No known functional gap. The test is the contract; keep it. The remaining
question is only the attribute word `0x27`, which is dropped (R2).

# R2 — `XMemVirtualAlloc` type and attribute words

23 call sites (`analysis/raw_xmem_sites.txt`). `rcx` address, `rdx` size,
`r8d` type, `r9d` attributes, `[rsp+0x20]` protect; `XMemVirtualAlloc` also
returns the mapped address. Every site passes a nonzero attribute word.

| Site | type | attr | protect |
|---|---|---|---|
| 0x141e1d00a (CPU window) | 0x20402000 | 0x21 | 0x4 |
| 0x141e1d039 (GPU alias) | 0x20402000 | 0x3 | 0x801 |
| 0x141e6c1a6 / 1cb (pair) | 0x20402000 | 0x3 | 0x4 / 0x801 |
| 0x141e6c273 / 451 | 0x20402000 | 0x23 | 0x2004 |
| 0x1422163ad | 0x20402000 | 0x21 | 0x4 |
| 0x145eb1fbd | 0x20402000 | 0x23 | 0x2404 |
| 0x141e8649a (placeholder) | 0x42000 | 0x7 | 0x1 |
| 0x141e8659e/d0/6600/630/666c | 0x20406000 | 0x27 | 0x1004 / 0x1404 / 0x8404 / 0x2404 / 0x2004 |
| 0x14193e220, 1d181, 1d288, 1d369 | 0x20003000 | 0x283 / 0x183 | 0x2004 / 0x22004 |
| 0x141e1d4d6 | 0x20003000 | 0x283 | 0x2404 |
| 0x1424786b9 (after slot 49) | 0x10000 | 0x283 | 0x42404 |
| 0x141d6e64f/67a, 0x145ba6c30 | 0x20403000 | 0x181 | 0x4 |

## Field interpretation
- type low bits: `0x2000` reserve, `0x1000` commit; `0x400000` =
  `MEM_PHYSICAL`; `0x40000` = `MEM_RESERVE_PLACEHOLDER`; `0x4000` =
  `MEM_REPLACE_PLACEHOLDER`; `0x20000000` and `0x40000000` console bits.
- `0x20003000` is the 2 MiB page mode: bit `0x20000000` (`MEM_2MB_PAGES`). **[I]**
- protect high bits are `PAGE_GRAPHICS_*`: `0x800` NOACCESS, `0x1000` READONLY,
  `0x2000` READWRITE, `0x8000` EXECUTE_READ, `0x20000` COHERENT, `0x40000`
  NOCACHE; `0x400` is `PAGE_WRITECOMBINE`.
- attribute word: the pair `0x21`/`0x3` marks the CPU view / GPU alias; `0x23`
  is the same pair with `0x20`; `0x27` is `0x23|0x4`; `0x7` for the placeholder;
  `0x181/0x183/0x283` appear on 2 MiB and 4 MiB paths. `0x1`/`0x2`/`0x20` are
  the likely CPU/GPU/mappable flags **[I]** (`XMEM_CPU`/`XMEM_GPU`/`XMEM_MAPPABLE`),
  `0x4` a share/commit bit, `0x80`/`0x100`/`0x200` object/allocator classes.
  **[I]**

## Current code
`XMemVirtualAlloc` (`kernelx.rs:919`) decodes the word with `XAllocAttrs`,
whose layout is the *XMemAlloc* one: every observed word has `memory_type` and
`page_size` 0, so the only field that survives is `object_type` (low 14 bits),
which the function never reads. Only the type is passed through `VirtualAlloc`
after sanitising. It works because the type carries the graphics, page-mode and
placeholder bits; the attribute word is effectively dropped, including the
CPU/GPU/mappable flags the title sets to pair its mappings.

## Experiment
Accept one bit at a time on the `0x21/0x3` pair, then on `0x27`; assert the
following call still succeeds. Acceptance: table above fully classified, no
site refused, and a conflict (`0x400` with `0x40000`) refused as the docs
require.

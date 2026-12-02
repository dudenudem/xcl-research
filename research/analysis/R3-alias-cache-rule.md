# R3 — multi-mapping cache rule

## Documented rule
`XMemMapPhysicalPages`: the same physical pages may be mapped multiple times
with different **protections**; the mappings must specify identical **cache
attributes** (`PAGE_NOCACHE` or `PAGE_WRITECOMBINE`; coherent is implied when
neither is given).

## Observed
- CPU window: type `0x20402000`, attr `0x21`, protect `0x4` (`PAGE_READWRITE`).
- GPU alias: same type/size, attr `0x3`, protect `0x801`
  (`PAGE_NOACCESS|PAGE_GRAPHICS_NOACCESS`).
- The `0x20406000` group maps the same placeholder pieces with protects
  `0x1004`, `0x1404`, `0x2404`, `0x8404`, `0x2004` — i.e. `PAGE_READWRITE`
  plus varying graphics protection and the `0x400` write-combine bit.
- `0x2404` (write-combine + graphics read-write) appears on both a physical
  map (`0x141e6c273/451`, `0x145eb1fbd`) and placeholder replacements.

## Current code
`kernelx.rs:216` pairs a CPU reservation with a later same-size
`PAGE_GRAPHICS_NOACCESS` reservation and treats the GPU view as a mirror of the
CPU view; cache bits are not compared. `sanitize_protect` strips console bits
(`0x1000_0004` → `0x4`), so the host sees one protection.

## Gap
No conflict detection: two mappings of one page with `NOCACHE` and
`WRITECOMBINE` should fail, and none does. The `0x27` group's mixed protects
suggest the title relies on per-subrange cache changes.

## Experiment
Map one page `0x2004` then `0x2404` and expect an error; map `0x2404` twice and
expect success. Record whether any title page is mapped with two different
`0x400`/`0x40000` states. Acceptance: matrix in `03` §1.3 updated with measured
pairs.

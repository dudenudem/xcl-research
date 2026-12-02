# R5 — physical-page contract

## Observed
- `XMemAllocatePhysicalPages(attrs, &count, array)` at four sites: `0x380`
  (0x141e6c22d), `0x280` (0x141e866e4, 0x145eb27a7), `0x180` (0x142216493).
  Every caller checks the BOOL; 0x14221649c additionally compares the written
  count with the request, so partial allocation is visible to the title.
- `XMemMapPhysicalPages` twelve sites; a null array unmaps (four sites).
- `XMemMapPhysicalPagesScatter` two sites.
- Sizes convert to page counts with `div_ceil(0x10000)` (`kernelx.rs:1314`),
  and the paired reservation uses `0x20402000` (64 KiB pages, mappable).

## Current code
`XMemAllocatePhysicalPages` (`kernelx.rs:2025`) forwards to
`AllocateTitlePhysicalPages` with **attrs zeroed**; `Map*` and `Free*` are
implemented; the scatter path has an extensive model test
(`kernelx.rs:3408`). Page numbers are 64 KiB indices; double-free and stale
numbers are rejected.

## Gap
Attribute words `0x180/0x280/0x380` are unread, and `XMEM_2MB_CLUSTERS` is not
implemented (the docs require clusters for mapping into `MEM_2MB_PAGES`, and the
title allocates 2 MiB pages elsewhere at `0x20003000`).

## Experiment
Log the four attrs and the allocation sizes. Allocate 32 pages with `0x280`,
map as 2 MiB, and compare with 32 single pages. Acceptance: attr table, cluster
allocation, and the existing scatter model test still green.

# Research agenda — what to answer next (2026-11-28)

Status: proposed research, not tasks. Task deltas are in
`ADDENDUM-2026-11-28.md`; this file says what to **find out** so those tasks can
be specified. Every item names the stop or gate it unblocks.

Rule: no item runs on guesses. Each produces a written artifact (table,
fixture, capture) that another worker can consume without re-deriving it.

## P0 — blocks boot (current stop: 13)

The retail boot currently stops at the first `CreateDescriptorHeap`: the title
calls `GetCPUDescriptorHandleForHeapStart`, takes `rax`, and asserts it equals a
value it already holds. Everything below is in service of the next stop, not
architecture.

### R1. Descriptor-heap address model and handle identity

**Question.** On console, is a descriptor heap placed at a title-chosen GPU VA,
and is a CPU handle therefore that VA? Public docs say the handle `ptr` is "the
address of the descriptor" and `GetDescriptorHandleIncrementSize` is the stride.
**[E]** for the field; placement unknown.

**Method.** (a) Read the public `D3D12_DESCRIPTOR_HEAP_DESC`, `CreateDescriptorHeap`
and `GetCPUDescriptorHandleForHeapStart` pages on docs.xbox.com for address
fields. (b) Fixture: create heaps of several types/sizes, record handle, compare
with prior reservations and with the value the title holds. (c) Try heap
creation inside a title-reserved VA; try handle translation with a shadow table.

**Acceptance.** Written rule mapping heap creation → handle; the title's equality
assert passes for 10,000 heaps; returning a raw host handle makes it fail.
**Unblocks:** stop 13, `02` §4, Q1/Q3.

### R2. `XMemVirtualAlloc` allocation-type and attribute words

**Question.** What do `0x20003000` (2 MiB pages), `0x20401000`, `0x20402000`,
`0x20403000`, `0x20406000`, `0x42000`, and attribute bits
`0x1/0x2/0x4/0x20/0x80/0x100/0x200/0x4000/0x40000` mean?

**Known.** 23 call sites; every site passes a nonzero attribute word; five use
2 MiB mode; one uses `0x42000` = `MEM_RESERVE_PLACEHOLDER` on PC; one uses
`0x20406000` = `MEM_REPLACE_PLACEHOLDER|MEM_PHYSICAL|MEM_LARGE_PAGES`. **[E?]**

**Method.** Map each bit against public `XMemFlags`/`MEM_*` documentation and
samples; build a table site→(type, attrs, protect, following calls); confirm by
accepting one word at a time and watching the next stop.

**Acceptance.** All 23 sites classified; shim accepts all; boot advances.
**Unblocks:** stops 1–2, 10–11; Q4/Q5.

### R3. Multi-mapping cache rule and `PAGE_GRAPHICS_*`

**Question.** Console permits different protections on two mappings of the same
page but requires identical cache attributes (`PAGE_NOCACHE` /
`PAGE_WRITECOMBINE`; coherent if absent). Which `PAGE_GRAPHICS_*` bits are
cache attributes, and what does the title actually rely on?

**Method.** Read the public `XMemMapPhysicalPages` remarks and `XMemFlags`
pages; instrument every mapping in the title: same-page aliases, protections,
cache bits. Build a conflict matrix; test a two-window fixture with
`READWRITE` + `GRAPHICS_READWRITE` and with `NOCACHE`/`WRITECOMBINE`.

**Acceptance.** A flag matrix stating which combinations must be emulated by
copies; the title's two windows work without a copy path; conflicting
combinations fail loudly.
**Unblocks:** `03` §1.3/§5, Q5.

### R4. Placeholder split semantics

**Question.** Exact semantics of `MEM_RESERVE_PLACEHOLDER`,
`MEM_REPLACE_PLACEHOLDER`, `MEM_PHYSICAL`, `MEM_LARGE_PAGES`, and
`MEM_PRESERVE_PLACEHOLDER` on Xbox for reserves inside a placeholder.

**Known.** The title reserves ~185 MiB with type `0x42000`, then carves five
sub-ranges with `0x20406000` and allocates a second physical batch. **[E?]**

**Method.** Fixture modeled on `VirtualAlloc2` placeholder rules; test split,
preserve, release, remap; record which operations keep the parent reservation.

**Acceptance.** Placeholder fixture passes; title reaches the post-map path; a
table of legal/illegal operations.
**Unblocks:** stops 10–12, Q10.

### R5. Physical-page contract

**Question.** Meaning of `XMemAllocatePhysicalPages` flags `0x180/0x280/0x380`,
page-number namespace, partial allocation, 2 MiB clusters, and ownership.

**Method.** Public docs + fixture: allocate 1/64/512 pages, map read-only and
read-write aliases, free in different orders, remap after free. Log page-number
reuse and any reset between processes.

**Acceptance.** Contract table; 64 KiB and 2 MiB fixtures pass; double-free and
stale page numbers detected.
**Unblocks:** stops 6, 11; Q10.

### R6. Slot 133 `CreatePlacedResourceX` at a title VA

**Question.** Console creates a resource at an explicit VA with state
`0xFFFFFFFF` and Xbox flag bits. How is that VA bound to the physical pages, and
what host object should back it?

**Method.** Fixture: reserve pages, place a buffer at the VA, write via CPU, read
via a copy shader, then alias the same pages elsewhere. Compare imported heap,
placed resource, and page-mapper paths.

**Acceptance.** GPU sees CPU writes at the same VA; alias reflects them; resource
destroy/unmap leaves the reservation intact.
**Unblocks:** stop 12+, `02` §2, Q9.

### R7. TLS module index 0

**Question.** The title's `/GA` allocator reads its TLS from module index 0 and
crashes when the loader puts the title's TLS elsewhere. What is the console's
TLS index allocation order, and what must the loader guarantee?

**Method.** Inspect TLS directory and `_tls_index` uses; fixture with two
modules; force index 0 and observe. Document the allocation rule for all
threads and DLLs.

**Acceptance.** Title allocator runs on every thread; index-0 assumption holds;
a fixture with three modules proves the rule.
**Unblocks:** stop 4.

### R8. Struct-return ABI sweep

**Question.** Which device/queue/list methods return structs by hidden pointer,
and in what register order? Slot 26 is `(retbuf, this, …)`, the reverse of MSVC.

**Method.** Enumerate methods returning structs from the public headers; call
each with a canary buffer on a fixture; record register order.

**Acceptance.** A per-slot calling-convention table; fixture passes for every
struct-returning method reached; wrong order is detected.
**Unblocks:** Q1, stops 7–12.

## P1 — blocks budget, storage, presentation

### R9. Working-set statistics layout and budget source

**Question.** `XMEM_WORKING_SET_STATISTICS` layout, selector meanings, and which
value the title uses to size its cache. A prior 0x78-byte write corrupted a
smaller caller buffer. **[E?]**

**Method.** Public flags list (`TITLE`, `TOOLS`, `STACK`, `KERNEL_POOL`,
`CPU_PTE`, `ALL`) and the title's three call sites/selectors
(`0x2000000a`, `0x20000001`); fixture with canaries at sizes 1–128; diff output
against `XMemVirtualQuery` and `XMemGetWorkingSetStatistics(TITLE)` while
varying allocation.

**Acceptance.** Versioned struct size/fields; no canary damage; selector table;
title ceiling explained (Q19).
**Unblocks:** Q19, `03` §1.6, A1.

### R10. `XMemTransferMemory` and the system partition

**Question.** Direction, granularity, persistence, and accounting of title↔system
budget transfer. Title uses direction 1, 2 MiB units, 16 MiB cap, and tests BOOL.
**[E?]**

**Method.** Public game-save/debugging and `XLaunchNewGame` notes; fixture with a
ledger; restart the process and check persistence; test non-2 MiB, zero, and
overdraw.

**Acceptance.** Semantics table; ledger never double-spends; restart persistence
matches docs; failure codes correct.
**Unblocks:** A1/A2, Q19.

### R11. Descriptor translation at scale

**Question.** Once handles are addresses, how do 32-byte records become host
descriptors without per-draw rewriting: translate-on-write, GPU mirror, or
bindless? Root arguments are user SGPRs (graphics s8, compute s4).

**Method.** Prototype both `02` §4 approaches on a fixture with 1.2 M descriptors;
measure write cost, table size, shader changes, and null/static-sampler handling.

**Acceptance.** Correct bind for 10k draws/dispatches; per-draw cost measured;
one approach chosen with numbers.
**Unblocks:** Q3, `02` §4–5.

### R12. SFS and DirectStorage

**Question.** Does the title use sampler feedback and scatter DirectStorage, and
what are the residency/decompression contracts? `DStorageGetFactory` returning
null is already fatal.

**Method.** Import/call-site census for `dstorage_xs.dll` and SFS APIs; capture
requests; fixture that scatters a compressed block list into 64 KiB frames.

**Acceptance.** Request/decompression table; fixture reproduces a scatter load;
SFS tiles tracked or explicitly unsupported.
**Unblocks:** Q10/Q13/`04` payload work.

### R13. Presentation, composition, HDR

**Question.** `PresentX` + frame events + tokens; 4K UI composite; HDR/SDR
metadata; MPO tier 3. What does the title do per profile?

**Method.** Capture present sequences and frame-event timings on the target
path; enumerate swap-chain/MPO calls; test a flip-model shim at 33.3 ms.

**Acceptance.** Stable pacing at the title's interval; UI composite correct; HDR
metadata preserved.
**Unblocks:** Q15, `02` §8.

### R14. Upscaler path

**Question.** Which upscaler programs ship per profile (TAA / FSR 4), how are
FSR weights loaded, and can they translate unmodified?

**Method.** Enumerate upscaler programs; identify weight buffers; run through the
translator; compare depth/normal/motion inputs against a reference.

**Acceptance.** FSR 4 path runs without substitution; V9 green; device survives.
**Unblocks:** Q21, `09` §2.6.

## P2 — generality and confidence

### R15. Cross-title import and call-site corpus

**Question.** Which of these shapes are title-specific? One executable is not a
population.

**Method.** Run the static import/call-site census (imports, constants, slot
numbers, placeholder use) on at least two other GDK titles; diff against this
one; pick the next target by tractability.

**Acceptance.** Three-title matrix; the second title reaches the world; the
first title still passes.
**Unblocks:** G6, Q14.

### R16. Console capture oracle

**Question.** Can we obtain a console frame/HDR capture to grade against?

**Method.** Evaluate HDMI capture, in-game photo mode, and PIX for Xbox timing
captures; define a color-managed comparison path.

**Acceptance.** At least one scene with a console reference; G2 upgrades from
"regression-consistent" to "console-correct".
**Unblocks:** `14` §5, kill criterion on the frame oracle.

## Method notes

- Mine `https://docs.xbox.com/llms.txt` and the reference tree before writing a
  shim; public pages exist for `XMemMapPhysicalPages`, `XMemVirtualQuery`,
  `XMemGetWorkingSetStatistics`, descriptor handles, and more. Several XMem
  pages are still access-restricted; record which and fall back to call sites.
- Prefer a fixture title over the retail title for semantics (canaries, tiny
  budgets, forced failures). Use the retail title only to confirm reach.
- Every fixture gets a canary region and a sabotage case.
- Record build, OS, host, GPU, driver per `08` experiment log.

## Do not research now

- XVC decryption / key extraction (no public path; assume unpacked).
- Anti-tamper and Xbox Live (offline subset only).
- Full PM4 ring parser (slot fallback is sufficient until correctness).
- Perfect ISA semantics beyond corpus failures.
- A general D3D12.X slot map for every OS build (freeze per build string).

## What each result would change

| Result | Consequence |
|---|---|
| Descriptor handles are title-VA | Heap placement becomes part of the page model |
| Attribute bits are cache policies | Shims must map them, not drop them |
| Placeholder rules match `VirtualAlloc2` | Reuse host API, add tracking |
| Working-set struct is versioned | Budget reporting needs a version switch |
| SFS is unused by the title | Deprioritize SFS; keep DirectStorage |
| A second title shares the shapes | Keep architecture; raise G6 confidence |

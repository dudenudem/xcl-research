# R9 — memory budget source

## Evidence
- `XMemGetWorkingSetStatistics` has three call sites:
  `0x142216008` and `0x142216042` with selector `0x2000000a` into a 0x60-byte
  zeroed stack buffer, and `0x14247454e` with `0x20000001` (the FSR upscaler
  path, 128-byte buffer). The upscaler reads both fields: after the call it
  computes `[rdi] - [rdi+8]` (limit minus used) and compares the difference to
  `0x6400001` (100 MiB + 1).
- Public flags are `TITLE/TOOLS/STACK/KERNEL_POOL/CPU_PTE/ALL`; the structure
  is versioned (a 0x78-byte write once corrupted a smaller caller buffer).
- Current code (`kernelx.rs:1040`) writes the title budget at +0 and
  `process_private_bytes().min(limit)` at +8, returns TRUE, and already
  documents the corruption case. Budget defaults: 8192 MB (S), 13824 MB (X)
  (`config.rs:117-123`).

## Interpretation
The title takes two snapshots (selector `0x2000000a`) and compares field
`+0x4c` between them; the upscaler uses `+0`/`+8` for its 100 MiB guard. This is
the Q19 source, not an adapter query. The fixed console number explains why the
guest over-commits on a host with less headroom — exactly the V8 problem.

## Gap
The upscaler's `limit - used > 100 MiB` test is now confirmed against +0/+8, so
those two fields have a real consumer. Selector semantics and fields past +8
are still unverified; `0x2000000a` may be an allocation-class selector, not the
flag set in the public docs. The 100 MiB threshold is the value FSR's allocation
guard needs honoured.

## Experiment
Fixture with canaries at 0x50/0x60/0x78, both selectors, and varied budget;
record every field the caller reads, including `+0x4c`. Acceptance: selector table, no canary
damage, T-090 can cap the value knowingly.

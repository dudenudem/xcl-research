# R7 — TLS module index 0

## Evidence
- The title has a TLS directory (`.tls`, index at `0x146e08b2c`, callbacks at
  `0x146791a18`).
- Its allocator init reads `_tls_index` at `0x141e1d04b`, indexes
  `gs:[0x58]`, and compares a size field at `[rcx+4]`; a too-small block goes
  to the failure path at `0x141e1d57a`.
- `/GA` code in the title uses `_tls_index` rather than a fixed offset.

## Current code
`loader.rs:241` gives the executable slot 0 via `tls::take_slot_zero`
(`tls.rs:310`): it exchanges slot 0 with a carrier block in every thread, waits
20 ms for in-flight readers, then writes the title's index as 0. New threads
are exchanged in `on_thread_attach`; detached TEBs are tracked. Failure is
logged.

## Gap
None known. The 20 ms window is the only timing assumption; a stress test with
threads created during load would settle it.

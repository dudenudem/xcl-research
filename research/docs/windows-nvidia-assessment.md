# Windows/NVIDIA assessment — draft (T-187)

Status: draft for the owner; not urgent, not on the Linux run's path. Evidence dated 2026-11-30.

## What the tree shows

- The fork is 173 commits ahead of `origin/main`; the divergence is dominated by the Linux HLE
  port `2b01c433` (144 files, `bind.rs` ~11.8k changed lines, `console_heap`, `alloc_pool`,
  `eh`, sparse/real).
- There is **no `cfg(target_os)` gating** in `hle/mod.rs`, `real.rs` or `sparse.rs`: the
  `x86_64-pc-windows-gnu` build compiles the same ported HLE.
- The Windows target is **compile-only** in this fork: no Windows test lane, and
  `docs/wine-vkd3d.md` states that the Wine-specific machinery is untested on Windows.

## Consequences for Windows/NVIDIA

1. **Port drops are inherited.** The wiring the port lost — AS descriptor/view-window path,
   sparse tile mirroring, BVH walk callers (T-185), kernelx lazy-scatter and destroyed-resource
   view nulling (T-170) — is absent from the shared code, so a Windows build misses it too.
2. **Netoff ordinals are Wine's.** The module is built unconditionally when `XCL_NETWORK=0`;
   on Windows 7 x64 `getaddrinfo`/`getnameinfo` are 178/179, and 131/132 are
   `WSCGetProviderInfo32`/`Path` (T-184). A Windows title using ordinal imports is misrouted.
3. **No test evidence.** A port that replaced core HLE files wholesale has never been exercised
   on Windows/NVIDIA in this fork.

Not regressions: the prep memory bound (`PagefileUsage` is commit on Windows too), the mesh
fixes (D3D12 spec limits), the late-release hold — those are platform-independent improvements.

## Options

- **A. Restore the dropped wiring unconditionally** (T-185/T-170). Makes the shared code correct
  for both hosts; no gating; smallest conceptual surface. Recommended first.
- **B. `cfg`-gate the Linux HLE port** and keep upstream's Windows HLE. Isolates the platforms,
  but doubles the HLE surface and keeps the port's fixes from Windows; a large refactor.
- **C. Add a Windows build/test lane.** Necessary regardless of A/B: cross-compile is already
  green, but a smoke run on Windows/NVIDIA (or CI) is the only evidence.
- **D. Per-host netoff ordinals** (T-184). Small, independent.

## Recommendation

A + D + C. Do B only if a Windows smoke test shows the shared port behaves wrongly. The
port's other Windows-invisible changes cannot be judged by reading alone — a smoke lane is the
instrument.

## Acceptance

- T-185 and T-170 merged (shared code correct on both hosts).
- T-184 done (ordinal table per host).
- A Windows build+smoke lane defined (CI or a test machine) and the fork's claims updated to
  say what is tested where.
- `docs/wine-vkd3d.md` states the Windows status honestly.

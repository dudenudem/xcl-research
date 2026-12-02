# Wine and vkd3d notes — and what differs on Windows

Collected, verified facts for the Linux/Wine/vkd3d stack. Evidence: the run logs,
`prompts/agent-learnings.md` (the session traps), the T-157 isolation, the T-160/T-162
network audit, the T-161 preparation-memory profile, and the 2026-11-30 Wine view-tree
audit. Add findings here when they are Wine- or vkd3d-specific; keep the Windows section
honest about what is untested there.

## Wine

- **Stack:** GE-Proton11-14 at `~/.steam/root/compatibilitytools.d/GE-Proton11-14-viewtree`,
  Wine **11.0**, prefix `$WORK/prefix`. The `version` file is
  `1795427215 GE-Proton11-14`; the prefix registry stores no version.
- **The wineserver is a local rebuild, not stock GE:** `files/bin/wineserver` is the
  view-tree build (Wine 11.0, `server/mapping.c` with a per-process rbtree
  `view_tree` / `find_view_at_or_below`; sha256 `a5bb078a…eedfa`; 812,712 B), built from
  `~/.cache/wineserver-view-tree/pge/wine`. The stock GE binary is kept as
  `files/bin/wineserver.ge` (889.7 KiB).
- **The title creates no wineserver section views.** Its exe and DLLs do not import
  `MapViewOfFile`/`CreateFileMapping`; xcl maps the image and game DLLs itself with
  `VirtualAlloc` (`crates/xcl/src/loader.rs:60-115`). `find_mapped_view` runs only on
  unmap / committed-range / `NtAreMappedFilesTheSame`; `VirtualQuery` bypasses the server
  views. The rbtree is therefore present, correct, and not on the hot path — no patch.
- **Two Wine stacks share one wineserver name.** A stale system wineserver makes every
  GE client fail with `wine client error: version mismatch`. Before a run check
  `ps | grep wineserver`, kill the outsider (`pkill -9 wineserver`); `run-xcl.sh` uses
  the GE stack, while direct invocations may pick the system one.
- **Native overrides matter:** `WINEDLLOVERRIDES=d3d12,d3d12core,dxgi,d3dcompiler_47=n,b`.
  The prefix loads `d3d12core.dll` from `system32`, so the vkd3d version in use is the
  prefix's, not GE's — check `strings prefix/.../d3d12core.dll | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$'`
  before blaming xcl.
- **Tests:** with the native DXVK `dxgi` and no Vulkan ICD, device creation aborts the
  process (exit 5) before a test can skip. Run the Windows test binary with `dxgi=b`
  so device tests skip cleanly. Set `XCL_DXC_DIR` or DXC tests fail with
  `dxcompiler.dll not found` (a false failure).
- **`ntsync` is up** in the GE stack (log line `ntsync: up and running`).
- **gamescope** runs the title at 60 Hz; a 30.0 fps reading is the wrapper's cadence,
  never a performance result. The wrapper runs under `bwrap --unshare-net`, keeps `/run`
  for the Wayland socket and D-Bus, and masks `/sys/class/net`.

## vkd3d-proton

- **Master is the GPU build:** the prefix is on vkd3d-proton master (build `71cae091`,
  reported 3.2.0). 3.1.0 cannot prepare the title (T-157: 388/484, workers exit 3, guest
  0x2) and is exonerated from the crashes.
- **3.1.0 faults inside `vkCreateComputePipelines`** on large direct DXIL (e.g. a
  1,010,020 B `CS_RaytracingResolve`, page fault at 0x110); the same record through HLSL
  builds. Refuse by hash and route to HLSL at runtime (T-101).
- **The master (71cae091, reported 3.2.0) with all the fixes is fine:** a clean run past
  8,700 presents (T-146), and the earlier session losses were **host OOM during
  preparation, not vkd3d** (dmesg 01:55:58/02:06:53: prep workers at 7.4–7.6 GB, 62 GB RAM
  + 32 GB swap exhausted; the Hyprland session died with the OOM memcg). 3.1.0 does not
  prepare the title (T-157) and is exonerated from the crashes. Keep `vkd3d-3.1-backup/`
  for comparison.
- **`XCL_PSO_DISK_CACHE` defaults off:** a 996 KB PSO blob hangs vkd3d (T-151).
- **The DXIL cache** under the prefix reaches ~26 GB (158k files); clearing it is a
  deliberate cold-pass decision.
- **The driver retains per-pipeline allocations for big compute pipelines** until the
  worker exits (T-161: ~730 MB for 5 RaytracingResolve DXILs of 500–670 KB; 2.53 GiB peak
  on a 1/20 slice). This is vkd3d/RADV, not xcl's late-release or translator. Bound it
  with `XCL_PREPARE_WORKER_MB` (default 3072, shed-and-resume generations, 4 workers).
- **A 2 MB worker stack overflows** on a 2.5 MB DXIL; worker stacks are 64 MB.
- **Prepare >3.1's limits knowingly:** the stack's bounded builds, per-record timeout,
  `pipeline-refused.txt` and supervisor are what get past the driver faults upstream's
  simpler wait does not.

## The driver / GPU

- Discrete RADV (RX 7900 XT, 24 GB) with the standard Mesa; no ReBAR-dependent or private
  ABI (that is the VIctory-xmem path and is not ours).
- VRAM budget 91.8% of total; a run peaks ~21 GiB with the title (~6.8 GiB) plus the
  preparation (~11 GiB) plus the PSOs (~2.0 GiB).
- 24 GB-tier eviction (T-033) uses an LRU/generation policy with 1 GiB headroom.

## Running the title

- `run-xcl.sh` wraps every run in `bwrap --unshare-net --tmpfs /sys/class/net` with
  `XCL_NETWORK=0`, and now arms `ram-watch.sh` itself (MemAvailable 4 GiB, SwapFree
  2 GiB, swap growth 4 GiB; `XCL_NO_RAM_WATCH=1` disables). It synthesises the A press
  (`XCL_PRESS_A_AT=20,24,30,45`), logs to `logs/`, writes MangoHud CSV and `report.json`
  at teardown.
- **OOM history:** six concurrent shader sweeps reached ~17 GB RSS + 26 GB swap and OOM'd
  the 62 GB host; the orchestrator deaths were host OOM during preparation. One sweep at
  a time, `--threads 4`, `free -g` before launching, and always the pack
  `$GAME_DUMP/shaders.rpf`, never the dump directory (19 GB by itself).
- Sweeps: `--direct` ~2 min, `--recomp` ~14 min at 8 threads; `--sample 0` means all;
  exit 2 "no JSON report" means the sweep died, not a baseline problem. Direct baseline
  22,250/22,445.

## Windows users (untested here)

This fork is tailored to Wine, but xcl also runs on Windows. On Windows the Wine,
vkd3d-proton, RADV, GE-Proton, gamescope, ntsync, bwrap, the wineserver and the view-tree
notes **do not apply**: the title runs on the system's own `d3d12.dll`/`d3d12core.dll`,
the vendor driver's Vulkan, and the native `dxgi`. The xcl binaries are the same Windows
build; only the loader, the runtime and the driver differ. Nothing in the Wine/vkd3d
section is a requirement on Windows, and none of it has been verified there — treat the
Windows path as the upstream stack's, and record Windows-specific findings in this file
as they arrive.

## Sources

- `prompts/agent-learnings.md` — the session traps (prep, merges, runs, identity).
- `docs/preparation-first-run.md` — what a first run costs.
- T-157 (3.1.0 isolation), T-160/T-162 (network), T-161 (preparation memory),
  T-164 (Wine view tree), T-151 (PSO blob), T-033 (VRAM tier).

# Pipeline-creation memory — internal notes (machine-specific)

Companion to `pipeline-creation-memory.md` (anonymized, shareable). This file holds the
concrete environment, paths, log lines and current mitigations. Not for external sharing.

## Environment

- Host: Arch Linux, kernel 7.3.6-zen1-1-zen, Ryzen 9 5900X (24 threads), 62 GB RAM,
  `/swapfile2` 72 GB (raised after the incident; previously `/swapfile` ~31 GB).
- GPU: AMD (amdgpu), 24 GB VRAM; drivers stock Mesa/RADV.
- Desktop: Hyprland session under systemd user manager; session cgroup
  `wayland-wm@hyprland.desktop.service`; all agents and runs launch inside it.
- Wine: GE-Proton11-14-viewtree (`$HOME/.steam/root/compatibilitytools.d/...`),
  native d3d12/d3d12core/dxgi/d3dcompiler_47 overrides.
- GPU translation: vkd3d-proton master build (reported 3.2.0, commit `71cae091`),
  `VKD3D_CONFIG=ignore_shared_fence`, shader cache at `$WORK/vkd3d-cache`.

## Repo and run lane

- Emulator repo: `$SRC` (Windows target
  `x86_64-pc-windows-gnu`, release build ~60 s). Main is at `ee5bf987` (T-111 merge).
- Run wrapper `$WORK/run-xcl.sh` (bwrap: `--unshare-net`,
  `--tmpfs /sys/class/net`); lane script `$WORK/run-t146-master.sh`.
- Logs: `$WORK/logs/t146m-console.out`, `last-run.log`,
  `ram-watch-t146m.out`, `stall-watch-t146m.out`, `vram-watch-t146m.out`,
  `t146m-proc2.out` (RSS/WCHAN sampler).
- Knobs in play: `XCL_PREPARE_WORKERS`, `XCL_PREPARE_WORKER_MB` (default 3072),
  `XCL_PX`/`XCL_DXC_THREADS=8`, `XCL_PSC_DISK_CACHE=0` (996 KB blob hangs vkd3d, T-151),
  `XCL_THREAD_DUMP_AT=300,900,1800,2700`, `XCL_LOW_BUDGET_MB` etc. in `ram_budget`.
- Backlog: T-161 (compute bound + profile), T-166 (mesh worker not covered), T-172
  (root cause, dispatched), T-143 (runtime 300 ms creations), T-151 (blob hang).

## Preparation phases (console evidence)

- Line 167: `only the 1566 shaders earlier runs used` (shader precompile list).
- Phase 1 progress: `Shader preparation: 22875 of 26503 records processed after 70 s` —
  in the title process (`present/preparation.rs:97`: "history preparation builds pipelines
  on this thread").
- Phase 2: `checked for pipelines by 4 workers` from 695 s to the kill at 23,166/26,503.
- Budget sheds: console lines 1204 and 1672 — `a compute pipeline worker reached its memory
  budget; its remaining slice continues in another pass`.
- HWM observed: ~20 GB worker and 21 GB HWM (owner observation; sampler truncated its
  `ps` output and did not capture the pid's RSS).

## Incident numbers

- RAM guard (2026-11-30 12:13:07): `available 8 GiB, swap free 19 GiB, swap growth 5 GiB:
  KILLING` — fires on growth > 4 GiB.
- Stall guard earlier: `log stalled 602 s: KILLING` (600 s threshold at the time); the
  count had frozen at 22,875 but log lines continued at the same count, i.e. a slow record,
  not a dead process. The 22,875 record is consistent with the documented "enormous"
  compute program (30 MB HLSL, ~10 min DXC at -O1; `gpu/recomp/pso.rs` comment).
- Session accounting at shutdown: `wayland-wm@hyprland.desktop.service` 59.5 GB memory
  peak, 20.3 GB swap peak; `session.slice` 59.8 GB / 31.2 GB; `user-1000.slice`
  60.5 GB / 31.5 GB, "The kernel OOM killer killed some processes in this unit."
- Kernel OOM history (sudo `journalctl -k -b -1`): 11-29 15:13 `main` 0.6 GB; 11-29 16:59
  `main` 24.7 GB; 11-30 01:56 `main` 7.6 GB; 11-30 02:06 `main` 7.4 GB — all
  `task_memcg=.../wayland-wm@hyprland.desktop.service`, `oom_score_adj=200`.
- Lockup: session stopped at 12:30:55 (Hyprland `stop-sigterm` timeout, SIGKILL); shutdown
  reached "System Power Off" at 12:30:58, journal stopped; machine never powered off →
  force reboot. No kernel fault after that point (logging stopped).
- My own contribution to the outage: `pkill -9 Xwayland` at 12:17 killed every Xwayland
  including the session's, taking X11 clients (Parsec host included) with it. Root fix:
  kill only the run's scope; guard scripts changed accordingly.

## Code pointers

- `crates/xcl/src/hle/d3d12x/present/preparation.rs:97` — history preparation on the title
  thread; progress loop prints every 5 s (`:75-95`).
- `crates/xcl/src/shaders.rs:4979` — worker budget established only when
  `startup.is_none() && slice.is_some() && XCL_PRECOMPILE_PARENT`.
- `crates/xcl/src/shaders.rs:4040` — `WORKER_BUDGET_MB=3072`, `RESERVE=512`.
- `crates/xcl/src/ram_budget.rs:68` — `working_set()` via `K32GetProcessMemoryInfo`
  (`WorkingSetSize`).
- `crates/xcl/src/shaders/warm_replay.rs:52` — `File { name, stamp }`, no blob bytes.
- `crates/xcl/src/hle/d3d12x/real.rs:8573` — `prepare_graphics` builds then
  `pso_async::release(out)`; pipelines are not retained.
- `crates/xcl/src/shaders.rs:graphics_worker` — `--graphics-records` path, `end_with_parent`
  only, no budget (T-166).

## Current mitigations (verified 2026-11-30)

- Every run under a user scope: `systemd-run --user --scope --unit=t146m-run
  -p MemoryMax=40G -p MemorySwapMax=4G -- ./run-xcl.sh`. Verified: 400 MB touched under
  `MemoryMax=128M MemorySwapMax=64M` is killed in the scope (rc=137), `memory.swap.max`
  applied (67108864). Swapping is crash insurance only; the 4 GiB cap keeps the desktop
  out of the run's pages.
- Guards (`ram-watch.sh`, `stall-watch.sh`, `vram-watch.sh`) now have `kill_run()`: it
  kills the scope (`systemctl --user kill --signal=SIGKILL $RUN_UNIT`) when set, else only
  `xcl.exe run` / `run-xcl.sh` / precompile names — never Xwayland, gamescope or
  wineserver by name. `run-t146-master.sh` starts only the prefix's wineserver
  (`WINEPREFIX=... wineserver -k`) and ends the previous scope by unit name.
- 72 GB swap in place; ram-watch still kills at 4 GiB host swap growth and MemAvailable
  < 4 GiB.

## Open items

- T-172 (dispatched): commit-based measure, spawn-site coverage, per-record peak database,
  one-record generation for large builds, full prep inside the scope, name the 20 GB
  process. No deferral: prep stays complete for smooth gameplay.
- T-166: graphics/mesh worker budget coverage.
- T-151: vkd3d cached-blob hang (blocks making later runs skip driver compiles).
- Kernel poweroff hang after clean systemd shutdown: unreproduced; would need pstore or a
  serial console on the next occurrence.

## Live verification after T-172 (2026-11-30)

- The intra-record transient is measured: record `c331fc57a9e8a44f`
  `prop_2lyr_procedural_batch:CS_RaytracingResolve_c5cb017e_Wrapped @0xcd79563` — translate
  913 MB, build **13.9 GB** (commit 6.97 GB).
- Workers peaked 10.6–14.3 GB working set / 5.6–7.5 GB commit, then exited at the budget.
- Run scope peaked at 30.9 of 40 GiB with zero swap; the desktop was never at risk.
- First-run gap: the record had no prior measurement, so it ran in the parallel phase.
  Follow-up: unmeasured records build with global concurrency 1 until a peak is recorded.
- Stage markers are T-174; the `[STAGE]` lines will make phase boundaries explicit.
- Feature and adoption guide: `docs/preparation-memory-bounds.md` in the repository.


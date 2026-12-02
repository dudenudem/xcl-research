# Preparation: what a first run costs, and what a change costs

Preparation runs before the title's first frame. It has two phases: translation
(records to DXIL) and pipeline building (driver compiles). The numbers below are
from the new retail game's pack (26,503 records) on a 24-thread host with
vkd3d-proton 3.1.0. The master build (`71cae091` + dxil-spv `4096eb8d`) is staged
at `vkd3d-src/install/bin`; it was reverted after two orchestrator crashes during
preparation (2026-11-30) and is not the default until that is understood.

## First run (no cache, no used list)

- Translation: ~32-34 records/s at 12 DXC threads (the physical cores; more
  threads add memory stalls, not throughput). A full pass is roughly 15 minutes.
- Pipeline building is bounded: it stops on a record that faults the driver and
  records it as refused; the next pass advances past it. Expect to run the title
  two or three times before a full pass converges.
- The title can be started while preparation is incomplete; it builds what it
  uses, with a stall at first use.

## Later runs (warm cache, used list)

- The pass reads `used-shaders.txt` / `used-pipelines.txt` from the DXIL cache and
  translates only the records earlier runs used. The log says
  `Shader preparation: only the N shaders earlier runs used`.
- `XCL_PREPARE_ALL=1` forces the full corpus again.

## After a code change

- A translator change invalidates the translations, not the used list: the next
  pass re-translates the used set (typically a few hundred records), not 26,503.
- A cache change that fails validation makes the next run cold once
  (`xcl cache status` shows the reason).

## The zero-preparation loop

`XCL_PREPARE=0` skips preparation entirely; the title builds what it needs on
first use. Fastest to a frame, slowest in play; useful while iterating on one
shader.

## Known hazards

- The prefix is on vkd3d-proton 3.1.0 after the master build's prep-time crashes
  (2026-11-30); the master build is staged at `vkd3d-src/install/bin` and the
  3.1.0 backup at `vkd3d-3.1-backup`. Do not install the unreleased 3.2.0
  development snapshot, which resets the GPU during in-process pipeline
  preparation.
- A stale `wineserver` from another Wine stack makes every run fail with
  `wine client error: version mismatch`. `pkill -9 wineserver` before a run.
- vkd3d 3.1.0 currently fails graphics preparation for this title (four workers
  exit 3 inside ~700 KB graphics PSO compiles; the title exits 0x2). The master
  build prepared the same records and reached the world, but two preparation runs
  with it took the host harness down; the capture switches are now ignored during
  preparation (T-155). Use 3.1.0 only to reproduce the preparation failure until
  T-157 names the cause.
- On the master build the title reached the world and ran there (1800 s, 6,643
  frames, exit 0x0, no crash; VRAM peak 19.2 GB of 24 GB). The scripted presses
  now reach the title (`XCL_PRESS_AFTER_POLL=1` + latch, T-142); the 3.1.0 crash
  verdict is running. Preparation is not the cause of either.

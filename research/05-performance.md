# 05 — Performance: what actually costs time

## 1. Sources and caveats

Numbers below come from two public projects on real titles:

- **five-star-recomp**: C# loader + RDNA2→HLSL translator, RTX 4090, one
  retail title; extensive per-frame instrumentation (`--gpu-timings`,
  `--capture-dispatch`, `--indirect-batch`, `--vram-twin-ceiling`). Most
  quantitative data here is from it.
- **XCL**: Rust loader + RDNA2→HLSL, RTX 5090 / RX 9070; earlier in maturity
  (one retail title at ~5 fps in the 3D world, menus at 30 fps).

Caveat: both are compatibility layers on a single title each. Treat absolute
numbers as order-of-magnitude, and the *ratios* as the durable result.

## 2. Measured cost table

### 2.1 Memory locality (RTX 4090, 67 M 4-byte accesses, GPU ms)

| Buffer in | load seq | load rand | load rand ≤1 MiB | store rand | atomic rand |
|---|---|---|---|---|---|
| imported section/VirtualAlloc (system) | 22 | 224 | 131 | 242–274 | 283–321 |
| driver heap in system memory | 17 | 222 | 1.1 | 241 | 274 |
| VRAM (`DEFAULT` / `GPU_UPLOAD`) | 0.3 | 8 | 0.8 | 9 | 18 |

- VRAM is **25–280×** faster for first reads, stores, atomics.
- Driver-owned system memory gets cached by the GPU after first read; imported
  section views do not. The 1 MiB working-set case shows the difference (1.1 ms
  vs 131 ms).
- Textures in imported heaps must be row-major, so tiled console textures pay a
  **detile copy** regardless.

### 2.2 CPU access to GPU memory

| Direction | Throughput |
|---|---|
| CPU sequential write to `GPU_UPLOAD` mapping | ~21 GB/s |
| CPU read from the same mapping | **~14 MB/s** |

Never read GPU memory element-by-element from the CPU.

### 2.3 Frame-level (RTX 4090, one world scene, queue #1 GPU ms/frame)

| Configuration | Scene A | Scene B |
|---|---|---|
| baseline | 149.7 | 303.9 |
| + pool VRAM twins (5 of 6.1 GiB) | 161.6 | 291.8 |
| + indirect-argument batching | 119.9 | 241.7 |

- Twins: no gain (one scene worse). The frame is **serialization-bound**, not
  bandwidth-bound.
- Batching ~5 M indirect clamps into ~340 K passes: **20–28% faster**, with
  per-program times unchanged. The win is fewer barriers/transitions.

### 2.4 CPU-side costs seen

| Cost | Measurement |
|---|---|
| Texture refresh, whole-texture, on submit thread | 19 ms/frame |
| Submit path with synchronous refresh | 59–124 ms/frame |
| `Map` readback waiting every frame | 12–89 ms GPU idle; up to 117 ms thread wait |
| Sorting 15,000 textures per registration | seconds per frame (hang watchdog) |
| `VirtualQuery` in a hot path | ~4–8 ms per query |
| User data via ring | ~130 ns/draw |
| User data via 32 root constants | 30–47 ns/draw |
| Texture registry copy (naive) | 1.4 GB allocations in 20 s |

### 2.5 XCL's early-stage numbers (RTX 5090)

- ~4 s to first frame; menus 30 fps; 3D world ~5 fps; 14 fps average over a
  5-minute run.
- ~15 GB committed in menus; fits a 32 GB machine.
- 26,698/26,698 shaders translate; 0 DXC errors on random samples.

This is the expected shape of an early layer: correctness first, then
scheduling. It is not evidence about the achievable ceiling.

## 3. Frame budget math

At 60 fps: 16.6 ms. At 30 fps: 33.3 ms.

The target title picks 33,333 µs through `SetFrameIntervalX`, so **the shim's
budget is 33.3 ms, not 16.6 ms**, and cross-domain traffic may be ~830 MB/frame
at PCIe 4.0 before the link binds. **[E]**

| Resource | Budget |
|---|---|
| PCIe 4.0 x16 | ~415 MB/frame/direction at 60 fps |
| PCIe 5.0 x16 | ~915 MB/frame/direction at 60 fps |
| VRAM | 500–1000 GB/s, effectively unlimited for this purpose |
| System RAM | ~96 GB/s (DDR5-6000 2ch) |

Typical per-frame cross-domain traffic in a AAA title:

| Traffic | Size |
|---|---|
| dynamic constants/indirect args | 5–50 MB |
| streaming (compressed) | 20–60 MB |
| readbacks | 1–10 MB |

So **bulk bandwidth is not the problem**. The problems are latency, ordering,
and per-object CPU overhead.

## 4. Bottleneck ranking (evidence-based)

### 4.1 Command and barrier serialization — #1

- Each resource transition, indirect clamp, and list split costs CPU time and
  can drain the queue.
- A pass's timestamp window includes waits for earlier work; "slow shader" is
  often "waiting at a barrier".
- Removing 5 M clamps with 3 transitions each gave 20–28%.
- **Fix:** batch, use enhanced barriers where legal, avoid per-draw transitions,
  keep resources in a home state, split lists only at real waits.

### 4.2 Pipeline/shader compilation — #2

- DXC is superlinear: 50–160 s for a large MS with a wrapper at `-O1`.
- A cold PSO compile on a title thread is a multi-frame stall or a timeout.
- **Preparation runs before title code and is measured on its own.** It is not
  bounded today: it clears the DXIL cap, builds every recorded graphics
  pipeline, and its warm path does not apply to the workers.
  - Measured in the wrapper tree (`0fc6a2d2`): graphics preparation opens the
    pipeline library under the literal adapter `"default"` (`ADAPTER` is set
    only in `real::init`, and preparation calls `prepare_device`), so the title
    never reads what it writes; N workers each serialize a partial generation
    to the same directory; and graphics refuses disk blobs under 4 KiB, which
    is every AMD reference (~1 KiB), so the graphics blob cache is written and
    never read. Compute already hands back any blob.
  - Measured upstream (`xcl-dev/xcl` #1269, #1598, #2088): single programs at
    457 s, 951 s and 8 586 s of driver time; ~82 000 pipeline objects in one
    title; a graphics PSO at 270–590 KB of DXIL takes 5–18 s cold.
- **Fix:** AOT translate, background build with stand-in PSOs, `-O0` above
  256 KB, disk caches, driver blob cache, separate huge-pipeline lane; and the
  preparation pass itself must be **warm** (adapter identity, one library
  writer, every disk blob handed back) and **bounded** (cap honoured,
  wall-clock budget, recency or start-up prefix). See T-076/T-077.

### 4.3 Memory locality — #3

- Imported system memory is 25–280× slower for first-touch/random.
- It matters for geometry and streamed data read for the first time each frame.
- It does **not** matter for data already cached by the driver, or for
  sequential streaming that fits PCIe.
- **Fix:** VRAM for GPU-written and repeatedly-read resources; keep the pool
  imported; add shadowing only with write marks.
- The guest adds its own wall: `resource-cache` saturates and then stalls
  1.6–1.7 s on evict/load. On a PC build that is the title's policy; in the
  shim, report a budget with headroom and pre-residency per `03` §5.3 so the
  guest's eviction is rare. **[E]**

### 4.4 CPU-side bookkeeping — #4

- Descriptor remap, view creation, texture registry, uploads, format conversion.
- Naive implementations allocate gigabytes and take milliseconds per object.
- **Fix:** O(1) lookups, sorted runs, per-page generations, off-thread uploads,
  avoid `VirtualQuery`, avoid per-registration sorting.

### 4.5 Synchronization and readback — #5

- `Map` on a render target, or a CPU poll of a GPU-written value, forces a
  drain.
- Console titles do this once or a few times per frame; a PC port that does it
  naively loses 10–100 ms.
- **Fix:** async readback on a private queue, one frame of latency, or move the
  consumer to the GPU.

### 4.6 PCIe bulk bandwidth — #6

- Only binds if the title streams more than ~400 MB/frame (unusual).
- DirectStorage + GPU decompression keeps compressed bytes on the link and
  writes decompressed data locally.
- **Fix:** keep the resident set in VRAM; stream compressed.

### 4.7 Shader translation quality — #7

- A correct but naive translation can be 2–10× slower (extra ballots, masks,
  dispatch loops, no if-conversion).
- **Fix:** structured control flow, mask-form analysis, dead-wave-op removal,
  uniform-wave-op elimination, if-conversion, measure per program.

## 5. Where the time goes in a real frame (five-star, 240 ms)

- G-buffer and shadow mesh-shader draws dominate, reading geometry/streamed
  data through the address map.
- Compute passes' own cost is tiny (0.004–0.012 ms standalone); their timestamp
  windows are dominated by waits.
- The largest single win was reducing barrier/indirect overhead, not moving
  memory.
- The title's own frame is 30 fps-capped by `SetFrameIntervalX` (33,333 µs).

## 6. Mitigations ranked by expected payoff

| Rank | Change | Expected effect | Risk |
|---|---|---|---|
| 1 | Batch indirect args; reduce transitions | 20–28% frame time | correctness of argument clamps |
| 2 | Background/AOT PSO compilation + caches; warm, bounded preparation | removes multi-second stalls and a multi-hour cold launch | memory, cache invalidation |
| 3 | VRAM residency for GPU-written/reused resources | 2–10× on first-touch-bound passes | stale-data bugs without write marks |
| 4 | Off-thread texture refresh/upload | 10–100 ms/frame | ordering |
| 5 | Direct `GPU_UPLOAD` writes for per-frame constants | removes a copy, ~130→40 ns/draw | WC write throughput |
| 6 | Async readback (one frame late) | removes drains | one frame latency |
| 7 | Descriptor/root-signature fast paths | per-draw CPU | ABI correctness |
| 8 | Streaming compression (BCPack/DirectStorage) | keeps PCIe under budget | decoder completeness |

## 7. Anti-patterns (each measured to be harmful)

1. **Mirror the whole pool without dirty tracking.** 113 s of waits, 36.8 GiB
   readbacks, or a device hang.
2. **Drain the GPU at every `Map`.** 12–89 ms idle per frame.
3. **Upload whole textures on every view.** 19 ms/frame; use partial refresh.
4. **Sort/scan all textures per registration.** Seconds per frame.
5. **`VirtualQuery` per allocation lookup.** 4–8 ms.
6. **Block a title thread on an unknown PSO.** Stutter or timeout.
7. **Use desktop allocation sizes for console resources.** Overruns the game's
   fixed heap and aborts the load.
8. **Treat `MakeResident`/`Evict` as a residency policy.** They operate on
   whole driver resources, not guest pages.

## 8. Instrumentation checklist

Before optimizing, measure these per frame; preparation fields once per launch:

- GPU time per pass (timestamp queries), separated from wait time.
- Queue idle gaps (are we starving the GPU?).
- CPU time in: command translation, descriptor writes, PSO creation, texture
  upload, readback waits.
- Cross-domain bytes (upload/download) and page faults/guards.
- PSO compile count/time; cache hit rate.
- Preparation: wall time, records attempted, driver blobs reused (`from disk /
  made`), `.plib` hits, budget remainder, and time to the first presented frame.
- VRAM and non-local segment usage; headroom.
- Guest budget ceiling, current usage, eviction count and stall time
  (`resource-cache`; `strmem`-style accounting).
- Reported device/profile and every setting tier it selects.
- Dirty-page count and write-mark bitmap cost.

Only then decide between residency and serialization work. In the published
data, serialization wins first.

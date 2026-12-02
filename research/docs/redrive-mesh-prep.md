# Re-derivation of legacy mesh/prep tasks (RedriveMeshPrep, 2026-11-30)

Base: main `ee5bf987` (T-159 merged; T-163 still only on `task/T-163-sync`).

| id | class | evidence | next step |
|---|---|---|---|
| T-026 | SUPERSEDED | T-025: 704 comparable PS programs, 0 mismatches; causes are interpreter coverage (VINTRP/MIMG). | close |
| T-040 | SUPERSEDED (done) | Superseded by T-116/T-117; classifier in `gpu/recomp/emit.rs:3130-3310`. | close |
| T-042 | STILL NEEDED (narrow) | `emit/exp.rs:141` mesh 0xd no-op; `mesh_passthrough_for` drops SV_RenderTargetArrayIndex/ViewportIndex (`out_struct` handles VS only, `emit.rs:2234-2253`). Cap/split landed. | fold into T-118 |
| T-044 | STILL NEEDED (narrow) | Rendered tests exist (`gpu_two_pass_cache_e2e.rs:449`, `recomp/tests.rs:4967,5002`); missing skipped-draw gate + 0xd/cull shape. | fold into T-118 |
| T-062 | STILL NEEDED | Layout tested (`gpu/bvh.rs:37-40,121`); `real.rs:3246` requires `Uma::contains`; `bvh_want.rs:120 view_made` has no caller; upstream wires `real.rs:3290`, `present.rs:130`, `title_textures.rs:2051`; `2b01c433` dropped both. | restore with T-134/T-135 |
| T-072 | SUPERSEDED | AOT/warm/stand-ins landed (`pso_corpus.rs:126`, `warm_library.rs:210/245`, `pso_async.rs:3981`). | close; fold schedule into T-077 |
| T-077 | STILL NEEDED (narrow) | Cap/used-list/worker budget landed (`shaders.rs:2701`, `preparation.rs:54`, `:4035/:4983`); missing `XCL_PREPARE_BUDGET_S` + remainder report + K-session recency (`gfx_records` 64 MB/~300k). | dispatch after T-172 |
| T-118 | STILL NEEDED | Cap counts vertices only (`passthrough_max_vertices :2430`, `mv <= cap :2374`); cull/edge bits 9/19/29 masked (`:2392,:2411`); test asserts stripping (`tests.rs:4967`). | dispatch |
| T-119 | STILL NEEDED | `xcl cache status` exists (`shaders.rs:3875`); no per-layer hit/miss/eviction/byte counters, no top-10 missed keys. | after T-077 |
| T-121 | NEEDS MEASUREMENT | Phase 1 feeds `compile_threads()+2` (`shaders.rs:5027`); pool auto-sizes; no post-sync cold number. | cold pass |
| T-143 | NEEDS MEASUREMENT | `driver_compile_identified` splits wait/driver (`real.rs:5630`); no stand-in/replacement/dedup/descriptor split. | fixed-frame trace |
| T-148 | NEEDS MEASUREMENT | XMA/Opus + tests + AudioStats implemented; no captured-buffer title verification. | title run + capture |
| T-133 | LANDED | `depth_uav.rs:39 DEFAULT_ON=true`; `4dd049f6`/`702c2d9d` ancestors. | close |
| T-134 | STILL NEEDED | `sparse.rs:4585` maps only already-mapped tiles; `ensure_mapped:2816` maps the window; upstream `buffer_tiles/materialize/mirror_src` (`:7019/7044`, `d517c045`) dropped by `2b01c433` (44 refs). | fold into restoration |
| T-135 | STILL NEEDED (blocked) | #3096 landed (`uma.rs:38 MAX_HEAP_WINDOWS=16`); #3097 absent (`XCL_VIEW_MEM` nowhere), `view_want.rs:122` -> `map_mirror` returns 0. | fold into T-134 |
| T-136 | STILL NEEDED (blocked) | No `XCL_SAMPLE_MASK` app in tree or upstream; #3076 open upstream. | defer |

Dispatch order: (1) mesh cluster T-118+T-042+T-044; (2) T-077 remainder after T-172;
(3) T-119 after T-077; (4) one RT/sparse restoration for T-062+T-134+T-135. T-121/T-143/
T-148 are measurement runs.

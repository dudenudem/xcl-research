# XCL — research notes and backlog (sanitized share)

**What this is.** A snapshot of the XCL research workspace and task backlog, shared with another emulation project so its team can reuse what cost us the most to learn.
The code lives in the fork `dudenudem/xcl` (upstream `xcl-dev/xcl`); this snapshot is
the research layer around it, not the source tree.

**Conventions.** `$HOME`, `$SRC`, `$WORK`, `$RESEARCH`, `$WORKTREE`, `$TMPFILE` stand
for local paths; the retail title and its developer are not named. Everything else is
verbatim.

## The project in one page

- The guest is an ordinary **x86-64 PE** built with the GDK console target; it runs
  natively. The console DLLs are **HLE**: `d3d12_xs.dll` (D3D12 with Xbox
  extensions), `kernelx.dll`, `xmem.dll`, `xaudio2_9.dll`, `gameinput.dll`,
  `xg_xs.dll`, networking, DirectStorage.
- The GPU path is **vkd3d-proton** on RADV (with DXVK's dxgi in the middle), under
  Wine on Linux. The reference machine is an AMD RX 7900 XTX (RDNA3, 24 GB).
- The hard problems are the console's **unified memory** (a coherent UMA window,
  a page store with VRAM tiers, sparse tiles, residency and eviction), **shader and
  compute translation** (console DXIL, DXC, per-lane masks, SSA, HLSL fallback), the
  **preparation pipeline** (background PSO builds with a peaks database and bounded
  workers), and **validation** (corpus sweeps, coverage gates, property gates).
- Priority order, always: **correctness > performance > memory**. A crash or a wrong
  frame outranks a speedup; a visual difference is a bug, not polish.
- Research discipline: instrument before optimizing; prove on the smallest input
  that answers the question, then validate once on the full flow; one variable per
  run with a written question.

## Index

```
README.md                      this file
research/
  01-executable-and-platform.md  guest ABI, GDK, hypervisor/ERA partition
  02-graphics-and-d3d12x.md      the console D3D12.X surface
  03-unified-memory.md           UMA window, page store, tiers, sparse
  04-shaders-and-compute.md      DXIL, compute, waves
  05-performance.md              measured bottlenecks, budgets
  06-architecture-proposal.md    the design we built
  07-prior-art.md                the projects whose work informed it
  08-open-questions.md
  09-shader-and-rt-correctness.md
  10-getting-the-last-5-percent.md
  11-implementation-plan.md
  12-work-breakdown.md           the task breakdown behind the backlog
  13-engineering-standards.md    U/E/R/S/P/T standards, review checklist
  14-validation-strategy.md      gates, falsification, oracles, kill criteria
  README.md                      research index and confidence legend
  ADDENDUM-2026-11-28.md         applied deltas; read before I2/I5/I6 work
  RESEARCH-AGENDA-2026-11-28.md
  sources.md                     public sources
  analysis/                      short reverse-engineering notes (R1–R9)
  docs/                          pipeline/memory, known edge cases, handoffs,
                                 Linux/NVIDIA assessments, nova-investigation,
                                 redrive-mesh-prep (Wine/vkd3d is in repo/docs/)
  prompts/                       direction, agent learnings, task template,
                                 orchestrator instructions, I0/I1 worker specs
  tools/                         feature_scan.rs, levels.py, backlog_gui.py,
                                 README (and what is excluded from this export)
repo/
  README.md                      the implementation's own documentation
  HANDOFF.md                     long implementation history and traps
  CONTRIBUTING.md TESTING.md SECURITY.md THIRD_PARTY.md
  AGENTS.md CLAUDE.md            working rules for automated contributors
  docs/                          design notes, known edge cases, wave64-on-wave32,
                                 networking review, specs/
  .github/pull_request_template.md
backlog/
  OVERVIEW.md                    status/initiative tables, open work, done list
  README.md                      schema, gate legend, workflow, how to read notes
  backlog.sanitized.json         full per-task data: spec, dated notes, tests,
                                 files, gate, result
  tools/                         backlog_task.py, backlog_note.py (the writers)
```

Some files exist in both `research/` and `repo/` because the same document was kept
in both places during the work; their contents are identical unless the repo copy is
newer.

## Backlog in numbers (plan generated 2026-11-28; data exported 2026-12-02; notes through 2026-12-01)

| Status | Tasks |
|---|---|
| done | 96 |
| todo | 48 |
| review | 4 |
| blocked | 3 |
| deferred | 2 |
| cancelled | 2 |

Initiatives: I0 Foundation & Harness (69 tasks, 39 done), I1 Pixel Semantics
(12/12), I2 Memory & Residency (14, 10 done), I3 Mesh & Divergence (9, 7 done),
I4 Compute & Direct Path (5/5), I5 RT Correctness (6, 4 done), I6 Performance &
Stability (31, 13 done), I7 Streaming & Formats (9, 6 done).

The current front at the snapshot: the driver-fault record refusal (T-191 — the
title presented 5,258 frames, then one cold compute record page-faulted in RADV and
Wine turned it into `ExitProcess(3)`; the hook now refuses that record to the HLSL
path), netoff hardening (T-168), the prep micro-benchmark (T-128), and the
vkd3d-proton master build (T-114). Five tasks closed late and are marked done here:
the page-store wiring (T-111), the RT frame verdict (T-107), the preparation bound
(T-172), and the two tasks folded into T-185 (T-062, T-135). The next tier is the
soak/leak/fault harnesses (T-006/T-010/T-011), capture/replay (T-007), and the
memory/residency work (T-034/T-036/T-108). `backlog/OVERVIEW.md` has the full tables.

## Reading order

1. `research/README.md` → chapters 01–14 (the research frame and the plan).
2. `research/docs/` — the operational notes: preparation pipeline and memory
   bounds, known edge cases, the handoffs; the Wine/vkd3d note is
   `repo/docs/wine-vkd3d.md`.
3. `research/13-engineering-standards.md` + `14-validation-strategy.md` — how work
   is judged and how claims are falsified.
4. `repo/README.md` and `repo/HANDOFF.md` — what the implementation actually does
   and the traps it hit.
5. `backlog/OVERVIEW.md`, then the JSON for any task's dated notes and evidence.

## Extra notes worth borrowing

- **One regression test per known failure.** A fix is not mergeable without a test
  that fails before and passes after, and the doc names the mutation. If a failure
  cannot be reproduced, the task note records why and the manual check that replaces
  it.
- **Every gate must be able to fail.** The task gates V1–V9 are defined in
  `research/11-implementation-plan.md` §3.5 and the property hierarchy G0–G6 in
  `research/14-validation-strategy.md` §2; both require an oracle and a falsification
  step — a gate nobody can fail is not a gate.
- **Memory is a budget, not a wish.** Preparation workers are bounded by a peaks
  database plus per-record sampling; the title runs inside a cgroup scope with
  `memory.oom.group=1`, a RAM floor and a swap-growth guard, so a runaway run dies
  without taking the desktop.
- **One GPU run at a time; no concurrent builds.** Runs are guarded (RAM, VRAM,
  stall) and every run's evidence is archived with a written question it answers.
- **Smallest input first.** One record, a 1/20 slice, a 200-program sample, one
  frame; then one full validation pass.
- **No second convention.** Before adding a helper, instrument or test, search the
  code and the learnings for the existing one; duplication is a defect even when
  both work.
- **No vendored third-party builds.** Effects are achieved on our side or upstreamed;
  patched builds are evaluation-only and never land.

## Caveats

- These are research notes, not API documentation. Numbers carry confidence labels
  ([E]/[E?]/[I]) in `research/README.md`; treat unlabelled ones as measured on the
  reference machine only.
- The addendum supersedes parts of the main chapters; read it first.
- Backlog notes are dated work logs, not polished documents. They contain evidence
  paths (now `$WORK`/`$HOME` placeholders) and command lines that assumed the
  sanitized layout.
- The snapshot is mid-flight: some tasks in `review` were merged and verified after
  the snapshot date, and the counts above are a point-in-time view.

## License

GPL-3.0 (see `LICENSE`). The `repo/` documentation is exported from the GPL-3.0
XCL project; the research notes and backlog are shared under the same terms.

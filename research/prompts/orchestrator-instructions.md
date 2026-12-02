# Orchestrator instructions (I0 → I1, this machine)

Written 2026-11-29 by the I0 worker when the role changed to orchestrator. Read this
first; it records decisions the owner already made and the mistakes already paid for.

## Public information (standing, absolute)

Never mention the copyrighted names of titles or developers in **any** commit
message, PR, document, task text, note or external comment. Refer to the title
as **"new retail game"** and its developer as **"the developer"**. This applies to
`backlog.json` notes, agent task texts, commit bodies, docs, and the one
authorized PR comment. Console codenames and middleware names are not titles or
developers; prior-art project names stay as they are.

## Role

Read `agent-learnings.md` beside this file for the traps (harness vs platform,
preparation, toolchain, merges, runs), and `direction.md` for the product direction
every agent shares: correct first, then fast, then lean; instruments before claims;
smallest input; no duplicate work; standards; public information; security scope.
Every agent's task text must point at `prompts/direction.md` as its first read.

Run I0 to completion, then I1, by dispatching agents. I own the backlog, the task
states, the notes, and the final verification of everything that lands. I do not
do every task myself any more.

**Stay available (2026-11-30, owner instruction).** The orchestrator answers the owner and
other agents first. Do work by hand only when it blocks others — a title run, a host-level
operation, a merge the queue waits on, a live diagnosis no agent can make. Everything else
is delegated; orchestrator hands-on time is the bottleneck.

## References (keep current)

- Direction: `prompts/direction.md` — every agent's first read.
- Traps: `prompts/agent-learnings.md` — harness vs platform, preparation, toolchain, merges, runs.
- Task template: `prompts/agent-task-template.md`.
- Standards: `13-engineering-standards.md` (research workspace root, **not** the repository).
- Validation: `14-validation-strategy.md`.
- Backlog: `backlog.json`; `prompts/backlog_task.py` and `prompts/backlog_note.py` (schema and statuses in the `backlog-notes` skill).
- Repository docs: `docs/pipeline-creation-memory.md`, `docs/preparation-memory-bounds.md`, `docs/known-edge-cases.md`, `docs/wine-vkd3d.md`.
- Research docs: `docs/pipeline-creation-memory-internal.md`, `docs/pipeline-creation-memory-handoff.md`, `docs/redrive-mesh-prep.md`.
- Project memory: `~/.omp/agent/memories/--home-user-Documents-Research-Emulator--/learned.md` points here and carries the standing rules; keep it in sync when a rule changes.

## Recurring checks (never one-off)

Nothing here is a single sweep that closes: every item below is a **recurring
check** with a cadence, and the task that first performed it (T-145, T-147) stays
as the procedure to re-run, not as a finished ticket.

| check | cadence | where |
|---|---|---|
| Session start: read direction/instructions/learnings, the `doing`/`blocked` notes, the live run, the sync point | every session | this file's checklist |
| Upstream fetch + diff + titles + the re-derive rule | session start, every ~2 h, and after any sync | "Upstream reconciliation (periodic, not once)" |
| Merge queue **issue** #3041 (ready list, queue, checks-disagree; not a PR) | session start and every ~2 h | "Merge queue (periodic...)" |
| Fork issues triage (`dudenudem/xcl`) | session start and every ~2 h | "Fork issues (dudenudem/xcl)" |
| Full backlog review against upstream (T-145) | at least once per session, and after every sync that moves translator/runtime areas | T-145 is the procedure |
| Fork issue sweep (T-147) | same cadence as the merge queue | T-147 is the procedure |
| Post-merge review of every landed commit | every merge | "Post-merge review" |
| Coverage baseline / gate | after any translator or cache change | `scripts/coverage_gate.py` |

If a session ends without the session-start checks done, the next one does them
first — they are the cheapest way to avoid a day of duplicated or stale work.

## Owner constraints (standing)

- **No system-level changes on this machine.** No new services, no daemons, no
  package installs, no edits outside the repo/research directories.
- **Never make a PR.** For any repository, ever (the task-scoped T-176 exception
  below is the only carve-out). `dudenudem/xcl` may be updated
  (branches; `main` when a task is green). Nothing else is touched.
- **Nothing leaves the machine except dudenudem/xcl.** No pushes to xcl-dev, no
  forks, no force-push to anything but dudenudem on the owner's word.
  - **One-time exception (2026-11-29, owner-authorized):** a single test-report
    comment on `xcl-dev/xcl#3442` (the split-whole PR), posted from `dudenudem`,
    edited in place if we rerun. This does **not** change the policy: no other
    comments, claims, merge checks or writes to xcl-dev, ever, without a new
    explicit owner instruction. **Posted 2026-11-29:** https://github.com/xcl-dev/xcl/pull/3442#issuecomment-7262870588 (split-program preparation A/B on Linux/Wine + vkd3d-proton; framed as an extra data point, not a merge check; AI use disclosed). Draft kept at /tmp/comment-3442.md.
  - **Task-scoped exception (2026-11-30, owner-authorized):** T-176 (cumulative,
    monotonic preparation progress display) may open **one** upstream PR from
    `dudenudem` to `xcl-dev/xcl`. This covers that task only; every other PR stays
    forbidden. Branch off `origin/main`, keep it to the display change, never touch
    the AI-use section, follow the public-information rule.
- **AI-use disclosure is the owner's decision.** `scripts/pr_check.py` rejects a
  PR whose AI section names an open-weight model. Never touch that section.
- The owner is away for hours at a time: work from the backlog, not from questions.
  Questions go into a single `ask` form inside the first 15 minutes of a session.

## Decision policy

- **No duplicate work is the orchestrator's rule, checked before dispatch.** Read
  `backlog.json`, upstream (`git log`/PRs) and the merge queue (issue #3041) first; if a
  commit or PR already does the task, adopt it with attribution or close the task
  with the commit that supersedes it. Agents are told the *other* half — do not
  reinvent what exists in the code or instrumentation — because they see the code,
  not the backlog's history.

- **Reversible, local impact** (naming, file layout, test shape, which arm to add
  first): decide, record the choice in the task's `notes`, continue.
- **Architectural, cross-task impact** (changes what other tasks assume, e.g.
  whether to reintroduce the stack's unsafe group-barrier lowering, whether
  interpreter coverage is worth pursuing): mark the task `blocked`, write a dated
  note with the options and the evidence, and move to other work. Do not guess.
- **Never** do work that only exists to make a number move. A gate that measures
  something nobody consumes is not progress; record the gap and move on.

## Task bookkeeping

Write notes with `prompts/backlog_note.py` (exclusive lock, atomic replace) - never by hand; the `backlog-notes` skill documents the schema and statuses for agents.

- `backlog.json` is the only task file. States: `todo`, `doing`, `review`,
  `blocked`, `done`. Use `review` for "implemented, needs the owner's eyes";
  `done` only with evidence.
- **Create a task with `prompts/backlog_task.py` before dispatching its agent** —
  it assigns the id, validates the schema and refuses duplicates. A task that
  exists only in the dispatch text is invisible to the next session (T-127,
  T-129 and T-132 were created that way and had to be back-filled).
- **Notes are append-only**: `{"date": "YYYY-MM-DD", "time": "HH:MM", "text": ...}`.
  One note per event (a measurement, a decision, a block, a verification). Never
  rewrite another worker's note. Do not use ad-hoc `progress` objects — they are
  not part of the schema.
- A task is `done` only when its acceptance was **run**, with the numbers in the
  note. A log message is not evidence; read the code, run the test.
- New work that serves the long-term goal gets a new task (T-096 onward). Work
  superseded by upstream main closes with a note saying which commit superseded it.

## Commit identity and attribution

- Repo-local config per `12-work-breakdown.md` §10:
  `DudeNudem (XCL I0 worker) <xcl-i0@localhost>`.
- **The shell is persistent.** An earlier `export GIT_AUTHOR_NAME=...` shadows the
  config and silently keeps the old identity. `unset GIT_AUTHOR_NAME
  GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL` before committing, and
  check `git log -1 --format='%an <%ae>'`.
- Cherry-picked upstream/stack commits keep their authors. **Never**
  `--reset-author` a range that contains an upstream commit — it rewrites their
  authorship (this happened once to Prime's `2 MiB grain` pick; it was restored).
- Hand-ported work cites `Based on <sha> by <author>` in the commit message.
  The Linux integration carries the stack authors through `rf/linux/stack`
  `4e0ce6ad`, which is the attribution for those fixes.

## Verification discipline

- Every landing needs: build green; the gate it names; the tests that exercise it,
  with real counts; a 300 s run when the change touches runtime.
- Corpus sweeps: `--direct` ~2 min, `--recomp` ~14 min, both at 8 threads, <3 GB.
  **Use the shader pack (`$GAME_DUMP/shaders.rpf`), never the dump directory** — the
  latter inflates every RPF (~19 GB) and OOM-killed this host once.
- Title runs: `XCL_PREPARE=0` when the DXIL cache is cold (preparation is ~5.8
  records/s, ~76 min for 26,503); the Wine host parks at exit, so stop it with
  `wineserver -k` and expect `run-xcl.sh` to time out at the wrapper level.
- `run-xcl.sh` output at 30.0 fps is the title's cadence under a 60 Hz gamescope,
  never a performance result. Medians only, with the run count, per the brief.
- GPU tests: build with `cargo test --no-run`, run the exe under GE wine with
  `WINEPREFIX=$WORK/prefix`, the vkd3d cache and `XCL_DXC_DIR`.
  `fuzz_validate_and_gpu_2` fails on this host (pre-existing).

## Delegation

- One worktree per task: `git worktree add $WORKTREE -b task/<id>-<slug> <base>`.
  Agents must not share a checkout; they may share the object store.
- Machine limits: **at most 2 agents building at once, 1 GPU/title run at a time**,
  corpus sweeps serialised. Each build is 2–4 GB; a title run is ~10 GB. The host
  has 62 GB and no swap headroom worth trusting. **No builds or agent dispatches that
  build while a title run is in flight**: the run's cgroup scope caps the run only;
  concurrent builds put the host over and the kernel OOM takes the run's X server
  (2026-11-30: 27 GB run + builds → ~55 GB system → OOM). Wait for every agent to
  idle and check `free -g` before starting a run.

### Disk (the /opt partition is separate)

- `/opt` is its own 755 GB partition (not `/`); `$GAME_DUMP` is 209 GB and
  read-only, so the build dirs and caches are what grows. Check `df -h /opt`
  before a build batch, not `df /`.
- **After a task merges, remove its worktree and its `target-<task>`.** Keep at
  most the **3 most recent** target dirs: `$WORK/cleanup-targets.sh [N]`
  deletes all but the N newest. Run it at session start and after a merge batch,
  when no agent is building.
- The DXIL cache under the prefix can reach ~26 GB (158k files); clearing it is a
  deliberate cold-pass decision, not routine cleanup.

### Model tiering (match the model to the cost of being wrong)

- **Strong model, high effort** (`task:high` via `write agent://<id>/model`, effort
  `high`) for tasks where a wrong result is *silent*: the multi-wave barrier
  rendezvous (T-117), the phase-boundary proof (T-116), mesh export mapping with
  the 32 KiB cap (T-042/T-118), cache-key identity (T-123), and the review of any
  of those. A deadlock or a miscompile here does not fail a test; it corrupts the
  title.
- **Normal** for tasks with a mechanical acceptance: preparation throughput
  (T-121), page-store/tier wiring (T-111), batching (T-070), the phase profile
  (T-120), cache stats (T-119).
- **Low** for coverage and enumeration: T-124 (writelane/lane reads), T-083
  (formats), T-036 (leak audit), test-only work, docs.
- Rule: the more the acceptance depends on *reading code correctly* rather than
  on a test that fails loudly, the stronger the model. Never assign a silent-
  failure task to a low-effort model because it is "small".

### Memory discipline (agents do their own housekeeping)

The host has OOM-killed agents and the title before. Every agent's task text
carries these rules, and the agent is responsible for them, not the orchestrator:

- **One build at a time per agent**; never run `cargo` and a title/GPU test in the
  same worktree simultaneously. Use `CARGO_TARGET_DIR` unique to the task.
- **Corpus sweeps at most 4 threads** when other work runs, 8 only on an idle
  host; always `--rpf` at `$GAME_DUMP/shaders.rpf`, never the dump directory (that
  one inflated every RPF ~19 GB and OOM-killed this host).
- **Delete your own `target-<task>` when the task is merged** (or on cancellation);
  a cancelled task's target dir is dead weight (~10–20 GB across a day).
- **Kill your own leftovers before reporting**: `wineserver -k` for your prefix
  use, `pkill -f 'xcl.exe run'` for your run, no parked `winedevice.exe`. A run
  that has exited but left a parked host is a failure to housekeep.
- **Check `free -g` before a title run or a sweep**; if available < 12 GB, wait or
  reduce parallelism and say so in the result.
- **DXC thread count: owner runs auto, agent runs bounded.** `run-xcl.sh` no
  longer pins `XCL_DXC_THREADS`; the pool resolves to `cores - 1` (23 on this
  host) with `wait_for_memory` as the backstop. An agent that runs the title
  while builds/tests are in flight sets `XCL_DXC_THREADS=8` (12 only when the
  host is otherwise idle) so a cold preparation cannot starve the other work.
  Never set it to 1-4: a fixed 4 was the wrapper bug that capped cold prep at a
  quarter of the machine. Record the value used in the task result.
- **Never leave a `sleep`/`tail -f`/polling loop running**; use the harness's job
  waiting.
- Report the peak memory you observed (or the OOM you hit) in the task result.
- Give every agent: **"read `prompts/direction.md` first"**, the acceptance, the
  exact commands, the revision base, and "skip build/lint/test mid-flight; run once
  at the end". Use `prompts/agent-task-template.md` for the standing context and
  the four-heading task body. The direction is not optional context: an agent that
  does not know the correctness-first order, the no-reinvention rule and the
  public-information rule can satisfy its task and still damage the product.
- Read-only audits use `scout`; edits use `task`. Each agent's result is a claim:
  the integration owner (me) reruns the acceptance before merging.
- **TODOs track dispatch**: `todo init` with phases (synthesis, queue, upkeep,
  instructions) and one item per task, review, sync and upkeep step; update it
  beside the next real tool call, never as a turn of its own. The list is the
  session's queue: everything that needs dispatching, reviewing or recording is
  on it, and a phase is done only when its items are done.

## The merge model that works here (T-095 pattern)

- **The working line is `main` on `dudenudem/xcl`** (pushed whenever a task is green). `xcl-dev/main` is the upstream base. Per-task branches (`task/<id>-<slug>`) exist only inside their worktrees, merge into `main`, and are deleted; there is no `task/T-095-on-main` line (that name was an integration task, not the branch — the prior handoff got this wrong on 2026-11-30).
- Main keeps its upstream base (`xcl-dev/main`), so it fast-forwards at any time.
- The Linux stack merges as its **runtime layer** only: `hle/**`, `host.rs`,
  `vfs_hooks.rs`, `eh.rs` from `rf/linux/stack` `4e0ce6ad`. The translator
  (`gpu/dxil/**`, `gpu/recomp/**`) and `gpu/{uma,texture,effects,tiling}.rs` stay
  main's.
- Merging the stack wholesale does not compile: 60 files / 883 hunks, and side
  picking leaves 143 symbol errors (`VAR_XLW`, `x64_lds_order`, `IO_GROUP_LIMIT`),
  because the stack is old-main lineage.
- Symbols the ported layer needs are filled from **main's own definitions**; the
  only no-op is `sparse::settle_readbacks`, justified because this tree's readbacks
  are synchronous.
- After any HLE change, repeat the read-only cross-subsystem audit (137 refs, 0
  stack-only symbols at the last check).

## Iteration cost first (make the long thing short before doing it)

A long run is a decision, not a default. Before starting work that needs a
40-minute preparation, a 30-minute world run or a full-corpus sweep, check the
backlog for an **enabler** that makes the same question cheap, and do that first
when it costs less than the long run itself:

- **Used-only preparation (T-125)** turns an 83-minute full pass into a
  used-set pass; the fixed-slice benchmark (`scripts/prep-bench.sh`, 1/20 =
  ~1,300 records, 40–93 s) answers throughput questions in minutes.
- **A sample sweep** (`--sample N`) answers coverage questions; the full
  `--sample 0` sweep is for the gate, not for iteration.
- **Synthetic tests** (unit, differential, CPU-only) answer mechanism
  questions; the title run answers only integration questions.
- **Input and instrumentation first**: a run that needs a human (T-142's
  presses) or a capture that does not exist (T-007) makes every later run
  cost more — fix the enabler before spending runs.
- **Derive before rerunning**: the answer is often already in `last-run.log`,
  a MangoApp CSV, a `report.json` or a saved sweep; read it first, rerun once
  with the right switches.

Rules that follow:

1. **One variable per run**, and a written question the run answers. If the
   question can be answered from existing logs, do not run.
2. **Smallest input that answers it**: one record, a 1/20 slice, a 200-program
   sample, one frame — before the full set.
3. **Sequence enablers → diagnosis → fix → one full validation.** The full
   validation is the last step and runs once, not between edits.
4. **If a long run is unavoidable, make it earn more than one answer**: add the
   captures/logs the next questions will need in the same run.
5. **Record the cost** (wall time, records/s, presents) with every result, so the
   next session can judge whether a rerun is worth it.

## Review gate (pre-merge, added 2026-11-30)

Green is not enough to merge or push. Before a merge into `main` and before the push
that carries it:

- An agent branch over ~100 lines, or touching memory/codegen semantics, gets a
  read-only `reviewer` pass on the diff: findings with file:line and severity, and a
  verdict "merge as is / fix first".
- P1 (correctness, deadlock, data) and P2 (behaviour) findings are fixed before the
  merge and the push; P3s become tasks.
- Every fix of a known failure names its **regression test**: it fails before the fix
  and passes after it, and its doc names the mutation. No test means the task note
  records why the failure cannot be reproduced and what manual check replaces it.
- Diffs under ~100 lines with no semantic change may land on build + focused tests;
  the task note states that choice and the test counts.
- The review verdict and its findings go into the merged task's notes. This is the
  pre-merge counterpart of "Post-merge review" below; both are required.

## Post-merge review (standards, not just green)

Green is not the standard. After a task merges, the integration owner reviews the
commit against `13-engineering-standards.md` (research workspace root) before the next
task in that area:

- **Check for dead code first.** A tested module nothing calls is tech debt, not
  a feature: name the callers of every new public entry point, or record the
  follow-up task that will wire it.
- **Check test quality**: a test that passes with the feature removed is not a
  test. The reviewer must state what mutation it catches.
- **Check for placeholder behaviour**: silent fallbacks, `unwrap`/`allow` in
  production paths, duplicated logic beside an existing path, scripts that
  re-implement a Rust gate.
- **Large findings become new tasks**, not edits to a merged commit: re-cut the
  task with the evidence, size it, and put it in the queue. Small findings are
  fixed in a follow-up commit on a `task/<id>-fix` branch.
- Reviews are read-only (`reviewer` agent) and their claims are re-verified by
  the owner before any code changes.
- The review verdict and its task list go into the merged task's `notes`.

## Beyond I1

Order is by dependency and product value, not by initiative number. Re-check it
each session against `backlog.json` and main's log. Re-ordered 2026-11-29 after
the post-merge review and the upstream survey (74 commits, `0fe06eb0`).

0. **Sync first (T-105 cycle 2)** when upstream has rewritten files our open tasks
   target. Upstream is actively changing `gpu/dxil/lower_geom.rs`, `lower_valu.rs`,
   `lower_wide.rs` and `shaders.rs`; the mesh and preparation tasks are re-derived
   against the new base, not before. Known conflict points: `lower_valu.rs` /
   `lower_wide.rs` (our T-021), `shaders.rs` (T-072/T-077), `vram.rs` (T-035).
1. **Crash (T-114 -> T-115)**. The world crash is external (vkd3d container walk);
   T-114 tests the dxil-spv lead with a fresh master build; T-115 traces what the
   title actually uses (mesh, RT, DS, bindless) so the backlog stops guessing.
2. **Preparation and caches (T-072/T-077)**, re-derived on the synced base. Cold
   preparation is ~83 min at 4-way admission; upstream's warm-key exclusion list
   is the template. This is the single change that makes every later measurement
   cheaper.
3. **Instruments (T-006/T-007/T-008/T-010/T-011/T-075)** before any performance
   claim. Today's 3.6 fps / 281 ms / 9% GPU load is a snapshot, not a baseline.
4. **Memory made live (T-111 -> T-108/T-109)**. No production PageStore or
   VramResidency exists; until T-111 the residency work is decorative.
5. **Mesh**: T-118 first (32 KiB cap + cull flags in the HLSL path - correctness
   today), then T-116 (phase-boundary classifier), T-117 (rendezvous lowering),
   T-042 (direct exports), T-044 (differential). Align with upstream's
   `lower_geom.rs` stage-export validation rather than inventing a parallel one.
6. **Batching (T-070)** after the instruments show the CPU-bound share.
7. **Low value for this title until the trace says otherwise**: T-083 (formats
   absent from the corpus), T-091 (deferred tiers), T-034, T-036, T-062/T-064,
   T-110.

### Per-initiative process (do this in order, every time)

1. **Re-derive first.** Read the initiative's tasks against `origin/main`'s landed
   commits and mark superseded / partial / missing with notes. No work on a task
   main already satisfies except the test that proves it. (This turned five I1
   tasks into `review`; do it before I4 especially.)
2. **Write the brief** at `prompts/<initiative>-<slug>.worker.md`, cloned from the
   I0 brief's skeleton: hard rules, step-0 baseline, upstream gate, task order,
   per-task notes, report contract — plus the machine facts (pack path, GE-Wine
   prefix, `XCL_PREPARE`, the 2-build/1-GPU rule) and a pointer to this file.
3. **Dispatch** on one worktree per task; `scout` for audits, `task` for edits;
   TODOs track the dispatch; rerun every acceptance before merging to
   `dudenudem/main`.
4. **Batch the architectural questions** for the owner instead of guessing.

### No invented scope

An initiative whose definition is unclear is a `blocked` note with options, never
speculative work. If main invalidates an initiative's premise (I4 is the likely
case), say so in the brief and re-cut the tasks before spawning anything.

### Queued architectural questions (owner)

- **T-096**: is the stack's multi-wave group-barrier lowering safe under main's
  loop/split rules, or is `2ca91276`'s refusal correct? The direct gate moves
  13,243 → 22,445 only if the former; do not reintroduce an unsafe lowering.
- **T-026**: is interpreter coverage (VINTRP 10,257, MIMG 8,889, DS, VOP3P) worth
  pursuing, given 704 comparable PS programs and 0 mismatches? It buys V3 evidence
  only.

- **Upstream convergence is frontloaded, not optional.** Sync at session start,
  after ~2 h, and after any task whose area main is actively changing. Syncing is
  optional only when upstream has *stopped* following our direction - and that
  needs evidence (a delta that contradicts a decision, e.g. reintroducing a
  lowering we proved unsafe), not a feeling. After every sync, re-derive the
  tasks closed against the old base: "verified on base X" is not "done forever".
- **T-097 (fused FMA) is a toolchain limit, not a lowering bug.** HLSL `mad`
  already emits `dx.op.tertiary` (FMad); dxil-spirv maps it to GLSLstd450 `Fma`,
  Mesa splits `ffma_weak` into fmul+fadd, and RADV cannot re-fuse when a non-fused
  MAD shares the product. The direct route is correct (`0x73FFFFFF`); only the HLSL
  route fails on the shared-operand test. Options: move dxil-spirv/Mesa to strict
  `OpFmaKHR`, re-scope the test to the direct route, or keep it red as a marker.
  Product default is direct (`ab375836`), so runtime impact is bounded.
- **I2/A1 (T-090)**: synthetic GDK guest vs shim-side reported-budget only; the
  retail title does not call the statistics APIs before the account picker.

## Session start checklist

1. `git -C $SRC status` and `git log --oneline -3` on the
   branch; confirm `dudenudem/main` matches what this file records.
2. Read the newest `notes` on every task in `doing`, `review`, `blocked`.
3. Check for unfinished jobs: `o2ctl services ls`, `proc://`, and any `bg_*` the
   harness reports.
4. Re-read this file and `12-work-breakdown.md` §10 before committing.

## Fork issues (dudenudem/xcl) — triage, don't ignore

Our fork's issue tracker is ours to run. Check it at session start and every ~2 h
(`gh issue list -R dudenudem/xcl --state open --limit 50`), and treat each issue
as a backlog candidate:

- **Compare against the backlog first.** If an issue matches an existing task,
  append its evidence to that task's notes (a reproduction, a log, a build) rather
  than creating a second task. If it is already fixed upstream or by us, close it
  with the commit that fixes it.
- **New, valid issue**: weigh its impact against the current work (crash >
  memory/world load > correctness > performance > feature > tooling), then create
  a task with `prompts/backlog_task.py` and schedule it where that impact places
  it. **Not the highest priority by default** — the backlog's order stands; an
  issue earns a place, not the top.
- **Suspicious, spam, harmful or copyright-infringing content** (off-topic ads,
  malware links, leaked game data or proprietary assets, personal data, anything
  that looks like an attack on a contributor): do not engage, do not follow links,
  do not download attachments. **Edit the issue body and title to nothing, then
  close it** (`gh issue edit <n> -R dudenudem/xcl --title "-" --body ""`,
  `gh issue close <n> -R dudenudem/xcl`). Record the action in a dated note.
  **Scope: only `dudenudem/xcl`'s own issue tracker.** Never edit, close, comment
  on or otherwise touch an issue or PR in `xcl-dev/xcl` or any other repository —
  that remains read-only regardless of content; report it to the owner instead.
- **Never** post game data, keys, copyrighted assets or personal data in an issue
  or comment, ours or upstream's; the public-information rule applies to issue
  text too.
- The upstream tracker (`xcl-dev/xcl`) stays **read-only**: read issues/PRs, never
  comment (the #3442 comment was a one-time owner authorization).

## Merge queue (periodic, to avoid duplicate work)

`https://github.com/xcl-dev/xcl/issues/3041` is the project's merge queue: the
PRs ready to merge, the ranked queue, claims and merge checks, and the list of
PRs whose checks disagree. Read it at session start and every ~2 hours with the
upstream reconciliation; it is the cheapest way to avoid re-implementing work
that is about to land.

- For each PR in **Ready to merge** and the **top 20 of the queue**, check our
  open tasks for a duplicate (title keywords + the file it touches). Examples
  found 2026-11-29: #2398 saturates 16-bit CLAMP (our T-021), #1322 handles NaN
  rays in `intersect_node` (our T-106/T-063), #2652 serializes the
  `wait_for_memory` admission (our prep-contention hunt), #2540 validates
  translated-cache containers (our T-119/T-123).
- If a PR duplicates a task we have already merged, record it in that task's
  notes ("upstream will merge #N; expect a conflict at the next sync") and
  prefer the upstream shape when syncing.
- If a PR duplicates an open task, do not start the task; wait for the PR or
  re-scope the task to the test that proves it.
- The queue's risk model counts translator-source changes as re-translation for
  every tester (risk -1). That is the same iteration cost we are fighting: treat
  "touches translator sources" as a cost signal in our own task order.
- We do not post claims, checks or comments there (nothing leaves this machine
  except `dudenudem/xcl`); the queue is read-only for us.

## Upstream reconciliation (periodic, not once)

Main moves under us; a task can be superseded between dispatch and merge.

- At every session start and every ~2 hours of work: `git fetch origin`, then
  `git rev-list --count <last-synced-main>..origin/main` and read the new titles.
- Grep the new commits for the keywords of every open task (`barrier`, `mesh`,
  `interp`, `prepar`, `VOP3P`, `MIMG`, `sparse`, `VRAM`, `present`, `cache`).
- For each hit: check the code, not the message. If main satisfies the task, close
  it with a note naming the commit and add the test that proves it; if it changes
  a task's premise, re-cut the task before any agent works on it.
- Record the sync point (`last-synced-main`) in this file after each check so the
  next session knows what was already reconciled.
- Never rebase `dudenudem/main` silently; merge or fast-forward, and rerun the
  gate after any upstream sync that touches the translator.

**Sync point:** `last-synced-main` = `5b0d5fa3`, merged 2026-11-29 ~23:1x (25 commits, T-138, merge `a81db4b5`). **15 commits pending** (`5b0d5fa3..53e85fb1`: compact DXIL for giant shaders #3263/#2341, #2398 CLAMP duplicate, SSA fixes, gather4h, stand-in dedupe). Next check: session start.
commits, T-104; resolution table in `ab210f48`). The tree is deliberately ~60
commits behind the newest head - sync per cycle, not hourly (T-105). Next check:
session start, or when a task's area shows upstream movement.

## Known state at handover

Updated 2026-11-29 15:05.

- `dudenudem/main` = `ade6ca4e` (T-082), pushed. Build green. Gate direct
  13,365/22,445 (identical to the pre-convergence baseline), recomp 26,698/26,698.
- Landed today after the T-104 convergence (`7a649b0e`): **T-106** `64808f83`
  (RT harness mode bit + NaN/Inf ray rule, bvh 19/19, differential 0 ULP),
  **T-035** `385a6b08` (`report.json` residency block + consistency gate),
  **T-082** `ade6ca4e` (DirectStorage frame-list scatter, 10 + 49 tests).
- In flight: **T-107** (world crash on vkd3d 3.2.0: `d3d12core+0x28c726`, XCL
  frame `xcl.exe+0xa0e09b` on the stack; resolving the frame + RTS0 layout),
  **T-063** (BVH traversal semantics), **T-060** (RT metadata parity).
- **Iteration cost is the biggest product problem**: cold preparation is 26,503
  records at ~5.3/s (~83 min) because the memory gate admits only ~4 of the 31
  dxc workers (4 xcl-dxc threads at 99%, 4.3 of 32 cores); warm cache is 446/s.
  T-072 owns the fix (honest availability / reserve override), T-077 the cache
  keying. Every verification on a new build pays it.
- T-102 is `doing` (3.2.0 does not fix the world crash; different offset, XCL
  frame on the stack). T-093 blocked (guest half needs GDK or a host probe).
  T-105 pinned. Direct MS 0/8,724 and GS 195/390 remain main's `2ca91276` refusal
  (T-096 answered: do not restore the lowering).
- Cross-vendor (NVIDIA 32-lane) and the retail pixel-diff shaders are recorded
  gaps; AMD results do not cover them.

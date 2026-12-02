# I0 — Foundation & Harness · worker brief

You are the sole worker on initiative **I0**. You own one repository, one branch,
and the tasks listed here. You do not touch other initiatives' tasks.

**Everything runs on this machine.** There is no remote runner, no CI service and
no second host. Every number you report comes from `$WORK` on
this box, or it is not a number.

| | |
|---|---|
| Repo | `https://github.com/xcl-dev/xcl` |
| Worktree | `$SRC` |
| Branch | `xcl-main-amd-linux` |
| HEAD at handover | `e3fd690e5501888f878a387b0192272ffa08c650` |
| Backup refs | branch `backup/pre-rebase-2026-11-28`, tag `pre-rebase-2026-11-28` |
| Build target | `x86_64-pc-windows-gnu` (mingw-w64-gcc 16.2, rustc 1.96.1) |
| Retail dump | `$WORK/$GAME_DUMP` — read-only, never write into it |
| Runner | `$WORK/run-xcl.sh` |
| Updater | `$WORK/update-xcl.sh` |
| Prior art | `trustno1-coder/VIctory-NVIDIA` — findings and test shapes, never code (§6) |

Measured on this machine, 2026-11-28:

```
GPU        AMD Radeon RX 7900 XTX (RADV NAVI31), Vulkan 1.4.363, Mesa 26.3.1-arch1.3
Kernel     7.3.6-zen1-1-zen
Wine       GE-Proton11-14-viewtree (files/bin/wine + Vice-Tay's patched wineserver)
           — the system `wine` (11.23) is NOT the one the title runs under
vkd3d-proton 3.1.0 in `prefix/` — the version prior art saw crash (§1)
dxcompiler.dll 1.9.0.1 beside xcl.exe; there is no dxil.dll
rustc/cargo 1.96.1, target x86_64-pc-windows-gnu, mingw-w64-gcc 16.2
cargo-xwin 0.24.2, clang 23.1.5, LLD 23.1.5 — installed, never yet used on this tree
```

Read first, in this order: `$WORK/AGENTS.md` (the local wrapper
doc — it is authoritative for how this tree is built, run and updated), then the
repo's `AGENTS.md` and `CONTRIBUTING.md`, then `11-implementation-plan.md`,
`12-work-breakdown.md`, `13-engineering-standards.md`, `14-validation-strategy.md`
and `07-prior-art.md` §7 in `$RESEARCH/`. `13` is
binding: every task below names standard IDs (`U*`, `E*`, `R*`, `S*`, `P*`,
`T*`) and you must satisfy them, not just the acceptance line.

---

## 0. Hard rules

1. **No game data, no keys, no SDK headers in the repo.** The dump is
   `$WORK/$GAME_DUMP` and it stays outside the tree. Packs are
   addressed by an environment variable, never by a path committed to git. A
   test that needs the pack skips with a reason when the variable is unset — a
   skip is reported, never counted as a pass.
2. **Local only, with one exception: T-094 pushes its result branch to the
   `dudenudem/xcl` fork once acceptance passes.** `git remote add dudenudem
   https://github.com/dudenudem/xcl && git push -u dudenudem task/rebase-main`;
   that branch is the PR head for `xcl-dev/xcl`. No other pushes, no force-push,
   no branch deletion, and you do not open the PR — the owner does. T-001 may
   change local branch topology; nothing else may.
3. **One task, one branch**, named `task/<ID>-<slug>`. One logical change per
   commit. Tests land with the change they test.
4. **A failing gate is fixed, never silenced.** Do not delete tests, weaken
   assertions, add `#[ignore]`, or narrow a threshold to get green. If a gate is
   wrong, say so in the report with evidence and leave it red.
5. **Deferred work is out of scope.** `12` §11 defers the NVIDIA/≤16 GB tier:
   the 512 MB driver shader heap (P4, T-071, T-074), the 8/12/16 GB VRAM tiers,
   and the 32-lane-host halves of C5/T-023. Do not implement them. Do write the
   code paths parameterised so enabling them later is configuration.
6. **The census is the only checked-in measurement.** `tools/features.tsv.gz` in
   the research directory has 26,698 rows and 27 columns
   (`name api hw wave64 wave_hazard insts wqm saveexec cmpx readlane readfirst
   dswizzle dsperm permlane barrier bvh indirect interp lds atomic fmamix
   mullegacy cvt16 mbcnt clamp omod cube`). Every other number in the documents
   is a previous session's observation. See step 0.
7. **Measurement discipline is a rule, not a preference.** Every number you
   report is a **median**, never a mean, and you state the run count. Keep a
   comparison window only where `draws/frame` agrees within **5 %** — comparing
   frame rates across windows that draw different amounts is not a comparison.
   Write the vkd3d-proton version, the Mesa driver string and the commit hash
   beside every measurement. This comes from the only public measurement set on
   this GPU (`07` §7.5) and it binds T-008 and T-075.
8. **Prior art is findings, not code.** `VIctory-NVIDIA` is GPL-3.0-or-later, so
   the licence would permit copying, but the architecture differs: it emits HLSL
   from a separate crate and wraps host D3D12 directly; XCL has its own DXIL
   backend and its own D3D12X. Porting would be a rewrite in a diff's clothing.
   Take findings, layouts, test shapes and process — never paste code.
9. **This branch is not upstreamable as it stands, and you must not pretend
   otherwise.** `scripts/pr_check.py` rejects a PR whose **AI use** section names
   a small or open-weight model — its pattern list includes `deepseek` — and
   `xcl/AGENTS.md` says the repo does not accept such PRs. The work is valid
   locally; if the owner ever wants it upstream, that is their decision and their
   disclosure. **Never falsify the AI use section to get past the check.**

---

## 1. Step 0 — measure your own baseline before you change anything

Do this first and record the output. Do not quote a number from a document.

```bash
cd $SRC
git rev-parse HEAD
git log -1 --format='%h %cs %s'
git rev-list --count rf/linux/stack-amd-dev..HEAD   # ahead of the base
git rev-list --count HEAD..rf/linux/stack-amd-dev   # behind the base
git rev-list --count origin/main..HEAD
git rev-list --count HEAD..origin/main
cargo build --release --locked -p xcl --target x86_64-pc-windows-gnu
```

At handover this was: **0 behind and 2 ahead of `rf/linux/stack-amd-dev`**; 44
ahead of `origin/amd-dev`; 346 ahead of and 425 behind `origin/main`, whose
merge-base with this branch is `08db8020` (2026-11-26). The build was green in
40.47 s with 8 warnings. If your numbers differ, the tree moved — use yours and
say so. **Read §4.0 before drawing any conclusion from the `origin/main`
numbers.**

Record the toolchain and the platform. These go into every report:

```bash
vulkaninfo --summary | grep -iE 'deviceName|driverName|driverInfo|apiVersion'
uname -r
$SRC/target/x86_64-pc-windows-gnu/release/xcl.exe --version
```

For vkd3d-proton, read the version out of the prefix — do not assume:

```bash
strings $WORK/prefix/drive_c/windows/syswow64/d3d12core.dll \
  | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$'
```

**It currently reads 3.1.0, which is the version prior art saw die** within a
minute with `Exception 0xc000001d` inside `libnvidia-gpucomp` at
`vkCreateComputePipelines`; 3.2.0 got past it. They could not isolate which of
their two setup differences mattered, so 3.1.0 is *suspect, not proven-bad* —
but it is what is installed here, so a crash at pipeline creation is the first
hypothesis, not the last. Related local note from `AGENTS.md`: this prefix's
`dxil-spirv` is older than `master` `b540c8a2`, and `XCL_DIRECT_DXIL=0` is the
fallback if direct DXIL crashes.

Then run the corpus gate and save its JSON:

```bash
python3 scripts/coverage_gate.py \
  --xcl target/x86_64-pc-windows-gnu/release/xcl.exe \
  --rpf $WORK/$GAME_DUMP --threads 8
```

The gate shells out to `xcl shaders <pack> --direct --sample 0 --json` and
compares per-stage counts against `tests/data/coverage-baseline.json`. It exits
**1** on a regression, **2** when no baseline exists. `--run-json <file>`
compares a saved sweep without the pack; `--update` rewrites the baseline. The
binary path matters — a `--target` build lands in
`target/x86_64-pc-windows-gnu/release/`, not `target/release/`, and the gate's
own docstring example uses the latter.

If `--rpf` rejects the dump directory, point it at the RPF inside it; `xcl
shaders` accepts a file, a folder or a `package.rpf`. If you cannot run the gate
at all, say so plainly and proceed with the build — **but a T-001 you cannot
gate is not a finished T-001**, so raise that early rather than at the end.

**On tests.** The command is:

```bash
cargo test --release --locked -p xcl --lib --target x86_64-pc-windows-gnu
```

run under Wine. The crate does not build for Linux natively, and the upstream
suite **is known red under Wine/RADV** (issue #3067). Record the pass/fail/skip
counts; **do not claim it passes and do not gate T-001 on it.** The corpus gate
is the gate.

---

## 2. Step 1 — the "already upstream?" gate, for every task

Upstream has already landed work this backlog was written as if it were open.
**Before writing any code for a task**, check whether the base already contains
the fix:

```bash
git log --oneline rf/linux/stack-amd-dev -- <the files the task names>
git log --oneline origin/main -- <the files the task names>
git log origin/main --oneline --grep='<keyword>' -i
git diff origin/main -- <file> | head -200
```

Known answers as of 2026-11-28 — verify each, do not assume:

| Task | Believed status | Check |
|---|---|---|
| T-003 | **already done** — `scripts/coverage_gate.py` + `tests/data/coverage-baseline.json` exist | `git log origin/main -- scripts/coverage_gate.py` |
| T-020 helper lanes / quad ballot | **partly done** — quad-read ballot landed (#2872) | `git log origin/main --grep=ballot -i` |
| T-023 wave64 fail-closed | **partly done** (#2964) | `git log origin/main --grep=wave64 -i` |
| T-022 cube arrays | present in **both** trees (#149) → test-only work | `git log origin/main --grep=cube -i` |
| T-061 40-bit address space | **fixed upstream** (#631) → becomes a regression guard | `git log origin/main --oneline --grep=40-bit --grep=40b -i` |
| T-040 group barriers (I3, not yours) | done (`2ca91276`) | — |
| P3 huge-program + direct-DXIL default | done (#1809, `afec444f`) | — |

Note that several of these are already in this tree through the ported Linux
stack (§4.0), not only through `origin/main`. Check the branch you are on first.

If a task is already satisfied, **do not reimplement it**. Convert it to: a test
that proves it holds on this tree, plus a note in the report that the task
closed as "already present, verified". That is the correct outcome, not a wasted
ticket.

---

## 3. Task order

Levels come from `depends` in `backlog.json`, not from a wave number. A task
starts the moment its own dependencies are merged and green.

```
T-001  (L0, integration, serial — blocks everything)
  ├── T-002  (L1, shader-core, serial — blocks I1)
  ├── T-003  (L1, verification)
  ├── T-004  (L1, verification)
  ├── T-006  (L1, verification)
  ├── T-031  (L1, host)
  ├── T-061  (L1, host)
  ├── T-070  (L1, host)
  ├── T-073  (L1, host)
  ├── T-080  (L1, streaming)
  └── T-081  (L1, streaming)
        then: T-005, T-007, T-008, T-009, T-010, T-011, T-032, T-033, ...
```

You are one worker, so run them in this order: **T-001 → T-002 → T-003 → T-004
→ T-005 → T-006 → T-007 → T-008 → T-009 → T-010 → T-011 → T-061 → T-031 →
T-070 → T-073 → T-080 → T-081**. T-003 and T-005 are the two that unblock
everyone else (the corpus gate and the program differential), so they go before
anything that can wait.

---

## 4. T-001 — bring the tree up to date, correctly

### 4.0 What this tree actually is

Read this before touching branch topology. The branch is **not** a stale fork of
`origin/main` waiting to be caught up. It is a curated stack:

```
origin/main  e13d6250 ──┐
                         │  merge-base 08db8020 (2026-11-26)
origin/amd-dev 7c795f5e ─┤
                         ├── rf/linux/stack-amd-dev  caf9bdd1   ← the real base
                         │        + 19 ported Linux PRs
                         └── xcl-main-amd-linux      e3fd690e   ← HEAD, +2 picks
                                  = base + #3090 + #3092 (`.xcl-picks`)
```

Measured now: **HEAD is 0 behind and 2 ahead of its base**, 44 ahead of
`origin/amd-dev`, and 346 ahead / 425 behind `origin/main`. The 19 ported Linux
PRs and the two picks are the reason `origin/main`'s Linux fixes are already in.

`$WORK/AGENTS.md` is explicit:

> **Do not merge `origin/main` into this tree.** `main` and `amd-dev` are 412
> commits apart; `git merge-tree` reports 163 conflicting files. `main`'s Linux
> fixes are in through the ported stack, which is the combination that was built
> and run upstream.

Its *number* is stale — `merge-tree --name-only` also prints `Auto-merging` lines
and overcounts; the measured figure today is **47 files / 588 hunks**, not 163.
Its *instruction* stands, and the owner set it deliberately. So T-001 has two
paths, and which one you take is not yours to choose:

### 4.1 Path A — follow the base (the default)

This is what `update-xcl.sh` does and what the owner runs. It is the whole of
T-001 unless the owner says otherwise.

```bash
cd $WORK
./update-xcl.sh --no-build     # fetch everything, rebase picks, report; no build
```

It fetches `origin/*`, `rf/linux/*` and every PR head in `.xcl-picks`, prints the
upstream heads, warns `PR #N MOVED` when a pick no longer matches its PR head,
then rebases `xcl-main-amd-linux` onto `rf/linux/stack-amd-dev`.

**`git rerere` is on, with `autoupdate = true`.** Two consequences:

- A resolution you make once is reused automatically next time. Good.
- An **auto-updated** resolution is applied without asking. During any rebase or
  merge, run `git rerere status` and `git rerere diff` and **read every reused
  resolution** before you accept it. A hunk that was resolved correctly against
  an older base can be wrong against this one, and autoupdate will stage it
  silently. That is the same failure shape as the `--ours` trap below, with the
  compiler's fingerprints wiped off.

If the rebase stops: resolve, `git add`, `git rebase --continue`. If a pick's PR
head moved, re-cherry-pick the new head with `-x` and update `.xcl-picks` — the
picks are `3090 b3e67617` and `3092 f00e1c4f` at handover, and `#3091` is
deliberately not picked (the base already shares console shader bytes by content
through `Blob`/`intern_blob`/`BLOBS`). If a pick merges upstream, drop it from
`.xcl-picks` rather than carrying it twice.

Then rebuild and go to §4.3.

### 4.2 Path B — merge `origin/main` — only if the owner asks for it

Do not start this on your own initiative. If the owner asks, here is the
measured cost and the only safe way to do it.

**This is not a rebase.** A linear rebase conflicts on commit 1 of 304.
`git cherry` finds 9 patch-equivalent commits; the other 295 need a semantic
read, not a diff read.

First reconcile: `git log --oneline --reverse origin/main..HEAD`, and for each
commit `git log origin/main -- <its files>`, marking it **already fixed /
partially fixed / open**. C1, C5, C6, C7, P3 and T-003 are expected to be
*already fixed* — most of them through the ported stack, which is why the merge
is smaller than the commit count suggests.

Then merge, one conflict pass instead of 304:

```bash
git switch -c task/T-001-merge-upstream
git merge origin/main          # 47 files conflict; resolve by subsystem
```

Every one of the 47 is bilateral — there is no directory you can take wholesale.
Measured against merge-base `08db8020`:

| Subsystem | Files | Upstream | Local |
|---|---|---|---|
| `gpu/dxil/` | 10 | `cfg.rs` 147/31, `kernel.rs` 128/26, `lower.rs` 223/30, `lower_valu.rs` 118/8, `module.rs` 186/35, `module/opt.rs` 597/4, `module/split.rs` 110/2, `compact.rs` 18/7, `compact_tests.rs` 25/32, `coverage.rs` 2/2 | `cfg.rs` 74/0, `kernel.rs` 204/37, `lower.rs` 274/31, `lower_valu.rs` 270/11, `module.rs` 264/48, `module/opt.rs` 1174/194, `module/split.rs` 52/11, `compact.rs` **778/69**, `compact_tests.rs` 86/33, `coverage.rs` 9/8 |
| `gpu/recomp/` | 6 | `dxc.rs` 441/57, `emit.rs` 289/50, `mod.rs` 178/40, `pso.rs` 617/72, `runner.rs` 86/5, `tests.rs` 682/58 | `dxc.rs` 570/35, `emit.rs` 1063/91, `mod.rs` 459/58, `pso.rs` 490/66, `runner.rs` 55/15, `tests.rs` 669/37 |
| `gpu/` (formats, memory) | 4 | `effects.rs` 199/36, `texture.rs` 574/103, `tiling.rs` 321/62, `uma.rs` 61/1 | `effects.rs` 71/7, `texture.rs` 378/20, `tiling.rs` 267/69, `uma.rs` 47/6 |
| `hle/d3d12x/` | 22 | `pso_async.rs` +10,719, `sparse.rs` +5,871, `real.rs` +3,904, `bind.rs` +2,244 | `bind.rs` +6,664, `real.rs` +5,076, `sparse.rs` +2,405, `pso_async.rs` +2,054 |
| other | 5 | `shaders.rs`, `host.rs`, `kernelx.rs`, `tests/e2e.rs`, `README.md` | same |

Resolve in this order, one subsystem per commit:

1. **`crates/xcl/src/gpu/dxil/` — 10 conflicted files, and both sides extended
   it.** This is not a directory the local branch lacks: it is present in both
   trees and only `select_tests.rs` is upstream-only, arriving clean. Do **not**
   take upstream wholesale here — `compact.rs` alone is +18 upstream against
   **+778 local**, and `module/opt.rs` is +597 against +1,174. Read each file;
   the upstream side is Windows-path correctness and validation, the local side
   is the AMD lowering the Linux port needs. A hunk where both are true needs a
   hand merge.
2. **`crates/xcl/src/gpu/recomp/`** — lighter than its size suggests: `emit.rs`
   is **5 hunks** despite 7,823 lines locally against 7,090 upstream, because
   the two sides mostly edited different regions. `pso.rs` 28 hunks, `mod.rs` 6,
   `runner.rs` 4, `dxc.rs` 4. Take upstream's correctness fixes (ballot, wave64,
   barriers) and keep the local AMD lowering. If a conflict cannot be resolved
   without deciding what a shader should compute, **stop and report it** with
   both sides quoted.
3. **`crates/xcl/src/gpu/`** — `effects.rs`, `texture.rs`, `tiling.rs`,
   `uma.rs`. Upstream's `texture.rs` is +574 and the local side +378; neither is
   dominant. These are formats and page state, and they feed T-080/T-081 and
   T-031, so resolve them before you start those tasks, not after.
4. **`crates/xcl/src/hle/d3d12x/` — the hard one, and the most bilateral.** 22
   files, 12 of them among the 15 heaviest in the merge. Neither side can be
   taken wholesale. Read each hunk: upstream's additions are Windows-path
   correctness and instrumentation, the local side is the Linux/AMD memory and
   submission path. `present/preparation.rs`, `real/dispatch_chain.rs` and
   `real/two_pass_identity.rs` are submodule splits — check the parent module
   still declares them.
5. **`linux/`, `README.md`, `Cargo.toml`, `Cargo.lock`** — trivial; `cargo
   update` last, alone.

**The `--ours` trap.** Taking the local side of all 47 conflicts builds with
exactly 12 errors, all of one shape: upstream's *non-conflicted* code calls
symbols that live in files the local side won — `flush_indirect_split_records`,
`known_writable`, `real_lds_access`, `ComputeCoalescingStats`,
`RankedPreloadStats`, `AllocatorSubmitStats`, `compute_coalescing_stats`,
`ranked_preload_stats`, `allocator_submit_stats`,
`Module::referenced_bindings`, `Partner::Unsupported`. Filling those 12 makes
the build green while silently dropping the rest of upstream's hunks in those
files, which are behaviour fixes no compiler will report. **Do not treat a
green build as a finished merge.**

If Path B lands, `update-xcl.sh` becomes wrong for this tree — it rebases onto
`rf/linux/stack-amd-dev`. Say so in the report and do not "fix" the script
without the owner.

### 4.3 Verify

```bash
cargo build --release --locked -p xcl --target x86_64-pc-windows-gnu
python3 scripts/coverage_gate.py --xcl target/x86_64-pc-windows-gnu/release/xcl.exe --rpf $WORK/$GAME_DUMP
```

Plus a real run, which is the only thing that proves the tree boots:

```bash
cd $WORK && ./run-xcl.sh      # 300 s, gamescope 1920x1080
```

`run-xcl.sh` runs the title under `bwrap --unshare-net` (no network at all),
with `XCL_DATA_ROOT=Z:\opt\Games\XboxGameTest\data`, the vkd3d shader cache at
`vkd3d-cache/`, and the log at `logs/last-run.log`. Check that log for
`present: first game frame shown`, the `D3D12.X: console code so far:` counters,
and the clean `XCL_RUN_SECONDS: N s – ending the title` line. **Boot is black
for roughly the first 100 presented frames and the account picker appears around
frame ~999** — that is not a bug; use `XCL_FRAME_DUMP=1` to look at a later
frame instead of calling it a regression.

Clean stop if the Wine host parks at exit:
`WINEPREFIX=$WORK/prefix <GE>/files/bin/wineserver -k`.

**Acceptance:** the build is green, the corpus gate translates no fewer programs
per stage than the pre-merge baseline you recorded in step 0, and — on Path B
only — the ported commits and picks are all still present.

Record the new base commit, the reconcile table (Path B) or the rebase result
(Path A), and the gate numbers in `backlog.json` under T-001.

**Stop conditions** — report instead of guessing:

- a conflict whose resolution changes what a shader computes and neither side is
  obviously right;
- more than ~15 files still conflicted in one subsystem after a day of work
  (that means the merge needs a topic-by-topic split, which is a decision for
  the owner, not for you);
- the tree builds but the corpus gate regresses by stage (that is a semantic
  merge error, and it is exactly what the gate exists to catch);
- `git rerere` autoupdated a hunk you cannot justify.

### 4.4 The MSVC build check — once, at the end of T-001

We build `x86_64-pc-windows-gnu` (mingw-w64-gcc 16.2). The closest public work on
this title builds the **same kind of D3D12 layer** for `x86_64-pc-windows-msvc`
with `cargo-xwin`, which is the more faithful target for the D3D12 and Windows
SDK headers — mingw's headers are a reimplementation, and a header disagreement
is exactly the class of bug a Linux-only build cannot show you.

`cargo-xwin 0.24.2`, `clang 23.1.5` and `LLD 23.1.5` are already installed here.
`AGENTS.md` records that this path "is not set up here", so expect it not to work
first try:

```bash
cargo xwin build --release --locked -p xcl --target x86_64-pc-windows-msvc
```

It downloads Microsoft's C runtime and Windows SDK under Microsoft's licence
terms. It is a **build-only** check, not a new shipping target, and it does not
change the default target. If it fails, report the first error verbatim and stop
— a few hours at most. It is a signal, not a gate. Do not commit anything it
produces.

---

## 5. Per-task notes

### T-002 — split `recomp/emit.rs` by instruction family

Pure move. `emit/{valu,salu,memory,ds,mimg,exp,branch}.rs`; `Mods`, operand
helpers and `translate` stay in shared modules. **No semantic change and no new
instruction** — the corpus gate output must be byte-identical before and after.
This is the task that unblocks I1, so it is second in your queue even though it
is not the most interesting.

### T-003 — corpus gate

`scripts/coverage_gate.py` already exists and already gates `--direct`.
**Do not write a second gate.** Four pieces of work:

1. Verify it runs against the local dump and the local prefix, with the binary at
   `target/x86_64-pc-windows-gnu/release/xcl.exe`.
2. Extend it to a second sweep over the **HLSL/`--recomp`** path
   (`xcl shaders <pack> --recomp --json`), so a stage that stops translating
   through HLSL is caught as well as one that stops translating direct. Check
   first whether `--recomp --json` emits a parseable report; if it does not, add
   the JSON output as part of this task. `--direct` also takes `--validate` and
   `--compare` (DXIL size against HLSL+DXC) — the second is a code-size signal
   for P3 and costs nothing to record.
3. Check in a fresh baseline from this tree with `--update`.
4. Sabotage it: break one lowering on a scratch branch and confirm the gate goes
   red with the right stage named. A gate you have not seen fail is not a gate.

**Cross-check, from prior art.** `apps/victory/src/census.rs` classifies every
`dll!function` import as ours / host / title / missing, with `--list-missing`
ranked by how many images use the symbol — the same shape as this gate, applied
to imports instead of shaders. Worth reading for the ranking idea. Their
`victory shaders` with `VICTORY_HOST_WAVE=32` counts **25,760** programs in
their cache against our **26,698** in the pack, and reports 225 they cannot
translate (198 containers with no VS/PS/CS/MS program, 22 wave64 with no wave32
lowering, 5 descriptor reads used only as data). That is a scope difference —
cache versus pack — not a contradiction, but it is an independent count of the
same corpus. Reconcile it here and say which count the gate is guarding.

### T-004 — instruction differential

Assemble with `rdna2::encode`, run on the GPU through the existing runner,
compare registers and memory against a reference. One test per mnemonic family;
new instructions land with their test. Wave32/64, partial `EXEC`, helper lanes.

**Test shape worth copying.** The RT work in §6 pins its hardware instruction
with a fixed, checked-in case list compared bit-for-bit on the GPU. Do the same
here: the case list is data in the repo, not generated per run, and the
comparison is bit-exact for integer and bitwise ops, ULP-bounded for float with
the bound stated in the test. A regenerated case list is a test that drifts with
the code it is testing.

### T-005 — program differential

Capture inputs (SGPR/VGPR/LDS/memory), run translated vs the reference
interpreter, compare every output lane and memory word. Needs a CLI to add a
captured case. **This is the harness T-025 and the whole of I1 depend on** — build
it for the PS stage first, then MS, then CS.

### T-006 — soak harness

30–60 min run recording presents, device removals, watchdog kills, peak
commit/VRAM, object counts, and the last lists/pipelines on failure. Clean stop
via `XCL_RUN_SECONDS`; clean up with `wineserver -k` and check for leftover
`winedevice.exe`/`gamescopereaper` from killed runs.

Build it on `run-xcl.sh`, not around it — that script already gives you the
gamescope host, the no-network `bwrap` sandbox, the right `WINEPREFIX`, the
vkd3d cache path and `logs/last-run.log`. Three facts from prior art and one
local:

- **`PROTON_LOG=1` reached 290 MB in one short run.** Use
  `PROTON_LOG='-seh,-unwind'`, and cap the log anyway — a soak that fills the
  disk fails as a disk error, not as a soak.
- **Record the vkd3d-proton version in the soak header.** It is 3.1.0 here, the
  suspect version; a soak that passes after an upgrade to 3.2.0 is not a
  regression in our code, and you cannot tell them apart after the fact.
- **`XCL_FRAME_DUMP=1`** writes every 120th presented frame to
  `data/<title>/logs/frame_<n>.bmp`. That is how a soak proves it was still
  drawing the right thing at minute 40, without a screenshot.
- **Never capture the whole screen.** If you need a window, capture XCL's
  geometry only (`hyprctl clients -j`, then `grim -g "x,y wxh"`).

### T-007 / T-008 / T-009 / T-010 / T-011

Frame capture/replay with per-pass pixel diff; metrics dashboard (frame time,
code MB, compile p99, cross-domain bytes); local gate runner; leak and refcount
detector; fault-injection harness.

**T-008 takes three rules from prior art, and they are not optional:**

- **Medians, never means.** Their own run read an fps *average* of 7.76 where
  the *median* read 2.44. A dashboard that reports a mean will make a stuttering
  build look acceptable.
- **Comparability gate.** Keep a window only where `draws/frame` agrees within
  5 %; annotate the rest as non-comparable instead of charting them.
- **Record the toolchain with the run** (rule 7): vkd3d-proton version, Mesa
  driver string, commit.

**T-009 is a local runner, not hosted CI.** Nothing here is pushed, so
`.github/workflows/` is upstream's and you must not extend it for this tree.
`scripts/pr_check.py` already runs locally with `--local` (it asks git instead of
the GitHub API) and already knows the repo's rules: required PR sections, game
data rejection, binary size, frame/commit regression thresholds. T-009 is a
local script plus a pre-push hook that runs the PR subset — the corpus gate on a
sample, `cargo test --lib` recorded but not gated (#3067), and `pr_check.py
--local`. Weekly soak is a cron entry on this machine, not a workflow file.

**T-011 has a working model:** `crates/victory-gpu/src/faultbook.rs` — every fix
records the symptom it kills and the run that proved it. That is the
sabotage-check discipline `14` asks for, in tool form. Read it for the record
shape, not the code.

### T-061 — 40-bit address discipline

Upstream already fixed the known case (#631). Your job is the **regression
guard**: a check that fails loudly on any GPU address ≥ 2^40, plus a 30-minute
run with zero occurrences. If the fix is genuinely absent from this tree,
implement it — but verify before you write.

### T-031 — page-state and dirty-tracking contract

Prior art names the failure mode this contract must forbid, from their own RT
work: **"an access to a page that is not there is lost: a read gives zero, a
store is dropped."** Silent. Either forbid it or make it loud — never leave it as
a zero. They also lost a write in 6 of 200 runs to a view mapped between the
guard look and the lock, which is the shape of race this contract has to close.

`crates/victory-gpu/src/heap_marks.rs` is write marks at production quality —
the design `07` §6 lists as still open. Read it for the contract, not the code.

### T-070 / T-073 / T-080 / T-081

Command/barrier batching, present and frame pacing, BCPack, tiling/detile. Host
and streaming lanes; independent of the harness work, so they can absorb any
idle time.

**T-073, one number that reframes the task.** Prior art found that "the 30 frames
a second were **the title's own frame interval**, not the layer's limit: found,
and lifted." So a run that sits at 30 fps is hitting the title's cadence, not our
ceiling. Note also that `run-xcl.sh` runs gamescope at `-r 60`, which is a cap of
its own — do not measure a frame rate through a 60 Hz gamescope and call it the
layer's limit. Confirm the interval mechanism (`PresentX` token cadence) before
you record 33 ms as a performance result, in either direction.

---

## 6. Reference artifacts

`trustno1-coder/VIctory-NVIDIA` (GPL-3.0-or-later) is the current head of the
VIctory family — Marvisak's VIctory → fxceless's fork → `readmet3xt-lab/foxhound`
→ this fork — and the closest public work to ours. `07` §7 is the summary; read
the source when a task needs the detail.

| Path | What it gives you | Task |
|---|---|---|
| `docs/findings.md` | "What was learned on the RX 7900 XTX" — our exact GPU, 2026-11-23..25. Frame breakdown, fault causes, negative results | T-008, T-011, T-073 |
| `docs/linux-proton.md` | `cargo-xwin` → `x86_64-pc-windows-msvc`; kernel 7.3.6; vkd3d-proton 3.1.0 crash; log volume | T-001, T-006 |
| `apps/victory/src/census.rs` | Import classification with a ranked missing list | T-003 |
| `crates/victory-gpu/src/faultbook.rs` | Fault book: symptom → fix → the run that proved it | T-011 |
| `crates/victory-gpu/src/heap_marks.rs` | Write marks at production quality | T-031, T-032 |
| `docs/fork-ray-tracing.md` | RT layout, and their explicit "missing page loses the access" gap | T-031 |

**What not to take:** their code, their crate layout, and any assumption that
their RT path works — by their own account it does not (35 → 23.5 fps on an RTX
5080 with "blown-out light and black patches").

---

## 7. Report contract

Every task returns exactly this, and nothing else is accepted as "done":

```
ID: T-0xx
Branch / commits: ...
Files changed: ...
Already upstream? yes/no — evidence (commit hash or "no match for <query>")
Prior art consulted: <path> — what it changed in what you did (or "none applies")
Tests run: ... (exact commands, and their real output)
Gate moved: Vx (before -> after, with the numbers you measured)
Metric: ... (median over N runs; vkd3d-proton 3.1.0 + Mesa + commit)
Run: ./run-xcl.sh exit code, frames shown, and the log lines you checked
Standards: U/E/R/S/P/T IDs satisfied, and how
Risks / follow-ups: ...
```

A task with no gate movement and no metric is a task you have not finished. A
task whose test you could not run is reported as unverified, with the command
that would verify it. `cargo test --lib` under Wine is red for reasons that
predate you (#3067) — report its counts, do not present it as a pass.

---

## 8. What not to do

- Do not reimplement what the base already has. Step 1 exists for this.
- Do not merge `origin/main` unless the owner asks. §4.0.
- Do not accept a `git rerere` autoupdated hunk you have not read.
- Do not take `gpu/dxil/` wholesale from upstream. `compact.rs` is +778 lines
  locally against +18 upstream; a wholesale pick deletes the AMD lowering.
- Do not write a second coverage gate, a second soak script, or a second
  differential harness. Extend the one that is there.
- Do not optimise before the gate that would catch the regression exists.
- Do not push, open a PR, or force anything, except the one T-094 push of
  `task/rebase-main` to `dudenudem/xcl` after acceptance (§0 rule 2).
- Do not falsify the AI use section of a PR description to satisfy
  `pr_check.py` (rule 9).
- Do not paste code from `VIctory-NVIDIA` — different architecture, and a port
  is a rewrite with extra steps.
- Do not touch I1's `emit/pixel.rs` work, I3's barrier analysis, or I5's RT
  harness. They belong to other workers and will collide with you.
- Do not screenshot the whole screen; use `XCL_FRAME_DUMP` or capture XCL's
  window geometry.
- Do not report a green gate you did not run, or a mean where the rule says
  median.

## 9. Standing corrections (owner, 2026-11-28)

These override earlier text where they conflict. Keep this section current as the
owner corrects the work.

- **Commit identity.** Every commit in this worktree is authored and committed as
  `XCL I0 worker <xcl-i0@localhost>`, never the repository's configured user:

  ```bash
  GIT_AUTHOR_NAME='XCL I0 worker' GIT_AUTHOR_EMAIL='xcl-i0@localhost' \
  GIT_COMMITTER_NAME='XCL I0 worker' GIT_COMMITTER_EMAIL='xcl-i0@localhost' \
  git commit ...
  ```

  A commit made with the wrong identity is amended with `--reset-author`.

- **Direction over gates.** Do not chase a test or a tally. If a gate needs a
  subsystem no consumer needs yet (the MS sample needing VOP3P packed math plus
  MIMG is the example), record the block and move to the dependent task that
  actually consumes the harness. Frontloading is preferred: T-025 was run before
  T-005's MS sample, and its ranking found **704 comparable PS programs, 0
  mismatches**, where the sample test had stopped at 8.

- **Merges.** Rule 2's "only T-001 may change topology" is relaxed on explicit
  owner request, per branch. The owner authorized merging T-003, the test-helper
  backport, T-002, T-008 and T-009 into `xcl-main-amd-linux`; nothing is pushed.

- **The corpus gate takes the pack, not the dump.** `--rpf <dump dir>` inflates
  every RPF (~19 GB) and OOM-killed this host at 8 threads; the gate resolves a
  directory holding `shaders.rpf` to that pack and prints a note.

- **The lib test target builds now.** Before `c443e1b0` it did not compile
  (`Uma::block_len`, `runner::device`); it is still red under Wine/RADV (#3067)
  and is recorded, never gated.

- **The differential's coverage is the ranking, not the sample.**
  `xcl progcase rank --pack <rpf> --stage PS --out tests/data/prog-rank-ps.json`
  is the T-025 report; `--with-names` keeps program names out of the repository.

- **T-093's probe found a negative result.** The retail title calls
  `XMemSetAllocationHooks` but no budget query before the account picker, so
  Q19's input API is not identified; `memory_queries` in `report.json` and the
  `XCL_TITLE_MEMORY*` overrides are in place for when a synthetic guest exists.

- **Commit identity is the repo config, not env vars.** Per `12` §10 the
  repo-local config is `DudeNudem (XCL I0 worker) <xcl-i0@localhost>`. The shell
  is persistent: an earlier `export GIT_AUTHOR_NAME=...` shadows the config and
  silently keeps the old identity. `unset GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL
  GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL` before committing, and check
  `git log -1 --format='%an <%ae>'` after.

- **Attribution for ported work.** Cherry-picked upstream/stack commits keep
  their authors; never run `--reset-author` over a range that contains one (it
  rewrites their authorship). A commit that hand-ports someone else's change
  says so in its message (`Based on <sha> by <author>`). The Linux integration
  branch is based on `rf/linux/stack` `4e0ce6ad`, whose history carries every
  stack author; that is the attribution for the Linux fixes.

- **T-095's merge pattern (2026-11-29).** Main keeps its upstream base; only the
  Linux *runtime* layer is taken from the stack (`hle/**`, `host.rs`,
  `vfs_hooks.rs`, `eh.rs` from `rf/linux/stack` `4e0ce6ad`). The translator
  stays main's - the stack's dxil is old-main lineage and a wholesale merge gives
  60 files/883 hunks and 143 symbol errors. Symbols the ported layer needs from
  main are filled from main's own definitions, never stubbed; the only no-op is
  `sparse::settle_readbacks`, justified because this tree's readbacks are
  synchronous. A read-only audit of the ported surface (137 cross-subsystem
  refs) found 0 stack-only symbols, which is the check to repeat after any HLE
  change.

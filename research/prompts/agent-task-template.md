# Agent task template (dispatch prompts)

Every dispatch has two parts: the **standing context** (identical each time) and
the **task body** (specific). The task body's first line is always the direction
pointer — an agent that does not read it can satisfy the task and still damage the
product.

## Standing context (paste and adjust the paths)

```
Worktree: $WORKTREE (branch task/<id>-<slug>, base <main sha>). Build with
CARGO_TARGET_DIR=$WORK/target-<id>. CPU-only unless the task owns
the title lane: no title runs, no GPU tests (the lane is owned by another agent).
Windows test binary: cargo test --release --locked -p xcl --lib
--target x86_64-pc-windows-gnu; run under WINEPREFIX=$WORK/prefix
WINEDLLOVERRIDES='d3d12,d3d12core,dxgi,d3dcompiler_47=n,b'
VKD3D_SHADER_CACHE_PATH=$WORK/vkd3d-cache
XCL_DXC_DIR='Z:\opt\Games\XboxGameTest\target-<id>\x86_64-pc-windows-gnu\release'
WINEDEBUG=-all $HOME/.steam/root/compatibilitytools.d/GE-Proton11-14-viewtree/files/bin/wine
<exe> <filter> --test-threads=1.
Kill any stale wineserver first (`pkill -9 wineserver`) and your own after
(`wineserver -k`); delete target-<id> if you stop; free -g before a run.
Commit identity: repo config `DudeNudem (XCL I0 worker) <xcl-i0@localhost>` after
`unset GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL`.
Never push, never open a PR. Read `prompts/direction.md` first, then T-<id> in
`$RESEARCH/backlog.json`.
```

Title-lane tasks add: the prefix stays on vkd3d master (`71cae091` + dxil-spv
`4096eb8d`), the runner is `$WORK/run-xcl.sh`, `XCL_DXC_THREADS=8`
when other work runs (12 when idle), and the crash/restore protocol.

## Task body (the four headings)

```
# Target
One paragraph: the files/symbols, the state today, the evidence (commit, log line,
number). No history, no praise.

# Change
Numbered steps, each with the file and the API. Name the pattern to reuse. State
what NOT to touch (out of scope).

# Acceptance
Observable results: the command and the number, the test that must fail without the
change, the gate unchanged, the commit on the branch. "Tests pass" is not enough;
say which tests and what they would catch.

# Report
Commit sha, test result lines, measured numbers, what was not tested, peak memory
or OOM.
```

## Model tier

Strong/high (`task:high`) for silent-failure work: barrier lowering, cache
identity, export mapping, proofs, and the review of those. Normal for tasks whose
acceptance is a test that fails loudly. Low for coverage/enumeration only.

## Failure modes seen (check the result for these)

- A task created only in the dispatch text (use `backlog_task.py` first).
- A commit without attribution on a cherry-pick (`-x` / `Based on <sha> by <author>`).
- Tests skipped because `XCL_DXC_DIR` was unset (false "device lane closed").
- Orphaned `wineserver`/`xcl.exe`/`gamescope` left behind; parked hosts.
- A full-suite run for a question a filter answered.
- A result that says "done" without the acceptance line quoted.

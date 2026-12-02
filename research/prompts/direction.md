# Direction (read this before your task)

This is the standing product direction for everyone working in this repo, agents
and orchestrator alike. Your task text adds the specifics; this file is the frame
they sit in.

## The product

A **correct, performant, RAM-friendly** emulator for the retail title, with the
title **playable**: it loads, it looks right, it runs at a stated frame rate, it
fits the memory budget, and it survives a soak.

## The order that never changes

1. **Correctness** — a crash or a wrong frame outranks any speedup. A visual
   difference is a bug, not a polish item.
2. **Performance** — measured against a stated target, on the same scene, never
   from a single run or a menu.
3. **Memory** — a budget, not a wish: the guest budget and the host tier are both
   explicit, and an eviction that stalls is a performance bug.

When two tasks compete, the one that removes a crash or a wrong pixel goes first.

## How work is done

- **Instrument before you optimise or claim.** If no measurement exists for what
  you are about to change, the measurement is part of the task.
- **Prove on the smallest input that answers the question** (one record, a 1/20
  slice, a 200-program sample, one frame), then validate once on the full flow.
  Record the cost (wall time, records/s, presents) with every number.
- **One variable per run**, and a written question the run answers.
- **Do not reinvent what already exists.** Before writing a helper, a test, an
  instrument or a convention, search the code, the tests and the collective
  learnings (`prompts/agent-learnings.md`) for it (`grep`, `lsp references`, the
  existing modules); reuse the existing pattern, the existing instrument and the
  existing test shape. A second way of doing the same thing is a defect even when
  both work. If a genuinely new convention is needed, say why in the commit and in
  the task note. The other kind of duplication — a task upstream already did — is
  the orchestrator's to catch before dispatch (`orchestrator-instructions.md`).
- **No dead code, no placeholders.** Name the caller of every new public item, or
  record the task that will wire it. A test must fail if the feature is removed.
- **Evidence, not adjectives.** Report the commit, the test result line, the log
  line, the number. Say what you did not test.

## Rules that apply to every agent

- **Standards**: `13-engineering-standards.md` is binding; the orchestrator
  reviews every merge against it.
- **Public information**: never name the title or its developer in code, commits,
  docs, notes or comments; write "new retail game" and "the developer".
- **Attribution**: cherry-picks keep the author (`git cherry-pick -x`); ports cite
  `Based on <sha> by <author>`; never `--reset-author` on upstream commits.
- **Security**: only `dudenudem/xcl`'s own issues may be edited or closed (and
  only to remove spam/harmful/copyright-infringing content). `xcl-dev/xcl` and
  every other repository are read-only; report anything suspicious to the owner.
- **Bookkeeping**: create tasks with `prompts/backlog_task.py` before spawning an
  agent; notes with `prompts/backlog_note.py`, dated, with numbers.
- **Machine hygiene**: one build at a time per agent; kill your own wineserver and
  runs; delete your `target-<task>` when merged; check `free -g` before a run.

## Where to look

- `prompts/orchestrator-instructions.md` — the process, constraints, traps.
- `prompts/agent-learnings.md` — the hard-won facts (Wine, prep, drivers).
- `backlog.json` — the only task file; `13-engineering-standards.md` — the bar.
- `docs/preparation-first-run.md` — what a tester's first run costs.

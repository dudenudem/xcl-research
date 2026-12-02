# The backlog: schema, gates, and workflow

This directory holds the full task backlog. `backlog.sanitized.json` is the data;
`OVERVIEW.md` is the reading map (status/initiative tables, open work, done list).

## Statuses

`todo` → `doing` → `review` → `done`, plus `blocked`, `deferred`, `cancelled`.
A new `done` transition requires a `result` object (the evidence: merge commit,
tests run, what was not tested), and the writer tool refuses one without it. Older
done tasks predate the rule and carry their evidence in the dated notes (54 of 96
at export).

## Fields

| Field | Meaning |
|---|---|
| `id` | `T-NNN`, stable, referenced by `depends` and by the notes |
| `title` | One-line statement, written when the task was created |
| `initiative`, `lane` | The plan bucket and the code area that owns the change |
| `gate` | Which verification gates the task moves (`V1`…`V9`) |
| `spec` | The task statement: evidence, what to change, acceptance |
| `depends` | Task ids that must land first |
| `files`, `tests` | Code and test locations the task touches |
| `standards` | The engineering-standard items it must satisfy (`U`/`E`/`R`/`S`/`P`/`T` ids in `research/13-engineering-standards.md`) |
| `reference`, `reference_source` | Upstream commits/PRs/issues or notes it is based on |
| `status` | See above |
| `notes` | Dated work log, newest last (see below) |
| `result` | Evidence object for new `done` transitions; older done tasks rely on their notes |
| `edge`, `parallel`, `work_item` | Optional scheduling/metadata fields |

## Notes

Each note is `{date, time, text}` and is a work log, not prose: what was tried, what
the run showed, what was decided, what failed. The last note is the most recent
state. Results on `done` tasks carry the merge commit, the tests that ran, and the
known gaps. This is the part to read when a title or spec looks stale — see below.

## Gates and standards

- **Task gates `V1`–`V9`** are defined in `research/11-implementation-plan.md` §3.5:
  - `V1` corpus gate — 100% baseline translation, 0 errors, checked-in summary; any
    regression fails it.
  - `V2` instruction differential — every instruction family against a reference.
  - `V3` program differential — captured inputs, every output lane and memory word.
  - `V4` RT differential — random rays against brute force.
  - `V5` frame capture/replay — replay a frame standalone, compare pixels per pass.
  - `V6` stability soak — 30–60 min of world, no device removal or watchdog, memory
    bounded.
  - `V7` performance gates — frame time on a fixed capture, shader code MB, compile
    p99, cross-domain bytes; preparation wall time and driver-blob reuse.
  - `V8` guest budget adherence — ceiling under host headroom, monotone, evict-stall
    p99 below 100 ms.
  - `V9` upscaler input fidelity — depth/normal/motion/jitter validity.
- **Property hierarchy `G0`–`G6`** is defined in
  `research/14-validation-strategy.md` §2 (instruction → program → pass/frame →
  title → soak → performance → generality). It is the map of what the gates prove
  and what they do not.
- Both schemes require an oracle and a falsification step: a gate nobody can fail is
  not a gate.

## Workflow

Two small tools reproduce the writers (included in `tools/`; they take an exclusive
lock and write atomically):

```bash
# create (validates initiative/lane/gate/spec, refuses duplicates)
python3 tools/backlog_task.py --title "..." --initiative I6 --lane preparation \
    --gate V6,V7 --spec "..." [--depends T-125,T-131] [--files a.rs,b.rs] [--tests "..."]

# append a dated note (and optionally move the status / attach the result)
python3 tools/backlog_note.py T-031 "what was done and what it showed" --status review
python3 tools/backlog_note.py T-031 "merged ...; tests ..." --status done --result result.json
```

The examples assume a `backlog.json` next to this README (the tools' default,
resolved relative to `tools/`). This snapshot ships `backlog.sanitized.json`, so add
`--backlog backlog.sanitized.json` to the commands or run
`cp backlog.sanitized.json backlog.json` first.

## Reading this snapshot

- Titles and specs are the **original** task statements. The dated notes carry the
  later corrections; when they disagree, the notes win. Example: `T-191`'s title
  names a present-path hypothesis that the diagnosis disproved — the real cause was
  a RADV page fault in a cold compute PSO build, and the fix refuses that record to
  the HLSL path.
- The snapshot is mid-flight. Some tasks in `review` were merged and verified after
  the export; the counts in `OVERVIEW.md` are a point-in-time view.
- Paths inside notes use the placeholders explained in the top-level `README.md`.

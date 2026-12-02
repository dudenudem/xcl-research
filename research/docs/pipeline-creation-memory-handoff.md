# Handoff prompt — pipeline-creation memory

Paste into a stronger model together with `docs/pipeline-creation-memory.md` (anonymized).

---

You are reviewing a memory-bound design for an emulator's pre-launch pipeline
preparation. Preparation must stay complete: deferring pipeline creation to gameplay is
not acceptable (it is the hitch we are removing).

Known: pipeline creation grows host memory per record (≈1.9 MB/record steady, but a single
large record can transiently spike many GB); the growth is provider-side per-pipeline
retention released only when the creating process ends; a 3,072 MB per-worker budget with
process-generations exists but was observed to be bypassed (≈20 GB worker, 21 GB HWM). The
budget is checked between records, sized for a 200 MB produced pipeline with a 512 MB
reserve, and reads resident working set (which host paging shrinks).

Proposed: commit-based budget; every preparation path under it; per-record peak database
(sample at 1 s); size-aware scheduling where large records build with global concurrency 1
in a process that exits afterwards; a cgroup memory/swap cap around the whole run. Target:
parallel workers ≤3 GB each, ≤16 GB total, one large process at a time, zero host swap.

Constrain your answer:
1. Is per-record process isolation the right containment unit for an opaque build whose
   peak cannot be interrupted? Better levers in the translation layer or driver?
2. How should a record's peak be estimated before its first build?
3. Can provider-retained memory be reclaimed without process exit, and does a persistent
   pipeline cache help or hurt?
4. Is private commit sufficient, or is a high-water check between records also needed?
5. What breaks in the size-aware scheduler (ordering, failure handling, determinism)?

Output: a design review — risks ranked, concrete changes, and the smallest experiment that
settles each open question.

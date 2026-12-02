#!/usr/bin/env python3
"""Create a backlog task, safely under concurrency and with the schema checked.

  backlog_task.py --title "..." --initiative I6 --lane preparation --gate V6,V7 \
      --spec "..." [--depends T-125,T-131] [--files a.rs,b.rs] [--tests "..."] \
      [--standards V6,P2] [--reference "..."] [--status todo|doing] [--id T-XXX]

Refuses: an empty title/spec/gate, a duplicate title (case-insensitive), an
unknown initiative, a dependency that does not exist, a status outside the
schema, and an explicit id that is taken. Without --id it takes the next free
number. Takes the same exclusive lock as backlog_note.py and writes atomically.

Create the task BEFORE spawning its agent: the backlog is the coordination
surface, and an agent whose task is missing is invisible to the next session.
"""
import argparse, datetime, fcntl, json, os, re, sys, tempfile

BACKLOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backlog.json")
STATUSES = {"todo", "doing", "review", "blocked", "deferred", "done"}
INITIATIVES = {f"I{i}" for i in range(0, 8)}


def split(value):
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--title", required=True)
    ap.add_argument("--initiative", required=True)
    ap.add_argument("--lane", default="general")
    ap.add_argument("--gate", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--depends", default="")
    ap.add_argument("--files", default="")
    ap.add_argument("--tests", default="")
    ap.add_argument("--standards", default="")
    ap.add_argument("--reference", default="")
    ap.add_argument("--status", choices=sorted(STATUSES), default="todo")
    ap.add_argument("--id")
    ap.add_argument("--backlog", default=BACKLOG)
    args = ap.parse_args(argv)

    title = args.title.strip()
    spec = args.spec.strip()
    if len(title) < 8:
        print("title too short: say what changes", file=sys.stderr)
        return 2
    if len(spec) < 40:
        print("spec too short: state the change, the evidence and the edge case", file=sys.stderr)
        return 2
    if not args.gate.strip():
        print("gate required (V*/E*/R*/S*/P*/T* ids)", file=sys.stderr)
        return 2
    if args.initiative not in INITIATIVES:
        print(f"unknown initiative {args.initiative}", file=sys.stderr)
        return 2
    if args.status == "done":
        print("refusing to create a task as done: done needs a run and a result", file=sys.stderr)
        return 2

    lock_path = args.backlog + ".lock"
    with open(lock_path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with open(args.backlog, encoding="utf-8") as f:
            doc = json.load(f)
        tasks = doc["tasks"]
        ids = {t["id"] for t in tasks}
        if args.id:
            tid = args.id if args.id.startswith("T-") else f"T-{args.id}"
            if tid in ids:
                print(f"{tid} already exists", file=sys.stderr)
                return 2
        else:
            nums = [int(m.group(1)) for t in tasks if (m := re.fullmatch(r"T-(\d+)", t["id"]))]
            tid = f"T-{max(nums, default=0) + 1}"
        lowered = title.lower()
        clash = next((t for t in tasks if t.get("title", "").lower() == lowered and t.get("status") != "cancelled"), None)
        if clash:
            print(f"a task with this title exists: {clash['id']}", file=sys.stderr)
            return 2
        missing = [d for d in split(args.depends) if d not in ids]
        if missing:
            print(f"unknown dependencies: {', '.join(missing)}", file=sys.stderr)
            return 2
        now = datetime.datetime.now()
        task = {
            "id": tid,
            "title": title,
            "initiative": args.initiative,
            "lane": args.lane,
            "gate": args.gate,
            "depends": split(args.depends),
            "spec": spec,
            "files": split(args.files),
            "tests": args.tests.strip(),
            "standards": split(args.standards),
            "status": args.status,
            "reference": args.reference.strip(),
            "notes": [{
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M"),
                "text": f"Created with backlog_task.py; {args.status}.",
            }],
        }
        tasks.append(task)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(args.backlog), prefix=".backlog-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, args.backlog)
        fcntl.flock(lock, fcntl.LOCK_UN)
    print(f"{tid}: created ({args.status}) - {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

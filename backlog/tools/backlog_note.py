#!/usr/bin/env python3
"""Append one dated note to a backlog task, safely under concurrency.

  backlog_note.py T-031 "text" [--status doing] [--result file.json]

Takes an exclusive lock on backlog.json.lock, re-reads the file, appends the note
(and optionally sets the status / result), writes atomically. Refuses an unknown
task id and refuses a status outside the schema.
"""
import argparse, datetime, fcntl, json, os, sys, tempfile

BACKLOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backlog.json")
STATUSES = {"todo", "doing", "review", "blocked", "deferred", "done"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("task")
    ap.add_argument("text")
    ap.add_argument("--status", choices=sorted(STATUSES))
    ap.add_argument("--result", help="JSON file with the task's result object (use with --status done)")
    ap.add_argument("--backlog", default=BACKLOG)
    args = ap.parse_args(argv)

    lock_path = args.backlog + ".lock"
    with open(lock_path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with open(args.backlog, encoding="utf-8") as f:
            doc = json.load(f)
        task = next((t for t in doc["tasks"] if t["id"] == args.task), None)
        if task is None:
            print(f"no task {args.task}", file=sys.stderr)
            return 2
        now = datetime.datetime.now()
        task.setdefault("notes", []).append({
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "text": args.text,
        })
        if args.status:
            if args.status == "done" and not args.result:
                print("refusing --status done without --result: a done task carries its evidence", file=sys.stderr)
                return 2
            task["status"] = args.status
        if args.result:
            with open(args.result, encoding="utf-8") as f:
                task["result"] = json.load(f)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(args.backlog), prefix=".backlog-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, args.backlog)
        fcntl.flock(lock, fcntl.LOCK_UN)
    print(f"{args.task}: note added" + (f", status {args.status}" if args.status else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

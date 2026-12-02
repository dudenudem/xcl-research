#!/usr/bin/env python3
"""Print the dependency levels of a backlog.

A task's level is the length of the longest chain of `depends` that ends at it.
Tasks on the same level may run concurrently only if they are in different
lanes; a task starts when its own dependencies are merged and green, never when
its whole level completes. Tasks with `"status": "deferred"` are excluded, and
no active task may depend on one.

    python3 tools/levels.py [backlog.json]
"""
import json
import sys
from collections import defaultdict

DEFERRED = "deferred"


def levels(tasks):
    active = [t for t in tasks if t.get("status") != DEFERRED]
    by_id = {t["id"]: t for t in active}
    for task in active:
        for dep in task.get("depends") or []:
            if dep not in by_id:
                raise SystemExit(
                    "%s: dependency %s is missing or deferred" % (task["id"], dep)
                )

    depth = {}

    def visit(task_id, trail=()):
        if task_id in depth:
            return depth[task_id]
        if task_id in trail:
            raise SystemExit("cycle: " + " -> ".join(trail + (task_id,)))
        deps = by_id[task_id].get("depends") or []
        depth[task_id] = 0 if not deps else 1 + max(
            visit(dep, trail + (task_id,)) for dep in deps
        )
        return depth[task_id]

    for task in active:
        visit(task["id"])
    return depth


def main(argv):
    path = argv[1] if len(argv) > 1 else "backlog.json"
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)

    depth = levels(data["tasks"])
    groups = defaultdict(list)
    for task_id, value in depth.items():
        groups[value].append(task_id)

    for value in sorted(groups):
        print("L%d: %s" % (value, ", ".join(sorted(groups[value]))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

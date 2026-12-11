---
name: tasks
description: Where project tasks, bugs and issues live and how to track them - vault/tracking/<area>/ with task/bug/issue lanes, one file per item, state = directory, transitions by git mv, IDs from bin/check_task_ids.py --next. Use whenever you would record a TODO, file a bug, start/finish/park an item, or are tempted to create a TASKS.md or TODO.md.
---

# tasks

READ FIRST: `vault/tracking/INDEX.md`. It is the authority; this is a signpost.

**Never create a `TASKS.md`, `TODO.md` or `*_TODO.md` beside the design.**

```
vault/tracking/<area>/        area = the design directory it is about (e.g. DramTester-KU5P)
  INDEX.md                    rollup
  task/  bug/  issue/         three lanes, each with its own INDEX.md and Next ID
    open/ active/ closed/ dropped/ deferred/   one file per item: <ID>.md
```

- **Pick the lane.** `task` = planned work. `bug` = a defect where you can
  state expected AND observed behaviour. `issue` = undiagnosed; it resolves
  into a bug, a task, or a recorded no-action.
- **Take the ID** from `bin/check_task_ids.py --next <area>/<lane>` (e.g.
  `--next DramTester-KU5P/task`). Bump the lane INDEX `Next ID:` line. Never
  recycle an ID; `-000` is the reserved template.
- **Filename == ID == H1** (`# TASK-008: ...`). List the item in the lane INDEX.
- **State is the directory; a transition is `git mv`**
  (`git mv open/TASK-002.md active/TASK-002.md`). Keep the `**Status:**` line
  in step. `deferred` names the condition it waits on.
- **Cite with the area:** "DramTester-KU5P TASK-002", never a bare ID.
- **Check before committing:** `bin/check_task_ids.py`.

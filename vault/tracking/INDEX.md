# Tracking

Where the work is: every task, bug and open question in this repo, one file
per item. The convention is RTLDesignSherpa's (`vault/tracking/INDEX.md`
there), adopted unchanged on 2026-12-09 along with its checker,
`bin/check_task_ids.py`.

```
vault/tracking/<area>/
  INDEX.md    rollup: counts + the lane pointers
  task/       planned work          INDEX.md + open/ active/ closed/ dropped/ deferred/
  bug/        defects               INDEX.md + open/ active/ closed/ dropped/ deferred/
  issue/      undiagnosed problems  INDEX.md + open/ active/ closed/ dropped/ deferred/
              ^ each state is a DIRECTORY holding one file per item, <ID>.md
```

The **area** is the design directory the item is about, so the tracker
mirrors the repo tree.

## Areas

| Area | What | Rollup |
|---|---|---|
| DramTester-KU5P | the XCKU5P carrier (rework of Antmicro's RDIMM DDR5 Tester rev 2.x) | [INDEX](DramTester-KU5P/INDEX.md) |

: Tracker areas

## Three lanes

| Lane | What it is | Test for "does it belong here?" |
|---|---|---|
| **task** | planned work we decided to do | It starts from INTENT. Nothing is wrong; we want something different. |
| **bug** | a defect with a reproduction | You can state the expected behaviour AND the observed one. |
| **issue** | an anomaly, risk or open question not yet diagnosed | It RESOLVES INTO a bug, a task, or a recorded no-action. |

: Lanes

An issue that turns out to be a defect closes as an issue and is re-filed as a
bug, each naming the other.

## Rules

- **One file per item; filename == ID == H1** (`# TASK-008: ...`). The checker
  fails on a mismatch.
- **State is the directory; a transition is `git mv`**
  (`git mv open/TASK-002.md active/TASK-002.md`). Keep the `**Status:**` line in
  step; a file in `closed/` that still says open is warned about.
- **The lane INDEX lists exactly the items on disk**, and its per-state count
  table matches the files. The checker compares both ways.
- **IDs:** `bin/check_task_ids.py --next <area>/<lane>` prints the next free
  ID; bump the lane INDEX `Next ID:` line. Never recycle a number. `-000` in
  every lane is the reserved template; copy it, never file against it.
- **Cite with the area:** "DramTester-KU5P TASK-002", never a bare ID.
- **`deferred`** is parked on a NAMED external condition, not a dumping ground.
- **New area:** copy an existing area's skeleton (lane INDEX files, `-000`
  templates, `.gitkeep` in each state directory), reset the counts and
  `Next ID` lines, and add it to the table above.
- **Never a `TODO.md` or `TASKS.md`** beside the design.

Check everything with `python3 bin/check_task_ids.py` before committing.

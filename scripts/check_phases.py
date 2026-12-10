#!/usr/bin/env python3
"""Check that the phase files, docs/PHASES.md and docs/PROGRESS.md agree.

Checks: every task is in all three files (no extra, no missing, no duplicates);
titles, owners, phase and status match; status words are valid; "done" has a date;
every task sits in exactly one sub-phase; no task of phase N starts before
phase N-1 is fully done (the phase gate); log folders exist and are not empty,
and a started phase has a session log.

Run:        python3 scripts/check_phases.py
Self-test:  python3 scripts/check_phases.py --self-test
Exit code 0 = all good, 1 = problems (each one is printed).
"""
import pathlib, re, sys, tempfile

PHASES = range(8)  # Phase 0 … Phase 7
SECTIONS = ["## Goal", "## Sub-phases", "## Tasks", "## What is finished", "## Checks before the phase is done", "## Log"]
STATUSES = {"todo", "doing", "review", "done", "blocked", "skipped"}  # skipped = owner decision, see DECISIONS
TASK_ID = re.compile(r"^P(\d+)-T\d\d$")
SUB_ID = re.compile(r"^(\d+)\.\d+$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SESSION_LOG = re.compile(r"^\d{4}-\d{2}-\d{2}-session\.md$")


def table_rows(text, first=TASK_ID):
    """Table rows whose first cell matches `first`, as lists of trimmed cells."""
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and first.match(cells[0]):
            yield cells


def read_tasks(rows, name, width, problems):
    """Map task ID -> row; report short rows and duplicates."""
    out = {}
    for cells in rows:
        tid = cells[0]
        if len(cells) < width:
            problems.append(f"{name}: row {tid} has {len(cells)} columns, needs {width}")
        elif tid in out:
            problems.append(f"{name}: {tid} is listed twice")
        else:
            out[tid] = cells
    return out


def check(root):
    root = pathlib.Path(root)
    problems, tasks, phase_subs = [], {}, {}  # tasks: tid -> [id, title, owner, status, done_on]
    for n in PHASES:
        name = f"docs/phases/phase-{n}.md"
        f = root / name
        if not f.is_file():
            problems.append(f"missing file: {name}")
            continue
        text = f.read_text(encoding="utf-8")
        for s in SECTIONS:
            if not re.search(rf"^{re.escape(s)}\s*$", text, re.M):
                problems.append(f"{name}: missing section '{s}'")
        mine = read_tasks(table_rows(text), name, 5, problems)
        if not mine:
            problems.append(f"{name}: no tasks")
        for tid, (_, _, _, status, done_on, *_) in mine.items():
            if not tid.startswith(f"P{n}-"):
                problems.append(f"{name}: {tid} belongs to another phase")
            if status not in STATUSES:
                problems.append(f"{name}: {tid} status '{status}' is not one of {sorted(STATUSES)}")
            if status == "done" and not DATE.match(done_on):
                problems.append(f"{name}: {tid} is done but 'Done on' is '{done_on}', not a date")
            tasks.setdefault(tid, mine[tid])
        seen, subs = {}, []
        for cells in table_rows(text, SUB_ID):
            sid = cells[0]
            subs.append(sid)
            if SUB_ID.match(sid).group(1) != str(n):
                problems.append(f"{name}: sub-phase {sid} belongs to another phase")
            for tid in filter(None, (x.strip() for x in (cells[2] if len(cells) > 2 else "").split(","))):
                if tid not in mine:
                    problems.append(f"{name}: sub-phase {sid} lists {tid}, which is not in the task table")
                elif tid in seen:
                    problems.append(f"{name}: {tid} is in sub-phases {seen[tid]} and {sid}")
                seen.setdefault(tid, sid)
        for tid in sorted(mine.keys() - seen.keys()):
            problems.append(f"{name}: {tid} is in no sub-phase")
        phase_subs[n] = subs
        logs = root / f"logs/phase-{n}"
        files = [p.name for p in logs.iterdir()] if logs.is_dir() else None
        if files is None:
            problems.append(f"missing folder: logs/phase-{n}")
        elif not files:
            problems.append(f"logs/phase-{n} is empty")
        elif any(t[3] != "todo" for t in mine.values()) and not any(SESSION_LOG.match(x) for x in files):
            problems.append(f"logs/phase-{n}: phase has started but has no YYYY-MM-DD-session.md log")

    # Phase gate: nothing in phase N moves until every task in phase N-1 is done (or skipped by the owner).
    for n in PHASES[1:]:
        prev_open = [t for t, c in tasks.items() if t.startswith(f"P{n-1}-") and c[3] not in ("done", "skipped")]
        started = [t for t, c in tasks.items() if t.startswith(f"P{n}-") and c[3] != "todo"]
        if prev_open and started:
            problems.append(f"phase gate: {', '.join(started)} started but phase {n-1} still has {', '.join(prev_open)} not done")

    # docs/PHASES.md: ID | Title | Owner | … ; docs/PROGRESS.md: ID | Phase | Title | Owner | Status | …
    for name, width, cols in (("docs/PHASES.md", 5, {"title": 1, "owner": 2}),
                              ("docs/PROGRESS.md", 9, {"phase": 1, "title": 2, "owner": 3, "status": 4})):
        f = root / name
        if not f.is_file():
            problems.append(f"missing file: {name}")
            continue
        rows = read_tasks(table_rows(f.read_text(encoding="utf-8")), name, width, problems)
        for tid, cells in rows.items():
            n = TASK_ID.match(tid).group(1)
            if tid not in tasks:
                problems.append(f"{name}: {tid} is not in docs/phases/phase-{n}.md")
                continue
            want = {"phase": n, "title": tasks[tid][1], "owner": tasks[tid][2], "status": tasks[tid][3]}
            for field, col in cols.items():
                if cells[col] != want[field]:
                    problems.append(f"{name}: {tid} {field} is '{cells[col]}' but docs/phases/phase-{n}.md says '{want[field]}'")
        for tid in sorted(tasks.keys() - rows.keys()):
            problems.append(f"{name}: {tid} is missing (it is in docs/phases/phase-{TASK_ID.match(tid).group(1)}.md)")

    f = root / "docs/PHASES.md"
    if f.is_file():
        blocks = re.split(r"^(?=## )", f.read_text(encoding="utf-8"), flags=re.M)
        for n, subs in phase_subs.items():
            block = next((b for b in blocks if re.match(rf"## Phase {n}\b", b)), "")
            m = re.search(r"^Sub-phases:([^\n]*)", block, re.M)
            listed = re.findall(r"(\d+\.\d+) ", m.group(1)) if m else []
            if listed != subs:
                problems.append(f"docs/PHASES.md: Phase {n} sub-phases {listed} but docs/phases/phase-{n}.md has {subs}")
    return problems


def self_test():
    def expect(cond, msg):
        if not cond:
            sys.exit(f"self-test FAILED: {msg}")

    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        (root / "docs/phases").mkdir(parents=True)
        body = "\n".join(SECTIONS)
        plan, prog = "", ""
        for n in PHASES:
            (root / f"logs/phase-{n}").mkdir(parents=True)
            (root / f"logs/phase-{n}/README.md").write_text("x")
            status, done_on = ("done", "2026-12-07") if n == 0 else ("todo", "—")
            (root / f"docs/phases/phase-{n}.md").write_text(
                f"{body}\n| {n}.1 | Step | P{n}-T01 | ok |\n| P{n}-T01 | Task {n} | pm | {status} | {done_on} |")
            plan += f"## Phase {n} — x\nSub-phases: {n}.1 Step\n| P{n}-T01 | Task {n} | pm | S | — |\n"
            prog += f"| P{n}-T01 | {n} | Task {n} | pm | {status} | — | — | x | |\n"
        (root / "logs/phase-0/2026-12-07-session.md").write_text("x")
        (root / "docs/PHASES.md").write_text(plan)
        (root / "docs/PROGRESS.md").write_text(prog)
        expect(check(root) == [], f"clean tree gave {check(root)}")

        # A task the owner skipped does not block the next phase.
        (root / "docs/phases/phase-0.md").write_text(
            f"{body}\n| 0.1 | Step | P0-T01 | ok |\n| P0-T01 | Task 0 | pm | skipped | — |")
        (root / "docs/phases/phase-1.md").write_text(
            f"{body}\n| 1.1 | Step | P1-T01 | ok |\n| P1-T01 | Task 1 | pm | doing | — |")
        (root / "logs/phase-1/2026-12-08-session.md").write_text("x")
        (root / "docs/PROGRESS.md").write_text(prog.replace("| pm | done |", "| pm | skipped |", 1)
                                               .replace("| P1-T01 | 1 | Task 1 | pm | todo", "| P1-T01 | 1 | Task 1 | pm | doing"))
        expect(check(root) == [], f"skipped task blocked the gate: {check(root)}")
        (root / "logs/phase-1/2026-12-08-session.md").unlink()

        # Break things, one fault each.
        (root / "docs/PROGRESS.md").write_text(
            prog.replace("| P0-T01 | 0 | Task 0 | pm | done", "| P0-T01 | 0 | Task 0 | qa | finished")
                .replace("| P2-T01 | 2 | Task 2 | pm | todo | — | — | x | |\n", "")
            + "| P1-T05 | 1 | x | pm | todo | — | — | x | |\n| P3-T01 | 3 | Task 3 | pm | todo | — | — | x | |\n")
        (root / "docs/PHASES.md").write_text(plan.replace("Task 4", "Task four"))
        (root / "docs/phases/phase-3.md").write_text("## Goal\n| P3-T01 | Task 3 | pm | todo | — |")
        (root / "logs/phase-5/README.md").unlink()
        (root / "logs/phase-6/README.md").unlink()
        (root / "logs/phase-6").rmdir()
        (root / "docs/phases/phase-1.md").write_text(
            body + "\n| 2.1 | x | P1-T09 | ok |\n| P1-T01 | Task 1 | pm | doing | — |\n| P1-T02 | x | pm | todo | — |"
            "\n| 1.2 | y | P1-T01, P1-T01 | ok |")
        (root / "docs/phases/phase-0.md").write_text(
            f"{body}\n| 0.1 | Step | P0-T01, P0-T02 | ok |\n| P0-T01 | Task 0 | pm | done | — |\n| P0-T02 | x | pm | finished | — |")
        (root / "docs/phases/phase-7.md").write_text(body)
        p = "\n".join(check(root))
        for bad in ("PROGRESS.md: P0-T01 status is 'finished'", "PROGRESS.md: P0-T01 owner is 'qa'",
                    "PROGRESS.md: P1-T05 is not in", "PROGRESS.md: P2-T01 is missing", "PROGRESS.md: P3-T01 is listed twice",
                    "PHASES.md: P4-T01 title is 'Task four'", "PHASES.md: P0-T02 is missing",
                    "P0-T02 status 'finished' is not one of", "P0-T01 is done but 'Done on' is '—'",
                    "phase gate: P1-T01 started but phase 0 still has P0-T02",
                    "logs/phase-1: phase has started", "logs/phase-5 is empty", "missing folder: logs/phase-6",
                    "phase-3.md: missing section '## Log'", "phase-7.md: no tasks",
                    "sub-phase 2.1 belongs to another phase", "lists P1-T09", "P1-T01 is in sub-phases 1.2 and 1.2",
                    "P1-T02 is in no sub-phase", "Phase 1 sub-phases ['1.1'] but"):
            expect(bad in p, f"did not report '{bad}'. Got:\n{p}")
    print("self-test OK")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
        sys.exit(0)
    root = pathlib.Path(__file__).resolve().parent.parent
    problems = check(root)
    for p in problems:
        print("PROBLEM:", p)
    print(f"{len(problems)} problem(s)." if problems else "OK: phase files, PHASES.md, PROGRESS.md and log folders match.")
    sys.exit(1 if problems else 0)

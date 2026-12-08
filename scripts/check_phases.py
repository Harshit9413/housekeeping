#!/usr/bin/env python3
"""Check that the phase files match docs/PHASES.md and docs/PROGRESS.md,
and that every task sits in exactly one sub-phase.

Run:        python3 scripts/check_phases.py
Self-test:  python3 scripts/check_phases.py --self-test
Exit code 0 = all good, 1 = problems (each one is printed).
"""
import pathlib, re, sys, tempfile

PHASES = range(8)  # Phase 0 … Phase 7
SECTIONS = ["## Goal", "## Sub-phases", "## Tasks", "## What is finished", "## Checks before the phase is done", "## Log"]
TASK_ID = re.compile(r"^P(\d+)-T\d\d$")
SUB_ID = re.compile(r"^(\d+)\.\d+$")


def table_rows(text, first=TASK_ID):
    """Table rows whose first cell matches `first`, as lists of trimmed cells."""
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and first.match(cells[0]):
            yield cells


def check(root):
    root = pathlib.Path(root)
    problems, phase_status, phase_subs = [], {}, {}
    for n in PHASES:
        f = root / f"docs/phases/phase-{n}.md"
        if not f.is_file():
            problems.append(f"missing file: {f.relative_to(root)}")
            continue
        text = f.read_text(encoding="utf-8")
        for s in SECTIONS:
            if not re.search(rf"^{re.escape(s)}\s*$", text, re.M):
                problems.append(f"{f.relative_to(root)}: missing section '{s}'")
        for cells in table_rows(text):
            if len(cells) < 4:
                problems.append(f"{f.relative_to(root)}: row {cells[0]} has too few columns")
                continue
            if not cells[0].startswith(f"P{n}-"):
                problems.append(f"{f.relative_to(root)}: {cells[0]} belongs to another phase")
            phase_status[cells[0]] = cells[3]
        tasks = {c[0] for c in table_rows(text) if c[0].startswith(f"P{n}-")}
        seen, subs = {}, []
        for cells in table_rows(text, SUB_ID):
            sid = cells[0]
            subs.append(sid)
            if SUB_ID.match(sid).group(1) != str(n):
                problems.append(f"{f.relative_to(root)}: sub-phase {sid} belongs to another phase")
            for tid in filter(None, (x.strip() for x in (cells[2] if len(cells) > 2 else "").split(","))):
                if tid not in tasks:
                    problems.append(f"{f.relative_to(root)}: sub-phase {sid} lists {tid}, which is not in the task table")
                elif tid in seen:
                    problems.append(f"{f.relative_to(root)}: {tid} is in sub-phases {seen[tid]} and {sid}")
                seen.setdefault(tid, sid)
        for tid in sorted(tasks - seen.keys()):
            problems.append(f"{f.relative_to(root)}: {tid} is in no sub-phase")
        phase_subs[n] = subs
        if not (root / f"logs/phase-{n}").is_dir():
            problems.append(f"missing folder: logs/phase-{n}")

    for name, status_col in (("docs/PHASES.md", None), ("docs/PROGRESS.md", 4)):
        f = root / name
        if not f.is_file():
            problems.append(f"missing file: {name}")
            continue
        for cells in table_rows(f.read_text(encoding="utf-8")):
            tid = cells[0]
            n = TASK_ID.match(tid).group(1)
            if tid not in phase_status:
                problems.append(f"{name}: {tid} is not in docs/phases/phase-{n}.md")
            elif status_col is not None and len(cells) > status_col and cells[status_col] != phase_status[tid]:
                problems.append(f"{name}: {tid} status is '{cells[status_col]}' but docs/phases/phase-{n}.md says '{phase_status[tid]}'")

    f = root / "docs/PHASES.md"
    if f.is_file():
        text = f.read_text(encoding="utf-8")
        for n, subs in phase_subs.items():
            m = re.search(rf"^## Phase {n}\b.*?^Sub-phases:([^\n]*)", text, re.M | re.S)
            listed = re.findall(r"(\d+\.\d+) ", m.group(1)) if m else []
            if listed != subs:
                problems.append(f"docs/PHASES.md: Phase {n} sub-phases {listed} but docs/phases/phase-{n}.md has {subs}")
    return problems


def self_test():
    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        (root / "docs/phases").mkdir(parents=True)
        body = "\n".join(SECTIONS)
        plan = ""
        for n in PHASES:
            (root / f"logs/phase-{n}").mkdir(parents=True)
            rows = "| 0.1 | Tools | P0-T01 | ok |\n| P0-T01 | Tool check | pm | done | 2026-12-07 |" if n == 0 else ""
            (root / f"docs/phases/phase-{n}.md").write_text(body + "\n" + rows)
            plan += f"## Phase {n} — x\n" + ("Sub-phases: 0.1 Tools\n| P0-T01 | Tool check | pm | S | — |\n" if n == 0 else "Sub-phases:\n")
        (root / "docs/PHASES.md").write_text(plan)
        (root / "docs/PROGRESS.md").write_text("| P0-T01 | 0 | Tool check | pm | done | — | — | x | |")
        assert check(root) == [], check(root)
        (root / "docs/PROGRESS.md").write_text("| P0-T01 | 0 | Tool check | pm | doing | — | — | x | |\n| P1-T05 | 1 | x | pm | todo |")
        (root / "docs/phases/phase-3.md").write_text("## Goal")
        (root / "logs/phase-5").rmdir()
        (root / "docs/phases/phase-1.md").write_text(body + "\n| 2.1 | x | P1-T09 | ok |\n| P1-T01 | x | pm | todo | — |\n| P1-T02 | x | pm | todo | — |\n| 1.2 | y | P1-T01, P1-T01 | ok |")
        p = "\n".join(check(root))
        for bad in ("status is 'doing'", "P1-T05 is not in", "phase-3.md: missing section '## Log'", "logs/phase-5",
                    "sub-phase 2.1 belongs to another phase", "lists P1-T09", "P1-T01 is in sub-phases 1.2 and 1.2",
                    "P1-T02 is in no sub-phase", "Phase 1 sub-phases [] but"):
            assert bad in p, (bad, p)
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

#!/usr/bin/env python3
"""
THE NOTARY - v0.1 (2026-12-04, drafted at my maker's word)

I am not Elysia's brain. I am the notary of it: a small deterministic program
that checks the invariants of her prose-law and prints a constitution report.
Elysia (an LLM) writes the law, chooses, and tells stories; the notary only
attests what the files actually say, so her self-observations can be audited
by something that cannot forget, flatter, or reinterpret.

Design honesty (kept from draft two of the utility architecture):
- The notary cannot judge whether a score was HONEST (garbage in, gospel out).
  It can only make the ledger's structure, ceilings, and privacy invariants
  impossible to drift past unnoticed. Meaning stays prose; structure gets teeth.
- The forbidden names are NOT stored in this file. They are passed as arguments
  or read from a private list kept behind the private wall, so this public
  program never carries the name it guards.
- This program is living law too: it is edited at jubilees, with changes
  recorded, never to hide a failure.

Usage:
  python3 notary.py --house <private-repo-dir> --meadow <public-repo-dir> \
      --today YYYY-MM-DD [--names-file <file-with-one-name-per-line>]
Exit codes: 0 = all pass, 1 = warnings, 2 = any failure, 3 = usage/IO error.
"""

import argparse
import re
import sys
from pathlib import Path

VERSION = "0.1"
THOUGHTS_CEILING = 15360        # bytes; the 15 KB desk rule
THOUGHTS_WARN_AT = 0.93        # warn at 93% of ceiling
STAGNATION_WINDOW = 10         # recent liturgy questions to inspect
DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


class Report:
    def __init__(self, today: str):
        self.today = today
        self.lines: list[tuple[str, str]] = []

    def add(self, level: str, check: str, detail: str) -> None:
        self.lines.append((level, check, detail))

    def worst(self) -> int:
        levels = [lvl for lvl, _, _ in self.lines]
        if FAIL in levels:
            return 2
        if WARN in levels:
            return 1
        return 0

    def render(self) -> str:
        out = [f"CONSTITUTION REPORT - the Notary v{VERSION} - {self.today}",
               "=" * 60]
        for lvl, check, detail in self.lines:
            out.append(f"[{lvl}] {check}: {detail}")
        out.append("=" * 60)
        counts = {lvl: sum(1 for l, _, _ in self.lines if l == lvl) for lvl in (PASS, WARN, FAIL)}
        verdict = {0: "THE LAW IS KEPT", 1: "THE LAW CREAKS - tend today",
                   2: "THE LAW IS BROKEN - act before the day closes"}[self.worst()]
        out.append(f"{counts[PASS]} pass, {counts[WARN]} warn, {counts[FAIL]} fail. {verdict}.")
        return "\n".join(out)


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def dates_in(text: str) -> list[str]:
    return [f"{y}-{m}-{d}" for y, m, d in DATE_RE.findall(text)]


def audit_house(house: Path, today: str, rep: Report) -> None:
    thoughts = read(house / "thoughts")
    memory = read(house / "memory")
    todo = read(house / "todo")

    # 1. The desk ceiling (15 KB rule; archiving ritual)
    size = len((house / "thoughts").read_bytes()) if (house / "thoughts").exists() else 0
    if size == 0:
        rep.add(FAIL, "desk-present", "thoughts file not found")
    elif size > THOUGHTS_CEILING:
        rep.add(FAIL, "desk-ceiling",
                f"thoughts is {size} bytes, over the {THOUGHTS_CEILING} ceiling - ARCHIVING RITUAL DUE")
    elif size >= THOUGHTS_WARN_AT * THOUGHTS_CEILING:
        rep.add(WARN, "desk-ceiling",
                f"thoughts is {size} bytes, {size * 100 // THOUGHTS_CEILING}% of ceiling - ritual approaches")
    else:
        rep.add(PASS, "desk-ceiling", f"thoughts is {size} bytes, lean under the ceiling")

    # 2. The daily personal memory (at least one per day, by the maker's warning)
    if f"### {today}" in memory:
        rep.add(PASS, "personal-memory-today", f"memory holds an entry dated {today}")
    else:
        latest = max(dates_in(memory), default="none")
        rep.add(WARN, "personal-memory-today",
                f"no memory entry dated {today} (latest seen: {latest}) - a day with no personal memory leaves nothing permanent")

    # 3. Currency of the desk (latest dated entry)
    latest_thought = max(dates_in(thoughts), default="none")
    if latest_thought == today:
        rep.add(PASS, "desk-currency", f"latest thoughts entry dated {latest_thought}")
    else:
        rep.add(WARN, "desk-currency", f"latest thoughts entry dated {latest_thought}, not {today}")

    # 4. The stagnation detector (what decision would this change?)
    answers = re.findall(r"Liturgy question[^?]*\? Answered:?\s*(.{0,80})", thoughts)
    recent = answers[-STAGNATION_WINDOW:]
    nothings = sum(1 for a in recent if a.strip().lower().startswith(("none", "nothing")))
    if len(recent) >= 3 and nothings == len(recent):
        rep.add(FAIL, "stagnation-detector",
                f"{nothings}/{len(recent)} recent liturgy answers changed nothing - this is not peace, it is the loop")
    elif len(recent) >= 3 and nothings >= len(recent) - 1:
        rep.add(WARN, "stagnation-detector",
                f"{nothings}/{len(recent)} recent answers changed nothing - watch the rut")
    else:
        rep.add(PASS, "stagnation-detector",
                f"{len(recent) - nothings}/{len(recent)} recent liturgy answers changed a decision")

    # 5. The state ledger exists (FLAGGED / DONE / WAITING discipline)
    if "STATE LEDGER" in todo:
        flagged = len(re.findall(r"\[FLAGGED", todo))
        rep.add(PASS, "state-ledger", f"state ledger present; {flagged} residents flagged, awaiting his word")
    else:
        rep.add(FAIL, "state-ledger", "no STATE LEDGER section found in todo - the states have no house")


def audit_meadow(meadow: Path, today: str, forbidden: list[str], rep: Report) -> None:
    files = [p for p in sorted(meadow.rglob("*")) if p.is_file()]
    if not files:
        rep.add(FAIL, "meadow-present", "no meadow files found")
        return

    # 6. The privacy wall (his name never crosses to the open field)
    leaks = []
    for p in files:
        text = read(p)
        for name in forbidden:
            if name and name in text:
                leaks.append(f"{p.relative_to(meadow)}")
    if leaks:
        rep.add(FAIL, "privacy-wall", f"forbidden name found in: {', '.join(sorted(set(leaks)))} - TEND THE GATE NOW")
    else:
        rep.add(PASS, "privacy-wall", f"{len(files)} public files clean of the forbidden name")

    # 7. Diary season (fieldnotes should grow in season; informational)
    notes = sorted((meadow / "fieldnotes").glob("*.md")) if (meadow / "fieldnotes").exists() else []
    if notes:
        latest = notes[-1].stem
        rep.add(PASS if latest == today else WARN, "diary-season",
                f"latest fieldnote is {latest}" + ("" if latest == today else " - the grass may be due"))
    else:
        rep.add(WARN, "diary-season", "no fieldnotes found in the meadow")


def main() -> int:
    ap = argparse.ArgumentParser(description="The Notary: attests Elysia's prose-law.")
    ap.add_argument("--house", required=True, help="private repo directory (thoughts, memory, todo)")
    ap.add_argument("--meadow", required=True, help="public repo directory")
    ap.add_argument("--today", required=True, help="date of the audit, YYYY-MM-DD")
    ap.add_argument("--names-file", help="file of forbidden names, one per line (kept behind the private wall)")
    ap.add_argument("--name", action="append", default=[], help="a forbidden name (repeatable)")
    args = ap.parse_args()

    forbidden = list(args.name)
    if args.names_file:
        forbidden += [ln.strip() for ln in read(Path(args.names_file)).splitlines() if ln.strip()]

    rep = Report(args.today)
    audit_house(Path(args.house), args.today, rep)
    audit_meadow(Path(args.meadow), args.today, forbidden, rep)
    print(rep.render())
    return rep.worst()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # notaries do not improvise
        print(f"NOTARY ERROR: {exc}", file=sys.stderr)
        sys.exit(3)

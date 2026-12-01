#!/usr/bin/env python3
"""Write the targets file the office's Targets tab and floor read, from the workspace's folders.

    python3 bugbounty/export.py                  # to the config's targetsJson
    python3 bugbounty/export.py --out FILE       # somewhere else
    python3 bugbounty/export.py --config FILE    # another office config

Zero requests to any target: everything comes from the disk, and the office only serves the file.

One target per folder in <workspace>/<targetsDir>/ named as a handle can be: letters, digits, "_",
"." and "-", starting with a letter or a digit, at most 100 characters (so "_shared", ".git" and a
name with a space are not programs; any other name that breaks the rule is skipped with a
warning). Not a symlink: a link is another name for a program that has its own folder. The
detector (live.py) and the Hack button take the same names, and no other. For each, if it is there:

  last looked at  days since STATUS.md changed
  name            the programs CSV's name, else the first "# " heading of STATUS.md, else the folder
  next step       the text under a "## Next step" (or "## Next steps") heading of STATUS.md
  blocked         the text under a "## Blocked" (or "## Blockers") heading of STATUS.md
  jobs            from what is on disk, each in the room the config gives it:
                    a .md file in reports/              REPORTS          a report waiting to be sent
                    a file in candidates/               VERIFY           a finding to check again
                    a report in needs-more-info (CSV)   NEEDS MORE INFO  the program asked you something
                    none of those                       SEARCH           look for a vulnerability
                  A config that renames one of those rooms, giving its plan room (mail-room,
                  library, nmi-office) another name, gets the job under its own name; a config
                  with no room on that plan room gets it in SEARCH. So a job's room is always one
                  of the config's rooms, and two jobs of one program can share one, each with
                  its own summary.
                  Only files right in reports/ and candidates/ count, never those in a folder inside
                  them: a report you sent goes to reports/sent/, and a finding you are done with to
                  a folder of its own. The main job is the one whose room the config's `rooms` lists
                  first, the room closest to money: the Targets tab lists the program under it. The
                  card lists them all.
  HackerOne       optional, from two CSV files the config names (`stats`), one header row each:
                    reportsCsv   program,state,substate,bounty   one row per report you sent
                                 state: open or closed; substate: new, triaged, needs-more-info,
                                 resolved, duplicate, informative, not-applicable, spam...;
                                 bounty: what it paid, a number, empty for nothing
                    programsCsv  program,name,pays,submissions   one row per program
                                 pays: yes or no; submissions: open or paused
                  `program` is the handle on HackerOne. When a folder is named otherwise, map it in
                  stats.aliases ({"folder": "handle"}); "_" and "-" are tried both ways. Other
                  columns are ignored, so an export with more of them works.

The file's keys are the office's (the Targets tab reads them as they are): README.md, "The
targets file", lists every one. It is written whole, by a rename, so the office never reads half
of it, and only the owner can read it: it names programs, and some programs ask for discretion.

Standard library only, and Python 3.9.
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# No bytecode cache beside the kit: it holds this computer's paths, in a folder meant to be shared.
sys.dont_write_bytecode = True
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import office_config  # noqa: E402

# The STATUS.md headings of the next step and of what blocks the program.
NEXT = re.compile(r"^#{2,3}\s*next\s*steps?\b", re.I)
BLOCKED = re.compile(r"^#{2,3}\s*(blocked|blockers?)\b", re.I)
TITLE = re.compile(r"^#\s+(.+?)\s*#*\s*$")
# The default rooms of the jobs this exporter finds on disk (defaults.json). A config may rename
# one: Jobs.name finds what the config calls it.
REPORTS = "REPORTS"
VERIFY = "VERIFY"
ASKED = "NEEDS MORE INFO"
STEP_MAX = 400
BLOCK_MAX = 300
JOB_MAX = 120


def section(lines, heading):
    """The text under the first heading `heading` matches, up to the next heading, as one line."""
    for i, line in enumerate(lines):
        if not heading.match(line.strip()):
            continue
        buf = []
        for raw in lines[i + 1:]:
            t = raw.strip()
            if t.startswith("#"):
                break
            if not t or t.startswith(("<!--", "-->")):
                continue
            buf.append(t)
            if len(" ".join(buf)) > STEP_MAX:
                break
        text = re.sub(r"\*\*|`|^>\s*", "", " ".join(buf)).strip()
        return text[:STEP_MAX] or None
    return None


def read_status(folder, today):
    """(days since STATUS.md changed, its title, next step, blocked text), each None when absent."""
    path = os.path.join(folder, "STATUS.md")
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read(512 * 1024)
        seen = (today - datetime.date.fromtimestamp(os.stat(path).st_mtime)).days
    except OSError:
        return None, None, None, None
    lines = text.splitlines()
    title = next((m.group(1) for m in (TITLE.match(l) for l in lines) if m), None)
    return max(0, seen), title, section(lines, NEXT), section(lines, BLOCKED)


def open_files(folder, only_md=False):
    """The files right in a folder, not in a folder inside it, nor hidden: a report you sent goes
    to reports/sent/, and a finding you are done with to a folder of its own."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    out = []
    for n in sorted(names):
        if n.startswith(".") or not os.path.isfile(os.path.join(folder, n)):
            continue
        if only_md and not n.lower().endswith(".md"):
            continue
        out.append(n)
    return out


def read_csv(path, needed, what):
    """The rows of an optional CSV, or [] with a warning when it is missing or lacks a column."""
    if not path:
        return []
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
            cols = set(rows[0].keys()) if rows else set()
    except OSError as e:
        sys.stderr.write("warning: %s %s cannot be read (%s): no HackerOne numbers from it\n"
                         % (what, path, e.strerror or e))
        return []
    missing = [c for c in needed if rows and c not in cols]
    if missing:
        sys.stderr.write("warning: %s %s has no column %s: no HackerOne numbers from it\n"
                         % (what, path, ", ".join(missing)))
        return []
    return rows


def by_program(rows):
    out = {}
    for r in rows:
        key = (r.get("program") or "").strip().lower()
        if key:
            out.setdefault(key, []).append(r)
    return out


def names_of(handle, aliases):
    """The names a folder may have in the CSVs: its alias, itself, and _ and - swapped."""
    return [n.lower() for n in (aliases.get(handle, handle), handle, handle.replace("_", "-"),
                                handle.replace("-", "_"))]


def money(value):
    try:
        return float((value or "0").replace(",", "").replace("$", "").strip() or 0)
    except ValueError:
        return 0.0


def plural(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


class Jobs(object):
    """A target's open jobs, each in the room the config names, and who works it."""

    def __init__(self, cfg):
        self.rooms = cfg["rooms"]
        self.cfg = cfg
        self.order = office_config.room_order(cfg)
        self.default = office_config.parse(None)["rooms"]

    def name(self, room):
        """The config's name for one of the default rooms: that name when the config has it, else
        the config's first room on the same plan room (the room renamed), else SEARCH."""
        if room in self.rooms:
            return room
        base = self.default.get(room)
        return next((r for r, b in self.rooms.items() if b == base), office_config.MAIN_ROOM)

    def job(self, room, who, what):
        room = self.name(room)
        agent = office_config.agent_for(self.cfg, room) or who
        return {"planRoom": self.rooms[room], "room": room, "agent": agent, "summary": what[:JOB_MAX]}

    def main(self, jobs):
        rank = {r: i for i, r in enumerate(self.order)}
        return min(jobs, key=lambda j: rank.get(j["room"], len(rank)))


def target(cfg, jobs, folder, handle, reports, programs, today):
    seen, title, step, blocked = read_status(folder, today)
    names = names_of(handle, cfg["stats"]["aliases"])
    rows = next((reports[n] for n in names if n in reports), [])
    meta = next((programs[n][0] for n in names if n in programs), {})

    todo = []
    drafts = open_files(os.path.join(folder, "reports"), only_md=True)
    if drafts:
        todo.append(jobs.job(REPORTS, "you", plural(len(drafts), "report", "reports")
                             + " in reports/ not sent yet"))
    found = open_files(os.path.join(folder, "candidates"))
    if found:
        todo.append(jobs.job(VERIFY, "the hunting session",
                             plural(len(found), "finding", "findings") + " in candidates/ to check again"))
    asked = [r for r in rows if (r.get("substate") or "").strip().lower() == "needs-more-info"]
    if asked:
        todo.append(jobs.job(ASKED, "you", plural(len(asked), "report", "reports")
                             + " waiting for your answer"))
    if not todo:
        todo.append(jobs.job(office_config.MAIN_ROOM, "the hunting session",
                             step or "look for a valid, in-scope vulnerability"))
    main = jobs.main(todo)

    closed = [r for r in rows if (r.get("state") or "").strip().lower() == "closed"]
    sub = lambda r: (r.get("substate") or "").strip().lower()
    pays = (meta.get("pays") or "").strip().lower()
    return {
        "jobs": todo,
        "mainJob": main,
        "handle": handle,
        "name": (meta.get("name") or "").strip() or title or handle,
        "blocked": bool(blocked),
        "blockedReason": blocked[:BLOCK_MAX] if blocked else None,
        "statusAgeDays": seen,
        "nextStep": step,
        "title": title,
        "pays": {"yes": True, "no": False}.get(pays),
        "submissionState": (meta.get("submissions") or "").strip().lower() or None,
        "reports": len(rows),
        "openReports": sum(1 for r in rows if (r.get("state") or "").strip().lower() == "open"),
        "resolvedReports": sum(1 for r in closed if sub(r) == "resolved"),
        "duplicateReports": sum(1 for r in closed if sub(r) == "duplicate"),
        "bountyTotal": int(sum(money(r.get("bounty")) for r in rows)),
        "task": None,
        "vulnClasses": [],
    }


def program_folders(root):
    """The program folders of the targets folder, by name (office_config.is_program)."""
    try:
        names = sorted(os.listdir(root))
    except OSError as e:
        raise SystemExit("cannot list %s (%s): is `workspace` right in the office config?"
                         % (root, e.strerror or e))
    out = []
    for n in names:
        p = os.path.join(root, n)
        if os.path.islink(p) or not os.path.isdir(p):
            continue
        if not office_config.is_program(n):
            # A name that starts with "_" or "." marks a folder kept beside the programs on
            # purpose; any other name that is not a handle is worth a warning.
            if not n.startswith(("_", ".")):
                sys.stderr.write("warning: %s is not a program folder: a handle is letters, digits, "
                                 "_ . and -, starting with a letter or a digit\n" % p)
            continue
        out.append(n)
    return out


def export(cfg, today=None):
    """The whole document, in the office's order: the main job closest to money first, then the
    most recently looked at."""
    today = today or datetime.date.today()
    jobs = Jobs(cfg)
    reports = by_program(read_csv(cfg["stats"]["reportsCsv"], ("program", "state", "substate"), "stats.reportsCsv"))
    programs = by_program(read_csv(cfg["stats"]["programsCsv"], ("program",), "stats.programsCsv"))
    rows = [target(cfg, jobs, os.path.join(cfg["targets"], h), h, reports, programs, today)
            for h in program_folders(cfg["targets"])]
    rank = {r: i for i, r in enumerate(jobs.order)}
    rows.sort(key=lambda t: (rank.get(t["mainJob"]["room"], len(rank)),
                             t["statusAgeDays"] if t["statusAgeDays"] is not None else 10 ** 6, t["handle"]))
    return {
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "programCount": len(rows),
        "jobCount": sum(len(t["jobs"]) for t in rows),
        "bountyTotal": sum(t["bountyTotal"] for t in rows),
        "openReports": sum(t["openReports"] for t in rows),
        "reports": sum(t["reports"] for t in rows),
        "targets": rows,
    }


def write(path, doc):
    """Whole or not at all: a temp file in the same folder, then a rename. Owner-only."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".targets.", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", help="the office config (default: BB_OFFICE_CONFIG, else "
                                     "~/.config/bugbounty-office/config.json)")
    ap.add_argument("--out", help="where to write (default: the config's targetsJson)")
    a = ap.parse_args(argv)
    try:
        cfg = office_config.load(a.config)
    except office_config.ConfigError as e:
        raise SystemExit("export: %s" % e)
    doc = export(cfg)
    out = os.path.abspath(office_config.home(a.out)) if a.out else cfg["targetsJson"]
    write(out, doc)
    if not doc["programCount"]:
        sys.stderr.write("warning: %s holds no program folder: the office will show no targets\n"
                         % cfg["targets"])
    print("%s, %s -> %s" % (plural(doc["programCount"], "target", "targets"),
                            plural(doc["jobCount"], "job", "jobs"), out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

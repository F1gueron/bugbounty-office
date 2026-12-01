#!/usr/bin/env python3
"""Selftest of export.py, on a copy of the example workspace: its file is what the Targets tab and
the floor show, so a job in the wrong room or a sent report counted again shows on every card.

    python3 bugbounty/export_selftest.py      -> 0 when every case passes, 1 on any failure

It checks: which folders are programs (handles only; `_x`, `.x`, a link and a plain file are not,
and any other name, one with a space too, is skipped with a warning); the jobs, each in the room the
config gives it (a .md file right in reports/: REPORTS, never one in reports/sent/ nor another
kind of file; a file right in candidates/: VERIFY, never one in a folder inside it; a
needs-more-info report in the CSV: NEEDS MORE INFO; none of them: SEARCH), the config's own name
for a room it renamed, and SEARCH for a room it left out (both jobs, each with its own summary,
when it leaves out the rooms of two), the agent the config maps to each room, and the main job,
the one closest to money; the order of the targets;
STATUS.md's title, next step and blocked text; the CSV numbers, aliases and the _/- swap, and a
missing CSV that only warns; and the written file: whole, readable by its owner only, in a folder
only its owner can enter.

Nothing real is read or written: the copy and the output live in a temp folder.
"""
import contextlib
import datetime
import importlib.util
import io
import json
import os
import shutil
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# No bytecode cache beside the kit: it holds this computer's paths, in a folder meant to be shared.
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("bb_export", os.path.join(HERE, "export.py"))
ex = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ex)
oc = ex.office_config

G, R, X = "\033[32m", "\033[31m", "\033[0m"
FAILS = []
TODAY = datetime.date(2026, 6, 15)
EXAMPLE = os.path.join(HERE, "example-workspace")


def check(name, ok, detail=""):
    print("  %s %s%s" % (G + "ok" + X if ok else R + "x " + X, name, "" if ok else "  <- " + str(detail)))
    if not ok:
        FAILS.append(name)


def touch(path, text="", days_ago=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    if days_ago is not None:
        t = datetime.datetime.combine(TODAY - datetime.timedelta(days=days_ago), datetime.time(12)).timestamp()
        os.utime(path, (t, t))


def workspace(root, name):
    """A copy of the example workspace, plus folders that are not programs: a `_`-prefixed one, a
    hidden one, one whose name holds a space, and a name a handle cannot have."""
    ws = os.path.join(root, name)
    shutil.copytree(EXAMPLE, ws)
    tg = os.path.join(ws, "targets")
    for d in ("_shared", ".hidden", "has space", "Bad+Name"):
        os.makedirs(os.path.join(tg, d))
    touch(os.path.join(tg, "loose-file.md"), "not a folder")
    os.symlink("example-alpha", os.path.join(tg, "alpha-link"))
    # Not a report: only .md files in reports/ count.
    touch(os.path.join(tg, "example-alpha", "reports", "screenshot-notes.txt"), "x")
    # STATUS.md ages, so `statusAgeDays` and the order are known.
    for h, days in (("example-alpha", 2), ("example-bravo", 0), ("example-charlie", 9)):
        p = os.path.join(tg, h, "STATUS.md")
        t = datetime.datetime.combine(TODAY - datetime.timedelta(days=days), datetime.time(12)).timestamp()
        os.utime(p, (t, t))
    return ws


def config(ws, **over):
    data = {"workspace": ws, "targetsJson": os.path.join(ws, "..", "out-" + os.path.basename(ws), "t.json"),
            "stats": {"reportsCsv": "stats/reports.csv", "programsCsv": "stats/programs.csv"}}
    data.update(over)
    return oc.parse(json.dumps(data), os.path.join(ws, "office.json"))


def run(cfg):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        doc = ex.export(cfg, today=TODAY)
    return doc, err.getvalue()


def documented(keys):
    """True when README.md's "The targets file" section names every key, each in backticks."""
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
        text = fh.read()
    start = text.find("## The targets file")
    end = text.find("\n## ", start + 1)
    section = text[start:end] if start >= 0 else ""
    missing = sorted(k for k in keys if "`%s`" % k not in section)
    if missing:
        print("    README.md does not name: %s" % ", ".join(missing))
    return bool(section) and not missing


def readme_example():
    """The program README.md shows as an example of the file, as JSON, or None when it is gone."""
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
        text = fh.read()
    start = text.find("`example-alpha`, with one report waiting to be sent")
    block = text.find("```json\n", start)
    end = text.find("\n```", block + 8)
    if start < 0 or block < 0 or end < 0:
        return None
    return json.loads(text[block + 8:end])


def by_handle(doc):
    return {t["handle"]: t for t in doc["targets"]}


def jobs(t):
    """A program's jobs by room, for a config with a room for each kind of job. Where two share a
    room, one would hide the other here: those checks read the list."""
    return {j["room"]: j for j in t["jobs"]}


def main():
    root = tempfile.mkdtemp(prefix="export-selftest.")
    try:
        print("programs")
        ws = workspace(root, "ws")
        cfg = config(ws)
        doc, err = run(cfg)
        ts = by_handle(doc)
        check("the three example programs, and nothing else", sorted(ts) == ["example-alpha", "example-bravo",
                                                                           "example-charlie"], sorted(ts))
        check("names a handle cannot have are skipped with a warning", "Bad+Name" in err and "has space" in err, err)
        check("`_shared` and `.hidden` are skipped without one", "_shared" not in err and ".hidden" not in err, err)

        print("jobs")
        a, b, c = ts["example-alpha"], ts["example-bravo"], ts["example-charlie"]
        ja, jb, jc = jobs(a), jobs(b), jobs(c)
        check("alpha: one REPORTS job, the report in reports/sent/ and the .txt left out",
              list(ja) == ["REPORTS"] and ja["REPORTS"]["summary"] == "1 report in reports/ not sent yet"
              and ja["REPORTS"]["planRoom"] == "mail-room", repr(a["jobs"]))
        check("bravo: VERIFY from candidates/ and NEEDS MORE INFO from the CSV, both on the card",
              set(jb) == {"VERIFY", "NEEDS MORE INFO"} and jb["VERIFY"]["planRoom"] == "library"
              and jb["NEEDS MORE INFO"]["planRoom"] == "nmi-office"
              and jb["VERIFY"]["summary"] == "1 finding in candidates/ to check again", repr(b["jobs"]))
        check("bravo's main job is the one closest to money: NEEDS MORE INFO",
              b["mainJob"]["room"] == "NEEDS MORE INFO", repr(b["mainJob"]))
        check("charlie: SEARCH, its job the STATUS.md next step",
              list(jc) == ["SEARCH"] and jc["SEARCH"]["planRoom"] == "workspace"
              and jc["SEARCH"]["summary"].startswith("List the pages of the site in scope"), repr(c["jobs"]))
        check("no agents in the config: each job says who works it",
              ja["REPORTS"]["agent"] == "you" and jb["VERIFY"]["agent"] == "the hunting session"
              and jb["NEEDS MORE INFO"]["agent"] == "you", repr([j["agent"] for j in a["jobs"] + b["jobs"]]))
        mapped, _ = run(config(ws, agents={"reviewer": "REPORTS"}))
        check("an agent the config maps to a room works that room's jobs",
              jobs(by_handle(mapped)["example-alpha"])["REPORTS"]["agent"] == "reviewer")
        touch(os.path.join(ws, "targets", "example-charlie", "candidates", "done", "old.md"), "done")
        check("charlie with only a finding moved out of candidates/ stays in SEARCH",
              list(jobs(by_handle(run(cfg)[0])["example-charlie"])) == ["SEARCH"])

        print("order")
        check("main job closest to money first: bravo (NEEDS MORE INFO), alpha (REPORTS), charlie (SEARCH)",
              [t["handle"] for t in doc["targets"]] == ["example-bravo", "example-alpha", "example-charlie"],
              [t["handle"] for t in doc["targets"]])
        search_first, _ = run(config(ws, rooms={"SEARCH": "workspace", "REPORTS": "mail-room",
                                                "VERIFY": "library", "NEEDS MORE INFO": "nmi-office"}))
        check("the config's room order decides: SEARCH first puts charlie first",
              search_first["targets"][0]["handle"] == "example-charlie",
              [t["handle"] for t in search_first["targets"]])

        print("renamed rooms")
        renamed, _ = run(config(ws, rooms={"NEEDS MORE INFO": "nmi-office", "MAIL": "mail-room",
                                           "VERIFY": "library", "SEARCH": "workspace"},
                                agents={"reviewer": "MAIL"}))
        rt = by_handle(renamed)
        check("a room renamed on its plan room keeps its jobs, under the config's name",
              rt["example-alpha"]["jobs"] == [{"planRoom": "mail-room", "room": "MAIL", "agent": "reviewer",
                                               "summary": "1 report in reports/ not sent yet"}]
              and rt["example-alpha"]["mainJob"]["room"] == "MAIL", repr(rt["example-alpha"]["jobs"]))
        check("and keeps its place in the order: bravo (NEEDS MORE INFO), alpha (MAIL), charlie (SEARCH)",
              [t["handle"] for t in renamed["targets"]] == ["example-bravo", "example-alpha", "example-charlie"],
              [t["handle"] for t in renamed["targets"]])
        no_mail, _ = run(config(ws, rooms={"NEEDS MORE INFO": "nmi-office", "VERIFY": "library",
                                           "SEARCH": "workspace"}))
        nm = by_handle(no_mail)["example-alpha"]
        check("a job whose plan room the config leaves out goes to SEARCH",
              [(j["room"], j["planRoom"], j["agent"]) for j in nm["jobs"]] == [("SEARCH", "workspace", "you")],
              repr(nm["jobs"]))
        bare, _ = run(config(ws, rooms={"SEARCH": "workspace", "RECON": "workspace-east"}))
        bj = by_handle(bare)["example-bravo"]
        check("no room on mail-room, library or nmi-office: bravo's two jobs both go to SEARCH, "
              "each with its own agent and summary",
              [(j["room"], j["planRoom"], j["agent"], j["summary"]) for j in bj["jobs"]]
              == [("SEARCH", "workspace", "the hunting session", "1 finding in candidates/ to check again"),
                  ("SEARCH", "workspace", "you", "1 report waiting for your answer")]
              and bj["mainJob"]["room"] == "SEARCH" and bare["jobCount"] == 4, repr(bj["jobs"]))
        cases = ((renamed, {"NEEDS MORE INFO", "MAIL", "VERIFY", "SEARCH"}),
                 (no_mail, {"NEEDS MORE INFO", "VERIFY", "SEARCH"}),
                 (bare, {"RECON", "SEARCH"}))
        check("every job's room is one of the config's rooms",
              all(j["room"] in names for out, names in cases
                  for t in out["targets"] for j in t["jobs"] + [t["mainJob"]]))

        print("STATUS.md")
        check("title, next step, days since it changed",
              a["title"] == "Example Alpha" and a["nextStep"].startswith("Read the draft in reports/")
              and (a["statusAgeDays"], b["statusAgeDays"], c["statusAgeDays"]) == (2, 0, 9),
              repr((a["title"], a["statusAgeDays"], b["statusAgeDays"])))
        check("blocked: charlie, with its reason; the others not",
              c["blocked"] is True and c["blockedReason"].startswith("The site in scope is down")
              and not a["blocked"] and a["blockedReason"] is None)

        print("CSV numbers")
        check("alpha: 2 reports, 1 resolved, 1 duplicate, 100 paid, pays, open",
              (a["reports"], a["openReports"], a["resolvedReports"], a["duplicateReports"], a["bountyTotal"],
               a["pays"], a["submissionState"]) == (2, 0, 1, 1, 100, True, "open")
              and a["name"] == "Example Alpha", repr(a))
        check("bravo: 1 open report, does not pay",
              (b["reports"], b["openReports"], b["pays"]) == (1, 1, False))
        check("charlie: no reports, does not pay, submissions paused",
              (c["reports"], c["pays"], c["submissionState"]) == (0, False, "paused"))
        check("`pays` is a boolean, never a word", all(isinstance(t["pays"], bool) for t in doc["targets"]))
        totals = ("programCount", "jobCount", "bountyTotal", "openReports", "reports")
        check("the file's totals", tuple(doc[k] for k in totals) == (3, 4, 100, 1, 3),
              repr({k: doc[k] for k in totals}))
        ws2 = workspace(root, "ws-alias")
        os.rename(os.path.join(ws2, "targets", "example-charlie"), os.path.join(ws2, "targets", "charlie-program"))
        os.rename(os.path.join(ws2, "targets", "example-bravo"), os.path.join(ws2, "targets", "example_bravo"))
        aliased, _ = run(config(ws2, stats={"reportsCsv": "stats/reports.csv", "programsCsv": "stats/programs.csv",
                                            "aliases": {"charlie-program": "example-charlie"}}))
        at = by_handle(aliased)
        check("stats.aliases maps a folder named otherwise to its CSV rows",
              at["charlie-program"]["submissionState"] == "paused" and at["charlie-program"]["name"] == "Example Charlie")
        check("_ and - are tried both ways", at["example_bravo"]["reports"] == 1 and at["example_bravo"]["pays"] is False)
        missing, err = run(config(ws, stats={"reportsCsv": "stats/nope.csv", "programsCsv": None}))
        check("a configured CSV that is missing only warns; the numbers are then empty",
              "stats/nope.csv" in err and "cannot be read" in err and missing["reports"] == 0
              and by_handle(missing)["example-alpha"]["pays"] is None, err)

        print("the file")
        out = os.path.join(root, "fresh", "office", "targets.json")
        cfg_path = os.path.join(root, "office.json")
        with open(cfg_path, "w") as fh:
            json.dump({"workspace": ws, "targetsJson": out,
                       "stats": {"reportsCsv": "stats/reports.csv", "programsCsv": "stats/programs.csv"}}, fh)
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(io.StringIO()):
            rc = ex.main(["--config", cfg_path])
        written = json.load(open(out))
        check("main() writes the config's targetsJson and says how many",
              rc == 0 and "3 targets, 4 jobs -> " + out in said.getvalue(), said.getvalue())
        check("only its owner can read it, in a folder only its owner can enter",
              stat.S_IMODE(os.stat(out).st_mode) == 0o600 and stat.S_IMODE(os.stat(os.path.dirname(out)).st_mode) == 0o700,
              oct(os.stat(out).st_mode))
        check("written whole: no temp file left", not [n for n in os.listdir(os.path.dirname(out)) if n.endswith(".tmp")])
        keys = {"generated", "programCount", "jobCount", "bountyTotal", "openReports", "reports", "targets"}
        per = {"jobs", "mainJob", "handle", "name", "blocked", "blockedReason", "statusAgeDays",
               "nextStep", "title", "pays", "submissionState", "reports", "openReports", "resolvedReports",
               "duplicateReports", "bountyTotal", "task", "vulnClasses"}
        job_keys = {"planRoom", "room", "agent", "summary"}
        check("the keys the Targets tab reads (README, The targets file)",
              set(written) == keys and all(set(t) == per for t in written["targets"])
              and all(set(j) == job_keys for t in written["targets"] for j in t["jobs"] + [t["mainJob"]]),
              repr(sorted(written)))
        check("the README documents every key the file holds", documented(keys | per | job_keys))
        check("the README's example program is what export.py writes for example-alpha",
              readme_example() == a, repr(readme_example()))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if FAILS:
        print("%sFAIL%s %d check(s): %s" % (R, X, len(FAILS), ", ".join(FAILS)))
        return 1
    print("%sOK%s every check passed" % (G, X))
    return 0


if __name__ == "__main__":
    sys.exit(main())

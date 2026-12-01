#!/usr/bin/env python3
"""Selftest of live.py: its "nobody is hunting" cannot be believed without this.

    python3 bugbounty/live_selftest.py        -> 0 when every case passes, 1 on any failure

An empty `live` is what the detector prints when nobody hunts AND when it is broken: a ps format
it no longer parses, a registry it misreads, a meta field that moved, a config it reads wrong.
So this builds a whole fake machine in a temp dir (a workspace with targets/, transcripts,
subagent metas, workflow journals, Claude Code's session registry, request logs, background-task
outputs) and answers ps and lsof from a fake process table. Every program is a fake name. One case
per rule of the detector's docstring:

   1. program from the prompt by the config's patterns: one found anywhere in a prompt
      (`[job:<p>]`, given in the config), `audit <p>\\n\\nthen ...` (another pattern the fixture
      config gives, anchored at the prompt's start, with ps's \\012 escapes, through a symlink
      alias), and the office's own default Hack prompt, whose pattern is always added
   2. program from the transcript: the dominant targets/<p> of the last hour wins and older tool
      uses do not count; a 50/50 split names nobody; and a found program stays (sticky) after its
      tool uses age out, which an empty state proves is the state's doing
   3. a revived subagent (finished, then written again) counts as running -> its room, and a
      finished one started later does not steal it
   4. a killed subagent (no `finished`, silent 40 min) is not running
   5. a workflow agent (never finished) counts by mtime and keeps its waiting parent awake;
      a workflow helper does not move the figure
   6. `--agent agent-d` puts the main thread in REPORTS
   7. two sessions on one program -> sessions 2
   8. a session OFFICE_LIVE_IGNORE names and a session working on the office are ignored
   9. traffic in the request log (the config's requestLog) with an unexplained process -> awake,
      source traffic; 30-min-old traffic not
  10. a dead process (registry entry without a ps row) and a live but stale one -> asleep, the
      stale one listed in `idle`
  and the traps: a reused pid does not inherit the registry's session, an exe path with spaces is
  still claude even when its first word exists as a stray file, a node dev server under
  /private/tmp/claude-<uid> is not, the Chrome bridge and a cwd outside the workspace are skipped,
  a git worktree of the workspace counts, activity from the program's request log and from a
  background task's output keeps a quiet session awake, a Hack-button launch wakes its figure
  before any transcript exists, and ps's padded day parses.

Then one case per trap found in review, each on its own fake machine (`review`): a prompt word
that looks like a flag, the registry fallback's argv0, variadic flags, `audit <p>` in prose, a
workflow journal's `result`, the request log credited to one process, sticky dropped only when the
session moved on (and kept while it is merely quiet, as the Hack guard needs), the office's
footprints and their share of the hour (a hunt that runs the kit's exporter now and then is still
a hunt; a session a fifth of whose hour is the office is not), reads that are not a hunt, a session
that moved to another program in its last minutes and one that hops between three, traffic from
explained or ignored sessions, a config with no request log, two launches a second apart, a
transcript with no SessionStart hook (paired by the registry, or by the window when the prompt came
in argv), a forgotten background task, a session that continued in a new transcript, a worktree of
another repository and a folder named like the workspace, a workspace kept inside the office's
checkout (still hunted) and a sibling folder that starts with the checkout's path, which folders
are programs, an empty targets folder, and main()'s failed run, failed write and broken config,
whose snapshot goes to its own liveJson or nowhere.
And the config: the same files the office refuses (apps/office/src/lib/server/bb-config.test.ts),
refused here with the same key and the same words.

What it does not cover: the real ps, lsof and Claude Code files of this computer (only their
formats, as fixtures), and export.py, which export_selftest.py checks.

Nothing real is read or written: no ps, no lsof, nothing under ~/.claude, no real config.
"""
import calendar
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# No bytecode cache beside the kit: it holds this computer's paths, in a folder meant to be shared.
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("live", os.path.join(HERE, "live.py"))
bl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bl)
oc = bl.office_config

G, R, X = "\033[32m", "\033[31m", "\033[0m"
DAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
NOW = float(int(time.time()))  # whole seconds, like ps
MIN = 60

PROGRAMS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet",
            "kilo", "lima", "mike", "november", "oscar", "papa", "quebec", "romeo", "sierra", "tango",
            "uniform", "victor", "whiskey", "xray", "yankee", "zulu"]
FAILS = []
# A session that works on the office itself, as OFFICE_LIVE_IGNORE would name it.
OFFICE_SID = "00000000-0000-4000-8000-0000000fffff"
# Fake flags of a runner that starts hunts with a prompt of its own, and a pattern that finds the
# program anywhere in such a prompt.
RUNNER_FLAGS = "--model some-model --effort high --permission-mode default"
JOB_RX = r"\[job:(?P<handle>[A-Za-z0-9_.-]+)\]"
# A second convention a config can give: `audit <p>` where a prompt starts (ps prints a newline as
# \012). Not a default: the fixtures' config names it.
AUDIT_RX = r"(?i)^(?:\\0\d\d|\s)*audit(?:\s|\\0\d\d)+(?P<handle>[A-Za-z0-9_.-]+)"
# The fixture config's rooms: the defaults, plus two more plan rooms a config can add.
ROOMS = {"NEEDS MORE INFO": "nmi-office", "REPORTS": "mail-room", "VERIFY": "library", "LOBBY": "lobby",
         "KITCHEN": "kitchen", "SEARCH": "workspace", "DORMITORY": "dormitory"}
# Claude Code agent types a workspace could define, and the rooms the fixture config maps them to.
# The defaults map none.
AGENTS = {"agent-a": "VERIFY", "agent-b": "KITCHEN", "agent-c": "LOBBY", "agent-d": "REPORTS"}
# Where the fixtures' setup logs a hunt's requests, inside each program folder (requestLog).
REQUEST_LOG = "logs/requests.jsonl"


def config(workspace, **over):
    """The office config the fixtures run under: the defaults, this workspace, the `audit <p>`
    pattern plus the `[job:<p>]` one, more rooms, their agents, a request log, and anything in
    `over`."""
    data = {"workspace": workspace, "targetsJson": os.path.join(workspace, ".office", "targets.json"),
            "liveJson": os.path.join(workspace, ".office", "live.json"), "requestLog": REQUEST_LOG,
            "programPatterns": [AUDIT_RX, JOB_RX], "rooms": ROOMS, "agents": AGENTS}
    data.update(over)
    return oc.parse(json.dumps(data), os.path.join(workspace, ".office", "config.json"))


CFG = config("/x/workspace")
PATTERNS = oc.program_patterns(CFG)


def check(name, ok, detail=""):
    print("  %s %s%s" % (G + "ok" + X if ok else R + "x " + X, name,
                          "" if ok else "  <- " + detail))
    if not ok:
        FAILS.append(name)


def sid(n):
    return "00000000-0000-4000-8000-%012d" % n


def lstart(t, utc=False):
    tm = time.gmtime(t) if utc else time.localtime(t)
    return "%s %s %2d %02d:%02d:%02d %d" % (DAYS[tm.tm_wday], MONTHS[tm.tm_mon - 1], tm.tm_mday,
                                            tm.tm_hour, tm.tm_min, tm.tm_sec, tm.tm_year)


def tiso(t):
    """Transcript timestamps carry milliseconds, like the real ones."""
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + ".%03dZ" % int(round((t % 1) * 1000))


def write_jsonl(path, records, mtime):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")
    os.utime(path, (mtime, mtime))


class Machine(object):
    """A fake Mac: a workspace with targets/ (a git checkout, .git a bare folder), ~/.claude, a temp
    root, and a process table."""

    def __init__(self, root, repo=None):
        self.root = root
        self.repo = repo
        self.bb = os.path.join(root, "workspace")
        self.cfg = config(self.bb)
        self.home = os.path.join(root, "home")
        self.projects = os.path.join(self.home, ".claude", "projects")
        self.registry = os.path.join(self.home, ".claude", "sessions")
        self.tmp_root = os.path.join(root, "tmp", "claude-501")
        self.state = os.path.join(self.home, "live-state.json")
        self.procs = []
        for d in (self.projects, self.registry, self.tmp_root, os.path.join(self.bb, ".git")):
            os.makedirs(d, exist_ok=True)
        tg = os.path.join(self.bb, "targets")
        # Folders that are not programs: a `_`-prefixed one, one whose name holds a space, and a
        # name a handle cannot have.
        for p in PROGRAMS + ["_shared", "has space", "Bad+Name"]:
            os.makedirs(os.path.join(tg, p, "notes"), exist_ok=True)
        os.symlink("bravo", os.path.join(tg, "bravo_alias"))

    def worktree(self, name, git_dir=None):
        """A linked git worktree outside the workspace, of the workspace's repository (or of the one
        whose .git is `git_dir`): its .git is a file naming its git folder, whose `commondir` names
        the shared one, as `git worktree add` leaves them."""
        git_dir = git_dir or os.path.join(self.bb, ".git")
        wt = os.path.join(self.root, "worktrees", name)
        meta = os.path.join(git_dir, "worktrees", name)
        os.makedirs(wt, exist_ok=True)
        os.makedirs(meta, exist_ok=True)
        with open(os.path.join(wt, ".git"), "w") as fh:
            fh.write("gitdir: %s\n" % meta)
        with open(os.path.join(meta, "commondir"), "w") as fh:
            fh.write("../..\n")
        with open(os.path.join(meta, "gitdir"), "w") as fh:
            fh.write(os.path.join(wt, ".git") + "\n")
        return wt

    def proc(self, pid, start, args, cwd):
        self.procs.append((pid, start, args, cwd))

    def run(self, argv):
        name = os.path.basename(argv[0])
        if name == "ps":
            # Real ps pads lstart to 28 columns: argv starts after a run of spaces.
            rows = ["%5d %-28s %s" % (1, lstart(NOW - 86400), "/sbin/launchd"),
                    "%5d %-28s %s" % (412, lstart(NOW - 7200), "/bin/zsh -l")]
            rows += ["%5d %-28s %s" % (pid, lstart(st), args) for pid, st, args, _ in self.procs]
            return "\n".join(rows) + "\n"
        if name == "lsof":
            want = argv[argv.index("-p") + 1].split(",")
            out = []
            for pid, _, _, cwd in self.procs:
                if str(pid) in want and cwd:
                    out += ["p%d" % pid, "fcwd", "n%s" % cwd]
            return "\n".join(out) + "\n"
        return ""

    def ctx(self, state=None, now=None, run=None):
        return bl.Ctx(bb=self.bb, projects=self.projects, registry=self.registry,
                      tmp_root=self.tmp_root,
                      state_path=self.state if state is None else state,
                      now=NOW if now is None else now, run=run or self.run, cfg=self.cfg,
                      ignore={OFFICE_SID}, repo=self.repo)

    def transcript(self, cwd, s, first, tools=(), mtime=None, hook=True):
        """A session's transcript. Its first timestamped record, at `first`, is the SessionStart
        hook's when `hook` (a workspace or user settings that run one), else the first prompt."""
        recs = [{"type": "last-prompt", "lastPrompt": "fixture", "sessionId": s},
                {"type": "mode", "mode": "normal", "sessionId": s}]
        if hook:
            recs.append({"type": "attachment", "timestamp": tiso(first), "cwd": cwd, "sessionId": s,
                         "attachment": {"type": "hook_success", "hookEvent": "SessionStart"}})
        else:
            recs.append({"type": "user", "timestamp": tiso(first), "cwd": cwd, "sessionId": s,
                         "message": {"role": "user", "content": "fixture prompt"}})
        for ts, name, inp in tools:
            recs.append({"type": "assistant", "timestamp": tiso(ts), "cwd": cwd, "sessionId": s,
                         "message": {"role": "assistant", "content": [
                             {"type": "tool_use", "id": "toolu_fixture", "name": name, "input": inp}]}})
        path = os.path.join(self.projects, bl.encode_dir(cwd), s + ".jsonl")
        write_jsonl(path, recs, NOW - MIN if mtime is None else mtime)
        return path

    def agent(self, cwd, s, aid, atype, started, jsonl_mtime, meta, meta_mtime=None, workflow=None):
        base = os.path.join(self.projects, bl.encode_dir(cwd), s, "subagents")
        if workflow:
            base = os.path.join(base, "workflows", workflow)
        write_jsonl(os.path.join(base, "agent-%s.jsonl" % aid), [
            {"type": "user", "timestamp": tiso(started), "sessionId": s},
            {"type": "assistant", "timestamp": tiso(started + 5), "sessionId": s,
             "attributionAgent": atype, "message": {"role": "assistant", "content": []}}], jsonl_mtime)
        if meta is not None:
            mp = os.path.join(base, "agent-%s.meta.json" % aid)
            with open(mp, "w") as fh:
                json.dump(meta, fh)
            os.utime(mp, (meta_mtime, meta_mtime))
        return base

    def register(self, pid, s, cwd, start):
        with open(os.path.join(self.registry, "%d.json" % pid), "w") as fh:
            json.dump({"pid": pid, "sessionId": s, "cwd": cwd, "startedAt": int((start + 1.9) * 1000),
                       "procStart": lstart(start, utc=True), "kind": "interactive", "status": "busy"}, fh)

    def requests(self, prog, stamps, mtime=None, extra=None):
        write_jsonl(os.path.join(self.bb, "targets", prog, REQUEST_LOG),
                    [dict({"ts": bl.iso(t)}, **(extra or {})) for t in stamps],
                    max(stamps) if mtime is None else mtime)

    def task_output(self, cwd, s, name, mtime):
        out = os.path.join(self.tmp_root, bl.encode_dir(cwd), s, "tasks", name)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w").close()
        os.utime(out, (mtime, mtime))


def build(m):
    WS = m.bb

    # 1. argv, a pattern of the config found anywhere in the prompt, session from the registry.
    s101 = sid(101)
    st = NOW - 20 * MIN
    m.proc(101, st, "claude %s Continue the work on [job:alpha] and keep notes.\\012\\012no audit bravo here"
           % RUNNER_FLAGS, WS)
    m.register(101, s101, WS, st)
    m.transcript(WS, s101, st + 3)
    m.requests("alpha", [NOW - 2 * MIN])  # traffic must not turn a process entry into traffic

    # 1. argv, `audit <p>` style through an alias, session by the first-record window.
    st = NOW - 10 * MIN
    m.proc(102, st, "claude --permission-mode default audit bravo_alias\\012\\012then write up what "
           "you find", WS)
    m.transcript(WS, sid(102), st + 4)

    # 2. program from the transcript; the cwd is a subfolder of the workspace, so its own project folder.
    st = NOW - 120 * MIN
    sub = os.path.join(WS, "targets")
    m.proc(103, st, "claude --verbose", sub)
    recent = [(NOW - 5 * MIN, "Edit", {"file_path": WS + "/targets/charlie/notes/a.md", "old_string": "x",
                                         "new_string": "y"}),
              (NOW - 4 * MIN, "Bash", {"command": "cat targets/charlie/STATUS.md && ls targets/delta/",
                                       "description": "read"}),
              (NOW - 3 * MIN, "Agent", {"prompt": "check targets/charlie/candidates/x.md again",
                                        "subagent_type": "agent-a", "description": "v"})]
    old = [(NOW - 90 * MIN, "Edit", {"file_path": WS + "/targets/delta/n%d.md" % i}) for i in range(3)]
    m.transcript(sub, sid(103), st + 8, old + recent)

    # 3. revived agent-a wins over a finished agent-b started later.
    s104 = sid(104)
    st = NOW - 50 * MIN
    m.proc(104, st, "claude %s Continue [job:echo]." % RUNNER_FLAGS, WS)
    m.register(104, s104, WS, st)
    m.transcript(WS, s104, st + 2)
    m.agent(WS, s104, "a1", "agent-a", NOW - 40 * MIN, NOW - 30,
            {"agentType": "agent-a", "finished": True, "toolUseId": "t1",
             "revivedAt": int((NOW - 5 * MIN) * 1000)}, NOW - 10 * MIN)
    m.agent(WS, s104, "a2", "agent-b", NOW - 3 * MIN, NOW - MIN,
            {"agentType": "agent-b", "finished": True, "toolUseId": "t2"}, NOW - MIN)

    # 4. killed agent-c: no `finished`, silent for 40 min.
    s105 = sid(105)
    st = NOW - 90 * MIN
    m.proc(105, st, "claude %s Continue [job:foxtrot]." % RUNNER_FLAGS, WS)
    m.register(105, s105, WS, st)
    m.transcript(WS, s105, st + 3, mtime=NOW - 2 * MIN)
    m.agent(WS, s105, "k1", "agent-c", NOW - 60 * MIN, NOW - 40 * MIN,
            {"agentType": "agent-c", "toolUseId": "t3"}, NOW - 60 * MIN)

    # 5. workflow agents never finish: agent-b by mtime, a helper, a stale one. The parent is
    #    silent for 70 min (it Yields) and must stay awake through them. The journal has started
    #    records only: nothing ended yet.
    s106 = sid(106)
    st = NOW - 100 * MIN
    m.proc(106, st, "claude %s Continue [job:golf]." % RUNNER_FLAGS, WS)
    m.register(106, s106, WS, st)
    m.transcript(WS, s106, st + 2, mtime=NOW - 70 * MIN)
    wf = {"inWorkflowRun": True, "workflowPhase": "phase-1", "isBuiltIn": False}
    base = m.agent(WS, s106, "w1", "agent-b", NOW - 6 * MIN, NOW - MIN,
                   dict(wf, agentType="agent-b"), NOW - 6 * MIN, workflow="wf_1")
    m.agent(WS, s106, "w2", "workflow-subagent", NOW - 2 * MIN, NOW - 30,
            dict(wf, agentType="workflow-subagent"), NOW - 2 * MIN, workflow="wf_1")
    write_jsonl(os.path.join(base, "journal.jsonl"), [
        {"type": "launched"}, {"type": "started", "agentId": "w1", "key": "k1", "label": "l", "phase": "phase-1"},
        {"type": "started", "agentId": "w2", "key": "k2", "label": "l", "phase": "phase-1"}], NOW - 2 * MIN)
    m.agent(WS, s106, "w3", "agent-c", NOW - 70 * MIN, NOW - 50 * MIN,
            dict(wf, agentType="agent-c"), NOW - 70 * MIN, workflow="wf_0")

    # 6. --agent agent-d drives the main thread.
    s107 = sid(107)
    st = NOW - 15 * MIN
    m.proc(107, st, "claude %s --agent agent-d Continue [job:hotel]." % RUNNER_FLAGS, WS)
    m.register(107, s107, WS, st)
    m.transcript(WS, s107, st + 2)

    # 7. two sessions on one program, 30 s apart, both by the window.
    for pid, st in ((108, NOW - 40 * MIN), (109, NOW - 40 * MIN + 30)):
        m.proc(pid, st, "claude audit india\\012\\012then write up what you find", WS)
        m.transcript(WS, sid(pid), st + 3, mtime=NOW - 2 * MIN)

    # 8. a session OFFICE_LIVE_IGNORE names, by id; and a session whose tools touch the office's checkout.
    st = NOW - 200 * MIN
    m.proc(110, st, "claude audit juliet", WS)
    m.register(110, OFFICE_SID, WS, st)
    m.transcript(WS, OFFICE_SID, st + 9)
    st = NOW - 25 * MIN
    m.proc(111, st, "claude --verbose", WS)
    m.transcript(WS, sid(111), st + 6, [
        (NOW - 6 * MIN, "Edit", {"file_path": WS + "/targets/kilo/notes/x.md"}),
        (NOW - 5 * MIN, "Edit", {"file_path": WS + "/targets/kilo/notes/y.md"}),
        (NOW - 4 * MIN, "Bash", {"command": "cd %s && npm run dev" % oc.REPO})])

    # 9. traffic without a process of its own (121 below explains nothing, so it may be its);
    #    and traffic too old to count.
    m.requests("lima", [NOW - 3 * MIN, NOW - 2 * MIN])
    m.requests("mike", [NOW - 30 * MIN, NOW - 29 * MIN])

    # 10. a dead process (registry entry, no ps row) with a fresh transcript; a live stale one.
    m.register(999, sid(999), WS, NOW - 250 * MIN)
    m.transcript(WS, sid(999), NOW - 250 * MIN, [
        (NOW - 2 * MIN, "Edit", {"file_path": WS + "/targets/november/notes/a.md"}),
        (NOW - MIN, "Edit", {"file_path": WS + "/targets/november/notes/b.md"})])
    st = NOW - 180 * MIN
    m.proc(112, st, "claude audit oscar", WS)
    m.transcript(WS, sid(112), st + 2, mtime=NOW - 120 * MIN)

    # Trap: a reused pid. The registry's session (an hour older) runs agent-d; this papa hunt must
    # land in its own transcript (window), so SEARCH, not REPORTS.
    st = NOW - 60 * MIN
    m.proc(113, st, "claude audit papa", WS)
    m.register(113, sid(1130), WS, st - 3600)
    m.transcript(WS, sid(1130), NOW - 300 * MIN)
    m.agent(WS, sid(1130), "t1", "agent-d", NOW - 5 * MIN, NOW - 30, {"agentType": "agent-d"}, NOW - 5 * MIN)
    m.transcript(WS, sid(113), st + 5)

    # Activity that is not the transcript: the program's request log (uniform, no transcript at all)
    # and a background task's output (victor, transcript silent for two hours).
    st = NOW - 170 * MIN
    m.proc(114, st, "claude audit uniform", WS)
    m.requests("uniform", [NOW - 5 * MIN])
    s115 = sid(115)
    st = NOW - 165 * MIN
    m.proc(115, st, "claude audit victor", WS)
    m.register(115, s115, WS, st)
    m.transcript(WS, s115, st + 3, mtime=NOW - 120 * MIN)
    m.task_output(WS, s115, "b1.output", NOW - 2 * MIN)

    # Trap: the desktop app's claude lives under "Application Support" (spaces in argv0).
    #       And an empty file named like the path's first word, which a computer can have.
    exe = os.path.join(m.root, "Library", "Application Support", "Claude", "claude-code", "9.9.9",
                       "abc", "claude.app", "Contents", "MacOS", "claude")
    os.makedirs(os.path.dirname(exe))
    open(exe, "w").close()
    open(os.path.join(m.root, "Library", "Application"), "w").close()
    st = NOW - 5 * MIN
    m.proc(116, st, exe + " --model some-model audit romeo", WS)
    m.transcript(WS, sid(116), st + 2, mtime=NOW - 30)

    # Traps: not claude sessions, or not in the workspace.
    m.proc(117, NOW - 8 * MIN, "node /private/tmp/claude-501/x/node_modules/.bin/vite dev audit quebec", WS)
    m.proc(118, NOW - 9 * MIN, "/opt/someone/.local/bin/claude --chrome-native-host", WS)
    m.proc(119, NOW - 12 * MIN, "claude audit tango", os.path.join(m.root, "elsewhere"))

    # A git worktree of the workspace, as a session runner makes one per session: its transcripts
    # live under its own project folder.
    wt = m.worktree("feat-x")
    st = NOW - 70 * MIN
    m.proc(120, st, "claude --verbose", wt)
    m.transcript(wt, sid(120), st + 4, [
        (NOW - 7 * MIN, "Write", {"file_path": wt + "/targets/sierra/notes/n.md", "content": "targets/xray"})])

    # The Hack button two minutes ago: no registry entry and no transcript file yet (Claude Code
    # creates it lazily). The process start alone must wake the figure.
    m.proc(123, NOW - 2 * MIN, "claude --permission-mode default audit yankee\\012\\012then x", WS)

    # The office's own Hack button with the default prompt, three minutes ago: its pattern comes
    # from launch.prompt, and the handle is followed by a dot.
    m.proc(124, NOW - 3 * MIN, "claude --permission-mode default " + oc.launch_prompt(m.cfg, "zulu"), WS)

    # A 50/50 split between two programs names nobody.
    st = NOW - 55 * MIN
    m.proc(121, st, "claude --verbose", WS)
    m.transcript(WS, sid(121), st + 3, [
        (NOW - 9 * MIN, "Edit", {"file_path": WS + "/targets/whiskey/a.md"}),
        (NOW - 8 * MIN, "Edit", {"file_path": WS + "/targets/xray/b.md"})])


EXPECT = {  # program -> (room, source)
    "alpha": ("SEARCH", "process"), "bravo": ("SEARCH", "process"), "charlie": ("SEARCH", "process"),
    "echo": ("VERIFY", "process"), "foxtrot": ("SEARCH", "process"),
    "golf": ("KITCHEN", "process"), "hotel": ("REPORTS", "process"),
    "india": ("SEARCH", "process"), "lima": ("SEARCH", "traffic"), "papa": ("SEARCH", "process"),
    "uniform": ("SEARCH", "process"), "victor": ("SEARCH", "process"), "romeo": ("SEARCH", "process"),
    "sierra": ("SEARCH", "process"), "yankee": ("SEARCH", "process"), "zulu": ("SEARCH", "process"),
}
WHY_ABSENT = {
    "delta": "only old tool uses", "juliet": "ignored session", "kilo": "works on the office",
    "mike": "traffic 30 min old", "november": "process dead", "oscar": "process idle 2 h",
    "quebec": "a node dev server is not claude", "tango": "cwd outside the workspace",
    "whiskey": "50/50 split", "xray": "50/50 split / Write content is not a path",
}


def units():
    print("units")
    # The dates are made here from fixed instants, as ps and the registry print them in this
    # computer's own time zone, so the cases read the same wherever they run.
    padded = float(calendar.timegm((2026, 2, 3, 12, 0, 0)))  # the 3rd, so ps pads the day
    rows = bl.parse_ps("%5d %-28s %s\n garbage line\n" % (123, lstart(padded), "claude --x"))
    check("ps row with a padded single-digit day parses", rows == [(123, padded, "claude --x")], repr(rows))
    # A line as macOS ps prints it: lstart padded to 28 columns, so argv starts after five spaces.
    t0 = float(calendar.timegm((2026, 3, 9, 14, 30, 15)))
    real = bl.parse_ps("%5d %-28s %s\n" % (4242, lstart(t0), "claude --x"))
    check("ps's padded lstart column leaves argv0 intact",
          len(real) == 1 and real[0][1] == t0 and bl.claude_rest(real[0][2], lambda p: False) == "--x",
          repr(real))
    check("registry procStart is read as UTC", bl.parse_lstart(lstart(t0, utc=True), utc=True) == t0,
          repr(bl.parse_lstart(lstart(t0, utc=True), utc=True)))
    t = bl.parse_iso(tiso(t0 + 8.964))
    check("ISO with milliseconds and Z", t is not None and abs(t - (t0 + 8.964)) < 1e-6, repr(t))
    check("hook ts format", bl.parse_iso(bl.iso(t0 - 600)) == t0 - 600)
    f = lambda a: bl.claude_rest(a, lambda p: False)
    check("bare claude", f("claude --dangerously-skip-permissions") == "--dangerously-skip-permissions")
    check("node + npm claude-code cli",
          f("node /usr/local/lib/node_modules/@anthropic-ai/claude-code/cli.js --resume x") == "--resume x")
    check("node + .../bin/claude", f("/opt/homebrew/bin/node /opt/x/.npm/bin/claude audit a") == "audit a")
    check("node dev server under claude-501 is not claude",
          f("node /private/tmp/claude-501/x/node_modules/.bin/vite dev") is None)
    check("python running a file called claude is not claude",
          f("/usr/bin/python3 /tmp/x/claude") is None)
    check("Chrome bridge is not a session", f("/opt/x/.local/bin/claude --chrome-native-host") is None)
    check("`claude -v` and `claude --help` are not sessions", f("claude -v") is None and f("claude --help") is None)
    tool = lambda p: p == "/opt/x/tool"
    check("a real program given the argument foo/claude is not claude",
          bl.claude_rest("/opt/x/tool foo/claude --x", tool) is None)
    check("`claude mcp serve` is not a session", f("claude mcp serve") is None)
    check("a prompt starting with 'update' is still a session",
          f("claude update the scope of alpha please") is not None)
    # Words of the prompt are not flags.
    check("a prompt saying `curl -v` is still a session",
          f("claude --permission-mode default audit a\\012\\012then check the headers with curl -v") is not None)
    check("a prompt saying `grep -h ... --help` is still a session",
          f("claude Look at [job:a]. use grep -h and then --help") is not None)
    check("registry fallback strips argv0 before reading flags",
          bl.after_exe("/opt/x/claude-renamed --agent agent-d audit b", lambda p: False) == "--agent agent-d audit b"
          and bl.after_exe("node /opt/x/cli.js --agent agent-d", lambda p: False) == "--agent agent-d")
    progs, aliases = {"alpha", "bravo"}, {"b2": "bravo"}
    ap = lambda r: bl.argv_program(r, progs, aliases, PATTERNS)
    check("a pattern found anywhere in the prompt wins over a passing 'audit'",
          ap("--x Look at [job:alpha] now. no audit bravo") == "alpha")
    check("audit through ps's \\012 escapes", ap("audit bravo\\012\\012then keep going") == "bravo")
    check("an alias names its program", ap("audit b2") == "bravo")
    check("an unknown handle is no program", ap("audit charlie") is None)
    # "audit <p>" names a hunt only where the prompt starts.
    check("flags before an `audit <p>: ...` prompt",
          ap("--model some-model --effort high --permission-mode default "
             "audit alpha: then write up what you find") == "alpha")
    check("the default Hack prompt names its program, dot and all",
          ap("--permission-mode default " + oc.launch_prompt(CFG, "alpha")) == "alpha")
    check("the default Hack prompt through ps's \\012 escapes",
          ap("/goal\\012Find a valid, in-scope,\\012reportable vulnerability in bravo. x") == "bravo")
    own = oc.program_patterns(config("/x/workspace", launch={"prompt": "/goal review {handle} now"},
                                     programPatterns=[]))
    check("a custom launch prompt is found by its own pattern, with no other pattern",
          bl.argv_program("--permission-mode plan /goal review bravo now", progs, aliases, own) == "bravo"
          and bl.argv_program("--permission-mode plan audit bravo", progs, aliases, own) is None)
    one = oc.program_patterns(config("/x/workspace", programPatterns=[r"^ticket (\S+) for"]))
    check("a pattern with a plain group finds the handle in its first group",
          bl.argv_program("ticket alpha for review", progs, aliases, one) == "alpha")
    two = oc.program_patterns(config("/x/workspace", programPatterns=[r"^(review|audit) (?P<handle>\S+)"]))
    check("a pattern's handle group wins over its first group",
          bl.argv_program("audit bravo today", progs, aliases, two) == "bravo")
    check("`audit <p>` in prose names nobody",
          ap("--dangerously-skip-permissions why did the audit alpha step not wake the figure?") is None)
    check("Audit is read case-insensitively", ap("Audit alpha") == "alpha")
    check("flags: --agent and --resume",
          bl.parse_flags("--agent agent-d --resume %s audit a" % sid(5)) == ("agent-d", sid(5)))
    check("flags stop at the prompt", bl.parse_flags("audit a --agent agent-d") == (None, None))
    # Variadic flags.
    check("--agent after a variadic flag's second value",
          bl.parse_flags("--add-dir /a /b --agent agent-d Look at [job:alpha].") == ("agent-d", None))
    check("a variadic flag with no flag after it leaves the prompt alone",
          ap("--add-dir /a audit alpha") == "alpha")
    check("a known boolean flag does not swallow the prompt's first word",
          ap("--verbose audit alpha -v") == "alpha")
    check("a known boolean flag never takes the next word as its value",
          bl.split_args("--verbose audit --model m")[1][:1] == ["audit"], repr(bl.split_args("--verbose audit --model m")))
    check("dominant: 6 of 7", bl.dominant({"a": 6, "b": 1}) == "a")
    check("dominant: exactly 0.6 with weight 3", bl.dominant({"a": 3, "b": 2}) == "a")
    check("dominant: 50/50 names nobody", bl.dominant({"a": 3, "b": 3}) is None)
    check("dominant: weight 2 is not enough", bl.dominant({"a": 2}) is None)
    check("dominant: reads alone are not a hunt", bl.dominant({"a": 3}, strong=set()) is None
          and bl.dominant({"a": 3}, strong={"a"}) == "a")
    rx = bl.bash_write_rx("targets")
    wr = lambda c: sorted({x or y or z for x, y, z in rx.findall(c)})
    check("Bash writes into targets/<p> are seen: heredoc, tee, sed -i, mkdir, mv, open(w)",
          all(wr(c) == ["a"] for c in (
              "cat >> \"$WS/targets/a/notes/x.md\" <<'EOF'", "printf x | tee -a targets/a/notes/y.md",
              "sed -i '' 's/x/y/' targets/a/STATUS.md", "mkdir -p targets/a/notes/screens",
              "mv shot.png targets/a/notes/screens/", "python3 - <<'EOF'\nopen('targets/a/n.md', 'a')\nEOF")))
    check("Bash reads of targets/<p> are not writes",
          not any(wr(c) for c in ("cat targets/a/STATUS.md", "grep -rn x targets/a/ > /tmp/hits.txt",
                                  "cp targets/a/x.md /tmp/", "open('targets/a/n.md').read()")))
    # The targets folder is the config's: a nested one is read as such.
    nested = bl.Ctx(bb="/x/workspace", state_path="", now=0, run=lambda a: "",
                    cfg=config("/x/workspace", targetsDir="bounty/programs"))
    check("a nested targetsDir is where programs are looked for",
          nested.targets_root == "/x/workspace/bounty/programs"
          and nested.target_ref.findall("edit bounty/programs/alpha/x.md") == ["alpha"]
          and not nested.target_ref.findall("edit targets/alpha/x.md"))
    # The default prompt names the config's targets folder, and its pattern still finds the handle.
    moved = oc.parse(json.dumps({"targetsDir": "bounty/programs"}), "/srv/office/config.json")
    check("{targetsDir} in the default prompt is the config's targets folder",
          oc.launch_prompt(moved, "alpha").endswith("notes live in bounty/programs/alpha/.")
          and bl.argv_program("--permission-mode default " + oc.launch_prompt(moved, "alpha"), progs, aliases,
                              oc.program_patterns(moved)) == "alpha", oc.launch_prompt(moved, "alpha"))
    inner = oc.parse(json.dumps({"launch": {"prompt": "/goal work in {targetsDir}/{handle} now"}}), "/srv/c.json")
    check("{targetsDir} before {handle}: the derived pattern reads it as the folder",
          bl.argv_program("/goal work in targets/bravo now", progs, aliases, oc.program_patterns(inner)) == "bravo")
    # The office's checkout is office work only as a whole path, and never inside the workspace.
    def office(bb, repo, s):
        c = bl.Ctx(bb=bb, repo=repo, state_path="", now=0, run=lambda a: "", cfg=config(bb))
        return bl.touches_office(c, s)
    inside = "/r/office/bugbounty/example-workspace"
    check("a workspace inside the checkout: its own files are a hunt's, not the office's",
          not office(inside, "/r/office", "/r/office/bugbounty/example-workspace/targets/alpha/STATUS.md")
          and not office(inside, "/r/office", "cd /r/office/bugbounty/example-workspace && ls targets/"))
    check("a workspace inside the checkout: the rest of the checkout is still the office",
          office(inside, "/r/office", "/r/office/apps/office/src/x.ts")
          and office(inside, "/r/office", "cd /r/office && npm run dev")
          and office(inside, "/r/office", "/r/office/bugbounty/example-workspace-old/x.md"))
    check("a folder that only starts with the checkout's path is not the office",
          not office("/r/office-hunts", "/r/office", "/r/office-hunts/targets/alpha/x.md")
          and not office("/srv/bounty", "/r/office", "/r/office2/x"))
    check("a checkout inside the workspace: the workspace's own files are not the office, the checkout is",
          not office("/w", "/w/office", "/w/targets/alpha/x.md") and office("/w", "/w/office", "/w/office/apps/x"))
    check("the kit's tool names mark office work wherever they appear",
          office("/srv/bounty", "/r/office", "python3 bugbounty/live.py --explain")
          and not office("/srv/bounty", "/r/office", "/srv/bounty/targets/alpha/x.md"))
    check("the workspace is the config's", bl.Ctx(state_path="", now=0, run=lambda a: "",
                                                   cfg=config("/x/workspace")).bb == "/x/workspace")
    # ps + lsof + interpreter under the office's 20 s limits.
    check("two command timeouts fit the office's 20 s", 2 * bl.RUN_TIMEOUT_S + 5 <= 20, repr(bl.RUN_TIMEOUT_S))


def scenario(root):
    print("scenario")
    m = Machine(root)
    build(m)
    err = io.StringIO()
    t0 = time.time()
    doc = bl.detect(m.ctx(), explain=err)
    took = time.time() - t0
    live = doc.get("live", {})
    check("generated is ISO", bl.parse_iso(doc.get("generated")) == NOW, doc.get("generated"))
    for h, (room, source) in sorted(EXPECT.items()):
        e = live.get(h)
        check("%-8s %s / %s" % (h, room, source), bool(e) and e["room"] == room and e["source"] == source,
              repr(e))
    for h, why in sorted(WHY_ABSENT.items()):
        check("%-8s asleep (%s)" % (h, why), h not in live, repr(live.get(h)))
    extra = sorted(set(live) - set(EXPECT))
    check("nothing else is awake", not extra, repr(extra))
    a = live.get("alpha", {})
    check("alpha: registry session and pid", a.get("session") == sid(101) and a.get("pid") == 101, repr(a))
    check("bravo: window session", live.get("bravo", {}).get("session") == sid(102), repr(live.get("bravo")))
    check("charlie: transcript session", live.get("charlie", {}).get("session") == sid(103))
    check("papa: its own transcript, not the reused pid's", live.get("papa", {}).get("session") == sid(113),
          repr(live.get("papa")))
    check("india: sessions 2, each with its own transcript", live.get("india", {}).get("sessions") == 2
          and "ambiguous" not in err.getvalue(), repr(live.get("india")))
    check("single sessions say 1", all(live.get(h, {}).get("sessions") == 1 for h in EXPECT if h != "india"))
    check("echo: since = revival", live.get("echo", {}).get("since") == bl.iso(NOW - 5 * MIN),
          repr(live.get("echo")))
    check("golf: since = workflow agent start", live.get("golf", {}).get("since") == bl.iso(NOW - 6 * MIN),
          repr(live.get("golf")))
    check("hotel: since = process start", live.get("hotel", {}).get("since") == bl.iso(NOW - 15 * MIN),
          repr(live.get("hotel")))
    check("lima: since = first request, no pid", live.get("lima", {}).get("since") == bl.iso(NOW - 3 * MIN)
          and "pid" not in live.get("lima", {}), repr(live.get("lima")))
    check("uniform: awake by its request log, no session", live.get("uniform", {}).get("pid") == 114
          and "session" not in live.get("uniform", {}), repr(live.get("uniform")))
    rooms = set(m.ctx().order)
    check("every entry has the office's shape", all(
        e["room"] in rooms and bl.parse_iso(e["since"]) and e["source"] in ("process", "traffic")
        and isinstance(e["sessions"], int) and e["sessions"] >= 1 for e in live.values()))
    idle = doc.get("idle", {})
    check("idle: the stale oscar session is open but asleep",
          set(idle) == {"oscar"} and idle["oscar"].get("pid") == 112 and idle["oscar"]["sessions"] == 1
          and idle["oscar"]["idle_s"] >= 120 * MIN, repr(idle))
    text = err.getvalue()
    check("--explain prints no transcript text", "fixture" not in text and "npm run dev" not in text,
          "text leaked into --explain")
    check("detection on the fake machine stays fast (%.2fs)" % took, took < 1.0)

    # The office's Hack guard lifts AWAKE_S (the one idle cut-off) to see quiet sessions too.
    keep = bl.AWAKE_S
    bl.AWAKE_S = float("inf")
    try:
        guard = bl.detect(m.ctx(state=""))
    finally:
        bl.AWAKE_S = keep
    check("guard view (AWAKE_S lifted): oscar is a hunt, idle is empty",
          "oscar" in guard["live"] and not guard["idle"], repr(guard["idle"]))

    # Sticky: charlie's tool uses age out of the hour; the state keeps the program, and an empty
    # state proves it is the state that does it.
    sub = os.path.join(m.bb, "targets")
    m.transcript(sub, sid(103), NOW - 120 * MIN + 8, [
        (NOW - 90 * MIN, "Edit", {"file_path": m.bb + "/targets/charlie/notes/a.md"})], mtime=NOW - MIN)
    again = bl.detect(m.ctx())["live"]
    check("sticky: charlie still awake once its references age out", "charlie" in again, repr(again.get("charlie")))
    fresh = bl.detect(m.ctx(state=os.path.join(root, "empty-state.json")))["live"]
    check("control: without the state charlie is not named", "charlie" not in fresh, repr(fresh.get("charlie")))

    # A broken ps or a missing lsof must be an error the office shows, never "nobody is hunting".
    def raises(run, bb=None):
        try:
            bl.detect(bl.Ctx(bb=bb or m.bb, projects=m.projects, registry=m.registry, tmp_root=m.tmp_root,
                             state_path="", now=NOW, run=run, cfg=m.cfg))
        except RuntimeError:
            return True
        return False
    check("ps printing nothing is an error, not an empty office", raises(lambda argv: ""))
    check("lsof that cannot run is an error",
          raises(lambda argv: None if os.path.basename(argv[0]) == "lsof" else m.run(argv)))
    # No programs is an error too (a wrong workspace, a moved one, no access to it).
    empty = os.path.join(root, "emptybb")
    os.makedirs(os.path.join(empty, "targets", "_shared"))
    check("a targets/ with no program folder is an error", raises(m.run, bb=empty))
    check("a workspace that does not exist is an error", raises(m.run, bb=os.path.join(root, "no-such-workspace")))

    out = os.path.join(root, "live.json")
    bl.atomic_write(out, json.dumps(doc))
    left = [n for n in os.listdir(root) if n.startswith(".live.")]
    check("atomic write lands whole and leaves no temp file",
          json.load(open(out)) == doc and not left, repr(left))
    return m


def mini(root, name, build_fn, now=NOW, state=""):
    """A fresh fake machine for one review case, so no case leans on another's processes."""
    m = Machine(os.path.join(root, name))
    build_fn(m)
    err = io.StringIO()
    doc = bl.detect(m.ctx(state=state, now=now), explain=err)
    return doc, err.getvalue(), m


def rs(doc, h):
    e = doc["live"].get(h)
    return (e["room"], e["source"], e["sessions"]) if e else None


def review(root):
    print("review (one fake machine per case)")

    # A prompt word that looks like a flag; and the registry fallback's argv0.
    def b(m):
        s = NOW - 10 * MIN
        m.proc(201, s, "claude --permission-mode default audit alpha\\012\\012then check "
               "the headers with curl -v", m.bb)
        m.transcript(m.bb, sid(201), s + 3)
        m.proc(202, s, "claude --agent agent-d Continue [job:bravo].\\012\\012run "
               "tools/x.sh -h first", m.bb)
        m.register(202, sid(202), m.bb, s)
        m.transcript(m.bb, sid(202), s + 2)
        m.proc(203, s, "/opt/x/claude-renamed --agent agent-d audit charlie", m.bb)
        m.register(203, sid(203), m.bb, s)
        m.transcript(m.bb, sid(203), s + 2)
    doc, _, _ = mini(root, "flags", b)
    check("`curl -v` in the prompt, no registry: still a hunt", rs(doc, "alpha") == ("SEARCH", "process", 1),
          repr(doc["live"].get("alpha")))
    check("`-h` in the prompt keeps --agent agent-d", rs(doc, "bravo") == ("REPORTS", "process", 1),
          repr(doc["live"].get("bravo")))
    check("registry fallback (argv not claude-like) still reads --agent",
          rs(doc, "charlie") == ("REPORTS", "process", 1), repr(doc["live"].get("charlie")))

    # A workflow agent whose journal has its result has ended, though its meta never says so.
    def wf(with_result):
        def b(m):
            s, t0 = sid(204), NOW - 60 * MIN
            m.proc(204, t0, "claude audit delta", m.bb)
            m.register(204, s, m.bb, t0)
            m.transcript(m.bb, s, t0 + 2, mtime=NOW - MIN)
            base = m.agent(m.bb, s, "w9", "agent-b", NOW - 20 * MIN, NOW - 2 * MIN,
                           {"inWorkflowRun": True, "workflowPhase": "phase-1", "agentType": "agent-b"},
                           NOW - 20 * MIN, workflow="wf_9")
            recs = [{"type": "launched"}, {"type": "started", "agentId": "w9", "key": "k", "label": "l",
                                           "phase": "phase-1"}]
            if with_result:
                recs.append({"type": "result", "key": "k", "agentId": "w9", "toolsUsed": [], "sessionId": s,
                             "result": {"text": "fixture output that must never leave the journal"}})
            write_jsonl(os.path.join(base, "journal.jsonl"), recs, NOW - 2 * MIN)
        return b
    doc, err, _ = mini(root, "journal", wf(True))
    check("workflow agent-b with a journal result: back in SEARCH",
          rs(doc, "delta") == ("SEARCH", "process", 1), repr(doc["live"].get("delta")))
    check("the journal's result text stays in the journal", "fixture output" not in err + json.dumps(doc))
    doc, _, _ = mini(root, "journal-control", wf(False))
    check("control: no result yet -> KITCHEN", rs(doc, "delta") == ("KITCHEN", "process", 1),
          repr(doc["live"].get("delta")))

    # The request log credits one process: an idle session is not a second hunt.
    def b(m):
        sa, ta = sid(205), NOW - 300 * MIN
        m.proc(205, ta, "claude audit echo\\012\\012then x", m.bb)
        m.register(205, sa, m.bb, ta)
        m.transcript(m.bb, sa, ta + 2, mtime=NOW - 180 * MIN)
        sb, tb = sid(206), NOW - 10 * MIN
        m.proc(206, tb, "claude audit echo\\012\\012then x", m.bb)
        m.register(206, sb, m.bb, tb)
        m.transcript(m.bb, sb, tb + 2, mtime=NOW - MIN)
        m.requests("echo", [NOW - MIN])
    doc, _, _ = mini(root, "credit", b)
    e = doc["live"].get("echo", {})
    check("idle 3 h + active session: sessions 1, the active one",
          e.get("sessions") == 1 and e.get("pid") == 206, repr(e))
    check("the idle one is listed in idle", doc["idle"].get("echo", {}).get("pid") == 205, repr(doc["idle"]))

    # Two sessions on one program show the room the config lists first: closest to money by default.
    def two_rooms(m):
        for pid, extra in ((211, ""), (212, "--agent agent-d ")):
            t0 = NOW - (20 + pid - 211) * MIN
            m.proc(pid, t0, "claude %saudit bravo\\012\\012then x" % extra, m.bb)
            m.register(pid, sid(pid), m.bb, t0)
            m.transcript(m.bb, sid(pid), t0 + 2, mtime=NOW - MIN)
    doc, _, _ = mini(root, "two-rooms", two_rooms)
    check("two sessions, SEARCH and REPORTS: REPORTS shows, sessions 2",
          rs(doc, "bravo") == ("REPORTS", "process", 2), repr(doc["live"]))

    def search_first(m):
        m.cfg = config(m.bb, rooms={"SEARCH": "workspace", "REPORTS": "mail-room"},
                       agents={"agent-d": "REPORTS"})
        two_rooms(m)
    doc, _, _ = mini(root, "two-rooms-order", search_first)
    check("a config that lists SEARCH first shows SEARCH", rs(doc, "bravo") == ("SEARCH", "process", 2),
          repr(doc["live"]))

    # Sticky is dropped when the session moved on, and kept while it is only quiet.
    def sticky_case(name, busy_since):
        def b(m):
            s, start = sid(401), NOW - 6 * 60 * MIN
            m.proc(401, start, "claude --verbose", m.bb)
            m.register(401, s, m.bb, start)
            t0 = NOW - 4 * 60 * MIN
            m.transcript(m.bb, s, start + 2, [(t0 - 10 * MIN, "Edit", {"file_path": m.bb + "/targets/charlie/STATUS.md"})],
                         mtime=t0)
            m.t0 = t0
        state = os.path.join(root, name + "-state.json")
        m = Machine(os.path.join(root, name))
        b(m)
        first = bl.detect(m.ctx(state=state, now=m.t0))["live"]
        if busy_since:
            tools = [(NOW - k * MIN, "Edit", {"file_path": m.bb + "/tools/scanner.py"}) for k in (50, 30, 10, 2)]
            m.transcript(m.bb, sid(401), NOW - 6 * 60 * MIN + 2,
                         [(m.t0 - 10 * MIN, "Edit", {"file_path": m.bb + "/targets/charlie/STATUS.md"})] + tools,
                         mtime=NOW - MIN)
        err = io.StringIO()
        doc = bl.detect(m.ctx(state=state), explain=err)
        return first, doc, err.getvalue(), m, state
    first, doc, err, _, _ = sticky_case("sticky-busy", True)
    check("sticky: one Edit on charlie names it at the time", "charlie" in first, repr(first))
    check("sticky: 4 h of tools/ work since -> charlie dropped", "charlie" not in doc["live"]
          and "charlie" not in doc["idle"] and "moved on from charlie" in err, repr(doc))
    first, doc, _, m, state = sticky_case("sticky-quiet", False)
    check("sticky: a session merely quiet for 4 h keeps charlie (idle, figure asleep)",
          "charlie" not in doc["live"] and doc["idle"].get("charlie", {}).get("pid") == 401, repr(doc))
    keep = bl.AWAKE_S
    bl.AWAKE_S = float("inf")
    try:
        guard = bl.detect(m.ctx(state=state))
    finally:
        bl.AWAKE_S = keep
    check("sticky: the Hack guard still finds the quiet hunt", "charlie" in guard["live"], repr(guard))

    # Work on the office's tools is the office; reads alone are not a hunt.
    def reads(edit, logged):
        def b(m):
            s, t0 = sid(207), NOW - 30 * MIN
            m.proc(207, t0, "claude --verbose", m.bb)
            m.register(207, s, m.bb, t0)
            m.transcript(m.bb, s, t0 + 2, [
                (NOW - 20 * MIN, "Edit", {"file_path": m.bb + edit, "old_string": "a", "new_string": "b"}),
                (NOW - 15 * MIN, "Bash", {"command": "tail -n 3 targets/foxtrot/logs/requests.jsonl | wc -l"}),
                (NOW - 10 * MIN, "Bash", {"command": "ls targets/foxtrot/logs/"}),
                (NOW - 5 * MIN, "Bash", {"command": "stat targets/foxtrot/logs/requests.jsonl"})])
            if logged:
                m.requests("foxtrot", [NOW - 25 * MIN, NOW - 20 * MIN])
        return b
    doc, err, _ = mini(root, "office-tool", reads("/bugbounty/live.py", False))
    check("a session editing bugbounty/live.py is the office", not doc["live"] and "office" in err, repr(doc))
    doc, _, _ = mini(root, "reads", reads("/tools/scanner.py", False))
    check("three reads of targets/foxtrot name nobody", not doc["live"], repr(doc["live"]))
    doc, _, _ = mini(root, "reads-logged", reads("/tools/scanner.py", True))
    check("reads plus requests to foxtrot in the hour: a hunt on foxtrot",
          rs(doc, "foxtrot") == ("SEARCH", "process", 1), repr(doc["live"]))

    # The office counts by its share of the hour, its markers read from the config (the kit's
    # exporter, the config's targets file): one match is a hunt looking at the office. Two among
    # 14 tool uses are still a hunt; two among 6 are the office, one among 5 (exactly a fifth) too,
    # and one among 6 is a hunt again.
    def hunt_and_office(edits, office):
        def b(m):
            s, t0 = sid(213), NOW - 40 * MIN
            m.proc(213, t0, "claude --verbose", m.bb)
            m.register(213, s, m.bb, t0)
            uses = [(NOW - (30 - i) * MIN, "Edit", {"file_path": m.bb + "/targets/whiskey/notes/n%d.md" % i,
                                                    "old_string": "a", "new_string": "b"})
                    for i in range(edits)]
            cmds = ["python3 bugbounty/export.py", "head -c 300 %s" % m.cfg["targetsJson"]]
            uses += [(NOW - (3 - i) * MIN, "Bash", {"command": cmds[i]}) for i in range(office)]
            m.transcript(m.bb, s, t0 + 2, uses)
        return b
    doc, err, _ = mini(root, "office-twice", hunt_and_office(12, 2))
    check("a hunt that touches the office twice in 14 tool uses is still a hunt",
          rs(doc, "whiskey") == ("SEARCH", "process", 1), repr(doc["live"]) + err)
    doc, err, _ = mini(root, "office-third", hunt_and_office(4, 2))
    check("a session a third of whose hour is the office is the office",
          not doc["live"] and "works on the office" in err and "2 of 6 tool uses" in err,
          repr(doc["live"]) + err)
    doc, err, _ = mini(root, "office-fifth", hunt_and_office(4, 1))
    under, _, _ = mini(root, "office-under-fifth", hunt_and_office(5, 1))
    check("exactly a fifth of the hour on the office is the office; just under it is a hunt",
          not doc["live"] and "1 of 5 tool uses" in err and rs(under, "whiskey") == ("SEARCH", "process", 1),
          repr(doc["live"]) + err + repr(under["live"]))

    # The program a session works on NOW, from its last minutes. Over the hour whiskey dominates (24
    # of 33), but the last 10 minutes are xray's. And a session that hops between three programs
    # gives none of them 0.6 over the hour (sierra 15 of 34), so only its last minutes name one.
    def edit(m, k, h, i):
        return (NOW - k * MIN, "Edit", {"file_path": m.bb + "/targets/%s/notes/e%d.md" % (h, i),
                                        "old_string": "a", "new_string": "b"})

    def moved(m):
        s, t0 = sid(214), NOW - 70 * MIN
        m.proc(214, t0, "claude --verbose", m.bb)
        m.register(214, s, m.bb, t0)
        uses = [edit(m, 55 - i, "whiskey", i) for i in range(8)] + [edit(m, 9 - 3 * i, "xray", i) for i in range(3)]
        m.transcript(m.bb, s, t0 + 2, uses)
    doc, err, _ = mini(root, "moved-on", moved)
    check("a session that moved to xray 10 minutes ago shows xray, not the hour's whiskey",
          rs(doc, "xray") == ("SEARCH", "process", 1) and "whiskey" not in doc["live"], repr(doc["live"]) + err)

    def hopping(m):
        s, t0 = sid(215), NOW - 70 * MIN
        m.proc(215, t0, "claude --verbose", m.bb)
        m.register(215, s, m.bb, t0)
        uses = [edit(m, 50 - i, "quebec", i) for i in range(3)] + [edit(m, 40 - i, "victor", i) for i in range(3)]
        uses += [edit(m, 30 - i, "sierra", i) for i in range(2)]
        uses += [edit(m, 8 - 2 * i, "sierra", 2 + i) for i in range(3)]
        uses.append((NOW - MIN, "Bash", {"command": "ls targets/quebec/notes/", "description": "list"}))
        m.transcript(m.bb, s, t0 + 2, uses)
    doc, err, _ = mini(root, "hopping", hopping)
    check("a session hopping between three programs: the one of its last minutes gets up",
          rs(doc, "sierra") == ("SEARCH", "process", 1) and set(doc["live"]) == {"sierra"} and "last 15 min" in err,
          repr(doc["live"]) + err)

    # Some hunts write their notes through Bash, not with Edit/Write.
    def b(m):
        s, t0 = sid(210), NOW - 30 * MIN
        m.proc(210, t0, "claude --verbose", m.bb)
        m.register(210, s, m.bb, t0)
        m.transcript(m.bb, s, t0 + 2, [
            (NOW - 9 * MIN, "Bash", {"command": "cat targets/foxtrot/STATUS.md"}),
            (NOW - 6 * MIN, "Bash", {"command": "cat >> targets/foxtrot/notes/01-recon.md <<'EOF'\nfixture\nEOF"})])
    doc, err, _ = mini(root, "bash-writes", b)
    check("a hunt writing its notes with a Bash heredoc is a hunt on foxtrot",
          rs(doc, "foxtrot") == ("SEARCH", "process", 1) and "fixture" not in err, repr(doc["live"]))

    # Traffic wakes a program only when a process could be its writer.
    def b(m):
        t0 = NOW - 200 * MIN
        m.proc(110, t0, "claude --verbose", m.bb)
        m.register(110, OFFICE_SID, m.bb, t0)
        m.transcript(m.bb, OFFICE_SID, t0 + 9)
        m.requests("golf", [NOW - 2 * MIN, NOW - MIN])
    doc, _, _ = mini(root, "traffic-office", b)
    check("only an ignored session alive: its traffic wakes nobody", not doc["live"], repr(doc["live"]))

    def unexplained(lines, extra=None):
        def b(m):
            s, t0 = sid(208), NOW - 20 * MIN
            m.proc(208, t0, "claude --verbose", m.bb)
            m.register(208, s, m.bb, t0)
            m.transcript(m.bb, s, t0 + 2, mtime=NOW - MIN)
            m.requests("golf", [NOW - k * MIN for k in range(lines, 0, -1)], extra=extra)
        return b
    doc, _, _ = mini(root, "traffic-1", unexplained(1))
    check("one request line is not enough", not doc["live"], repr(doc["live"]))
    doc, _, _ = mini(root, "traffic-2", unexplained(2))
    check("two lines with an unexplained process: traffic", rs(doc, "golf") == ("SEARCH", "traffic", 1),
          repr(doc["live"]))
    doc, _, _ = mini(root, "traffic-sid", unexplained(3, {"sid": OFFICE_SID}))
    check("lines signed by an ignored session are skipped", not doc["live"], repr(doc["live"]))

    def no_log(m):
        unexplained(2)(m)
        m.cfg = config(m.bb, requestLog=None)
    doc, _, _ = mini(root, "traffic-no-log", no_log)
    check("a config without requestLog: the same request lines wake nobody", not doc["live"],
          repr(doc["live"]))

    # Two Hack launches a second apart, before any registry entry: never swapped.
    def launches(evidence):
        def b(m):
            t0 = NOW - 20 * MIN
            m.proc(301, t0, "claude audit hotel\\012\\012then x", m.bb)
            m.proc(302, t0 + 1, "claude audit india\\012\\012then x", m.bb)
            m.transcript(m.bb, sid(301), t0 + 1.6, [(NOW - 4 * MIN, "Edit", {
                "file_path": m.bb + "/targets/hotel/notes/a.md"})] if evidence else (), mtime=NOW - MIN)
            m.transcript(m.bb, sid(302), t0 + 3, [(NOW - 4 * MIN, "Edit", {
                "file_path": m.bb + "/targets/india/notes/b.md"})] if evidence else (), mtime=NOW - MIN)
            m.agent(m.bb, sid(301), "tr1", "agent-d", NOW - 3 * MIN, NOW - 30, {"agentType": "agent-d"},
                    NOW - 3 * MIN)
        return b
    doc, err, _ = mini(root, "launches", launches(False))
    ho, in_ = doc["live"].get("hotel", {}), doc["live"].get("india", {})
    check("no evidence: neither launch takes the other's transcript",
          ho.get("session") != sid(302) and in_.get("session") != sid(301) and in_.get("room") != "REPORTS"
          and "ambiguous" in err, repr(doc["live"]))
    check("no evidence: both hunts still up by argv", bool(ho) and bool(in_), repr(doc["live"]))
    doc, _, _ = mini(root, "launches-evidence", launches(True))
    ho, in_ = doc["live"].get("hotel", {}), doc["live"].get("india", {})
    check("their own programs in the transcripts pair them right: hotel REPORTS, india SEARCH",
          ho.get("room") == "REPORTS" and ho.get("session") == sid(301)
          and in_.get("room") == "SEARCH" and in_.get("session") == sid(302), repr(doc["live"]))

    # No SessionStart hook: the first timestamped record is the first prompt, not the launch. A
    # prompt given in argv is written at launch, so the window still pairs it; a session that waits
    # 10 min for its first typed prompt is paired by the registry, and without it by nothing.
    def no_hook(registry, prompt_after, prompt=""):
        def b(m):
            s, t0 = sid(701), NOW - 30 * MIN
            m.proc(701, t0, "claude --verbose" + prompt, m.bb)
            if registry:
                m.register(701, s, m.bb, t0)
            m.transcript(m.bb, s, t0 + prompt_after, [
                (NOW - 9 * MIN, "Edit", {"file_path": m.bb + "/targets/alpha/notes/a.md"}),
                (NOW - 7 * MIN, "Edit", {"file_path": m.bb + "/targets/alpha/STATUS.md"})],
                mtime=NOW - MIN, hook=False)
        return b
    doc, _, _ = mini(root, "no-hook-registry", no_hook(True, 10 * MIN))
    check("no SessionStart hook, first prompt typed 10 min in: the registry pairs it",
          doc["live"].get("alpha", {}).get("session") == sid(701), repr(doc["live"]))
    doc, err, _ = mini(root, "no-hook-alone", no_hook(False, 10 * MIN))
    check("the same without the registry: outside every window, so it names nobody",
          not doc["live"] and "fixture" not in err, repr(doc["live"]))
    doc, _, _ = mini(root, "no-hook-argv", no_hook(False, 2, " look around\\012\\012then take notes"))
    check("no hook, the prompt given in argv (written at launch): the window pairs it",
          doc["live"].get("alpha", {}).get("session") == sid(701), repr(doc["live"]))

    # A background task still writing 4 h after the session's last own write wakes nothing.
    def b(m):
        s, t0 = sid(209), NOW - 5 * 60 * MIN
        m.proc(209, t0, "claude audit juliet", m.bb)
        m.register(209, s, m.bb, t0)
        m.transcript(m.bb, s, t0 + 2, mtime=NOW - 4 * 60 * MIN)
        m.task_output(m.bb, s, "bserver.output", NOW - MIN)
    doc, _, _ = mini(root, "task-grace", b)
    check("a forgotten chatty background task does not keep a 4 h-quiet hunt up",
          "juliet" not in doc["live"] and "juliet" in doc["idle"], repr(doc))

    # Without the registry, a session that went on in a new transcript (`continued-in`) is followed.
    def continued(link):
        def b(m):
            s_old, s_new, t0 = sid(501), sid(502), NOW - 30 * MIN
            m.proc(501, t0, "claude --verbose", m.bb)
            old = m.transcript(m.bb, s_old, t0 + 2, [(NOW - 25 * MIN, "Edit", {
                "file_path": m.bb + "/targets/lima/notes/a.md"})], mtime=NOW - 20 * MIN)
            if link:
                with open(old, "a") as fh:
                    fh.write(json.dumps({"type": "continued-in", "continuedInSessionId": s_new}) + "\n")
                os.utime(old, (NOW - 20 * MIN, NOW - 20 * MIN))
            m.transcript(m.bb, s_new, t0 + 600, [(NOW - 3 * MIN, "Edit", {
                "file_path": m.bb + "/targets/mike/notes/b.md"})], mtime=NOW - MIN)
        return b
    doc, _, _ = mini(root, "continued", continued(True))
    check("continued-in: the process follows its new transcript, and its program",
          doc["live"].get("mike", {}).get("session") == sid(502) and "lima" not in doc["live"], repr(doc["live"]))
    doc, _, _ = mini(root, "continued-control", continued(False))
    check("control: without the record it stays on the first transcript",
          doc["live"].get("lima", {}).get("session") == sid(501) and "mike" not in doc["live"], repr(doc["live"]))

    # Worktrees: a git worktree of the workspace is in it; another repository's worktree, a folder
    # named like the workspace, and a folder under a parent's .git are not.
    m = Machine(os.path.join(root, "worktrees"))
    ctx = m.ctx(state="")
    wt = m.worktree("feat-y")
    other_git = os.path.join(m.root, "other-repo", ".git")
    os.makedirs(other_git)
    elsewhere = os.path.join(m.root, "elsewhere", "workspace")
    os.makedirs(elsewhere)
    check("a git worktree of the workspace, and a folder in it, are the workspace",
          bl.in_bb(wt, ctx) and bl.in_bb(os.path.join(wt, "targets", "alpha"), ctx))
    check("a worktree of another repository is not",
          not bl.in_bb(m.worktree("fix-workspace", git_dir=other_git), ctx))
    check("a folder that only shares the workspace's name is not", not bl.in_bb(elsewhere, ctx))
    parent = os.path.join(root, "dotfiles")
    os.makedirs(os.path.join(parent, ".git"))
    os.makedirs(os.path.join(parent, "ws", "targets", "alpha"))
    os.makedirs(os.path.join(parent, "projects", "tool"))
    loose = bl.Ctx(bb=os.path.join(parent, "ws"), state_path="", now=0, run=lambda a: "",
                   cfg=config(os.path.join(parent, "ws")))
    check("a workspace with no .git of its own (a parent's does not count) has no worktrees",
          loose.bb_git is None and not bl.in_bb(os.path.join(parent, "projects", "tool"), loose))

    # Which folders are programs: handles only, never `_shared`, a name with a space or a `+`.
    programs, aliases = bl.load_programs(m.ctx(state=""))
    check("folders: `_shared`, `has space` and `Bad+Name` are not programs; a link is an alias",
          "alpha" in programs and not programs & {"_shared", "has space", "Bad+Name"}
          and aliases == {"bravo_alias": "bravo"}, repr(sorted(programs)))

    # The office's checkout: a workspace inside it is still hunted; the rest of it is office work;
    # a folder that only starts with its path is not it.
    def edits(cmd=None):
        def b(m):
            s, t0 = sid(601), NOW - 30 * MIN
            m.proc(601, t0, "claude --verbose", m.bb)
            tools = [(NOW - 9 * MIN, "Edit", {"file_path": m.bb + "/targets/alpha/notes/a.md"}),
                     (NOW - 7 * MIN, "Edit", {"file_path": m.bb + "/targets/alpha/STATUS.md"})]
            if cmd:
                tools.append((NOW - 5 * MIN, "Bash", {"command": cmd % {"repo": m.repo}}))
            m.transcript(m.bb, s, t0 + 2, tools, mtime=NOW - MIN)
        return b

    def run_in(name, repo, build_fn):
        m = Machine(os.path.join(root, name), repo=repo)
        build_fn(m)
        err = io.StringIO()
        return bl.detect(m.ctx(state=""), explain=err), err.getvalue()

    repo = os.path.join(root, "office-repo")
    doc, err = run_in(os.path.join("office-repo", "bugbounty"), repo, edits())
    check("a workspace kept inside the office's checkout is hunted, not taken for office work",
          rs(doc, "alpha") == ("SEARCH", "process", 1) and "works on the office" not in err, repr(doc["live"]))
    doc, err = run_in(os.path.join("office-repo-2", "bugbounty"), os.path.join(root, "office-repo-2"),
                      edits("cd %(repo)s && npm run dev"))
    check("control: the same session starting the office's dev server is office work",
          not doc["live"] and "works on the office" in err, repr(doc["live"]))
    doc, err = run_in("office-repo-hunts", repo, edits())
    check("a workspace whose path only starts with the checkout's is hunted",
          rs(doc, "alpha") == ("SEARCH", "process", 1), repr(doc["live"]))


def main_cases(root, m):
    print("main()")
    saved = {k: os.environ.get(k) for k in ("BB_OFFICE_CONFIG", "HOME")}
    path = os.path.join(root, "out", "live.json")
    os.makedirs(os.path.dirname(path))
    cfg_path = os.path.join(root, "out", "config.json")

    def writing_to(live_json):
        """main()'s argv for a config whose liveJson is `live_json`: the snapshot's one source."""
        with open(cfg_path, "w") as fh:
            json.dump({"workspace": m.bb, "liveJson": live_json}, fh)
        return ["--json", "--write", "--config", cfg_path]
    try:
        # A failed run replaces the file with an error and NO list.
        with open(path, "w") as fh:
            json.dump({"generated": "2026-01-01T08:00:00Z", "live": {"alpha": {"room": "SEARCH"}}}, fh)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = bl.main(writing_to(path), make_ctx=lambda: m.ctx(state="", run=lambda argv: ""))
        on_disk = json.load(open(path))
        printed = json.loads(out.getvalue())
        check("failed run: exit 1", rc == 1, repr(rc))
        check("failed run: the file says error and holds no live list",
              "error" in on_disk and "live" not in on_disk and on_disk["generated"] != "2026-01-01T08:00:00Z",
              repr(on_disk))
        check("failed run: stdout says error, no live list", "error" in printed and "live" not in printed,
              repr(printed))
        # A good run cannot write its file: still exit 0 with the snapshot, and says so.
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = bl.main(writing_to(os.path.join(root, "no-such-dir", "live.json")),
                         make_ctx=lambda: m.ctx(state=""))
        printed = json.loads(out.getvalue() or "{}")
        check("unwritable file: exit 0 and the snapshot on stdout",
              rc == 0 and "alpha" in printed.get("live", {}), repr((rc, out.getvalue()[:80])))
        check("unwritable file: write_error says why", "could not write" in printed.get("write_error", ""),
              repr(printed.get("write_error")))
        # A broken config: the failed run's snapshot goes to the liveJson it names when that key can
        # be read, else nowhere, and never to the defaults' file. A home of the test's own holds it.
        home = os.path.join(root, "home-of-main")
        os.makedirs(home)
        os.environ["HOME"] = home
        default = oc.home("~/.bugbounty-office/live.json")
        # Ctx reads the config first, so a broken one stops it before any ps runs.
        broken_ctx = lambda: bl.Ctx(state_path="", run=lambda argv: "")  # noqa: E731
        with open(path, "w") as fh:
            json.dump({"generated": "2026-01-01T09:00:00Z", "live": {"alpha": {"room": "SEARCH"}}}, fh)
        with open(cfg_path, "w") as fh:
            json.dump({"workspace": "relative/path", "liveJson": path}, fh)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = bl.main(["--json", "--write", "--config", cfg_path], make_ctx=broken_ctx)
        on_disk = json.load(open(path))
        check("broken config: exit 1, and the error replaces the snapshot at its own liveJson",
              rc == 1 and "error" in on_disk and "live" not in on_disk
              and on_disk["generated"] != "2026-01-01T09:00:00Z" and not os.path.exists(default),
              repr((rc, on_disk)))
        with open(cfg_path, "w") as fh:
            fh.write("{ not json")
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = bl.main(["--json", "--write", "--config", cfg_path], make_ctx=broken_ctx)
        check("unreadable config: exit 1, no snapshot written, the defaults' file least of all",
              rc == 1 and not os.path.exists(default) and "no snapshot written" in err.getvalue(),
              repr((rc, err.getvalue())))
        # A relative --config is read from the shell's folder, and handed on absolute.
        here = os.getcwd()
        os.chdir(os.path.dirname(cfg_path))
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                bl.main(["--json", "--config", os.path.basename(cfg_path)], make_ctx=lambda: m.ctx(state=""))
        finally:
            os.chdir(here)
        handed = os.environ.get("BB_OFFICE_CONFIG") or ""
        check("a relative --config is handed on as an absolute BB_OFFICE_CONFIG",
              os.path.isabs(handed) and os.path.realpath(handed) == os.path.realpath(cfg_path), handed)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def config_cases(root):
    """The office (bb-config.ts) refuses these same files with these same words: its test holds the
    same list (REFUSED), less the two regular-expression rules only Python can check."""
    print("config")
    d = oc.parse(None)
    check("defaults: default permission mode, a prompt with {handle} and {targetsDir}, the kit detector",
          d["launch"]["permissionMode"] == "default" and "{handle}" in d["launch"]["prompt"]
          and "{targetsDir}" in d["launch"]["prompt"]
          and d["detector"]["command"][1] == os.path.join(oc.REPO, "bugbounty", "live.py")
          and d["file"] is None)
    check("defaults: no agent types and no prompt patterns of anyone's own workspace",
          d["agents"] == {} and d["programPatterns"] == [], repr((d["agents"], d["programPatterns"])))
    check("defaults: SEARCH and the dormitory are rooms, closest to money first",
          oc.room_order(d) == ["NEEDS MORE INFO", "REPORTS", "VERIFY", "SEARCH"]
          and d["rooms"]["DORMITORY"] == "dormitory", repr(d["rooms"]))
    check("defaults: no request log", d["requestLog"] is None, repr(d["requestLog"]))
    refused = [
        ({"workspace": "relative/path"}, "workspace must be an absolute path or start with ~/"),
        ({"targetsDir": "../elsewhere"}, "targetsDir may not leave the workspace"),
        ({"targetsDir": "/abs"}, "targetsDir must be a folder inside the workspace"),
        ({"targetsDir": "tar\x1bgets"}, "targetsDir holds a control character"),
        ({"launch": {"prompt": "no placeholder here"}}, "launch.prompt must contain {handle}"),
        ({"launch": {"prompt": "--dangerously-skip-permissions {handle}"}}, "launch.prompt may not start with -"),
        ({"launch": {"prompt": "hunt {handle}\x1b]0;x\x07"}}, "launch.prompt holds a control character"),
        ({"launch": {"permissionMode": "default; rm -rf ~"}},
         "launch.permissionMode must be a Claude Code permission mode"),
        ({"launch": {"model": "--help"}}, "launch.model must be one plain word"),
        ({"launch": {"terminal": "yes"}}, "launch.terminal must be true or false"),
        ({"launch": {"permisionMode": "plan"}}, "launch.permisionMode is not a setting"),
        ({"detector": {"command": []}}, "detector.command must be a list of words"),
        ({"rooms": {"REPORTS": "mail-room"}}, "rooms must name SEARCH"),
        ({"rooms": {"SEARCH": "workspace", "DORMITORY": "lobby"}}, 'rooms["DORMITORY"] must be "dormitory"'),
        ({"rooms": {"SEARCH": "Not An Id"}}, 'rooms["SEARCH"] must be the id of a room on the plan'),
        ({"agents": {"reviewer": "NOWHERE"}},
         'agents["reviewer"] names NOWHERE, which is not one of the rooms'),
        ({"requestLog": "../requests.jsonl"}, "requestLog may not leave the program folder"),
        ({"requestLog": "/var/log/requests.jsonl"}, "requestLog must be a file inside each program folder"),
        ({"stats": {"aliases": {"my folder": "x"}}}, 'stats.aliases["my folder"] is not a valid folder name'),
        ({"stats": {"aliases": {"x": "not a handle"}}}, 'stats.aliases["x"] must be a program handle'),
        ({"stats": {"aliases": ["x"]}}, "stats.aliases must be an object"),
        ({"programPatterns": "audit (.+)"}, "programPatterns must be a list of regular expressions"),
        ({"workspaces": "/srv"}, "workspaces is not a setting"),
        ([], "must hold one JSON object"),
        ({"programPatterns": ["audit ([a-z"]}, "programPatterns[0] is not a Python regular expression"),
        ({"programPatterns": ["audit [a-z]+"]}, "programPatterns[0] has no group for the handle"),
    ]
    where = "/srv/office/config.json"
    for data, words in refused:
        try:
            oc.parse(json.dumps(data), where)
            ok, msg = False, "accepted"
        except oc.ConfigError as e:
            msg = str(e)
            # The whole rule, not the key alone: another rule's message about the same key must fail.
            ok = msg.startswith(where) and words in msg
        check("refused: %s" % words, ok, msg)
    try:
        oc.parse("{" + " " * (oc.MAX_BYTES + 1) + "}", where)
        msg = "accepted"
    except oc.ConfigError as e:
        msg = str(e)
    check("refused: a file over 256 KB", msg == "%s is too big to be the office config" % where, msg)
    path = os.path.join(root, "config.json")
    with open(path, "w") as fh:
        json.dump({"_comment": "notes are allowed", "workspace": "~/hunts", "launch": {"terminal": False}}, fh)
    got = oc.load(path)
    check("a file merges over the defaults, ~ is the home folder",
          got["workspace"] == os.path.join(os.path.expanduser("~"), "hunts") and got["launch"]["terminal"] is False
          and got["launch"]["permissionMode"] == "default" and got["file"] == path, repr(got["launch"]))
    big = os.path.join(root, "big.json")
    with open(big, "w") as fh:
        fh.write("{" + " " * (oc.MAX_BYTES + 1) + "}")
    for name, call, words in (
            ("a named file that is not there", lambda: oc.load(os.path.join(root, "missing.json")), "not there"),
            ("a file over 256 KB on disk", lambda: oc.load(big), "is too big to be the office config"),
            ("a relative $BB_OFFICE_CONFIG", lambda: oc.load(env={"BB_OFFICE_CONFIG": "office.json"}),
             "BB_OFFICE_CONFIG must be an absolute path or start with ~/ (got office.json)")):
        try:
            call()
            msg = "accepted"
        except oc.ConfigError as e:
            msg = str(e)
        check("refused: %s" % name, words in msg, msg)
    check("$BB_OFFICE_CONFIG may start with ~/",
          oc.config_file({"BB_OFFICE_CONFIG": "~/office.json"})[0]
          == os.path.join(os.path.expanduser("~"), "office.json"))


def main():
    for k in ("OFFICE_LIVE_IGNORE", "OFFICE_LIVE_STATE", "BB_OFFICE_CONFIG"):
        os.environ.pop(k, None)
    root = tempfile.mkdtemp(prefix="live-selftest.")
    try:
        units()
        config_cases(root)
        m = scenario(root)
        review(root)
        main_cases(root, m)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if FAILS:
        print("%sFAIL%s %d check(s): %s" % (R, X, len(FAILS), ", ".join(FAILS)))
        return 1
    print("%sOK%s every check passed" % (G, X))
    return 0


if __name__ == "__main__":
    sys.exit(main())

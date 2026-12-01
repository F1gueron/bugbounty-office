#!/usr/bin/env python3
"""Which programs are being hunted RIGHT NOW: the wake-up signal for the office's figures.

    python3 bugbounty/live.py             # one line per live program
    python3 bugbounty/live.py --json      # the snapshot the office reads, on stdout
    python3 bugbounty/live.py --write     # also write it atomically to the config's liveJson
    python3 bugbounty/live.py --explain   # why each claude process is awake or not, on stderr
    python3 bugbounty/live.py --config FILE --json   # another office config

    The workspace, the targets folder and the snapshot file all come from the office config
    (office_config.py): $BB_OFFICE_CONFIG, else ~/.config/bugbounty-office/config.json, else the
    defaults. The office runs this with the config it read itself, so both see one workspace.

    { "generated": ISO,
      "live": { "<handle>": { "room", "since", "source": "process"|"traffic",
                              "session"?, "pid"?, "sessions" } },
      "idle": { "<handle>": { "pid", "session"?, "idle_s", "sessions" } } }

    A run that fails exits 1 with { "generated", "error" } and NO "live", on stdout (--json) and
    in the file (--write): a reader that needs the list must see there is none, never an old
    one kept as if it were current, nor an empty one that reads as "nobody is hunting".

Every folder in the workspace's targets folder is one figure asleep in the office's dormitory.
It gets up only while a REAL Claude Code session is hunting that program, and it stands in the
room of what that session is doing. The office config (office_config.py, the same file the
office reads) says which room each kind of work uses: `agents` maps a Claude Code agent type to a
room, and a session with no such agent running is in SEARCH.

`idle` lists the sessions that are still open on a program but quiet for longer than AWAKE_S
(waiting on a captcha, a question, a permission): their figure sleeps, yet a second hunt on that
program would be two hunts on one program. The office's Hack guard lifts AWAKE_S (the ONE idle
cut-off, read at call time) to see them in `live`.

WHY PROCESS-FIRST. A file-only detector fails against a real disk: sessions keep getting writes
after they stop, a parent waits silently for an hour while its subagents work, workflow agents
never mark themselves finished, and worktrees write their transcripts somewhere else. So ALIVE
comes from `ps`, and the files only say WHICH program and WHICH room.

THE ALGORITHM
  1. ps -> claude processes: argv0 `claude` (also the desktop app's bundled `.../MacOS/claude`), or
     node running a script that ends in `/claude` or `claude-code`. Kept only when their cwd
     (lsof) is the workspace, under it, or in a git worktree of it: a linked worktree (its `.git`
     a file) whose common git folder is the workspace's, as session runners that give each
     session its own worktree make them. A folder that merely shares the workspace's name is not.
  2. Session of each process, most exact first: Claude Code's own registry
     ~/.claude/sessions/<pid>.json, trusted only when its procStart equals the ps start (a reused
     pid must not inherit a dead session); `--session-id X` / `--resume X` in argv; else the
     transcript whose FIRST timestamped record falls in [start - 5 s, start + 180 s]. A process
     alone in its window takes the nearest one. Processes started close together take a pairing
     only when the evidence leaves exactly one (the only complete one, or the only one that
     agrees with their argv programs); otherwise none, because a wrong pairing shows one hunt's
     room, and its session, on another hunt's figure.
  3. Program: the pattern of the office's own launch prompt (so a hunt the Hack button started
     is always found), then the config's programPatterns, each searched in the prompt as ps
     prints it. No other pattern: a convention of your own goes in programPatterns. Else the
     program that dominates the `<targets>/<p>/` references in the tool inputs of the last 15 min
     (RECENT_S), else in those of the last 60 min (Edit/Write file_path 3, Agent prompt 2,
     anything else 1; share >= 0.6 and weight >= 3). The last minutes come first because a
     session that moves between programs shows the one it works on now: over a whole hour such a
     session can give no program 0.6, and then nobody gets up, or give it to the program it
     left. The session's subagents are included because the parent is silent while they work,
     and a program counts only if the session did more than read it: an Edit/Write/Agent on it,
     a Bash command that writes into it (redirection, tee, sed -i, mkdir, mv/cp destination,
     Python open for writing: weight 3 like an Edit), or a line in its request log, in that hour.
     Once found it is sticky (state file), so a quiet stretch keeps the program. It is dropped
     when the session has visibly moved on: 3+ tool uses in the last hour, none on it, no
     request for it in that hour, and no reference to it for 2 h. A session that is merely quiet
     keeps it, so the Hack guard still sees it.
  4. Room: the latest-started RUNNING subagent of a type in `agents`. Running = its jsonl written
     within 30 min AND no end recorded: no `finished` in its meta (or `finished` but its jsonl
     written > 2 s after the meta: revived by SendMessage), and no `result` for its id in its
     workflow's journal.jsonl. Agents of other types (general-purpose helpers and the like) do
     not move the figure: it stays in the main thread's room, which is the `--agent <type>` of
     argv when `agents` maps it, else SEARCH.
  5. Awake = process alive AND some activity within 45 min (AWAKE_S): the process start, the
     transcript, its subagent files; its background task outputs
     (/private/tmp/claude-<uid>/<project>/<sid>/tasks/*.output) while its own last write is under
     3 h old, so a forgotten server or poller cannot keep it up for ever; and the program's
     request log, credited to ONE process per program, the one with the latest writes of its
     own, because a log line does not say which session wrote it. The process start
     counts so the Hack button wakes a figure at once, before the transcript file exists.
  6. Traffic: the request log is optional. If your setup logs each outgoing request to a file in
     each program folder (one JSON object per line, its time in "ts") and the config's
     `requestLog` names that file (a path inside the program folder), then when some claude
     process in the workspace is awake by its own writes but explains nothing (no program), 2+
     lines of a program from the last 10 min wake it (room SEARCH, source traffic). Traffic wakes
     nothing while every process is explained, ignored or on the office; a line that carries a
     session id ("sid"/"session_id") of such a session is dropped. Without `requestLog` (the
     default) there is no request log, and neither this nor step 3 or 5 reads one.
  7. Ignored: the sessions in OFFICE_LIVE_IGNORE (comma list), and any session where at least
     OFFICE_SHARE (a fifth) of the last hour's tool uses, its subagents' included, touch the
     office itself (`office_markers`, `touches_office`): building the office reads the targets
     folder all day and is not a hunt. A share, never one match: a hunt that runs the kit's
     exporter or looks at the office now and then is still a hunt, and on one match two such
     tool uses among hundreds put a real hunt to bed. The office's checkout counts only as a
     whole path (`<repo>-hunts` is another folder), and never inside the workspace, so a
     workspace kept inside the checkout is still hunted.
  8. One entry per program. `sessions` counts its awake processes: two is the double hunt the
     office flags. The room shown is the one listed first in the config's `rooms`, which lists
     the rooms closest to money first.
  `since` is when the figure entered its room: the running agent's start, else the later of the
  process start and the end of its last room agent; for traffic, the first request of the window.

TRAPS (each one produced a wrong answer while the detector was built or reviewed)
  - ps prints argv newlines as \\012, so `audit <p>\\n\\nthen ...` stays on one line and a handle
    pattern must stop at the backslash. And it pads lstart to 28 columns: argv begins after a
    run of spaces, not one. Reading one space made argv0 "" for every process, and the registry
    (which finds its pids whatever their argv) hid it.
  - ps lstart is LOCAL time in the C locale's words; ps runs with LC_ALL=C and is parsed by hand.
    The registry's procStart is the same instant printed in UTC.
  - An exe path can contain spaces (the desktop app lives under "Application Support"): argv0 is
    a space-joined prefix, never just the first word, and "the first word exists" proves nothing
    (see exe_words).
  - ps joins argv words with spaces, so a prompt's words look like flags. A prompt saying
    `curl -v` made a hunt "not a session" (-v is --version), and
    `--add-dir a b --agent reviewer` lost the agent. Flags are read only before the first
    word that is not one.
  - A node process is not claude because a path says "claude": a dev server a session started
    runs from /private/tmp/claude-<uid>/... Only the SCRIPT path counts.
  - A finished agent's jsonl gets its last write within a tenth of a second of its meta, so
    "jsonl newer than meta by > 2 s" safely means revived.
  - Workflow agents never get `finished` in their meta; their end is a `result` record in the
    workflow's journal.jsonl, under the id of their agent-<id>.jsonl.
  - The parent's tool_result for an Agent call says nothing about the agent's end: agents run
    in the background and keep writing long after it.
  - A live subagent can be silent far longer than one 10-min Bash call: subagent Bash calls of
    over an hour happen. That is why a running agent's freshness stays at 30 min although a
    killed one (no `finished`) keeps its room as long.
  - The transcript FILE is created lazily (minutes after launch when the session waits for its
    first prompt). Its first timestamped record is stamped at launch only when something happens
    then: the SessionStart hook's record, when the user's or the workspace's settings run one, or
    the prompt, when it came in argv, as the Hack button gives it. Otherwise it is the first
    prompt typed, and a session that waits longer than 180 s for it is paired only by the
    registry or by --session-id/--resume. That is why the window works for launches, and why the
    process start alone must count as activity.

PRIVACY. Transcripts are the user's private logs. This reads structure only: record types,
timestamps, tool names, meta.json fields, journal `type`/`agentId` fields and the program names
inside tool inputs. It never copies or prints message text, and it makes zero requests to any
target.
"""
import argparse
import calendar
import json
import os
import re
import subprocess
import sys
import tempfile
import time

# The office loads this file by path with `python3 -I`, which puts no folder on sys.path, so the
# kit's own folder goes on it here for office_config.
HERE = os.path.dirname(os.path.abspath(__file__))
# No bytecode cache beside the kit: it holds this computer's paths, in a folder meant to be shared.
sys.dont_write_bytecode = True
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import office_config  # noqa: E402

HOME = os.path.expanduser("~")

# The ONE idle cut-off. detect() reads it at call time, so a caller that must also see quiet
# sessions (the office's Hack guard) can lift it; no other rule may depend on idleness alone.
AWAKE_S = 45 * 60
AGENT_FRESH_S = 30 * 60
PROGRAM_WINDOW_S = 60 * 60
# The window checked FIRST for the program: what the session works on now (docstring, step 3).
RECENT_S = 15 * 60
# The share of the last hour's tool uses that must touch the office before a session counts as
# office work. One match is not enough: hunts look at the office too (docstring, step 7).
OFFICE_SHARE = 0.2
TRAFFIC_S = 10 * 60
TRAFFIC_MIN_LINES = 2
TASK_GRACE_S = 3 * 3600
STICKY_STALE_S = 2 * 3600
STICKY_BUSY_USES = 3
REVIVED_GAP_S = 2.0
MATCH_BEFORE_S = 5
MATCH_AFTER_S = 180
MATCH_MAX_PROCS = 4
TAIL_BYTES = 512 * 1024
AGENT_TAIL_BYTES = 256 * 1024
MAX_AGENT_TAILS = 12
HEAD_LINES = 60
STATE_KEEP_S = 14 * 86400
# Per command. ps and lsof answer in well under a second; two of these plus the interpreter must
# stay under the office's own 20 s limits, or it reports its timeout instead of this reason.
RUN_TIMEOUT_S = 5

PS = "/bin/ps" if os.path.exists("/bin/ps") else "ps"
LSOF = "/usr/sbin/lsof" if os.path.exists("/usr/sbin/lsof") else "lsof"

UUID_RX = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
# ps pads the lstart column to 28 characters, so argv starts after a RUN of spaces; reading one
# space left argv0 as "" and no process was claude by argv (the registry hid it).
PS_ROW = re.compile(r"^\s*(\d+)\s+([A-Z][a-z]{2})\s+([A-Z][a-z]{2})\s+(\d{1,2})\s+"
                    r"(\d{1,2}):(\d{2}):(\d{2})\s+(\d{4})\s+(\S.*)$")
LSTART = re.compile(r"^\s*(?:[A-Z][a-z]{2}\s+)?([A-Z][a-z]{2})\s+(\d{1,2})\s+"
                    r"(\d{1,2}):(\d{2}):(\d{2})\s+(\d{4})\s*$")
ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(\.\d+)?(Z|[+-]\d{2}:?\d{2})?$")
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
# A program's name in the targets folder. The program patterns of the config (office_config) find
# it in a prompt; these find `<targets>/<p>` in what a session's tools touched.
NAME = r"([A-Za-z0-9_.-]+)"
# A character a path name can go on with: a folder that only starts like another is not it.
PATH_GOES_ON = r"(?![A-Za-z0-9_.~-])"


def target_ref(targets_dir):
    """`<targets>/<p>` anywhere in a tool input."""
    return re.compile(re.escape(targets_dir) + "/" + NAME)


def bash_write_rx(targets_dir):
    """A Bash command that WRITES into <targets>/<p>. Sessions in some permission setups write their
    notes with Bash (heredocs, sed, tee) instead of Edit/Write. A redirection, tee, sed -i, mkdir or
    touch aimed at <targets>/<p>, an mv/cp/rsync whose LAST argument is there, or a Python
    open(..., "w"/"a"/"x") on it counts like an Edit."""
    t = re.escape(targets_dir) + "/"
    return re.compile(
        r"(?:>>?\s*|\b(?:tee(?:\s+-a)?|sed\s+-i\S*(?:\s+(?:''|\"\"))?|mkdir(?:\s+-p)?|touch)\s+[^|;&<>\n]*?)"
        r"[\"']?[^\s\"'|;&<>]*" + t + NAME +
        r"|\b(?:mv|cp|rsync|install)\s[^|;&<>\n]*?[\"']?[^\s\"'|;&<>]*" + t + NAME +
        r"[^\s\"'|;&<>]*[\"']?\s*(?:$|[|;&\n])"
        r"|open\(\s*[^)\n]*?" + t + NAME + r"[^)\n]*?,\s*[\"'][wax]")


def office_markers(cfg):
    """What only work on the office itself touches, besides its checkout (`repo_rx`): the kit's
    tools, the files the office keeps and its dev server. A hunt never does, and working on the
    office reads the targets folder for hours, which must not wake anybody."""
    marks = {"bugbounty/live.py", "bugbounty/export.py", "bugbounty/gen_dorm.py",
             ".bugbounty-office", "127.0.0.1:4500", "localhost:4500"}
    for key in ("targetsJson", "liveJson"):
        path = cfg[key]
        marks.add(path)
        if path.startswith(HOME + "/"):
            marks.add("~" + path[len(HOME):])
    return tuple(sorted(marks))


def whole_path_rx(paths):
    """Any of these paths, as a whole path: followed by `/` or by a character no name goes on with."""
    alts = sorted({p for p in paths if p}, key=len, reverse=True)
    return re.compile("(?:%s)%s" % ("|".join(re.escape(p) for p in alts), PATH_GOES_ON)) if alts else None


def touches_office(ctx, s):
    """Whether a tool input string is office work: a marker, or the office's checkout as a whole
    path. A path inside the workspace never is: the example workspace, or any other kept inside
    the checkout, is where hunts run, and `<repo>/<workspace>/targets/<p>` is a hunt's own file."""
    if any(mk in s for mk in ctx.markers):
        return True
    if not any(r in s for r in ctx.repo_roots):
        return False
    if ctx.inner_ws_rx is not None:
        s = ctx.inner_ws_rx.sub("\0", s)
    return ctx.repo_rx.search(s) is not None


def git_common_dir(path, cache=None, walk=True):
    """The real path of the git folder shared by the checkout that holds `path`, or None outside
    one. The nearest `.git` going up decides (only `path`'s own with walk=False): a folder is a
    main checkout's own; a file (`gitdir: X`) is a linked worktree's, whose X names the shared
    folder in its `commondir`."""
    key = (path, walk)
    if cache is not None and key in cache:
        return cache[key]
    found, d = None, path
    for _ in range(64 if walk else 1):
        g = os.path.join(d, ".git")
        if os.path.isdir(g):
            found = os.path.realpath(g)
            break
        if os.path.isfile(g):
            found = linked_common_dir(d, g)
            break
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    if cache is not None:
        cache[key] = found
    return found


def linked_common_dir(top, dot_git):
    """The shared git folder a worktree's `.git` file points to through its git folder's
    `commondir`, or None when the file says anything else."""
    try:
        with open(dot_git, encoding="utf-8", errors="replace") as fh:
            first = fh.read(4096).strip().split("\n", 1)[0]
        m = re.match(r"gitdir:\s*(.+?)\s*$", first)
        if not m:
            return None
        gitdir = os.path.join(top, m.group(1))
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8", errors="replace") as fh:
            common = fh.read(4096).strip()
    except OSError:
        return None
    return os.path.realpath(os.path.join(gitdir, common)) if common else None


RESULT_RX = re.compile(rb'"type"\s*:\s*"result"')

# Flags whose next word is their value, so the walk over argv does not mistake it for the prompt.
VALUE_FLAGS = {
    "--model", "--effort", "--permission-mode", "--agent", "--fallback-model", "--settings",
    "--append-system-prompt", "--system-prompt", "--append-system-prompt-file",
    "--system-prompt-file", "--output-format", "--input-format", "--max-turns",
    "--setting-sources", "--agents", "--plugin-dir", "--name", "-n", "--max-budget-usd",
    "--json-schema", "--debug-file", "--worktree", "--advisor",
}
# Flags that take every value up to the next flag (commander's `<values...>`), as Claude Code 2.1
# declares them. Read as one value, `--add-dir a b --agent reviewer` lost the agent.
VARIADIC_FLAGS = {
    "--add-dir", "--allowedTools", "--allowed-tools", "--disallowedTools", "--disallowed-tools",
    "--allow-tools", "--disallow-tools", "--betas", "--mcp-config", "--tools", "--file",
    "--channels", "--dangerously-load-development-channels",
}
UUID_FLAGS = {"--session-id", "--resume", "-r"}
BOOL_FLAGS = {
    "--dangerously-skip-permissions", "--allow-dangerously-skip-permissions", "--verbose",
    "--print", "-p", "--continue", "-c", "--debug", "-d", "--ide", "--strict-mcp-config",
    "--chrome", "--no-chrome", "--fork-session", "--include-partial-messages",
    "--replay-user-messages",
}
KNOWN_FLAGS = VALUE_FLAGS | VARIADIC_FLAGS | UUID_FLAGS | BOOL_FLAGS
# Claude binaries that are not sessions: the Chrome bridge, and the long-lived servers when they
# are the whole argv. Other subcommands are left in: they have no transcript and no program, so
# they fall out anyway, while a prompt that happens to start with "update ..." must stay a session.
NOT_SESSION_FLAGS = {"--chrome-native-host", "--version", "-v", "-V", "--help", "-h"}
SERVER_SUBCOMMANDS = {"mcp", "daemon"}
WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
AGENT_TOOLS = ("Agent", "Task")


def run_cmd(argv):
    """stdout of a local command, None when it cannot run or does not answer in RUN_TIMEOUT_S.
    LC_ALL=C pins ps's date words."""
    env = dict(os.environ, LC_ALL="C", LANG="C")
    try:
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                           timeout=RUN_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace")


def state_file(live_json):
    """Where stickiness is kept: beside the snapshot, named after it (live.json -> live-state.json)."""
    root, ext = os.path.splitext(live_json)
    return root + "-state" + (ext or ".json")


def claude_tmp():
    """Where Claude Code keeps its background tasks' output: /private/tmp on macOS, /tmp elsewhere."""
    root = "/private/tmp" if os.path.isdir("/private/tmp") else "/tmp"
    return os.path.join(root, "claude-%d" % os.getuid())


class Ctx(object):
    """Every root, clock, command and setting the detector touches, so the selftest can swap them
    all. `cfg` is the office config (office_config.load()); the workspace is `bb`, else the
    config's. `repo` is the office's checkout, this one by default."""

    def __init__(self, bb=None, projects=None, registry=None, tmp_root=None,
                 state_path=None, now=None, run=None, isfile=None, ignore=None, cfg=None,
                 markers=None, repo=None):
        self.cfg = cfg if cfg is not None else office_config.load()
        self.bb = (bb or self.cfg["workspace"]).rstrip("/")
        self.bb_roots = {self.bb, os.path.realpath(self.bb)}
        # The workspace's shared git folder, when the workspace itself is a git checkout (its
        # own .git, never a parent's: a home folder kept in git would make every folder in it
        # "a worktree of the workspace"). A session in another worktree of it is in it (in_bb).
        self.git_cache = {}
        self.bb_git = git_common_dir(self.bb, self.git_cache, walk=False)
        self.targets_dir = self.cfg["targetsDir"].rstrip("/")
        self.targets_root = os.path.join(self.bb, self.targets_dir)
        self.target_ref = target_ref(self.targets_dir)
        self.bash_write_rx = bash_write_rx(self.targets_dir)
        # The request log's path inside each program folder, or None: the config has none.
        self.request_log = self.cfg.get("requestLog")
        self.patterns = office_config.program_patterns(self.cfg)
        self.agents = dict(self.cfg["agents"])
        self.main_room = office_config.MAIN_ROOM
        # Closest to money first, as the config lists its rooms: when two sessions share a
        # program, the figure shows the one that pays.
        self.order = office_config.room_order(self.cfg)
        self.markers = tuple(markers) if markers is not None else office_markers(self.cfg)
        repo = (repo or office_config.REPO).rstrip("/") or "/"
        self.repo_roots = {repo, os.path.realpath(repo)}
        self.repo_rx = whole_path_rx(self.repo_roots)
        # The workspace's paths when it lies inside the checkout (or is it): masked before the
        # checkout is looked for, so a hunt's own files never read as office work.
        inner = {b for b in self.bb_roots for r in self.repo_roots if b == r or b.startswith(r + "/")}
        self.inner_ws_rx = whole_path_rx(inner)
        self.projects = projects or os.path.join(HOME, ".claude", "projects")
        self.registry = registry or os.path.join(HOME, ".claude", "sessions")
        self.tmp_root = tmp_root or claude_tmp()
        if state_path is None:
            state_path = os.environ.get("OFFICE_LIVE_STATE") or state_file(self.cfg["liveJson"])
        self.state_path = os.path.expanduser(state_path) if state_path else ""
        self.now = time.time() if now is None else float(now)
        self.run = run or run_cmd
        self.isfile = isfile or os.path.isfile
        ign = set(x.strip() for x in os.environ.get("OFFICE_LIVE_IGNORE", "").split(",") if x.strip())
        ign.update(ignore or ())
        self.ignore = ign
        self.tails = {}
        self.heads = {}
        self.journals = {}


class Proc(object):
    def __init__(self, pid, start, rest):
        self.pid, self.start, self.rest = pid, start, rest
        self.cwd = None
        self.agent, self.sid_flag = parse_flags(rest)
        self.sid = None
        self.how = None
        self.tpath = None


# ---------------------------------------------------------------- small readers

def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def parse_iso(s):
    """ISO 8601 -> epoch. Hand-made: Python 3.9 (macOS's /usr/bin/python3) refuses a trailing Z."""
    if not isinstance(s, str):
        return None
    m = ISO.match(s.strip())
    if not m:
        return None
    t = calendar.timegm(tuple(int(m.group(i)) for i in range(1, 7)) + (0, 0, 0))
    if m.group(7):
        t += float(m.group(7))
    tz = m.group(8)
    if tz and tz != "Z":
        sign = 1 if tz[0] == "+" else -1
        t -= sign * (int(tz[1:3]) * 3600 + int(tz[-2:]) * 60)
    return t


def parse_lstart(s, utc=False):
    """'Tue Feb  3 12:00:00 2026' -> epoch; ps prints it local, the registry in UTC."""
    m = LSTART.match(s or "")
    if not m or m.group(1) not in MONTHS:
        return None
    tup = (int(m.group(6)), MONTHS[m.group(1)], int(m.group(2)), int(m.group(3)), int(m.group(4)),
           int(m.group(5)), 0, 0, -1)
    return float(calendar.timegm(tup[:8] + (0,)) if utc else time.mktime(tup))


def mtime(path):
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


def read_json(path):
    try:
        with open(path, "rb") as fh:
            return json.loads(fh.read(1 << 20))
    except (OSError, ValueError):
        return None


def tail(ctx, path, nbytes):
    """The last nbytes of a file, starting at a whole line. Cached for the run."""
    key = (path, nbytes)
    if key not in ctx.tails:
        data = b""
        try:
            with open(path, "rb") as fh:
                fh.seek(0, 2)
                size = fh.tell()
                start = max(0, size - nbytes)
                fh.seek(start)
                data = fh.read()
            if start > 0:
                nl = data.find(b"\n")
                data = data[nl + 1:] if nl >= 0 else b""
        except OSError:
            data = b""
        ctx.tails[key] = data
    return ctx.tails[key]


def first_ts(ctx, path):
    """Timestamp of the first record that has one: the SessionStart hook's, written at launch, when
    a hook runs; else the first prompt's, written at launch only when the prompt came in argv.
    Line by line, because the head's metadata lines can carry a large pasted prompt."""
    if path not in ctx.heads:
        found = None
        try:
            with open(path, "rb") as fh:
                for i, line in enumerate(fh):
                    if i >= HEAD_LINES:
                        break
                    if b'"timestamp"' not in line:
                        continue
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    t = parse_iso(r.get("timestamp")) if isinstance(r, dict) else None
                    if t is not None:
                        found = t
                        break
        except OSError:
            pass
        ctx.heads[path] = found
    return ctx.heads[path]


def atomic_write(path, text):
    """Temp file + rename in the same folder: the office may read the file mid-write."""
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".live.", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def encode_dir(cwd):
    """Claude Code's project folder name for a cwd: every non-alphanumeric becomes '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


# ---------------------------------------------------------------- programs

def load_programs(ctx):
    """Real folders of the targets folder named by a handle (office_config.is_program), and symlink
    aliases -> real name. Raises when there is none: a wrong workspace, a moved one, or an office
    started without access to it leaves no programs, and "nobody is hunting" would then be a lie
    that the office (and the Hack guard, which would let a second hunt through) cannot tell apart."""
    root = ctx.targets_root
    programs, aliases, links = set(), {}, []
    try:
        names = os.listdir(root)
    except OSError as e:
        raise RuntimeError("cannot list %s (%s), so no program can be told live or asleep"
                           % (root, e.strerror or e))
    for n in names:
        if not office_config.is_program(n):
            continue  # not a handle, so not a program (export.py skips it too)
        p = os.path.join(root, n)
        if os.path.islink(p):
            links.append(n)
        elif os.path.isdir(p):
            programs.add(n)
    for n in links:
        real = os.path.basename(os.path.realpath(os.path.join(root, n)))
        if real in programs:
            aliases[n] = real
    if not programs:
        raise RuntimeError("%s holds no program folder, so no program can be told live or asleep" % root)
    return programs, aliases


def resolve(name, programs, aliases):
    name = (name or "").rstrip(".")
    if name in programs:
        return name
    return aliases.get(name)


def argv_program(rest, programs, aliases, patterns):
    """The program a session's prompt names, by the config's patterns: each is searched in the
    prompt as ps prints it (the words after the flags, joined by single spaces), its `handle`
    group (else its first group) the program. An anchored pattern (^) matches only where the
    prompt starts: "audit <p>" in prose names no hunt."""
    prompt = " ".join(split_args(rest)[1])
    for rx in patterns:
        m = rx.search(prompt)
        if not m:
            continue
        h = resolve(m.group("handle") if "handle" in rx.groupindex else m.group(1), programs, aliases)
        if h:
            return h
    return None


def dominant(weights, strong=None):
    """The program of a session's recent tool inputs, only when it clearly dominates and, when
    `strong` is given, only one the session did more than read (see detect's program_of)."""
    total = sum(weights.values())
    if not total:
        return None
    h = max(sorted(weights), key=lambda k: weights[k])
    w = weights[h]
    if w < 3 or w / float(total) < 0.6:
        return None
    if strong is not None and h not in strong:
        return None
    return h


# ---------------------------------------------------------------- processes

def parse_ps(text):
    rows = []
    for line in (text or "").splitlines():
        m = PS_ROW.match(line)
        if not m or m.group(3) not in MONTHS:
            continue
        tup = (int(m.group(8)), MONTHS[m.group(3)], int(m.group(4)), int(m.group(5)),
               int(m.group(6)), int(m.group(7)), 0, 0, -1)
        rows.append((int(m.group(1)), time.mktime(tup), m.group(9)))
    return rows


def exe_words(toks, isfile):
    """How many space-separated words form argv0. A path may contain spaces, and its first word
    can exist on its own: an empty file named ~/Library/Application, should there be one, makes
    the desktop app's ".../Application Support/.../MacOS/claude" look like a program called
    "Application". So an existing file with a claude/node name wins, then the first
    existing file, then the first claude/node-looking prefix (a binary deleted by an update)."""
    ks = []
    for k in range(1, min(len(toks), 24) + 1):
        exe = " ".join(toks[:k])
        if k > 1 and (not toks[0].startswith("/") or " /" in exe or " -" in exe):
            break  # past the executable: a second path or a flag is already an argument
        ks.append(k)

    def known(k):
        exe = " ".join(toks[:k])
        base = os.path.basename(exe)
        return (base in ("claude", "bun") or re.match(r"^node\d*$", base) is not None
                or "/claude/versions/" in exe)

    for k in ks:
        if known(k) and isfile(" ".join(toks[:k])):
            return k
    for k in ks:
        if isfile(" ".join(toks[:k])):
            return k
    for k in ks:
        if known(k):
            return k
    return 1


def split_args(rest):
    """(flags, prompt words) of the argv after the claude executable. Flags are read only up to
    the first word that is not one: that word starts the prompt, and ps joins the prompt's words
    with the same spaces as the flags, so a prompt that says `curl -v` or `--agent` in passing
    must change nothing (it once made a hunt "not a session")."""
    toks = [t for t in (rest or "").split(" ") if t]
    flags = {}
    i = 0
    while i < len(toks):
        t = toks[i]
        if t == "--":
            i += 1
            break
        if not t.startswith("-") or t == "-":
            break
        name, eq, val = t.partition("=")
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if eq:
            flags[name] = val
            i += 1
        elif name in UUID_FLAGS:
            if nxt is not None and UUID_RX.match(nxt):
                flags[name] = nxt
                i += 2
            else:
                flags[name] = True
                i += 1
        elif name in VARIADIC_FLAGS and nxt is not None:
            # Up to the next known flag. With none left, one value: launchers write the prompt
            # last, and ps cannot show where one argv word ends and the next begins.
            end = next((k for k in range(i + 1, len(toks)) if toks[k].partition("=")[0] in KNOWN_FLAGS),
                       None)
            end = end if end is not None else i + 2
            flags[name] = toks[i + 1:end]
            i = end
        elif name in VALUE_FLAGS and nxt is not None:
            flags[name] = nxt
            i += 2
        elif (name not in KNOWN_FLAGS and nxt is not None and not nxt.startswith("-")
              and i + 2 < len(toks) and toks[i + 2].startswith("-")):
            flags[name] = nxt
            i += 2  # an unknown flag that looks like it takes a value
        else:
            flags[name] = True
            i += 1
    return flags, toks[i:]


def claude_rest(args, isfile):
    """argv after the claude executable, or None when the process is not a claude session."""
    toks = (args or "").split(" ")
    k = exe_words(toks, isfile)
    exe = " ".join(toks[:k])
    base = os.path.basename(exe)
    rest = None
    if base == "claude" or "/claude/versions/" in exe:
        rest = toks[k:]
    elif base == "bun" or re.match(r"^node\d*$", base):
        more = toks[k:]
        i = 0
        while i < len(more) and more[i].startswith("-"):
            i += 1
        if i < len(more):
            script = more[i]
            # Only the SCRIPT counts: a dev server started by a session runs from /private/tmp/claude-<uid>.
            if (script.endswith("/claude") or script.endswith("claude-code")
                    or "/@anthropic-ai/claude-code/" in script):
                rest = more[i + 1:]
    if rest is None:
        return None
    rest = " ".join(rest)
    flags, prompt = split_args(rest)
    if any(f in NOT_SESSION_FLAGS for f in flags):
        return None
    if prompt and prompt[0] in SERVER_SUBCOMMANDS and len(prompt) <= 3:
        return None
    return rest


def after_exe(args, isfile):
    """argv after the executable, and after the script when an interpreter runs one: what the
    registry fallback hands to parse_flags, which stops at the first word that is not a flag."""
    toks = (args or "").split(" ")
    k = exe_words(toks, isfile)
    base = os.path.basename(" ".join(toks[:k]))
    more = toks[k:]
    if base == "bun" or re.match(r"^node\d*$", base):
        i = 0
        while i < len(more) and more[i].startswith("-"):
            i += 1
        more = more[i + 1:]
    return " ".join(more)


def parse_flags(rest):
    """(--agent value, session id from --session-id/--resume/-r), from the flags before the prompt."""
    flags, _ = split_args(rest)
    sid = None
    for f in ("--session-id", "--resume", "-r"):
        v = flags.get(f)
        if isinstance(v, str) and UUID_RX.match(v):
            sid = v
            break
    agent = flags.get("--agent")
    return (agent if isinstance(agent, str) else None), sid


def load_registry(ctx):
    """~/.claude/sessions/<pid>.json -> {pid: entry}. Claude Code's own pid -> session map.
    Only <pid>.json: the <pid>.<hash>.key files beside them hold peer tokens and are never read."""
    out = {}
    try:
        names = os.listdir(ctx.registry)
    except OSError:
        return out
    for n in names:
        if not (n.endswith(".json") and n[:-5].isdigit()):
            continue
        d = read_json(os.path.join(ctx.registry, n))
        if isinstance(d, dict) and isinstance(d.get("sessionId"), str) and UUID_RX.match(d["sessionId"]):
            out[int(n[:-5])] = d
    return out


def registry_matches(entry, start):
    """Same process, not a reused pid: procStart (UTC) equals the ps start to the second, or
    startedAt (ms, stamped ~2 s after launch) falls just after it."""
    ps = entry.get("procStart")
    t = parse_lstart(ps, utc=True) if isinstance(ps, str) else None
    if t is not None and abs(t - start) <= 2:
        return True
    sa = entry.get("startedAt")
    return (isinstance(sa, (int, float)) and not isinstance(sa, bool)
            and -2 <= sa / 1000.0 - start <= 30)


def list_procs(ctx, registry):
    rows = parse_ps(ctx.run([PS, "-axww", "-o", "pid=,lstart=,args="]) or "")
    if not rows:
        # A working ps always lists something (launchd, this very process). Nothing means ps
        # failed, timed out or changed its format, and "nobody is hunting" would be a lie the
        # office cannot tell apart.
        raise RuntimeError("ps listed no processes (failed, over %d s, or a new format), so nobody "
                           "can be told live or asleep" % RUN_TIMEOUT_S)
    procs = []
    for pid, start, args in rows:
        rest = claude_rest(args, ctx.isfile)
        if rest is None:
            e = registry.get(pid)
            # A registered, still-running pid is a claude session whatever its argv looks like.
            if not (e and registry_matches(e, start)):
                continue
            rest = after_exe(args, ctx.isfile)
        procs.append(Proc(pid, start, rest))
    if procs:
        cur = None
        cwds = {}
        out = ctx.run([LSOF, "-a", "-p", ",".join(str(p.pid) for p in procs), "-d", "cwd", "-Fn"])
        if out is None:
            raise RuntimeError("lsof failed or took over %d s, so no claude process has a known cwd"
                               % RUN_TIMEOUT_S)
        for line in out.splitlines():
            if line.startswith("p") and line[1:].isdigit():
                cur = int(line[1:])
            elif line.startswith("n") and cur is not None:
                cwds[cur] = line[1:]
        for p in procs:
            p.cwd = cwds.get(p.pid)
            e = registry.get(p.pid)
            if not p.cwd and e and registry_matches(e, p.start) and isinstance(e.get("cwd"), str):
                p.cwd = e["cwd"]
    return procs


def in_bb(cwd, ctx):
    """Whether a cwd is the workspace, under it, or in a git worktree of it: one whose shared git
    folder is the workspace's. A folder named like the workspace, or a worktree of another
    repository, is not."""
    if not cwd:
        return False
    cwd = cwd.rstrip("/") or "/"
    for root in ctx.bb_roots:
        if cwd == root or cwd.startswith(root + "/"):
            return True
    return ctx.bb_git is not None and git_common_dir(cwd, ctx.git_cache) == ctx.bb_git


# ---------------------------------------------------------------- process -> session

def project_dirs(ctx, cwd):
    """The transcript folder of a cwd. Very long cwds get a shortened folder name, so a folder
    that starts the same and whose records carry this cwd also counts."""
    enc = encode_dir(cwd)
    d = os.path.join(ctx.projects, enc)
    if os.path.isdir(d):
        return [d]
    out = []
    try:
        names = os.listdir(ctx.projects)
    except OSError:
        return out
    for n in names:
        if n == enc or not n.startswith(enc[:100]):
            continue
        cand = os.path.join(ctx.projects, n)
        try:
            newest = max((e for e in os.scandir(cand) if e.name.endswith(".jsonl")),
                         key=lambda e: e.stat().st_mtime, default=None)
        except OSError:
            continue
        if newest is None:
            continue
        for line in tail(ctx, newest.path, 64 * 1024).split(b"\n"):
            if b'"cwd"' in line:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("cwd") == cwd:
                    out.append(cand)
                break
    return out


def find_transcript(ctx, cwd, sid):
    for d in project_dirs(ctx, cwd or ""):
        p = os.path.join(d, sid + ".jsonl")
        if os.path.isfile(p):
            return p
    try:
        names = os.listdir(ctx.projects)
    except OSError:
        return None
    for n in names:
        p = os.path.join(ctx.projects, n, sid + ".jsonl")
        if os.path.isfile(p):
            return p
    return None


def window_candidates(ctx, procs, claimed):
    """{pid: {transcript: delta}}: unclaimed transcripts whose first record falls within
    [start - 5 s, start + 180 s] of a process start."""
    cands = {}
    for p in procs:
        for d in project_dirs(ctx, p.cwd):
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            for ent in entries:
                if not ent.name.endswith(".jsonl") or ent.path in claimed:
                    continue
                try:
                    st = ent.stat()
                except OSError:
                    continue
                if st.st_mtime < p.start - MATCH_BEFORE_S:
                    continue  # never written since this process began
                born = getattr(st, "st_birthtime", None)
                if born is not None and born < p.start - MATCH_BEFORE_S - 1:
                    continue  # created before the process: cannot be its new session
                ft = first_ts(ctx, ent.path)
                if ft is None:
                    continue
                delta = ft - p.start
                if -MATCH_BEFORE_S <= delta <= MATCH_AFTER_S:
                    cands.setdefault(p.pid, {})[ent.path] = delta
    return cands


def matchings(pids, cands):
    """Every largest one-to-one pairing of these processes with their candidate transcripts."""
    found = {"size": 0, "all": []}

    def walk(i, used, pairs):
        if i == len(pids):
            n = len(pairs)
            if n > found["size"]:
                found["size"], found["all"] = n, [dict(pairs)]
            elif n == found["size"] and n:
                found["all"].append(dict(pairs))
            return
        for path in sorted(cands.get(pids[i], ())):
            if path not in used:
                pairs.append((pids[i], path))
                walk(i + 1, used | {path}, pairs)
                pairs.pop()
        walk(i + 1, used, pairs)

    walk(0, frozenset(), [])
    return found["all"]


def transcript_program(ctx, path, programs, aliases):
    """The dominant <targets>/<p> of a transcript and its agents in the last hour."""
    seen = Seen()
    scan_tool_inputs(ctx, path, TAIL_BYTES, seen, programs, aliases)
    agents = list_agents(os.path.join(path[:-len(".jsonl")], "subagents"))
    recent = sorted((a for a in agents if a[1] >= ctx.now - PROGRAM_WINDOW_S), key=lambda a: -a[1])
    for apath, _ in recent[:MAX_AGENT_TAILS]:
        scan_tool_inputs(ctx, apath, AGENT_TAIL_BYTES, seen, programs, aliases)
    return dominant(seen.weights)


def forced_pairing(ctx, pids, cands, paths, byp, programs, aliases):
    """Processes started close together: a pairing only when the evidence leaves exactly one.
    The windows alone often fit both ways round (two Hack launches a second apart: nearest-first
    swapped their transcripts and one hunt's subagent showed on the other's figure), so a pairing
    that contradicts a process's argv program is struck first."""
    if len(pids) > MATCH_MAX_PROCS or len(paths) > 2 * MATCH_MAX_PROCS:
        return {}
    options = matchings(pids, cands)
    if len(options) != 1:
        argv = {pid: argv_program(byp[pid].rest, programs, aliases, ctx.patterns) for pid in pids}
        if any(argv.values()):
            tprog = {t: transcript_program(ctx, t, programs, aliases) for t in paths}
            narrowed = {pid: {t: d for t, d in cands[pid].items()
                              if not (argv[pid] and tprog[t] and tprog[t] != argv[pid])}
                        for pid in pids}
            options = matchings(pids, narrowed)
    return options[0] if len(options) == 1 else {}


def match_by_window(ctx, procs, claimed, programs, aliases):
    """Pairs each process with the transcript whose first record is in its start window. A
    process alone in its window takes the nearest one (a /clear can start a second session in
    it); processes that share candidates take only a forced pairing, else stay unpaired."""
    cands = window_candidates(ctx, procs, claimed)
    byp = {p.pid: p for p in procs}
    owners = {}
    for pid, cs in cands.items():
        for path in cs:
            owners.setdefault(path, set()).add(pid)
    done = set()
    for pid0 in sorted(cands):
        if pid0 in done:
            continue
        comp, paths, todo = set(), set(), [pid0]
        while todo:
            q = todo.pop()
            if q in comp:
                continue
            comp.add(q)
            for path in cands[q]:
                paths.add(path)
                todo.extend(owners[path] - comp)
        done |= comp
        if len(comp) == 1:
            pick = {pid0: min(cands[pid0], key=lambda t: (abs(cands[pid0][t]), t))}
        else:
            pick = forced_pairing(ctx, sorted(comp), cands, paths, byp, programs, aliases)
        for pid in sorted(comp):
            p = byp[pid]
            path = pick.get(pid)
            if path is None:
                p.how = "ambiguous window"
                continue
            p.sid, p.tpath, p.how = os.path.basename(path)[:-6], path, "window %+ds" % round(cands[pid][path])
            claimed[path] = pid


def follow_continuations(ctx, p, claimed):
    """Without the registry, a process that moved to a new session (the old transcript says
    `continued-in`) follows it, if nobody else owns the new one and it began after the process."""
    for _ in range(5):
        data = tail(ctx, p.tpath, TAIL_BYTES)
        if b'"continued-in"' not in data:
            return
        nxt = None
        for line in data.split(b"\n"):
            if b'"continued-in"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            v = r.get("continuedInSessionId") if isinstance(r, dict) and r.get("type") == "continued-in" else None
            if isinstance(v, str) and UUID_RX.match(v):
                nxt = v
        if not nxt or nxt == p.sid:
            return
        path = os.path.join(os.path.dirname(p.tpath), nxt + ".jsonl")
        if not os.path.isfile(path) or claimed.get(path, p.pid) != p.pid:
            return
        ft = first_ts(ctx, path)
        if ft is None or ft < p.start - MATCH_BEFORE_S:
            return
        claimed.pop(p.tpath, None)
        claimed[path] = p.pid
        p.sid, p.tpath, p.how = nxt, path, (p.how or "") + "+continued"


# ---------------------------------------------------------------- one session

class Seen(object):
    def __init__(self):
        self.weights = {}    # program -> weight of its <targets>/<p> references in the last hour
        self.recent = {}     # the same, counting only the last RECENT_S
        self.strong = set()  # programs written to or delegated on (Edit/Write/Bash write/Agent)
        self.last_ref = {}   # program -> time of the latest tool use that referenced it
        self.uses = 0        # tool uses in that hour, on anything
        self.office_uses = 0  # tool uses in that hour that touch the office (touches_office)
        self.office = False   # office work, not a hunt: see OFFICE_SHARE
        self.own = []        # the session's own writes: process start, transcript, subagents
        self.tasks = []      # its background task outputs
        self.room = None
        self.room_since = None
        self.ended = []


def iter_strings(obj, depth=0):
    if isinstance(obj, str):
        yield obj
    elif depth < 4 and isinstance(obj, dict):
        for v in obj.values():
            for s in iter_strings(v, depth + 1):
                yield s
    elif depth < 4 and isinstance(obj, list):
        for v in obj[:200]:
            for s in iter_strings(v, depth + 1):
                yield s


def scan_tool_inputs(ctx, path, nbytes, seen, programs, aliases):
    """Weights of <targets>/<p> in the tool inputs of the last hour and of its last RECENT_S, and
    how many of those tool uses touch the office. Only program names, counts and times leave this
    function: never any text."""
    cutoff = ctx.now - PROGRAM_WINDOW_S
    for line in tail(ctx, path, nbytes).split(b"\n"):
        if b'"tool_use"' not in line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("type") != "assistant":
            continue
        ts = parse_iso(r.get("timestamp"))
        if ts is None or ts < cutoff:
            continue
        msg = r.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        for item in content:
            if not isinstance(item, dict) or item.get("type") != "tool_use":
                continue
            inp = item.get("input")
            if not isinstance(inp, dict):
                continue
            seen.uses += 1
            name = item.get("name") or ""
            strings = list(iter_strings(inp))
            if any(touches_office(ctx, s) for s in strings):
                seen.office_uses += 1
            if name in WRITE_TOOLS:
                texts, w = [inp.get("file_path") or inp.get("notebook_path")], 3
            elif name in AGENT_TOOLS:
                texts, w = [inp.get("prompt")], 2
            else:
                texts, w = strings, 1
            found, written = set(), set()
            mark = ctx.targets_dir + "/"
            for t in texts:
                if isinstance(t, str) and mark in t:
                    for m in ctx.target_ref.finditer(t):
                        h = resolve(m.group(1), programs, aliases)
                        if h:
                            found.add(h)
            cmd = inp.get("command") if name == "Bash" else None
            if isinstance(cmd, str) and mark in cmd:
                for m in ctx.bash_write_rx.finditer(cmd):
                    h = resolve(m.group(1) or m.group(2) or m.group(3), programs, aliases)
                    if h:
                        written.add(h)
            for h in found | written:
                wh = 3 if h in written else w  # a write through Bash weighs what an Edit does
                seen.weights[h] = seen.weights.get(h, 0) + wh
                if ts >= ctx.now - RECENT_S:
                    seen.recent[h] = seen.recent.get(h, 0) + wh
                if wh >= 2:
                    seen.strong.add(h)
                if ts > seen.last_ref.get(h, 0):
                    seen.last_ref[h] = ts


def list_agents(subdir):
    """(jsonl path, mtime) of every agent of a session, workflow agents included."""
    out = []
    for root, dirs, files in os.walk(subdir):
        for f in files:
            if f.startswith("agent-") and f.endswith(".jsonl"):
                p = os.path.join(root, f)
                m = mtime(p)
                if m is not None:
                    out.append((p, m))
    return out


def attribution_agent(ctx, path):
    """agentType from the agent's own records, for an agent whose meta is missing."""
    for line in reversed(tail(ctx, path, AGENT_TAIL_BYTES).split(b"\n")):
        if b'"attributionAgent"' in line:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and isinstance(r.get("attributionAgent"), str):
                return r["attributionAgent"]
    return None


def journal_results(ctx, agent_path):
    """Ids of the agents its workflow's journal.jsonl has a `result` for: they ended, although a
    workflow agent's meta never says `finished`. Only `type` and `agentId` are kept from a
    record: a result record also carries the agent's output, which must never leave here."""
    wf = os.path.dirname(agent_path)
    if os.path.basename(os.path.dirname(wf)) != "workflows":
        return ()
    if wf not in ctx.journals:
        ids = set()
        try:
            with open(os.path.join(wf, "journal.jsonl"), "rb") as fh:
                for line in fh:
                    if not RESULT_RX.search(line):
                        continue
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and r.get("type") == "result" and isinstance(r.get("agentId"), str):
                        ids.add(r["agentId"])
        except OSError:
            pass
        ctx.journals[wf] = ids
    return ctx.journals[wf]


def look_at_session(ctx, p, programs, aliases):
    seen = Seen()
    seen.own.append(p.start)
    proj = os.path.dirname(p.tpath) if p.tpath else os.path.join(ctx.projects, encode_dir(p.cwd or ""))
    if p.sid:
        tasks = os.path.join(ctx.tmp_root, os.path.basename(proj), p.sid, "tasks")
        try:
            entries = list(os.scandir(tasks))
        except OSError:
            entries = []
        for ent in entries:
            if ent.name.endswith(".output"):
                try:
                    seen.tasks.append(ent.stat().st_mtime)
                except OSError:
                    pass  # a link to an agent file that is gone: the others still count
    if not p.tpath:
        return seen
    m = mtime(p.tpath)
    if m is not None:
        seen.own.append(m)
    agents = list_agents(os.path.join(proj, p.sid, "subagents"))
    seen.own.extend(mt for _, mt in agents)

    # The program: the parent's tail plus its agents of the last hour, because a parent that
    # Yields to its subagents writes nothing for as long as they work.
    scan_tool_inputs(ctx, p.tpath, TAIL_BYTES, seen, programs, aliases)
    recent = sorted((a for a in agents if a[1] >= ctx.now - PROGRAM_WINDOW_S), key=lambda a: -a[1])
    for path, _ in recent[:MAX_AGENT_TAILS]:
        scan_tool_inputs(ctx, path, AGENT_TAIL_BYTES, seen, programs, aliases)
    # Office work by its share of the hour, the subagents' tool uses counted too: one match is a
    # hunt looking at the office, not work on it (docstring, step 7).
    seen.office = seen.office_uses > 0 and seen.office_uses >= OFFICE_SHARE * seen.uses

    best = None
    for path, mt in agents:
        if mt < p.start:
            continue  # an agent of an earlier run of this session: neither room nor return time
        meta_path = path[:-len(".jsonl")] + ".meta.json"
        meta = read_json(meta_path)
        if not isinstance(meta, dict):
            meta = None
        atype = meta.get("agentType") if meta else None
        if not isinstance(atype, str) or not atype:
            atype = attribution_agent(ctx, path)
        fresh = mt >= ctx.now - AGENT_FRESH_S
        if meta is None:
            running = fresh  # no meta to read: trust the writes, like a workflow agent
        else:
            meta_m = mtime(meta_path)
            finished = "finished" in meta
            revived = finished and meta_m is not None and mt - meta_m > REVIVED_GAP_S
            running = fresh and (not finished or revived)
        if running and os.path.basename(path)[len("agent-"):-len(".jsonl")] in journal_results(ctx, path):
            running = False  # its workflow recorded its result: ended, whatever its meta says
        room = ctx.agents.get(atype)
        if not running:
            if room:
                seen.ended.append(mt)
            continue
        if room is None:
            continue  # a helper: the figure stays in the main thread's room
        started = first_ts(ctx, path) or (mtime(meta_path) if meta else None) or mt
        rv = meta.get("revivedAt") if meta else None
        if isinstance(rv, (int, float)) and not isinstance(rv, bool) and rv / 1000.0 > started:
            started = rv / 1000.0
        if best is None or started > best[0]:
            best = (started, room)
    if best:
        seen.room_since, seen.room = best
    return seen


# ---------------------------------------------------------------- the snapshot

def load_state(path):
    d = read_json(path) if path else None
    if not isinstance(d, dict) or not isinstance(d.get("sessions"), dict):
        d = {"v": 1, "sessions": {}}
    return d


def save_state(ctx, state, before):
    if not ctx.state_path:
        return
    keep = {}
    for sid, e in state["sessions"].items():
        t = parse_iso(e.get("seen")) if isinstance(e, dict) else None
        if t is not None and ctx.now - t <= STATE_KEEP_S:
            keep[sid] = e
    state["sessions"] = keep
    text = json.dumps(state, sort_keys=True, indent=1) + "\n"
    if text != before:
        try:
            atomic_write(ctx.state_path, text)
        except OSError:
            pass  # stickiness is a convenience; a read-only home must not kill the snapshot


def program_of(ctx, p, seen, sticky, programs, aliases, asked):
    """(program, how) of one session. Without a program, `how` says why, for --explain.
    `asked(h)`: the program's request log was written in the last hour."""
    now = ctx.now
    prog = argv_program(p.rest, programs, aliases, ctx.patterns)
    if prog:
        return prog, "argv"
    # Reading a program is not hunting it: debugging a tool reads targets/<p> for hours.
    strong = seen.strong | {h for h in seen.weights if asked(h)}
    # The last minutes first: a session that moved to another program shows that one (step 3).
    prog, how = dominant(seen.recent, strong), "tools, last %d min" % (RECENT_S // 60)
    if not prog:
        prog, how = dominant(seen.weights, strong), "tools"
    if prog:
        if p.sid:
            sticky[p.sid] = {"program": prog, "seen": iso(now),
                             "observed": iso(seen.last_ref.get(prog, now))}
        return prog, how
    e = sticky.get(p.sid) if p.sid else None
    if not (isinstance(e, dict) and e.get("program") in programs):
        return None, "argv silent, no dominant program folder written to in the last hour"
    h = e["program"]
    observed = parse_iso(e.get("observed")) or parse_iso(e.get("seen")) or now
    if seen.last_ref.get(h, 0) > observed:
        observed = seen.last_ref[h]
        e["observed"] = iso(observed)
    # Moved on: busy for the last hour without touching it or asking it anything, and not seen
    # for 2 h. A merely QUIET session keeps it, so the Hack guard still finds an idle hunt.
    if (now - observed > STICKY_STALE_S and seen.uses >= STICKY_BUSY_USES
            and not seen.weights.get(h) and not asked(h)):
        del sticky[p.sid]
        return None, "moved on from %s: %d tool uses in the last hour, none on it, last seen %s ago" % (
            h, seen.uses, age(now - observed))
    e["seen"] = iso(now)
    return h, "sticky"


def traffic(ctx, h, known=()):
    """The timestamps of the last 10 min in a program's request log, oldest first. A line that
    names its session ("sid", "session_id" or "sessionId", should the hook that logs requests
    write one) is skipped when that session is known: explained by a program, ignored, or working
    on the office."""
    f = request_log(ctx, h)
    if f is None:
        return []
    m = mtime(f)
    if m is None or m < ctx.now - TRAFFIC_S:
        return []
    out = []
    for line in tail(ctx, f, 64 * 1024).split(b"\n"):
        if b'"ts"' not in line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict):
            continue
        sid = next((r[k] for k in ("sid", "session_id", "sessionId") if isinstance(r.get(k), str)), None)
        if sid and sid in known:
            continue
        t = parse_iso(r.get("ts"))
        if t is not None and ctx.now - TRAFFIC_S <= t <= ctx.now + 60:
            out.append(t)
    return sorted(out)


def detect(ctx, explain=None):
    def say(p, msg):
        if explain is not None:
            cwd = p.cwd or "?"
            if cwd.startswith(ctx.bb):
                cwd = "WS" + cwd[len(ctx.bb):]
            explain.write("pid %-6d up %-7s cwd %-24s session %-26s %s\n" % (
                p.pid, age(ctx.now - p.start), cwd[:24],
                ((p.sid or "-")[:8] + (" (%s)" % p.how if p.how else ""))[:26], msg))

    now = ctx.now
    programs, aliases = load_programs(ctx)
    registry = load_registry(ctx)
    procs = list_procs(ctx, registry)
    mine = []
    for p in procs:
        if in_bb(p.cwd, ctx):
            mine.append(p)
        else:
            say(p, "skip: cwd outside the workspace")

    claimed = {}
    for p in mine:
        e = registry.get(p.pid)
        if e and registry_matches(e, p.start):
            p.sid, p.how = e["sessionId"], "registry"
        elif p.sid_flag:
            p.sid, p.how = p.sid_flag, "argv"
        if p.sid:
            p.tpath = find_transcript(ctx, p.cwd, p.sid)
            if p.tpath:
                claimed[p.tpath] = p.pid
    match_by_window(ctx, [p for p in mine if not p.sid], claimed, programs, aliases)
    for p in mine:
        if p.tpath and p.how != "registry":
            follow_continuations(ctx, p, claimed)

    logs = {}

    def req_mtime(h):
        if h not in logs:
            f = request_log(ctx, h)
            logs[h] = mtime(f) if f else None
        return logs[h]

    def asked(h):
        return (req_mtime(h) or 0) >= now - PROGRAM_WINDOW_S

    state = load_state(ctx.state_path)
    before = json.dumps(state, sort_keys=True, indent=1) + "\n"
    sticky = state["sessions"]
    found = []          # (p, seen, program, how, own_last)
    unexplained = []    # awake by their own writes with no program: traffic may be theirs
    known = set(ctx.ignore)  # sessions whose request log lines cannot be an unexplained hunt's
    for p in mine:
        if p.sid and p.sid in ctx.ignore:
            say(p, "skip: ignored session")
            continue
        seen = look_at_session(ctx, p, programs, aliases)
        if seen.office:
            if p.sid:
                known.add(p.sid)
            say(p, "skip: works on the office, not a hunt (%d of %d tool uses)"
                % (seen.office_uses, seen.uses))
            continue
        prog, how = program_of(ctx, p, seen, sticky, programs, aliases, asked)
        own_last = max(seen.own)
        if not prog:
            if now - own_last <= AWAKE_S:
                unexplained.append(p)
            say(p, "skip: no program (%s)" % how)
            continue
        if p.sid:
            known.add(p.sid)
        found.append((p, seen, prog, how, own_last))

    # A request log line says which program, not which session: credit the log to one process
    # per program, the one with the latest writes of its own. Credited to all, an idle session
    # was kept awake by another one's traffic and reported as a second hunt.
    credit = {}
    for p, seen, prog, how, own_last in found:
        if prog not in credit or own_last > credit[prog][1]:
            credit[prog] = (p.pid, own_last)

    entries, idle = [], {}
    for p, seen, prog, how, own_last in found:
        acts = [own_last]
        if seen.tasks and now - own_last <= TASK_GRACE_S:
            acts.append(max(seen.tasks))
        req = req_mtime(prog)
        if req is not None and credit[prog][0] == p.pid:
            acts.append(req)
        last = max(acts)
        if now - last > AWAKE_S:
            say(p, "asleep: %s (%s), idle %s" % (prog, how, age(now - last)))
            e = idle.setdefault(prog, {"sessions": 0})
            e["sessions"] += 1
            if "idle_s" not in e or now - last < e["idle_s"]:
                e["idle_s"], e["pid"] = int(now - last), p.pid
                e.pop("session", None)
                if p.sid:
                    e["session"] = p.sid
            continue
        if seen.room:
            room, since = seen.room, seen.room_since
        else:
            room = ctx.agents.get(p.agent or "", ctx.main_room)
            since = max([p.start] + [t for t in seen.ended if p.start < t <= now])
        say(p, "AWAKE: %s (%s) in %s, idle %s" % (prog, how, room, age(now - last)))
        entries.append({"program": prog, "room": room, "since": since, "source": "process",
                        "session": p.sid, "pid": p.pid, "last": last})

    awake = {e["program"] for e in entries}
    if not unexplained:
        if explain is not None:
            explain.write("traffic: every claude process in the workspace is explained, ignored or "
                          "idle, so request log lines wake nobody\n")
    else:
        for h in sorted(programs):
            if h in awake:
                continue
            stamps = traffic(ctx, h, known)
            if len(stamps) >= TRAFFIC_MIN_LINES:
                entries.append({"program": h, "room": ctx.main_room, "since": stamps[0], "source": "traffic",
                                "session": None, "pid": None, "last": stamps[-1]})
            if stamps and explain is not None:
                explain.write("traffic %s: %d request(s) in the last 10 min, no process explains it%s\n"
                              % (h, len(stamps), "" if len(stamps) >= TRAFFIC_MIN_LINES
                                 else ": fewer than %d, not enough" % TRAFFIC_MIN_LINES))

    live = {}
    for h in sorted({e["program"] for e in entries}):
        es = [e for e in entries if e["program"] == h]
        procs_on = [e for e in es if e["source"] == "process"]
        pool = procs_on or es
        rank = {r: i for i, r in enumerate(ctx.order)}
        best = min(pool, key=lambda e: (rank.get(e["room"], len(rank)), -e["last"]))
        out = {"room": best["room"], "since": iso(best["since"]), "source": best["source"],
               "sessions": len({e["pid"] for e in procs_on}) or 1}
        if best["session"]:
            out["session"] = best["session"]
        if best["pid"]:
            out["pid"] = best["pid"]
        live[h] = out

    save_state(ctx, state, before)
    return {"generated": iso(now), "live": live, "idle": {h: idle[h] for h in sorted(idle)}}


def age(s):
    s = int(max(0, s))
    if s < 60:
        return "%ds" % s
    if s < 3600:
        return "%dm" % (s // 60)
    return "%dh%02dm" % (s // 3600, (s % 3600) // 60)


def request_log(ctx, h):
    """The path of program h's request log, or None when the config names none (requestLog)."""
    return os.path.join(ctx.targets_root, h, ctx.request_log) if ctx.request_log else None


def snapshot_path(config=None):
    """Where --write leaves the snapshot: the config's liveJson. A config that cannot be used
    still gives its liveJson when that one key can be read, so a failed run replaces the last
    snapshot there: kept, a stale one would read as current. When not even that key can be read,
    None, and nothing is written: the defaults' file is not this config's, and another office may
    be reading it."""
    try:
        return office_config.load(config)["liveJson"]
    except office_config.ConfigError:
        pass
    path = os.path.abspath(office_config.home(config)) if config else office_config.config_file()[0]
    try:
        with open(path, "rb") as fh:
            data = json.loads(fh.read(office_config.MAX_BYTES + 1).decode("utf-8", "replace"))
        live = office_config.home(data["liveJson"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return os.path.normpath(live) if isinstance(live, str) and os.path.isabs(live) else None


def main(argv=None, make_ctx=None):
    ap = argparse.ArgumentParser(description="Which programs are being hunted right now.")
    ap.add_argument("--json", action="store_true", help="print the snapshot as JSON")
    ap.add_argument("--write", action="store_true",
                    help="write the snapshot atomically to the config's liveJson")
    ap.add_argument("--explain", action="store_true", help="per-process decisions on stderr")
    ap.add_argument("--config", help="the office config to read (default: BB_OFFICE_CONFIG, else "
                                     "~/.config/bugbounty-office/config.json)")
    a = ap.parse_args(argv)
    t0 = time.time()
    if a.config:
        # Absolute: the config's own loader refuses a relative $BB_OFFICE_CONFIG.
        os.environ["BB_OFFICE_CONFIG"] = os.path.abspath(office_config.home(a.config))
    out = snapshot_path()
    try:
        doc = detect((make_ctx or Ctx)(), explain=sys.stderr if a.explain else None)
    except Exception as e:  # the office must get JSON, never a traceback, on stdout
        fail = {"generated": iso(time.time()), "error": "%s: %s" % (type(e).__name__, e)}
        if a.write and out:
            # Replaces the last snapshot: kept, it would read as current; and no "live" key, so
            # a reader that needs the list fails instead of trusting an empty one.
            try:
                atomic_write(out, json.dumps(fail, indent=1, sort_keys=True) + "\n")
            except OSError as w:
                sys.stderr.write("live: could not write %s: %s\n" % (out, w))
        elif a.write:
            sys.stderr.write("live: no snapshot written: the config names no liveJson that can be read\n")
        if a.json:
            print(json.dumps(fail, sort_keys=True))
        sys.stderr.write("live: %s\n" % fail["error"])
        return 1
    if a.write:
        try:
            if not out:
                raise OSError("the config names no liveJson that can be read")
            atomic_write(out, json.dumps(doc, indent=1, sort_keys=True) + "\n")
        except OSError as e:
            # The snapshot is still right: answer with it and say the file is not.
            doc["write_error"] = "could not write %s: %s" % (out, e)
            sys.stderr.write("live: %s\n" % doc["write_error"])
    if a.json:
        print(json.dumps(doc, indent=1, sort_keys=True))
    elif not a.write:
        print("%d live, %d idle · generated %s · %.2fs" % (len(doc["live"]), len(doc["idle"]),
                                                          doc["generated"], time.time() - t0))
        for h, e in doc["live"].items():
            print("  %-22s %-14s %-8s since %s  sessions %d%s" % (
                h, e["room"], e["source"], e["since"][11:16] + "Z", e["sessions"],
                "  pid %d" % e["pid"] if e.get("pid") else ""))
        for h, e in doc["idle"].items():
            print("  %-22s %-14s idle %s  sessions %d  pid %d" % (h, "(asleep)", age(e["idle_s"]),
                                                                   e["sessions"], e["pid"]))
    if a.explain:
        sys.stderr.write("took %.2fs\n" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())

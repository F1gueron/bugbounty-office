"""The bug-bounty office's settings, read the way the office reads them.

The office (apps/office/src/lib/server/bb-config.ts) and the kit's tools (export.py, live.py,
gen_dorm.py) share one JSON file: $BB_OFFICE_CONFIG if set, else
~/.config/bugbounty-office/config.json, else no file and the defaults in defaults.json next to
this module. Both apply the same rules, so a file one of them refuses, the other refuses too,
with the file and the key in the message. A section the file gives (detector, exporter, stats,
launch) merges into the default's key by key; any other value it gives replaces the default.

$BB_OFFICE_CONFIG must be absolute (or start with ~/): the office and the tools run from
different folders, and a relative name would make them read two different files.

One rule is only checked here: programPatterns are Python regular expressions, and only the
detector, which is Python, can compile them.

    python3 bugbounty/office_config.py                  # the settings in use, as JSON, in order
    python3 bugbounty/office_config.py --run-exporter   # run exporter.command in the workspace

Standard library only, and Python 3.9: the office runs a bare `python3` from the system's own
PATH (/usr/bin:/bin:/usr/sbin:/sbin), which on a Mac is macOS's python3.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULTS_FILE = os.path.join(HERE, "defaults.json")
MAX_BYTES = 256 * 1024

MAIN_ROOM = "SEARCH"
DORM_ROOM = "DORMITORY"
DORM_BASE = "dormitory"

TOP = ("workspace", "targetsDir", "targetsJson", "liveJson", "requestLog", "detector", "exporter",
       "stats", "launch", "rooms", "agents", "programPatterns")
SECTIONS = {
    "detector": ("command", "allSessions"),
    "exporter": ("command",),
    "stats": ("reportsCsv", "programsCsv", "aliases"),
    "launch": ("terminal", "model", "effort", "permissionMode", "prompt"),
}
# Each is matched whole (fullmatch), as the office's /^...$/ is: a trailing newline does not pass.
NOTE = re.compile(r"[_$].*", re.S)
ROOM_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
ROOM_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.&-]{0,39}")
AGENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")
FLAG_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:\[\]-]{0,99}")
MODE = re.compile(r"[A-Za-z][A-Za-z-]{0,39}")
# A program's handle, which is its folder's name: a folder named otherwise is not a program.
HANDLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

# How ps prints a prompt: its words joined by spaces, a newline as the escape \012.
SEP = r"(?:\s|\\0\d\d)"
HANDLE_GROUP = r"(?P<handle>[A-Za-z0-9_.-]+)"


class ConfigError(ValueError):
    """A settings file the office cannot use. The message names the file and the key."""


def home(path):
    """`~` and `~/...` are the home folder, as a shell reads them. Nothing else is touched."""
    if path == "~":
        return os.path.expanduser("~")
    if path.startswith("~/"):
        return os.path.join(os.path.expanduser("~"), path[2:])
    return path


def trim(path):
    return path.rstrip("/") if len(path) > 1 else path


def is_program(name):
    """Whether a folder name in the targets folder is a program: letters, digits, `_`, `.` and
    `-`, starting with a letter or a digit, at most 100 characters. So `_shared`, `.git` and a
    name with a space are not, and every handle can be a file name, a lock name and a word of
    the launch prompt as it is."""
    return HANDLE.fullmatch(name) is not None


def config_file(env=None):
    """(path, named): the settings file to read, and whether $BB_OFFICE_CONFIG named it. A
    relative $BB_OFFICE_CONFIG comes back as it is, for load() to refuse."""
    env = os.environ if env is None else env
    named = env.get("BB_OFFICE_CONFIG")
    if named:
        return home(named), True
    return os.path.join(os.path.expanduser("~"), ".config", "bugbounty-office", "config.json"), False


def load(path=None, env=None):
    """The settings as a dict, every path absolute. `path` (a --config flag, read from the
    shell's folder) wins over the environment. A file that is there but wrong raises
    ConfigError; a missing per-user file means the defaults, while a missing file someone named
    is an error."""
    if path:
        path, named = os.path.abspath(home(path)), True
    else:
        path, named = config_file(env)
        if named and not os.path.isabs(path):
            raise ConfigError("BB_OFFICE_CONFIG must be an absolute path or start with ~/ (got %s): "
                              "the office and the tools run from different folders" % path)
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    except FileNotFoundError:
        if not named:
            return parse(None)
        raise ConfigError("BB_OFFICE_CONFIG names %s, which is not there" % path)
    except OSError as e:
        raise ConfigError("Could not read the office config %s: %s" % (path, e.strerror or e))
    if len(raw) > MAX_BYTES:
        raise ConfigError("%s is too big to be the office config" % path)
    return parse(raw.decode("utf-8", "replace"), path)


def parse(text, path=None):
    """The settings from a file's text, or the defaults alone for None."""
    where = path or "bugbounty/defaults.json"
    try:
        with open(DEFAULTS_FILE, "rb") as fh:
            defaults = json.loads(fh.read().decode("utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read the kit's defaults %s (%s)" % (DEFAULTS_FILE, e))
    data = {}
    if text is not None:
        if len(text) > MAX_BYTES:
            raise ConfigError("%s is too big to be the office config" % where)
        try:
            data = json.loads(text)
        except ValueError as e:
            raise ConfigError("%s is not JSON: %s" % (where, e))
        if not isinstance(data, dict):
            raise ConfigError("%s must hold one JSON object" % where)
    cfg = build(data, defaults, where)
    cfg["file"] = path
    return cfg


def bad(where, key, what):
    raise ConfigError("%s: %s %s" % (where, key, what))


def known(where, key, value, names):
    if not isinstance(value, dict):
        bad(where, key, "must be an object")
    for k in value:
        if not NOTE.fullmatch(k) and k not in names:
            bad(where, "%s.%s" % (key, k), "is not a setting (known: %s)" % ", ".join(names))
    return value


def text(where, key, value, limit=4096):
    if not isinstance(value, str) or not value:
        bad(where, key, "must be a non-empty string")
    if len(value) > limit:
        bad(where, key, "is longer than %d characters" % limit)
    if "\0" in value:
        bad(where, key, "holds a NUL character")
    return value


def absolute(where, key, value):
    p = home(text(where, key, value))
    if not os.path.isabs(p):
        bad(where, key, "must be an absolute path or start with ~/ (got %s)" % p)
    return trim(os.path.normpath(p))


def command(where, key, value):
    if not isinstance(value, list) or not value:
        bad(where, key, "must be a list of words, the program first")
    return [home(text(where, "%s[%d]" % (key, i), w).replace("<repo>", REPO)) for i, w in enumerate(value)]


def flag_value(where, key, value):
    if value is None:
        return None
    if not isinstance(value, str) or not FLAG_VALUE.fullmatch(value):
        bad(where, key, "must be one plain word, such as a model id, and may not start with -")
    return value


def csv_path(where, key, value, workspace):
    if value is None:
        return None
    p = home(text(where, key, value))
    return os.path.normpath(p if os.path.isabs(p) else os.path.join(workspace, p))


def mapping(where, key, value, keys, values, what):
    if not isinstance(value, dict):
        bad(where, key, "must be an object")
    out = {}
    for k, v in value.items():
        if NOTE.fullmatch(k):
            continue
        if not keys.fullmatch(k):
            bad(where, '%s["%s"]' % (key, k), "is not a valid %s" % what[0])
        if not isinstance(v, str) or not values.fullmatch(v):
            bad(where, '%s["%s"]' % (key, k), "must be %s" % what[1])
        out[k] = v
    return out


def build(data, defaults, where):
    for k in data:
        if not NOTE.fullmatch(k) and k not in TOP:
            bad(where, k, "is not a setting (known: %s)" % ", ".join(TOP))

    def get(k):
        return data[k] if k in data else defaults.get(k)

    def section(k):
        own = known(where, k, data[k], SECTIONS[k]) if k in data else {}
        merged = dict(defaults.get(k) or {})
        merged.update(own)
        return merged

    workspace = absolute(where, "workspace", get("workspace"))
    targets_dir = text(where, "targetsDir", get("targetsDir"), 200)
    if os.path.isabs(targets_dir) or targets_dir.startswith("~"):
        bad(where, "targetsDir", 'must be a folder inside the workspace, such as "targets"')
    if ".." in os.path.normpath(targets_dir).split("/"):
        bad(where, "targetsDir", "may not leave the workspace (..)")
    if CONTROL.search(targets_dir):
        bad(where, "targetsDir", "holds a control character")

    request_log = get("requestLog")
    if request_log is not None:
        request_log = text(where, "requestLog", request_log, 200)
        if os.path.isabs(request_log) or request_log.startswith("~"):
            bad(where, "requestLog", 'must be a file inside each program folder, such as "logs/requests.jsonl"')
        if ".." in os.path.normpath(request_log).split("/"):
            bad(where, "requestLog", "may not leave the program folder (..)")
        if CONTROL.search(request_log):
            bad(where, "requestLog", "holds a control character")

    det = section("detector")
    detector = {"command": command(where, "detector.command", det.get("command"))}
    if det.get("allSessions") is not None:
        detector["allSessions"] = command(where, "detector.allSessions", det["allSessions"])

    exp = section("exporter")
    st = section("stats")
    stats = {
        "reportsCsv": csv_path(where, "stats.reportsCsv", st.get("reportsCsv"), workspace),
        "programsCsv": csv_path(where, "stats.programsCsv", st.get("programsCsv"), workspace),
        "aliases": mapping(where, "stats.aliases", st.get("aliases") if st.get("aliases") is not None else {},
                           HANDLE, HANDLE, ("folder name", "a program handle")),
    }

    la = section("launch")
    terminal = la.get("terminal")
    if not isinstance(terminal, bool):
        bad(where, "launch.terminal", "must be true or false")
    mode = la.get("permissionMode")
    if not isinstance(mode, str) or not MODE.fullmatch(mode):
        bad(where, "launch.permissionMode", 'must be a Claude Code permission mode, such as "default"')
    prompt = text(where, "launch.prompt", la.get("prompt"))
    if "{handle}" not in prompt:
        bad(where, "launch.prompt", "must contain {handle}, where the program's handle goes")
    if prompt.lstrip().startswith("-"):
        bad(where, "launch.prompt", "may not start with -, which Claude Code would read as a flag")
    if CONTROL.search(prompt):
        bad(where, "launch.prompt", "holds a control character")
    launch = {"terminal": terminal, "permissionMode": mode, "prompt": prompt}
    model = flag_value(where, "launch.model", la.get("model"))
    effort = flag_value(where, "launch.effort", la.get("effort"))
    if model:
        launch["model"] = model
    if effort:
        launch["effort"] = effort

    rooms = mapping(where, "rooms", get("rooms"), ROOM_NAME, ROOM_ID,
                    ("room name", 'the id of a room on the plan, such as "workspace"'))
    if MAIN_ROOM not in rooms:
        bad(where, "rooms", "must name %s, the room a hunt goes to by default" % MAIN_ROOM)
    if DORM_ROOM in rooms and rooms[DORM_ROOM] != DORM_BASE:
        bad(where, 'rooms["%s"]' % DORM_ROOM, 'must be "%s", the plan room that holds the beds' % DORM_BASE)
    rooms.setdefault(DORM_ROOM, DORM_BASE)

    agents = mapping(where, "agents", get("agents"), AGENT, ROOM_NAME, ("agent type", "a room name"))
    for atype, room in agents.items():
        if room not in rooms:
            bad(where, 'agents["%s"]' % atype, "names %s, which is not one of the rooms" % room)

    patterns = get("programPatterns")
    if not isinstance(patterns, list):
        bad(where, "programPatterns", "must be a list of regular expressions")
    program_patterns = []
    for i, p in enumerate(patterns):
        p = text(where, "programPatterns[%d]" % i, p, 500)
        try:
            rx = re.compile(p)
        except re.error as e:
            bad(where, "programPatterns[%d]" % i, "is not a Python regular expression (%s)" % e)
        if "handle" not in rx.groupindex and rx.groups < 1:
            bad(where, "programPatterns[%d]" % i, "has no group for the handle: write (?P<handle>...)")
        program_patterns.append(p)

    return {
        "workspace": workspace,
        "targetsDir": targets_dir,
        "targets": trim(os.path.normpath(os.path.join(workspace, targets_dir))),
        "targetsJson": absolute(where, "targetsJson", get("targetsJson")),
        "liveJson": absolute(where, "liveJson", get("liveJson")),
        "requestLog": request_log,
        "detector": detector,
        "exporter": {"command": command(where, "exporter.command", exp.get("command"))},
        "stats": stats,
        "launch": launch,
        "rooms": rooms,
        "agents": agents,
        "programPatterns": program_patterns,
    }


def launch_prompt(cfg, handle):
    """launch.prompt with its placeholders filled in, as the Hack button sends it: {handle} is the
    program's handle and {targetsDir} the config's targetsDir."""
    return cfg["launch"]["prompt"].replace("{targetsDir}", cfg["targetsDir"]).replace("{handle}", handle)


def prompt_pattern(prompt, targets_dir="targets"):
    """A regex that finds the handle in a prompt built from `prompt` (launch.prompt), as ps prints
    it: the words before {handle} at the start, any run of spaces or \\012 between them. What
    follows the handle is not matched: a trailing dot is dropped when the handle is resolved."""
    head = prompt.split("{handle}", 1)[0].replace("{targetsDir}", targets_dir)
    words = head.split()
    rx = "(?i)^" + SEP + "*" + (SEP + "+").join(re.escape(w) for w in words)
    if words and head[-1:].isspace():
        rx += SEP + "+"
    return rx + HANDLE_GROUP


def program_patterns(cfg):
    """The compiled patterns the detector reads a prompt with: launch.prompt's own first, so a hunt
    the Hack button started is always found, then the config's programPatterns."""
    out, seen = [], set()
    for p in [prompt_pattern(cfg["launch"]["prompt"], cfg["targetsDir"])] + list(cfg["programPatterns"]):
        if p not in seen:
            seen.add(p)
            out.append(re.compile(p))
    return out


def room_order(cfg):
    """The rooms closest to money first, as the config lists them, without the dormitory."""
    return [r for r in cfg["rooms"] if r != DORM_ROOM]


def agent_for(cfg, room):
    """The agent type whose work shows in `room`, or None."""
    return next((a for a, r in cfg["agents"].items() if r == room), None)


def run_exporter(cfg):
    """Runs the config's exporter.command in the workspace, as the office's own routes run the
    detector there, so a path relative to the workspace works the same in both. Its exit code."""
    cmd = cfg["exporter"]["command"]
    if not os.path.isdir(cfg["workspace"]):
        sys.stderr.write("office_config: the workspace %s is not there (workspace in %s)\n"
                         % (cfg["workspace"], cfg["file"] or "the defaults"))
        return 2
    try:
        return subprocess.call(cmd, cwd=cfg["workspace"])
    except OSError as e:
        sys.stderr.write("office_config: cannot run exporter.command %s: %s\n" % (cmd[0], e.strerror or e))
        return 2


def main(argv=None):
    ap = argparse.ArgumentParser(description="The bug-bounty office's settings, as the office reads them.")
    ap.add_argument("--config", help="the office config (default: BB_OFFICE_CONFIG, else "
                                     "~/.config/bugbounty-office/config.json)")
    ap.add_argument("--run-exporter", action="store_true",
                    help="run exporter.command in the workspace (start-office.sh does)")
    a = ap.parse_args(argv)
    try:
        cfg = load(a.config)
    except ConfigError as e:
        sys.stderr.write("office_config: %s\n" % e)
        return 2
    if a.config:
        # The exporter reads the config itself: it must read this one.
        os.environ["BB_OFFICE_CONFIG"] = cfg["file"]
    if a.run_exporter:
        return run_exporter(cfg)
    # In the config's own order: the order of `rooms` is the one that says which room comes first.
    print(json.dumps(cfg, indent=1))
    return 0


if __name__ == "__main__":
    # No bytecode cache beside the kit: it holds this computer's paths, in a folder meant to be shared.
    sys.dont_write_bytecode = True
    sys.exit(main())

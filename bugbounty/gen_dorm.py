#!/usr/bin/env python3
"""Grow the office's DORMITORY to the west, one 28-bed wing at a time, so every target has a bed.

    python3 bugbounty/gen_dorm.py                  # N = programs in the targets file
    python3 bugbounty/gen_dorm.py --targets 200    # room for 200 figures
    python3 bugbounty/gen_dorm.py --dry-run        # build and check, write nothing
    python3 bugbounty/gen_dorm.py --repo <checkout> --config <file>

When to run it: after bugbounty/export.py, whenever the number of programs
changes (start-office.sh runs both). The office seats only as many targets as
it has beds for: the rest stay off the floor, with no more than a console
warning. Same N in, same bytes out, so running it again is harmless.

What N is. Every target is one figure asleep in a dormitory bed, and N is what
the office itself counts: the distinct non-empty handles in the office
config's targetsJson (the file GET /api/targets serves). The office's target
figures (apps/office/src/lib/floor/targets.ts) keep the last ODD_BEDS beds for
the Odds and put targets in the others, so --spare (default 8) must be at least
ODD_BEDS, which is read from that file. The beds over ODD_BEDS are headroom: a
few programs added before the next run still get a bed. The config's `rooms`
names the rooms a hunt's figure walks to, and the check asks for each of them
under its label, so a base/ that lost one fails here and not on the floor.

Room signs. A room's label on the plan (its sign) is the config's name for it:
base/ only holds the default names, so renaming a room in the config (a new key
for the same plan room) relabels the plan on the next run, with no edit to
base/ and no --force. The dormitory wings are always DORMITORY. The check gets
the config's whole map (--need-room id=NAME for every room), as it counts the
seats each room needs from it, so a plan room the config gives two names fails
it: one sign cannot read both. Give each plan room one name.

--repo is the office checkout, by default the one this file is in. The config
is $BB_OFFICE_CONFIG, else ~/.config/bugbounty-office/config.json, else the
kit's defaults (office_config.py), or --config.

It writes, in <repo>/packages/world/: plans/main-street.json, rooms/dormitory.json
(one wing, stamped W times) and the grounds, rooms/grounds-main-street.json and
rooms/grounds-main-street-alt.json. The office recomposes the world from disk
on every request, so nothing has to restart.

How a running office sees the change. Every request reads rooms/ and then
plans/, and a plan only composes with grounds stretched by its own K (a plan
for 21 targets with the grounds for 20 throws). So the plan's rename is the
one moment the layout changes: the two grounds files take turns. The new
grounds go into the file the live plan does not use, so nothing composes with
it yet; then it waits SETTLE seconds, so a request that read rooms/ before that file changed
has finished; then the plan is renamed into place, pointing at it; then the
other grounds file is brought up to the same content, which is safe because
nothing uses it any more. No file is ever deleted while the office may be
listing the directory. A wing whose shape changes (a new --beds-per-wing, or a
base/ with other wing geometry) cannot switch that way, because the template
must keep the id "dormitory" (the office finds beds by "dormitory#" rooms) and
the plan that stamps it changes too: that needs the office stopped and
--reshape. A wing whose props alone change keeps its map, so the plan in place
still fits it; that moment is composed and checked too. Runs on one checkout
take turns on a lock (flock on packages/world).

Hand edits. Before replacing anything it rebuilds the files for the layout on
disk now (same wing count, wing width and grounds file) and compares: if the
files on disk differ, someone edited them, or base/ or this script changed
since the last run. It shows the difference and stops; move the edit into
base/, or pass --force when the difference is what you meant. So the first run
after a change to base/ or to this script needs --force.

Prop ids. compose numbers every prop in one sequence, room props first, then
the plan's, then the grounds'. A light switch is stored by that id (room/sprite#i).
The wings' props come before the plan's, so when their number changes (another
wing, or a wing with more props, as when the lamps came in) every hall and
garden prop gets a new id: a lamp switched off there comes back on, and its old
switch row stays in the table. Room ids, and the beds' spot ids in the wings
that stay, do not change. It says so when it happens. Only compose numbering
the plan's and the grounds' props apart would end it.

Why it rebuilds from base/ on every run instead of editing what is there:
  - composeWorld adds the grounds margin (28 columns) to every plan x, and a
    negative plan x past the margin throws. Wings cannot hang off the west at
    x < 0, so the whole plan moves right by K = 2c*W and the wings fill the gap.
  - Moving the plan means stretching the grounds by the same K. Doing that to
    an already stretched file stretches it twice, so the inputs are frozen:
    base/main-street.base.json and base/grounds.base.json. A larger N only adds
    wings to the west, and every room id (template#index) stays the same,
    because the wings are appended after the base rooms.
  - How base/ was made: the plan is the office's Main Street with the bottom
    dormitory taken back out (hall [58,21] back to 5x19, the facade hall [1,52]
    gone, front door at [31,40], street at [0,41], no dormitory stamp), keeping
    the default room labels and the nmi-office (NEEDS MORE INFO). The grounds are
    upstream's grounds-main-street.json at d9551d3, byte for byte (120x75, 725
    props). To change the building, change base/ and run this again with
    --force (--base points at another copy, to try one out).

The geometry, read from the base so a changed base fails loudly instead of
building a wing nobody can walk into:
  - A wing is (2c+1) x 31, plan rows 10 (level with SEARCH's back wall) to 40
    (the building front). Wing j=0 sits against the building: its east wall is
    the halls' west wall column (plan x 1, so 1+K after the move). Wing j shares
    its east wall with wing j-1's west wall.
  - The way in is '.' in the wing's EAST wall, on the rows strictly inside the two
    west halls (plan rows 22-24 and 36-39). A side 'D' would draw as a hole, and
    an opening off those rows meets a hall wall instead of a hall floor. The
    check fails any way in that a prop or a wall blocks on either side.
  - The wing's last row is blank: a 1-row brick hall [1,40] of width K draws the
    building front under the wings, so the facade stays brick like the rest.
  - Beds come in bands of three rows (head, blanket, aisle) from row 3, skipping a
    band that would block a way in, while the blanket row is above the last
    floor row (the facade's wall face hides that one): heads 3,6,9,15,18,21,24.
    c beds per band, so 7c per wing; c=4 gives 9x31 and 28 beds. c must be at
    least 2: with one bed per band the beds fill the wing's only floor column.
  - One floor lamp per run of bands (the runs either side of the middle ways
    in), between the two middle beds of the band nearest the run's middle, or
    in that band's aisle by the wall when the band has only one gap (c = 2), as
    the gap is then the only way through: every other room has a lamp, and
    without one a wing showed at the bare night tint.

Grounds: K copies of grounds column 27 (the land just west of the plan) are
inserted at column 28 in every row, which carries the river, the path and the
street's ends west with it. Only grounds props at x >= 29 move by K. The six at
x = 28 stay: moved, two of them would land inside the nearest wing and compose
throws "stands off the grounds". The new columns then get the props of the
land the building spans, at the same x (repeated every span width when K is
wider), each only where it stands on the same ground as its original and off
the wings: without them the forest south of the street broke into a K-wide
strip of bare grass. They come after the original props, so those keep their
order.

Formatting: the repo's prettier (<repo>/node_modules/.bin/prettier) formats all
files, and the grounds keep one map row and one prop object per line, as
upstream wrote them (827 lines at d9551d3; json.dumps(indent=2) makes that 5,539
and prettier on that 3,364).

The check: packages/world/scripts/dorm-check.ts composes the new files (written
to a temporary directory, never into the checkout) against the compiled sprite
catalog and checks that it does not throw, that no cell is empty, that every
spot (each bed among them) can be walked to from the front door, that every
way into a wing is open on both sides, that the office's rooms are there under
their labels, and that the beds are exactly W * beds-per-wing and at least
N + spare. Nothing is replaced unless it passes.
"""
import argparse
import copy
import difflib
import fcntl
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# No bytecode cache beside the kit: it holds this computer's paths, in a folder meant to be shared.
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import office_config  # noqa: E402

WORLD = "packages/world"
PLAN = "packages/world/plans/main-street.json"
WING = "packages/world/rooms/dormitory.json"
CHECK = "packages/world/scripts/dorm-check.ts"
META = "packages/sprites/dist/meta.json"
PRETTIER = "node_modules/.bin/prettier"
TARGETS_TS = "apps/office/src/lib/floor/targets.ts"

# The two grounds files that take turns; the first is upstream's name.
SLOTS = ("grounds-main-street", "grounds-main-street-alt")
# Between writing the new grounds file and renaming the plan: one request reads
# rooms/ and plans/ within milliseconds, so this is a wide margin.
SETTLE = 0.5
# How long a run waits for another run on the same checkout.
LOCK_WAIT = 120
# Twelve wings is about 330 targets. More than that is likelier a broken
# targets file than a real workspace, and the office recomposes the whole world
# on every request.
MAX_WINGS = 12
# What targets.ts keeps for the Odds, used only if it cannot be read.
ODD_BEDS_FALLBACK = 4

# The halls' west wall in the base plan. The nearest wing's east wall lands on it.
WEST_EDGE = 1
# The wing's top wall row, level with the back wall of SEARCH (workspace at [2,10]).
WING_TOP = 10
# Bed rows start under the three-row back wall, and a band is head, blanket, aisle.
FIRST_HEAD = 3
BAND = 3
# Blankets cycle so a row of beds does not read as one long bed.
VARIANTS = [None, "rust", "sage"]
LAMP = "floor-lamp"


def say(*parts):
    print(*parts, flush=True)


def grounds_rel(gid):
    return f"{WORLD}/rooms/{gid}.json"


def other_slot(gid):
    return SLOTS[1] if gid == SLOTS[0] else SLOTS[0]


# ---------------------------------------------------------------- inputs


def count_targets(cfg):
    """Distinct non-empty handles, read the way the office reads them (targets.ts, /api/targets)."""
    path = Path(cfg["targetsJson"])
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        rows = doc["targets"]
        if not isinstance(rows, list):
            raise ValueError("targets is not a list")
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"cannot count targets in {path} ({e}); pass --targets N")
    handles = {t["handle"] for t in rows if isinstance(t, dict) and isinstance(t.get("handle"), str) and t["handle"]}
    return len(handles), path


def room_signs(cfg):
    """Plan room id -> its sign, from the config's `rooms`: the name the config gives a plan room
    (the first, in its order, if it gives two, which the check then refuses), and DORMITORY for
    the wings."""
    signs = {"dormitory": office_config.DORM_ROOM}
    for name, base_id in cfg["rooms"].items():
        signs.setdefault(base_id, name)
    return signs


def config_labels(base, signs):
    """The label of each base room, in base order: its sign when the config names its plan room,
    else the one base/ gives it (None for none)."""
    return [signs.get(r.get("room"), r.get("label")) for r in base["rooms"]]


def disk_labels(base, plan):
    """The labels the base rooms carry in a plan on disk, in base order: the plan's rooms start
    with the base's, in the same order. What drift() rebuilds with, so a room renamed in the
    config since the last run is a change to write, not a hand edit."""
    rooms = (plan or {}).get("rooms", [])
    return [rooms[i].get("label") if i < len(rooms) else r.get("label") for i, r in enumerate(base["rooms"])]


def office_needs(repo, cfg):
    """ODD_BEDS, from the office's targets.ts, and the (label, room) pairs a hunt's figure walks
    to, from the office config's `rooms`: what the office itself will use, every pair, since the
    check counts each room's seats from them.

    ODD_BEDS is read from the source so the two cannot drift apart; a checkout
    without the target figures needs none."""
    pairs = list(cfg["rooms"].items())
    path = repo / TARGETS_TS
    try:
        src = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return 0, [], f"no {TARGETS_TS}: no target figures in this checkout"
    beds = re.search(r"\bconst ODD_BEDS = (\d+)\b", src)
    if not beds:
        say(f"warning: could not read ODD_BEDS in {TARGETS_TS}; using {ODD_BEDS_FALLBACK}")
        return ODD_BEDS_FALLBACK, pairs, "fallback"
    return int(beds.group(1)), pairs, f"{TARGETS_TS}, rooms from the office config"


def footprints(repo):
    meta = json.loads((repo / META).read_text(encoding="utf-8"))["sprites"]
    return {name: tuple(d.get("footprint", (1, 1))) for name, d in meta.items()}


# ---------------------------------------------------------------- geometry


def west_halls(base):
    """The halls whose west wall is the building's west side: the wings open into these."""
    halls = [h for h in base.get("halls", []) if h["at"][0] == WEST_EDGE]
    if not halls:
        raise ValueError(f"base plan: no hall starts at x={WEST_EDGE}; the wings would have nothing to open into")
    return halls


def frame(base):
    """Wing height, ways in and bed bands, all from the base plan: what does not depend on beds per band."""
    halls = west_halls(base)
    bottom = max(halls, key=lambda h: h["at"][1] + h["size"][1])
    facade_row = bottom["at"][1] + bottom["size"][1] - 1
    height = facade_row - WING_TOP + 1
    # A way in must meet hall floor, so only rows strictly inside a hall count.
    openings = sorted(
        y - WING_TOP
        for h in halls
        for y in range(h["at"][1] + 1, h["at"][1] + h["size"][1] - 1)
        if WING_TOP < y < facade_row
    )
    if not openings or min(openings) < FIRST_HEAD or max(openings) > height - 2:
        raise ValueError(f"base plan: ways in {openings} fall outside the wing's floor rows 3..{height - 2}")
    heads = []
    head = FIRST_HEAD
    # The last floor row (height - 2) is hidden by the facade's face, so blankets stop above it.
    while head + 1 <= height - 3:
        if head not in openings and head + 1 not in openings:
            heads.append(head)
        head += BAND
    if not heads:
        raise ValueError(f"base plan: no band of beds fits between the ways in {openings}")
    return {"height": height, "facade_row": facade_row, "facade": bottom, "openings": openings, "heads": heads}


def beds_per_band(fr, beds_per_wing):
    bands = len(fr["heads"])
    if beds_per_wing % bands:
        raise ValueError(f"--beds-per-wing must be a multiple of {bands} (bands per wing), got {beds_per_wing}")
    if beds_per_wing < 2 * bands:
        raise ValueError(
            f"--beds-per-wing must be at least {2 * bands}: with one bed per band the beds "
            f"fill the wing's only floor column and nobody can reach them"
        )
    return beds_per_wing // bands


def building_span(base):
    """Columns from the halls' west wall to the building's east side: the land the grounds fill copies."""
    span = max(h["at"][0] + h["size"][0] for h in base.get("halls", [])) - WEST_EDGE
    if span < 1:
        raise ValueError("base plan: the halls have no width")
    return span


# ---------------------------------------------------------------- builders


def back_wall(c):
    """Rows 1-2 of a wing: window pairs centred, a wall tile between pairs and at least one at each end."""
    width = 2 * c + 1
    inner = width - 2
    pairs = max(0, (inner - 1) // 3)
    span = 3 * pairs - 1 if pairs else 0
    left = (inner - span) // 2
    row = "W" * left + "W".join(["NN"] * pairs) + "W" * (inner - span - left)
    return "W" + row + "W"


def lamp_spots(fr, c):
    """One lamp per run of bands, on the band nearest the run's middle.

    The gaps between pillows are the only way from one aisle to the next, so a
    lamp takes one (a bedside lamp) only while another gap is left: with two
    beds a band (c = 2) there is one gap, and the lamp stands in the band's
    aisle instead, by the west wall, which no way in and no bed uses."""
    runs = []
    for h in fr["heads"]:
        if runs and h - runs[-1][-1] == BAND:
            runs[-1].append(h)
        else:
            runs.append([h])
    col, dy = (2 * ((c + 1) // 2), 0) if c >= 3 else (1, 2)
    spots = []
    for run in runs:
        # A run's beds fill rows run[0] .. run[-1]+1, and a band's centre is head + 0.5.
        middle = (run[0] + run[-1] + 1) / 2
        fits = [h for h in run if h + dy not in fr["openings"]]
        if fits:
            spots.append([col, min(fits, key=lambda h: abs(h + 0.5 - middle)) + dy])
    return spots


def wing_template(fr, c):
    height, openings = fr["height"], set(fr["openings"])
    width = 2 * c + 1
    rows = ["W" * width, back_wall(c), back_wall(c)]
    for r in range(3, height - 1):
        rows.append("W" + "." * (width - 2) + ("." if r in openings else "W"))
    # Blank: the brick hall under the wings draws this row as the building front.
    rows.append(" " * width)
    props = []
    n = 0
    for head in fr["heads"]:
        for k in range(c):
            props.append({"sprite": "bed", "at": [1 + 2 * k, head]})
            blanket = {"sprite": "bed-blanket", "at": [1 + 2 * k, head + 1]}
            if VARIANTS[n % len(VARIANTS)]:
                blanket["variant"] = VARIANTS[n % len(VARIANTS)]
            props.append(blanket)
            n += 1
    # After the beds, so adding them moved no bed in the first wing; each lamp
    # stands in a gap between two pillows, which no bed is entered from.
    props += [{"sprite": LAMP, "at": at} for at in lamp_spots(fr, c)]
    return {
        "id": "dormitory",
        "name": "Dormitory",
        "wall": "wall-plaster",
        "floor": "carpet",
        "map": rows,
        "props": props,
    }


def moved(o, k):
    return {**o, "at": [o["at"][0] + k, o["at"][1]]}


def build_plan(base, fr, c, wings, k, grounds_id, labels=None):
    """The plan for `wings` wings. `labels`, one per base room in base order, replaces a base
    room's label where it differs (None keeps base/'s)."""
    plan = copy.deepcopy(base)
    plan["grounds"] = {**base["grounds"], "room": grounds_id}
    plan["halls"] = [moved(h, k) for h in base.get("halls", [])] + [
        {
            "at": [WEST_EDGE, fr["facade_row"]],
            "size": [k, 1],
            "floor": fr["facade"]["floor"],
            "wall": fr["facade"]["wall"],
        }
    ]
    rooms = [moved(r, k) for r in base["rooms"]]
    for r, label in zip(rooms, labels or ()):
        if label is not None and r.get("label") != label:
            r["label"] = label
    # Appended after the base rooms, so every existing room keeps its id (template#index).
    plan["rooms"] = rooms + [
        {"room": "dormitory", "at": [WEST_EDGE + k - 2 * c * (j + 1), WING_TOP], "label": "DORMITORY"}
        for j in range(wings)
    ]
    for key in ("props", "actors"):
        if key in base:
            plan[key] = [moved(p, k) for p in base[key]]
    return plan


def cells_of(at, size):
    return {(x, y) for x in range(at[0], at[0] + size[0]) for y in range(at[1], at[1] + size[1])}


def build_grounds(base_grounds, base, fr, k, grounds_id, feet):
    ml, mt = base["grounds"]["margin"][0], base["grounds"]["margin"][1]
    rows = base_grounds["map"]
    # The new columns copy the land just west of the plan, so there has to be some.
    if ml < 1 or any(len(r) <= ml for r in rows):
        raise ValueError(f"base grounds: need land west of the plan and rows wider than the margin ({ml})")
    g = copy.deepcopy(base_grounds)
    g["id"] = grounds_id
    g["map"] = [r[:ml] + r[ml - 1] * k + r[ml:] for r in rows]
    west = ml + WEST_EDGE
    props = [moved(p, k) if p["at"][0] >= west else p for p in base_grounds["props"]]
    taken = set().union(*(cells_of(p["at"], feet.get(p["sprite"], (1, 1))) for p in props))
    # The wings and the brick front under them: never grounds.
    wings = cells_of([west, mt + WING_TOP], [k + 1, fr["facade_row"] - WING_TOP + 1])
    span = building_span(base)
    for p in base_grounds["props"]:
        (x, y), size = p["at"], feet.get(p["sprite"], (1, 1))
        if x < west or x + size[0] > west + span:
            continue
        # Every new column is column ml-1 again, so a copy only goes where its
        # original stood on that same ground: no reeds on the lawn, no tree in the river.
        if any(rows[cy][cx] != rows[cy][ml - 1] for cx, cy in cells_of(p["at"], size)):
            continue
        nx = x
        while nx + size[0] <= ml + k:
            spot = cells_of([nx, y], size)
            if not spot & taken and not spot & wings:
                props.append({**p, "at": [nx, y]})
                taken |= spot
            nx += span
    g["props"] = props
    return g


def build(base, base_grounds, fr, c, wings, grounds_id, feet, labels=None):
    k = 2 * c * wings
    return (
        build_plan(base, fr, c, wings, k, grounds_id, labels),
        wing_template(fr, c),
        build_grounds(base_grounds, base, fr, k, grounds_id, feet),
    )


# ---------------------------------------------------------------- text


def plan_text(plan):
    # The grounds line stays on one line, as upstream wrote it: prettier keeps an
    # object inline when its first key shares the brace's line.
    parts = []
    for key, value in plan.items():
        if key == "grounds":
            text = json.dumps(value, ensure_ascii=False)
        else:
            text = json.dumps(value, indent=2, ensure_ascii=False).replace("\n", "\n  ")
        parts.append(f"  {json.dumps(key)}: {text}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def template_text(g):
    # One map row and one prop per line, so a change to a room template is a readable diff.
    parts = []
    for key, value in g.items():
        if key == "map":
            text = "[\n" + ",\n".join(f"    {json.dumps(r)}" for r in value) + "\n  ]"
        elif key == "props":
            lines = (
                "    { " + ", ".join(f"{json.dumps(pk)}: {json.dumps(pv)}" for pk, pv in p.items()) + " }"
                for p in value
            )
            text = "[\n" + ",\n".join(lines) + "\n  ]"
        else:
            text = json.dumps(value, indent=2, ensure_ascii=False).replace("\n", "\n  ")
        parts.append(f"  {json.dumps(key)}: {text}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def wing_text(w):
    return json.dumps(w, indent=2) + "\n"


def prettier(repo, rel, text):
    """Formats as the repo would, reading its config from the file's real path."""
    out = subprocess.run(
        [str(repo / PRETTIER), "--stdin-filepath", str(repo / rel)],
        input=text, capture_output=True, text=True, cwd=repo,
    )
    if out.returncode:
        sys.exit(f"prettier failed on {rel}:\n{out.stderr}")
    return out.stdout


# ---------------------------------------------------------------- disk


def read_text(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def parse(rel, text):
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError as e:
        sys.exit(f"{rel} on disk is not JSON ({e}); fix or restore it first")


def put(path, text):
    """Replaces path in one rename. The temporary name does not end in .json, so
    the office's loaders never list a half-written file."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def lock(repo):
    """One run per checkout at a time. flock on the directory, which no run
    replaces, so no lock file is left in the checkout; the kernel drops it when
    the process ends, however it ends."""
    fd = os.open(repo / WORLD, os.O_RDONLY)
    deadline = time.monotonic() + LOCK_WAIT
    told = False
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            if time.monotonic() > deadline:
                sys.exit(f"another gen_dorm run has held {repo / WORLD} for {LOCK_WAIT} s; giving up")
            if not told:
                say("another gen_dorm run is writing this checkout; waiting for it")
                told = True
            time.sleep(0.2)


def clean_temps(repo):
    # A run killed between writing and renaming leaves its temporary file. Under
    # the lock no other run is writing, so any of ours is left over.
    for d, pattern in (("plans", ".main-street.json.*.tmp"), ("rooms", ".dormitory.json.*.tmp"),
                       ("rooms", ".grounds-main-street*.json.*.tmp")):
        for t in (repo / WORLD / d).glob(pattern):
            t.unlink(missing_ok=True)


def run_check(repo, plan_txt, room_txts, extra):
    """dorm-check on copies in a temporary directory, never in the checkout."""
    with tempfile.TemporaryDirectory(prefix="gen_dorm-") as d:
        plan_path = Path(d) / "plan.json"
        plan_path.write_text(plan_txt, encoding="utf-8")
        args = ["node", CHECK, "--plan", str(plan_path)]
        for i, text in enumerate(room_txts):
            p = Path(d) / f"room{i}.json"
            p.write_text(text, encoding="utf-8")
            args += ["--room", str(p)]
        out = subprocess.run(args + extra, capture_output=True, text=True, cwd=repo)
    sys.stdout.write(out.stdout)
    sys.stdout.flush()
    sys.stderr.write(out.stderr)
    sys.stderr.flush()
    return out.returncode == 0


# ---------------------------------------------------------------- hand edits


def live_params(plan, wing, bands):
    """(wings, beds per wing, grounds id) of the layout on disk, or None when it is not one this script writes."""
    if not plan or not wing or not wing.get("map"):
        return None
    wings = sum(1 for r in plan.get("rooms", []) if r.get("room") == "dormitory")
    width = max(len(row) for row in wing["map"])
    if not wings or width < 3 or width % 2 == 0:
        return None
    return wings, (width - 1) // 2 * bands, (plan.get("grounds") or {}).get("room")


def drift(base, base_grounds, fr, feet, live):
    """How the files on disk differ from what this script writes for that same layout, as diffs."""
    params = live_params(live["plan"], live["wing"], len(fr["heads"]))
    if params is None:
        return ["the layout on disk is not one this script wrote (no dormitory wings it would stamp)"], None
    wings, bpw, gid = params
    try:
        c = beds_per_band(fr, bpw)
        plan, wing, grounds = build(base, base_grounds, fr, c, wings, gid, feet,
                                    disk_labels(base, live["plan"]))
    except ValueError as e:
        return [f"the layout on disk is not one this script writes now ({e})"], params
    out = []
    for rel, mine, theirs, fmt in (
        (PLAN, plan, live["plan"], plan_text),
        (WING, wing, live["wing"], template_text),
        (grounds_rel(gid), grounds, live["grounds"].get(gid), template_text),
    ):
        if theirs is None:
            out.append(f"{rel}: missing")
        elif theirs != mine:
            lines = list(difflib.unified_diff(
                fmt(theirs).splitlines(), fmt(mine).splitlines(),
                f"{rel} (on disk)", f"{rel} (this script, same layout)", n=1, lineterm=""))
            more = f"\n  ... {len(lines) - 40} more lines" if len(lines) > 40 else ""
            out.append("\n".join(lines[:40]) + more)
    return out, params


# ---------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=HERE.parent,
                    help="the office checkout (default: the one this file is in)")
    ap.add_argument("--config", help="the office config (default: BB_OFFICE_CONFIG, else "
                                     "~/.config/bugbounty-office/config.json)")
    ap.add_argument("--targets", type=int, help="figures that need a bed (default: the handles in the targets file)")
    ap.add_argument("--beds-per-wing", type=int, default=28)
    ap.add_argument("--spare", type=int, default=8, help="beds over the targets, at least the office's ODD_BEDS")
    ap.add_argument("--max-wings", type=int, default=MAX_WINGS, help=f"refuse more wings than this (default {MAX_WINGS})")
    ap.add_argument("--base", type=Path, default=HERE / "base", help="the frozen plan and grounds (default: base/ here)")
    ap.add_argument("--force", action="store_true", help="replace files on disk that differ from this script's own output")
    ap.add_argument("--reshape", action="store_true", help="the office is stopped: let the wing's shape change")
    ap.add_argument("--dry-run", action="store_true", help="build and check, write nothing")
    a = ap.parse_args()

    repo = a.repo.resolve()
    for rel in (PLAN, CHECK, PRETTIER):
        if not (repo / rel).exists():
            sys.exit(f"{repo}: no {rel}; is this the office checkout?")
    if not (repo / META).exists():
        sys.exit(f"{repo}: no {META}; compile the sprites first (npm run build -w @oddboro/sprites)")
    try:
        cfg = office_config.load(a.config)
    except office_config.ConfigError as e:
        sys.exit(f"gen_dorm: {e}")
    if a.targets is None:
        n, source = count_targets(cfg)
    else:
        n, source = a.targets, "--targets"
    odd_beds, rooms_needed, needs_from = office_needs(repo, cfg)
    if n < 0 or a.beds_per_wing < 1 or a.max_wings < 1:
        sys.exit("--targets must be >= 0, --beds-per-wing and --max-wings >= 1")
    if a.spare < odd_beds:
        sys.exit(f"--spare must be at least {odd_beds}: the office keeps that many beds for the Odds ({TARGETS_TS})")

    base = json.loads((a.base / "main-street.base.json").read_text(encoding="utf-8"))
    base_grounds = json.loads((a.base / "grounds.base.json").read_text(encoding="utf-8"))
    try:
        fr = frame(base)
        c = beds_per_band(fr, a.beds_per_wing)
        building_span(base)
    except ValueError as e:
        sys.exit(str(e))
    need = n + a.spare
    wings = max(1, math.ceil(need / a.beds_per_wing))
    if wings > a.max_wings:
        sys.exit(
            f"{n} targets need {wings} wings, more than --max-wings {a.max_wings} "
            f"(about {a.max_wings * a.beds_per_wing - a.spare} targets). Is {source} right? "
            f"Pass a larger --max-wings to build it anyway."
        )
    k = 2 * c * wings
    beds = wings * a.beds_per_wing
    feet = footprints(repo)

    fd = lock(repo)
    try:
        # A dry run removes nothing either, not even a killed run's leftovers.
        if not a.dry_run:
            clean_temps(repo)
        live = {"plan": parse(PLAN, read_text(repo / PLAN)), "wing": parse(WING, read_text(repo / WING))}
        active = ((live["plan"] or {}).get("grounds") or {}).get("room") or SLOTS[0]
        disk = {rel: read_text(repo / rel) for rel in (PLAN, WING, *(grounds_rel(g) for g in {active, *SLOTS}))}
        live["grounds"] = {g: parse(grounds_rel(g), disk[grounds_rel(g)]) for g in {active, *SLOTS}}

        # The new grounds keep the file the live plan uses when they come out the
        # same; otherwise they go to the other one, and the plan's rename switches.
        new_wing = wing_template(fr, c)
        texts = {WING: prettier(repo, WING, wing_text(new_wing))}
        same = prettier(repo, grounds_rel(active), template_text(build_grounds(base_grounds, base, fr, k, active, feet)))
        target = active if same == disk[grounds_rel(active)] else other_slot(active)
        texts[grounds_rel(target)] = same if target == active else prettier(
            repo, grounds_rel(target), template_text(build_grounds(base_grounds, base, fr, k, target, feet)))
        labels = config_labels(base, room_signs(cfg))
        texts[PLAN] = prettier(repo, PLAN, plan_text(build_plan(base, fr, c, wings, k, target, labels)))
        spare_slot = other_slot(target)
        texts[grounds_rel(spare_slot)] = same if spare_slot == active else prettier(
            repo, grounds_rel(spare_slot), template_text(build_grounds(base_grounds, base, fr, k, spare_slot, feet)))

        diffs, params = drift(base, base_grounds, fr, feet, live) if live["plan"] else ([], None)
        live_wings = params[0] if params else 0
        live_map = (live["wing"] or {}).get("map")
        stamps_wing = any(r.get("room") == "dormitory" for r in (live["plan"] or {}).get("rooms", []))
        reshape = bool(live_map) and stamps_wing and live_map != new_wing["map"]

        seats = max(0, beds - odd_beds)
        say(
            f"targets {n} ({source}) + spare {a.spare} = {need} beds needed\n"
            f"wings {live_wings or '-'} -> {wings} of {a.beds_per_wing} beds "
            f"({2 * c + 1}x{fr['height']}), K = {k}, {beds} beds; ways in at wing rows {fr['openings']}, "
            f"bed rows {fr['heads']}, lamps at {lamp_spots(fr, c)}\n"
            f"seating: the office keeps {odd_beds} beds for the Odds ({needs_from}) and seats up to {seats} "
            f"targets: {min(n, seats)} of {n}, room for {max(0, seats - n)} more before one is left off"
        )
        need_rooms = [arg for name, b in rooms_needed for arg in ("--need-room", f"{b}={name}")]
        ok = run_check(repo, texts[PLAN], [texts[WING], texts[grounds_rel(target)]],
                       ["--expect-rest", str(beds), "--need", str(need), *need_rooms])
        # A wing whose props alone change is renamed before the plan, so for a
        # moment the plan on disk stamps the new wing: that layout must hold too.
        # Its rooms only, not their signs: a renamed room keeps its old sign until the plan's rename.
        if ok and texts[WING] != disk[WING] and not reshape and disk[PLAN] and texts[PLAN] != disk[PLAN]:
            say("the moment between the wing's rename and the plan's (the plan on disk, the new wing):")
            ok = run_check(repo, disk[PLAN], [texts[WING]],
                           [arg for _, b in rooms_needed for arg in ("--need-room", b)])
        if not ok:
            sys.exit("check failed: nothing replaced")

        changes = [rel for rel in (grounds_rel(target), WING, PLAN, grounds_rel(spare_slot)) if texts[rel] != disk.get(rel)]
        before = (live_wings * len((live["wing"] or {}).get("props", []))) if params else None
        after = wings * len(new_wing["props"])
        if changes and before is not None and before != after:
            say("note: the wings' props change in number, so every hall and garden prop gets a new id; "
                "a lamp switched off there comes back on (see Prop ids in --help)")
        stop = []
        if diffs and not a.force:
            stop.append("the files on disk are not what this script would write for the layout they hold:\n"
                        + "\n".join(diffs)
                        + "\nMove a hand edit into base/ first, or pass --force if base/ or this script "
                          "changed and the difference above is what you meant.")
        elif diffs:
            say(f"--force: replacing {len(diffs)} file(s) that differ from this script's own output")
        if reshape and not a.reshape:
            stop.append("the wing's shape changes, and the plan that stamps it cannot switch with it in one "
                        "rename: stop the office (npm run dev), then run this again with --reshape")
        if a.dry_run:
            say("dry run: would write " + (", ".join(changes) if changes else "nothing"))
        if stop:
            sys.exit("\n".join(stop))
        if a.dry_run:
            return

        if target != active:
            put(repo / grounds_rel(target), texts[grounds_rel(target)])
            say(f"wrote {grounds_rel(target)} (not in use yet)")
            time.sleep(SETTLE)
        for rel in (WING, PLAN):
            if texts[rel] == disk[rel]:
                say(f"unchanged {rel}")
            else:
                put(repo / rel, texts[rel])
                say(f"wrote {rel}")
        # Nothing uses this one now, so bringing it level is safe at any moment.
        if texts[grounds_rel(spare_slot)] != disk.get(grounds_rel(spare_slot)):
            put(repo / grounds_rel(spare_slot), texts[grounds_rel(spare_slot)])
            say(f"wrote {grounds_rel(spare_slot)} (the spare, now the same as the one in use)")
        if target == active:
            say(f"unchanged {grounds_rel(target)} (in use)")
        if active not in SLOTS:
            say(f"note: {grounds_rel(active)} is no longer used; remove it while the office is stopped")
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()

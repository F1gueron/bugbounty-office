# Bug-bounty office

A pixel office for your bug-bounty workspace, built on Oddboro (the rest of this repo). Every
program you hunt is a figure asleep in the office's dormitory. When a Claude Code session starts
hunting that program, its figure gets up and walks to the room of what the session is doing
(SEARCH, or the room your config gives the Claude Code subagent it runs), and it goes back to bed
when the session ends. The Targets tab lists every program with its open jobs and next step, and
its Hack button starts a hunt on a program in Terminal.

> **Authorized testing only.** Hunt only programs whose rules you accepted, only inside each
> program's scope, and within its rate limits. The office itself never sends a request to a
> target, but the hunts it starts do. Read [Safety](#safety) before you press Hack.

## How it fits together

```
your workspace                     this kit                     the office (127.0.0.1:4500)
targets/<handle>/STATUS.md   -->   export.py   --> targets.json  --> Targets tab, one figure per program
targets/<handle>/reports/          (reads folders, never the network)
targets/<handle>/candidates/
running `claude` processes   -->   live.py     --> who is hacking --> figures get up and walk to rooms
                                   (ps, lsof, Claude Code's own session files)
                                   Hack button --> Terminal: cd <workspace> && claude ... "<prompt>"
```

The office reads two things and runs one: it serves the targets file that `export.py` wrote, runs
the detector (`live.py`) every few seconds while a page is open, and, when you press Hack, opens a
Terminal window that runs Claude Code in your workspace. Everything the office knows about your
setup comes from one config file.

## What you need

- macOS for the Hack button: it relies on `lockf` and Terminal.app. The floor, the Targets tab and
  the detector are written for macOS too (`ps`, `lsof`); elsewhere the Hack button refuses with a
  503 and says why.
- Node 24 or later, and npm, to run the office.
- Python 3.9 or later for the kit (macOS's own `/usr/bin/python3` works). Standard library only.
- Claude Code, as `claude` on your shell's PATH, for the hunts. See [The default prompt](#the-default-prompt)
  for the version and the trusted workspace it needs.
- A bug-bounty workspace: a folder with one folder per program (see [Your workspace](#your-workspace)).
- Oddboro stopped, if you also run it: this office keeps its data in Oddboro's home folder,
  `~/.oddboro`, and answers on Oddboro's port, 4500 (see the main
  [README](../README.md#quick-start)).

## Setup

1. Install the office as the main [README](../README.md#quick-start) says:
   `npm install --no-audit --no-fund`, then `npm run sprites`. (`npm run setup`, Oddboro's own
   installer, works too; the main README says what else it does. Its login service hands the
   office only `PATH` and `HOME` from your shell, so with it keep your config at the default
   path: see [The config](#the-config).)
2. In the office's first-run wizard, choose the **Main Street** office: the dormitory and the rooms
   below are built on it. The wizard may also offer an Odd that reads and sorts your email; check
   whether it is selected. Bug-bounty mail (one-time codes, messages from programs) is sensitive,
   so leave it out unless you want an AI worker reading it.
3. Write your config:

   ```sh
   mkdir -p ~/.config/bugbounty-office
   cp bugbounty/config.example.json ~/.config/bugbounty-office/config.json
   ```

   Set `workspace` to your bug-bounty folder, and read the `launch` section: it is what the Hack
   button runs. The example sets `launch.terminal` to `false`, so at first the button opens
   nothing and shows the whole line it would run; set it to `true` once the prompt and the
   permission mode are what you want.

4. Write the targets file and size the dormitory, then start the office:

   ```sh
   python3 bugbounty/export.py      # targets/ -> ~/.bugbounty-office/targets.json
   python3 bugbounty/gen_dorm.py    # one bed per program, more wings as programs come in
   npm run dev                      # or: bugbounty/start-office.sh, which does all three and opens it
   ```

   Turborepo, which `npm run dev`, `npm test`, `npm run lint`, `npm run check-types` and
   `npm run build` go through, sends anonymous usage telemetry and checks for a newer version of
   itself unless told not to. `start-office.sh` tells it (`TURBO_TELEMETRY_DISABLED=1` and
   `TURBO_NO_UPDATE_NOTIFIER=1`); export both before you run one of those yourself. npm's own
   weekly check for a newer npm is off for every npm command run in this checkout, the ones
   Turborepo starts for each task included: its `.npmrc` says `update-notifier=false`.

To try it before pointing it at your own work, copy the example workspace out of this checkout
first, and point the config at the copy:

```sh
cp -R bugbounty/example-workspace ~/bugbounty-example
```

Set `"workspace": "~/bugbounty-example"`, and
`"stats": {"reportsCsv": "stats/reports.csv", "programsCsv": "stats/programs.csv"}` to see the
numbers too. It holds three made-up programs: one with a report to send, one with a finding to
check again and a question from the program (the question comes from the reports CSV, so only
with `stats` set), and one with nothing open. Never hunt a real program in a workspace inside this
checkout: its notes would land in files git tracks, and a push could publish them.

Run the exporter again whenever your programs change (`start-office.sh` does it each time). The
Targets tab has a Reload button, and the floor seats new figures on the next page load.

## Your workspace

The kit reads a workspace laid out like this. The names are the kit's own convention, and a
program needs none of the files.

```
<workspace>/
  CLAUDE.md                      your rules for every hunt: scope, rate limits, how to take notes
  targets/
    <handle>/                    one folder per program, named by its handle
      STATUS.md                  where the program stands
      reports/                   reports waiting to be sent; move one into reports/sent/ once sent
      candidates/                findings to check again; move one into a folder inside it when done
```

- **A program's folder is named by its handle**: letters, digits, `_`, `.` and `-`, starting with
  a letter or a digit, at most 100 characters. Any other folder is not a program, and `export.py`
  skips it, with a warning unless its name starts with `_` or `.` (a folder kept beside the
  programs on purpose). The exporter, the detector and the Hack button take the same names, so
  every program on the floor can be hacked. A symlink is another name for a program with its own
  folder.
- **STATUS.md**: the first `# ` heading names the program in the tab (unless the programs CSV
  names it); the text under `## Next step` shows on its card; text under `## Blocked` marks it
  blocked and says why.
- **Jobs.** What is on disk gives a program its open jobs, each in a room: a `.md` file right in
  `reports/` is a REPORTS job, a file right in `candidates/` is a VERIFY job, a report the program
  asked about (from the optional reports CSV) is a NEEDS MORE INFO job, and a program with none of
  those has its SEARCH job. Files in a folder inside `reports/` or `candidates/` count for nothing.
  The main job is the one whose room `rooms` lists first, the room closest to money: the Targets
  tab's row names it, and the room chips count programs by it. Jobs never move anybody on the
  floor: only a live session does (see [The rooms](#the-rooms)).
- **A request log**, if your setup keeps one: a file in each program folder with one JSON object
  per line for each request a hunt sent, its time in `ts`. Name it in the config's `requestLog`
  (such as `"logs/requests.jsonl"`) and the detector also uses it to tell which program a session
  works on. Nothing needs it.

The office never writes into your workspace.

## The config

One JSON file: `$BB_OFFICE_CONFIG` if set, else `~/.config/bugbounty-office/config.json`, else the
defaults in `bugbounty/defaults.json`. `$BB_OFFICE_CONFIG` must be an absolute path (or start with
`~/`): the office and the tools run from different folders. The office and the kit's Python tools
read the same file under the same rules. A file that is there but wrong stops the bug-bounty
routes and the tools with a message naming the file and the key: the office never falls back to
the defaults behind your back. The office reads it on every request, so an edit applies at once.
`python3 bugbounty/office_config.py` prints the settings in use, in their own order.

An office that `npm run setup`'s login service started is the exception. That service starts the
office without Turborepo and hands it only `PATH` and `HOME` from your shell
(`apps/office/scripts/office-service.ts`), so that office reads
`~/.config/bugbounty-office/config.json`, or the defaults, whatever `$BB_OFFICE_CONFIG` says in
your shell, and `OFFICE_LIVE_IGNORE` and `OFFICE_LIVE_STATE` do not reach its detector. With that
service, keep your config at `~/.config/bugbounty-office/config.json`, so that the office and the
tools you run read the same file.

Every key is optional. `detector`, `exporter`, `stats` and `launch` merge into their defaults key
by key; any other key you give replaces its default whole. Keys that start with `_` or `$` are
notes and ignored. Paths may start with `~/`.

| key                     | default                                           | what it is                                                                                                                            |
| ----------------------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `workspace`             | `~/bugbounty`                                     | Your bug-bounty folder. Hunts start here, so its CLAUDE.md, skills and hooks apply to them.                                           |
| `targetsDir`            | `targets`                                         | The folder of program folders, inside the workspace.                                                                                  |
| `targetsJson`           | `~/.bugbounty-office/targets.json`                | What `export.py` writes and the office serves.                                                                                        |
| `liveJson`              | `~/.bugbounty-office/live.json`                   | Where the detector leaves its last answer.                                                                                            |
| `requestLog`            | `null`                                            | Optional: a request log's path inside each program folder, such as `logs/requests.jsonl`. See [Your workspace](#your-workspace).      |
| `detector.command`      | `python3 <repo>/bugbounty/live.py --json --write` | What the office runs, in the workspace, to learn who is hacking. A list of words; `<repo>` is this checkout.                          |
| `detector.allSessions`  | unset                                             | Only for a detector that is not a Python script like `live.py`: the command the Hack guard runs to list every session, idle ones too. |
| `exporter.command`      | `python3 <repo>/bugbounty/export.py`              | What writes `targetsJson`. `start-office.sh` runs it in the workspace; the Targets tab shows it when the file is missing.             |
| `stats.reportsCsv`      | `null`                                            | Optional: your reports, for the tab's numbers. See [HackerOne numbers](#hackerone-numbers).                                           |
| `stats.programsCsv`     | `null`                                            | Optional: program names, whether they pay, whether submissions are open.                                                              |
| `stats.aliases`         | `{}`                                              | Folder name to HackerOne handle, for folders named otherwise.                                                                         |
| `launch.terminal`       | `true`                                            | `false`: the Hack button opens nothing, and shows the whole line to start the hunt yourself.                                          |
| `launch.model`          | unset                                             | Passed as `--model` when set.                                                                                                         |
| `launch.effort`         | unset                                             | Passed as `--effort` when set.                                                                                                        |
| `launch.permissionMode` | `default`                                         | Passed as `--permission-mode`. See [Safety](#safety).                                                                                 |
| `launch.prompt`         | see below                                         | The hunt's first message. `{handle}` becomes the program's handle, `{targetsDir}` the targets folder.                                 |
| `rooms`                 | the five below                                    | Room name to the plan room it stands for, the one closest to money first.                                                             |
| `agents`                | `{}`                                              | Claude Code agent type to the room its work shows in. See below.                                                                      |
| `programPatterns`       | `[]`                                              | More ways for the detector to read a program's handle from a session's prompt. See below.                                             |

The office runs the detector, the exporter (in `start-office.sh`) and the Hack guard's detector in
the workspace, so a relative path in those commands is relative to the workspace. It passes the
detector `BB_OFFICE_CONFIG`, the config it read, so a detector of your own reads the same
workspace, `liveJson` and the rest from it, as `live.py` does.

`npm run dev`, which `start-office.sh` runs too, starts the office through Turborepo, and
Turborepo hands a task only a few system variables (`HOME`, `PATH` and the like) and the ones
`turbo.json` names. Its `dev` task names the kit's own, `BB_OFFICE_CONFIG`, `OFFICE_LIVE_STATE` and
`OFFICE_LIVE_IGNORE`, and the two the Hack button hands Terminal, `SSH_AUTH_SOCK` and
`__CF_USER_TEXT_ENCODING`. A detector of your own that reads another variable needs it named there.
An office that `npm run setup`'s login service started gets none of the kit's three: see
[The config](#the-config).

### The default prompt

```
/goal Find a valid, in-scope, reportable vulnerability in {handle}. Work only within the program's published scope and rules; notes live in {targetsDir}/{handle}/.
```

`/goal` is a Claude Code command that keeps a session working until its condition holds. This
office was written against Claude Code 2.1.332, which has it, but Claude Code can leave it off, and
it runs only in a workspace you have trusted and where hooks are allowed: open your workspace in
Claude Code once, and trust it, before your first Hack. If your Claude Code has no `/goal`, set
`launch.prompt` to the same words without it; the detector finds the hunt by its prompt either way.

The prompt reaches `claude` as one argument: the launch script holds it in single quotes, where a
shell expands nothing. It may not start with `-`, and `model`, `effort` and `permissionMode` must
be single plain words, so none of them can turn into another flag.

### The rooms

The default rooms, and the plan rooms of the Main Street office they use. A program's jobs decide
where the Targets tab lists it; a person on the floor stands only in the room of a live session.

| room            | plan room    | the Targets tab lists here                                 | a person stands here                                 |
| --------------- | ------------ | ---------------------------------------------------------- | ---------------------------------------------------- |
| NEEDS MORE INFO | `nmi-office` | a program that asked you a question (from the reports CSV) | while its session runs an agent you map to this room |
| REPORTS         | `mail-room`  | a program with a report waiting to be sent                 | while its session runs an agent you map to this room |
| VERIFY          | `library`    | a program with a finding to check again                    | while its session runs an agent you map to this room |
| SEARCH          | `workspace`  | every other program                                        | during every other live session                      |
| DORMITORY       | `dormitory`  |                                                            | while nobody hunts the program                       |

So with the default `agents` (none), every live session stands in SEARCH, whatever jobs its program
has. The plan has four more rooms with seats for hunts, for the rooms of your own agents:
`lobby`, `workspace-east`, `break-room` and `kitchen`.

`agents` maps Claude Code subagent types your workspace defines (in `.claude/agents/`) to rooms:
while a session runs one of them, its figure stands in that room. A session running none of them
stays in SEARCH. `rooms` replaces the defaults whole, so list every room you want, for example:

```json
"rooms": {
  "NEEDS MORE INFO": "nmi-office",
  "REPORTS": "mail-room",
  "VERIFY": "library",
  "RECON": "workspace-east",
  "SEARCH": "workspace"
},
"agents": { "reviewer": "REPORTS", "recon-helper": "RECON" }
```

`rooms` must name SEARCH, and DORMITORY is always `dormitory`, the plan room the beds are in (added
when you leave it out). The order of `rooms` is the order of money: it picks a program's main job,
and the room a figure stands in when two sessions share a program. The name is the room's sign on
the floor: to rename a room, give its plan room a new name in `rooms`. `gen_dorm.py` relabels the
plan on its next run, and `export.py` files that room's jobs under the new name; a job whose plan
room your `rooms` leave out (no room on `mail-room`, say) goes to SEARCH. Two jobs of one program
can then share a room, and its card lists both. Give each plan room one name: its sign can read
only one, and `gen_dorm.py` refuses a plan room with two. A room you add needs a room of that id on
the plan; `gen_dorm.py` checks each one is there, with the seats its hunts need.

### Program patterns

The detector reads a session's program from its prompt with the pattern of `launch.prompt` (always
added, so a hunt the Hack button started is always found) and the patterns in `programPatterns`,
and no others. They are Python regular expressions. Each is searched in a session's prompt as `ps`
prints it (its words joined by single spaces, a newline as `\012`), and its group named `handle`,
else its first group, is the program. Start one with `^` to match only where a prompt starts, so a
handle mentioned in passing does not count. Add one for the prompts you start hunts with yourself;
for example, prompts that start with `audit <handle>`:

```json
"programPatterns": ["(?i)^\\s*audit\\s+(?P<handle>[A-Za-z0-9_.-]+)"]
```

## How waking works

`live.py` decides who is hacking from running processes, not from files, because files keep
changing after a session stops and stay quiet while a session waits on its subagents:

1. **Alive**: a `claude` process (from `ps`) whose working folder (from `lsof`) is the workspace,
   under it, or in a git worktree of it (a linked worktree whose shared `.git` is the workspace's
   own, as tools that give each session its own worktree make them).
2. **Which program**: from its prompt, by the patterns above; else from the program folders the
   session wrote to, as its last 15 minutes show them, else its last hour: a session that moves to
   another program shows the one it works on now. Reading a program's files does not count as
   hunting it.
3. **Which room**: the Claude Code subagent running now, mapped through `agents`, else SEARCH.
4. **Awake**: some activity in the last 45 minutes. A session that is open but quiet (waiting for a
   captcha, a question, a permission) is listed apart as `idle`, and its figure sleeps.
5. Two sessions on one program show as `sessions: 2`.

The office runs it at most once every 8 seconds, whoever asks. If it fails, the office keeps the
last answer for a minute and says it cannot tell. After that the Targets tab shows nobody hacking,
the figures stay where they were, and the Hack button stays refused, until the detector answers
again. A workspace with no program folder is an error, never "nobody is hunting". The session ids
you list in `OFFICE_LIVE_IGNORE` (comma separated) are ignored, and so are sessions working on the
office itself: those where at least a fifth of the last hour's tool uses touch this checkout
(outside the workspace), the kit's own tools or the office's files. One such use is not enough, so
a hunt that runs the exporter now and then is still a hunt.

The detector reads only the structure of Claude Code's session files (record types, times, tool
names, agent types, and program folder names inside tool inputs). It never copies or prints what
you or Claude wrote. It reads them under `~/.claude` only (`projects/` and `sessions/`): a session
started with `CLAUDE_CONFIG_DIR` set keeps them in that folder instead, so the detector sees only
its process and, if you keep one, the request log. Without a log line, that session's figure gets
up only when its prompt names the program, and goes back to bed 45 minutes after it started.

Two selftests build fake workspaces and check the rules their docstrings list: the detector's on
a fake machine with a fake process table, the exporter's on a copy of the example workspace.
Neither reads your real sessions or files.

```sh
python3 bugbounty/live_selftest.py
python3 bugbounty/export_selftest.py
python3 bugbounty/live.py --explain      # why each claude process is awake or not
```

## The Hack button

`POST /api/targets/hack {"handle": "<handle>", "launch": true}`, sent by the button on a program's
card. It writes `~/.bugbounty-office/launch/<handle>-<time>.sh` and opens it in Terminal.app. The
script quotes every word:

```sh
#!/bin/zsh
cd '<workspace>' || exit 1
unset <21 variable names, below>
exec '/usr/bin/lockf' '-k' '-t' '5' '<home>/.bugbounty-office/locks/<handle>.lock' 'claude' '--permission-mode' 'default' '<prompt>'
```

The `unset` line names 21 variables (`SESSION_VARS` in
`apps/office/src/routes/api/targets/hack/+server.ts`): those a Claude Code session sets for the
commands it runs, such as `CLAUDECODE` and `CLAUDE_CODE_SESSION_ID`, which a Terminal started from
inside a session would hand on, and also `CLAUDE_CONFIG_DIR`, `CLAUDE_EFFORT`,
`CLAUDE_CODE_DISABLE_AUTO_MEMORY`, `CLAUDE_CODE_DISABLE_CLAUDE_MDS`, `BUN_OPTIONS`, `TRACEPARENT`
and `AI_AGENT`. It clears them even when your shell profile sets them, so a hunt the office starts
always runs on `~/.claude`, and no variable from your profile turns off its CLAUDE.md files or its
auto-memory.

The hunt is a process of its own: it keeps running when the office stops. Before anything opens,
the office makes every one of these checks, and the first that fails refuses the launch:

- **400** if the handle is not a program handle (see [Your workspace](#your-workspace)), is not a
  program in the targets file, or has no folder of its own.
- **409** if a hunt started from the office still holds the program's lock. `lockf` holds it for as
  long as that Claude Code runs, and it outlives an office restart.
- **409** if the detector, run at the click and counting idle sessions too, finds a Claude Code
  session on the program, however it was started.
- **409** if this office launched the program less than 10 minutes ago.
- **503** if it cannot tell: the lock check or the detector failed. Not knowing never lets a
  launch through.
- **500** if the config is broken, with the file and the key in the message.

Without `"launch": true` it is a dry run: the same checks, then the command, and the office
writes and opens nothing (the detector the check runs may update its own state file, as it does
on every run). With `launch.terminal: false` every click is such a dry run, and the tab shows the
whole line to start the hunt yourself:

```sh
cd '<workspace>' && mkdir -p -m 700 '<home>/.bugbounty-office/locks' && '/usr/bin/lockf' '-k' '-t' '5' '<home>/.bugbounty-office/locks/<handle>.lock' 'claude' ... '<prompt>'
```

Run it exactly as shown (the tab gives real paths): without the `cd` the hunt runs without the
workspace's rules and hooks and the detector does not see it, and without `lockf` nothing stops a
second hunt on the program.

When the office has to start Terminal, it starts it with a clean environment (only what macOS
gives an app started from the Dock). A Terminal that is already running keeps its own, and the
launch script still unsets the 21 variables above. Every program the Hack route runs is named by
its full path. A bare program name in `detector.command` (the default `python3`) or
`detector.allSessions` is found in the system's own PATH, `/usr/bin:/bin:/usr/sbin:/sbin`, by both
routes, never in the office's, which holds `node_modules` folders: name any other interpreter by
its full path.

`GET /api/targets` and `GET /api/targets/live` refuse reads from any other page in your browser,
and every action takes requests from the office's own page only.

## The targets file

`export.py` writes one JSON object, and the Targets tab reads its keys as they are, so a tool of
your own can write the file instead: name it in `exporter.command`, and `start-office.sh` runs it
instead of `export.py`. `GET /api/targets` serves the file as it is, plus `path` (where the office
read it) and `rooms` (the config's room map). Every key below is always there; one marked "or
null" may hold null.

The file:

| key            | type   | what it is                                                      |
| -------------- | ------ | --------------------------------------------------------------- |
| `generated`    | string | when the file was written, local time, ISO 8601                 |
| `programCount` | number | how many programs `targets` holds                               |
| `jobCount`     | number | the open jobs of every program together                         |
| `reports`      | number | the reports sent to every program together                      |
| `openReports`  | number | of those, the ones still open                                   |
| `bountyTotal`  | number | the bounties every program paid together, in dollars            |
| `targets`      | list   | one object per program (below), in the order the tab lists them |

Each program in `targets`:

| key                | type            | what it is                                                                                                                                                                       |
| ------------------ | --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `handle`           | string          | the program's folder name, which is its handle                                                                                                                                   |
| `name`             | string          | the name on its card: the programs CSV's, else STATUS.md's first `# ` heading, else the handle                                                                                   |
| `title`            | string or null  | a one-line title. `export.py` writes STATUS.md's first `# ` heading. Not shown                                                                                                   |
| `statusAgeDays`    | number or null  | days since STATUS.md changed, shown as "Last looked at"; null without a STATUS.md                                                                                                |
| `nextStep`         | string or null  | the next step, shown on the card                                                                                                                                                 |
| `blocked`          | boolean         | true when something blocks the program: a lock on its row, and the "blocked" filter                                                                                              |
| `blockedReason`    | string or null  | what blocks it, shown while `blocked` is true                                                                                                                                    |
| `pays`             | boolean or null | whether the program pays bounties (programs CSV); null when the CSV does not list it                                                                                             |
| `submissionState`  | string or null  | `open` or `paused` (programs CSV)                                                                                                                                                |
| `reports`          | number          | the reports you sent it (reports CSV)                                                                                                                                            |
| `openReports`      | number          | of those, the ones still open: the "open report" filter                                                                                                                          |
| `resolvedReports`  | number          | the ones closed as resolved                                                                                                                                                      |
| `duplicateReports` | number          | the ones closed as duplicates; with `resolvedReports`, the card's resolved rate                                                                                                  |
| `bountyTotal`      | number          | what it paid, in dollars                                                                                                                                                         |
| `task`             | string or null  | something waiting on you for this program, in your own words, from an exporter of your own. When any program has one, the tab adds a "needs you" filter. `export.py` writes null |
| `vulnClasses`      | list of strings | bug classes an exporter of your own suggests for the program, shown on its card. `export.py` writes none                                                                         |
| `jobs`             | list of jobs    | every open job, each a job object (below). Two can share a room                                                                                                                  |
| `mainJob`          | job             | the job the row names and the room chips count it under. `export.py` takes, of `jobs`, the one whose room comes first in the config's `rooms`                                    |

Each job, in `jobs` and as `mainJob`:

| key        | type   | what it is                                                                                                             |
| ---------- | ------ | ---------------------------------------------------------------------------------------------------------------------- |
| `room`     | string | the room's name, such as `REPORTS`: one of the config's `rooms`                                                        |
| `planRoom` | string | the plan room it stands for, such as `mail-room`. For reading only: the floor maps `room` through the config's `rooms` |
| `agent`    | string | who works it: the agent type the config maps to the room, else `you` or `the hunting session`                          |
| `summary`  | string | what it is, such as "1 report in reports/ not sent yet"                                                                |

The example workspace's `example-alpha`, with one report waiting to be sent, as `export.py` writes
it (the selftest checks this example against the exporter):

```json
{
  "jobs": [
    {
      "planRoom": "mail-room",
      "room": "REPORTS",
      "agent": "you",
      "summary": "1 report in reports/ not sent yet"
    }
  ],
  "mainJob": {
    "planRoom": "mail-room",
    "room": "REPORTS",
    "agent": "you",
    "summary": "1 report in reports/ not sent yet"
  },
  "handle": "example-alpha",
  "name": "Example Alpha",
  "blocked": false,
  "blockedReason": null,
  "statusAgeDays": 2,
  "nextStep": "Read the draft in reports/ once more and send it if every step still reproduces.",
  "title": "Example Alpha",
  "pays": true,
  "submissionState": "open",
  "reports": 2,
  "openReports": 0,
  "resolvedReports": 1,
  "duplicateReports": 1,
  "bountyTotal": 100,
  "task": null,
  "vulnClasses": []
}
```

## HackerOne numbers

Optional. Keep two CSV files and name them in `stats`; a path is absolute, starts with `~/`, or is
relative to the workspace. The first row names the columns; other columns are ignored.

- `stats.reportsCsv`: one row per report you sent. Columns `program` (the program's handle),
  `state` (`open` or `closed`), `substate` (such as `triaged`, `needs-more-info`, `resolved`,
  `duplicate`, `informative`) and `bounty` (what it paid, empty for nothing).
- `stats.programsCsv`: one row per program. Columns `program`, `name`, `pays` (`yes` or `no`) and
  `submissions` (`open` or `paused`).

`program` is matched to the folder name, with `_` and `-` tried both ways and `stats.aliases` for
the rest. `bugbounty/example-workspace/stats/` has a sample of each. A configured file that is
missing only warns: the tab then shows no numbers.

## The dormitory

`gen_dorm.py` gives every program a bed: it rebuilds the Main Street plan from `bugbounty/base/`
with as many 28-bed wings as the targets file needs, plus eight beds to spare, and checks the
result before it writes anything (every bed reachable from the front door, every room of
`rooms` on the plan). With the same number of programs and the same room names it writes
nothing. A plan whose layout was edited by hand stops it and shows the difference (`--force`
replaces it). Room signs are not layout: they always follow the config's `rooms`, so a sign
edited by hand is put back on the next run. `--dry-run` builds and checks, and writes nothing.

It writes three files git tracks: `packages/world/plans/main-street.json`,
`packages/world/rooms/grounds-main-street.json` and
`packages/world/rooms/grounds-main-street-alt.json`, plus `packages/world/rooms/dormitory.json` when
the wing shape changes (`--reshape`, or a change to `bugbounty/base/`). Sized for your programs, they tell how many
you hunt, so keep them out of your commits: stop the office, then
`git checkout -- packages/world/plans/main-street.json packages/world/rooms/dormitory.json packages/world/rooms/grounds-main-street.json packages/world/rooms/grounds-main-street-alt.json`
before you commit, as [CONTRIBUTING.md](../CONTRIBUTING.md) says.

## Music

The office's player plays the `.m4a` and `.mp3` files in `apps/office/static/audio/`, as they are
when the office starts (a build keeps the ones there when it builds). Oddboro's own tracks belong
to New Altitude (LICENSE-ASSETS) and do not come with a fork like this one, so a fresh checkout
has none: the player then says how to add your own, and its focus noise
(`apps/office/static/sounds/focus-noise.m4a`, generated, Apache 2.0) plays all the same. To add
music, put files there and restart the office. Each file is a track, named after its file name,
with `-` and `_` read as spaces when the name has no space of its own. Git ignores that folder, so
your tracks stay out of your commits.

## Safety

- **Authorized testing only.** Hunt a program only after accepting its rules, and only the assets
  it lists as in scope. Follow every program's policy: scope, rate limits, test accounts, and what
  you may not do. If you are unsure whether something is allowed, ask the program first.
- **The office never sends a request to a target.** It reads files and lists local processes. The
  hunts it starts are what talk to targets, from your computer, under your Claude Code login.
- **Review the launch prompt and the permission mode before you use the button.** The default
  mode, `default`, makes Claude Code ask you before it runs commands or edits files, unless your
  Claude Code settings or the workspace's `.claude/` settings already allow them (an earlier
  "don't ask again" answer counts). A mode such as `bypassPermissions` lets a hunt send requests
  and run tools without asking at all: choose it only if you accept that, and only in a workspace
  whose own rules keep it in scope.
- **Put your guard rails in the workspace.** A hunt runs with the workspace's CLAUDE.md, skills
  and hooks. Write each program's scope there, and consider a hook that refuses hosts outside it.
- **Mind rate limits and real users.** No denial of service, no mass data access, nothing beyond
  the smallest proof a report needs, and never another user's data beyond what the program allows.
- **One hunt per program.** The button refuses a second session on a program, but a session you
  start by hand is only seen by the detector: check the floor before starting one yourself.
- **Keep program names private.** The targets file lists the programs you hunt, and some programs
  are private or under an NDA. The exporter writes it readable by you only; do not commit it, and
  look at the floor before you share a screenshot of it.

## Files

| file                              | what it is                                                                  |
| --------------------------------- | --------------------------------------------------------------------------- |
| `defaults.json`                   | the built-in config, read by the office and the tools                       |
| `config.example.json`             | a config to copy to `~/.config/bugbounty-office/config.json`                |
| `office_config.py`                | reads the config for the Python tools, under the office's rules; prints it  |
| `export.py`, `export_selftest.py` | your `targets/` folders to the targets file, and its selftest               |
| `live.py`, `live_selftest.py`     | who is hacking now and in which room, and its selftest                      |
| `gen_dorm.py`, `base/`            | grows the dormitory from the frozen base plan and grounds                   |
| `start-office.sh`                 | the exporter, the dormitory, start the office, open it                      |
| `example-workspace/`              | three made-up programs and sample CSVs (copy it out of the checkout to use) |

The office side: `apps/office/src/lib/server/bb-config.ts` (the config, with its test),
`apps/office/src/routes/api/targets/` (the three routes, the Hack route with its test in
`apps/office/src/lib/server/targets-hack.test.ts`), `apps/office/src/lib/floor/targets.ts` (the
figures) and `apps/office/src/lib/ui/Targets.svelte` (the tab).

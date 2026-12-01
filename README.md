<!-- Modified for bugbounty-office: see MODIFICATIONS.md. -->

# Bug Bounty Office

Bug Bounty Office is a pixel-art office for your bug-bounty work, built on
[Oddboro](https://github.com/New-Altitude/Oddboro).
Every program in your bug-bounty workspace is a person asleep in the office's dormitory. When a
Claude Code session starts hunting a program, that person gets up and walks to SEARCH, or to the
room your config gives the Claude Code subagent the session is running, and goes back to bed when
the session ends. The Targets tab lists every program with its open work and next step, and its
Hack button starts a hunt in Terminal.

![The whole office drawn from its floor plan: the street at the bottom, the rooms of the building, and two dormitory wings on its west side](docs/bugbounty-office.png)

This is a fork of Oddboro. It is not affiliated with or endorsed by New Altitude, Inc., the maker
of Oddboro, and Oddboro's license covers its code, not its name. So the office calls itself Bug
Bounty Office, in its tab title, its panel, its notifications, its backups, the emails and events
it writes and the name it gives the servers and tools it talks to, and has a mark of its own, a
gold beetle, for its icon. In the picture above, the lobby's sign carries both, the front door's
awning the name and the bus stop's poster the beetle. The name lives in one place, `PRODUCT_NAME`
in `packages/ledger/src/product.ts`. The office still says Oddboro where it means Oddboro's own:
the guides on Oddboro's site, Oddboro's desktop app and music, the release its search model comes
from, the Google and GitHub sign-ins that go through Oddboro's apps, and the folders it shares with
Oddboro, such as `~/.oddboro`. Identifiers that data and installs made earlier already carry keep
Oddboro's name too, so that they keep working, such as the `.oddboro` ending of a backup file and
the plugin a project session installs in Claude Code: `product.ts` lists them.

## Safety

- **Authorized testing only.** Hunt a program only after you accept its rules, and only the assets
  it lists as in scope. Follow each program's policy: its scope, its rate limits, its rules on test
  accounts and what it forbids. When you are not sure something is allowed, ask the program first.
- **Stay within each program's scope and rate limits.** No denial of service, no mass data access,
  nothing beyond the smallest proof a report needs, and never another user's data beyond what the
  program allows.
- **The office never sends a request to a target.** It reads files in your workspace and lists
  local processes. The hunts it starts are what talk to targets, from your computer, under your
  Claude Code account.
- **Review the launch prompt and the permission mode before you use the Hack button.** The default
  mode, `default`, makes Claude Code ask you before it runs a command or edits a file, unless your
  Claude Code settings or the workspace's `.claude/` settings already allow it (an earlier
  "don't ask again" answer counts). A mode such as `bypassPermissions` lets a hunt send requests
  and run tools without asking: choose it only if you accept that, and only in a workspace whose
  own rules and hooks keep it in scope.
- **Keep your program list private.** The targets file names every program you hunt, and some
  programs are private or under an NDA. Never commit it, and look at the floor before you share a
  screenshot of it: hover tags and the Targets tab show program names.

## What the office connects to

The bug-bounty layer never goes online: it reads your workspace and lists local processes, and the
hunts it starts reach the internet as Claude Code, under your account. The rest of the office comes
from Oddboro, and it connects out only for what you turn on. `scripts/outbound.ts` lists every call
by the file that makes it, and `npm run lint:guards` fails when that list and the code disagree.

- **Your AI tools.** Each Odd runs as its tool's own process (Claude Code, Codex, Grok or Gemini),
  which talks to its maker under your sign-in. Installing one from Setup runs `npm install -g`, or
  its maker's install script (Grok's, and Claude Code's on Windows), and Setup asks the npm registry
  for each tool's newest version at most every six hours (Grok asks through its own command).
- **Bug reports**, only when you file one: **Post with GitHub CLI** runs your `gh` against this
  repository's issues, and **Open draft on GitHub** opens
  `github.com/F1gueron/bugbounty-office/issues/new` in your browser. None goes to New Altitude.
- **Weather**, once you turn it on in Setup: MET Norway's forecast for your place, rounded to about
  11 km, and GeoNames' postal code file for your country. Both get a User-Agent with this office's
  name, its version and this repository's page.
- **Connectors you add.** A hosted one is reached at its own address, a local one starts with
  `uvx` or `npx`, which download it, and a search for one asks the MCP Registry. Google (Gmail,
  Drive and Calendar) and GitHub's hosted server sign in as Oddboro's own apps, whose secrets only
  Oddboro's builds carry, so here those sign-ins stop and say so. AWS goes to the IAM Identity
  Center and Secrets Manager Regions you name, and a Gemini key you type is checked against
  Google's list of models.
- **Oddboro's services**, each only when you use it: the search model's files from Oddboro's GitHub
  release (Download, in Setup); a New Altitude account, with the personas it offers and each
  persona's chats, at `members.newaltitude.ai`; and `local.oddboro.com`, a name in Oddboro's public
  DNS that points at 127.0.0.1. Setup's card about your computer looks that name up whenever it
  shows, and setting the address up downloads Caddy from GitHub.
- **Error reports** go nowhere: they need `ODDBORO_DIAGNOSTICS_DSN`, which this fork does not set,
  and then your yes in Setup. **Save support report** downloads a file from the office on your
  computer and sends nothing.
- **Links** to Oddboro's site (its guides, its privacy page) and to MET Norway and GeoNames open
  only when you click one.

## Requirements

- macOS for the Hack button, which opens the hunt in Terminal.app and holds a lock per program with
  `lockf`. The floor, the Targets tab and the detector (`ps`, `lsof`) are written for macOS too;
  elsewhere the Hack button refuses with a 503 and says why.
- Node 24 or later, and npm.
- Python 3.9 or later for the kit in `bugbounty/` (macOS's own `/usr/bin/python3` works), standard
  library only.
- Claude Code, as `claude` on your shell's PATH, for the hunts. The default launch prompt starts
  with Claude Code's `/goal` command: this fork was written against Claude Code 2.1.332, which has
  it, but `/goal` runs only in a workspace you have trusted, so open your workspace in Claude Code
  once and trust it before your first Hack. Without `/goal`, set a prompt without it
  ([bugbounty/README.md](bugbounty/README.md#the-default-prompt)).
- A bug-bounty workspace: a folder with one folder per program (see
  [Workspace layout](#workspace-layout)).

## Quick start

```sh
git clone <this repository's URL> bugbounty-office
cd bugbounty-office
npm install --no-audit --no-fund
npm run sprites

mkdir -p ~/.config/bugbounty-office
cp bugbounty/config.example.json ~/.config/bugbounty-office/config.json
# Set "workspace" to your bug-bounty folder, and read the "launch" section.

bugbounty/start-office.sh
```

The example config sets `"terminal": false`, so at first the Hack button opens nothing and shows
the whole line it would run: set it to `true` once the prompt and the permission mode are what you
want.

`start-office.sh` writes the targets file from your workspace (`bugbounty/export.py`), gives every
program a bed (`bugbounty/gen_dorm.py`), starts the office with `npm run dev` if it is not running,
and opens http://127.0.0.1:4500. Run it again whenever your programs change. Giving every program
a bed rewrites the plan and both grounds files, which git tracks (and `dormitory.json` too when
the wing shape changes), so keep them out of your commits (see
[CONTRIBUTING.md](CONTRIBUTING.md)). It also tells Turborepo, which `npm run dev`, `npm test`,
`npm run lint`, `npm run check-types` and `npm run build` go through, to send no usage telemetry
and to skip its check for a newer version of itself (`TURBO_TELEMETRY_DISABLED=1` and
`TURBO_NO_UPDATE_NOTIFIER=1`): export both before you run one of those yourself. npm's own weekly
check for a newer npm is off for every npm command run in the checkout, the ones Turborepo starts
included: its `.npmrc` says `update-notifier=false`.

This office keeps its data in Oddboro's home folder, `~/.oddboro`, and answers on port 4500, as
Oddboro does. If you also run Oddboro itself (its app, or an office Oddboro's `npm run setup`
installed), stop it before you start this one: `start-office.sh` opens whatever answers on port
4500, and the two would share one home.

In the office's first-run wizard, choose the **Main Street** office: the dormitory and the rooms
below are built on it. The wizard may also offer an Odd (one of the office's AI workers) that reads
and sorts your email. Bug-bounty mail holds one-time codes and messages from programs, so leave it
out unless you want an AI worker reading it.

To try the office before pointing it at your own work, copy the example workspace out of the
checkout and point the config at the copy:

```sh
cp -R bugbounty/example-workspace ~/bugbounty-example
```

Set `"workspace": "~/bugbounty-example"` in the config, and
`"stats": {"reportsCsv": "stats/reports.csv", "programsCsv": "stats/programs.csv"}` to see its
HackerOne numbers too. It holds three made-up programs: one with a report to send, one with a
finding to check again and a question from the program (the question comes from the reports CSV,
so it shows only with `stats` set), and one with nothing open. Never hunt a real program in a
workspace inside this checkout: its notes would land in files git tracks.

`npm run setup` also works: it is the installer this fork keeps from Oddboro, which starts the
office now and at every login and can put it behind Caddy. [UPSTREAM-README.md](UPSTREAM-README.md)
describes it. Its login service hands the office only `PATH` and `HOME` from your shell, so that
office reads `~/.config/bugbounty-office/config.json` (or the defaults) whatever
`$BB_OFFICE_CONFIG` says in your shell, and gets no `OFFICE_LIVE_IGNORE` or `OFFICE_LIVE_STATE`:
keep your config at that path if you use it.

## Workspace layout

```
<workspace>/
  CLAUDE.md                      your rules for every hunt: scope, rate limits, how to take notes
  targets/
    <handle>/                    one folder per program, named by its handle
      STATUS.md                  where the program stands (optional)
      reports/                   reports waiting to be sent; move one into reports/sent/ once sent
      candidates/                findings to check again; move one into a folder inside it when done
```

A folder named by a handle (letters, digits, `_`, `.` and `-`) is a program. `STATUS.md` can name it
(its first `# ` heading), give its next step (`## Next step`) and say what blocks it
(`## Blocked`). A program needs none of these files, and the names are this kit's own convention.
The office never writes into your workspace. The full rules are in
[bugbounty/README.md](bugbounty/README.md#your-workspace), and the optional CSV files that add
HackerOne numbers to the Targets tab in
[bugbounty/README.md](bugbounty/README.md#hackerone-numbers).

## The rooms, and how a person wakes up

Each program is a person who sleeps in the dormitory until a hunt on it starts. A program's open
jobs, read from its files, decide where the Targets tab lists it. They never move anybody: a person
gets up only for a live session, and stands in the room of what that session is running.

| room            | the Targets tab lists here                                           | a person stands here                                 |
| --------------- | -------------------------------------------------------------------- | ---------------------------------------------------- |
| NEEDS MORE INFO | a program that asked you a question (from your optional reports CSV) | while its session runs an agent you map to this room |
| REPORTS         | a program with a report waiting to be sent                           | while its session runs an agent you map to this room |
| VERIFY          | a program with a finding to check again                              | while its session runs an agent you map to this room |
| SEARCH          | every other program                                                  | during every other live session                      |
| DORMITORY       |                                                                      | while nobody hunts the program                       |

With no `agents` in the config (the default), every live session stands in SEARCH. The office has
four more rooms with seats for hunts (the lobby, the east workspace, the break room and the
kitchen), for rooms you add for your own Claude Code agents.

The detector, `bugbounty/live.py`, decides who is hacking from running processes, not from files:

1. **Alive**: a `claude` process whose working folder is your workspace, a folder in it, or a git
   worktree of it.
2. **Which program**: from the session's prompt, by the Hack button's own prompt pattern and the
   patterns you add (`programPatterns`), and no others; else from the program folders the session
   wrote to, as its last 15 minutes show them, else its last hour. Reading a program's files does
   not count as hunting it.
3. **Which room**: the Claude Code subagent running now, through the config's `agents` map; else
   SEARCH.
4. **Awake**: some activity in the last 45 minutes. A session that is open but quiet, waiting on you
   for a captcha or a question, is listed apart as idle, and its person sleeps.

The office runs the detector at most once every 8 seconds while a page is open. If it fails, the
office keeps its last answer for a minute and says it cannot tell. After that the Targets tab
shows nobody hacking, the people stay where they were, and the Hack button refuses, until the
detector answers again. It reads only the structure of the session files Claude Code keeps in
`~/.claude`, and never copies what you or Claude wrote. A session you start with
`CLAUDE_CONFIG_DIR` set keeps them elsewhere, so the detector sees only its process: see
[bugbounty/README.md](bugbounty/README.md#how-waking-works).

## The Hack button

A program's card in the Targets tab has a Hack button. It writes a small script and opens it in
Terminal.app; the script enters your workspace and runs Claude Code there, under a lock for that
program. The script quotes every word:

```sh
cd '<workspace>' || exit 1
unset <21 variable names, below>
exec '/usr/bin/lockf' '-k' '-t' '5' '<home>/.bugbounty-office/locks/<handle>.lock' 'claude' '--permission-mode' 'default' '<prompt>'
```

The `unset` line clears what a Terminal started from inside a Claude Code session would hand on,
such as `CLAUDECODE` and `CLAUDE_CODE_SESSION_ID`, and also `CLAUDE_CONFIG_DIR`, `CLAUDE_EFFORT`,
`CLAUDE_CODE_DISABLE_AUTO_MEMORY`, `CLAUDE_CODE_DISABLE_CLAUDE_MDS`, `BUN_OPTIONS`, `TRACEPARENT`
and `AI_AGENT`, even when your shell profile sets them: a hunt the office starts always runs on
`~/.claude`, and no variable from your profile turns off its CLAUDE.md files or its auto-memory.
`SESSION_VARS` in `apps/office/src/routes/api/targets/hack/+server.ts` lists all 21.

The hunt is a process of its own and keeps running when the office stops. Before anything opens,
the office checks, and the first check that fails refuses the launch:

- **400** if the handle is not a program in the targets file, or has no folder of its own.
- **409** if a hunt the office started still holds the program's lock.
- **409** if the detector, run at the click and counting idle sessions too, finds any Claude Code
  session on the program, however it was started.
- **409** if the office launched the program less than 10 minutes ago.
- **503** if it cannot tell: the lock check or the detector failed. Not knowing never lets a launch
  through.
- **500** if the config is broken, naming the file and the key.

Without `"launch": true` the route is a dry run that answers the command: the office writes and
opens nothing, though the detector the check runs may update its own state file. With
`launch.terminal: false` in the config every click is a dry run that shows the whole line to
start the hunt yourself. The targets routes refuse reads from any other page in your browser.

## Configuration

One JSON file: `$BB_OFFICE_CONFIG` if set, else `~/.config/bugbounty-office/config.json`, else the
defaults in `bugbounty/defaults.json`. The office and the Python tools read the same file, on every
request, so an edit applies at once; a file that is there but wrong stops the bug-bounty routes with
a message naming the key. An office that `npm run setup`'s login service started does not see your
shell's `$BB_OFFICE_CONFIG` (see [Quick start](#quick-start)), so with that service keep the file
at `~/.config/bugbounty-office/config.json`. `python3 bugbounty/office_config.py` prints the
settings in use.

The keys you are most likely to set:

| key                     | what it is                                                                              |
| ----------------------- | --------------------------------------------------------------------------------------- |
| `workspace`             | your bug-bounty folder; hunts start there, with its `CLAUDE.md`, skills and hooks       |
| `launch.prompt`         | the hunt's first message; `{handle}` becomes the program's handle                       |
| `launch.permissionMode` | passed to Claude Code as `--permission-mode` (default `default`): see [Safety](#safety) |
| `launch.model`          | passed as `--model` when set                                                            |
| `rooms`                 | the rooms, each to a room of the floor plan, the one closest to money first             |
| `agents`                | your Claude Code subagent types, each to the room its work shows in                     |
| `programPatterns`       | more ways to read a program's handle from a session's prompt                            |
| `requestLog`            | a log of each hunt's requests, inside each program folder, if your setup keeps one      |
| `stats`                 | optional CSV files with your reports and programs, for the Targets tab's numbers        |

Every key, its default and its rules: [bugbounty/README.md](bugbounty/README.md#the-config).

## What differs from Oddboro

- **People for programs.** `apps/office/src/lib/floor/targets.ts` puts one person per program on
  the floor. They are not Odds: they start no AI runs of their own, and only show what your Claude
  Code sessions do.
- **A dormitory that grows.** `bugbounty/gen_dorm.py` rebuilds the Main Street plan with as many
  28-bed wings as your programs need, from the frozen base in `bugbounty/base/`, and checks that
  every bed can be reached before it writes anything. The plan in this repository has two wings,
  the fewest that let `apps/office/src/lib/floor/targets-capacity.test.ts` seat its 45 hunts. With
  three programs, `start-office.sh` shrinks it to one wing on its first run (the plan and both
  grounds files change), and that test then skips, saying why.
- **The Targets tab and three routes**: `GET /api/targets`, `GET /api/targets/live` and
  `POST /api/targets/hack`, under `apps/office/src/routes/api/targets/`.
- **The kit in `bugbounty/`**: the config, the exporter and the detector with their selftests, the
  dormitory generator, which checks its own output with `packages/world/scripts/dorm-check.ts`,
  and an example workspace.
- **Nobody wanders.** An Odd with nothing to do goes to bed, a job happens only in its own room,
  and rest happens only in the dormitory (`apps/office/src/lib/floor/staff.ts`).
- **Rooms and art.** More seats in the job rooms, a NEEDS MORE INFO room, beds, team desks and a
  mail sorting island.
- **A name and a mark of its own**: Bug Bounty Office and the gold beetle, drawn in the house
  palette (`packages/sprites/mark/office.px`), in the office's icon and on its sign, awning and bus
  stop poster. Bug reports from the office go to this repository's issues.
- **Music without Oddboro's tracks**, below.
- **Left out**: Oddboro's music, its GitHub workflows and its pull request template, and the welcome
  song on the site in `apps/site`.
- **Left as Oddboro's**: `apps/site`, Oddboro's own website, and `apps/desktop`, Oddboro's desktop
  app, keep Oddboro's name, mark and icons. This fork changes neither, but for the site's welcome
  song, and builds and ships neither: the office runs from source with `npm run dev`. An app built
  from `apps/desktop` is Oddboro's app, with this office inside: it is named Oddboro, carries
  Oddboro's icon and updates itself from Oddboro's own releases on GitHub, which would put Oddboro's
  office in place of this one.

[MODIFICATIONS.md](MODIFICATIONS.md) lists every file that differs from Oddboro.

## Music

Oddboro's music is not included: New Altitude holds its tracks, and `LICENSE-ASSETS` keeps them out
of the Apache license. Bring your own. The player plays the `.m4a` and `.mp3` files in
`apps/office/static/audio/` as they are when the office starts, each named after its file. Git
ignores that folder, so your tracks stay out of commits. With none there the player says so and
how to add some, and its focus noise, which is Oddboro's own and Apache licensed, plays as usual.

## License

Apache License 2.0, as Oddboro: see [LICENSE](LICENSE). [NOTICE](NOTICE) carries Oddboro's
attribution and a short addendum for this fork, and [MODIFICATIONS.md](MODIFICATIONS.md) lists what
this fork changed. The license grants no rights to the Oddboro name, which is why this fork has a
name of its own. Oddboro's own README is kept as [UPSTREAM-README.md](UPSTREAM-README.md).

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md). A bug you report from the office (an Odd's chat, then More,
then Report a bug) goes to this repository's issues. Report a vulnerability in this repository
privately, as [SECURITY.md](SECURITY.md) says, never in a public issue.

// The Targets tab's Hack button: start a real hunt on one program, outside the
// office. The route writes a script that enters the bug-bounty workspace and
// runs Claude Code there, then opens it in Terminal.app. A file and not a
// command inside osascript, because quoting a shell command inside AppleScript
// is where such a command breaks. Terminal owns the hunt: it runs on when the
// office stops, and it is never one of the office's runs.
//
// What it runs comes from the office config (lib/server/bb-config.ts): the
// model, effort and permission mode, and the prompt with the handle in it.
// The defaults ask Claude Code for permission as usual ("default"); a config
// can choose another mode, and then owns that choice. `launch.terminal: false`
// makes every click a dry run that also answers the whole line to start the
// hunt by hand (`run`): into the workspace, then Claude Code under the
// program's lock, as the launch script does.
//
// Never two hunts on one program, so three checks, each catching what the
// others miss, and one that cannot answer refuses the launch:
// - The program's lock. A hunt started here runs under `lockf`, which holds it
//   for as long as Claude Code runs, however idle, and lets go when Claude Code
//   ends. It outlives a reload of this module, an office restart and a second
//   office, which a record in memory does not.
// - The workspace's detector (the config's `detector`), run at the click in
//   the workspace, as the live route runs it, and counting idle sessions too
//   (`ALL_SESSIONS`), so a hunt started anywhere else counts.
// - A recent launch from here (`RECENT_MS`), for a double click in the seconds
//   before the new hunt takes its lock.
// The program must also still have its own folder in the workspace: the
// targets file is a snapshot, and can name a program removed since.
//
// Without `launch: true` it is a dry run: the same checks, then the command
// and the script path a launch would use. The office writes and opens
// nothing; the detector the check runs may keep its own state, as on every
// run. Like every action, only the office's own page reaches it (`guardOffice`).
import { error, json } from '@sveltejs/kit';
import { chmod, mkdir, readFile, realpath, stat, writeFile } from 'node:fs/promises';
import { homedir, userInfo } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { probe } from '@oddboro/ledger/platform';
import {
  detectorEnv,
  HANDLE,
  launchArgv,
  loadConfig,
  programPath,
  SYSTEM_PATH,
  type BbConfig
} from '#lib/server/bb-config.ts';
import type { RequestHandler } from './$types';
/** As in GET /api/targets: a file far over this is not one the workspace wrote. */
const MAX = 4_000_000;
/** As long as the Targets tab holds its button after a launch. */
const RECENT_MS = 10 * 60_000;
/** The office's own folder in the home folder: the programs' locks and the launch scripts. */
const STATE_DIR = '.bugbounty-office';
/** `open` hands the script to Terminal and returns at once, so one still running after this has hung. */
const OPEN_MS = 30_000;
/** A detector run takes well under a second; this only stops a stuck ps or lsof from holding the click. */
const DETECT_MS = 20_000;
/** lockf and getconf answer within a second; this only stops a stuck one from holding the click. */
const QUICK_MS = 5_000;
/**
 * How long a check waits for the lock, and how long a hunt does. A check holds
 * it for milliseconds, so both wait out any other check running at that
 * moment, and only a hunt, which holds it for hours, makes them give up.
 */
const LOCK_CHECK_S = 1;
const LOCK_WAIT_S = 5;

// Every program by its full path. npm puts the node_modules/.bin of every parent
// folder first on the office's PATH, and from a checkout under /tmp one of them
// is in /tmp itself, where any local account can put an `open`.
const OPEN = '/usr/bin/open';
const LOCKF = '/usr/bin/lockf';
const GETCONF = '/usr/bin/getconf';
/** Terminal by path too, so no other app registered under its name gets the script. */
const TERMINAL = '/System/Applications/Utilities/Terminal.app';
/** A Python interpreter's name, as the detector's command gives it: python, python3, python3.12. */
const PYTHON_NAME = /^python[0-9.]*$/;

/**
 * What Claude Code (2.1.332) sets for the commands it runs, among them its
 * session's id, messaging socket and token, effort and temp folder. A Terminal
 * started from inside a session hands them to every window it opens, and the
 * hunt's Claude Code reads several of them, as if it were that session's child.
 * Also CLAUDE_CONFIG_DIR, which would sign the hunt in from another config
 * folder, and the two switches the office's `cleanEnv` adds, which would hide
 * the workspace's CLAUDE.md and memory from it. Named one by one rather than
 * every CLAUDE_ name, so any other setting from the owner's own shell profile
 * still reaches the hunt; these do not, even when that profile sets them.
 */
const SESSION_VARS = [
  'AI_AGENT',
  'BUN_OPTIONS',
  'CLAUDECODE',
  'CLAUDE_CONFIG_DIR',
  'CLAUDE_EFFORT',
  'CLAUDE_PID',
  'CLAUDE_CODE_BRIDGE_SESSION_ID',
  'CLAUDE_CODE_CHILD_NOTES_DIR',
  'CLAUDE_CODE_CHILD_SESSION',
  'CLAUDE_CODE_DISABLE_AUTO_MEMORY',
  'CLAUDE_CODE_DISABLE_CLAUDE_MDS',
  'CLAUDE_CODE_ENTRYPOINT',
  'CLAUDE_CODE_EXECPATH',
  'CLAUDE_CODE_INVOKED_SKILLS',
  'CLAUDE_CODE_MESSAGING_SOCKET',
  'CLAUDE_CODE_MESSAGING_TOKEN',
  'CLAUDE_CODE_SESSION_ATTENDED',
  'CLAUDE_CODE_SESSION_ID',
  'CLAUDE_CODE_STARTER_MAY_HOLD_CONNECTOR_FILE',
  'CLAUDE_CODE_TMPDIR',
  'TRACEPARENT'
];

/**
 * Runs a Python detector (bugbounty/live.py, or one written like it) with its
 * idle cut-off lifted. The cut-off says which figures stand up: a session quiet
 * for longer, waiting on a question, a permission or a captcha, still runs and
 * can go on. The detector has no switch to list those, so this loads it and
 * lifts the constant, and a detector without that constant stops here instead
 * of leaving them out. A detector that is not such a script names its own
 * command for this in the config (`detector.allSessions`). The script's path
 * comes first; a second argument is the `--config` the detector's command
 * gives it, so both runs read the same settings.
 */
const ALL_SESSIONS = [
  'import importlib.util, json, os, sys',
  'if len(sys.argv) > 2:',
  '    os.environ["BB_OFFICE_CONFIG"] = sys.argv[2]',
  'spec = importlib.util.spec_from_file_location("live", sys.argv[1])',
  'live = importlib.util.module_from_spec(spec)',
  'spec.loader.exec_module(live)',
  'if not isinstance(getattr(live, "AWAKE_S", None), (int, float)):',
  '    sys.exit("the detector has no AWAKE_S, so idle sessions cannot be counted")',
  'live.AWAKE_S = float("inf")',
  'print(json.dumps(live.detect(live.Ctx())))'
].join('\n');

/** lockf's exit codes (sysexits.h) when it runs nothing: another process holds the lock, or `-n` found no file. */
const EX_TEMPFAIL = 75;
const EX_UNAVAILABLE = 69;

/**
 * When each program was last launched from here. A double click lands here in
 * the seconds before the hunt takes its lock; after that the lock holds the
 * program, so losing this map to a reload or a restart frees nothing that runs.
 */
const launched = new Map<string, number>();

/** POSIX single quotes. Inside them a shell reads nothing, so only a quote itself needs care. */
const quote = (arg: string) => `'${arg.replaceAll("'", `'\\''`)}'`;

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e));

const notThere = (e: unknown) =>
  e instanceof Error && 'code' in e && (e.code === 'ENOENT' || e.code === 'ENOTDIR');

/** `base`, plus whichever of `names` the office's own environment sets. Nothing else of it. */
function only(base: NodeJS.ProcessEnv, names: readonly string[]): NodeJS.ProcessEnv {
  const env = { ...base };
  for (const k of names) if (process.env[k]) env[k] = process.env[k];
  return env;
}

/**
 * A JSON file's contents, or undefined when there is no such file. One that
 * cannot be read or parsed stops the request, since the office then cannot
 * tell what it was asked to check.
 */
async function readJson(path: string): Promise<unknown> {
  let raw: string;
  try {
    raw = await readFile(path, 'utf8');
  } catch (e) {
    if (notThere(e)) return undefined;
    error(500, `Could not read ${path}: ${reason(e)}`);
  }
  if (raw.length > MAX) error(500, `${path} is too big to be the workspace's file`);
  try {
    return JSON.parse(raw);
  } catch (e) {
    error(500, `${path} is not JSON: ${reason(e)}`);
  }
}

/** Whether the targets file lists this program. */
async function listed(handle: string, path: string): Promise<boolean> {
  const doc = await readJson(path);
  return (
    isRecord(doc) &&
    Array.isArray(doc.targets) &&
    doc.targets.some((t: unknown) => isRecord(t) && t.handle === handle)
  );
}

/** Whether <targets>/<handle> is the program's own folder, not a link to another program or elsewhere. */
async function hasFolder(targets: string, handle: string): Promise<boolean> {
  try {
    const [root, dir] = await Promise.all([realpath(targets), realpath(join(targets, handle))]);
    return dir === join(root, handle) && (await stat(dir)).isDirectory();
  } catch (e) {
    if (notThere(e)) return false;
    error(500, `Could not look for ${join(targets, handle)}: ${reason(e)}`);
  }
}

type Lock = { state: 'free' } | { state: 'held' } | { state: 'unknown'; why: string };

/**
 * Whether a hunt holds the program's lock. The check takes the lock for as
 * long as `true` runs, and with `-n` it creates nothing, so a dry run writes
 * nothing: no file means no hunt from here ever held it.
 */
async function lockState(lock: string): Promise<Lock> {
  const wait = String(LOCK_CHECK_S);
  const r = await probe(LOCKF, ['-n', '-k', '-s', '-t', wait, lock, '/usr/bin/true'], {
    timeout: QUICK_MS,
    env: { HOME: homedir(), PATH: SYSTEM_PATH }
  });
  switch (r.status) {
    case 'ok':
      return { state: 'free' };
    case 'failed':
      if (r.code === EX_TEMPFAIL) return { state: 'held' };
      if (r.code === EX_UNAVAILABLE) return { state: 'free' };
      return { state: 'unknown', why: `lockf exited ${r.code}` };
    case 'missing':
      return { state: 'unknown', why: `${LOCKF} is not here, and the hunt needs a Mac` };
    case 'timeout':
      return { state: 'unknown', why: `lockf did not answer in ${QUICK_MS / 1000} s` };
    default: {
      const missed: never = r;
      throw new Error(`lockf came back as ${JSON.stringify(missed)}`);
    }
  }
}

type Hunts =
  | { state: 'none' }
  | { state: 'hunt'; room?: string; pid?: number; sessions?: number; traffic: boolean }
  | { state: 'unknown'; why: string };

/**
 * The value of the detector command's `--config FILE` or `--config=FILE`, if
 * it gives one. The loader already turned a `~/` word into the home folder;
 * after `--config=` this does.
 */
function configArg(args: readonly string[]): string | undefined {
  for (const [i, a] of args.entries()) {
    if (a === '--config') return args[i + 1];
    if (a.startsWith('--config=')) {
      const v = a.slice('--config='.length);
      return v.startsWith('~/') ? join(homedir(), v.slice(2)) : v;
    }
  }
  return undefined;
}

/**
 * The command that lists every session of the workspace, idle ones too: the
 * config's own `detector.allSessions`, else the detector's Python script
 * loaded by `ALL_SESSIONS`, with the interpreter its command names. Every
 * program by its full path (`programPath`, as the live route finds it); it runs
 * in the workspace, so a relative path in either command means the same file as
 * in the live route. `-B`: an interpreter other than macOS's own would leave a
 * bytecode cache beside the script, and a dry run writes nothing.
 */
async function allSessions(
  cfg: BbConfig
): Promise<{ cmd: string; args: string[]; name: string } | { why: string }> {
  const own = cfg.detector.allSessions;
  if (own) {
    const cmd = await programPath(own[0], cfg.workspace);
    if (!cmd)
      return {
        why: `${own[0]} (detector.allSessions) is not a path and not a program in ${SYSTEM_PATH}`
      };
    return { cmd, args: own.slice(1), name: basename(own[0]) };
  }
  const [program, ...args] = cfg.detector.command;
  const script = args.find((a) => /\.py$/.test(a));
  if (!PYTHON_NAME.test(basename(program)) || !script)
    return {
      why: 'detector.command runs no Python script to load, so idle sessions cannot be counted: set detector.allSessions in the office config'
    };
  const cmd = await programPath(program, cfg.workspace);
  if (!cmd) return { why: `${program} is not in ${SYSTEM_PATH}, so the detector cannot run` };
  const config = configArg(args);
  return {
    cmd,
    args: [
      '-I',
      '-B',
      '-c',
      ALL_SESSIONS,
      resolve(cfg.workspace, script),
      ...(config ? [resolve(cfg.workspace, config)] : [])
    ],
    name: basename(script)
  };
}

/**
 * The Claude sessions the workspace's detector ties to this program right now,
 * awake or idle. It runs at the click, so no snapshot file can be stale or
 * missing, and it sees hunts started anywhere: another launcher, a terminal.
 * Of the office's environment it gets only what it reads.
 */
async function huntsOn(cfg: BbConfig, handle: string): Promise<Hunts> {
  const det = await allSessions(cfg);
  if ('why' in det) return { state: 'unknown', why: det.why };
  const { name } = det;
  // The config file, as the live route gives it (`detectorEnv`). This run writes no snapshot.
  const r = await probe(det.cmd, det.args, {
    cwd: cfg.workspace,
    timeout: DETECT_MS,
    maxBuffer: 4 * 1024 * 1024,
    env: only({ HOME: homedir(), PATH: SYSTEM_PATH, ...detectorEnv(cfg) }, [
      'OFFICE_LIVE_STATE',
      'OFFICE_LIVE_IGNORE'
    ])
  });
  switch (r.status) {
    case 'ok':
      break;
    case 'failed':
      return {
        state: 'unknown',
        why: (r.err.trim().split('\n').pop() || `${name} exited ${r.code}`).slice(0, 300)
      };
    case 'missing':
      return { state: 'unknown', why: `${det.cmd} could not start` };
    case 'timeout':
      return { state: 'unknown', why: `${name} took longer than ${DETECT_MS / 1000} s` };
    default: {
      const missed: never = r;
      throw new Error(`${name} came back as ${JSON.stringify(missed)}`);
    }
  }
  let doc: unknown;
  try {
    doc = JSON.parse(r.out);
  } catch {
    // What it printed is no answer, and only an answer may let a launch through.
    return { state: 'unknown', why: `${name} printed something that is not JSON` };
  }
  if (!isRecord(doc) || !isRecord(doc.live))
    return { state: 'unknown', why: `${name} answered without its live list` };
  // Own keys only: a handle such as "constructor" must not find Object's own.
  if (!Object.hasOwn(doc.live, handle)) return { state: 'none' };
  const e = doc.live[handle];
  const at = isRecord(e) ? e : {};
  return {
    state: 'hunt',
    room: typeof at.room === 'string' ? at.room : undefined,
    pid: typeof at.pid === 'number' ? at.pid : undefined,
    sessions: typeof at.sessions === 'number' ? at.sessions : undefined,
    traffic: at.source === 'traffic'
  };
}

/** Why a session the detector found stops this launch. */
function huntFound(handle: string, h: Extract<Hunts, { state: 'hunt' }>): string {
  if (h.traffic)
    return `${handle} has requests in its log from the last few minutes, from a session the detector cannot tie to a running process. Wait until the log goes quiet: never two hunts on one program.`;
  const about = [
    h.room && `in ${h.room}`,
    h.pid && `pid ${h.pid}`,
    h.sessions && h.sessions > 1 && `${h.sessions} sessions`
  ].filter(Boolean);
  return `${handle} already has a Claude session on it${about.length ? ` (${about.join(', ')})` : ''}, awake or idle. Never two hunts on one program: finish or close that one first.`;
}

/**
 * The environment Terminal starts with when `open` has to start it. An app
 * gets the environment of the `open` that started it, and Terminal hands it on
 * to every window until it quits, this hunt's and the owner's own. So only
 * what launchd gives an app opened from the Dock, taken from the system where
 * it can be: nothing of the office's (npm's and turbo's variables, the
 * database URL, the settings of its .env, a PATH of node_modules folders) or
 * of a Claude Code session the office runs under, which sets its own temp
 * folder. Not `cleanEnv`: it turns off CLAUDE.md files and auto-memory, and
 * the hunt needs both.
 */
async function terminalEnv(): Promise<NodeJS.ProcessEnv> {
  const me = userInfo();
  const env = only(
    { HOME: me.homedir, USER: me.username, LOGNAME: me.username, PATH: SYSTEM_PATH },
    ['SSH_AUTH_SOCK', '__CF_USER_TEXT_ENCODING']
  );
  if (me.shell) env.SHELL = me.shell;
  // The per-user temp folder launchd would set. Without an answer Terminal
  // starts with none, and its shells fall back to /tmp, which still works.
  const tmp = await probe(GETCONF, ['DARWIN_USER_TEMP_DIR'], {
    timeout: QUICK_MS,
    env: { PATH: SYSTEM_PATH }
  });
  if (tmp.status === 'ok' && tmp.out.trim()) env.TMPDIR = tmp.out.trim();
  return env;
}

/**
 * The script Terminal runs. Outside the workspace the hunt would run without
 * its rules and hooks, so a cd that fails ends it there. `unset` clears what a
 * Terminal started inside a Claude Code session passes on. `lockf` waits for
 * the program's lock and runs Claude Code holding it; when another hunt holds
 * it, Claude Code never starts and lockf says why in the window. `-k` keeps
 * the lock file, so a later check finds it.
 */
function launchScript(bb: string, lock: string, argv: readonly string[]): string {
  const hunt = [LOCKF, '-k', '-t', String(LOCK_WAIT_S), lock, ...argv];
  return `#!/bin/zsh\ncd ${quote(bb)} || exit 1\nunset ${SESSION_VARS.join(' ')}\nexec ${hunt.map(quote).join(' ')}\n`;
}

/**
 * The line that starts the hunt by hand when `launch.terminal` is off: the
 * launch script's steps on one line. Without the cd the hunt would run without
 * the workspace's rules and hooks, and the detector would not see it; without
 * the lock, a second hunt could start on the program. Shown to run exactly as
 * it is, in any terminal of this user's.
 */
function byHand(bb: string, lock: string, argv: readonly string[]): string {
  const hunt = [LOCKF, '-k', '-t', String(LOCK_WAIT_S), lock, ...argv];
  return `cd ${quote(bb)} && mkdir -p -m 700 ${quote(dirname(lock))} && ${hunt.map(quote).join(' ')}`;
}

export const POST: RequestHandler = async ({ request }) => {
  // A body that is not JSON names no program, the same as one without a handle.
  const body: unknown = await request.json().catch(() => undefined);
  const b: Record<string, unknown> = isRecord(body) ? body : {};
  const handle = b.handle;
  if (typeof handle !== 'string' || !HANDLE.test(handle))
    error(400, 'That is not a program handle.');
  // Read at the click, so a config edited since applies, and a broken one stops the launch.
  const cfg = await loadConfig().catch((e: unknown) => error(500, reason(e)));
  const targets = cfg.targetsJson;
  if (!(await listed(handle, targets))) error(400, `${handle} is not a program in ${targets}.`);
  if (!(await hasFolder(cfg.targets, handle)))
    error(400, `${handle} has no folder of its own in ${cfg.targets}.`);

  const lock = join(homedir(), STATE_DIR, 'locks', `${handle}.lock`);
  const held = await lockState(lock);
  if (held.state === 'unknown')
    error(503, `The office cannot tell whether a hunt holds ${lock}: ${held.why}.`);
  if (held.state === 'held')
    error(
      409,
      `${handle} is being hacked now: a hunt started here still holds ${lock}. Never two hunts on one program.`
    );
  const hunts = await huntsOn(cfg, handle);
  if (hunts.state === 'unknown')
    error(503, `The office cannot tell who is hacking ${handle}: ${hunts.why}.`);
  if (hunts.state === 'hunt') error(409, huntFound(handle, hunts));

  // With `launch.terminal` off a launch is a dry run too: the office opens nothing.
  const launch = b.launch === true && cfg.launch.terminal;
  // Both before the record below, so a launch that cannot start never holds a program.
  if (launch)
    await stat(TERMINAL).catch((e: unknown) =>
      error(500, `The hunt opens in ${TERMINAL}, which is not there: ${reason(e)}`)
    );
  const env = launch ? await terminalEnv() : {};
  // No wait between this check and the record below, so of two clicks only one goes through.
  const now = Date.now();
  const last = launched.get(handle);
  if (last !== undefined && now - last < RECENT_MS) {
    const min = Math.floor((now - last) / 60_000);
    error(
      409,
      `${handle} was launched from here ${min ? `${min} min` : 'under a minute'} ago. Look in Terminal: never two hunts on one program.`
    );
  }

  // The config's prompt with the handle in it, as one argv word. The default
  // starts with /goal: Claude Code runs a slash command only at the start of
  // what it is given, and /goal keeps the session going until its condition
  // holds. The detector finds the program by these same words.
  const argv = launchArgv(cfg, handle);
  const command = argv.map(quote).join(' ');
  // The time in the name gives each launch its own script, so a second
  // launch never replaces one that Terminal has not read yet.
  const stamp = new Date(now).toISOString().replace(/[-:]|\.\d+/g, '');
  const script = join(homedir(), STATE_DIR, 'launch', `${handle}-${stamp}.sh`);
  if (!launch)
    return json(
      cfg.launch.terminal
        ? { ok: true, launched: false, command, script }
        : { ok: true, launched: false, command, run: byHand(cfg.workspace, lock, argv) }
    );

  launched.set(handle, now);
  try {
    await mkdir(dirname(script), { recursive: true, mode: 0o700 });
    await mkdir(dirname(lock), { recursive: true, mode: 0o700 });
    // `wx` never writes through a file, or a link, already at this name.
    await writeFile(script, launchScript(cfg.workspace, lock, argv), { flag: 'wx', mode: 0o700 });
    await chmod(script, 0o700);
  } catch (e) {
    launched.delete(handle);
    error(500, `Could not write ${script}: ${reason(e)}`);
  }
  const r = await probe(OPEN, ['-a', TERMINAL, script], { timeout: OPEN_MS, env });
  switch (r.status) {
    case 'ok':
      break;
    // `open` can fail after Terminal has the script, as when Terminal is slow
    // to start and the request times out (-1712), so the program stays held.
    // A second copy would stop at the lock anyway.
    case 'failed':
      error(
        500,
        `Terminal did not confirm the hunt: ${r.err.trim() || `open exited ${r.code}`}. It may open it all the same, so look in Terminal before trying again.`
      );
    // `open` never ran, so nothing did and the program is free to try again.
    case 'missing':
      launched.delete(handle);
      error(500, `This computer has no ${OPEN}, and the hunt needs Terminal on a Mac.`);
    // It may have opened all the same, so the launch stays recorded and a second one waits.
    case 'timeout':
      error(
        500,
        `open did not answer in ${OPEN_MS / 1000} s. Look in Terminal before trying again.`
      );
    default: {
      const missed: never = r;
      throw new Error(`open came back as ${JSON.stringify(missed)}`);
    }
  }
  console.log(`office: hunt launched on ${handle}`);
  return json({ ok: true, launched: true, command, script });
};

// The bug-bounty office's settings, in one JSON file: where the workspace is,
// what the office runs to see who is hacking, what the Hack button starts, and
// which plan room each kind of work uses. The file is $BB_OFFICE_CONFIG, else
// ~/.config/bugbounty-office/config.json. With neither, the kit's built-in
// settings apply (bugbounty/defaults.json). The kit's Python tools read the
// same file under the same rules (bugbounty/office_config.py), so the office
// and its detector never disagree about the workspace. $BB_OFFICE_CONFIG must
// be absolute (or start with ~/): the office and the tools run from different
// folders, and a relative name would make them read two different files.
//
// A file that is there but wrong stops the bug-bounty routes with a message
// naming the file and the key. Falling back to the defaults instead would show
// another workspace, or launch another command, than the one the owner wrote.
//
// Read on every call: the file is small, and an edit then takes effect without
// a restart.
import { access, constants, readFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { isAbsolute, join, normalize, resolve } from 'node:path';
import { CODE } from '@oddboro/ledger/home';
import DEFAULTS from '../../../../../bugbounty/defaults.json' with { type: 'json' };

/** The settings, with every path absolute and every default filled in. */
export type BbConfig = {
  /** The file they came from, absolute. Unset when there is none and the defaults apply. */
  file?: string;
  /** The bug-bounty workspace. A hunt runs here, with the workspace's own CLAUDE.md and hooks. */
  workspace: string;
  /** The folder of program folders, relative to the workspace, as the file gives it. */
  targetsDir: string;
  /** The same folder, absolute. */
  targets: string;
  /** The file the exporter writes and GET /api/targets serves. */
  targetsJson: string;
  /** Where the detector leaves its snapshot (`--write`). */
  liveJson: string;
  /**
   * The log of a hunt's outgoing requests, as a path inside each program
   * folder, when the workspace keeps one. Only the detector reads it.
   */
  requestLog: string | null;
  detector: {
    /** Run by GET /api/targets/live: prints who is hacking, as JSON. */
    command: string[];
    /** Run by the Hack guard instead of loading `command`'s script with its idle cut-off lifted. */
    allSessions?: string[];
  };
  /** What writes `targetsJson`. The office never runs it: the Targets tab shows it when the file is missing. */
  exporter: { command: string[] };
  /** The exporter's optional HackerOne numbers. The office only checks them. */
  stats: { reportsCsv: string | null; programsCsv: string | null; aliases: Record<string, string> };
  launch: {
    /** False: the Hack button only shows the command, and opens nothing. */
    terminal: boolean;
    model?: string;
    effort?: string;
    permissionMode: string;
    /**
     * The hunt's first message. `{handle}` is replaced by the program's handle
     * and `{targetsDir}` by `targetsDir`.
     */
    prompt: string;
  };
  /** Room name to the plan room it stands for, the room closest to money first. */
  rooms: Record<string, string>;
  /** Claude Code agent type to the room name its work shows in. */
  agents: Record<string, string>;
  /** Python regular expressions the detector finds a hunt's program with. The detector checks them. */
  programPatterns: string[];
};

export class ConfigError extends Error {}

/** This checkout: `<repo>` in a command stands for it. */
const REPO = trimSlash(normalize(CODE));
/** A file far over this is not a settings file. */
const MAX_BYTES = 256 * 1024;
/** The room every hunt can fall back on, and the dormitory, whose plan room holds the beds. */
const MAIN_ROOM = 'SEARCH';
const DORM_ROOM = 'DORMITORY';
const DORM_BASE = 'dormitory';

/** A key the file may hold besides the settings: a note (`_comment`) or a schema link (`$schema`). */
const NOTE = /^[_$]/;
/** A plan room's id, as the plan's room templates name it. */
const ROOM_ID = /^[a-z0-9][a-z0-9-]{0,39}$/;
/** A room's name: the plan's sign for it, and the live file's word for it. */
const ROOM_NAME = /^[A-Za-z0-9][A-Za-z0-9 _.&-]{0,39}$/;
/** A Claude Code agent type. */
const AGENT = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/;
/** A value of --model or --effort. Never one Claude Code could take for a flag. */
const FLAG_VALUE = /^[A-Za-z0-9][A-Za-z0-9._:[\]-]{0,99}$/;
/** A value of --permission-mode, such as default, acceptEdits, plan or bypassPermissions. */
const MODE = /^[A-Za-z][A-Za-z-]{0,39}$/;
/**
 * A program's handle, which is its folder's name in the targets folder. The
 * exporter and the detector skip any other folder, and the Hack route takes no
 * other handle, so a handle is always a plain file name and a plain word.
 */
export const HANDLE = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$/;
/** Control characters a prompt may not hold. A newline or a tab may stay. */
const CONTROL = /[\u0000-\u0008\u000b-\u001f\u007f]/;

const TOP = [
  'workspace',
  'targetsDir',
  'targetsJson',
  'liveJson',
  'requestLog',
  'detector',
  'exporter',
  'stats',
  'launch',
  'rooms',
  'agents',
  'programPatterns'
] as const;

const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e));

function trimSlash(path: string): string {
  return path.length > 1 ? path.replace(/\/+$/, '') : path;
}

/** `~` and `~/...` are the home folder, as a shell reads them. Nothing else is touched. */
function home(path: string): string {
  if (path === '~') return homedir();
  return path.startsWith('~/') ? join(homedir(), path.slice(2)) : path;
}

/**
 * The settings file to read, and whether $BB_OFFICE_CONFIG named it. A
 * relative $BB_OFFICE_CONFIG comes back as it is, for loadConfig to refuse.
 */
export function configFile(): { path: string; named: boolean } {
  const named = process.env.BB_OFFICE_CONFIG;
  if (named) return { path: home(named), named: true };
  return { path: join(homedir(), '.config', 'bugbounty-office', 'config.json'), named: false };
}

/** The settings, read now. A file that is there but wrong throws a ConfigError saying where. */
export async function loadConfig(): Promise<BbConfig> {
  const { path, named } = configFile();
  if (named && !isAbsolute(path))
    throw new ConfigError(
      `BB_OFFICE_CONFIG must be an absolute path or start with ~/ (got ${path}): the office and the tools run from different folders`
    );
  let text: string;
  try {
    text = await readFile(path, 'utf8');
  } catch (e) {
    const code = e instanceof Error && 'code' in e ? e.code : undefined;
    if (code === 'ENOENT' && !named) return parseConfig(undefined);
    if (code === 'ENOENT')
      throw new ConfigError(`BB_OFFICE_CONFIG names ${path}, which is not there`);
    throw new ConfigError(`Could not read the office config ${path}: ${reason(e)}`);
  }
  return parseConfig(text, path);
}

/** The settings from a file's text, or the defaults alone for none. Throws a ConfigError on a bad file. */
export function parseConfig(text: string | undefined, path?: string): BbConfig {
  const where = path ?? 'bugbounty/defaults.json';
  let file: unknown = {};
  if (text !== undefined) {
    if (text.length > MAX_BYTES)
      throw new ConfigError(`${where} is too big to be the office config`);
    try {
      file = JSON.parse(text);
    } catch (e) {
      throw new ConfigError(`${where} is not JSON: ${reason(e)}`);
    }
    if (!isObject(file)) throw new ConfigError(`${where} must hold one JSON object`);
  }
  const cfg = build(file as Record<string, unknown>, DEFAULTS as Record<string, unknown>, where);
  return path ? { file: path, ...cfg } : cfg;
}

/** A ConfigError about one key. */
function bad(where: string, key: string, what: string): never {
  throw new ConfigError(`${where}: ${key} ${what}`);
}

/** A settings object whose keys are all in `known`, or notes. */
function known(where: string, key: string, v: unknown, names: readonly string[]) {
  if (!isObject(v)) bad(where, key, 'must be an object');
  for (const k of Object.keys(v))
    if (!NOTE.test(k) && !names.includes(k))
      bad(where, `${key}.${k}`, `is not a setting (known: ${names.join(', ')})`);
  return v;
}

function text(where: string, key: string, v: unknown, max = 4096): string {
  if (typeof v !== 'string' || !v) bad(where, key, 'must be a non-empty string');
  if (v.length > max) bad(where, key, `is longer than ${max} characters`);
  if (v.includes('\0')) bad(where, key, 'holds a NUL character');
  return v;
}

function absolute(where: string, key: string, v: unknown): string {
  const p = home(text(where, key, v));
  if (!isAbsolute(p)) bad(where, key, `must be an absolute path or start with ~/ (got ${p})`);
  return trimSlash(normalize(p));
}

function command(where: string, key: string, v: unknown): string[] {
  if (!Array.isArray(v) || !v.length) bad(where, key, 'must be a list of words, the program first');
  // A function, so a `$&` or `$1` in the checkout's path is not read as a pattern.
  return v.map((w, i) => home(text(where, `${key}[${i}]`, w).replaceAll('<repo>', () => REPO)));
}

/** An optional flag value: unset, null, or a word Claude Code cannot take for a flag. */
function flagValue(where: string, key: string, v: unknown): string | undefined {
  if (v === undefined || v === null) return undefined;
  if (typeof v !== 'string' || !FLAG_VALUE.test(v))
    bad(where, key, 'must be one plain word, such as a model id, and may not start with -');
  return v;
}

/** An optional file of the exporter's: absolute, or inside the workspace. */
function csv(where: string, key: string, v: unknown, workspace: string): string | null {
  if (v === undefined || v === null) return null;
  const p = home(text(where, key, v));
  return normalize(isAbsolute(p) ? p : join(workspace, p));
}

function map(
  where: string,
  key: string,
  v: unknown,
  keys: RegExp,
  values: RegExp,
  what: [string, string]
): Record<string, string> {
  if (!isObject(v)) bad(where, key, 'must be an object');
  const out: Record<string, string> = {};
  for (const [k, val] of Object.entries(v)) {
    if (NOTE.test(k)) continue;
    if (!keys.test(k)) bad(where, `${key}["${k}"]`, `is not a valid ${what[0]}`);
    if (typeof val !== 'string' || !values.test(val))
      bad(where, `${key}["${k}"]`, `must be ${what[1]}`);
    out[k] = val;
  }
  return out;
}

/**
 * The settings from `file` over `defaults`. A section the file gives
 * (detector, exporter, stats, launch) merges into the default's, key by key.
 * Any other value it gives, rooms and agents among them, replaces the default.
 */
function build(
  file: Record<string, unknown>,
  defaults: Record<string, unknown>,
  where: string
): BbConfig {
  for (const k of Object.keys(file))
    if (!NOTE.test(k) && !(TOP as readonly string[]).includes(k))
      bad(where, k, `is not a setting (known: ${TOP.join(', ')})`);
  const get = (k: (typeof TOP)[number]) => (Object.hasOwn(file, k) ? file[k] : defaults[k]);
  const section = (k: 'detector' | 'exporter' | 'stats' | 'launch', names: readonly string[]) => {
    const own = Object.hasOwn(file, k) ? known(where, k, file[k], names) : {};
    return { ...(defaults[k] as Record<string, unknown>), ...own };
  };

  const workspace = absolute(where, 'workspace', get('workspace'));
  const targetsDir = text(where, 'targetsDir', get('targetsDir'), 200);
  if (isAbsolute(targetsDir) || targetsDir.startsWith('~'))
    bad(where, 'targetsDir', 'must be a folder inside the workspace, such as "targets"');
  if (normalize(targetsDir).split('/').includes('..'))
    bad(where, 'targetsDir', 'may not leave the workspace (..)');
  if (CONTROL.test(targetsDir)) bad(where, 'targetsDir', 'holds a control character');

  const log = get('requestLog');
  let requestLog: string | null = null;
  if (log !== undefined && log !== null) {
    requestLog = text(where, 'requestLog', log, 200);
    if (isAbsolute(requestLog) || requestLog.startsWith('~'))
      bad(
        where,
        'requestLog',
        'must be a file inside each program folder, such as "logs/requests.jsonl"'
      );
    if (normalize(requestLog).split('/').includes('..'))
      bad(where, 'requestLog', 'may not leave the program folder (..)');
    if (CONTROL.test(requestLog)) bad(where, 'requestLog', 'holds a control character');
  }

  const det = section('detector', ['command', 'allSessions']);
  const detector: BbConfig['detector'] = {
    command: command(where, 'detector.command', det.command)
  };
  if (det.allSessions !== undefined && det.allSessions !== null)
    detector.allSessions = command(where, 'detector.allSessions', det.allSessions);

  const exp = section('exporter', ['command']);
  const st = section('stats', ['reportsCsv', 'programsCsv', 'aliases']);
  const stats: BbConfig['stats'] = {
    reportsCsv: csv(where, 'stats.reportsCsv', st.reportsCsv, workspace),
    programsCsv: csv(where, 'stats.programsCsv', st.programsCsv, workspace),
    aliases: map(where, 'stats.aliases', st.aliases ?? {}, HANDLE, HANDLE, [
      'folder name',
      'a program handle'
    ])
  };

  const l = section('launch', ['terminal', 'model', 'effort', 'permissionMode', 'prompt']);
  const terminal = l.terminal;
  if (typeof terminal !== 'boolean') bad(where, 'launch.terminal', 'must be true or false');
  const mode = l.permissionMode;
  if (typeof mode !== 'string' || !MODE.test(mode))
    bad(where, 'launch.permissionMode', 'must be a Claude Code permission mode, such as "default"');
  const prompt = text(where, 'launch.prompt', l.prompt);
  if (!prompt.includes('{handle}'))
    bad(where, 'launch.prompt', "must contain {handle}, where the program's handle goes");
  if (prompt.trimStart().startsWith('-'))
    bad(where, 'launch.prompt', 'may not start with -, which Claude Code would read as a flag');
  if (CONTROL.test(prompt)) bad(where, 'launch.prompt', 'holds a control character');
  const launch: BbConfig['launch'] = { terminal, permissionMode: mode, prompt };
  const model = flagValue(where, 'launch.model', l.model);
  const effort = flagValue(where, 'launch.effort', l.effort);
  if (model) launch.model = model;
  if (effort) launch.effort = effort;

  const rooms = map(where, 'rooms', get('rooms'), ROOM_NAME, ROOM_ID, [
    'room name',
    'the id of a room on the plan, such as "workspace"'
  ]);
  if (!Object.hasOwn(rooms, MAIN_ROOM))
    bad(where, 'rooms', `must name ${MAIN_ROOM}, the room a hunt goes to by default`);
  if (Object.hasOwn(rooms, DORM_ROOM) && rooms[DORM_ROOM] !== DORM_BASE)
    bad(
      where,
      `rooms["${DORM_ROOM}"]`,
      `must be "${DORM_BASE}", the plan room that holds the beds`
    );
  if (!Object.hasOwn(rooms, DORM_ROOM)) rooms[DORM_ROOM] = DORM_BASE;

  const agents = map(where, 'agents', get('agents'), AGENT, ROOM_NAME, [
    'agent type',
    'a room name'
  ]);
  for (const [type, room] of Object.entries(agents))
    if (!Object.hasOwn(rooms, room))
      bad(where, `agents["${type}"]`, `names ${room}, which is not one of the rooms`);

  const patterns = get('programPatterns');
  if (!Array.isArray(patterns))
    bad(where, 'programPatterns', 'must be a list of regular expressions');
  const programPatterns = patterns.map((p, i) => text(where, `programPatterns[${i}]`, p, 500));

  return {
    workspace,
    targetsDir,
    targets: trimSlash(normalize(join(workspace, targetsDir))),
    targetsJson: absolute(where, 'targetsJson', get('targetsJson')),
    liveJson: absolute(where, 'liveJson', get('liveJson')),
    requestLog,
    detector,
    exporter: { command: command(where, 'exporter.command', exp.command) },
    stats,
    launch,
    rooms,
    agents,
    programPatterns
  };
}

/**
 * What the office adds to the environment of its detector: the settings file
 * it read, when there is one, so a detector reads the same settings (the
 * workspace, `liveJson` and the rest) from it. With none, the defaults apply
 * to both.
 */
export function detectorEnv(cfg: BbConfig): Record<string, string> {
  return cfg.file ? { BB_OFFICE_CONFIG: cfg.file } : {};
}

/** The PATH launchd gives an app opened from the Dock, before any profile adds to it. */
export const SYSTEM_PATH = '/usr/bin:/bin:/usr/sbin:/sbin';

/** Whether a file is there and may be run. */
async function runnable(path: string): Promise<boolean> {
  try {
    await access(path, constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

/**
 * A program of the detector's commands as the office runs it: an absolute
 * path as it is; a relative one in the workspace, where both routes run the
 * detector; a bare name in the system's own PATH, never the office's. npm puts
 * the node_modules/.bin of every parent folder first on the office's PATH, and
 * from a checkout under /tmp one of them is in /tmp itself, where any local
 * account can put a `python3`. Undefined for a bare name the system lacks.
 */
export async function programPath(name: string, workspace: string): Promise<string | undefined> {
  if (isAbsolute(name)) return name;
  if (name.includes('/')) return resolve(workspace, name);
  for (const dir of SYSTEM_PATH.split(':'))
    if (await runnable(join(dir, name))) return join(dir, name);
  return undefined;
}

/**
 * The Hack button's Claude Code command for one program: the model and the
 * effort when the settings give them, the permission mode, and the prompt
 * with the handle and the targets folder in it. One argv word each, never a
 * line for a shell.
 */
export function launchArgv(cfg: BbConfig, handle: string): string[] {
  const l = cfg.launch;
  // Functions, so a `$` in either value is not read as a replacement pattern.
  const prompt = l.prompt
    .replaceAll('{targetsDir}', () => cfg.targetsDir)
    .replaceAll('{handle}', () => handle);
  return [
    'claude',
    ...(l.model ? ['--model', l.model] : []),
    ...(l.effort ? ['--effort', l.effort] : []),
    '--permission-mode',
    l.permissionMode,
    prompt
  ];
}

/** A command as one line a shell reads back the same: a word with anything but safe characters goes in single quotes. */
export function commandLine(argv: readonly string[]): string {
  return argv
    .map((w) => (/^[A-Za-z0-9_./:=@%+,-]+$/.test(w) ? w : `'${w.replaceAll("'", `'\\''`)}'`))
    .join(' ');
}

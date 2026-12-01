import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import {
  commandLine,
  ConfigError,
  configFile,
  detectorEnv,
  HANDLE,
  launchArgv,
  loadConfig,
  parseConfig,
  programPath,
  SYSTEM_PATH
} from './bb-config.ts';

const REPO = fileURLToPath(new URL('../../../../..', import.meta.url)).replace(/\/$/, '');
const FILE = '/srv/office/config.json';

/** A config's text, from an object. */
const write = (o: unknown) => JSON.stringify(o);

test('with no file the defaults apply: the kit detector, default permissions, a scoped prompt', () => {
  const cfg = parseConfig(undefined);
  assert.equal(cfg.file, undefined);
  assert.deepEqual(cfg.detector.command, [
    'python3',
    join(REPO, 'bugbounty', 'live.py'),
    '--json',
    '--write'
  ]);
  assert.equal(cfg.launch.terminal, true);
  assert.equal(cfg.launch.permissionMode, 'default');
  const argv = launchArgv(cfg, 'example-alpha');
  assert.deepEqual(argv.slice(0, 3), ['claude', '--permission-mode', 'default']);
  assert.equal(argv.length, 4);
  assert.match(argv[3], /^\/goal .*\bexample-alpha\b.*scope/);
  assert.ok(argv[3].endsWith('notes live in targets/example-alpha/.'), argv[3]);
  assert.ok(!argv.join(' ').includes('bypassPermissions'));
  assert.equal(cfg.targets, join(cfg.workspace, 'targets'));
  // Quoted as a shell must read it, whatever the checkout's path holds (a `$&` there is a word).
  assert.deepEqual(cfg.exporter.command, ['python3', join(REPO, 'bugbounty', 'export.py')]);
  assert.equal(
    commandLine(cfg.exporter.command),
    commandLine(['python3', join(REPO, 'bugbounty', 'export.py')])
  );
  // Nobody's own agent types, prompt conventions or request log: a workspace names its own.
  assert.deepEqual(cfg.agents, {});
  assert.deepEqual(cfg.programPatterns, []);
  assert.equal(cfg.requestLog, null);
  assert.deepEqual(Object.keys(cfg.rooms), [
    'NEEDS MORE INFO',
    'REPORTS',
    'VERIFY',
    'SEARCH',
    'DORMITORY'
  ]);
});

test("the prompt's {targetsDir} is the config's targets folder", () => {
  const cfg = parseConfig(write({ targetsDir: 'bounty/programs' }), FILE);
  assert.ok(
    launchArgv(cfg, 'example-bravo')[3].endsWith('notes live in bounty/programs/example-bravo/.')
  );
  // Each placeholder as many times as the prompt holds it, and nothing read as a pattern.
  const own = parseConfig(
    write({ targetsDir: 'a$&b', launch: { prompt: 'x {handle} {targetsDir} {handle}' } }),
    FILE
  );
  assert.equal(launchArgv(own, 'example-charlie')[3], 'x example-charlie a$&b example-charlie');
});

test('a handle is a folder name of letters, digits, _ . and -, starting with a letter or digit', () => {
  for (const ok of ['example-alpha', 'Example_Bravo', 'a', 'x.y', 'a'.repeat(100)])
    assert.ok(HANDLE.test(ok), ok);
  for (const no of ['', '_shared', '.git', '-x', 'has space', 'a+b', 'a/b', 'a'.repeat(101), 'a\n'])
    assert.ok(!HANDLE.test(no), JSON.stringify(no));
});

test("the floor's own room map, used until the office sends the config's, is one the config takes", () => {
  const src = readFileSync(new URL('../floor/targets.ts', import.meta.url), 'utf8');
  const block = /\bROOM_BASE = new Map\(\[(.*?)\]\);/s.exec(src)?.[1] ?? '';
  const rooms = Object.fromEntries(
    [...block.matchAll(/\[\s*'([^']+)'\s*,\s*'([^']+)'\s*\]/g)].map((m) => [m[1], m[2]])
  );
  assert.ok(Object.keys(rooms).length > 1, 'targets.ts has no ROOM_BASE map to read');
  // SEARCH among them, the dormitory as `dormitory`, and every name and plan room well formed.
  assert.deepEqual(parseConfig(write({ rooms }), FILE).rooms, rooms);
});

test('a config with its own model, effort, mode and prompt launches exactly that', () => {
  const cfg = parseConfig(
    write({
      _comment: 'notes are allowed',
      workspace: '/srv/bounty',
      targetsJson: '/srv/office/targets.json',
      detector: { command: ['python3', '<repo>/bugbounty/live.py', '--json'] },
      exporter: { command: ['python3', 'tools/export.py'] },
      launch: {
        model: 'some-model-1',
        effort: 'high',
        permissionMode: 'acceptEdits',
        prompt: '/goal hunt {handle}: notes in targets/{handle}/'
      }
    }),
    FILE
  );
  assert.equal(cfg.file, FILE);
  assert.deepEqual(launchArgv(cfg, 'example-bravo'), [
    'claude',
    '--model',
    'some-model-1',
    '--effort',
    'high',
    '--permission-mode',
    'acceptEdits',
    '/goal hunt example-bravo: notes in targets/example-bravo/'
  ]);
  assert.equal(cfg.detector.command[1], `${REPO}/bugbounty/live.py`);
  assert.equal(commandLine(cfg.exporter.command), 'python3 tools/export.py');
  // Only the settings file: a detector reads the workspace and the rest from it.
  assert.deepEqual(detectorEnv(cfg), { BB_OFFICE_CONFIG: FILE });
  assert.deepEqual(detectorEnv(parseConfig(undefined)), {});
  // Sections merge: the default terminal setting stays.
  assert.equal(cfg.launch.terminal, true);
});

test('rooms and agents replace the defaults, and the dormitory is always there', () => {
  const cfg = parseConfig(
    write({
      rooms: { REPORTS: 'mail-room', SEARCH: 'workspace', RECON: 'library' },
      agents: { 'recon-agent': 'RECON' }
    }),
    FILE
  );
  assert.deepEqual(Object.keys(cfg.rooms), ['REPORTS', 'SEARCH', 'RECON', 'DORMITORY']);
  assert.deepEqual(cfg.agents, { 'recon-agent': 'RECON' });
});

/**
 * The files the office refuses, each with the words of its rule: the whole
 * rule, not the key alone, so another rule's message about the same key fails.
 * bugbounty/live_selftest.py refuses the same files with the same words.
 */
const REFUSED: [unknown, string][] = [
  [{ workspace: 'relative/path' }, 'workspace must be an absolute path or start with ~/'],
  [{ targetsDir: '../elsewhere' }, 'targetsDir may not leave the workspace'],
  [{ targetsDir: '/abs' }, 'targetsDir must be a folder inside the workspace'],
  [{ targetsDir: 'tar\u001bgets' }, 'targetsDir holds a control character'],
  [{ launch: { prompt: 'no placeholder here' } }, 'launch.prompt must contain {handle}'],
  [
    { launch: { prompt: '--dangerously-skip-permissions {handle}' } },
    'launch.prompt may not start with -'
  ],
  [
    { launch: { prompt: 'hunt {handle}\u001b]0;x\u0007' } },
    'launch.prompt holds a control character'
  ],
  [
    { launch: { permissionMode: 'default; rm -rf ~' } },
    'launch.permissionMode must be a Claude Code permission mode'
  ],
  [{ launch: { model: '--help' } }, 'launch.model must be one plain word'],
  [{ launch: { terminal: 'yes' } }, 'launch.terminal must be true or false'],
  [{ launch: { permisionMode: 'plan' } }, 'launch.permisionMode is not a setting'],
  [{ detector: { command: [] } }, 'detector.command must be a list of words'],
  [{ rooms: { REPORTS: 'mail-room' } }, 'rooms must name SEARCH'],
  [
    { rooms: { SEARCH: 'workspace', DORMITORY: 'lobby' } },
    'rooms["DORMITORY"] must be "dormitory"'
  ],
  [{ rooms: { SEARCH: 'Not An Id' } }, 'rooms["SEARCH"] must be the id of a room on the plan'],
  [
    { agents: { reviewer: 'NOWHERE' } },
    'agents["reviewer"] names NOWHERE, which is not one of the rooms'
  ],
  [{ requestLog: '../requests.jsonl' }, 'requestLog may not leave the program folder'],
  [
    { requestLog: '/var/log/requests.jsonl' },
    'requestLog must be a file inside each program folder'
  ],
  [
    { stats: { aliases: { 'my folder': 'x' } } },
    'stats.aliases["my folder"] is not a valid folder name'
  ],
  [{ stats: { aliases: { x: 'not a handle' } } }, 'stats.aliases["x"] must be a program handle'],
  [{ stats: { aliases: ['x'] } }, 'stats.aliases must be an object'],
  [{ programPatterns: 'audit (.+)' }, 'programPatterns must be a list of regular expressions'],
  [{ workspaces: '/srv' }, 'workspaces is not a setting'],
  [[], 'must hold one JSON object']
];

test('a bad file names the file and the rule, never falling back to the defaults', () => {
  for (const [file, words] of REFUSED)
    assert.throws(
      () => parseConfig(write(file), FILE),
      (e: unknown) =>
        e instanceof ConfigError && e.message.startsWith(FILE) && e.message.includes(words),
      `expected: ${words}`
    );
  assert.throws(() => parseConfig('{ not json', FILE), /is not JSON/);
  assert.throws(
    () => parseConfig(`{${' '.repeat(256 * 1024 + 1)}}`, FILE),
    (e: unknown) =>
      e instanceof ConfigError && e.message === `${FILE} is too big to be the office config`
  );
});

test('loadConfig reads BB_OFFICE_CONFIG, else the per-user file, else the defaults', async () => {
  const home = mkdtempSync(join(tmpdir(), 'bb-config-'));
  const saved = { HOME: process.env.HOME, BB_OFFICE_CONFIG: process.env.BB_OFFICE_CONFIG };
  try {
    process.env.HOME = home;
    delete process.env.BB_OFFICE_CONFIG;
    assert.equal(configFile().path, join(home, '.config', 'bugbounty-office', 'config.json'));
    assert.equal((await loadConfig()).file, undefined);

    mkdirSync(join(home, '.config', 'bugbounty-office'), { recursive: true });
    writeFileSync(configFile().path, write({ workspace: '~/hunts' }));
    const own = await loadConfig();
    assert.equal(own.workspace, join(home, 'hunts'));
    assert.equal(own.file, configFile().path);

    const named = join(home, 'other.json');
    writeFileSync(named, write({ launch: { terminal: false } }));
    process.env.BB_OFFICE_CONFIG = named;
    assert.equal((await loadConfig()).launch.terminal, false);

    process.env.BB_OFFICE_CONFIG = '~/other.json';
    assert.equal((await loadConfig()).file, named);

    process.env.BB_OFFICE_CONFIG = join(home, 'missing.json');
    await assert.rejects(
      loadConfig(),
      /BB_OFFICE_CONFIG names .*missing\.json, which is not there/
    );

    // Relative, it would name one file for the office and another for the tools.
    process.env.BB_OFFICE_CONFIG = 'other.json';
    await assert.rejects(loadConfig(), (e: unknown) => {
      assert.ok(e instanceof ConfigError);
      assert.ok(
        e.message.startsWith(
          'BB_OFFICE_CONFIG must be an absolute path or start with ~/ (got other.json)'
        ),
        e.message
      );
      return true;
    });
  } finally {
    for (const [k, v] of Object.entries(saved))
      if (v === undefined) delete process.env[k];
      else process.env[k] = v;
    rmSync(home, { recursive: true, force: true });
  }
});

test("the detector's program: absolute as given, relative in the workspace, a bare name from the system's PATH only", async () => {
  assert.equal(await programPath('/opt/python/bin/python3', '/srv/ws'), '/opt/python/bin/python3');
  assert.equal(await programPath('tools/detect.py', '/srv/ws'), '/srv/ws/tools/detect.py');
  const sh = SYSTEM_PATH.split(':')
    .map((dir) => join(dir, 'sh'))
    .find((p) => existsSync(p));
  assert.equal(await programPath('sh', '/srv/ws'), sh);
  // A program only the office's own PATH has, as a node_modules/.bin folder of a parent of the
  // checkout would hold it: never run.
  const dir = mkdtempSync(join(tmpdir(), 'program-path-'));
  const before = process.env.PATH;
  try {
    writeFileSync(join(dir, 'planted-python3'), '#!/bin/sh\nexit 0\n', { mode: 0o755 });
    process.env.PATH = `${dir}:${before ?? ''}`;
    assert.equal(await programPath('planted-python3', '/srv/ws'), undefined);
  } finally {
    if (before === undefined) delete process.env.PATH;
    else process.env.PATH = before;
    rmSync(dir, { recursive: true, force: true });
  }
});

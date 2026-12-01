// The Hack button's route (POST /api/targets/hack) on a made-up workspace: each
// check that refuses a launch, the dry run's answer, and how the script and the
// line to start a hunt by hand are quoted. The lock check and the detector are
// stand-ins (execFile, mocked), so nothing runs and Terminal never opens. No
// request here asks for a launch: `hack` refuses to send `launch: true`.
// Run with `npm test -w @oddboro/office`.
import assert from 'node:assert/strict';
import childProcess from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { syncBuiltinESMExports } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, afterEach, beforeEach, mock, test } from 'node:test';
import { isHttpError } from '@sveltejs/kit';

// A home and a workspace of the test's own, set before the route loads. The
// route puts the programs' locks and its launch scripts under this home.
const folder = mkdtempSync(join(tmpdir(), 'targets-hack-'));
after(() => rmSync(folder, { recursive: true, force: true }));
const home = join(folder, 'home');
const workspace = join(folder, 'workspace');
mkdirSync(home);
for (const handle of ['example-alpha', 'example-bravo', 'constructor'])
  mkdirSync(join(workspace, 'targets', handle), { recursive: true });
// Another name for example-alpha: a link is no program folder of its own.
symlinkSync('example-alpha', join(workspace, 'targets', 'alpha-link'));
const targetsJson = join(folder, 'targets.json');
writeFileSync(
  targetsJson,
  JSON.stringify({
    targets: ['example-alpha', 'example-bravo', 'constructor', 'alpha-link', 'example-gone'].map(
      (handle) => ({ handle })
    )
  })
);
const configFile = join(folder, 'config.json');
process.env.HOME = home;
process.env.BB_OFFICE_CONFIG = configFile;
const { POST } = await import('../../routes/api/targets/hack/+server.ts');

const LOCKF = '/usr/bin/lockf';
const DETECTOR = '/opt/stand-in/detector';
const lockOf = (handle: string) => join(home, '.bugbounty-office', 'locks', `${handle}.lock`);

/** The office config the route reads: a workspace of its own, a stand-in detector, and `launch` over a prompt that needs quoting. */
function config(launch: Record<string, unknown> = {}) {
  writeFileSync(
    configFile,
    JSON.stringify({
      workspace,
      targetsJson,
      detector: {
        command: ['python3', '<repo>/bugbounty/live.py', '--json'],
        allSessions: [DETECTOR, '--all']
      },
      launch: {
        permissionMode: 'plan',
        prompt: "/goal audit {handle}: it's in {targetsDir}/{handle}/",
        ...launch
      }
    })
  );
}

/** How a stand-in command ends: its exit code (or a program that is not there), a timeout, and what it printed. */
type Ending = { code?: number | 'ENOENT'; killed?: boolean; out?: string; err?: string };
type Call = { cmd: string; args: string[]; cwd?: string; env?: NodeJS.ProcessEnv };
const calls: Call[] = [];
let endings: Record<string, Ending> = {};

beforeEach(() => {
  config();
  calls.length = 0;
  // By default no hunt holds the lock and the detector sees nobody.
  endings = { [LOCKF]: {}, [DETECTOR]: { out: JSON.stringify({ live: {} }) } };
  mock.method(
    childProcess,
    'execFile',
    (
      cmd: string,
      args: string[],
      options: { cwd?: string; env?: NodeJS.ProcessEnv },
      done: (e: Error | null, out: string, err: string) => void
    ) => {
      calls.push({ cmd, args, cwd: options.cwd, env: options.env });
      const end = endings[cmd] ?? { code: 'ENOENT' };
      if (end.code === 'ENOENT')
        done(
          Object.assign(new Error(`spawn ${cmd} ENOENT`), {
            code: 'ENOENT',
            syscall: `spawn ${cmd}`
          }),
          '',
          ''
        );
      else if (end.killed) done(Object.assign(new Error('timed out'), { killed: true }), '', '');
      else if (end.code !== undefined)
        done(
          Object.assign(new Error(`exited ${end.code}`), { code: end.code }),
          end.out ?? '',
          end.err ?? ''
        );
      else done(null, end.out ?? '', end.err ?? '');
      return {};
    }
  );
  syncBuiltinESMExports();
});

afterEach(() => {
  mock.restoreAll();
  syncBuiltinESMExports();
  // Whatever a test asked, Terminal never opened and nothing was written under the home folder.
  assert.ok(!calls.some((c) => c.cmd === '/usr/bin/open'), 'the route opened Terminal');
  assert.ok(!existsSync(join(home, '.bugbounty-office')), 'the route wrote under the home folder');
});

/** The route's answer to a body: its status and JSON, or the status and message it refused with. Never a launch. */
async function hack(body: unknown): Promise<{ status: number; body: Record<string, unknown> }> {
  assert.ok(
    !(typeof body === 'object' && body !== null && 'launch' in body),
    'a test never asks for a launch'
  );
  const request = new Request('http://office/api/targets/hack', {
    method: 'POST',
    body: typeof body === 'string' ? body : JSON.stringify(body)
  });
  try {
    const res = await POST({ request } as Parameters<typeof POST>[0]);
    return { status: res.status, body: (await res.json()) as Record<string, unknown> };
  } catch (e) {
    if (isHttpError(e)) return { status: e.status, body: { message: e.body.message } };
    throw e;
  }
}

const said = (r: { body: Record<string, unknown> }) => String(r.body.message);

test('a body that names no program handle is refused with 400, and nothing runs', async () => {
  for (const body of [{}, { handle: '../x' }, { handle: '-rf' }, { handle: 7 }, 'not json'])
    assert.deepEqual(await hack(body), {
      status: 400,
      body: { message: 'That is not a program handle.' }
    });
  assert.deepEqual(calls, []);
});

test('a handle the targets file does not list, or one without a folder of its own, is refused with 400', async () => {
  const unlisted = await hack({ handle: 'example-nope' });
  assert.equal(unlisted.status, 400);
  assert.equal(said(unlisted), `example-nope is not a program in ${targetsJson}.`);
  for (const handle of ['example-gone', 'alpha-link']) {
    const r = await hack({ handle });
    assert.equal(r.status, 400, handle);
    assert.match(said(r), /has no folder of its own in /);
  }
  assert.deepEqual(calls, [], 'no lock check and no detector for a program it cannot launch');
});

test('a broken config is refused with 500, naming the file and the key', async () => {
  config({ permissionMode: 'default; rm -rf ~' });
  const r = await hack({ handle: 'example-alpha' });
  assert.equal(r.status, 500);
  assert.ok(said(r).startsWith(`${configFile}: launch.permissionMode`), said(r));
  assert.deepEqual(calls, []);
});

test('a hunt started here that still holds the lock is refused with 409, before the detector runs', async () => {
  endings[LOCKF] = { code: 75 };
  const r = await hack({ handle: 'example-alpha' });
  assert.equal(r.status, 409);
  assert.equal(
    said(r),
    `example-alpha is being hacked now: a hunt started here still holds ${lockOf('example-alpha')}. Never two hunts on one program.`
  );
  assert.deepEqual(
    calls.map((c) => c.cmd),
    [LOCKF]
  );
  // The check takes the lock only while `true` runs, and with -n creates no file.
  assert.deepEqual(calls[0].args, [
    '-n',
    '-k',
    '-s',
    '-t',
    '1',
    lockOf('example-alpha'),
    '/usr/bin/true'
  ]);
});

test('a lock check that cannot answer refuses with 503: not knowing never lets a launch through', async () => {
  for (const [end, words] of [
    [{ code: 1 }, 'lockf exited 1'],
    [{ code: 'ENOENT' }, 'is not here, and the hunt needs a Mac'],
    [{ killed: true }, 'lockf did not answer in 5 s']
  ] as const) {
    endings[LOCKF] = end;
    const r = await hack({ handle: 'example-alpha' });
    assert.equal(r.status, 503, words);
    assert.ok(said(r).startsWith('The office cannot tell whether a hunt holds '), said(r));
    assert.ok(said(r).includes(words), said(r));
  }
});

test('a session the detector ties to the program, awake or idle, is refused with 409', async () => {
  endings[DETECTOR] = {
    out: JSON.stringify({
      live: { 'example-alpha': { room: 'REPORTS', pid: 4242, sessions: 2, source: 'process' } }
    })
  };
  const r = await hack({ handle: 'example-alpha' });
  assert.equal(r.status, 409);
  assert.equal(
    said(r),
    'example-alpha already has a Claude session on it (in REPORTS, pid 4242, 2 sessions), awake or idle. Never two hunts on one program: finish or close that one first.'
  );
  endings[DETECTOR] = { out: JSON.stringify({ live: { 'example-alpha': { source: 'traffic' } } }) };
  const traffic = await hack({ handle: 'example-alpha' });
  assert.equal(traffic.status, 409);
  assert.match(said(traffic), /has requests in its log from the last few minutes/);
  // Another program's hunt holds nothing here.
  endings[DETECTOR] = { out: JSON.stringify({ live: { 'example-bravo': { room: 'SEARCH' } } }) };
  assert.equal((await hack({ handle: 'example-alpha' })).status, 200);
});

test('a detector that fails, or answers without its live list, refuses with 503', async () => {
  for (const [end, words] of [
    [
      { code: 1, err: 'Traceback (most recent call last):\nValueError: broken' },
      'ValueError: broken'
    ],
    [{ code: 3 }, 'detector exited 3'],
    [{ out: 'not json' }, 'detector printed something that is not JSON'],
    [{ out: '{}' }, 'detector answered without its live list'],
    [{ code: 'ENOENT' }, `${DETECTOR} could not start`],
    [{ killed: true }, 'detector took longer than 20 s']
  ] as const) {
    endings[DETECTOR] = end;
    const r = await hack({ handle: 'example-alpha' });
    assert.equal(r.status, 503, words);
    assert.ok(said(r).startsWith('The office cannot tell who is hacking example-alpha: '), said(r));
    assert.ok(said(r).includes(words), `${said(r)} does not say ${words}`);
  }
});

test("a handle such as constructor finds nothing of Object's in the live list", async () => {
  const r = await hack({ handle: 'constructor' });
  assert.equal(r.status, 200);
  assert.equal(r.body.launched, false);
});

test('a dry run answers the command and the script it would write, and writes nothing', async () => {
  const r = await hack({ handle: 'example-alpha' });
  assert.equal(r.status, 200);
  assert.deepEqual(Object.keys(r.body).sort(), ['command', 'launched', 'ok', 'script']);
  assert.equal(r.body.ok, true);
  assert.equal(r.body.launched, false);
  // One argv word each, in single quotes; the quote in the prompt closes, escapes and reopens.
  assert.equal(
    r.body.command,
    "'claude' '--permission-mode' 'plan' '/goal audit example-alpha: it'\\''s in targets/example-alpha/'"
  );
  const script = String(r.body.script);
  assert.ok(script.startsWith(join(home, '.bugbounty-office', 'launch', 'example-alpha-')), script);
  assert.match(script, /-\d{8}T\d{6}Z\.sh$/);
  // The checks ran: the lock, then the detector, and nothing else.
  assert.deepEqual(
    calls.map((c) => c.cmd),
    [LOCKF, DETECTOR]
  );
  // A dry run records no launch: the same click answers the same way again.
  assert.equal((await hack({ handle: 'example-alpha' })).status, 200);
});

test("the detector runs in the workspace with HOME, the system's PATH, the config file and the detector's own switches, nothing else of the office's", async () => {
  const saved = { ...process.env };
  process.env.OFFICE_LIVE_IGNORE = 'some-session';
  process.env.AN_OFFICE_SECRET = 'not for the detector';
  try {
    assert.equal((await hack({ handle: 'example-bravo' })).status, 200);
  } finally {
    for (const k of ['OFFICE_LIVE_IGNORE', 'AN_OFFICE_SECRET'])
      if (saved[k] === undefined) delete process.env[k];
      else process.env[k] = saved[k];
  }
  const detector = calls.find((c) => c.cmd === DETECTOR);
  assert.ok(detector, 'the detector did not run');
  assert.equal(detector.cwd, workspace);
  assert.deepEqual(detector.args, ['--all']);
  assert.deepEqual(detector.env, {
    HOME: home,
    PATH: '/usr/bin:/bin:/usr/sbin:/sbin',
    BB_OFFICE_CONFIG: configFile,
    OFFICE_LIVE_IGNORE: 'some-session'
  });
});

test('with launch.terminal off, a click answers the whole line to start the hunt by hand', async () => {
  config({ terminal: false, model: 'some-model' });
  const r = await hack({ handle: 'example-bravo' });
  assert.equal(r.status, 200);
  assert.deepEqual(Object.keys(r.body).sort(), ['command', 'launched', 'ok', 'run']);
  const q = (s: string) => `'${s.replaceAll("'", `'\\''`)}'`;
  const lock = lockOf('example-bravo');
  assert.equal(
    r.body.run,
    `cd ${q(workspace)} && mkdir -p -m 700 ${q(join(home, '.bugbounty-office', 'locks'))} && ` +
      [
        '/usr/bin/lockf',
        '-k',
        '-t',
        '5',
        lock,
        'claude',
        '--model',
        'some-model',
        '--permission-mode',
        'plan',
        "/goal audit example-bravo: it's in targets/example-bravo/"
      ]
        .map(q)
        .join(' ')
  );
});

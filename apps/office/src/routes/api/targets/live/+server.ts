// Which targets are being hunted right now, so a figure asleep in the dormitory gets up and
// walks to the room of what its hunt is doing. Added for a bug-bounty office on top of
// Oddboro.
//
// The office does not decide who is live: the detector does (the config's `detector.command`,
// bugbounty/live.py by default), from the running claude processes (a hunt is live exactly
// while its process is), and this only runs it. That keeps the office out of the hunt (no
// request to any target can start here), and keeps one detector, the one its selftest covers.
// It runs in the workspace, with the office's environment plus the config file the office uses
// (`detectorEnv`). A bare program name in the command is found in the system's own PATH, as the
// Hack guard finds it (`programPath`), never in the office's, which starts with node_modules
// folders.
//
// One run at a time, and an answer is reused for 8 s: every open page polls, and each run lists
// every process on the computer. A run that fails still answers 200 with `error` saying why, and
// so does a config the office cannot use. For a minute it keeps the last good map, marked
// `stale`, so one slow ps does not send every figure to bed and back; after that it answers
// nobody live, with the error, and the Targets tab shows nobody hacking. The page moves the
// figures only on an answer it knows, so they stay put until the detector answers again. `--write`
// also leaves the snapshot in the config's `liveJson` for whatever else wants it; a failed run
// replaces it with the error and no list.
import { json } from '@sveltejs/kit';
import { statSync } from 'node:fs';
import { basename } from 'node:path';
import { probe, type Probe } from '@oddboro/ledger/platform';
import { refuseCrossSiteRead } from '#lib/server/bb-guard.ts';
import {
  detectorEnv,
  loadConfig,
  programPath,
  SYSTEM_PATH,
  type BbConfig
} from '#lib/server/bb-config.ts';
import type { RequestHandler } from './$types';

type Live = { generated: string; live: Record<string, unknown>; error?: string; stale?: true };
type Run = { ok: true; body: Live } | { ok: false; error: string };

const FRESH_MS = 8_000;
/** How long a failed run may keep answering with the last good map. */
const GRACE_MS = 60_000;
// A run takes well under a second, and the detector gives ps and lsof 5 s each; this only stops
// a stuck interpreter from holding the one run slot forever.
const TIMEOUT_MS = 20_000;

let last: { at: number; body: Live } | null = null;
let good: { at: number; body: Live } | null = null;
let running: Promise<Live> | null = null;

/** The detector's own timestamp format, so a failure reads like any other snapshot. */
const now = () => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');

const isDir = (path: string) => {
  try {
    return statSync(path).isDirectory();
  } catch {
    return false;
  }
};

/** What to call the detector in a message: its script, else its program. */
const nameOf = (command: readonly string[]) =>
  basename(command.slice(1).find((a) => /\.py$/.test(a)) ?? command[0]);

/** Why a run that did not finish well failed: the detector's reason when it printed one, else its last line on stderr. */
function why(cfg: BbConfig, r: Exclude<Probe, { status: 'ok' }>) {
  const name = nameOf(cfg.detector.command);
  // spawn reports a missing working folder as a missing program, so look before blaming it.
  if (r.status === 'missing')
    return isDir(cfg.workspace)
      ? `${cfg.detector.command[0]} not found to run ${name} (detector.command)`
      : `the workspace ${cfg.workspace} is not there (workspace in the office config)`;
  if (r.status === 'timeout') return `${name} took longer than ${TIMEOUT_MS / 1000} s`;
  try {
    const doc = JSON.parse(r.out) as { error?: unknown };
    if (typeof doc.error === 'string') return `${name}: ${doc.error}`;
  } catch {
    // Not JSON: fall through to stderr.
  }
  const line = r.err.trim().split('\n').pop();
  return line ? `${name}: ${line}` : `${name} failed: exited ${r.code}`;
}

async function detect(cfg: BbConfig): Promise<Run> {
  const [program, ...args] = cfg.detector.command;
  const name = nameOf(cfg.detector.command);
  const cmd = await programPath(program, cfg.workspace);
  if (!cmd)
    return {
      ok: false,
      error: `${program} is not in ${SYSTEM_PATH}, so ${name} cannot run (detector.command)`
    };
  const r = await probe(cmd, args, {
    cwd: cfg.workspace,
    timeout: TIMEOUT_MS,
    maxBuffer: 4 * 1024 * 1024,
    env: { ...process.env, ...detectorEnv(cfg) }
  });
  if (r.status !== 'ok') return { ok: false, error: why(cfg, r) };
  try {
    const doc = JSON.parse(r.out) as Partial<Live>;
    if (!doc || typeof doc.live !== 'object' || doc.live === null || Array.isArray(doc.live))
      return { ok: false, error: `${name} answered without a live map` };
    const generated = typeof doc.generated === 'string' ? doc.generated : now();
    return { ok: true, body: { generated, live: doc.live } };
  } catch (e) {
    return { ok: false, error: `${name} printed something that is not JSON: ${String(e)}` };
  }
}

/** The detector's answer, or a failed run that says why the office could not even start it. */
async function run(): Promise<Run> {
  let cfg: BbConfig;
  try {
    cfg = await loadConfig();
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : String(e) };
  }
  return detect(cfg);
}

/**
 * The answer to a failed run: the last good map for GRACE_MS, with its own `generated` and
 * marked stale, else nobody live. Either way `error` says why.
 */
function failed(error: string, at: number): Live {
  const msg = error.slice(0, 300);
  if (good && at - good.at < GRACE_MS)
    return { generated: good.body.generated, live: good.body.live, error: msg, stale: true };
  return { generated: now(), live: {}, error: msg };
}

/** Every page polling at once shares the run in flight instead of starting its own. */
function refresh(): Promise<Live> {
  running ??= run()
    .then((r) => {
      const at = Date.now();
      const body = r.ok ? r.body : failed(r.error, at);
      if (r.ok) good = { at, body };
      last = { at, body };
      return body;
    })
    .finally(() => {
      running = null;
    });
  return running;
}

export const GET: RequestHandler = async ({ request }) => {
  const refused = refuseCrossSiteRead(request);
  if (refused) return refused;
  const body = last && Date.now() - last.at < FRESH_MS ? last.body : await refresh();
  return json(body, { headers: { 'cache-control': 'no-store' } });
};

// The Targets tab's data: every bug-bounty program in the hunter's workspace,
// with where it stands, and the office's room map (`rooms`), which the floor's
// figures walk by. Added for a bug-bounty office on top of Oddboro.
//
// The office never reads the workspace itself: the exporter (bugbounty/export.py,
// or the one the config names) writes the file and this only serves it. That
// keeps the office out of the hunt (no request to any target can start here),
// and means the tab works even when the workspace is on another disk.
//
// The path is the config's `targetsJson` (lib/server/bb-config.ts). A missing
// file is not an error: the tab shows the command that writes it, run in the
// workspace as bugbounty/start-office.sh runs it.
import { json } from '@sveltejs/kit';
import { readFile } from 'node:fs/promises';
import { refuseCrossSiteRead } from '#lib/server/bb-guard.ts';
import { commandLine, configFile, loadConfig, type BbConfig } from '#lib/server/bb-config.ts';
import type { RequestHandler } from './$types';

/** A file far over this is not one an exporter wrote. */
const MAX = 4_000_000;

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e));

export const GET: RequestHandler = async ({ request }) => {
  const refused = refuseCrossSiteRead(request);
  if (refused) return refused;
  let cfg: BbConfig;
  try {
    cfg = await loadConfig();
  } catch (e) {
    // A config the office cannot use names no file to serve: say what is wrong with it.
    const { path } = configFile();
    return json({
      error: reason(e),
      hint: `Fix ${path}, or move it away to run on the defaults.`,
      path,
      targets: []
    });
  }
  const path = cfg.targetsJson;
  const rooms = cfg.rooms;
  try {
    const raw = await readFile(path, 'utf8');
    if (raw.length > MAX)
      return json({ error: `${path} is too big to be the targets file`, rooms });
    const doc = JSON.parse(raw) as Record<string, unknown>;
    if (!Array.isArray(doc.targets)) return json({ error: `${path} has no targets list`, rooms });
    return json({ ...doc, path, rooms });
  } catch (e) {
    const why = reason(e);
    // No file yet is the normal first run, so say what writes it rather than failing.
    return json({
      error: why.includes('ENOENT') ? `No targets file at ${path}` : why,
      hint: `${commandLine(['cd', cfg.workspace])} && ${commandLine(cfg.exporter.command)}`,
      path,
      rooms,
      targets: []
    });
  }
};

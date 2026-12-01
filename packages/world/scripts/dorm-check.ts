// Checks a Main Street layout before the office reads it: it composes, it
// leaves no cell empty, every spot can be walked to from the front door, every
// way into a dormitory wing leads somewhere, and every room the office sends
// hunts to has the seats they need. The dormitory wing generator
// (bugbounty/gen_dorm.py) writes its plan, wing and grounds to temporary files
// and runs this on those paths, and only moves them into place when it passes.
// A layout can render cleanly and still wall a bed off, so the walk is what is
// checked, not the picture.
//
//   node packages/world/scripts/dorm-check.ts                    the files on disk
//   node packages/world/scripts/dorm-check.ts --plan p.json --room wing.json --room grounds.json
//   node packages/world/scripts/dorm-check.ts --expect-rest 28 --need 28
//   node packages/world/scripts/dorm-check.ts --need-room nmi-office='NEEDS MORE INFO'
//
// A `--room` file stands in for the template with the same id. It composes
// against the compiled sprite catalog, the one the office uses, so a sprite
// that was never compiled fails here too. `--need-room base[=NAME]` asks for a
// room of that template on the plan, every one of them labelled NAME when given:
// the office sends each kind of hunt to one of them. Every run checks that each
// room hunts walk to seats enough of them at once: the rooms the labelled
// `--need-room` flags name (gen_dorm.py passes the office config's map), or the
// config's default map without any. Exits 1 on any failure.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { DIST } from '@oddboro/sprites/load';
import { composeWorld } from '../src/compose.ts';
import { loadSpaces } from '../src/load.ts';
import type { FloorPlan, PlacedSpot, RoomTemplate, SpriteCatalog, World } from '../src/types.ts';

const args = process.argv.slice(2);
const values = (name: string) => args.flatMap((a, i) => (a === `--${name}` ? [args[i + 1]] : []));
const count = (name: string) => {
  const v = values(name)[0];
  return v === undefined ? undefined : Number(v);
};
const readJson = <T>(file: string) => JSON.parse(readFileSync(file, 'utf8')) as T;
/** Each `--need-room base[=NAME]`, as its template id and its label if one is given. */
const needRooms = values('need-room').map((want): [base: string, name?: string] => {
  const cut = want.indexOf('=');
  return cut < 0 ? [want] : [want.slice(0, cut), want.slice(cut + 1)];
});

// A seat is a spot a hunt's figure sits on: its activity is not one of these
// (a copy of NOT_A_HUNT in apps/office/src/lib/floor/targets.ts, the list the
// office hands spots out by) and its pose is `sit`. A figure that finds no free
// spot in its room stands on the floor, and one at a standing spot, such as an
// arcade, stands as well, so neither counts.
const NOT_A_SEAT = new Set(['rest', 'talk', 'wait', 'home']);
/**
 * The office config's default map (bugbounty/defaults.json): each room hunts
 * walk to, and the live file's name for it.
 */
const DEFAULT_ROOMS: [base: string, name: string][] = [
  ['workspace', 'SEARCH'],
  ['mail-room', 'REPORTS'],
  ['library', 'VERIFY'],
  ['nmi-office', 'NEEDS MORE INFO']
];
/** Hunts a room holds at once, by the live file's name for it: ten in SEARCH, five anywhere else. */
const huntsIn = (name: string) => (name === 'SEARCH' ? 10 : 5);
/**
 * Odds whose own room it is, by template id: the manager the office starts
 * with works in the workspace. Each takes one seat there, its desk while in
 * and the one the office keeps free for it while out, never both.
 */
const ODDS_IN: Record<string, number> = { workspace: 1 };
/** One seat more: for a screen switched off, or an Odd on a break in a hunt's seat. */
const SPARE = 1;

const spaces = loadSpaces();
const templates: Record<string, RoomTemplate> = { ...spaces.rooms };
for (const file of values('room')) {
  const t = readJson<RoomTemplate>(file);
  templates[t.id] = t;
}
const planFile = values('plan')[0];
const plan = planFile ? readJson<FloorPlan>(planFile) : spaces.plans['main-street'];
const catalog = readJson<{ sprites: SpriteCatalog }>(join(DIST, 'meta.json')).sprites;

const failures: string[] = [];
let world: World;
try {
  world = composeWorld(plan, templates, catalog, { actors: false });
} catch (e) {
  console.error(`FAIL: the layout does not compose: ${(e as Error).message}`);
  process.exit(1);
}
const { width, height, walkable } = world;
const xy = (i: number) => `${i % width},${Math.floor(i / width)}`;

const empty = world.cells.flatMap((c, i) => (c.kind === 'void' ? [i] : []));
console.log(`world ${width}x${height} tiles, ${empty.length} empty cells`);
if (empty.length)
  failures.push(
    `${empty.length} cells nothing fills, first at ${empty.slice(0, 5).map(xy).join(' ')}`
  );
if (world.missing.length) failures.push(`sprites not in the catalog: ${world.missing.join(', ')}`);

// Odds come in off the street: start on the sidewalk tile right below the door.
const door = world.rooms.find((r) => r.id.startsWith('front-door#'));
const seen = new Uint8Array(width * height);
if (!door) failures.push('no front door');
else {
  const start = (door.y + door.h) * width + door.x;
  console.log(`front door at ${door.x},${door.y}, walking from ${xy(start)}`);
  if (!walkable[start]) failures.push(`the tile below the front door (${xy(start)}) is not floor`);
  else {
    const queue = [start];
    seen[start] = 1;
    while (queue.length) {
      const c = queue.pop()!;
      const [x, y] = [c % width, Math.floor(c / width)];
      for (const [nx, ny] of [
        [x + 1, y],
        [x - 1, y],
        [x, y + 1],
        [x, y - 1]
      ]) {
        const n = ny * width + nx;
        if (nx < 0 || ny < 0 || nx >= width || ny >= height || seen[n] || !walkable[n]) continue;
        seen[n] = 1;
        queue.push(n);
      }
    }
  }
}

// A spot with an approach is entered only from it, as the office walks; one
// without may be entered from any side.
const reached = (s: PlacedSpot) => {
  const [x, y] = s.approach ?? s.tile;
  const sides = s.approach
    ? [[0, 0]]
    : [
        [0, 0],
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1]
      ];
  return sides.some(([dx, dy]) => {
    const [ax, ay] = [x + dx, y + dy];
    return ax >= 0 && ay >= 0 && ax < width && ay < height && seen[ay * width + ax] === 1;
  });
};
const byRoom = new Map<string, { ok: number; blocked: string[] }>();
for (const s of world.spots) {
  const kind = s.room.split('#')[0];
  const e = byRoom.get(kind) ?? { ok: 0, blocked: [] };
  if (reached(s)) e.ok++;
  else e.blocked.push(`${s.id} at ${s.tile.join(',')}`);
  byRoom.set(kind, e);
}
for (const [kind, e] of [...byRoom].sort(([a], [b]) => a.localeCompare(b))) {
  console.log(`  ${kind.padEnd(16)} ${String(e.ok).padStart(4)} reachable`);
  if (e.blocked.length)
    failures.push(
      `${e.blocked.length} ${kind} spots unreachable: ${e.blocked.slice(0, 3).join('; ')}`
    );
}

// Seats in each room hunts walk to, counting only those a walk from the front
// door reaches. The office pools every room of one template, and a template two
// names send their hunts to holds both at once, so both add up.
const plural = (n: number, word: string) => (n === 1 ? word : `${word}s`);
const labelled = needRooms.filter((r): r is [string, string] => r[1] !== undefined);
const sentTo = new Map<string, string[]>();
for (const [base, name] of labelled.length ? labelled : DEFAULT_ROOMS)
  if (base !== 'dormitory' && name !== 'DORMITORY')
    sentTo.set(base, [...(sentTo.get(base) ?? []), name]);
for (const [base, names] of sentTo) {
  const hunts = names.reduce((n, name) => n + huntsIn(name), 0);
  const odds = ODDS_IN[base] ?? 0;
  const min = hunts + odds + SPARE;
  const label = names.join(' + ');
  const why = `${hunts} ${plural(hunts, 'hunt')}${odds ? `, ${odds} ${plural(odds, 'Odd')}` : ''}, ${SPARE} spare`;
  const found = new Set(world.rooms.filter((r) => r.id.startsWith(`${base}#`)).map((r) => r.id));
  if (!found.size) {
    failures.push(`no ${base} room on the plan, and ${label} needs ${min} seats there`);
    continue;
  }
  const seats = world.spots.filter(
    (s) => found.has(s.room) && !NOT_A_SEAT.has(s.activity) && s.pose === 'sit' && reached(s)
  ).length;
  console.log(
    `  ${label.padEnd(16)} ${String(seats).padStart(4)} ${plural(seats, 'seat')} in ${base}, needs ${min} (${why})`
  );
  if (seats < min)
    failures.push(
      `${base} (${label}) has ${seats} ${plural(seats, 'seat')} a hunt can sit on, fewer than the ${min} it needs (${why})`
    );
}

// Idle Odds rest only in a dormitory wing, so those are the beds that count.
const wings = world.rooms.filter((r) => r.id.startsWith('dormitory#'));
const beds = world.spots.filter((s) => s.activity === 'rest' && s.room.startsWith('dormitory#'));

// A wing's ways in are the floor cells of its east wall. The walk above only
// proves each bed is reached by some way, so a way in that a prop or a wall
// blocks on either side would pass as long as another one still works: here
// each one must be floor to walk on from its west, through it, and to its east.
let ways = 0;
const blockedWays: string[] = [];
for (const r of wings) {
  const x = r.x + r.w - 1;
  let open = 0;
  for (let y = r.y; y < r.y + r.h; y++) {
    if (world.cells[y * width + x].kind !== 'floor') continue;
    open++;
    const dead = [x - 1, x, x + 1].filter(
      (cx) => cx < 0 || cx >= width || !walkable[y * width + cx]
    );
    if (dead.length) blockedWays.push(`${r.id} at ${x},${y} (blocked at ${dead.join('/')},${y})`);
  }
  if (!open) failures.push(`${r.id} has no way in through its east wall`);
  ways += open;
}
if (blockedWays.length)
  failures.push(
    `${blockedWays.length} ways into a wing lead nowhere: ${blockedWays.slice(0, 3).join('; ')}`
  );
console.log(`${wings.length} dormitory wings, ${beds.length} beds, ${ways} ways in`);

// The rooms the office walks a hunt's figure to. A base plan that lost one, or
// lost its label, still composes and walks, so only asking for it catches that.
for (const [base, name] of needRooms) {
  const found = world.rooms.filter((r) => r.id.startsWith(`${base}#`));
  if (!found.length) failures.push(`no ${base} room on the plan`);
  else if (name !== undefined) {
    const off = found.filter((r) => r.name !== name);
    if (off.length) failures.push(`${off[0].id} is labelled "${off[0].name}", not "${name}"`);
  }
}
const expect = count('expect-rest');
const need = count('need');
if (expect !== undefined && beds.length !== expect)
  failures.push(`${beds.length} beds, expected ${expect}`);
if (need !== undefined && beds.length < need)
  failures.push(`${beds.length} beds, fewer than the ${need} needed`);

if (failures.length) {
  for (const f of failures) console.error(`FAIL: ${f}`);
  process.exit(1);
}
console.log('OK');

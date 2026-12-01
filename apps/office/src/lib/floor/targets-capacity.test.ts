// How many hunts the job rooms hold at once, on the real Main Street floor:
// ten in SEARCH and five in each other room, all getting out of bed at the
// same moment, from every wing of the dormitory. Each one must end sitting on
// a spot of its own room: none left standing on the floor for want of a seat,
// and none standing at an arcade. SEARCH must keep its Odd's desk free. It all
// holds with a screen switched off in every room too, since a switch belongs
// to one prop and each desk seat is a prop of its own. The world is the one
// the office composes (the plan and rooms on disk, the compiled catalog); the
// floor has no renderer, and nothing goes to the network. Run with
// `npm test -w @oddboro/office`.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { afterEach, beforeEach, test as nodeTest } from 'node:test';
import { Texture } from 'pixi.js';
import { DIST } from '@oddboro/sprites/load';
import { composeWorld, TILE, type PlacedSpot, type SpriteCatalog } from '@oddboro/world';
import { loadSpaces } from '@oddboro/world/load';
import type { Floor } from './engine.ts';
import { TargetFigures, type LiveHunts } from './targets.ts';

/**
 * Each room a hunt can walk to, as a config names it, its template id, and the
 * hunts it must hold: the default rooms, and the other rooms of the plan that a
 * config can send hunts to.
 */
const ROOMS: [name: string, base: string, hunts: number][] = [
  ['SEARCH', 'workspace', 10],
  ['WORKSPACE EAST', 'workspace-east', 5],
  ['LOBBY', 'lobby', 5],
  ['REPORTS', 'mail-room', 5],
  ['BREAK ROOM', 'break-room', 5],
  ['KITCHEN', 'kitchen', 5],
  ['VERIFY', 'library', 5],
  ['NEEDS MORE INFO', 'nmi-office', 5]
];
const HUNTS = ROOMS.reduce((n, [, , hunts]) => n + hunts, 0);
/** Spots that are nobody's place to hunt, as targets.ts has them. */
const NOT_A_HUNT = new Set(['rest', 'talk', 'wait', 'home']);
/** Simulated seconds any walk across the building takes, with room to spare. */
const MOST = 600;
const STEP = 0.05;

const catalog = (
  JSON.parse(readFileSync(join(DIST, 'meta.json'), 'utf8')) as { sprites: SpriteCatalog }
).sprites;
const { rooms, plans } = loadSpaces();
const world = composeWorld(plans['main-street'], rooms, catalog, { actors: false });
const spotById = new Map(world.spots.map((s) => [s.id, s]));
const seatsIn = (base: string) =>
  world.spots.filter((s) => s.room.startsWith(`${base}#`) && !NOT_A_HUNT.has(s.activity));

/** The dormitory's wings, and how many beds they hold. */
const WINGS = world.rooms.filter((r) => r.id.startsWith('dormitory#')).map((r) => r.id);
const BEDS = world.spots.filter(
  (s) => s.activity === 'rest' && s.room.startsWith('dormitory#')
).length;
/**
 * A target in every bed but a few, as in the office: targets.ts keeps fewer
 * beds than this for the Odds, so no target is left off the floor.
 */
const SLACK = 8;
const HANDLES = Array.from(
  { length: BEDS - SLACK },
  (_, i) => `target-${String(i).padStart(3, '0')}`
);
/**
 * This fork commits a plan with the fewest wings that seat these hunts, but
 * `bugbounty/start-office.sh` sizes the dormitory for your own programs, and a
 * dormitory with beds for fewer targets than HUNTS never has that many hunts
 * at once. The tests below then skip and say why, and
 * `python3 bugbounty/gen_dorm.py --targets 45` sizes the dormitory for them.
 */
const SKIP =
  BEDS - SLACK < HUNTS &&
  `the dormitory has beds for ${BEDS - SLACK} targets, fewer than the ${HUNTS} hunts these tests start`;
const test = (name: string, fn: () => void) => nodeTest(name, { skip: SKIP }, fn);
/** The hunters are every seventh target through the list, so they get up all over the dormitory. */
const STRIDE = 7;
/** Props the owner can switch off: the floor makes a switch for each one with a light or a glowing pixel. */
const SWITCHED = new Set([
  ...world.lights.map((l) => l.obj),
  ...world.spots.filter((s) => catalog[s.prop]?.emissive).map((s) => s.obj)
]);

/** Every animation of the compiled atlas, each frame a blank texture: the looks the figures wear. */
const atlas = JSON.parse(readFileSync(join(DIST, 'atlas.json'), 'utf8')) as {
  animations: Record<string, string[]>;
};
const animations = Object.fromEntries(
  Object.entries(atlas.animations).map(([key, frames]) => [key, frames.map(() => Texture.EMPTY)])
);
/** Both staff bodies are this tall, so a head over a tile says where the feet are. */
const BODY = catalog.staff.height;

const floorOf = () =>
  ({
    world,
    atlas: { sheet: { animations }, catalog },
    objects: { addChild() {} },
    shadows: { addChild() {} },
    invalidate() {},
    nightTint: 0xffffff
  }) as unknown as Floor;

/** Where a figure's head is while it stands or sits on a tile, as `tagOf` gives it. */
const headOver = ([x, y]: [number, number]) => ({
  x: x * TILE + TILE / 2,
  y: (y + 1) * TILE - BODY + 2
});

/**
 * One screen switched off in each room: the switch that darkens the most work
 * seats there, never the desk an Odd sits at. Its seats, which the page's
 * `oddsHold` keeps every target off.
 */
function darkScreens(odd: Set<string>): Set<string> {
  const oddDesks = new Set([...odd].map((id) => spotById.get(id)?.obj));
  const dark = new Set<string>();
  for (const [, base] of ROOMS) {
    const bySwitch = new Map<string, string[]>();
    for (const s of seatsIn(base))
      if (s.activity === 'work' && SWITCHED.has(s.obj) && !oddDesks.has(s.obj))
        bySwitch.set(s.obj, [...(bySwitch.get(s.obj) ?? []), s.id]);
    const worst = [...bySwitch.values()].sort((a, b) => b.length - a.length)[0] ?? [];
    for (const id of worst) dark.add(id);
  }
  assert.ok(
    [...dark].some((id) => id.startsWith('workspace#')),
    'SEARCH has a screen to switch off'
  );
  return dark;
}

const warnings: string[] = [];
const quiet = { fetch: globalThis.fetch, warn: console.warn };
let made: TargetFigures | undefined;
beforeEach(() => {
  warnings.length = 0;
  console.warn = (...parts: unknown[]) => void warnings.push(parts.map(String).join(' '));
  globalThis.fetch = (() => {
    throw new Error('this test goes to no network');
  }) as typeof fetch;
});
afterEach(() => {
  made?.destroy();
  made = undefined;
  console.warn = quiet.warn;
  globalThis.fetch = quiet.fetch;
});

/**
 * Lays every target in its bed, starts all the hunts at once, and walks them
 * until each one is where its hunt took it. `odd` is what SEARCH's Odd holds
 * there now (none while it is asleep elsewhere), `kept` the seats kept for it,
 * as the page passes them, and `dark` the seats whose screen is off.
 */
function fillRooms(odd: Set<string>, kept: number, dark = new Set<string>()) {
  const held = new Set([...odd, ...dark]);
  const figures = new TargetFigures(floorOf(), {
    occupied: () => held,
    spare: (base) => (base === 'workspace' ? kept : 0),
    onhover: () => {},
    onopen: () => {}
  });
  made = figures;
  // The room map the page passes, as an office config with these rooms sends it.
  figures.seat(HANDLES, Object.fromEntries(ROOMS.map(([name, base]) => [name, base])));
  // The first answer seats its hunters without a walk, as the office does on
  // opening. Nobody hunts in it, so every hunt below walks from its bed.
  figures.follow({});
  const live: LiveHunts = {};
  let n = 0;
  for (const [name, , hunts] of ROOMS)
    for (let i = 0; i < hunts; i++)
      live[HANDLES[(n++ * STRIDE) % HANDLES.length]] = { room: name, since: 'now' };
  assert.equal(Object.keys(live).length, HUNTS, 'every hunt is on a target of its own');
  // Where each hunter got up from: the dormitory wing of its bed.
  const wings = new Set(
    figures
      .holding()
      .filter((h) => Object.hasOwn(live, h.name))
      .map((h) => spotById.get(h.spot)?.room)
      .filter((room) => room?.startsWith('dormitory#'))
  );
  assert.deepEqual([...wings].sort(), [...WINGS].sort(), 'hunters get up in every wing');
  figures.follow(live);

  // An awake figure reports its own tile and the next two of its walk, so one
  // tile each means every walk is over: to a seat, or to a place to stand.
  let seconds = 0;
  while (figures.steps().length > HUNTS && seconds < MOST) {
    figures.tick(STEP);
    seconds += STEP;
  }
  /** The spot each hunt took. A figure standing on the floor took none. */
  const places = new Map<string, PlacedSpot>();
  for (const h of figures.holding()) {
    const s = spotById.get(h.spot);
    if (s && !s.room.startsWith('dormitory#')) places.set(h.name, s);
  }
  return { figures, live, places, seconds };
}

/** Everything that must hold once the rooms are full, whatever the Odd holds and the owner switched off. */
function assertSeated(
  run: ReturnType<typeof fillRooms>,
  odd: Set<string>,
  kept: number,
  dark = new Set<string>()
) {
  const { figures, live, places, seconds } = run;
  assert.deepEqual(warnings, [], 'no target left off the floor, and none without a place');
  assert.ok(seconds < MOST, `still walking after ${MOST} s`);
  assert.equal(figures.steps().length, HUNTS, 'every hunter is up and has stopped walking');
  const used = new Set<string>();
  for (const [handle, { room }] of Object.entries(live)) {
    const base = ROOMS.find(([name]) => name === room)![1];
    const s = places.get(handle);
    assert.ok(s, `${handle} (${room}) stands on the floor: no seat was free for it`);
    assert.ok(
      s.room.startsWith(`${base}#`),
      `${handle} is hunting in ${room} but sits in ${s.room}`
    );
    assert.ok(!NOT_A_HUNT.has(s.activity), `${handle} took ${s.id}, a ${s.activity} spot`);
    assert.equal(s.pose, 'sit', `${handle} (${room}) stands at ${s.id}: a hunt sits`);
    assert.ok(!dark.has(s.id), `${handle} works at ${s.id}, whose screen is off`);
    assert.ok(!used.has(s.id), `${s.id} is taken twice`);
    used.add(s.id);
    assert.deepEqual(
      figures.tagOf(handle),
      { ...headOver(s.tile), room },
      `${handle} is on ${s.id}`
    );
  }
  for (const [name, base, hunts] of ROOMS) {
    const here = [...used].filter((id) => id.startsWith(`${base}#`)).length;
    assert.equal(here, hunts, `${name}: ${here} seated, ${hunts} hunting`);
  }
  // SEARCH's Odd keeps what it holds, and the seats kept for it stay free and lit.
  for (const id of odd) assert.ok(!used.has(id), `a target took ${id}, which the Odd holds`);
  const free = seatsIn('workspace').filter(
    (s) => !used.has(s.id) && !odd.has(s.id) && !dark.has(s.id)
  );
  assert.ok(free.length >= kept, `${free.length} SEARCH seats free, ${kept} kept for its Odd`);
}

test('the rooms seat 10 hunts in SEARCH and 5 in each other room at once, its Odd away and a seat kept', () => {
  const odd = new Set<string>();
  assertSeated(fillRooms(odd, 1), odd, 1);
});

test('the same with SEARCH at its tightest: its Odd at a desk and one more seat kept', () => {
  // The page keeps a seat only for an Odd away from its room, so this is
  // more than it ever keeps: ten hunts, the Odd's desk and a spare make twelve.
  const odd = new Set([seatsIn('workspace')[0].id]);
  assertSeated(fillRooms(odd, 1), odd, 1);
});

test('a screen switched off in every room still seats them all, its Odd away and a seat kept', () => {
  const odd = new Set<string>();
  const dark = darkScreens(odd);
  assertSeated(fillRooms(odd, 1, dark), odd, 1, dark);
});

test('the same with its Odd at a desk, which keeps no other seat', () => {
  const odd = new Set([seatsIn('workspace')[0].id]);
  const dark = darkScreens(odd);
  assertSeated(fillRooms(odd, 0, dark), odd, 0, dark);
});

// Bug-bounty programs on the floor, for the bug-bounty office. Each
// target is one figure asleep in a dormitory bed. It gets up while a real hunt
// on that program runs, walks to the room of what the hunt is doing, and goes
// back to bed when the hunt stops, so where a figure is says how its hunt
// stands.
//
// A target is not an Odd. Hiring an Odd starts a Claude run, which cannot hunt,
// and an Odd per program would weigh on every run's prompt. So a target is only a
// figure: a StaffActor, for the paths, the poses and the night tint, kept out
// of the page's `actors`. The page's sync takes anyone off the staff list off
// the floor, and everything that reads `actors` takes each one for an Odd.
//
// Nothing here goes to the network. The page reads the targets and the
// office's room map (`seat`) and asks who is hacking (`follow`) once for the
// floor and the Targets tab alike, so the figure and its card never tell two
// stories.
import type { FederatedPointerEvent, Sprite } from 'pixi.js';
import type { PlacedSpot, World } from '@oddboro/world';
import type { Floor } from './engine.ts';
import { StaffActor } from './staff.ts';
import type { StaffProfile } from '../staff/roster.ts';

/**
 * A room map that stands in until the page passes the office config's to
 * `seat`, or when the office sends none: the live file's name for each room,
 * and the room's id on the plan.
 */
const ROOM_BASE = new Map([
  ['NEEDS MORE INFO', 'nmi-office'],
  ['REPORTS', 'mail-room'],
  ['VERIFY', 'library'],
  ['SEARCH', 'workspace'],
  ['DORMITORY', 'dormitory']
]);
/**
 * Where a hunt goes when its own room has no place for it: a name the floor
 * does not know, a room this plan lacks, or one with no place left to reach.
 */
const FALLBACK_ROOM = 'SEARCH';
const DORM = 'dormitory';
/** Beds kept for the Odds, the ones nearest the office: a free Odd sleeps in the dormitory too. */
const ODD_BEDS = 4;
/**
 * A press that moves farther than this, in screen pixels, is a drag of the
 * floor. It is the engine's own line (`bindCamera` in engine.ts), so a press
 * is never both a pan of the floor and a tap on a figure.
 */
const DRAG_PX = 4;
/** Spots that are nobody's place to hunt: a bed, the owner's desk and door, the way out. */
const NOT_A_HUNT = new Set(['rest', 'talk', 'wait', 'home']);
/** Floor tiles a figure tries, nearest the middle first, in a room with no free spot. */
const TILE_TRIES = 8;
/** The id of a floor tile taken as a place to stand: no spot on the plan has one like it. */
const FLOOR_ID = 'floor:';
/** A staff body's variant, `<body>@<variant>/<pose>`, each drawn with the pose a sleeper sits in. */
const VARIANT = /^(staff(?:-[a-z0-9]+)?)@([^/]+)\/sit-down$/;

/** The hunts running now, by target handle: the room of what each is doing, and since when. */
export type LiveHunts = Record<string, { room: string; since: string }>;

export type TargetFiguresOptions = {
  /** Spots the Odds hold now, and desks whose screen is off. A target takes none of them. */
  occupied: () => Set<string>;
  /**
   * How many free spots a room keeps, by room base id, for its Odds who are
   * elsewhere now: a busy hunt never leaves an Odd without its desk.
   */
  spare: (base: string) => number;
  /** The pointer came onto a figure, or left it. */
  onhover: (handle: string | undefined) => void;
  /** A tap on a figure, not a drag of the floor. */
  onopen: (handle: string) => void;
};

type Look = { sprite: string; variant: string };
type Figure = {
  handle: string;
  look: Look;
  bed: PlacedSpot;
  actor: StaffActor;
  /**
   * The live file's name for the room its hunt holds a place in, for the tag.
   * Set only once a place is found. Unset while no hunt runs.
   */
  room?: string;
  /** The plan room that place is in. */
  base?: string;
  /** The place itself: a spot of the room, or a floor tile when none was free. Unset in bed. */
  dest?: PlacedSpot;
  /** A room it found no place in, already warned about. */
  stuck?: string;
};

export class TargetFigures {
  /** Bumps whenever a bed or a hunt's place changes hands, so the page's Send tab reads them again. */
  version = 0;
  private floor: Floor;
  private opts: TargetFiguresOptions;
  private figures = new Map<string, Figure>();
  /** Figures walking or at a hunt: the only ones that take a step each frame. */
  private awake = new Set<Figure>();
  /** The night tint the sleepers last took. */
  private tint = -1;
  private seated = false;
  /** The last word on who is hacking, kept until the figures are seated. */
  private live: LiveHunts | undefined;
  /** The first word on who is hacking seats its hunters at once, as the office opening does for Odds. */
  private first = true;
  private gone = false;
  /** Room names that send their hunts elsewhere, each warned about once. */
  private moved = new Set<string>();
  /** Room name to plan room id: the office config's map once seated, else `ROOM_BASE`. */
  private rooms: ReadonlyMap<string, string> = ROOM_BASE;

  constructor(floor: Floor, opts: TargetFiguresOptions) {
    this.floor = floor;
    this.opts = opts;
  }

  /**
   * One figure per target, each lying in its bed already. The targets in
   * handle order take the beds in order, less the beds kept for the Odds and
   * any an Odd sleeps in now. Targets past the beds stay off the floor.
   * `rooms` is the office config's room map (GET /api/targets), which every
   * hunt walks by from then on. Without one, `ROOM_BASE` stays.
   */
  seat(handles: string[], rooms?: Readonly<Record<string, unknown>>) {
    if (this.seated || this.gone) return;
    this.seated = true;
    if (rooms) this.rooms = roomMap(rooms);
    const beds = bedsIn(this.floor.world);
    const kept = oddBeds(this.floor.world, beds);
    // An Odd already asleep, as when its look loaded before the targets did, keeps its bed.
    const odds = this.opts.occupied();
    const free = beds.filter((b) => !kept.has(b.id) && !odds.has(b.id));
    const sorted = [...new Set(handles)].sort(byText);
    if (sorted.length > free.length)
      console.warn(
        `bugbounty-office: ${sorted.length} targets and ${free.length} dormitory beds for them ` +
          `(${beds.length} in all, less the Odds' beds): ` +
          `${sorted.length - free.length} stay off the floor, from ${sorted[free.length]} on.`
      );
    const looks = looksIn(this.floor);
    if (!looks.length && sorted.length)
      console.warn('bugbounty-office: the atlas has no staff look to draw a target in.');
    if (looks.length)
      sorted.slice(0, free.length).forEach((handle, i) => {
        const look = looks[hash(handle) % looks.length];
        const bed = free[i];
        try {
          this.figures.set(handle, { handle, look, bed, actor: this.inBed(handle, look, bed) });
        } catch (e) {
          // One look that cannot be drawn costs one figure, not the floor.
          console.warn(
            `bugbounty-office: ${handle} could not be drawn as ${look.sprite}@${look.variant}`,
            e
          );
        }
      });
    this.tint = this.floor.nightTint;
    this.version++;
    this.floor.invalidate();
    if (this.live) this.apply(this.live);
  }

  /**
   * The latest answer on who is hacking. The page passes only answers that
   * say: a read that failed is no news, so nobody goes back to bed for it.
   */
  follow(live: LiveHunts) {
    if (this.gone) return;
    this.live = live;
    if (this.seated) this.apply(live);
  }

  /** A figure lying in its bed already: it walks from nowhere. */
  private inBed(handle: string, look: Look, bed: PlacedSpot): StaffActor {
    // All StaffActor reads of a profile: an id for its tempo, a name, its art and a room.
    const profile = {
      id: `target:${handle}`,
      name: handle,
      sprite: look.sprite,
      variant: look.variant,
      room: DORM
    } as StaffProfile;
    const a = new StaffActor(this.floor, profile, bed.tile);
    // From its own tile the walk is empty, so it is in bed already.
    a.sendTo(bed);
    a.arrive();
    // The pose for the bed, and the light of the hour.
    a.update(0);
    a.sprite.on('pointerover', () => this.opts.onhover(handle));
    a.sprite.on('pointerout', () => this.opts.onhover(undefined));
    whenTapped(a.sprite, () => this.opts.onopen(handle));
    return a;
  }

  /** Each figure follows its hunt: up and to its room, to another room, or back to bed. */
  private apply(live: LiveHunts) {
    const instant = this.first;
    this.first = false;
    let changed = false;
    for (const f of this.figures.values())
      if (this.place(f, roomOf(live, f.handle), instant)) changed = true;
    if (!changed) return;
    this.version++;
    this.floor.invalidate();
  }

  /** One figure to where its hunt is, or to bed with none. True when anything about it changed. */
  private place(f: Figure, room: string | undefined, instant: boolean): boolean {
    if (!room) {
      f.stuck = undefined;
      // Asleep, and it stays so.
      if (!f.room) return false;
      f.room = undefined;
      this.toBed(f);
      return true;
    }
    if (room === f.room) return false;
    const base = this.baseOf(room);
    // A hunt in the dormitory keeps its figure in its own bed: only the tag says it is up to something.
    if (base === DORM) {
      this.toBed(f);
      f.room = room;
      return true;
    }
    // The same room under another name: only the tag changes, and nobody gets up.
    if (f.dest && f.base === base) {
      f.room = room;
      return true;
    }
    if (this.hunt(f, room, base, instant)) return true;
    // It keeps what it holds, and the next answer tries again.
    if (f.stuck !== room) {
      f.stuck = room;
      console.warn(
        `bugbounty-office: ${f.handle} is hacking in ${room}, and no place there can be reached.`
      );
    }
    return false;
  }

  /** The plan room a live room name stands for: SEARCH's for a name the floor or this plan has no room for. */
  private baseOf(room: string): string {
    const base = this.rooms.get(room);
    const rooms = this.floor.world.rooms;
    if (base && (base === DORM || rooms.some((r) => r.id.startsWith(`${base}#`)))) return base;
    if (!this.moved.has(room)) {
      this.moved.add(room);
      console.warn(
        base
          ? `bugbounty-office: this plan has no ${room} room (${base}): its hunters go to ${FALLBACK_ROOM}.`
          : `bugbounty-office: the live file names a room the floor has no place for, "${room}": its hunters go to ${FALLBACK_ROOM}.`
      );
    }
    return this.rooms.get(FALLBACK_ROOM)!;
  }

  /** Up for a hunt: to a free place in its room, else in SEARCH. False when no place in either can be reached. */
  private hunt(f: Figure, room: string, base: string, instant: boolean): boolean {
    const search = this.rooms.get(FALLBACK_ROOM)!;
    for (const b of base === search ? [base] : [base, search])
      for (const to of this.places(f, b)) {
        if (!f.actor.sendTo(to)) continue;
        f.room = room;
        f.base = b;
        f.dest = to;
        f.stuck = undefined;
        f.actor.profile.room = b;
        if (instant) f.actor.arrive();
        this.awake.add(f);
        return true;
      }
    return false;
  }

  /** Back to its own bed: a walk, or a new figure in it at once when no path leads there. */
  private toBed(f: Figure) {
    // Asleep in it already.
    if (!f.dest && !this.awake.has(f)) return;
    f.dest = f.base = undefined;
    f.actor.profile.room = DORM;
    if (f.actor.sendTo(f.bed)) return void this.awake.add(f);
    // No way back, as when the floor changed under it.
    this.awake.delete(f);
    f.actor.destroy();
    f.actor = this.inBed(f.handle, f.look, f.bed);
  }

  /**
   * Where a hunt in room `base` can put this figure, best first: the room's
   * free spots, less the ones its own Odds will come back to, then floor
   * tiles nearest the middle of the room.
   */
  private places(f: Figure, base: string): PlacedSpot[] {
    const theirs = this.held(f);
    const odds = this.opts.occupied();
    const free = this.floor.world.spots.filter(
      (s) =>
        s.room.startsWith(`${base}#`) &&
        !NOT_A_HUNT.has(s.activity) &&
        !theirs.has(s.id) &&
        !odds.has(s.id)
    );
    const keep = this.opts.spare(base);
    return [
      ...free.slice(0, Math.max(0, free.length - keep)),
      ...this.tiles(f, base).slice(0, TILE_TRIES)
    ];
  }

  /** Walkable tiles inside the room's walls that no spot uses and no other figure stands on. */
  private tiles(f: Figure, base: string): PlacedSpot[] {
    const w = this.floor.world;
    const at = (x: number, y: number) => y * w.width + x;
    const busy = new Set<number>();
    for (const s of w.spots) {
      busy.add(at(...s.tile));
      if (s.approach) busy.add(at(...s.approach));
    }
    for (const g of this.figures.values()) if (g !== f && g.dest) busy.add(at(...g.dest.tile));
    const found: { spot: PlacedSpot; d: number }[] = [];
    for (const r of w.rooms) {
      if (!r.id.startsWith(`${base}#`)) continue;
      const [cx, cy] = [r.x + (r.w - 1) / 2, r.y + (r.h - 1) / 2];
      // One tile in from each side: the room's own edge is wall, or a doorway.
      for (let y = r.y + 1; y < r.y + r.h - 1; y++)
        for (let x = r.x + 1; x < r.x + r.w - 1; x++)
          if (w.walkable[at(x, y)] && !busy.has(at(x, y)))
            found.push({ spot: standing(r.id, x, y), d: Math.abs(x - cx) + Math.abs(y - cy) });
    }
    return found.sort((a, b) => a.d - b.d).map((t) => t.spot);
  }

  /** Every bed a target sleeps in and every place a hunt took, but `except`'s own place. */
  private held(except?: Figure): Set<string> {
    const out = new Set<string>();
    for (const f of this.figures.values()) {
      out.add(f.bed.id);
      if (f.dest && f !== except) out.add(f.dest.id);
    }
    return out;
  }

  /** Every bed a target sleeps in and every place a hunt took. No Odd takes one. */
  reserved(): Set<string> {
    return this.held();
  }

  /** Who holds which spot, for the Send tab: each target its bed, and the place its hunt took. */
  holding(): { spot: string; id: string; name: string }[] {
    const out: { spot: string; id: string; name: string }[] = [];
    for (const f of this.figures.values()) {
      const id = f.actor.profile.id;
      out.push({ spot: f.bed.id, id, name: f.handle });
      if (f.dest && !f.dest.id.startsWith(FLOOR_ID))
        out.push({ spot: f.dest.id, id, name: f.handle });
    }
    return out;
  }

  /** Where a figure's tag goes, in world pixels, and the room of its hunt if one runs. */
  tagOf(handle: string): { x: number; y: number; room?: string } | undefined {
    const f = this.figures.get(handle);
    if (!f || !f.actor.visible) return undefined;
    const { x, y } = f.actor.head;
    return { x, y, room: f.room };
  }

  /** The tiles the awake figures stand on and step to next, so doors open for them. */
  steps(): [number, number][] {
    return [...this.awake].flatMap((f) => f.actor.steps);
  }

  /**
   * One frame. Only figures walking or at a hunt take a step: a sleeper costs
   * nothing, and takes the new light only when the night tint changes.
   */
  tick(dt: number) {
    if (this.floor.nightTint !== this.tint) {
      this.tint = this.floor.nightTint;
      for (const f of this.figures.values()) if (!this.awake.has(f)) f.actor.update(0);
    }
    for (const f of this.awake) {
      // In bed since an earlier frame: this step lays it down, and then it sleeps.
      const settled = !f.dest && !f.actor.moving;
      f.actor.update(dt);
      if (settled) this.awake.delete(f);
    }
  }

  /** Off the floor for good: the page unmounted, or a hot reload rebuilt it. */
  destroy() {
    this.gone = true;
    for (const f of this.figures.values()) f.actor.destroy();
    this.figures.clear();
    this.awake.clear();
  }
}

/**
 * Call `fn` when the sprite is tapped. Pixi's pointertap also fires for a drag
 * of the floor that starts and ends on the sprite, which only meant to move
 * the view. So the press is followed on the window, as the engine follows it,
 * and one that ever moved farther than `DRAG_PX` is no tap. Pixi hears the
 * pointerup first (its listener captures on the window), so the tap is judged
 * before this lets go of the press.
 */
export function whenTapped(sprite: Sprite, fn: () => void): void {
  let press: { x: number; y: number; moved: boolean } | undefined;
  const move = (e: PointerEvent) => {
    if (press && Math.hypot(e.clientX - press.x, e.clientY - press.y) > DRAG_PX) press.moved = true;
  };
  const end = () => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', end);
    window.removeEventListener('pointercancel', end);
  };
  sprite.on('pointerdown', (e: FederatedPointerEvent) => {
    end();
    press = { x: e.clientX, y: e.clientY, moved: false };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  });
  sprite.on('pointertap', () => {
    const p = press;
    press = undefined;
    if (p && !p.moved) fn();
  });
}

/**
 * The office config's room map, as the page passed it: each name to a plan
 * room id, the dormitory always the beds' own. One without FALLBACK_ROOM
 * could strand a hunt with nowhere to go, so the built-in map stays then.
 */
function roomMap(rooms: Readonly<Record<string, unknown>>): ReadonlyMap<string, string> {
  const out = new Map<string, string>();
  for (const [name, base] of Object.entries(rooms))
    if (typeof base === 'string' && /^[a-z0-9][a-z0-9-]*$/.test(base)) out.set(name, base);
  out.set('DORMITORY', DORM);
  if (out.has(FALLBACK_ROOM)) return out;
  console.warn(
    `bugbounty-office: the office's room map names no ${FALLBACK_ROOM} room, so the floor keeps its own.`
  );
  return ROOM_BASE;
}

/** The room a target's hunt is in now, if one runs. Own keys only: a handle such as "constructor" finds nothing of Object's. */
function roomOf(live: LiveHunts, handle: string): string | undefined {
  const room: unknown = Object.hasOwn(live, handle) ? live[handle]?.room : undefined;
  return typeof room === 'string' && room ? room : undefined;
}

/** A tile of a room as a place to stand, for a hunt whose room had no free spot. */
const standing = (room: string, x: number, y: number): PlacedSpot => ({
  id: `${FLOOR_ID}${room}:${x},${y}`,
  prop: 'floor',
  obj: '',
  name: 'floor',
  room,
  // Work with no seat: the pose falls back to standing, facing the room.
  activity: 'work',
  facing: 'down',
  pose: 'stand',
  tile: [x, y]
});

/** The dormitory's beds, wing by wing, then row by row from the left: the same order on every load. */
function bedsIn(world: World): PlacedSpot[] {
  const wing = (room: string) => Number(room.slice(room.indexOf('#') + 1)) || 0;
  return world.spots
    .filter((s) => s.activity === 'rest' && s.room.startsWith(`${DORM}#`))
    .sort(
      (a, b) =>
        wing(a.room) - wing(b.room) ||
        a.tile[1] - b.tile[1] ||
        a.tile[0] - b.tile[0] ||
        byText(a.id, b.id)
    );
}

/**
 * The beds kept for the Odds: the `ODD_BEDS` a walk from where Odds stand
 * reaches first, so a free Odd sleeps a few steps from its room and not wings
 * away. One breadth-first pass from every such place gives each tile its
 * walk. A tie keeps the beds' own order, so it is the same on every load.
 */
function oddBeds(world: World, beds: PlacedSpot[]): Set<string> {
  const { width, height, walkable } = world;
  const walk = new Int32Array(width * height).fill(-1);
  const queue: number[] = [];
  const from = ([x, y]: [number, number]) => {
    const i = y * width + x;
    if (walkable[i] && walk[i] < 0) {
      walk[i] = 0;
      queue.push(i);
    }
  };
  // Everywhere an Odd works or waits, but no bed or couch, and not the way out.
  for (const s of world.spots)
    if (!s.room.startsWith(`${DORM}#`) && s.activity !== 'rest' && s.activity !== 'home')
      from(s.approach ?? s.tile);
  for (let q = 0; q < queue.length; q++) {
    const i = queue[q];
    const x = i % width;
    const y = (i - x) / width;
    for (const [nx, ny] of [
      [x + 1, y],
      [x - 1, y],
      [x, y + 1],
      [x, y - 1]
    ]) {
      const j = ny * width + nx;
      if (nx < 0 || ny < 0 || nx >= width || ny >= height || !walkable[j] || walk[j] >= 0) continue;
      walk[j] = walk[i] + 1;
      queue.push(j);
    }
  }
  // A bed is entered from its approach: the bed tile itself is no floor.
  const far = (b: PlacedSpot) => {
    const [x, y] = b.approach ?? b.tile;
    const d = walk[y * width + x];
    return d < 0 ? Infinity : d;
  };
  return new Set(
    [...beds]
      .sort((a, b) => far(a) - far(b))
      .slice(0, ODD_BEDS)
      .map((b) => b.id)
  );
}

/**
 * The staff looks the atlas holds, in a fixed order, so a handle wears the
 * same one on every load. StaffActor falls back on a look's idle-down for any
 * pose it lacks, so a look without one could not be drawn at all.
 */
function looksIn(floor: Floor): Look[] {
  const anims = floor.atlas.sheet.animations;
  const looks: Look[] = [];
  for (const key of Object.keys(anims)) {
    const m = VARIANT.exec(key);
    // A drawn look (`look-<odd>-<version>`) is one Odd's own face: no target wears it.
    if (
      m &&
      !m[2].startsWith('look-') &&
      floor.atlas.catalog[m[1]] &&
      anims[`${m[1]}@${m[2]}/idle-down`]
    )
      looks.push({ sprite: m[1], variant: m[2] });
  }
  looks.sort((a, b) => byText(`${a.sprite}@${a.variant}`, `${b.sprite}@${b.variant}`));
  if (looks.length) return looks;
  // No variant drawn: the plain body, which StaffActor finds under `staff/<pose>`.
  return anims['staff/idle-down'] && floor.atlas.catalog.staff
    ? [{ sprite: 'staff', variant: '' }]
    : [];
}

/** FNV-1a, so a handle picks the same look on every load. */
function hash(s: string): number {
  let h = 2166136261;
  for (const ch of s) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return h >>> 0;
}

/** Code-point order: the same on every machine, whatever its language. */
const byText = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);

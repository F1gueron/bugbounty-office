// Can an Odd walk from the street to every spot in every room? A layout that
// renders cleanly can still wall a room off, and a picture does not show it.
import { loadSprites } from '@oddboro/sprites/load';
import { spriteMeta } from '@oddboro/sprites/px';
import { composeWorld } from '../src/compose.ts';
import { loadSpaces } from '../src/load.ts';
import type { SpriteCatalog } from '../src/types.ts';

const { palette, sprites, errors } = loadSprites();
if (errors.length) {
  console.error(errors.join('\n'));
  process.exit(1);
}
const catalog: SpriteCatalog = Object.fromEntries(
  [...sprites.values()].map((d) => [d.name, spriteMeta(d, palette)])
);
const { rooms, plans } = loadSpaces();
const world = composeWorld(plans['main-street'], rooms, catalog, { actors: false });
const { width, height, walkable } = world;

// start on the sidewalk, right below the front door
const door = world.rooms.find((r) => r.id.startsWith('front-door'))!;
const start = (door.y + door.h) * width + door.x;
const seen = new Uint8Array(width * height);
const q = [start];
seen[start] = 1;
while (q.length) {
  const c = q.pop()!;
  const x = c % width,
    y = (c - x) / width;
  for (const [dx, dy] of [
    [1, 0],
    [-1, 0],
    [0, 1],
    [0, -1]
  ]) {
    const nx = x + dx,
      ny = y + dy;
    if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
    const n = ny * width + nx;
    if (!seen[n] && walkable[n]) {
      seen[n] = 1;
      q.push(n);
    }
  }
}
console.log(`front door at ${door.x},${door.y} · start walkable: ${walkable[start]}`);
const byRoom = new Map<string, { ok: number; bad: number; badAt: string[] }>();
for (const s of world.spots) {
  const [ax, ay] = s.approach ?? s.tile;
  const ok = !!seen[ay * width + ax];
  const room = (s.room ?? '?').split('#')[0];
  const e = byRoom.get(room) ?? { ok: 0, bad: 0, badAt: [] };
  ok ? e.ok++ : (e.bad++, e.badAt.push(`${s.id}@${ax},${ay}`));
  byRoom.set(room, e);
}
for (const [room, e] of [...byRoom].sort())
  console.log(
    `  ${room.padEnd(16)} ${String(e.ok).padStart(3)} reachable  ${e.bad ? `${e.bad} BLOCKED ${e.badAt.slice(0, 3).join(' ')}` : ''}`
  );

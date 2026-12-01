// Which activities each room offers. Idle Odds rest, so `rest` must live in ONE room.
import { loadSprites } from '@oddboro/sprites/load';
import { spriteMeta } from '@oddboro/sprites/px';
import { composeWorld } from '../src/compose.ts';
import { loadSpaces } from '../src/load.ts';
import type { SpriteCatalog } from '../src/types.ts';
const { palette, sprites } = loadSprites();
const catalog: SpriteCatalog = Object.fromEntries(
  [...sprites.values()].map((d) => [d.name, spriteMeta(d, palette)])
);
const { rooms, plans } = loadSpaces();
const world = composeWorld(plans['main-street'], rooms, catalog, { actors: false });
const t = new Map<string, Map<string, number>>();
for (const s of world.spots) {
  const r = (s.room ?? '?').split('#')[0];
  const m = t.get(r) ?? new Map();
  m.set(s.activity, (m.get(s.activity) ?? 0) + 1);
  t.set(r, m);
}
for (const [r, m] of [...t].sort())
  console.log(`  ${r.padEnd(15)} ${[...m].map(([a, n]) => `${a}:${n}`).join('  ')}`);

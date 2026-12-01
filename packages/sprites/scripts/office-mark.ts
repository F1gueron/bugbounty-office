// Draws this office's mark, the gold beetle in mark/office.px, into the office's
// favicon: apps/office/static/logo.png, 256 by 256, the one icon
// apps/office/src/app.html links (the office has no web manifest). The beetle
// sits on a square of teal abyss to the edges, at the largest whole-pixel size
// that leaves at least one of its pixels free on every side, so no edge blurs.
// The office is a fork of Oddboro with a name of its own (`PRODUCT_NAME`,
// @oddboro/ledger/product), so its icon is its own too. scripts/mark.ts still
// draws Oddboro's mark, the glowing O, into Oddboro's site and desktop app,
// which this fork keeps as Oddboro made them.
//
//   npm run office-mark -w @oddboro/sprites
import { readFileSync, writeFileSync } from 'node:fs';
import { loadPalette } from '../src/load.ts';
import { createImage, drawImage, encodePng, scaleImage } from '../src/png.ts';
import { hexToRgba, parsePx, renderFrame } from '../src/px.ts';

const ROOT = new URL('../../../', import.meta.url).pathname;
const OUT = 'apps/office/static/logo.png';
const SIZE = 256;
/** The square behind the beetle, as a palette key: teal abyss, the deepest colour there is. */
const BACKGROUND = '7';

const palette = loadPalette();
const source = 'mark/office.px';
const mark = parsePx(
  readFileSync(new URL(`../${source}`, import.meta.url), 'utf8'),
  source,
  palette
);
const cell = Math.floor(SIZE / (Math.max(mark.width, mark.height) + 1));
const beetle = scaleImage(renderFrame(mark, mark.frames[0], palette), cell);
const icon = createImage(SIZE, SIZE);
const ground = hexToRgba(palette.colors[BACKGROUND].hex);
for (let i = 0; i < SIZE * SIZE; i++) icon.data.set(ground, i * 4);
drawImage(
  icon,
  beetle,
  Math.floor((SIZE - beetle.width) / 2),
  Math.floor((SIZE - beetle.height) / 2)
);
writeFileSync(ROOT + OUT, encodePng(icon));
console.log(`${OUT}: ${mark.width} by ${mark.height} pixels at ${cell} each`);

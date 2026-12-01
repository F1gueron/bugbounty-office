// Modified for bugbounty-office: see MODIFICATIONS.md.
// The office's music: one track per audio file in static/audio/, which
// vite.config.ts lists when the office builds or its dev server starts
// (`audioFiles`, as `__AUDIO_FILES__`). New Altitude holds Oddboro's own 25
// tracks, so LICENSE-ASSETS keeps the folder out of the Apache license and a
// fork may ship without them: with no file there the list is empty, the player
// says how to add music, and focus noise still plays. A track of Oddboro's
// keeps its id and title below, so an owner's loved and passed ones stay put.
// Any other file is a track named after its file. Oddboro's files carry a
// title tag and nothing else.

export type Track = { id: string; title: string; src: string; artist?: string };

/** Oddboro's own tracks, by file name without `.m4a`, in their order. */
const ODDBORO: { id: string; title: string }[] = [
  { id: 'good-morning-neighbor', title: 'Good Morning, Neighbor' },
  { id: 'early-bus', title: 'Early Bus' },
  { id: 'porch-light', title: 'Porch Light' },
  { id: 'first-coffee', title: 'First Coffee' },
  { id: 'second-coffee', title: 'Second Coffee' },
  { id: 'long-way-round', title: 'The Long Way Round' },
  { id: 'around-the-block', title: 'Around the Block' },
  { id: 'last-bus-home', title: 'Last Bus Home' },
  { id: 'running-late', title: 'Running Late' },
  { id: 'window-seat', title: 'Window Seat' },
  { id: 'open-window', title: 'Open Window' },
  { id: 'nothing-urgent', title: 'Nothing Urgent' },
  { id: 'kettle-on', title: 'Kettle On' },
  { id: 'two-oclock', title: "Two O'Clock" },
  { id: 'long-lunch', title: 'Long Lunch' },
  { id: 'garden-path', title: 'Garden Path' },
  { id: 'watering-the-ferns', title: 'Watering the Ferns' },
  { id: 'swivel-chair', title: 'Swivel Chair' },
  { id: 'puzzle-box', title: 'Puzzle Box' },
  { id: 'loose-ends', title: 'Loose Ends' },
  { id: 'quiet-floor', title: 'Quiet Floor' },
  { id: 'blinds-up', title: 'Blinds Up' },
  { id: 'sticky-notes', title: 'Sticky Notes' },
  { id: 'filing-day', title: 'Filing Day' },
  { id: 'lunch-walk', title: 'Lunch Walk' }
];

/**
 * The audio files the player takes: every browser plays these two. Not a hidden
 * file, such as the `._` copy macOS leaves beside a file on some drives.
 */
export const AUDIO_FILE = /^[^./\\][^/\\]*\.(m4a|mp3)$/i;

/** Where the music lives in the checkout, for the player's word on adding some. */
export const AUDIO_FOLDER = 'apps/office/static/audio/';

/** A file's name as a title: its extension off, and `-` or `_` read as spaces when it has none. */
function titleFrom(file: string): string {
  const name = file.replace(/\.[^.]+$/, '');
  const words = name.includes(' ') ? name : name.replace(/[-_]+/g, ' ');
  const title = words.replace(/\s+/g, ' ').trim();
  return title ? title[0].toUpperCase() + title.slice(1) : file;
}

/**
 * The tracks for these file names: Oddboro's own first, in their order and
 * under their titles, then any other file in name order. A name the player
 * cannot take, or a second file for an id already taken, is left out.
 */
export function listTracks(files: readonly string[]): Track[] {
  const found = new Set(files.filter((f) => AUDIO_FILE.test(f)));
  const out: Track[] = ODDBORO.filter((t) => found.has(`${t.id}.m4a`)).map((t) => ({
    ...t,
    src: `/audio/${t.id}.m4a`,
    artist: 'Oddboro'
  }));
  const ids = new Set(out.map((t) => t.id));
  for (const file of [...found].sort()) {
    const id = file.replace(/\.[^.]+$/, '');
    if (ids.has(id)) continue;
    ids.add(id);
    out.push({ id, title: titleFrom(file), src: `/audio/${encodeURIComponent(file)}` });
  }
  return out;
}

/** The files Vite found in static/audio/. Outside Vite, as under `node --test`, none. */
const FILES: readonly string[] =
  typeof __AUDIO_FILES__ !== 'undefined' && Array.isArray(__AUDIO_FILES__) ? __AUDIO_FILES__ : [];

export const TRACKS: Track[] = listTracks(FILES);

/** A new owner's first visit opens on this one, when it is there. */
export const OPENING = 'good-morning-neighbor';

/** The address of a track, or undefined for an id that is not one. */
export const trackSrc = (id: string): string | undefined => TRACKS.find((t) => t.id === id)?.src;

/**
 * Filtered pink noise for concentration, a 32 second loop. It plays on its
 * own, outside the shuffle. Made with ffmpeg alone, no recording: 34 seconds
 * of noise, filtered, then the last 2 crossfaded into the first 2, so the end
 * runs straight into the start.
 *
 *   ffmpeg -f lavfi -i 'anoisesrc=color=pink:amplitude=0.30:sample_rate=24000:seed=104729:duration=35'
 *     -filter_complex '[0:a]highpass=f=70,lowpass=f=2200,atrim=start=1:end=35,asetpts=PTS-STARTPTS,
 *       asplit=2[s1][s2];[s1]atrim=start=2:end=34,asetpts=PTS-STARTPTS[a];
 *       [s2]atrim=start=0:end=2,asetpts=PTS-STARTPTS[b];[a][b]acrossfade=d=2:c1=qsin:c2=qsin[out]'
 *     -map '[out]' -ac 1 -c:a aac -b:a 48k -movflags +faststart -map_metadata -1 focus-noise.m4a
 */
export const FOCUS_NOISE = '/sounds/focus-noise.m4a';

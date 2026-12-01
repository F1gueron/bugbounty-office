// The player's tracks come from the audio files the office finds, so a fork
// without Oddboro's music has none and one with its own has those. Run with
// `npm test -w @oddboro/office`.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { AUDIO_FILE, listTracks, OPENING, TRACKS, trackSrc } from './tracks.ts';

test('no file is no track, and outside Vite the office finds none', () => {
  assert.deepEqual(listTracks([]), []);
  assert.deepEqual(TRACKS, []);
  assert.equal(trackSrc(OPENING), undefined);
});

test("Oddboro's own tracks keep their ids, titles and order, in any order of files", () => {
  const tracks = listTracks(['porch-light.m4a', 'two-oclock.m4a', 'good-morning-neighbor.m4a']);
  assert.deepEqual(tracks, [
    {
      id: 'good-morning-neighbor',
      title: 'Good Morning, Neighbor',
      src: '/audio/good-morning-neighbor.m4a',
      artist: 'Oddboro'
    },
    {
      id: 'porch-light',
      title: 'Porch Light',
      src: '/audio/porch-light.m4a',
      artist: 'Oddboro'
    },
    { id: 'two-oclock', title: "Two O'Clock", src: '/audio/two-oclock.m4a', artist: 'Oddboro' }
  ]);
});

test('any other file is a track named after it, after Oddboro’s, in name order', () => {
  const tracks = listTracks(['night_drive.mp3', 'Blue in Green.m4a', 'early-bus.m4a', 'a--b.MP3']);
  assert.deepEqual(
    tracks.map((t) => [t.id, t.title, t.src, t.artist]),
    [
      ['early-bus', 'Early Bus', '/audio/early-bus.m4a', 'Oddboro'],
      ['Blue in Green', 'Blue in Green', '/audio/Blue%20in%20Green.m4a', undefined],
      ['a--b', 'A b', '/audio/a--b.MP3', undefined],
      ['night_drive', 'Night drive', '/audio/night_drive.mp3', undefined]
    ]
  );
});

test('only m4a and mp3 files count, never a hidden one, and one id plays one file', () => {
  for (const name of ['song.m4a', 'song.MP3', 'two words.mp3'])
    assert.ok(AUDIO_FILE.test(name), name);
  for (const name of ['._song.m4a', '.m4a', 'cover.jpg', 'notes.txt', 'song.ogg', 'a/b.mp3'])
    assert.ok(!AUDIO_FILE.test(name), name);
  assert.deepEqual(
    listTracks(['song.mp3', 'song.m4a', '._song.m4a']).map((t) => t.src),
    ['/audio/song.m4a']
  );
  // A track of Oddboro's is its .m4a: another file of that name is the owner's own.
  assert.deepEqual(
    listTracks(['early-bus.mp3']).map((t) => [t.title, t.artist]),
    [['Early bus', undefined]]
  );
});

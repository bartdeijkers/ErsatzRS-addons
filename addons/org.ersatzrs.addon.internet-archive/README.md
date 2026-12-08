# Internet Archive add-on

This add-on imports public video from the [Internet Archive](https://archive.org)
as ErsatzRS add-on lists and plays it through the managed FFmpeg runtime. Use it
to build your own channels from archived television, films and other public
video. Nothing is downloaded permanently: every programme streams from
archive.org when it airs.

Version 0.3.1 supports ErsatzRS 1.2 and every later 1.x release.

## Supported links

Paste one of these links when you add a list in **Settings > Add-ons**:

| Link | Result |
|---|---|
| `https://archive.org/details/<item>` | One entry per video in the item. An item with a single video becomes one entry named after the item. |
| `https://archive.org/details/<item>/<file>` | Only that video. |
| `https://archive.org/details/<collection>` | Every video item in the collection (up to 10,000). |
| `https://archive.org/search?query=<terms>` | Every video item matching the search (up to 10,000). |

ErsatzRS selects this add-on automatically for `archive.org` links.

## What is imported

Title, description, date, run time, subjects, creators, languages and the
item thumbnail are mapped into the shared metadata document. Known Archive
collections set the content kind (for example `feature_films` becomes a movie
and `classic_tv` a television episode); everything else is left on automatic.
Items that are withdrawn or lending-restricted stay visible as unavailable, so
saved local replacements keep playing.

For playback the add-on picks one file per uploaded video, preferring the
Archive's H.264 derivative, and remuxes it without re-encoding: MP4-family files
as MPEG-TS, other containers as Matroska. Seeking uses the Archive's byte-range
support.

## Prerequisites

- **[Deno](https://deno.com/)** on the `PATH` of the account that runs ErsatzRS
  (Linux x64/ARM64, Windows x64 and macOS).
- On Linux ARMv7, where Deno publishes no build, **Node.js 22.18 or newer**
  runs the same sources instead.

The managed FFmpeg runtime is supplied by ErsatzRS. **Check** reports the
add-on as unavailable until the runtime and FFmpeg are found.

## Fair use of the Archive

Requests identify themselves with an `ErsatzRS-InternetArchive/<version>`
User-Agent, as the Archive's
[guidance for automated access](https://archive.org/developers/bots.html) asks.
Discovery makes one metadata request per page of a list plus one Advanced
Search request (sorted by identifier, so pages stay stable) per page of
results. Details are then fetched one item at a time, paced by the host's
**Minimum detail wait** and **Maximum detail wait** settings. Playback makes
one metadata request per programme start. A `429 Too Many Requests` answer
is reported as `provider-rate-limited` and, during detail fetching, retried
after the Archive's `Retry-After` delay (60 seconds when it gives none).

Rights differ per item. Much of the Archive is public domain or Creative
Commons, but not everything is. You are responsible for checking that your use
of an item is permitted. Consider [supporting the Archive](https://archive.org/donate),
whose bandwidth every programme uses.

## Import and limits

Lists use the host's resumable import: discovery pages through the source and
is saved after every page, so an interrupted import continues where it
stopped, and a list is publishable once its overview is complete. Each item's
full description, run time and availability then arrive through per-item
detail fetching, which never blocks the first publication. A collection or
search item that holds several videos stays one entry and plays its first
video; link the item itself to list every video.

The generated Remote Streams library is scanned in one pass. Collections close
to 10,000 items may fall back to shortened descriptions there to stay within
the host's output limits. The per-item licence in the review editor is a
planned follow-up.

## Subtitles

When preferred or fallback subtitle languages are set in ErsatzRS, the add-on
offers the subtitle files that were uploaded with an item. It downloads only
the subtitle files, never the video, and hands ErsatzRS one SubRip track per
requested language.

- **Language** comes from the file name: `film.en.srt`, `film.nl-NL.vtt`,
  `film.eng.srt`, `film_ENG.srt` or `film English.srt`. A file without a
  recognisable language in its name is not used.
- **Only manual tracks.** The Archive's own speech recognition output
  (`*.asr.srt`, `*.asr.vtt`), files named as automatic captions and captions
  with per-word timings (YouTube's automatic tracks) are skipped, because
  ErsatzRS accepts manually made subtitles only. Mirrored uploads can still
  contain machine-made captions without those markers; the add-on cannot
  tell those apart.
- **Formats.** SubRip is preferred; WebVTT is converted to SubRip. Text is
  stored as UTF-8 (older Windows-1252 files are converted).
- In an item with several videos, a subtitle file belongs to the video whose
  name it starts with.

On Linux and macOS, Deno may write only into the host's staging directory for
the request. Windows batch files cannot read that directory from the request,
so on Windows the subtitle step runs with general file access and the add-on
itself writes only inside the staging directory.

## Development

The provider logic is in `libexec/*.mts` and runs unchanged under Deno and
Node.js. Offline tests use recorded fixture documents and never contact
archive.org:

```sh
python3 -m unittest tests.test_internet_archive
```

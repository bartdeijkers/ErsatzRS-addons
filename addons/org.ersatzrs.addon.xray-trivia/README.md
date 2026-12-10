# X-Ray and IMDb trivia

Page 230 identifies the cast and roles of the programme on air. Page 231
shows IMDb trivia for the same title. A receiver's Reveal key shows spoilers.
Trivia without an explicit `isSpoiler: false` stays hidden. A credit with
`isSpoiler: true` hides both the name and role. Red and green move between
subpages. Yellow switches between cast and trivia. Cyan returns to page 230.

## Enable the producer

Install Node.js 22.18 or newer on the server and make `node` available to the
ErsatzRS service. Install and enable this package, then select it as a
`teletext.pages.v3` producer for the output channel. Reserve pages 230 and
231 for this producer. It can run alone or alongside a guide producer.
Capture the channel's own guide. If the request contains several channels,
set the add-on's `CHANNEL_ID` in the applicable profile to the exact numeric
database ID of the intended guide channel. A single-channel request selects
that channel automatically. Dutch and English page text are included.

## Restore local media through the admin UI

Use an ErsatzRS build that supports `media.sidecars.v1`. Restore and scan the
local libraries in **Media Sources → Local** and **Media → Libraries**. Keep
each sidecar next to its video. Install and enable this package in **Settings →
Add-ons** and run **Check**. Leave **Sidecar source** at **host**. In the
channel's **Teletext → Sources**, enable this producer and select that channel
for its guide. Recreate any channel-ID override using the new channel's admin
URL. Save and publish the edition and check pages 230 and 231 against the film
currently airing. For a time-shifted channel, check its own guide.

The host locates the declared sidecars for the current segment of that channel
on each capture. Missing or conflicting files leave the relevant pages empty.
Restoring a fresh database requires no index rebuild or file-path settings.

## Add information next to a media file

For `Feature.mkv`, put the sidecar in `Feature.xray.json` in the same
directory. For `Show.S01E02.mp4`, use `Show.S01E02.xray.json`. A music
video named `Live Session.webm` uses `Live Session.xray.json`.
Use UTF-8. The following example uses synthetic content.

```json
{
  "schema_version": 1,
  "castSource": "Media library",
  "cast": [{"name": "Example performer", "role": "Pilot"}],
  "imdbId": "tt0000001",
  "trivia": [
    {"text": "Example production fact.", "source": "https://www.imdb.com/title/tt0000001/trivia/", "isSpoiler": false},
    {"text": "Example plot detail.", "source": "https://www.imdb.com/title/tt0000001/trivia/", "isSpoiler": true}
  ]
}
```

Each IMDb fact requires a source URL under the matching IMDb title. Keep the source's spoiler flags
when importing verified IMDb facts. Cast and trivia can be supplied
independently. The producer accepts up to 60 cast members, 10 trivia facts
and 128 KiB per sidecar. Cast names can contain up to 120 characters,
roles up to 160, and each trivia fact up to 1,600. Store sidecars on media
paths visible to the server's operating-system account.

## Existing operator-maintained indexes

Select **legacy-index** in **Sidecar source** only if you maintain an existing index, for example for provider libraries. Use the included operator tool to index media IDs and sidecar locations.
Pass the existing SQLite database path and this add-on's data-directory path.
The indexer opens SQLite read-only.

```sh
python tools/index_sidecars.py --database <database-path> --data-dir <add-on-data-directory>
```

The worker looks up only the current media ID in
`ERSATZRS_ADDON_DATA_DIR/sidecar-index/<media-id>.json` and reads its
indexed sidecar files on each guide capture. A pointer has
`schema_version: 1` and a `paths` array containing absolute server-side
sidecar paths. Editing or adding a sidecar at an indexed path takes effect
on the next capture. Rebuild the index when the library adds new media
files, remaps their paths or changes versions. For a delayed channel, the
worker uses its selected guide's actual segment at capture time. Gaps,
ambiguous segments, missing data and conflicting version sidecars produce
an empty-state page for the current item.

## Import credits from other sources

The renderer reads the sidecar on each guide capture. Source imports run
separately and retain their attribution. The [Kodi NFO importer](tools/kodi-nfo.md)
can fill missing credits from movie, episode and music-video records. An IMDb
identifier in an NFO identifies the item. Only documented IMDb facts feed page 231.

To import a saved TMDB movie credits response, pass the matching movie ID.
The importer keeps the first 20 distinct billed roles and existing IMDb trivia.

```sh
python tools/import_tmdb_credits.py Feature.xray.json credits.json --tmdb-id 10
```

This product uses the TMDB API but is not endorsed or certified by TMDB.
Provider schemas are documented in the [TMDB credits reference](https://developer.themoviedb.org/reference/movie-credits)
and the [IMDb title data dictionary](https://data.imdb.com/documentation/bulk-data-documentation/data-dictionary/titles/#trivia).

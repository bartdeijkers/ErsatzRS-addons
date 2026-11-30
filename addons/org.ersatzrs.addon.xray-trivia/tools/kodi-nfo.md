# Import Kodi credits

Select the local media file on the operator's machine. The importer reads
its neighbouring metadata NFO. For example, `Feature.mkv` uses `Feature.nfo`
and writes missing fields to `Feature.xray.json`. Preview the change first.

```sh
python tools/import_kodi_nfo.py "Feature.mkv"
python tools/import_kodi_nfo.py "Feature.mkv" --apply
```

The same command works for one episode or music video.

```sh
python tools/import_kodi_nfo.py "Show.S01E04.mkv" --apply
python tools/import_kodi_nfo.py "Artist - Song.mp4" --apply
```

Movie and episode credits come from direct `actor/name` and `actor/role`
tags. A numeric `actor/order` controls billing. Credits without an order
follow in document order. A missing role produces a name-only credit. The
producer can display up to 60 credits. A direct `uniqueid type="imdb"` adds
the item's IMDb identifier. Existing and supplied movie or episode IDs must
agree. [Kodi movie NFOs](https://kodi.wiki/view/NFO_files/Movies)

One sidecar represents one media item. The importer rejects stacked episode
documents and multi-episode filenames. When a single episode filename has
season and episode numbers, the corresponding NFO fields must agree. The
document's parent series metadata stays outside the episode's credits.
[Kodi episode NFOs](https://kodi.wiki/view/NFO_files/Episodes)

For a music video, repeated `artist` elements add performers. An artist
already present in the structured actor credits appears once. Music-video
NFOs use the same basename as their media file. [Kodi music-video NFOs](https://kodi.wiki/view/NFO_files/Music_videos)

Applying the import fills an empty cast and attributes it to Kodi NFO,
or adds a missing IMDb identifier. Existing cast, editorial sources,
spoiler flags and trivia stay authoritative. Plot, outline, tagline and
review text do not supply IMDb trivia. Files with conflicting identifiers,
malformed sidecars, document types or multiple item records require
operator review. The tool runs offline and changes each sidecar atomically.

# Official ErsatzRS add-ons

This repository contains the add-ons maintained for ErsatzRS. Operators
acquire it themselves as a Git checkout or a complete offline ZIP.

Installing the repository discovers add-on offers. Each add-on is installed
and updated separately in **Settings > Add-ons**, and the running installation
remains an immutable host-managed copy until an operator confirms an update.

## Add-ons

- [Jukebox teletext](addons/org.ersatzrs.addon.jukebox-teletext/README.md) shows the current collection and its request codes on Level 1 teletext, starting at page 300.
- [Video jukebox](addons/org.ersatzrs.addon.video-jukebox/README.md) gives music videos stable three-digit request codes shared by every channel using the same jukebox collection.
- [X-Ray and IMDb trivia](addons/org.ersatzrs.addon.xray-trivia/README.md) displays cast, roles and spoiler-controlled trivia for the item currently on air. It reads editable sidecars for films, episodes and music videos.
- [TV-guide teletext](addons/org.ersatzrs.addon.tvguide-teletext/README.md) (0.1.8) creates
  profile-scoped teletext guides with page-range/index selection, themes and
  custom zones from the host's read-only programme context.
- [Internet Archive](addons/org.ersatzrs.addon.internet-archive/README.md) (0.3.1)
  imports public archive.org items, collections and searches as add-on lists
  and streams them through the managed FFmpeg runtime.
- [yt-dlp](addons/org.ersatzrs.addon.yt-dlp/README.md) streams supported remote
  media through an operator-installed yt-dlp and imports public playlists or
  individual videos as add-on lists.

## Host compatibility

ErsatzRS keeps add-ons backward compatible within major version 1: a newer
1.x host runs every add-on that an older 1.x host runs, and breaking changes
to the add-on contract wait for ErsatzRS 2.0. Every add-on therefore declares
an upper bound of `<2.0.0` in `host_version` and keeps its own lower bound.
New 1.x host releases need no add-on update.

## Documentation

- [Install or update the repository](docs/how-to/install-repository.md)
- [Build and test the repository](docs/how-to/build-and-test.md)
- [Publish an offline-bundle release](docs/how-to/publish-release.md)
- [Repository layout and bundle format](docs/reference/repository-layout.md)

## License

[Zlib](LICENSE). Provider names and services remain the property of their
respective owners. Users are responsible for authorization, provider terms,
and applicable law.

# Changelog

All notable changes are recorded here using Keep a Changelog.

## [Unreleased]

## [0.15.3] - 2026-12-27

### Fixed

- Incremental yt-dlp 0.11.19 imports verify the complete page when a provider omits
  its total. Already archived videos no longer cause an empty page to fail
  or a single new video to hide later additions.

## [0.15.2] - 2026-12-24

### Fixed

- On Windows, yt-dlp 0.11.18 keeps a single video in a Remote Stream playlist when
  the library refreshes. An empty playlist still returns no entries. Listings
  now use UTF-8 so Unicode titles and descriptions cannot break the JSON output.

## [0.15.1] - 2026-12-16

### Fixed

- TV-guide teletext 0.1.9 keeps ordinary and Atlas listings encodable when a
  channel name, programme title or subtitle contains Chinese, Japanese or
  Korean characters. The guide applies its existing display fallback before
  wrapping and leaves library metadata intact.

## [0.15.0] - 2026-12-11

### Added

- X-Ray and IMDb trivia 0.2.0 can use the sidecars found by the host for the film on air. Scanning the local library and enabling the add-on restores cast and trivia after a clean install.

## [0.14.4] - 2026-12-08

### Changed

- Every official add-on accepts all ErsatzRS 1.x hosts from its previous
  minimum version: Internet Archive 0.3.1, Jukebox teletext 0.1.1, TV-guide
  teletext 0.1.8, X-Ray and IMDb trivia 0.1.1 and yt-dlp 0.11.17 now end their
  host range at `<2.0.0`, as Video jukebox already did. ErsatzRS keeps add-ons
  backward compatible within major version 1; only a 2.0 host may break them.
  Update the installed add-ons once; later 1.x host upgrades then need no
  add-on update first.

## [0.14.3] - 2026-12-07

### Changed

- Video jukebox 0.3.4 adopts The Box request alert as the default: after the
  requested code it says “Thanks!” instead of “bedankt!”. The default ticker
  already matches The Box design. ErsatzRS hosts that refresh unedited package
  graphics apply both on upgrade; edited graphics keep their changes.

## [0.14.2] - 2026-12-06

### Changed

- Video jukebox 0.3.3 supplies the permanent and alternating request QR as
  image presets with editable size, placement and visibility. Their image
  source resolves the current channel's request URL.

## [0.14.1] - 2026-12-06

### Changed

- Video jukebox 0.3.2 raises the ticker and request alert, and places a smaller
  scannable QR at the top right. It includes a top-left song title preset that
  cleans video-label suffixes, and paired 15-second station-logo and request-QR
  presets for hosts supporting subtitle graphic opacity.

## [0.14.0] - 2026-12-05

### Added

- Video jukebox 0.3.1 supplies editable catalogue, request alert and QR graphics.
  Set the public request site's base URL once and reuse the artwork on each channel.
  The default request alert hides the crawl, shows the requested code for five seconds,
  thanks the viewer, then brings the crawl back. Requires a host supporting manifest version 7.

## [0.13.4] - 2026-12-03

### Added

- TV-guide teletext 0.1.7 adds optional cast and spoiler-aware IMDb trivia
  pages to channel editions. Each channel profile supplies its own metadata
  and chooses the page numbers.

## [0.13.3] - 2026-12-03

### Added

- Jukebox teletext 0.1.0 displays the current collection’s three-digit clip codes
  on numbered teletext pages alongside the programme guide.
- Video jukebox 0.2.0 assigns stable three-digit request codes per collection and
  supplies configurable viewer instructions for channels using that edition.
  New videos skip reserved code ranges. Operators can set default repeat intervals
  for the same video and the same artist on hosts supporting jukebox cooldowns.

## [0.13.2] - 2026-12-02

### Fixed

- yt-dlp 0.11.16 accepts the byte order mark that Windows PowerShell can add
  to item metadata. This release delivers the YouTube thumbnail fallback in
  the offline bundle after Windows validation blocked the v0.13.1 attachment.

## [0.13.1] - 2026-12-02

### Fixed

- yt-dlp 0.11.15 uses a smaller YouTube thumbnail when the highest-resolution
  image is missing, so imported videos can still display artwork.

## [0.13.0] - 2026-12-01

### Added

- Internet Archive 0.3.0 delivers the subtitle files uploaded with an item in
  the subtitle languages configured in ErsatzRS. WebVTT is converted to
  SubRip; the Archive's speech recognition tracks and other automatic
  captions are skipped.
- Internet Archive 0.2.0 imports lists resumably: discovery is saved page by
  page and continues after an interruption, and each item's full description,
  run time and availability arrive through paced per-item detail fetching,
  retrying after the Archive's `Retry-After` delay when it asks to slow down.

### Fixed

- Internet Archive searches and collections above one result page no longer
  repeat their first page and stop at 5,000 items; paging now uses stable,
  identifier-sorted Advanced Search pages.

## [0.12.1] - 2026-11-30

### Changed

- Internet Archive 0.1.1 can be installed and enabled on ErsatzRS 1.4.x and retains support for 1.2.x and 1.3.x.

## [0.12.0] - 2026-11-30

### Added

- Internet Archive 0.1.0: import public archive.org items, collections and
  searches as add-on lists, with one entry per uploaded video, mapped
  metadata, automatic `archive.org` source selection, and unavailable markers
  for withdrawn or lending-restricted items. Programmes stream from archive.org
  through the managed FFmpeg runtime without re-encoding and support seeking.
  Lists import resumably page by page with paced per-item details, and search
  and collection paging uses stable identifier-sorted Advanced Search pages.
  Supports ErsatzRS 1.2 and 1.3. Requires Deno, or Node.js 22.18+ on
  Linux ARMv7.
- A separately installable X-Ray and IMDb trivia producer reads per-item sidecars to create teletext pages 230 and 231. The Reveal key exposes spoilers for the current programme.

### Fixed

- Offline bundles exclude Python bytecode generated while testing the sidecar tools.

## [0.11.15] - 2026-11-27

### Added

- TV-guide teletext 0.1.6 includes profile-defined episode listing cards,
  synopsis pages and optional season/episode labels for single-channel guides.

### Fixed

- Atlas on ErsatzRS 1.4 can open an episode edition alongside its assigned
  channel listings. The designed index opens first.

## [0.11.14] - 2026-11-26

### Added

- TV-guide teletext 0.1.4 accepts channel page assignments from the Atlas
  editor, including source overrides, subpages, colour keys and a shared banner.
  Its broadcast index includes assigned library pages in page-number order.

### Changed

- TV-guide teletext 0.1.4 and yt-dlp 0.11.14 support ErsatzRS 1.4 while
  retaining their previous lower bounds. Update installed add-ons before
  upgrading the host; refreshing the repository alone does not update them.


## [0.11.13] - 2026-11-24

### Changed

- TV-guide teletext 0.1.3 and yt-dlp 0.11.13 support ErsatzRS 1.3 while
  retaining their previous host ranges. Update installed add-ons before
  upgrading the host; refreshing the repository alone does not update them.
  Producer, provider and template behavior remain unchanged.

## [0.11.12] - 2026-11-03

### Added

- TV-guide teletext 0.1.2: generate complete host-supplied programme listings,
  Now/Next/Continuing/Later Today and index/subpage/colour-key navigation through
  the existing v3 contract. Named per-channel profiles choose output ranges,
  index pages, colour/layout themes and custom header/footer zones. Keep native
  template/theme/edit-boundary metadata, complete long Unicode titles and
  timezone/DST distinctions; reject invalid or oversized contributions without
  partial output. Installation and publication remain explicit host actions.

### Changed

- TV-guide teletext 0.1.2 and yt-dlp 0.11.12 support ErsatzRS 1.2 while
  retaining their previous host ranges. Update installed add-ons before
  upgrading the host; refreshing the repository alone does not update them.
  Producer, provider and template behavior remain unchanged.
- Use the published FFmpeg 2.0.9 archives for Windows/Linux test fixtures,
  retaining their exact qualified bytes and historical embedded version labels.

### Fixed

- TV-guide teletext runs the same producer on Linux ARMv7 through Node.js
  22.18+, retaining Deno on Linux x64/ARM64 and Windows. Declare the required
  ARMv7 `libatomic1` dependency, preserve exact pages/metadata and template
  revision, and keep package installation/permission review explicit.

## [0.11.11] - 2026-10-28

### Fixed

- yt-dlp 0.11.11 removes empty manual SRT cues before artifact verification,
  preserving every visible cue and timestamp so subtitle preparation no longer
  loops and blocks automatic list publication. Malformed cues remain rejected.

- yt-dlp 0.11.11 publishes authenticated videos when full metadata extraction
  succeeds with usable media formats despite a retained `needs_auth` label.
  Failed extraction, missing formats and other restricted-source labels remain
  unavailable; browser settings and source restrictions are preserved.

- yt-dlp 0.11.8 omits the legacy `is_live` hint for unknown Windows Remote
  Stream playlist liveness. Unknown entries no longer contradict a false live
  hint and abort an entire synchronization; finite and live hints are preserved.

- yt-dlp 0.11.7 preserves addressable Windows Remote Stream playlist entries
  with missing or blank titles using the same identity-based fallback as
  media-list import.
  Keep provider availability and entry order, so one untitled item cannot abort
  synchronization of the entire playlist.

- Attach release bundles with an explicit repository when the publishing job
  has no Git checkout. Allow manual validation and attachment of an existing
  release tag without moving the tag or changing its package source.

## [0.11.6] - 2026-10-01

### Changed

- yt-dlp 0.11.6 supports the stable ErsatzRS 1.1 host version while retaining
  compatibility with the 0.1 development host used by earlier beta releases.
  Update the add-on before upgrading ErsatzRS; capabilities and entrypoints
  are unchanged.

### Removed

- Retire official Beeld & Geluid support and its active usage documentation.
  The current package tree already contains only yt-dlp; no runtime package,
  operator installation or saved media is deleted by this documentation change.

### Fixed

- yt-dlp 0.11.5 marks YouTube playlist slots with no title, channel or duration
  as unavailable during discovery, while retaining unknown status for generic
  untitled entries.

- yt-dlp 0.11.4 preserves structured Windows import errors by packaging batch
  entrypoints with CRLF line endings on every build platform. The bundle test
  checks the ZIP bytes and exercises its extracted error path on Windows.

- yt-dlp 0.11.3 retains playlist genres and languages, maps channel/uploader to
  studios, and preserves explicit source age limits as `age:<number>` across
  list and detail metadata. These are source age limits, not national ratings.

- yt-dlp 0.11.2 omits unknown durations when discovery returns missing, null,
  empty or whitespace values, while preserving genuine numeric zero. The
  media-list protocol is unchanged.

- yt-dlp 0.11.1 keeps addressable playlist entries with missing titles using a fallback
  display title, preserving their order and unknown availability instead of
  aborting the entire import. Import failures no longer falsely report that the
  provider is unreachable when mapping fails.
- Report Firefox cookie-database permission denials as a locked browser profile
  during yt-dlp access checks, while keeping unrelated permission failures generic.
- Supply checksum-pinned yt-dlp and FFmpeg fixtures for clean Windows/Linux CI
  runners, and keep the large source-check request test within Windows batch
  command-line limits while retaining its greater-than-16-KiB stdin assertion.
- Refresh the pinned host validator for manifest v6 so CI validates the current
  package's permission-reviewed tool-update contract.

### Added

- Warn when a failed native yt-dlp update confirms that the installed release
  is behind the latest release on its channel. Readiness uses bounded local
  evidence and clears the warning after a successful update or manual repair;
  unknown latest versions do not warn.
- yt-dlp package 0.11.0 declares a permission-scoped native tool update operation.
  The configured executable owns its update through `-U`; bounded results
  distinguish updated, already current, manual update required, and failed
  outcomes without exposing native diagnostic text.

[Unreleased]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.15.3...HEAD
[0.15.3]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.15.2...v0.15.3
[0.15.2]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.15.1...v0.15.2
[0.15.1]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.15.0...v0.15.1
[0.15.0]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.14.4...v0.15.0
[0.14.4]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.14.3...v0.14.4
[0.14.3]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.14.2...v0.14.3
[0.14.2]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.14.1...v0.14.2
[0.14.1]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.14.0...v0.14.1
[0.13.2]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.12.1...v0.13.0
[0.12.1]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.11.15...v0.12.0
[0.11.15]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.11.13...v0.11.15
[0.11.14]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.11.13...v0.11.14
[0.11.13]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.11.12...v0.11.13
[0.11.12]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.11.11...v0.11.12
[0.11.11]: https://github.com/bartdeijkers/ErsatzRS-addons/compare/v0.11.6...v0.11.11
[0.11.6]: https://github.com/bartdeijkers/ErsatzRS-addons/releases/tag/v0.11.6

# TV-guide teletext

A local, network-free `teletext.pages.v3` producer for every ErsatzRS 1.x release from 1.1.0 with the
accepted Phase 9A v3 host contract. Explicit installation/enabling is required.
Linux x64, Linux ARM64 and Windows use Deno 2. Linux ARMv7 uses Node.js 22.18 or
newer because Deno has no official ARMv7 binary. Debian-family ARMv7 systems
also need the standard `libatomic1` system library for the official Node binary.
No runtime is installed automatically. No NOS data is fetched.
Only the numbered TV-guide index, compact listings, subpages and colour-key
navigation of [NOS pages 200–299](https://nos.nl/teletekst/200) inform this
independent layout; names, branding, news and other NOS sections are excluded.

Create named teletext profiles in ErsatzRS and select them per channel. Defaults
publish an index at 200 and channel guides at 201 onwards. `PAGE_START`,
`PAGE_END` and `INDEX_PAGE` choose an inclusive 100–899 output range and an index
inside it. For example, a second profile can use 400–499 with index 400. The
same installed package serves both profiles without changing global settings.
All guide channels need a page in the selected range, in host-supplied order.
Index and channel pages paginate into valid subcodes, including the S2/S4 masks;
no guide rows or titles are silently dropped to fit. The complete supplied
window and Now/Next/Continuing/Later Today roles are preserved. Programme times
use the supplied IANA timezone and include the UTC offset to distinguish DST
folds. Filler gaps are not invented as named programmes; a missing context is
shown as no listed programme.

In ordinary and Atlas listings, the guide converts Chinese, Japanese and
Korean characters outside the teletext alphabets to display text such as
`(U+30D0)` before wrapping. Original metadata and programme identities stay
unchanged.

On an Atlas-capable host, enable the TV guide in the channel's Sources tab.
Choose Guide index or Programme guide and assign any free page from 100 through 899. Each programme guide
can select its own channel and time range. The evening ranges start at 18:00
and 21:00 in the supplied guide timezone. A subpage can inherit or override
its source and range. Assign a colour key to any active channel page, or turn
the key off. A page with multiple subpages accepts an interval of 1–600 seconds.

Teletext elements contains the shared guide banner and colour settings.
Saving a channel captures its layout and current theme for subsequent guide
refreshes. Hosts that omit the optional page layout use the profile defaults.

`THEME` selects `classic` (yellow, standard layout), `night` (cyan, compact) or
`contrast` (white, standard). `ACCENT` and `LAYOUT` permit explicit overrides;
`theme` retains the theme default. Colour uses the base palette. These are
Level 1/1.5 pages; no optional Level 2.5 banks, objects or client is needed.
Unicode is preserved for the host's repertoire/encoding validation.

`HEADER` and `FOOTER` fill named 36-character single-line zones. Unsupported
control characters and overlong values reject the complete result. The native
TTI/sidecar workflow additionally exposes a blank 36-cell `custom` free region
at row 21. Generated title, guide body and navigation regions remain protected.
V3 metadata records template `tvguide` revision `1`, theme/overrides, exact page
identities and dynamic bindings. Import remains a draft; explicit host publication
is separate. Template changes require an explicit package version update.

Red navigates to the previous page/subpage, green to the next, yellow to the
current channel's first subpage and cyan to the index. Every automatic target belongs to
the generated map. Invalid settings, missing context references, insufficient
range/subpage/record/metadata capacity or oversized input/output fail before any
response is emitted. The host independently validates complete output and owns
collision rejection, preview, atomic publication, stale/last-good policy, actual
streaming and playback safety. A successful producer call is not publication.

Manual invocation accepts a host request on stdin and writes one complete JSON
response on stdout: `./addon.sh pages` (Windows: `addon.bat pages`; ARMv7:
`./addon-node.sh pages`). Both runtimes execute the same `libexec/pages.mts`
producer; there is no separate page generator. Settings
enter only through the existing `ERSATZRS_ADDON_SETTING_<KEY>` environment.
`check` reports runtime readiness. The producer accesses only stdin/stdout and
the declared settings; it performs no network, media, filesystem or subprocess
operation. Deno additionally receives its existing restricted environment grant.
Node is an explicitly declared external command within the host's existing
permission-reviewed addon boundary; it is not represented as a Deno sandbox.

The manifest chooses the appropriate entrypoint per RID. The same source was
qualified with Deno 2.9.5/2.9.8 and Node 22.21.1/22.23.4. ARM software checks use
emulation; native ARM remains deferred, not verified. Version 0.1.1 changes the
runtime boundary, not template revision 1 or the page/metadata contract.

Version 0.1.2 extends host compatibility to ErsatzRS 1.2 without changing the
producer or template revision. Update the installed add-on before upgrading
the host; a repository refresh alone does not replace the installed package.

Version 0.1.3 extends host compatibility to ErsatzRS 1.3 in the same way;
producer and template revision are unchanged.

### Single-series guides

Version 0.1.5 adds two optional profile settings. The legacy projection and
Atlas keep their existing layout when these settings are absent. Select either
an explicit profile `PAGE_MAP` or an episode design. In 0.1.6 Atlas can
supply channel assignments alongside that design. The designed index opens
first, followed by the Atlas directory on subsequent index subpages. The
assigned channel pages keep their listings. Reserve the full synopsis range
when adding Atlas or library pages. A design takes one guide channel and uses its live
start, stop, episode title and description. Its rolling window starts with the
first programme whose stop is after the guide capture time.

`EDITION_LAYOUT` is a JSON object with `version: 1`, `count` (listings
per index subpage), `limit` (programmes in the edition), `detail` (first
synopsis page) and two cards named `index` and `synopsis`. All pages must
fit the selected profile range. A card contains `art` and `fields` arrays.
Each art entry is `[row, column, colour, textOrMosaicCells]`, where mosaic
cells are six-bit block masks. A field is
`[row, column, width, height, colour, format]`. Rows start at 1 and columns
at 0. Leave a blank cell before colour or graphics changes. Text wraps to
the slot width and overflows onto additional subpages.

Synopsis fields accept `{title}`, `{code}`, `{label}` (code and title),
`{synopsis}`, `{date}`, `{time}`, `{stop}`, `{minutes}`, `{page}` and
`{index}`. Index entries prefix programme fields with `item0.`, `item1.`
and so forth. `EPISODE_DATA` can supply numbers when the host guide omits
them: `{"series":"Example","seasons":{"1":["Pilot",null,"Home"]}}`.
The series title and episode title must match. Missing and ambiguous
matches show the title alone. All artwork, editorial text and the episode
directory belong to the channel profile.

### Cast and trivia pages

Add `"companion":{"xray":230,"trivia":231}` to `EDITION_LAYOUT` to
include two pages for the programme on air. Choose free page numbers inside
the profile’s range. The red and green keys step through subpages, yellow
switches between the companion pages, and cyan returns to the guide. Index
and synopsis fields can show the page numbers with `{xray}` and `{trivia}`.

The optional `items` field in `EPISODE_DATA` maps ErsatzRS media item IDs
to credits and trivia. For example:

```json
{
  "series": "",
  "seasons": {},
  "items": {
    "5": {
      "imdbId": "tt0000001",
      "castSource": "Media library",
      "cast": [{"name": "Example actor", "role": "Example role"}],
      "trivia": [{"text": "Example hidden fact.", "isSpoiler": true}]
    }
  }
}
```

The producer uses the media item in the active segment at capture time,
including for delayed channels. A valid IMDb title ID is required for trivia.
Trivia stays concealed until the viewer presses Reveal. Set
`"isSpoiler": false` for trivia that can be shown immediately. Credits can
also be marked as spoilers.
An empty catalogue or a missing item yields explanatory pages. Enter only
metadata you are permitted to use in your installation.

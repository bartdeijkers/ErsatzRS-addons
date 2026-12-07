# Video jukebox

Viewers choose a music video by entering the three-digit code shown in the
catalogue or ticker. The collection keeps each eligible video's code across
catalogue refreshes. Channels using the same collection share the same codes.
When a video leaves, its code becomes available for another video. Up to 999 videos have codes at once.

You can reserve named ranges of codes for a section of the collection and
place videos in them in the admin screen. Refresh keeps existing assignments,
including videos already in a reserved range. New videos take the lowest free
unreserved codes. When these run out, publication fails and the current
edition stays available.

## Set up a channel

1. Install Node.js 22.18 or newer on the ErsatzRS host. Make `node` available
   to the server process (`node.exe` on Windows).
2. In **Settings > Add-ons**, install and enable **Video jukebox**. The host
   must support the `jukebox.viewer.v1` capability.
3. Open **Collections > Jukebox collections**. Choose the music-video collection
   and installed add-on, then publish the edition. You can publish before
   selecting a channel.
4. Set the default collection in the Block channel’s jukebox settings and share
   its viewer link, `/jukebox/watch/{channel_id}`.
5. To offer different choices throughout the day, edit each scheduled block.
   Select its published collection under **Jukebox collections** in the block
   item's collection picker. The same channel's viewer link follows the active
   block. Refresh the collection's edition after changing its videos.

The optional **Viewer title** and **Request instructions** settings change the
plain text on the viewer page. Both support one line, up to 80 and 160 characters
respectively. Request moderation and playback status follow the channel's host
settings.

## Set repeat intervals

In the add-on settings, **Same video (minutes)** defaults to 60 and **Same
artist (minutes)** defaults to 15. ErsatzRS applies these intervals between
starts on the same channel when scheduling a request. In **Jukebox
collections**, override either default for a collection or set a different
video interval for one clip. Leave a collection or item override empty to
inherit. Set it to zero to disable that interval. Both applicable intervals
must elapse before a request can take a slot.

## Package contract

The host invokes `viewer` with a collection ID, eligible catalogue, previous
code assignments and optional named code ranges (`islands`) as JSON on standard input. The add-on preserves the codes of
retained videos first, then assigns the lowest available unreserved codes to new videos
in catalogue order. The JSON result lists entries in code order and includes
the viewer title and prompt. The host stores it and uses it for the viewer and
ticker. The add-on needs Node.js and uses no network, media files or database.

## On-air graphics

Installation adds the ticker, rotating cards, catalogue pages, request alert and
standalone request QR to **Graphics elements**. Choose a catalogue and alert
on the channel's Jukebox page. The ticker and alert leave space at the bottom.
On approval, the ticker disappears for one second, the code appears for five,
“Thanks!” appears for one, and the ticker returns after one more second.

The QR uses **Public request site (base URL)** and the current channel's viewer
path. Leave the base at its host default or enter the public reverse-proxy URL.
Each image includes its white scanning border. Increase its width for longer URLs.

### Song title and alternating corner graphics

The package's `graphics/` directory includes editable native graphics presets.
In **Graphics elements**, choose the matching kind, paste the YAML into the
import field and select **Import**. Use a channel decoration to attach the elements.

- **Song title** (`song-title.yml`, Text) shows the artist, title and available
  album at the top left from seconds 9 to 16. It removes trailing “Official
  Video” and “Official Music Video” labels, including HD and 4K forms, while
  preserving qualifiers such as “(Live)”. Disable generated music-video
  credits on the channel to display the title once.
- **Station logo** (`station-logo.yml`, Image) uses 7% of the frame width.
  Replace `{{ JukeboxLogoPath }}` with the path to your transparent station
  artwork before import, or supply that variable in preview and on the attachment.
- **Alternating request QR** (`alternating-qr.yml`, Image) displays the channel's
  request URL as a QR image. Its editable visibility expression shares the
  30-second broadcast clock with the station logo. Attach both to the same
  decoration. Remove any permanent logo or QR attachment on that channel (and,
  on older hosts, turn off the separate **Show request QR code** switch).
- **Request QR** (`request-qr.yml`, Image) stays on screen. Both QR images
  use the normal image size and margin controls. Hosts supporting generated
  `qr:` image sources resolve `JukeboxRequestUrl` for the current channel.
  Stock v1.5.0-beta.4 supports a local QR image file in the same Image element.

Existing installations retain edited elements on upgrade. Hosts that refresh
unedited package graphics (ErsatzRS after migration 202612072000) apply a new
ticker or alert design automatically. On older hosts, copy its `template` from
`addon.toml` into the corresponding element. Channel-specific artwork stays with the channel.

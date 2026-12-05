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

Installation adds a ticker, rotating cards, paginated catalogue, approved-request
alert and QR element to the host's Graphics elements library. The default alert
shows the approved code for eight seconds. Edit the element to change its
duration, text, position or appearance. Select the catalogue and alert on the
channel's Jukebox page.

Enable **Show request QR code** on each desired channel. The host fills in
**Public request site (base URL)** with its public listener address and adds the
current channel's viewer path. Override the base URL for a public domain or
reverse proxy. Clear the override to restore the host address.

The request alert leaves the picture clear for one second, displays the code for five seconds, shows “bedankt!” for one second, then waits one second before the catalogue returns. Edit the text and durations in the request graphic.

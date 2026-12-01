# Jukebox teletext

Show the request codes for the channel’s current jukebox collection on Level 1
teletext. The channel supplies the collection in effect when ErsatzRS captures
the pages, including a collection selected by the current scheduled block.
Viewers can enter any displayed three-digit code in the channel’s viewer jukebox.

Install and enable the add-on in **Settings → Add-ons**. Open the channel’s
**Teletext → Sources** tab and enable **Jukebox teletext**. Choose or create a
channel profile there. On **Pages**, select the jukebox entry to preview it,
then save the channel edition to publish it. The jukebox works on its own. To
offer the programme guide too, enable its source on the same channel.

The default first page is 300. Each page carries up to 20 clips, with red and
green links to adjacent pages. The full 999-clip collection occupies pages 300
through 349. When the channel has no current collection, the first page shows
an empty catalogue message in its language.

Set **First output page** to a number from 100 through 850 to relocate the
catalogue. Leave 50 consecutive pages free so the collection can grow without
overlapping the TV guide or custom pages. Long titles and performers are
shortened to the available teletext line and accents use base-letter equivalents.

The producer requires Node.js and uses the host’s optional
`jukebox.teletext-catalog.v1` input with `teletext.pages.v3`. It reads its
request on standard input and requires no network, media files or credentials.

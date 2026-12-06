# Unraid

Downtify runs on Unraid as a Docker container. A ready-made template ships in the
repository at [`unraid/downtify.xml`](https://github.com/thebeatmv1998/downtify_usenet_and_Tagmanagement/blob/main/unraid/downtify.xml).

> **This fork:** the Usenet source, Soulseek support, library tools and the
> theme engine are in the published fork image
> **`thebeat1998/downtify-usenet`**, not in the official
> `downtify/downtify` image. The template already points at it:
>
> ```sh
> docker pull thebeat1998/downtify-usenet:latest
> ```
>
> To build from source instead:
>
> ```sh
> git clone https://github.com/thebeatmv1998/downtify_usenet_and_Tagmanagement /mnt/user/appdata/downtify-src
> cd /mnt/user/appdata/downtify-src
> docker build -t thebeat1998/downtify-usenet:local .
> ```
>
> Then set **Repository** to `thebeat1998/downtify-usenet:local` in
> **Docker → Add Container** (see below).

## Installation

1. In the Unraid web UI, open **Docker → Add Container**.
2. Fill in the fields from the template, or copy `unraid/downtify.xml` into
   `/boot/config/plugins/dockerMan/templates-user/` on your flash drive — it then
   shows up as a template preset.
3. Map at least:
   - **WebUI Port** — any free host port → container `8000`
   - **Downloads** — e.g. `/mnt/user/downloads/music/downtify` → `/downloads`
   - **App Data** — e.g. `/mnt/user/appdata/downtify` → `/data` (settings, databases,
     an uploaded `cookies.txt`; survives image updates)
4. `UID=99` / `GID=100` / `UMASK=022` are the Unraid defaults and work out of the box.

## Soulseek (slskd)

Mount your slskd download folder at `/slskd`, then enable and point the slskd
integration at it in **Settings → slskd**.

## Usenet (Newznab indexer + SABnzbd)

Downtify can search one or more Newznab indexers (Prowlarr, NZBHydra2, NZBGeek,
DrunkenSlug, …) and hand the resulting NZB to SABnzbd:

1. Mount SABnzbd's **Completed Downloads** folder into the Downtify container,
   e.g. `/mnt/user/downloads/complete` → `/usenet`. Use the same path SABnzbd
   itself reports, or set `complete_dir` in Downtify's settings to the mount path.
2. In **Settings → Usenet**, add your indexer(s) (name, base URL, API key) and the
   SABnzbd connection (URL, API key, category `music`). Prowlarr works as the
   Newznab source too: base URL `http://<host>:9696` (its Newznab endpoint
   `/api/v1/search` is used automatically) plus the Prowlarr API key.
3. Use the built-in connection test to verify SABnzbd and every indexer.
4. Put `usenet` at the top of the source order if you want Usenet tried first.

After a successful download, Downtify copies the file into your library, tags it,
and — unless disabled — removes the job and its files from SABnzbd's history.

An album batch first looks for an album release. If one exists it is fetched
**once**, outside the per-track parallel limit, and every song is matched from
its folder; if no album release exists, the songs fall back to their normal
per-track search. This is forced for album, artist-discography and repeated
album tracks in a playlist, and can be enabled for everything else with
**Prefer album releases**. The cache uses the album artist, so a featured track
does not trigger a second copy, and a URL-level claim prevents the same NZB
from being handed to SABnzbd twice. Once a batch or artist sweep has copied all
of its tracks, the SABnzbd release folder is deleted automatically.

Album batches are filed under `Artist/Album` when neither the output template
nor the organize-by-artist/album switches already define a folder layout.

Edition variants count as one album for source reuse: `(Deluxe Edition)`,
`(Reissue)`, `(Remastered)`, bonus tracks and `CD1`/`Disc 2` suffixes all map to
the same artist + base album. Once one such release is on disk, the other
variants and their tracks reuse it. A track that is genuinely missing from the
downloaded release is **not** answered by downloading another release of the
same album; the complete download directory is still searched across *all*
already-fetched release folders (standard, deluxe, reissue, CD1/CD2) for that
track, and only when none contains it does the song move on to the next source.
This is also why a discography no longer leaves several `.1`, `.2` copies of
the same album behind. Incomplete batches keep their source folder until the
run ends; only then does the automatic cleanup delete it.

**Queue → skip icon on a song** (next to ↻/✕) abandons that song's current
audio source immediately and continues with the next source in the configured
order, without waiting for the three-attempt limit to run out. It works while
the song is waiting or downloading. The source list, retry behaviour and
automatic failover are unchanged for every other song.

The Queue opens on **All** so the whole pending album/artist batch is visible
at once: the running tracks plus every song still waiting. The *In progress*
tab remains a filter for only the currently downloading rows.

**Settings → Usenet → Clean up SABnzbd now** deletes every finished SABnzbd job
plus any remaining cached release folders immediately, including folders whose
history entry is already gone.

Before submitting an album NZB, Downtify also scans the mounted completed
download directory for an existing artist/album release, even when its cache
was lost. A track that cannot be matched never deletes other songs from the
shared source album or allows that same cached release to be submitted again.
Incomplete album batches retain their source folder for retry; fully copied
batches still clean up automatically. Album downloads skip songs already in
the library, including when the general overwrite setting is enabled.

Automatic cleanup waits until the entire artist/discography run and all active
download workers have released their source folders. Cleanup requests made by
individual album batches are deferred without dropping their cache entries.
Old folder/history cleanup timers also wait while downloads are using releases.

Existing-song detection before both album prefetch and track downloads checks
Spotify IDs, expected paths, whole-library filenames, then normalized artist/title
tags across the download library and configured Soulseek source folder. This
also recognizes renamed imports, older album layouts and different audio formats;
another artist or a distinct live recording is not treated as the same song.

Existing tracks are classified as **Done** before album prefetch starts; missing
tracks stay **Waiting** until their download actually begins. Finished tracks
stay in **Done**, including monitor downloads: delayed progress messages and old
queue snapshots cannot move them back to **In progress**. An explicit retry can
still start a new attempt.

## YouTube bot check ("Sign in to confirm you're not a bot")

YouTube aggressively gates datacenter IPs. If downloads or metadata lookups fail:

- **Best fix — automatic PO Tokens via a sidecar container.** Add
  [bgutil-ytdlp-pot-provider](https://github.com/Brainicism/bgutil-ytdlp-pot-provider)
  from the Community Apps (or
  `brainicism/bgutil-ytdlp-pot-provider` on Docker Hub, port 4416) to your
  Unraid box, then set `DOWNTIFY_YT_POT_PROVIDER=http://<unraid-ip>:4416`
  on the Downtify container. PO Tokens are generated on demand and the bot
  check goes away — no cookies.txt needed. The plugin is already built into
  this fork's image.
- **When YouTube still answers `LOGIN_REQUIRED` on every player client**
  (visible with `DOWNTIFY_YT_VERBOSE=1` in the log), only a signed-in
  session helps. The **cookies-keeper** sidecar automates that: a
  Chromium with a persistent profile whose YouTube session is exported
  as a `cookies.txt` every 10 minutes — no manual re-uploads. Build it
  from the repo (`docker/cookies-keeper/`), log in once, done:

  ```sh
  cd /mnt/user/appdata/downtify-src/docker/cookies-keeper
  docker build -t cookies-keeper:latest .
  # Docker → Add Container:
  #   Repository: cookies-keeper:latest, WebUI port → 3000
  #   Path: /mnt/user/appdata/cookies-keeper/config → /config
  #   Path: /mnt/user/appdata/downtify → /out   (the Downtify /data volume)
  ```

  Open the container's web UI, log into youtube.com once — from then on
  `/out/cookies.txt` refreshes itself. Point Downtify at it:
  `DOWNTIFY_COOKIES_FILE=/data/cookies.txt` (Downtify re-reads the file
  on every download; the keeper only overwrites it with an
  authenticated jar, so a logged-out browser never clobbers it).
- Upload a fresh `cookies.txt` in **Settings → YouTube cookies** (exported while
  logged into YouTube), or mount one and set `DOWNTIFY_COOKIES_FILE=/data/cookies.txt`.
  Downtify re-reads the file on every download, so updating it needs no restart.
- Optionally set `DOWNTIFY_YT_PO_TOKEN` (format `client.context+token`, e.g.
  `web.gvs+ABC123`) — see the yt-dlp wiki on PO Tokens.
- `DOWNTIFY_YT_PLAYER_CLIENTS` overrides the yt-dlp player client order if the
  defaults stop working.

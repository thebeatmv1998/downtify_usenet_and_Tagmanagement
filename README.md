<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/wordmark-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/readme/wordmark-light.png">
    <img src="assets/readme/wordmark-light.png" alt="Downtify" width="320">
  </picture>
</p>

<h3 align="center">Paste a link. Get the music.</h3>

<p align="center">
  A self-hosted music downloader with a player built in. Paste a Spotify, YouTube Music, Deezer or SoundCloud link and get a perfectly tagged library, ready to play in your browser, on your phone or in your media server.
  <br><b>No Spotify account, no API keys, no Premium.</b>
</p>

<p align="center">
  <a href="https://github.com/henriquesebastiao/downtify/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/henriquesebastiao/downtify?color=1AD05C&label=release"></a>
  <a href="https://github.com/henriquesebastiao/downtify/pkgs/container/downtify"><img alt="Docker pulls" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fghcr-badge.elias.eu.org%2Fapi%2Fhenriquesebastiao%2Fdowntify%2Fdowntify&query=downloadCount&label=docker%20pulls&color=1AD05C"></a>
  <a href="https://star-history.com/#henriquesebastiao/downtify&Date"><img alt="GitHub stars" src="https://img.shields.io/github/stars/henriquesebastiao/downtify?style=flat&label=stars&color=1AD05C"></a>
  <a href="https://github.com/henriquesebastiao/downtify/actions/workflows/test.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/henriquesebastiao/downtify/test.yml?branch=main&label=tests&color=1AD05C"></a>
  <a href="https://coverage-badge.samuelcolvin.workers.dev/redirect/henriquesebastiao/downtify"><img alt="Smokeshow" src="https://coverage-badge.samuelcolvin.workers.dev/henriquesebastiao/downtify.svg"></a>
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/github/license/henriquesebastiao/downtify?color=1AD05C"></a>
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#features">Features</a> ·
  <a href="https://downtify.henriquesebastiao.com/">Documentation</a> ·
  <a href="#mobile-apps">Mobile apps</a> ·
  <a href="https://downtify.henriquesebastiao.com/changelog/">Changelog</a> ·
  <a href="#support-downtify">Support</a>
</p>

https://github.com/user-attachments/assets/a70b6a0d-fa22-4aa4-b6ca-2491c864c6af

## Why Downtify

<table>
<tr>
<td width="50%" valign="top">

### <img src="assets/readme/icons/link.svg" width="32" height="32" align="absmiddle" alt=""> One link is all it takes

Paste a song, an album, a whole playlist or an artist from Spotify, YouTube Music, Deezer or SoundCloud, or just type what you want to hear. Downtify finds the audio and brings it home.

|                                  |                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Download**                     | Spotify tracks, albums, playlists and artists (their releases and top songs); YouTube Music songs, albums, playlists and artists; SoundCloud tracks; free-text search; CSV imports from Soundiiz, TuneMyMusic and Exportify. MP3, FLAC, M4A, OGG or OPUS at the bitrate you pick, or keep the best available source audio without re-encoding. SoundCloud can also be turned on as an audio source for songs missing elsewhere ([SoundCloud](https://downtify.henriquesebastiao.com/features/soundcloud/)). See [Download settings](https://henriquesebastiao.github.io/downtify/features/download-settings/) and [Library import](https://henriquesebastiao.github.io/downtify/features/library-import/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| **Pause the queue** | Pause downloads and new automatic checks from the queue, download settings or Playlist Monitor before changing settings, troubleshooting or updating: downloads already running finish, nothing new starts, and the waiting songs (and the pause itself) survive a restart. Resume when ready. See [Download Queue](https://downtify.henriquesebastiao.com/features/download-queue/). |
| **Charts**                       | Browse Deezer's global "what's trending" chart — tracks (streaming in full, downloadable straight from the list), plus albums, artists and playlists to explore. See [Charts](https://henriquesebastiao.github.io/downtify/features/charts/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| **Similar**                      | Name an artist and a track to get similar tracks from YouTube Music's radio mix — every row plays in full in the player, downloaded or streamed, no key needed. See [Similar](https://henriquesebastiao.github.io/downtify/features/similar/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| **Finder**                       | Discover's search box: search Deezer, then explore an artist in Finder-style columns: their profile and bio, their whole discography, and any album's tracks playing in full, ready to download. See [Finder](https://henriquesebastiao.github.io/downtify/features/finder/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| **Tags and lyrics**              | Title, artist, album, year and cover art embedded in every file, plus an explicit marker (the "E" you know from Spotify) on songs with explicit lyrics, shown in search, the Library and the player. Plain and time-synced lyrics from LRCLIB and NetEase, tried in the order you choose. See [Lyrics](https://henriquesebastiao.github.io/downtify/features/lyrics/) and [Explicit marker](https://henriquesebastiao.github.io/downtify/features/explicit-marker/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| **Playlist Monitor**             | Watch Spotify, public Deezer or YouTube Music playlists, and Spotify or YouTube Music artists; new tracks and new releases download on a schedule you set. Artist watches can be limited to albums, singles or EPs, and to releases from now on. Start one from a Library artist page (**Watch artist**) or a chart playlist's **⋯** menu, too. The Artists tab suggests artists to follow from your listening and your library. Each watch shows how many songs it adds per week, whether that pace is rising, and the storage only it uses, and every song can tell which watch brought it in ([details](https://henriquesebastiao.github.io/downtify/features/playlist-monitor/#activity-and-storage-per-watch)). See [Playlist Monitor](https://henriquesebastiao.github.io/downtify/features/playlist-monitor/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| **Playlist display names** | Rename the displayed title of your playlists, including synchronized playlists, while preserving their source and synchronization. See [the guide](https://downtify.henriquesebastiao.com/features/playlist-names/). |
| **Hidden playlist songs** | Hide songs you don't want from a downloaded or watched playlist, on the web or from the apps; they stay out when the playlist syncs again and stay in your library. See [Hidden playlist songs](https://downtify.henriquesebastiao.com/features/hidden-playlist-songs/). |
| **Support the artist** | Found something you love? Open where to buy it: the iTunes Store item with its price, Bandcamp and Qobuz searches, and the artist's own website. See [Support the Artist](https://downtify.henriquesebastiao.com/features/support-artists/). |
| **Playlist search** | Search a whole playlist, however long (`Ctrl`/`⌘`+`F` on its page), filter its songs, and check a Spotify playlist's pipeline counts from its source tracklist through Navidrome. See [Search and diagnostics](https://downtify.henriquesebastiao.com/features/library-catalog/#search-a-playlist). |
| **Built-in player**              | Full-screen Now playing with synced lyrics, an editable queue, a sleep timer, keyboard shortcuts, media keys and a ten-band equalizer (experimental). See [Built-in player](https://henriquesebastiao.github.io/downtify/features/player/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| **Volume normalization**         | Play every song at a similar loudness in the web player and the Android app, from measurements an admin starts. Choose Normal, Louder or Maximum in the web player, with measured peak protection; audio files are never changed. See [Volume normalization](https://downtify.henriquesebastiao.com/features/playback-normalization/). |
| **Liked songs**                  | Tap the heart on a song and a _Liked songs_ playlist of everything you have liked appears, in Downtify and in your media server. See [Liked songs](https://henriquesebastiao.github.io/downtify/features/liked-songs/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| **Podcasts**                     | Subscribe by RSS feed, Spotify link or name; new episodes download, tag and keep their resume position on their own. See [Podcasts](https://henriquesebastiao.github.io/downtify/features/podcasts/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| **Discover**                     | Artists, albums and playlists you don't have yet, suggested from your library, liked songs and what you play — from Deezer first, with Spotify's picks added as they arrive, no account or API key. Artists and Deezer albums open in the Finder; play any album's or playlist's songs in full before downloading, and hide any artist you never want suggested. See [Discover](https://henriquesebastiao.github.io/downtify/features/discover/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| **Users & activity**             | Sign in with a username and password; admins add accounts for the rest of the house. The library is shared — everyone sees every downloaded song — and admins can hide songs, albums or artists from users. Likes and playlists stay per account unless you share a playlist with named users or with everyone — view-only, or letting the people you pick add and remove its songs ([Collaborative playlists](https://downtify.henriquesebastiao.com/features/collaborative-playlists/)) — and an activity log shows who signed in and who is playing what. See [Users & sign-in](https://henriquesebastiao.github.io/downtify/features/users/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| **Mobile apps** _(experimental)_ | Sign in to a phone app with your account (or pair it by QR code) and stream your library to it — original quality or transcoded for mobile data — with offline copies and casting. The server side is ready; the Android app itself is [still in development](#downtify-for-android). See [Mobile apps](https://henriquesebastiao.github.io/downtify/features/mobile-apps/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| **Library**                      | Albums, artists, playlists and tracks in a grid or a list, with filtering, sorting (the Tracks tab and every playlist's songs too), multi-select and download as a ZIP. Create your own playlists (and rename them), add songs from downloads or extra folders, put them in any order and repeat a song ([Playlist order](https://downtify.henriquesebastiao.com/features/playlist-order/)); imported Spotify/YouTube playlists stay read-only until you detach them from their source to edit them. **Existing music folders** import a collection you already have (tags stay on disk; artists are matched to the library). **Upgrade library** repairs small covers, missing lyrics and incomplete tags on music you already have, without re-downloading, and **Replace audio** swaps a wrongly matched song for the version you pick, keeping it in its playlists. **Mark as Various Artists** turns an album into a compilation in its tags ([details](https://henriquesebastiao.github.io/downtify/features/file-organization/#marking-an-album-as-various-artists)). Pick a real photo and banner for an artist from YouTube Music, Deezer, Spotify or your own upload. See [Library catalog](https://henriquesebastiao.github.io/downtify/features/library-catalog/), [Existing music folders](https://henriquesebastiao.github.io/downtify/features/external-library/), [Upgrade library](https://henriquesebastiao.github.io/downtify/features/library-upgrade/), [Replace audio](https://henriquesebastiao.github.io/downtify/features/replace-audio/) and [Artist photo & banner](https://henriquesebastiao.github.io/downtify/features/artist-images/). |
| **Storage & usage** | For admins: how big the library is and how fast it grows (day by day), which source each part came from (YouTube Music, YouTube, Soulseek...), how downloads ended (completed, skipped, failed) and the free space left, plus what could be cleaned up - duplicate songs, slskd working copies kept apart from the library, leftover temporary files and orphaned lyrics or covers. Nothing is deleted from it. See [Storage & Usage](https://downtify.henriquesebastiao.com/features/storage-usage/). |
| **Music trash** | Optional (`DOWNTIFY_TRASH=true`): an admin's delete moves songs to a trash kept for 30 days instead, restorable with their likes and playlists from the web or the Android app, and automatic downloads skip them meanwhile. See [Music Trash](https://downtify.henriquesebastiao.com/features/music-trash/). |
| **Import existing playlists** | Preview and select existing M3U/M3U8 playlists from configured music folders, importing references to available files without copying or downloading audio. See [the guide](https://downtify.henriquesebastiao.com/features/external-playlists/). |
| **Playlist files**               | Standard M3U files that Jellyfin, Navidrome and Plex pick up, plus each playlist's own cover art, saved before its tracks. Upload a custom cover for a playlist you created (JPEG, PNG or WebP, up to 10 MiB). A flat folder layout or one folder per artist. See [M3U export](https://henriquesebastiao.github.io/downtify/features/m3u-export/), [Playlist cover art](https://henriquesebastiao.github.io/downtify/features/playlist-cover-art/) and [File organization](https://henriquesebastiao.github.io/downtify/features/file-organization/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| **Integrations**                 | Optionally download from Soulseek through your own slskd server and mirror playlists into Navidrome, each with a **Test connection** button in Settings. See [slskd & Navidrome](https://henriquesebastiao.github.io/downtify/features/slskd-navidrome/).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| **Usenet (this fork)** | Download from your own Newznab/Prowlarr indexers through SABnzbd, album-first: one NZB per album, reuse an already-downloaded edition, retry each source three times, skip a source per song and stop the whole queue. See [Unraid](docs/getting-started/unraid.md). |
| **Library clean-up (this fork)** | Merge split/deluxe albums, re-home unknown tracks, delete empty and artwork-only folders, rebuild playlist M3Us, repair album covers, edit tags and find duplicates. |
| **Theme engine (this fork)** | Text, primary, secondary and background colours, a font stack and custom CSS, with a live preview; the theme is shared through `/api/theme` and applies to the sign-in page too. |
| **Interface**                    | Light and dark themes, one layout from phone to widescreen, an installable app ([PWA](https://henriquesebastiao.github.io/downtify/features/pwa/)), live download progress, update notices and eight languages.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |

### <img src="assets/readme/icons/tag.svg" width="32" height="32" align="absmiddle" alt=""> Files worth keeping

Every file carries its cover art, every credited artist, the album, year, track number and lyrics, time-synced when they exist. MP3, FLAC, M4A, OGG or Opus, or the source audio exactly as it came.

### <img src="assets/readme/icons/play.svg" width="32" height="32" align="absmiddle" alt=""> Your own streaming service

A full player in the browser, with synced lyrics, karaoke, a queue, liked songs, playlists and podcasts. Apps for Android and iOS take your library with you, offline too.

</td>
<td width="50%" valign="top">

### <img src="assets/readme/icons/monitor.svg" width="32" height="32" align="absmiddle" alt=""> Set it and forget it

Watch playlists and artists. New songs and new releases download on their own, on the schedule you choose.

### <img src="assets/readme/icons/server.svg" width="32" height="32" align="absmiddle" alt=""> Made for your home server

One Docker image for amd64, SQLite or PostgreSQL, accounts for everyone at home with optional single sign-on, and playlists that Jellyfin, Navidrome and Plex pick up.

### <img src="assets/readme/icons/shield.svg" width="32" height="32" align="absmiddle" alt=""> No strings attached

No Spotify API key, no developer account, no Premium. No ads, no analytics, nothing behind a paywall: Downtify is free and open source.

</td>
</tr>
</table>

## Quick start

> **This fork** adds the Usenet audio source (Newznab + SABnzbd), Soulseek,
> library tools (merge/upgrade/tag editor/duplicates), the theme engine and the
> Unraid template. The published image is
> **[`thebeat1998/downtify-usenet`](https://hub.docker.com/r/thebeat1998/downtify-usenet)**
> (`latest` or a version tag such as `3.16.1-usenet.1`).

You only need [Docker](https://docs.docker.com/get-docker/).

```bash
docker run -d -p 8000:8000 --name downtify \
  -v /path/to/music:/downloads \
  -v downtify_data:/data \
  --restart unless-stopped \
  thebeat1998/downtify-usenet
```

Open **[localhost:8000](http://localhost:8000)**, sign in as **`admin`** / **`downtify`** and paste a link. Then change that password in **Settings → General** (or turn accounts off with `DOWNTIFY_DISABLE_AUTH=true` on a server only you can reach).

Your music lands in `/path/to/music`; `/data` keeps the database and settings. Keep both on persistent storage.

<details>
<summary><b>Docker Compose</b></summary>
<br>

```yaml
services:
  downtify:
    container_name: downtify
    image: thebeat1998/downtify-usenet:latest
    ports:
      - '8000:8000'
    volumes:
      - ./downloads:/downloads
      - downtify_data:/data
    restart: unless-stopped

volumes:
  downtify_data:
```

To stay on one release line instead of `latest`, pin a major, minor or exact version tag (`:3`, for example). For another port, PostgreSQL, a timezone or a cookies file, see [Docker Compose](https://downtify.henriquesebastiao.com/getting-started/docker-compose/) and [Environment variables](https://downtify.henriquesebastiao.com/getting-started/environment-variables/); everything else is set in **Settings**, inside the app.

</details>

**Prefer one click?** Downtify is in the app stores of [Umbrel](https://apps.umbrel.com/app/downtify), [CasaOS](https://casaos.zimaspace.com/) and [HomeDock OS](https://www.homedock.cloud/apps/downtify/).

## A closer look

<p align="center">
  <img src="assets/readme/now-playing.png" alt="Downtify's full-screen Now Playing: the album cover, time-synced lyrics with the current line highlighted, and the queue." width="100%">
  <br>
  <sub><b>Now Playing.</b> Lyrics follow the song, line by line, next to the cover and what's up next.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/home-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/readme/home-light.png">
    <img src="assets/readme/home-light.png" alt="Downtify's home page: a box to paste a link or search, library statistics, the album you were playing and recently added albums." width="49%">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/playlist-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/readme/playlist-light.png">
    <img src="assets/readme/playlist-light.png" alt="A playlist page with its own cover, play and share buttons, and its songs with album, format and release date." width="49%">
  </picture>
  <br>
  <sub><b>Home</b> picks up where you left off. <b>Playlists</b> get their own covers, and can be shared.</sub>
</p>

<p align="center">
  <img src="assets/readme/karaoke.png" alt="Karaoke view: large lyrics filling in as the line is sung, over a moving background in the colors of the cover." width="49%">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/library-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/readme/library-light.png">
    <img src="assets/readme/library-light.png" alt="The Library page: a grid of album covers with tabs for albums, artists, playlists and tracks." width="49%">
  </picture>
  <br>
  <sub><b>Karaoke</b> fills each line as it is sung, and opens on a second screen. The <b>Library</b> sorts and filters it all.</sub>
</p>

<p align="center">
  <img src="assets/readme/phones.png" alt="Downtify on three phones: the home page, Now Playing and the Library." width="88%">
  <br>
  <sub><b>On your phone</b>, the same app installs from the browser. Or use the <a href="#mobile-apps">Android and iOS apps</a>.</sub>
</p>

## Features

|                 |                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Find**        | [Paste a link](#what-you-can-paste) or search by name · [Discover](https://downtify.henriquesebastiao.com/features/discover/) artists and albums you don't have yet · Deezer's [Charts](https://downtify.henriquesebastiao.com/features/charts/) · whole discographies in the [Finder](https://downtify.henriquesebastiao.com/features/finder/) · [Similar](https://downtify.henriquesebastiao.com/features/similar/) tracks · an artist's [top songs](https://downtify.henriquesebastiao.com/features/top-songs/) · [CSV imports](https://downtify.henriquesebastiao.com/features/library-import/) from Soundiiz, TuneMyMusic and Exportify · [where to buy](https://downtify.henriquesebastiao.com/features/support-artists/) what you love                                                                                                                                                                       |
| **Download**    | MP3, FLAC, M4A, OGG or Opus at the bitrate you pick, or the source audio untouched ([settings](https://downtify.henriquesebastiao.com/features/download-settings/)) · YouTube Music first, YouTube as fallback, and optional [SoundCloud](https://downtify.henriquesebastiao.com/features/soundcloud/), [Soulseek](https://downtify.henriquesebastiao.com/features/slskd-navidrome/) and [Deemix](https://downtify.henriquesebastiao.com/features/deemix/) sources · a [queue](https://downtify.henriquesebastiao.com/features/download-queue/) you can pause, that survives a restart                                                                                                                                                                                                                                                                                                                                   |
| **Tags**        | Cover art, every credited artist, album artist, year, track number and the [explicit mark](https://downtify.henriquesebastiao.com/features/explicit-marker/) · plain and time-synced [lyrics](https://downtify.henriquesebastiao.com/features/lyrics/) from LRCLIB, NetEase and Kugou, embedded and as `.lrc`, with their [timing adjustable](https://downtify.henriquesebastiao.com/features/lyrics/#adjusting-the-timing) from the player · each song's [music video](https://downtify.henriquesebastiao.com/features/music-videos/) saved beside it for Plex and Jellyfin, shown in the player and watched full screen from the Library's [Videos tab](https://downtify.henriquesebastiao.com/features/music-videos/#the-videos-tab) (opt-in, or picked from the search results after a preview) · [Upgrade library](https://downtify.henriquesebastiao.com/features/library-upgrade/) repairs small covers, missing lyrics and incomplete tags in place · [Replace audio](https://downtify.henriquesebastiao.com/features/replace-audio/) when a song matched the wrong version · [Identify songs by sound](https://downtify.henriquesebastiao.com/features/acoustid/) (AcoustID, opt-in) adds ISRCs to older files · [ReplayGain tags](https://downtify.henriquesebastiao.com/features/download-settings/#embedded-metadata) for Navidrome and other players (opt-in)                                      |
| **Listen**      | A full-screen [player](https://downtify.henriquesebastiao.com/features/player/) with synced lyrics, karaoke, an editable queue, a sleep timer, keyboard shortcuts, media keys and an experimental ten-band equalizer · [continue on another device](https://downtify.henriquesebastiao.com/features/player/#continue-on-another-device) where another browser or app of yours left off, or drive its playback from the Devices panel · [play in sync](https://downtify.henriquesebastiao.com/features/player/#play-in-sync): your signed-in devices follow each other by default, with the sound on one device or on all · [volume normalization](https://downtify.henriquesebastiao.com/features/playback-normalization/) · [liked songs](https://downtify.henriquesebastiao.com/features/liked-songs/) · [podcasts](https://downtify.henriquesebastiao.com/features/podcasts/) by RSS feed, Spotify link or name · [saved links](https://downtify.henriquesebastiao.com/features/saved-links/) to stream a pasted playlist or album without downloading it · your own [stats](https://downtify.henriquesebastiao.com/features/stats/): top artists, albums, songs and genres, listening time and what you downloaded, and [your year in music](https://downtify.henriquesebastiao.com/features/stats/#your-year-in-music) with an image to share · installs as an [app](https://downtify.henriquesebastiao.com/features/pwa/)                                                                                                                                                                                                      |
| **Automate**    | The [Playlist Monitor](https://downtify.henriquesebastiao.com/features/playlist-monitor/) keeps Spotify, Deezer and YouTube Music playlists and artists in sync on your schedule, suggests artists to follow, and shows what each watch adds and how much space it takes · [notifications](https://downtify.henriquesebastiao.com/features/notifications/) on Discord (with `/status` commands), ntfy, Gotify or a webhook |
| **Organize**    | Albums, artists, playlists and tracks in the [Library](https://downtify.henriquesebastiao.com/features/library-catalog/) · [complete an album](https://downtify.henriquesebastiao.com/features/library-catalog/#library-page) with the songs it's missing, or [every incomplete album](https://downtify.henriquesebastiao.com/features/doctor/#incomplete-albums) at once · playlists of your own, in [any order](https://downtify.henriquesebastiao.com/features/playlist-order/) and with [their own cover](https://downtify.henriquesebastiao.com/features/playlist-cover-art/) · [hide songs](https://downtify.henriquesebastiao.com/features/hidden-playlist-songs/) from an imported playlist · a playlist saved as [one album](https://downtify.henriquesebastiao.com/features/file-organization/#downloading-a-playlist-as-an-album) · bring in [music folders](https://downtify.henriquesebastiao.com/features/external-library/) (watches link what they hold, so new downloads can [land in a separate folder](https://downtify.henriquesebastiao.com/features/external-library/#keep-new-downloads-apart-from-your-library)) and [M3U playlists](https://downtify.henriquesebastiao.com/features/external-playlists/) you already have · [artist photos](https://downtify.henriquesebastiao.com/features/artist-images/) · [storage & usage](https://downtify.henriquesebastiao.com/features/storage-usage/) · a [trash](https://downtify.henriquesebastiao.com/features/music-trash/) · [backups](https://downtify.henriquesebastiao.com/features/backups/) · a [Doctor](https://downtify.henriquesebastiao.com/features/doctor/) that cleans up after older versions · an [AI helper](https://downtify.henriquesebastiao.com/features/doctor/#ai-helper) (MCP) so Claude, ChatGPT or another assistant can look after the library with you |
| **Share**       | [Accounts](https://downtify.henriquesebastiao.com/features/users/) for everyone at home, with OpenID Connect sign-in · one shared library (or [one per user](https://downtify.henriquesebastiao.com/features/users/#a-library-for-each-user), even [in a folder of their own](https://downtify.henriquesebastiao.com/features/user-folders/)), with songs, albums or artists an admin can hide · per-user [storage quotas](https://downtify.henriquesebastiao.com/features/storage-quotas/) · playlists shared view-only or [together](https://downtify.henriquesebastiao.com/features/collaborative-playlists/) · an activity log                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| **Connect**     | The [Subsonic API](https://downtify.henriquesebastiao.com/features/subsonic/) for Symfonium, Feishin, DSub, Substreamer and other Subsonic apps, which also find and play YouTube Music songs you don't have yet · [M3U playlists](https://downtify.henriquesebastiao.com/features/m3u-export/) that Jellyfin, Navidrome and Plex pick up · [Navidrome](https://downtify.henriquesebastiao.com/features/slskd-navidrome/) playlist sync and [ratings from Deezer](https://downtify.henriquesebastiao.com/features/navidrome-ratings/) · an [outbound proxy](https://downtify.henriquesebastiao.com/features/outbound-proxy/) · [PostgreSQL](https://downtify.henriquesebastiao.com/database/) · [14 languages](https://downtify.henriquesebastiao.com/features/internationalization/)                                                                                                                                                                                                                                                                                                                                                             |

Every feature has its own page, with every option explained, in the [documentation](https://downtify.henriquesebastiao.com/features/).

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/how-it-works-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/readme/how-it-works-light.png">
    <img src="assets/readme/how-it-works-light.png" alt="Four steps: paste a link, find the audio on YouTube Music, download and tag it, play it anywhere." width="100%">
  </picture>
</p>

Downtify needs no Spotify API key and never downloads from Spotify. It reads what a link points to from public sources, picks the YouTube Music audio whose length matches best, downloads it with [yt-dlp](https://github.com/yt-dlp/yt-dlp), converts it with ffmpeg and tags it with [mutagen](https://mutagen.readthedocs.io/), all in one container. YouTube steps in when nothing matches well, and SoundCloud, Soulseek and Deemix join in if you turn them on. **[The whole pipeline, step by step →](https://downtify.henriquesebastiao.com/how-it-works/)**

## What you can paste

| Source        | What works                         | Example                             |
| ------------- | ---------------------------------- | ----------------------------------- |
| Spotify       | Tracks, albums, playlists, artists | `open.spotify.com/playlist/…`       |
| YouTube Music | Songs, albums, playlists, artists  | `music.youtube.com/playlist?list=…` |
| YouTube       | Videos                             | `youtube.com/watch?v=…`             |
| Deezer        | Tracks, albums, playlists, artists | `deezer.com/album/…`                |
| SoundCloud    | Tracks                             | `soundcloud.com/artist/track`       |
| Search        | Whatever you would type            | `The Night Owls Do I Still Recall`  |
| CSV           | Library exports                    | Soundiiz, TuneMyMusic, Exportify    |

An artist link opens the artist's page, with their releases and their most popular songs ([Top songs](https://downtify.henriquesebastiao.com/features/top-songs/)).

## FAQ

<details>
<summary><b>Do I need a Spotify account, Premium or an API key?</b></summary>
<br>

No. Downtify reads track, album and playlist details from Spotify's public embed pages, so it needs no credentials of any kind, and the audio never comes from Spotify. See [How it works](https://downtify.henriquesebastiao.com/how-it-works/).

</details>

<details>
<summary><b>Where does the audio come from, and how good is it?</b></summary>
<br>

From YouTube Music by default: the result whose length matches the song best, with YouTube as a fallback. Pick MP3, FLAC, M4A, OGG or Opus at the bitrate you want, or keep the best audio the source has without re-encoding it. Lossless files come from sources you add yourself: your own [Soulseek (slskd)](https://downtify.henriquesebastiao.com/features/slskd-navidrome/) server, whose files are kept in their original format, or a [Deemix](https://downtify.henriquesebastiao.com/features/deemix/) server. See [Download settings](https://downtify.henriquesebastiao.com/features/download-settings/).

</details>

<details>
<summary><b>Does it work with Jellyfin, Navidrome or Plex?</b></summary>
<br>

Yes. Files are tagged the way media servers expect, filed in `Artist/Album/` folders, and every playlist gets a standard M3U file they pick up. Navidrome can also get its playlists synced and ratings set from Deezer. See [File organization](https://downtify.henriquesebastiao.com/features/file-organization/) and [M3U export](https://downtify.henriquesebastiao.com/features/m3u-export/).

</details>

<details>
<summary><b>Will it run on a Raspberry Pi or a NAS?</b></summary>
<br>

The image is built for both `amd64` and `arm64`, and Umbrel, CasaOS and HomeDock OS install it in one click. See [Installation](https://downtify.henriquesebastiao.com/getting-started/installation/).

</details>

<details>
<summary><b>YouTube says "Sign in to confirm you're not a bot". What now?</b></summary>
<br>

Upload a `cookies.txt` in **Settings → YouTube cookies**; Downtify then keeps that session signed in on its own and can [notify you](https://downtify.henriquesebastiao.com/features/notifications/) when YouTube signs it out. If YouTube still rate-limits you, raise _Pause between downloads_, lower _Parallel downloads_, then try `DOWNTIFY_FORCE_IPV4=1`. See [Troubleshooting](https://downtify.henriquesebastiao.com/troubleshooting/) and [YouTube cookies](https://downtify.henriquesebastiao.com/features/youtube-cookies/).

</details>

## Mobile apps

<a href="https://github.com/henriquesebastiao/downtify-android"><img src="https://raw.githubusercontent.com/henriquesebastiao/downtify-android/main/docs/images/readme-banner.png" alt="Downtify for Android: Now Playing, the library and synced lyrics on three phones." width="100%"></a>

**[Downtify for Android](https://github.com/henriquesebastiao/downtify-android)** is the official app. It finds your server on the home network, signs in with your account (or pairs with a QR code from **Settings → Apps**), and streams your library in its original quality on Wi-Fi and a smaller one on mobile data, with songs kept on the phone for offline listening and Android Auto support. It is young and still in testing: get it from [GitHub Releases](https://github.com/henriquesebastiao/downtify-android/releases) or [Obtainium](https://github.com/henriquesebastiao/downtify-android#download).

**[Downtify for iOS](https://github.com/michaelmoskie/Downtify-IOS-Client)**, built by community member [michaelmoskie](https://github.com/michaelmoskie), brings the library, offline songs and lock-screen controls to iPhone and iPad (iOS 17 or later). The public beta is on [TestFlight](https://testflight.apple.com/join/Uej1Yta5).

Already use a **Subsonic app** (Symfonium, Feishin, DSub, Substreamer...)? Make it an app password in **Settings → Apps → Subsonic apps** and add Downtify as a Subsonic server. See [Subsonic apps](https://downtify.henriquesebastiao.com/features/subsonic/).

Want to build your own client? Everything goes through the same API: see the [mobile client contract](https://downtify.henriquesebastiao.com/mobile-client-contract/).

## Documentation

|                                                                                    |                                                                     |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| [Getting started](https://downtify.henriquesebastiao.com/getting-started/)         | Installation, Docker Compose, one-click installs and every variable |
| [Features](https://downtify.henriquesebastiao.com/features/)                       | One page per feature, with every option explained                   |
| [How it works](https://downtify.henriquesebastiao.com/how-it-works/)               | The metadata, matching and tagging pipeline                         |
| [Troubleshooting](https://downtify.henriquesebastiao.com/troubleshooting/)         | Symptoms, causes and fixes                                          |
| [API reference](https://downtify.henriquesebastiao.com/api-reference/)             | Every endpoint the web app and the mobile apps use                  |
| [Changelog](https://downtify.henriquesebastiao.com/changelog/)                     | What changed in each release                                        |

The app speaks English, Spanish, Brazilian Portuguese, French, German, Greek, Turkish, Hungarian, Bulgarian, Korean, Russian, and Simplified and Traditional Chinese; the documentation, nearly all of them.

## Community

Downtify grows in the open. More than 35 people have contributed code, community translators brought the app to 14 languages, and many features began as an idea someone opened as an issue.

- **Questions and ideas**: start a [discussion](https://github.com/henriquesebastiao/downtify/discussions).
- **Found a bug?** [Open an issue](https://github.com/henriquesebastiao/downtify/issues/new/choose); its templates ask for what helps most.
- **Speak another language?** [Translate the app or the docs](https://downtify.henriquesebastiao.com/features/internationalization/); a partial translation is welcome.
- **Want to write code?** Read [CONTRIBUTING.md](CONTRIBUTING.md) for the setup, the standards and the pull request checklist.

<a href="https://github.com/henriquesebastiao/downtify/graphs/contributors"><img src="https://contributors-img.web.app/image?repo=henriquesebastiao/downtify" alt="People who contributed to Downtify"></a>

## Support Downtify

Downtify is free, with no ads and no paid tier, and is maintained by [Henrique Sebastião](https://github.com/henriquesebastiao) with help from the community. If it has earned a place on your server, there are a few ways to give back:

- **Star the repository.** It helps other people find Downtify.
- **Tell someone about it**: a friend who self-hosts, your homelab forum, a blog post.
- **Sponsor its development** on [GitHub Sponsors](https://github.com/sponsors/henriquesebastiao) or [Buy Me a Coffee](https://www.buymeacoffee.com/henriquesebastiao). It helps pay for the time that goes into every release.

The same links live in the app under **Settings → About → Support Downtify**, along with where to report a problem or help translate.

<a href="https://star-history.com/#henriquesebastiao/downtify&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=henriquesebastiao/downtify&type=Date&theme=dark">
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=henriquesebastiao/downtify&type=Date">
    <img alt="Downtify's GitHub stars over time" src="https://api.star-history.com/svg?repos=henriquesebastiao/downtify&type=Date" width="100%">
  </picture>
</a>

## License

Downtify is free software, licensed under the [AGPL-3.0](LICENSE).

> [!WARNING]
> Users are responsible for their actions and any legal consequences. Downtify does not support unauthorized downloading of copyrighted material and takes no responsibility for user actions.

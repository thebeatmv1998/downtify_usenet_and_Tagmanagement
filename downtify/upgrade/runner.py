"""Scan an existing library for tracks worth improving, then improve them.

A library built up over releases carries whatever each Downtify version
could do at the time: covers at the smallest size a source offered, no
lyrics, tags missing an album or a year. Re-downloading everything to fix
that wastes the files that are already fine, so this module looks at what
is on disk and repairs only what is actually behind.

Four categories are handled:

``artwork``
    Replace a cover smaller than the target with the largest one Spotify,
    iTunes or YouTube Music has for the track.
``lyrics``
    Fill in lyrics for tracks that have none, through the ordered
    provider list (see :mod:`downtify.tagging.lyrics`). With the
    ``lyrics_synced_only`` setting, a track counts as having lyrics only
    when they are time-synced, and only synced lyrics are written.
``metadata``
    Re-read the track from Spotify — or, for files without a known
    Spotify track, from iTunes — and write back album, album artist,
    release date and track number. One of two modes applies (see
    :data:`METADATA_MODES`): ``fill`` only completes tags that are
    empty or hold a placeholder like "Unknown album"; ``verify``
    additionally compares every track against the remote source and
    corrects values that disagree.
``album_cover``
    Write a ``cover.jpg``/``cover.png`` sidecar into an album folder
    that has audio but no image of its own, so folder-based players
    (Navidrome, Jellyfin) show the album art even when the tracks'
    covers are embedded only. This one writes a file next to the audio,
    never into it (see :mod:`downtify.album_covers`).

Opt-in categories, each a run of its own: ``isrc`` and ``acoustid``
(the recording's ISRC, from Deezer or by the file's sound) and
``replaygain`` (a ReplayGain track gain for players that level songs
from tags, measured with FFmpeg).

Audio replacement is a separate, explicitly selected Deemix mode. It
prepares verified recordings, publishes playlist/catalog references,
then optionally removes only unchanged originals with durable receipts.
The default artwork/lyrics/metadata workflow is unchanged.

Every write goes to a copy beside the original, which is verified and
only then moved into place, so an interrupted or failed upgrade leaves
the existing file untouched.
"""

from __future__ import annotations

import errno
import os
import re
import shutil
import tempfile
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Optional

from loguru import logger
from mutagen import File as MutagenFile

from downtify import album_covers
from downtify.downloads.downloader import embed_lyrics, embed_metadata
from downtify.downloads.queue import queue_pause
from downtify.library import album_covers as library_album_covers
from downtify.library import catalog as library_catalog
from downtify.library.cache_keys import file_content_key
from downtify.library.catalog import (
    UPGRADE_STAGING_MARKER,
    LibraryContext,
    list_library_entries,
)
from downtify.library.paths import locate_library_file
from downtify.metadata import acoustid as acoustid_mod
from downtify.metadata import isrc as isrc_mod
from downtify.metadata import itunes, spotify
from downtify.sources import providers
from downtify.tagging import cover_sources
from downtify.tagging import loudness as loudness_mod
from downtify.tagging import lyrics as lyrics_mod
from downtify.tagging import replaygain as replaygain_mod
from downtify.tagging.lyrics import read_track_lyrics
from downtify.upgrade.store import (
    JOB_DONE,
    JOB_FAILED,
    JOB_SKIPPED,
    STATE_CANCELLED,
    STATE_DONE,
    STATE_PAUSED,
    STATE_READY,
    STATE_RUNNING,
    STATE_SCANNING,
    LibraryUpgradeDB,
    check_is_fresh,
    lyrics_outcome,
)

#: The name an upgrade writes its working copy under. The extension is
#: kept because the tag writers dispatch on it, and
#: ``UPGRADE_STAGING_MARKER`` keeps the library listing from picking the
#: copy up as a track while it exists.
STAGING_TEMPLATE = '{stem}' + UPGRADE_STAGING_MARKER + '{suffix}'

CATEGORY_ARTWORK = 'artwork'
CATEGORY_LYRICS = 'lyrics'
CATEGORY_METADATA = 'metadata'
CATEGORY_ALBUM_COVER = 'album_cover'

#: Add the recording's ISRC to files without one (:mod:`downtify.metadata.isrc`).
#: Opt-in, like ``audio``: a normal scan never looks for it; a scan
#: asked for ``isrc`` looks for nothing else.
CATEGORY_ISRC = 'isrc'
#: Sent with ``isrc``: look the ISRCs up and list them, write nothing.
#: A category, so a paused or restarted run stays look-up only.
ISRC_LOOKUP_ONLY = 'isrc_lookup'
_ISRC_MODE = frozenset({CATEGORY_ISRC, ISRC_LOOKUP_ONLY})
#: Identify files without an ISRC by their sound (:mod:`downtify.metadata.acoustid`)
#: and add the ISRC of the ones confirmed beyond doubt. Opt-in like
#: ``isrc``, and only once AcoustID is turned on in the settings.
CATEGORY_ACOUSTID = 'acoustid'
#: Sent with ``acoustid``: list what each file sounds like, write nothing.
ACOUSTID_LOOKUP_ONLY = 'acoustid_lookup'
#: The look-up-only markers: no job's category, they ride along a run.
_LOOKUP_ONLY = (ISRC_LOOKUP_ONLY, ACOUSTID_LOOKUP_ONLY)
#: Add a ReplayGain track gain to files without one
#: (:mod:`downtify.tagging.replaygain`). Opt-in and a run of its own like
#: ``isrc``: every file it queues is measured with FFmpeg, which reads
#: the whole file.
CATEGORY_REPLAYGAIN = 'replaygain'

#: Every category a scan reports on, in the order the UI shows them.
CATEGORIES = (
    CATEGORY_ARTWORK,
    CATEGORY_LYRICS,
    CATEGORY_METADATA,
    CATEGORY_ALBUM_COVER,
)
#: The lyrics check made with Time-synced lyrics only on, kept apart:
#: a track found to have lyrics before may have only plain ones.
CHECK_LYRICS_SYNCED = 'lyrics_synced'


def check_key(
    category: str,
    synced_only: bool = False,
    *,
    artwork_min_px: int = 0,
    artwork_source: str = '',
    metadata_mode: str = '',
) -> str:
    """Name a category's check is remembered under.

    Options that change what the check actually looked for belong in the
    key: a cover clean at 600px is not clean at 1200px, and local tag
    filling does not compare against remote metadata the way verify does.
    """

    if synced_only and category == CATEGORY_LYRICS:
        return CHECK_LYRICS_SYNCED
    if category == CATEGORY_ARTWORK:
        return f'artwork:{int(artwork_min_px)}:{artwork_source}'
    if category == CATEGORY_METADATA and metadata_mode == METADATA_MODE_VERIFY:
        return 'metadata_verify'
    return category


def _check_keys(
    categories: Iterable[str],
    options: UpgradeOptions,
    *,
    synced_only: bool = False,
) -> list[str]:
    return [
        check_key(
            name,
            synced_only,
            artwork_min_px=options.artwork_min_px,
            artwork_source=options.artwork_source,
            metadata_mode=options.metadata_mode,
        )
        for name in categories
    ]


SUPPORTED_CATEGORIES = (
    *CATEGORIES,
    CATEGORY_ISRC,
    ISRC_LOOKUP_ONLY,
    CATEGORY_ACOUSTID,
    ACOUSTID_LOOKUP_ONLY,
    CATEGORY_REPLAYGAIN,
    'audio',
)

#: How far a rewritten file's duration may drift from the original
#: before it is rejected. Tag writes don't touch audio, so this only
#: catches a truncated or corrupted copy.
_DURATION_TOLERANCE_SECONDS = 2.0

DEFAULT_ARTWORK_MIN_PX = 1200
DEFAULT_RECHECK_DAYS = 30

METADATA_MODE_FILL = 'fill'
METADATA_MODE_VERIFY = 'verify'

#: How the metadata category treats existing tags: ``fill`` completes
#: only what is missing or a placeholder, ``verify`` also corrects
#: values that disagree with the remote source.
METADATA_MODES = (METADATA_MODE_FILL, METADATA_MODE_VERIFY)
DEFAULT_METADATA_MODE = METADATA_MODE_FILL

#: Upper bound on how often progress is pushed to connected clients: a
#: run is tens of thousands of tracks long and every message costs a
#: count query plus a broadcast.
_PUBLISH_INTERVAL_SECONDS = 1.0

_READ_ONLY_DETAIL = 'Read-only filesystem; original file left unchanged'


@dataclass(frozen=True)
class UpgradeOptions:
    """What an upgrade run should do, and how picky it should be."""

    categories: tuple[str, ...] = CATEGORIES
    artwork_min_px: int = DEFAULT_ARTWORK_MIN_PX
    artwork_source: str = cover_sources.PREFERENCE_HIGHEST
    recheck_days: int = DEFAULT_RECHECK_DAYS
    metadata_mode: str = DEFAULT_METADATA_MODE
    replace_audio_deemix: bool = False
    delete_replaced_audio: bool = False
    files: tuple[str, ...] = ()
    deemix_recordings: dict[str, str] = field(default_factory=dict)
    #: Start upgrading the chosen categories as soon as the scan ends.
    start_after_scan: bool = False

    def as_dict(self) -> dict[str, Any]:
        result = {
            'categories': list(self.categories),
            'artwork_min_px': self.artwork_min_px,
            'artwork_source': self.artwork_source,
            'recheck_days': self.recheck_days,
            'metadata_mode': self.metadata_mode,
        }
        if self.replace_audio_deemix:
            result['replace_audio_deemix'] = True
            result['delete_replaced_audio'] = self.delete_replaced_audio
            if self.deemix_recordings:
                result['deemix_recordings'] = dict(self.deemix_recordings)
        if self.files:
            result['files'] = list(self.files)
        if self.start_after_scan:
            result['start_after_scan'] = True
        return result


def normalize_categories(raw: Any) -> tuple[str, ...]:
    """Keep the known categories from *raw*, in the canonical order."""

    if not isinstance(raw, (list, tuple)):
        return CATEGORIES
    wanted = {str(item) for item in raw}
    if CATEGORY_ACOUSTID in wanted or ACOUSTID_LOOKUP_ONLY in wanted:
        # Like ISRCs, a run of its own.
        return (
            (CATEGORY_ACOUSTID, ACOUSTID_LOOKUP_ONLY)
            if (ACOUSTID_LOOKUP_ONLY in wanted)
            else (CATEGORY_ACOUSTID,)
        )
    if CATEGORY_ISRC in wanted or ISRC_LOOKUP_ONLY in wanted:
        # ISRCs are a run of their own: nothing else is looked at.
        return (
            (CATEGORY_ISRC, ISRC_LOOKUP_ONLY)
            if (ISRC_LOOKUP_ONLY in wanted)
            else (CATEGORY_ISRC,)
        )
    if CATEGORY_REPLAYGAIN in wanted:
        # Measuring is slow: a run of its own too.
        return (CATEGORY_REPLAYGAIN,)
    picked = tuple(name for name in SUPPORTED_CATEGORIES if name in wanted)
    return picked or CATEGORIES


def options_from(payload: dict[str, Any]) -> UpgradeOptions:
    """Build options from a request body, clamped to sane values."""

    def _int(key: str, default: int, low: int, high: int) -> int:
        try:
            value = int(payload.get(key, default))
        except (TypeError, ValueError):
            value = default
        return min(high, max(low, value))

    raw_recordings = payload.get('deemix_recordings')
    recordings = {}
    if isinstance(raw_recordings, dict):
        for stored, ident in list(raw_recordings.items())[:1000]:
            if (
                isinstance(stored, str)
                and not stored.startswith(('/', 'ext/', 'slskd/'))
                and '..' not in stored.replace('\\', '/').split('/')
                and re.fullmatch(r'[1-9][0-9]{0,19}', str(ident))
            ):
                recordings[stored] = str(ident)
    source = str(payload.get('artwork_source') or '')
    if source not in cover_sources.ARTWORK_SOURCES:
        source = cover_sources.PREFERENCE_HIGHEST
    mode = str(payload.get('metadata_mode') or '')
    if mode not in METADATA_MODES:
        mode = DEFAULT_METADATA_MODE
    return UpgradeOptions(
        categories=normalize_categories(payload.get('categories')),
        artwork_min_px=_int(
            'artwork_min_px', DEFAULT_ARTWORK_MIN_PX, 100, 3000
        ),
        artwork_source=source,
        recheck_days=_int('recheck_days', DEFAULT_RECHECK_DAYS, 0, 3650),
        metadata_mode=mode,
        replace_audio_deemix=payload.get('replace_audio_deemix') is True,
        delete_replaced_audio=payload.get('delete_replaced_audio') is True,
        deemix_recordings=recordings,
        files=tuple(str(f) for f in payload.get('files', [])[:1000])
        if isinstance(payload.get('files'), list)
        else (),
        start_after_scan=payload.get('start_after_scan') is True,
    )


# ── Detection ─────────────────────────────────────────────────────────
def _is_blank_or_placeholder(value: Any) -> bool:
    return library_catalog.is_blank_or_placeholder(value)


def _metadata_gaps(entry: dict[str, Any]) -> list[str]:
    """Tag fields a downloaded track should have but doesn't.

    A field that holds a placeholder ("Unknown album", "unknown", ...)
    counts as missing: it carries no more information than an empty
    tag, and a metadata upgrade should try to replace it.
    """

    gaps: list[str] = []
    if _is_blank_or_placeholder(entry.get('album')):
        gaps.append('album')
    if _is_blank_or_placeholder(entry.get('album_artist')):
        gaps.append('album_artist')
    if _is_blank_or_placeholder(entry.get('year')):
        gaps.append('year')
    if not int(entry.get('track_number') or 0):
        gaps.append('track_number')
    if _is_blank_or_placeholder(entry.get('genre')):
        gaps.append('genre')
    return gaps


def _summarize(
    jobs: list[dict[str, Any]],
    recently_checked: int = 0,
    plain_lyrics_only: int = 0,
    partially_checked: int = 0,
) -> dict[str, Any]:
    """How many tracks (and bytes) each category accounts for."""

    counts = {name: 0 for name in CATEGORIES}
    sizes = {name: 0 for name in CATEGORIES}
    for extra in (
        'audio',
        CATEGORY_ISRC,
        CATEGORY_ACOUSTID,
        CATEGORY_REPLAYGAIN,
    ):
        if any(extra in job.get('categories', []) for job in jobs):
            counts[extra] = 0
            sizes[extra] = 0
    for job in jobs:
        for name in job.get('categories') or []:
            if name in counts:
                counts[name] += 1
                sizes[name] += int(job.get('size') or 0)
    return {
        'categories': counts,
        'category_bytes': sizes,
        'tracks': len(jobs),
        # Tracks the scan didn't even read, because every category had
        # been looked at recently enough.
        'recently_checked': int(recently_checked),
        # Tracks where some categories were skipped from memory while
        # others were checked or queued.
        'partially_checked': int(partially_checked),
        # Of the tracks missing lyrics, those that only have plain
        # (unsynced) ones, with Time-synced lyrics only on.
        'plain_lyrics_only': int(plain_lyrics_only),
    }


def track_findings(
    entry: dict[str, Any],
    full_path: Path,
    *,
    artwork_min_px: int,
    synced_only: bool = False,
) -> list[str]:
    """Which categories this track is behind on.

    The folder-level ``album_cover`` category is not decided here: it is
    about the album folder, not one track, and is computed once per
    folder by the scan (see :func:`album_cover_gap`).
    """

    found: list[str] = []
    if int(entry.get('cover_px') or 0) < artwork_min_px:
        found.append(CATEGORY_ARTWORK)
    if not has_lyrics(full_path, synced_only=synced_only):
        found.append(CATEGORY_LYRICS)
    if _metadata_gaps(entry):
        found.append(CATEGORY_METADATA)
    return found


def _same_path(left: Path, right: Optional[Path]) -> bool:
    if right is None:
        return False
    try:
        return left.resolve() == right.resolve()
    except OSError:
        return left == right


def album_folder(full: Path, ctx: LibraryContext) -> Optional[Path]:
    """The album folder *full* belongs to, or ``None`` when it has none.

    A path in a library root (``/downloads``, the slskd folder or an
    extra folder) belongs to no album of its own — a flat library has no
    per-album folders — so nothing is written there.
    """

    folder = full.parent
    roots = [ctx.download_dir, ctx.slskd_dir, *ctx.extra_dirs]
    for root in roots:
        if _same_path(folder, root):
            return None
    return folder


def album_cover_gap(full: Path, ctx: LibraryContext) -> bool:
    """True when the track's album folder has audio but no cover image."""

    folder = album_folder(full, ctx)
    if folder is None:
        return False
    return not album_covers.has_cover(folder)


def _album_cover_pending(
    full: Path, ctx: LibraryContext, seen: set[str]
) -> bool:
    """True the first time a coverless album folder is seen in a scan."""

    folder = album_folder(full, ctx)
    if folder is None:
        return False
    key = str(folder)
    if key in seen or album_covers.has_cover(folder):
        return False
    seen.add(key)
    return True


def has_lyrics(full_path: Path, *, synced_only: bool = False) -> bool:
    """Whether a track has lyrics: any, or with *synced_only* time-synced
    ones (a ``.lrc`` sidecar or synced lyrics in its tags)."""

    if synced_only:
        return lyrics_mod.has_synced_lyrics(full_path)
    existing = read_track_lyrics(full_path)
    return bool(existing.get('synced') or existing.get('plain'))


# ── The song a track describes ────────────────────────────────────────
def _song_from_tags(entry: dict[str, Any]) -> dict[str, Any]:
    return library_catalog.song_from_entry(entry)


def _merge_remote(
    local: dict[str, Any], remote: dict[str, Any]
) -> dict[str, Any]:
    """Remote metadata wins, but never blanks something the file has."""

    merged = dict(local)
    for key, value in remote.items():
        if value in (None, '', [], 0):
            continue
        merged[key] = value
    if not merged.get('name'):
        merged['name'] = local.get('name', '')
    return merged


def _resolve_remote_metadata(
    song: dict[str, Any], spotify_id: str
) -> Optional[dict[str, Any]]:
    """What a remote source says about the track, or ``None``.

    A known Spotify track is re-read from Spotify; anything else falls
    back to an iTunes search, which needs no ID but matches on artist
    and title alone (and cross-checks the duration itself).
    """

    try:
        if spotify_id:
            # The album lookup costs two more requests; only a file with
            # no album tag of its own needs it (single-track downloads
            # before the fix that made them fetch it).
            remote = spotify.track_from_id(
                spotify_id, with_album=not song.get('album_name')
            )
        else:
            remote = itunes.lookup_track_metadata(song)
        # Spotify track metadata does not include genre. iTunes caches
        # genre by artist/album, so a whole album needs only one lookup.
        if not (remote or {}).get('genre'):
            try:
                genre = itunes.fetch_genre(_merge_remote(song, remote or {}))
                if genre:
                    remote = {**(remote or {}), 'genre': genre}
            except Exception:
                logger.debug('Library upgrade: genre lookup unavailable')
        return remote
    except Exception:
        logger.opt(exception=True).debug(
            'Library upgrade: metadata lookup failed for {!r}',
            song.get('name'),
        )
        return None


def song_for_track(
    entry: dict[str, Any],
    *,
    spotify_id: str = '',
    refresh_metadata: bool = False,
) -> dict[str, Any]:
    """The track as Downtify would describe it when tagging it today.

    Without ``refresh_metadata`` this is only what the file's own tags
    say, which is what an artwork- or lyrics-only upgrade writes back:
    nothing else about the file then changes.
    """

    song = _song_from_tags(entry)
    if spotify_id:
        song['song_id'] = spotify_id
    if not refresh_metadata:
        return song
    remote = _resolve_remote_metadata(song, spotify_id)
    return _merge_remote(song, remote or {})


#: Tag fields ``verify`` mode compares with the remote source, as
#: ``(library entry key, remote song key)`` pairs.
_VERIFY_FIELDS = (
    ('album', 'album_name'),
    ('album_artist', 'album_artist'),
    ('year', 'year'),
    ('track_number', 'track_number'),
    ('genre', 'genre'),
)


def _metadata_corrections(
    entry: dict[str, Any], remote: Optional[dict[str, Any]]
) -> list[str]:
    """Tag fields whose value disagrees with the remote, as old → new.

    An empty remote value never counts as a correction: the remote not
    knowing a field is no reason to touch what the file has.
    """

    if not remote:
        return []
    fixed: list[str] = []
    for local_key, remote_key in _VERIFY_FIELDS:
        new = remote.get(remote_key)
        if not new:
            continue
        old = entry.get(local_key)
        if local_key == 'track_number':
            same = int(old or 0) == int(new)
        else:
            same = str(old or '').strip() == str(new).strip()
        if not same:
            fixed.append(f'{local_key} "{old or ""}" → "{new}"')
    return fixed


# ── Safe file replacement ─────────────────────────────────────────────
def _audio_length(path: Path) -> float:
    try:
        audio = MutagenFile(str(path))
    except Exception:
        return 0.0
    info = getattr(audio, 'info', None)
    return float(getattr(info, 'length', 0.0) or 0.0)


def _verify_replacement(staged: Path, expected_seconds: float) -> bool:
    """A rewritten file must still be readable audio of the same length."""

    try:
        if staged.stat().st_size <= 0:
            return False
    except OSError:
        return False
    length = _audio_length(staged)
    if length <= 0:
        return False
    if expected_seconds <= 0:
        return True
    return abs(length - expected_seconds) <= _DURATION_TOLERANCE_SECONDS


@dataclass
class _Staged:
    original: Path
    staged: Path
    mtime_ns: int
    atime_ns: int
    duration: float


def staging_path(path: Path) -> Path:
    return path.with_name(
        STAGING_TEMPLATE.format(stem=path.stem, suffix=path.suffix)
    )


def _stage(path: Path) -> _Staged:
    staged = staging_path(path)
    shutil.copy2(str(path), str(staged))
    st = path.stat()
    return _Staged(
        original=path,
        staged=staged,
        mtime_ns=int(st.st_mtime_ns),
        atime_ns=int(st.st_atime_ns),
        duration=_audio_length(path),
    )


def _commit(stage: _Staged) -> bool:
    """Swap the working copy in, or throw it away if it doesn't verify."""

    if not _verify_replacement(stage.staged, stage.duration):
        logger.warning(
            'Library upgrade: staged copy of {} failed verification',
            stage.original.name,
        )
        stage.staged.unlink(missing_ok=True)
        return False
    os.replace(str(stage.staged), str(stage.original))
    # Keep the original timestamp: the Library sorts "recently added" by
    # it, and an upgrade is not a new download.
    try:
        os.utime(str(stage.original), ns=(stage.atime_ns, stage.mtime_ns))
    except OSError:
        pass
    return True


def _discard(stage: _Staged) -> None:
    stage.staged.unlink(missing_ok=True)


# ── Applying one track ────────────────────────────────────────────────
@dataclass
class UpgradeOutcome:
    status: str = JOB_SKIPPED
    detail: str = ''
    changed: list[str] = field(default_factory=list)
    artwork_px: int = 0
    artwork_source: str = ''
    checked: bool = True


def _read_only_filesystem(path: Path) -> bool:
    """Inspect mount flags, including when the process runs as root.

    Windows has no statvfs; staging still reports any write failure.
    Do not use permission bits to turn unexpected access errors into skips.
    """

    statvfs = getattr(os, 'statvfs', None)
    if statvfs is None:
        return False
    read_only = getattr(os, 'ST_RDONLY', 1)
    return any(
        statvfs(target).f_flag & read_only for target in (path, path.parent)
    )


@dataclass
class UpgradeDeps:
    """Everything an upgrade needs from the running app."""

    context: Callable[[], LibraryContext]
    settings: Callable[[], dict[str, Any]]
    version: str = '0.0.0'
    spotify_id_for: Optional[Callable[[str], str]] = None
    lyrics_cache: Any = None
    publish: Optional[Callable[[dict[str, Any]], None]] = None
    rekey_owners: Optional[Callable[[str, str, str], None]] = None
    audio_replacement: Any = None
    # Files whose audio an admin replaced by hand: their audio is kept.
    hand_replaced: Any = None
    # Each file's upload (downtify/downloads/download_sources.py): a file swapped on
    # disk since Downtify wrote it is kept like one replaced by hand.
    download_sources: Any = None
    # The AcoustID application key (downtify/metadata/acoustid.py), read when a
    # run needs it; never kept in the settings.
    acoustid_key: Optional[Callable[[], str]] = None
    # The player's loudness measurement of a file, while it is still
    # valid (LoudnessAnalyzer.info): the ReplayGain run reuses it rather
    # than measuring the same bytes again.
    loudness_info: Optional[
        Callable[[str, Path], Optional[dict[str, Any]]]
    ] = None


def resolve_track(stored_path: str, ctx: LibraryContext) -> Optional[Path]:
    return locate_library_file(
        stored_path, ctx.download_dir, ctx.slskd_dir, ctx.extra_dirs
    )


@dataclass
class _Artwork:
    """The cover an upgrade decided on, and where it came from."""

    data: Optional[bytes] = None
    px: int = 0
    source: str = ''


def _library_entry(
    stored_path: str, ctx: LibraryContext
) -> Optional[tuple[Path, dict[str, Any]]]:
    full = resolve_track(stored_path, ctx)
    if full is None or ctx.metadata_cache is None:
        return None
    entries = ctx.metadata_cache.get_entries_batch([(stored_path, full)])
    return (full, entries[0]) if entries else None


def _pick_artwork(
    song: dict[str, Any],
    full: Path,
    entry: dict[str, Any],
    *,
    options: UpgradeOptions,
) -> _Artwork:
    """A bigger cover than the file has, or the file's own size."""

    have = int(entry.get('cover_px') or 0)
    if CATEGORY_ARTWORK not in options.categories:
        return _Artwork(px=have)
    if have >= options.artwork_min_px:
        return _Artwork(px=have)
    better = cover_sources.best_cover(
        song,
        current=cover_sources.current_cover(full),
        preference=options.artwork_source,
        # Asked for at least the size being upgraded to.
        px=max(options.artwork_min_px, providers.cover_resolution()),
    )
    if better is None:
        if have == 0:
            # No source knows a cover: embed the bundled placeholder
            # rather than leaving the track coverless — some players
            # (Navidrome clients) break on files without any art.
            fallback = cover_sources.default_cover()
            if fallback is not None:
                return _Artwork(
                    data=fallback.data,
                    px=fallback.width,
                    source=fallback.source,
                )
        return _Artwork(px=have)
    return _Artwork(data=better.data, px=better.width, source=better.source)


@dataclass
class _AlbumCover:
    """The cover written into an album folder, and where it came from."""

    path: Path
    px: int = 0
    source: str = ''


def _folder_cover_bytes(
    full: Path, song: dict[str, Any], options: UpgradeOptions
) -> Optional[cover_sources.CoverCandidate]:
    """Cover to drop into the folder: an embedded one first, then remote.

    The whole point is that the tracks already carry covers, so an
    embedded image (of this track, or of a folder sibling) is preferred
    over another network lookup; the sources are only asked when nothing
    is embedded, and the bundled placeholder is the last resort so a
    folder never stays bare.
    """

    embedded = cover_sources.current_cover(full)
    if embedded is not None:
        return embedded
    folder = full.parent
    for sibling in album_covers.iter_audio_files(folder):
        if sibling == full:
            continue
        candidate = cover_sources.current_cover(sibling)
        if candidate is not None:
            return candidate
    remote = cover_sources.best_cover(
        song, current=None, preference=options.artwork_source
    )
    if remote is not None:
        return remote
    return cover_sources.default_cover()


def _ensure_album_cover(
    full: Path, song: dict[str, Any], *, options: UpgradeOptions
) -> Optional[_AlbumCover]:
    """Write the folder's cover file when it has none; ``None`` otherwise."""

    folder = full.parent
    if album_covers.has_cover(folder):
        return None
    candidate = _folder_cover_bytes(full, song, options)
    if candidate is None:
        return None
    target = album_covers.write_cover(folder, candidate.data)
    if target is None:
        return None
    return _AlbumCover(
        path=target, px=candidate.width, source=candidate.source
    )


def _pick_lyrics(
    song: dict[str, Any],
    full: Path,
    *,
    deps: UpgradeDeps,
    options: UpgradeOptions,
) -> Optional[lyrics_mod.Lyrics]:
    """Lyrics for a track that has none, or ``None`` to leave it be."""

    if CATEGORY_LYRICS not in options.categories:
        return None
    settings = deps.settings()
    synced_only = bool(settings.get('lyrics_synced_only'))
    if has_lyrics(full, synced_only=synced_only):
        return None
    providers = list(settings.get('lyrics_providers') or [])
    if not providers:
        return None
    found = lyrics_mod.fetch(
        song, providers, deps.lyrics_cache, synced_only=synced_only
    )
    if found is None or not found.usable(synced_only):
        return None
    return found


def _publish_staged_lrc(source: Path, destination: Path) -> None:
    """Publish on the destination filesystem, keeping source until verified.

    Audio and centralized lyrics may be different Docker bind mounts;
    os.replace(source, destination) would then raise EXDEV.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent,
            prefix='.downtify-upgrade-lrc-',
            suffix='.tmp',
            delete=False,
        ) as output:
            temporary = Path(output.name)
            with source.open('rb') as incoming:
                shutil.copyfileobj(incoming, output)
            shutil.copymode(source, temporary)
            output.flush()
            os.fsync(output.fileno())
        if temporary.read_bytes() != source.read_bytes():
            raise OSError('Staged lyrics copy failed verification')
        os.replace(str(temporary), str(destination))
        source.unlink()
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _write_upgrade(
    full: Path,
    song: dict[str, Any],
    *,
    artwork: _Artwork,
    new_lyrics: Optional[lyrics_mod.Lyrics],
    write_tags: bool,
    embed_synced: bool = False,
) -> Optional[str]:
    """Rewrite *full* through a verified working copy; error text or ``None``."""

    try:
        stage = _stage(full)
    except OSError as exc:
        if exc.errno == errno.EROFS:
            return _READ_ONLY_DETAIL
        return f'Could not stage a copy: {exc}'

    try:
        if write_tags:
            # The existing cover is written back when nothing better was
            # found, so a metadata-only pass never strips artwork.
            keep = cover_sources.current_cover(full)
            embed_metadata(
                stage.staged,
                song,
                download_cover=True,
                cover_bytes=artwork.data
                or (keep.data if keep is not None else None),
            )
        if new_lyrics is not None:
            embed_lyrics(
                stage.staged,
                new_lyrics,
                sidecar=stage.staged.with_suffix('.lrc'),
                embed_synced=embed_synced,
            )
    except Exception as exc:
        _discard(stage)
        logger.opt(exception=True).warning(
            'Library upgrade failed for {}', full.name
        )
        return str(exc)[:200]

    staged_lrc = stage.staged.with_suffix('.lrc')
    if not _commit(stage):
        staged_lrc.unlink(missing_ok=True)
        return 'The rewritten file did not verify; kept the original'
    if artwork.data:
        # The album folder's cover.jpg follows the bigger cover.
        library_album_covers.follow_song_cover(full.parent, artwork.data)
    if new_lyrics is not None and staged_lrc.exists():
        dest_lrc = lyrics_mod.lrc_path_for(full)
        dest_lrc.parent.mkdir(parents=True, exist_ok=True)
        _publish_staged_lrc(staged_lrc, dest_lrc)
        beside = full.with_suffix('.lrc')
        if dest_lrc != beside:
            beside.unlink(missing_ok=True)
    return None


def _outcome_detail(
    changed: list[str],
    artwork: _Artwork,
    metadata_detail: str = '',
    album_cover_detail: str = '',
) -> str:

    parts: list[str] = []
    for name in changed:
        if name == CATEGORY_ARTWORK and artwork.px:
            parts.append(f'artwork {artwork.px}px ({artwork.source})')
        elif name == CATEGORY_METADATA and metadata_detail:
            parts.append(metadata_detail)
        elif name == CATEGORY_ALBUM_COVER and album_cover_detail:
            parts.append(album_cover_detail)
        else:
            parts.append(name)
    return ', '.join(parts)


def _write_staged(
    full: Path, write: Callable[[Path], bool], failure: str
) -> Optional[str]:
    """Run *write* (one tag writer, true when it wrote) on a verified
    working copy of *full*: only that tag changes. Error text (*failure*
    when the writer didn't write) or ``None``."""

    try:
        stage = _stage(full)
    except OSError as exc:
        if exc.errno == errno.EROFS:
            return _READ_ONLY_DETAIL
        return f'Could not stage a copy: {exc}'
    if not write(stage.staged):
        _discard(stage)
        return failure
    if not _commit(stage):
        return 'The rewritten file did not verify; kept the original'
    return None


def _write_isrc(full: Path, code: str) -> Optional[str]:
    """Add *code* as *full*'s ISRC through a verified working copy (only
    that tag changes); error text or ``None``."""

    return _write_staged(
        full,
        lambda staged: isrc_mod.write(staged, code),
        'Could not write the ISRC tag',
    )


def _add_isrc(
    stored_path: str,
    full: Path,
    song: dict[str, Any],
    *,
    deps: 'UpgradeDeps',
    ctx: LibraryContext,
    lookup_only: bool,
    stage_now: Callable[[str], None],
) -> UpgradeOutcome:
    """The ISRC run for one track: confident or nothing.

    The same rules as for a new download (:func:`downtify.metadata.isrc.for_song`:
    same first artist and title, length within 3 s, every match agreeing).
    An unmatched file is left exactly as it is. *lookup_only* writes
    nothing and doesn't mark the track as checked, so the real run looks
    it up again.
    """

    if isrc_mod.read(full):
        return UpgradeOutcome(JOB_SKIPPED, 'Already has an ISRC')
    stage_now('isrc')
    code = isrc_mod.lookup(song) or ''
    if lookup_only:
        if code:
            return UpgradeOutcome(
                JOB_DONE, f'Would add ISRC {code}', checked=False
            )
        return UpgradeOutcome(
            JOB_SKIPPED,
            'No ISRC found for sure; would be left as it is',
            checked=False,
        )
    if not code:
        return UpgradeOutcome(
            JOB_SKIPPED, 'No ISRC found for sure; left as it is'
        )
    return _apply_isrc(
        stored_path,
        full,
        code,
        deps=deps,
        ctx=ctx,
        stage_now=stage_now,
        category=CATEGORY_ISRC,
        detail=f'ISRC {code}',
    )


def _apply_isrc(
    stored_path: str,
    full: Path,
    code: str,
    *,
    deps: 'UpgradeDeps',
    ctx: LibraryContext,
    stage_now: Callable[[str], None],
    category: str,
    detail: str,
) -> UpgradeOutcome:
    """Write *code* as *full*'s ISRC and let the library follow it."""

    return _apply_tag(
        stored_path,
        full,
        lambda: _write_isrc(full, code),
        deps=deps,
        ctx=ctx,
        stage_now=stage_now,
        category=category,
        detail=detail,
    )


def _apply_tag(
    stored_path: str,
    full: Path,
    write: Callable[[], Optional[str]],
    *,
    deps: 'UpgradeDeps',
    ctx: LibraryContext,
    stage_now: Callable[[str], None],
    category: str,
    detail: str,
) -> UpgradeOutcome:
    """Rewrite *full* with *write* (error text or ``None``, see
    :func:`_write_staged`) and let the library follow the file."""

    stage_now('writing')
    try:
        old_key = file_content_key(full) or ''
    except Exception:
        old_key = ''
    error = write()
    if error == _READ_ONLY_DETAIL:
        return UpgradeOutcome(JOB_SKIPPED, error, checked=False)
    if error:
        return UpgradeOutcome(JOB_FAILED, error)
    # A tag changes the file's size, so its content key moves: owners,
    # likes and the rest follow it, as after any other upgrade.
    if old_key and deps.rekey_owners is not None:
        try:
            new_key = file_content_key(full) or ''
            if new_key:
                deps.rekey_owners(old_key, new_key, stored_path)
        except Exception:
            logger.opt(exception=True).debug(
                'Library upgrade: could not rekey owners for {}',
                stored_path,
            )
    if ctx.metadata_cache is not None:
        try:
            ctx.metadata_cache.refresh(stored_path, full)
        except Exception:
            logger.debug('Library upgrade: metadata cache refresh failed')
    return UpgradeOutcome(JOB_DONE, detail, changed=[category])


def _measured_gain(
    stored_path: str, full: Path, deps: 'UpgradeDeps'
) -> Optional[replaygain_mod.TrackGain]:
    """*full*'s loudness: the player's measurement when it is of these
    very bytes (same size, modification time, inode and algorithm),
    otherwise a fresh one. ``None`` for a silent file; ``ValueError``
    when it can't be measured."""

    profile = None
    if deps.loudness_info is not None:
        try:
            profile = deps.loudness_info(stored_path, full)
        except Exception:
            logger.debug('Library upgrade: no stored loudness for {}', full)
    if profile is None:
        before = loudness_mod.file_signature(full)
        profile = loudness_mod.measure_loudness(full)
        if loudness_mod.file_signature(full) != before:
            raise ValueError('The file changed while it was measured')
    return replaygain_mod.from_profile(profile)


def _add_replaygain(
    stored_path: str,
    full: Path,
    *,
    deps: 'UpgradeDeps',
    ctx: LibraryContext,
    stage_now: Callable[[str], None],
) -> UpgradeOutcome:
    """The ReplayGain run for one track: measure it and add its track
    gain (:mod:`downtify.tagging.replaygain`). A file that already has one, or
    is silent, is left exactly as it is."""

    if not replaygain_mod.supported(full):
        return UpgradeOutcome(
            JOB_SKIPPED, 'ReplayGain tags are not written to this format'
        )
    if replaygain_mod.has_track_gain(full):
        return UpgradeOutcome(JOB_SKIPPED, 'Already has ReplayGain tags')
    stage_now('measuring')
    try:
        gain = _measured_gain(stored_path, full, deps)
    except (OSError, ValueError) as exc:
        return UpgradeOutcome(
            JOB_FAILED, f'Could not measure the loudness: {exc}'[:200]
        )
    if gain is None:
        return UpgradeOutcome(
            JOB_SKIPPED, 'Silent; no ReplayGain tags written'
        )
    return _apply_tag(
        stored_path,
        full,
        lambda: _write_staged(
            full,
            lambda staged: replaygain_mod.write(staged, gain),
            'Could not write the ReplayGain tags',
        ),
        deps=deps,
        ctx=ctx,
        stage_now=stage_now,
        category=CATEGORY_REPLAYGAIN,
        detail=(
            f'{gain.integrated_lufs:.1f} LUFS; ReplayGain '
            f'{replaygain_mod.format_gain(gain.gain_db)}'
        ),
    )


def _acoustid_ready(deps: 'UpgradeDeps') -> tuple[str, str]:
    """``(key, '')`` when AcoustID may be asked, else ``('', why not)``."""

    if not bool((deps.settings() or {}).get('acoustid_enabled')):
        return '', 'AcoustID is turned off in Settings'
    key = deps.acoustid_key() if deps.acoustid_key is not None else ''
    if not key:
        return '', 'No AcoustID API key in Settings'
    if not acoustid_mod.fingerprinter():
        return '', 'fpcalc (Chromaprint) is not installed'
    return key, ''


def _by_sound(
    stored_path: str,
    full: Path,
    song: dict[str, Any],
    *,
    deps: 'UpgradeDeps',
    ctx: LibraryContext,
    lookup_only: bool,
    stage_now: Callable[[str], None],
) -> UpgradeOutcome:
    """The AcoustID run for one track: identify it by its sound and add
    its ISRC only when AcoustID confirms the tags' own song beyond doubt
    (:func:`downtify.metadata.acoustid.identify`). Nothing else is ever written -
    no MusicBrainz IDs - and every other file is left exactly as it is.
    *lookup_only* writes nothing and marks nothing as checked."""

    if isrc_mod.read(full):
        return UpgradeOutcome(JOB_SKIPPED, 'Already has an ISRC')
    key, why_not = _acoustid_ready(deps)
    if why_not:
        return UpgradeOutcome(JOB_SKIPPED, why_not, checked=False)
    stage_now('fingerprint')
    try:
        found = acoustid_mod.identify(full, song, key)
    except acoustid_mod.InvalidKey:
        return UpgradeOutcome(
            JOB_FAILED, 'AcoustID refused the API key', checked=False
        )
    except acoustid_mod.AcoustIDError as exc:
        return UpgradeOutcome(JOB_FAILED, str(exc), checked=False)
    would = 'would be ' if lookup_only else ''
    named = ' - '.join(part for part in (found.artist, found.title) if part)
    percent = f'{round(found.score * 100)}%'
    if found.verdict == 'unknown':
        outcome = UpgradeOutcome(
            JOB_SKIPPED, f'No sure match by sound; {would}left as it is'
        )
    elif found.verdict == 'different':
        outcome = UpgradeOutcome(
            JOB_SKIPPED,
            f'Sounds like {named} ({percent}), not what the tags say; '
            f'{would}left as it is',
        )
    elif not found.isrc:
        outcome = UpgradeOutcome(
            JOB_SKIPPED,
            f'Confirmed by sound ({percent}), but no single ISRC; '
            f'{would}left as it is',
        )
    elif lookup_only:
        outcome = UpgradeOutcome(
            JOB_DONE,
            f'Confirmed by sound ({percent}); would add ISRC {found.isrc}',
        )
    else:
        return _apply_isrc(
            stored_path,
            full,
            found.isrc,
            deps=deps,
            ctx=ctx,
            stage_now=stage_now,
            category=CATEGORY_ACOUSTID,
            detail=f'Confirmed by sound ({percent}); ISRC {found.isrc}',
        )
    if lookup_only:
        outcome.checked = False
    return outcome


#: Categories whose work rewrites the audio file. ``album_cover`` and
#: ``lyrics`` don't: the first writes a sidecar image, the second an
#: ``.lrc``/embedded lyric, and neither needs the tags rewritten.
_AUDIO_CATEGORIES = frozenset({CATEGORY_ARTWORK, CATEGORY_METADATA})


def _match_song(
    entry: dict[str, Any], spotify_id: str, options: UpgradeOptions
) -> tuple[dict[str, Any], Optional[dict[str, Any]], bool]:
    """The song to write, its remote metadata, and whether the album fell
    back to the title (no source knew one)."""

    song = _song_from_tags(entry)
    if spotify_id:
        song['song_id'] = spotify_id
    remote: Optional[dict[str, Any]] = None
    if CATEGORY_METADATA in options.categories:
        remote = _resolve_remote_metadata(song, spotify_id)
        if remote:
            if (
                options.metadata_mode == METADATA_MODE_FILL
                and not _is_blank_or_placeholder(entry.get('genre'))
            ):
                remote = {**remote, 'genre': song.get('genre', '')}
            song = _merge_remote(song, remote)

    # No source knew an album: a single's album is its own title, so the
    # tag is never left empty (or a placeholder) after an upgrade.
    fell_back = False
    if CATEGORY_METADATA in options.categories and _is_blank_or_placeholder(
        song.get('album_name')
    ):
        title = str(song.get('name') or '').strip()
        if title:
            song['album_name'] = title
            fell_back = True
    return song, remote, fell_back


def _metadata_change(
    entry: dict[str, Any],
    remote: Optional[dict[str, Any]],
    song: dict[str, Any],
    album_fell_back: bool,
    options: UpgradeOptions,
) -> tuple[bool, str]:
    """Whether the metadata category changes anything, and how to say it."""

    if CATEGORY_METADATA not in options.categories:
        return False, ''
    from_title = (
        f'metadata: album "" → "{song.get("album_name")}" (from title)'
    )
    if options.metadata_mode == METADATA_MODE_VERIFY and remote:
        corrections = _metadata_corrections(entry, remote)
        if corrections:
            return True, 'metadata: ' + ', '.join(corrections)
    elif remote or album_fell_back:
        gaps = _metadata_gaps(entry)
        filled = any(
            local_key in gaps
            and not _is_blank_or_placeholder(song.get(remote_key))
            and bool(song.get(remote_key))
            for local_key, remote_key in _VERIFY_FIELDS
        )
        if filled:
            return True, from_title if (album_fell_back and not remote) else ''
    # In verify mode a remote hit that says nothing about the album still
    # leaves the title fallback to write.
    if album_fell_back:
        return True, from_title
    return False, ''


def upgrade_track(
    stored_path: str,
    *,
    deps: UpgradeDeps,
    options: UpgradeOptions,
    on_stage: Optional[Callable[[str], None]] = None,
) -> UpgradeOutcome:
    """Apply the requested categories to one library track."""

    def stage_now(name: str) -> None:
        if on_stage:
            on_stage(name)

    ctx = deps.context()
    found = _library_entry(stored_path, ctx)
    if found is None:
        return UpgradeOutcome(JOB_SKIPPED, 'File is no longer in the library')
    full, entry = found
    if _read_only_filesystem(full):
        return UpgradeOutcome(JOB_SKIPPED, _READ_ONLY_DETAIL, checked=False)
    if CATEGORY_REPLAYGAIN in options.categories:
        # Only the sound matters: no song to match.
        return _add_replaygain(
            stored_path, full, deps=deps, ctx=ctx, stage_now=stage_now
        )
    return _apply_track(
        full,
        entry,
        stored_path,
        ctx,
        deps=deps,
        options=options,
        stage_now=stage_now,
    )


def _apply_track(
    full: Path,
    entry: dict[str, Any],
    stored_path: str,
    ctx: LibraryContext,
    *,
    deps: UpgradeDeps,
    options: UpgradeOptions,
    stage_now: Callable[[str], None],
) -> UpgradeOutcome:
    spotify_id = (
        deps.spotify_id_for(stored_path) or ''
        if deps.spotify_id_for is not None
        else ''
    )
    stage_now('matching')
    song, remote, album_fell_back = _match_song(entry, spotify_id, options)
    if CATEGORY_ACOUSTID in options.categories:
        return _by_sound(
            stored_path,
            full,
            song,
            deps=deps,
            ctx=ctx,
            lookup_only=ACOUSTID_LOOKUP_ONLY in options.categories,
            stage_now=stage_now,
        )
    if CATEGORY_ISRC in options.categories:
        return _add_isrc(
            stored_path,
            full,
            song,
            deps=deps,
            ctx=ctx,
            lookup_only=ISRC_LOOKUP_ONLY in options.categories,
            stage_now=stage_now,
        )

    stage_now('artwork')
    artwork = _pick_artwork(song, full, entry, options=options)
    stage_now('lyrics')
    new_lyrics = _pick_lyrics(song, full, deps=deps, options=options)

    want_album_cover = (
        CATEGORY_ALBUM_COVER in options.categories
        and album_cover_gap(full, ctx)
    )

    changed: list[str] = []
    if artwork.data is not None:
        changed.append(CATEGORY_ARTWORK)
    metadata_changed, metadata_detail = _metadata_change(
        entry, remote, song, album_fell_back, options
    )
    if metadata_changed:
        changed.append(CATEGORY_METADATA)
    if not changed and new_lyrics is None and not want_album_cover:
        return UpgradeOutcome(
            JOB_SKIPPED,
            'Already up to date',
            artwork_px=artwork.px,
            artwork_source=artwork.source,
        )

    try:
        old_key = file_content_key(full) or ''
    except Exception:
        old_key = ''
    if _AUDIO_CATEGORIES.intersection(changed) or new_lyrics is not None:
        stage_now('writing')
        error = _write_upgrade(
            full,
            song,
            artwork=artwork,
            new_lyrics=new_lyrics,
            write_tags=bool(_AUDIO_CATEGORIES.intersection(changed)),
            embed_synced=bool(deps.settings().get('lyrics_synced_only')),
        )
        if error == _READ_ONLY_DETAIL:
            return UpgradeOutcome(JOB_SKIPPED, error, checked=False)
        if error:
            return UpgradeOutcome(JOB_FAILED, error)
    if old_key and deps.rekey_owners is not None:
        try:
            new_key = file_content_key(full) or ''
            if new_key:
                deps.rekey_owners(old_key, new_key, stored_path)
        except Exception:
            logger.opt(exception=True).debug(
                'Library upgrade: could not rekey owners for {}',
                stored_path,
            )

    cover_detail = ''
    cover: Optional[_AlbumCover] = None
    if want_album_cover:
        stage_now('album_cover')
        cover = _ensure_album_cover(full, song, options=options)
        if cover is not None:
            changed.append(CATEGORY_ALBUM_COVER)
            cover_detail = f'album cover {cover.px}px ({cover.source})'

    if new_lyrics is not None:
        changed.append(CATEGORY_LYRICS)
    if ctx.metadata_cache is not None:
        try:
            ctx.metadata_cache.refresh(stored_path, full)
        except Exception:
            logger.debug('Library upgrade: metadata cache refresh failed')

    return UpgradeOutcome(
        JOB_DONE,
        _outcome_detail(changed, artwork, metadata_detail, cover_detail),
        changed=changed,
        artwork_px=max(artwork.px, cover.px if cover else 0),
        artwork_source=artwork.source or (cover.source if cover else ''),
    )


# ── Scan + queue runner ───────────────────────────────────────────────
class LibraryUpgradeRunner:
    """Owns the scan and the worker thread that drains the queue."""

    def __init__(self, db: LibraryUpgradeDB, deps: UpgradeDeps) -> None:
        self.db = db
        self.deps = deps
        self._lock = threading.Lock()
        self._worker: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._cancelled = False
        self._scanned = 0
        self._scan_total = 0
        self._last_publish = 0.0
        self._finalization_error = ''
        #: ``(run id, why)`` when that run's scan crashed (it is then
        #: cancelled): the notifications say "failed", not "stopped".
        self._scan_error: Optional[tuple[int, str]] = None

    # -- helpers --
    def _publish(
        self,
        extra: Optional[dict[str, Any]] = None,
        *,
        throttle: bool = False,
    ) -> None:
        """Broadcast progress, at most once a second while grinding."""

        if self.deps.publish is None:
            return
        now = time.monotonic()
        if throttle and now - self._last_publish < _PUBLISH_INTERVAL_SECONDS:
            return
        self._last_publish = now
        try:
            self.deps.publish(self.status(extra))
        except Exception:
            logger.debug('Library upgrade: progress broadcast failed')

    def status(self, extra: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        run = self.db.latest_run()
        if run is None:
            return {'state': 'idle', 'run': None, 'counts': {}, 'scan': {}}
        counts = self.db.counts(int(run['id']))
        payload: dict[str, Any] = {
            'state': run['state'],
            'run': run,
            'counts': counts,
            # How the lyrics part went: added, none found, failed.
            'lyrics': lyrics_outcome(self.db, int(run['id'])),
            # Carried by every progress message, not only the initial
            # GET, so a client that only ever sees WebSocket updates
            # still knows what the scan found.
            'summary': self._summary_for(run),
            'scan': {
                'scanned': self._scanned,
                'total': self._scan_total,
            },
        }
        if extra:
            payload.update(extra)
        if self._finalization_error:
            payload['finalization_error'] = self._finalization_error
        if self._scan_error and self._scan_error[0] == int(run['id']):
            payload['scan_error'] = self._scan_error[1]
        if self.deps.audio_replacement is not None:
            payload['replacements'] = (
                self.deps.audio_replacement.store.summary(int(run['id']))
            )
        return payload

    def busy(self) -> bool:
        worker = self._worker
        return worker is not None and worker.is_alive()

    # -- scanning --
    def start_scan(self, options: UpgradeOptions) -> dict[str, Any]:
        with self._lock:
            if self.busy():
                raise RuntimeError('A library upgrade is already running')
            if (
                options.replace_audio_deemix
                and self.deps.audio_replacement is None
            ):
                raise RuntimeError('Deemix replacement is unavailable')
            run_id = self.db.create_run(list(CATEGORIES), options.as_dict())
            self._cancelled = False
            self._stop.clear()
            self._scanned = 0
            self._scan_total = 0
            self._worker = threading.Thread(
                target=self._scan,
                args=(run_id, options),
                name='downtify-upgrade-scan',
                daemon=True,
            )
            self._worker.start()
        return self.status()

    def _scan(  # noqa: PLR0914
        self, run_id: int, options: UpgradeOptions
    ) -> None:
        try:
            ctx = self.deps.context()
            entries = (
                list_library_entries(ctx, fold_extra=False)
                if options.replace_audio_deemix
                else list_library_entries(ctx)
            )
            if options.replace_audio_deemix:
                entries = [
                    e
                    for e in entries
                    if not str(e['file']).startswith(('ext/', 'slskd/'))
                ]
            if options.files:
                wanted_files = set(options.files)
                entries = [e for e in entries if e['file'] in wanted_files]
            self._scan_total = len(entries)
            synced_only = bool(self.deps.settings().get('lyrics_synced_only'))
            checks = self.db.checks_for([str(e['file']) for e in entries])
            jobs: list[dict[str, Any]] = []
            checked: list[tuple[str, list[str]]] = []
            total_bytes = 0
            # Tracks not even read (all checked recently), tracks with
            # some categories skipped from memory, and tracks missing
            # lyrics that only have plain ones.
            tally = {'skipped': 0, 'partial': 0, 'plain_only': 0}
            wanted_categories = [
                name for name in CATEGORIES if name in options.categories
            ]
            # Folder covers are per album, not per track: the first track
            # of a folder queues the work, the rest of the folder doesn't.
            cover_folders: set[str] = set()
            for index, entry in enumerate(entries, start=1):
                if self._stop.is_set():
                    self.db.set_state(run_id, STATE_CANCELLED)
                    self._publish()
                    return
                stored = str(entry['file'])
                total_bytes += int(entry.get('size') or 0)
                self._scanned = index
                self._publish(throttle=True)
                if options.replace_audio_deemix:
                    jobs.append({
                        'file': stored,
                        'categories': ['audio'],
                        'size': int(entry.get('size') or 0),
                        'title': str(entry.get('title') or ''),
                        'artist': str(entry.get('artist') or ''),
                    })
                    continue
                if CATEGORY_ISRC in options.categories:
                    jobs.extend(self._isrc_jobs(entry, checks, options, tally))
                    continue
                if CATEGORY_ACOUSTID in options.categories:
                    jobs.extend(
                        self._isrc_jobs(
                            entry,
                            checks,
                            options,
                            tally,
                            category=CATEGORY_ACOUSTID,
                        )
                    )
                    continue
                if CATEGORY_REPLAYGAIN in options.categories:
                    jobs.extend(
                        self._replaygain_jobs(
                            entry, ctx, checks, options, tally, checked
                        )
                    )
                    continue
                due = self._categories_due(
                    checks.get(stored) or {},
                    options.recheck_days,
                    options=options,
                    synced_only=synced_only,
                )
                if not due:
                    # Every category was looked at recently: don't even
                    # read the file.
                    tally['skipped'] += 1
                    continue
                if any(name not in due for name in wanted_categories):
                    # Some categories were skipped from memory while the
                    # rest of this track is still looked at below.
                    tally['partial'] += 1
                full = resolve_track(stored, ctx)
                if full is None:
                    continue
                behind = set(
                    track_findings(
                        entry,
                        full,
                        artwork_min_px=options.artwork_min_px,
                        synced_only=synced_only,
                    )
                )
                if CATEGORY_ALBUM_COVER in due and _album_cover_pending(
                    full, ctx, cover_folders
                ):
                    behind.add(CATEGORY_ALBUM_COVER)
                found = [name for name in CATEGORIES if name in due & behind]
                # Looking and finding nothing counts as a check, so the
                # next scan doesn't read this file again for those.
                clean = sorted(due - behind)
                if (
                    options.metadata_mode == METADATA_MODE_VERIFY
                    and CATEGORY_METADATA in due
                    and CATEGORY_METADATA not in found
                ):
                    # A wrong tag looks exactly like a right one on disk;
                    # only the remote comparison in the run can tell them
                    # apart. The run records the check afterwards, so it
                    # is not booked 'clean' here.
                    found.append(CATEGORY_METADATA)
                    clean = [
                        name for name in clean if name != CATEGORY_METADATA
                    ]
                if clean:
                    checked.append((
                        stored,
                        _check_keys(clean, options, synced_only=synced_only),
                    ))
                if (
                    synced_only
                    and CATEGORY_LYRICS in found
                    and read_track_lyrics(full, raw=True).get('plain')
                ):
                    tally['plain_only'] += 1
                if found:
                    jobs.append({
                        'file': stored,
                        'categories': found,
                        'size': int(entry.get('size') or 0),
                        'title': str(entry.get('title') or ''),
                        'artist': str(entry.get('artist') or ''),
                    })
            self.db.record_checks(checked, app_version=self.deps.version)
            self.db.add_jobs(run_id, jobs)
            self.db.set_totals(run_id, len(entries), total_bytes)
            self.db.set_summary(
                run_id,
                _summarize(
                    jobs,
                    tally['skipped'],
                    tally['plain_only'],
                    tally['partial'],
                ),
            )
            self.db.set_state(run_id, STATE_READY)
            if options.start_after_scan and jobs and not queue_pause.paused:
                # "Scan, then upgrade": the chosen categories, at once.
                self.db.set_categories(run_id, list(options.categories))
                self._begin(run_id, options)
                return
        except Exception as exc:
            logger.opt(exception=True).error('Library upgrade scan failed')
            self._scan_error = (run_id, str(exc)[:200] or type(exc).__name__)
            self.db.set_state(run_id, STATE_CANCELLED)
        self._publish()

    def _isrc_jobs(
        self,
        entry: dict[str, Any],
        checks: dict[str, Any],
        options: UpgradeOptions,
        tally: dict[str, int],
        category: str = CATEGORY_ISRC,
    ) -> list[dict[str, Any]]:
        """An ISRC (or AcoustID) scan's job for *entry* (none or one).
        Only the tag the listing already read: no file is opened, nothing
        else looked for."""

        if isrc_mod.normalize(entry.get('isrc')):
            return []
        stored = str(entry['file'])
        if check_is_fresh(
            (checks.get(stored) or {}).get(category),
            app_version=self.deps.version,
            max_age_days=options.recheck_days,
        ):
            # Looked up recently and nothing sure was found.
            tally['skipped'] += 1
            return []
        return [
            {
                'file': stored,
                'categories': [category],
                'size': int(entry.get('size') or 0),
                'title': str(entry.get('title') or ''),
                'artist': str(entry.get('artist') or ''),
            }
        ]

    def _replaygain_jobs(
        self,
        entry: dict[str, Any],
        ctx: LibraryContext,
        checks: dict[str, Any],
        options: UpgradeOptions,
        tally: dict[str, int],
        checked: list[tuple[str, list[str]]],
    ) -> list[dict[str, Any]]:
        """A ReplayGain scan's job for *entry* (none or one): a file in a
        format the tags go into, without a track gain. Only its tags are
        read; the measuring waits for the run."""

        stored = str(entry['file'])
        if check_is_fresh(
            (checks.get(stored) or {}).get(CATEGORY_REPLAYGAIN),
            app_version=self.deps.version,
            max_age_days=options.recheck_days,
        ):
            # Found tagged, or silent, recently: not even read.
            tally['skipped'] += 1
            return []
        full = resolve_track(stored, ctx)
        if full is None or not replaygain_mod.supported(full):
            return []
        if replaygain_mod.has_track_gain(full):
            # Looking and finding it tagged is a check like any other.
            checked.append((stored, [CATEGORY_REPLAYGAIN]))
            return []
        return [
            {
                'file': stored,
                'categories': [CATEGORY_REPLAYGAIN],
                'size': int(entry.get('size') or 0),
                'title': str(entry.get('title') or ''),
                'artist': str(entry.get('artist') or ''),
            }
        ]

    def _categories_due(
        self,
        track_checks: dict[str, Any],
        recheck_days: int,
        *,
        options: UpgradeOptions,
        synced_only: bool = False,
    ) -> set[str]:
        """Categories this track hasn't had looked at recently.

        Kept per category: repairing a track's artwork says nothing
        about whether anyone ever went looking for its lyrics, so a
        later run for another category must still consider it. Only the
        categories this scan asked for count, and the check key carries
        the options that change what was looked for.
        """

        wanted = set(options.categories)
        return {
            name
            for name in CATEGORIES
            if name in wanted
            and not check_is_fresh(
                track_checks.get(
                    check_key(
                        name,
                        synced_only,
                        artwork_min_px=options.artwork_min_px,
                        artwork_source=options.artwork_source,
                        metadata_mode=options.metadata_mode,
                    )
                ),
                app_version=self.deps.version,
                max_age_days=recheck_days,
            )
        }

    @staticmethod
    def _summary_for(run: dict[str, Any]) -> dict[str, Any]:
        stored = run.get('summary') or {}
        return {
            'categories': stored.get('categories') or {},
            'category_bytes': stored.get('category_bytes') or {},
            'tracks': int(stored.get('tracks') or 0),
            'recently_checked': int(stored.get('recently_checked') or 0),
            'partially_checked': int(stored.get('partially_checked') or 0),
            'plain_lyrics_only': int(stored.get('plain_lyrics_only') or 0),
            'library_tracks': int(run['total_tracks'] or 0),
            'library_bytes': int(run['total_bytes'] or 0),
        }

    def scan_summary(self) -> dict[str, Any]:
        """Per-category counts for the finished scan of the latest run."""

        run = self.db.latest_run()
        if run is None:
            return {'categories': {}, 'category_bytes': {}, 'tracks': 0}
        return self._summary_for(run)

    # -- running --
    def start(self, categories: tuple[str, ...]) -> dict[str, Any]:
        if queue_pause.paused:
            raise RuntimeError('Resume the global queue before upgrading')
        with self._lock:
            if self.busy():
                raise RuntimeError('A library upgrade is already running')
            run = self.db.latest_run()
            if run is None or run['state'] not in {
                STATE_READY,
                STATE_PAUSED,
            }:
                raise RuntimeError('Scan the library before upgrading it')
            run_id = int(run['id'])
            scanned = options_from(run['options'])
            if (
                ISRC_LOOKUP_ONLY in scanned.categories
                and CATEGORY_ISRC in categories
            ):
                # A "look up only" scan never turns into a writing run.
                categories = (CATEGORY_ISRC, ISRC_LOOKUP_ONLY)
            if (
                ACOUSTID_LOOKUP_ONLY in scanned.categories
                and CATEGORY_ACOUSTID in categories
            ):
                categories = (CATEGORY_ACOUSTID, ACOUSTID_LOOKUP_ONLY)
            # Remembered so a resume after a restart runs the same
            # categories the user picked, not everything the scan found.
            self.db.set_categories(run_id, list(categories))
            options = replace(scanned, categories=categories)
            self._begin(run_id, options)
        return self.status()

    def _begin(self, run_id: int, options: UpgradeOptions) -> None:
        self._cancelled = False
        self._finalization_error = ''
        self._stop.clear()
        self.db.requeue_running(run_id)
        self.db.set_state(run_id, STATE_RUNNING)
        self._worker = threading.Thread(
            target=self._run,
            args=(run_id, options),
            name='downtify-upgrade',
            daemon=True,
        )
        self._worker.start()

    def _run(self, run_id: int, options: UpgradeOptions) -> None:
        wanted = set(options.categories)
        while not self._stop.is_set():
            job = self.db.take_next(run_id)
            if job is None:
                if options.replace_audio_deemix and 'audio' in wanted:
                    try:
                        completed = self.deps.audio_replacement.finalize(
                            run_id, self._stop.is_set
                        )
                        for receipt in completed or []:
                            detail = (
                                'Deemix imported; old copy removed'
                                if receipt['source_deleted']
                                else 'Deemix imported; original kept'
                            )
                            self.db.finish_job(
                                run_id,
                                receipt['old_file'],
                                JOB_DONE,
                                detail=detail,
                                changed=['audio'],
                            )
                    except Exception as exc:
                        self._finalization_error = str(exc)[:200]
                        self.db.set_state(
                            run_id,
                            STATE_CANCELLED
                            if self._cancelled
                            else STATE_PAUSED,
                        )
                        break
                self.db.set_state(run_id, STATE_DONE)
                break
            stored = str(job['file'])
            todo = [name for name in job['categories'] if name in wanted]
            if not todo:
                self.db.finish_job(
                    run_id, stored, JOB_SKIPPED, detail='Not selected'
                )
                continue
            self._process(run_id, stored, options, todo)
            self._publish(throttle=True)
        else:
            state = STATE_CANCELLED if self._cancelled else STATE_PAUSED
            self.db.requeue_running(run_id)
            self.db.set_state(run_id, state)
        self._publish()

    def _kept_by_hand(self, stored: str) -> bool:
        """Whether *stored*'s audio was replaced by hand: through
        Replace audio, or swapped on disk since Downtify wrote it (which
        is then remembered as such)."""

        hand = self.deps.hand_replaced
        if hand is not None and hand.protected(stored):
            return True
        sources = self.deps.download_sources
        if sources is None:
            return False
        try:
            full = resolve_track(stored, self.deps.context())
            if full is None or not sources.replaced_on_disk(stored, full):
                return False
            if hand is not None:
                hand.mark(stored, 'disk')
            sources.reject_file_source(stored)
        except Exception:
            logger.opt(exception=True).debug(
                'Hand-replaced check failed for {}', stored
            )
            return False
        return True

    def _process(
        self,
        run_id: int,
        stored: str,
        options: UpgradeOptions,
        todo: list[str],
    ) -> None:
        def on_stage(stage: str) -> None:
            self.db.set_stage(run_id, stored, stage)

        if 'audio' in todo and self._kept_by_hand(stored):
            # Audio an admin picked by hand isn't swapped for a match.
            todo = [name for name in todo if name != 'audio']
            if not todo:
                self.db.finish_job(
                    run_id,
                    stored,
                    JOB_SKIPPED,
                    detail='Audio replaced by hand; kept',
                )
                return

        try:
            if 'audio' in todo:
                if (
                    not options.replace_audio_deemix
                    or self.deps.audio_replacement is None
                ):
                    raise ValueError(
                        'Audio replacement was not enabled for this scan'
                    )
                outcome = self.deps.audio_replacement.prepare(
                    stored, options, run_id, on_stage
                )
            else:
                outcome = upgrade_track(
                    stored,
                    deps=self.deps,
                    options=UpgradeOptions(
                        # The look-up-only marker rides along: it is no
                        # job's category, so *todo* never has it.
                        categories=tuple(todo)
                        + tuple(
                            name
                            for name in options.categories
                            if name in _LOOKUP_ONLY
                        ),
                        artwork_min_px=options.artwork_min_px,
                        artwork_source=options.artwork_source,
                        recheck_days=options.recheck_days,
                        metadata_mode=options.metadata_mode,
                    ),
                    on_stage=on_stage,
                )
        except Exception as exc:
            logger.opt(exception=True).warning(
                'Library upgrade: {} failed', stored
            )
            outcome = UpgradeOutcome(JOB_FAILED, str(exc)[:200])

        self.db.finish_job(
            run_id,
            stored,
            outcome.status,
            detail=outcome.detail,
            changed=outcome.changed,
        )
        if outcome.status != JOB_FAILED and outcome.checked:
            # Only the categories this run actually looked at: the rest
            # stay due, so a later run for them still considers the
            # track.
            synced_only = bool(self.deps.settings().get('lyrics_synced_only'))
            self.db.record_check(
                stored,
                _check_keys(todo, options, synced_only=synced_only),
                app_version=self.deps.version,
                artwork_px=outcome.artwork_px,
                artwork_source=outcome.artwork_source,
            )

    def pause(self) -> dict[str, Any]:
        self._cancelled = False
        self._stop.set()
        return self.status()

    def cancel(self) -> dict[str, Any]:
        run = self.db.latest_run()
        self._cancelled = True
        self._stop.set()
        if run is not None and not self.busy():
            self.db.set_state(int(run['id']), STATE_CANCELLED)
        return self.status()

    def resume(self) -> dict[str, Any]:
        run = self.db.latest_run()
        if run is None or run['state'] != STATE_PAUSED:
            raise RuntimeError('Nothing to resume')
        return self.start(normalize_categories(run['categories']))

    def resume_after_restart(self) -> None:
        """Pick a run back up when the process died mid-upgrade."""

        run = self.db.latest_run()
        if run is None:
            return
        run_id = int(run['id'])
        if run['state'] == STATE_SCANNING:
            # A half-finished scan can't be trusted; drop it.
            self.db.delete_run_jobs(run_id)
            self.db.set_state(run_id, STATE_CANCELLED)
            return
        if run['state'] != STATE_RUNNING:
            return
        requeued = self.db.requeue_running(run_id)
        if queue_pause.paused:
            self.db.set_state(run_id, STATE_PAUSED)
            return
        options = replace(
            options_from(run['options']),
            categories=normalize_categories(run['categories']),
        )
        logger.info(
            'Library upgrade: resuming run {} ({} track(s) re-queued)',
            run_id,
            requeued,
        )
        with self._lock:
            self._begin(run_id, options)

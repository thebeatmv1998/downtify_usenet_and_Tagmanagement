"""HTTP routes added by the usenet fork.

Usenet cleanup and connection tests, the theme endpoint, album-merge and
library-cleanup tools, the tag editor, the duplicate finder, queue-wide
stop/skip, and full-discography downloads.
"""

from __future__ import annotations

import asyncio
import base64
import threading
from pathlib import Path
from typing import Any, Optional

from fastapi import (
    APIRouter,
    Body,
    Depends,
    HTTPException,
    Query,
    Request,
)
from loguru import logger

from downtify import (
    album_merge,
    discogs,
    download_control,
    duplicates,
    library_playlists,
    musicbrainz,
    tag_editor,
    usenet_provider,
)
from downtify.album_merge_progress import MergeProgress
from downtify.integrations import check as integration_check
from downtify.library.catalog import (
    list_library_entries,
    resolve_library_file,
)
from downtify.library.paths import slskd_dir_from_downloader
from downtify.library.paths_cache import invalidate_library_paths_cache
from downtify.library.reconcile import refresh_playlists_after_moves
from downtify.monitor.core import (
    ALL_RELEASE_TYPES,
    KIND_ARTIST,
    MonitoredPlaylist,
    PlaylistMonitorDB,
)
from downtify.services import batches as batch_jobs
from downtify.services import downloads as download_service
from downtify.services import settings as app_settings
from downtify.services import state as app_state
from downtify.services.state import state
from downtify.sources import providers
from downtify.usenet_provider import (
    SabnzbdClient as UsenetSabnzbdClient,
)
from downtify.usenet_provider import (
    clear_album_cache,
)
from downtify.web import deps
from downtify.web.routes.monitor import (
    _resolve_watch_target,
    _youtube_artist_for_name,
)
from downtify.web.routes.queue import _queue_job_visible

router = APIRouter(dependencies=[Depends(deps.library_only_guard)])

_merge_progress = MergeProgress()
_checks_running: set[int] = set()
_MAX_COVER_BYTES = 12 * 1024 * 1024


def _spotify_id_lookup() -> Optional[Any]:
    if state.track_index is None:
        return None
    index = state.track_index

    def _lookup(stored: str) -> str:
        return index.spotify_id_for_filename(stored) or ''

    return _lookup


def _merge_progress_callback(operation_id: str) -> Any:
    if not operation_id:
        return None
    try:
        _merge_progress.start(operation_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return lambda stage, completed, total: _merge_progress.update(
        operation_id, stage, completed, total
    )


async def _refresh_library_playlists_after_moves(
    affected: set[str],
    progress: Any,
    result: dict[str, Any],
) -> None:
    if not affected or state.playlist_catalog is None:
        return
    if progress:
        progress('playlists', 0, 0)
    await asyncio.to_thread(
        refresh_playlists_after_moves,
        affected,
        settings=state.settings,
        downloader=state.downloader,
        playlist_catalog=state.playlist_catalog,
        track_index=state.track_index,
        monitor_db=state.monitor_db,
        navidrome_index=state.navidrome_index,
        playlist_spotify_cache=state.playlist_spotify_cache,
        cover_cache=state.cover_cache,
        metadata_cache=state.metadata_cache,
    )
    result['playlists_refreshed'] = sorted(affected)


@router.get('/api/theme')
def get_theme_endpoint() -> dict[str, Any]:
    """The public theme: colours, font and admin-authored CSS.

    Deliberately readable without a session so the sign-in page and
    every other account use the same look. No secrets live here.
    """

    return app_settings.clean_theme(state.settings.get('theme'))


@router.post('/api/usenet/cleanup')
def cleanup_usenet_endpoint() -> dict[str, Any]:
    """Delete finished SABnzbd jobs and the album folders kept for reuse.

    SABnzbd history deletion removes the files of every entry it still
    knows. An album folder cached for the rest of a playlist can outlive
    its history entry, so the cache is cleared and those folders are
    removed from the configured complete directory immediately.
    """

    cfg = app_settings.effective_usenet_settings(state.settings)
    client = UsenetSabnzbdClient(cfg)
    if not client.configured():
        raise HTTPException(status_code=400, detail='usenet_not_configured')
    deleted = client.delete_all_history()
    complete_dir = Path(
        str((cfg.get('sabnzbd') or {}).get('complete_dir') or '/usenet')
    )
    albums = clear_album_cache(complete_dir=complete_dir, delete_folders=True)
    return {'deleted': deleted, 'albums': albums}


@router.post('/api/usenet/test')
async def test_usenet_endpoint(request: Request) -> dict[str, Any]:
    """Try a usenet configuration without saving it.

    Same shape as ``POST /api/slskd/test``, with the ``usenet`` settings
    object (indexers plus SABnzbd connection) as the body.
    """

    payload = await deps.json_object(request)
    saved = state.settings.get('usenet')
    cfg = app_settings.effective_usenet_settings({
        **state.settings,
        'usenet': payload or (saved if isinstance(saved, dict) else {}),
    })
    return await asyncio.to_thread(integration_check.check_usenet, cfg)


@router.get('/api/library/albums/merge/progress/{operation_id}')
async def library_albums_merge_progress(
    operation_id: str,
) -> dict[str, Any]:
    return _merge_progress.get(operation_id)


@router.post('/api/library/albums/merge/preview')
async def library_albums_merge_preview(
    operation_id: str = Query(default='', max_length=64),
) -> dict[str, Any]:
    """Albums the tag sources say belong together (writes nothing).

    A response the user confirms by posting back to
    ``/api/library/albums/merge``.
    """

    ctx = app_state.library_context()
    progress = _merge_progress_callback(operation_id)
    stats: dict[str, Any] = {
        'looked_up': 0,
        'resolved': 0,
        'tracks': 0,
        'groups': 0,
        'lookups': 0,
        'elapsed_ms': 0,
    }
    stats_lock = threading.Lock()

    def _counting_resolver(
        song: dict[str, Any], spotify_id: str
    ) -> Optional[dict[str, Any]]:
        with stats_lock:
            stats['looked_up'] += 1
        found = album_merge.default_resolver(song, spotify_id)
        if found and found.get('album_name'):
            with stats_lock:
                stats['resolved'] += 1
        return found

    def _detect() -> list[album_merge.MergePlan]:
        return album_merge.detect_split_albums(
            ctx,
            spotify_id_for=_spotify_id_lookup(),
            resolver=_counting_resolver,
            stats=stats,
            on_progress=progress,
        )

    try:
        plans = await asyncio.to_thread(_detect)
    except Exception:
        _merge_progress.finish(operation_id, failed=True)
        raise
    _merge_progress.finish(operation_id)
    return {
        'candidates': [plan.to_dict() for plan in plans],
        'looked_up': stats.get('looked_up', 0),
        'resolved': stats.get('resolved', 0),
        'tracks': stats.get('tracks', 0),
        'groups': stats.get('groups', 0),
        'lookups': stats.get('lookups', 0),
        'elapsed_ms': stats.get('elapsed_ms', 0),
    }


@router.post('/api/library/albums/tidy')
async def library_albums_tidy(
    operation_id: str = Query(default='', max_length=64),
) -> dict[str, Any]:
    """File ``unknown`` tracks under their real album and prune empties."""

    if state.downloader is None:
        raise HTTPException(status_code=500, detail='Downloader not ready')
    ctx = app_state.library_context()
    progress = _merge_progress_callback(operation_id)
    try:
        result = await asyncio.to_thread(
            album_merge.tidy_library,
            ctx,
            downloader=state.downloader,
            spotify_id_for=_spotify_id_lookup(),
            monitor_db=state.monitor_db,
            on_progress=progress,
        )
        await _refresh_library_playlists_after_moves(
            set(result.get('playlists') or []), progress, result
        )
    except Exception:
        _merge_progress.finish(operation_id, failed=True)
        raise
    _merge_progress.finish(operation_id)
    return result


@router.post('/api/library/albums/merge')
async def library_albums_merge(
    payload: dict[str, Any] = Body(default={}),
    operation_id: str = Query(default='', max_length=64),
) -> dict[str, Any]:
    """Retag and move the confirmed albums into one folder each."""

    if state.downloader is None:
        raise HTTPException(status_code=500, detail='Downloader not ready')
    plans = (payload or {}).get('plans') or (payload or {}).get('groups') or []
    if not isinstance(plans, list):
        raise HTTPException(status_code=400, detail='plans must be a list')

    ctx = app_state.library_context()
    progress = _merge_progress_callback(operation_id)
    try:
        result = await asyncio.to_thread(
            album_merge.apply_merge,
            plans,
            ctx=ctx,
            downloader=state.downloader,
            settings=state.settings,
            monitor_db=state.monitor_db,
            on_progress=progress,
        )
        await _refresh_library_playlists_after_moves(
            set(result.get('playlists') or []), progress, result
        )
    except Exception:
        _merge_progress.finish(operation_id, failed=True)
        raise
    _merge_progress.finish(operation_id)
    return result


@router.post('/api/library/playlists/rebuild')
async def library_playlists_rebuild() -> dict[str, Any]:
    """Rewrite every known playlist's M3U from what is already on disk."""

    if state.downloader is None:
        raise HTTPException(status_code=500, detail='Downloader not ready')
    ctx = app_state.library_context()
    return await asyncio.to_thread(
        library_playlists.rebuild_playlist_m3us,
        ctx=ctx,
        settings=state.settings,
        downloader=state.downloader,
        monitor_db=state.monitor_db,
        playlist_catalog=state.playlist_catalog,
        track_index=state.track_index,
    )


def _decode_cover_image(value: str) -> bytes:
    """Decode a data URL or bare base64 image, with a size cap."""

    text = str(value or '').strip()
    if not text:
        return b''
    if text.startswith('data:'):
        _, _, text = text.partition(',')
    try:
        data = base64.b64decode(text, validate=False)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail='Cover is not valid base64'
        ) from exc
    if len(data) > _MAX_COVER_BYTES:
        raise HTTPException(status_code=413, detail='Cover image is too big')
    return data


def _musicbrainz_query(title: str, artist: str, fallback: str) -> str:
    """A MusicBrainz Lucene query from the editor's title/artist boxes."""

    parts: list[str] = []
    clean_title = title.replace('"', ' ').strip()
    clean_artist = artist.replace('"', ' ').strip()
    if clean_title:
        parts.append(f'recording:"{clean_title}"')
    if clean_artist:
        parts.append(f'artist:"{clean_artist}"')
    if parts:
        return ' AND '.join(parts)
    return fallback


@router.get('/api/library/tags')
async def library_tags(file: str = Query(..., min_length=1)) -> dict[str, Any]:
    """Every editable tag of one library track."""

    full = resolve_library_file(file, app_state.library_context())
    if full is None:
        raise HTTPException(status_code=404, detail='File not found')
    return {
        'file': file,
        'tags': await asyncio.to_thread(tag_editor.read_tags, full),
    }


@router.post('/api/library/tags')
async def library_tags_write(
    payload: dict[str, Any] = Body(default={}),
) -> dict[str, Any]:
    """Write edited tags (and optionally a new cover) into a library track."""

    file = str((payload or {}).get('file') or '').strip()
    if not file:
        raise HTTPException(status_code=400, detail='file is required')
    fields = (payload or {}).get('fields')
    if not isinstance(fields, dict):
        raise HTTPException(status_code=400, detail='fields must be an object')
    remove_cover = bool((payload or {}).get('remove_cover'))
    cover = _decode_cover_image((payload or {}).get('cover') or '')

    ctx = app_state.library_context()
    full = resolve_library_file(file, ctx)
    if full is None:
        raise HTTPException(status_code=404, detail='File not found')

    def _write() -> None:
        tag_editor.write_tags(
            full, fields, cover=cover or None, remove_cover=remove_cover
        )
        if ctx.metadata_cache is not None:
            try:
                ctx.metadata_cache.refresh(file, full)
            except Exception:
                logger.debug('Tag editor: metadata cache refresh failed')
        if state.cover_cache is not None and state.downloader is not None:
            try:
                state.cover_cache.refresh_stored_path(
                    file,
                    download_dir=Path(state.downloader.download_dir),
                    slskd_dir=slskd_dir_from_downloader(state.downloader),
                )
            except Exception:
                logger.debug('Tag editor: cover cache refresh failed')

    try:
        await asyncio.to_thread(_write)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.opt(exception=True).warning('Tag editor: write failed')
        raise HTTPException(
            status_code=500, detail=f'Could not write tags: {exc}'
        ) from exc
    invalidate_library_paths_cache()
    return {
        'ok': True,
        'file': file,
        'tags': await asyncio.to_thread(tag_editor.read_tags, full),
    }


@router.get('/api/library/tags/search')
async def library_tags_search(
    source: str = Query('musicbrainz'),
    q: str = Query(''),
    title: str = Query(''),
    artist: str = Query(''),
    limit: int = Query(10, ge=1, le=25),
) -> dict[str, Any]:
    """Look a release up on MusicBrainz or Discogs to fill a track's tags."""

    query = str(q or '').strip()
    src = str(source or '').strip().lower()
    if src == 'musicbrainz':
        search_query = _musicbrainz_query(title, artist, query)
        if not search_query:
            raise HTTPException(status_code=400, detail='search is empty')
        results = await asyncio.to_thread(
            musicbrainz.search_recordings, search_query, limit=limit
        )
    elif src == 'discogs':
        search_query = (
            query or ' '.join(part for part in (artist, title) if part).strip()
        )
        if not search_query:
            raise HTTPException(status_code=400, detail='search is empty')
        try:
            results = await asyncio.to_thread(
                discogs.search_releases,
                search_query,
                token=str(state.settings.get('discogs_token') or ''),
                limit=limit,
            )
        except discogs.DiscogsTokenMissing as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        raise HTTPException(status_code=400, detail='Unknown source')
    return {'source': src, 'results': results}


@router.get('/api/library/tags/release')
async def library_tags_release(
    source: str = Query(...),
    id: str = Query(..., min_length=1),
) -> dict[str, Any]:
    """A release's album metadata and ordered tracklist, for the editor."""

    src = str(source or '').strip().lower()
    if src == 'musicbrainz':
        data = await asyncio.to_thread(musicbrainz.release_tracklist, id)
    elif src == 'discogs':
        try:
            data = await asyncio.to_thread(
                discogs.release,
                id,
                token=str(state.settings.get('discogs_token') or ''),
            )
        except discogs.DiscogsTokenMissing as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        raise HTTPException(status_code=400, detail='Unknown source')
    if data is None:
        raise HTTPException(status_code=404, detail='Release not found')
    return data


@router.get('/api/library/duplicates')
async def library_duplicates() -> dict[str, Any]:
    """Duplicate titles and albums already in the library listing."""

    entries = await asyncio.to_thread(
        list_library_entries, app_state.library_context()
    )
    return await asyncio.to_thread(duplicates.find_duplicates, entries)


@router.post('/api/queue/skip-source')
async def skip_source_endpoint(request: Request) -> dict:
    """Move one song to the next configured audio source.

    The worker checks this request at its next safe point (progress hook,
    provider poll loop) and abandons only the current source; the normal
    failover then continues with the next one.
    """

    payload = await deps.json_object(request)
    song_id = str(payload.get('song_id') or '').strip()
    if not song_id:
        raise HTTPException(status_code=400, detail='song_id is required')
    job = state.download_jobs.get(song_id)
    if job is None or not _queue_job_visible(job, request):
        raise HTTPException(status_code=404, detail='Queue item not found')
    status = str(job.get('status') or '')
    if status not in {'queued', 'downloading'}:
        raise HTTPException(
            status_code=409,
            detail='Only a waiting or running song can skip its source',
        )
    download_control.request_source_skip(song_id)
    await state.connections.broadcast_job(
        download_service.job_users(job),
        {
            'song': job.get('song') or {},
            'progress': job.get('progress') or 0,
            'message': 'Skipping to next source',
            'provider': job.get('provider') or '',
            'status': 'downloading',
        },
    )
    return {'skipped': True}


@router.post('/api/queue/stop')
async def stop_all_downloads_endpoint() -> dict:
    """Stop every download, visible or not, and clear the queue.

    In-flight worker threads check the bumped download generation and
    abort at their next safe point; batch tasks are cancelled explicitly.
    Jobs started after this return use the new generation and run normally.
    """

    generation = download_control.stop_all()
    # Clear the persisted copy before the workers unwind. `run_download`
    # keeps its saved row when its task is cancelled (a restart normally
    # resumes it), so without this the stopped queue would come back after
    # the next restart.
    await asyncio.to_thread(download_service.drop_pending)
    tasks = [task for task in state.download_tasks if not task.done()]
    for task in tasks:
        task.cancel()
    active = sum(
        1
        for job in state.download_jobs.values()
        if job.get('status') in {'queued', 'downloading'}
    )
    # Stop the active jobs only. Finished downloads and the Failed tab stay
    # available (the "Clear all" button removes those).
    for song_id, job in list(state.download_jobs.items()):
        if job.get('status') in {'queued', 'downloading'}:
            del state.download_jobs[song_id]
    # Tell the UI at once; clearing SABnzbd's queue and closing batches can
    # take a moment and must not leave the stopped rows on screen.
    await state.connections.broadcast({'type': 'queue_stopped'})
    usenet = getattr(state.downloader, 'usenet_settings', {}) or {}
    sab_result = {'removed': 0, 'errors': []}
    if usenet.get('enabled'):
        client = UsenetSabnzbdClient(usenet)
        if client.configured():
            try:
                sab_result = await asyncio.to_thread(
                    client.cancel_category_queue
                )
            except Exception as exc:
                logger.exception(
                    'Stop all: SABnzbd queue could not be cleared'
                )
                sab_result['errors'].append(str(exc))
    batches = 0
    if state.playlist_batch_store is not None:
        open_batches = await asyncio.to_thread(
            state.playlist_batch_store.list_open_batches
        )
        for batch in open_batches:
            if batch.get('status') != 'in_progress':
                continue
            await asyncio.to_thread(
                state.playlist_batch_store.finish_batch,
                int(batch['id']),
                int(batch.get('succeeded_count') or 0),
                int(batch.get('failed_count') or 0),
                status='incomplete',
            )
            batches += 1
    return {
        'stopped': active,
        'sabnzbd': sab_result,
        'tasks': len(tasks),
        'batches': batches,
        'generation': generation,
    }


def _require_monitor_db() -> PlaylistMonitorDB:
    if state.monitor_db is None:
        raise HTTPException(
            status_code=500, detail='Monitor database not ready'
        )
    return state.monitor_db


async def _queue_artist_discography(
    playlist: MonitoredPlaylist, db: PlaylistMonitorDB
) -> dict[str, int]:
    """Explicit downloads use real album batches, not monitor seen flags."""
    generation = download_control.current_generation()
    if playlist.id in _checks_running:
        raise HTTPException(
            status_code=409, detail='Artist download is already running'
        )
    _checks_running.add(playlist.id)
    try:
        albums = await asyncio.to_thread(
            providers.artist_albums_from_channel_id, playlist.spotify_id
        )
        batches = []
        for album in albums:
            if download_control.is_cancelled(generation):
                raise HTTPException(
                    status_code=409, detail='Artist download was stopped'
                )
            album_id = album.get('album_id')
            if not album_id:
                continue
            tracks = await asyncio.to_thread(
                providers.album_tracks_from_browse_id, album_id
            )
            songs = [
                {
                    **song,
                    'album_name': song.get('album_name')
                    or album.get('name')
                    or '',
                    'album_artist': song.get('album_artist') or playlist.name,
                    '_usenet_prefer_album': True,
                }
                for song in tracks
                if isinstance(song, dict) and song.get('song_id')
            ]
            if songs:
                batches.append((album_id, album.get('name') or '', songs))
        if download_control.is_cancelled(generation):
            raise HTTPException(
                status_code=409, detail='Artist download was stopped'
            )
        if not batches:
            raise HTTPException(
                status_code=502, detail='No downloadable artist releases found'
            )
        queued = []
        for album_id, album_name, songs in batches:
            if download_control.is_cancelled(generation):
                raise HTTPException(
                    status_code=409, detail='Artist download was stopped'
                )
            ids = [
                download_service.register_job(
                    song, status='queued', user_id=playlist.user_id
                )
                for song in songs
            ]
            queued.append((album_id, album_name, songs, ids))
            await download_service.mark_existing_queue_jobs(songs, ids)
        await state.connections.broadcast({'type': 'queue_reload'})

        async def run_albums() -> None:
            try:
                for album_id, album_name, songs, ids in queued:
                    if download_control.is_cancelled(generation):
                        return
                    await batch_jobs.process_batch(
                        songs,
                        ids,
                        '',
                        False,
                        user_id=playlist.user_id,
                        as_album=True,
                    )
                    for song, job_id in zip(songs, ids):
                        job = state.download_jobs.get(job_id) or {}
                        if job.get('status') == 'done' and job.get('filename'):
                            await asyncio.to_thread(
                                db.mark_track_downloaded,
                                playlist.id,
                                song['song_id'],
                                job['filename'],
                            )
                    if all(
                        (state.download_jobs.get(job_id) or {}).get('status')
                        == 'done'
                        for job_id in ids
                    ):
                        await asyncio.to_thread(
                            db.mark_album_seen,
                            playlist.id,
                            album_id,
                            album_name,
                        )
            except Exception:
                logger.exception(
                    'Explicit artist download failed for {}', playlist.name
                )
            finally:
                _checks_running.discard(playlist.id)

        async def run() -> None:
            # Different album editions can resolve to the same source NZB.
            # Keep it alive until every album in this artist has finished.
            with usenet_provider.hold_album_cleanup():
                await run_albums()

        task = app_state.spawn_download_task(
            run(), name='artist-discography-download'
        )
        task.add_done_callback(
            lambda _task: _checks_running.discard(playlist.id)
        )
        return {
            'albums': len(queued),
            'count': sum(len(row[2]) for row in queued),
        }
    except BaseException:
        _checks_running.discard(playlist.id)
        raise


@router.post('/api/artists/discography/download')
async def download_artist_discography_endpoint(
    request: Request,
) -> dict[str, Any]:
    """Start downloading an artist's complete discography.

    Resolve the full catalogue and queue real album batches, regardless
    of the monitor's seen flags. Keep a watch for future releases.
    """

    if state.downloader is None:
        raise HTTPException(status_code=500, detail='Downloader not ready')
    db = _require_monitor_db()
    payload = await deps.json_object(request)
    name = str(payload.get('name') or '').strip()
    channel_id = str(payload.get('channel_id') or '').strip()
    url = str(payload.get('url') or '').strip()

    if url:
        kind, watch_key, resolved_name = await _resolve_watch_target(url)
        if kind != KIND_ARTIST:
            raise HTTPException(
                status_code=400, detail='An artist URL is required'
            )
        channel_id, name = watch_key, resolved_name
    elif channel_id:
        try:
            info = await asyncio.to_thread(
                providers.artist_info_from_channel_id, channel_id
            )
            name = str(info.get('name') or name or channel_id)
        except Exception:
            logger.opt(exception=True).debug(
                'Could not resolve artist channel {}', channel_id
            )
            name = name or channel_id
    elif name:
        channel_id, name = await asyncio.to_thread(
            _youtube_artist_for_name, name
        )
    else:
        raise HTTPException(
            status_code=400, detail='name, channel_id or url is required'
        )

    user_id = deps.request_user_id(request)
    existing = await asyncio.to_thread(db.get_by_spotify_id, channel_id, None)
    created = existing is None
    if created:
        playlist = await asyncio.to_thread(
            db.add_playlist,
            channel_id,
            name,
            f'https://music.youtube.com/channel/{channel_id}',
            360,
            KIND_ARTIST,
            ALL_RELEASE_TYPES,
            False,
            user_id,
        )
    else:
        assert existing is not None
        updates: dict[str, Any] = {}
        if existing.release_types != ALL_RELEASE_TYPES:
            updates['release_types'] = ALL_RELEASE_TYPES
        if not existing.enabled:
            updates['enabled'] = True
        playlist = existing
        if updates:
            playlist = (
                await asyncio.to_thread(
                    db.update_playlist, existing.id, **updates
                )
                or existing
            )
        if existing.new_only:
            playlist = (
                await asyncio.to_thread(db.set_new_only, existing.id, False)
                or playlist
            )

    queued = await _queue_artist_discography(playlist, db)
    return {
        'created': created,
        'started': True,
        **queued,
        'watch': playlist.to_dict(),
    }

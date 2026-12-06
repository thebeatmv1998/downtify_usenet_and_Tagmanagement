"""The generation switch behind Stop all downloads."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from downtify import download_control
from downtify.downloads.downloader import Downloader
from downtify.downloads.queue import PendingDownloads
from downtify.integrations import notifications
from downtify.services import downloads as download_service
from downtify.web.routes import fork as api


def test_a_stop_cancels_old_generations_but_not_new_ones():
    old = download_control.current_generation()
    new = download_control.stop_all()

    assert new > old
    assert download_control.is_cancelled(old) is True
    assert download_control.is_cancelled(new) is False


def test_downloader_refuses_a_cancelled_generation(tmp_path: Path):
    old = download_control.current_generation()
    download_control.stop_all()
    downloader = Downloader(tmp_path)

    with pytest.raises(download_control.DownloadCancelled):
        downloader.download(
            {'name': 'Song', 'artists': ['Artist']},
            cancel_generation=old,
        )


def test_sleep_interruptible_returns_as_soon_as_a_stop_arrives(monkeypatch):
    slept: list[float] = []
    monkeypatch.setattr(download_control.time, 'sleep', slept.append)
    checks = {'n': 0}

    def cancelled() -> bool:
        checks['n'] += 1
        return checks['n'] > 2

    assert download_control.sleep_interruptible(30, cancelled) is True
    # Two full 250 ms slices, then the third check stops the wait.
    assert slept == [0.25, 0.25]


def test_sleep_interruptible_runs_a_whole_sleep_without_a_stop(monkeypatch):
    slept: list[float] = []
    monkeypatch.setattr(download_control.time, 'sleep', slept.append)

    assert download_control.sleep_interruptible(1, lambda: False) is False
    assert slept == [0.25, 0.25, 0.25, 0.25]


def test_album_download_skips_existing_song_even_if_overwrite_is_enabled(
    tmp_path, monkeypatch
):
    downloader = Downloader(tmp_path, overwrite_existing_files=True)
    monkeypatch.setattr(
        downloader, '_can_resolve_path_early', lambda song: True
    )
    monkeypatch.setattr(
        downloader, 'find_existing_download', lambda *args: 'existing.mp3'
    )
    assert (
        downloader.download({
            'name': 'Existing',
            'artists': ['Artist'],
            '_usenet_prefer_album': True,
        })
        == 'existing.mp3'
    )


class _Task:
    def __init__(self):
        self.cancelled = False

    def done(self):
        return False

    def cancel(self):
        self.cancelled = True


class _Batches:
    def __init__(self):
        self.finished: list[tuple] = []

    def list_open_batches(self):
        return [
            {'id': 1, 'status': 'in_progress', 'succeeded_count': 3},
            {'id': 2, 'status': 'incomplete', 'succeeded_count': 1},
        ]

    def finish_batch(
        self,
        batch_id: int,
        succeeded: int,
        failed: int,
        *,
        status: str,
    ):
        self.finished.append((batch_id, succeeded, failed, status))


class _Pending:
    def __init__(self):
        self.cleared = False

    def clear(self):
        self.cleared = True


def test_stop_endpoint_cancels_tasks_clears_jobs_and_closes_batches(
    monkeypatch,
):
    task = _Task()
    batches = _Batches()
    pending = _Pending()

    async def _broadcast(_message: Any):
        return None

    monkeypatch.setattr(
        api.state,
        'download_jobs',
        {
            'a': {'status': 'downloading'},
            'b': {'status': 'queued'},
            'c': {'status': 'done'},
            'd': {'status': 'error', 'message': 'source failed'},
        },
    )
    monkeypatch.setattr(api.state, 'download_tasks', {task})
    monkeypatch.setattr(api.state, 'playlist_batch_store', batches)
    monkeypatch.setattr(api.state, 'pending_downloads', pending)
    monkeypatch.setattr(api.state.connections, 'broadcast', _broadcast)

    result = asyncio.run(api.stop_all_downloads_endpoint())

    assert result['stopped'] == 2
    assert result['tasks'] == 1
    assert result['batches'] == 1
    assert task.cancelled is True
    # Only the active jobs go: finished and failed rows stay for review.
    assert api.state.download_jobs == {
        'c': {'status': 'done'},
        'd': {'status': 'error', 'message': 'source failed'},
    }
    # The stop survives a restart: no saved unfinished rows are left.
    assert pending.cleared is True
    assert batches.finished == [(1, 3, 0, 'incomplete')]


def test_stop_all_does_not_restore_the_stopped_queue(tmp_path, monkeypatch):
    store = PendingDownloads(tmp_path / 'queue.db')
    store.add([
        download_service.pending_download(
            {'song_id': 'waiting', 'name': 'Waiting'}, 'waiting'
        )
    ])

    async def _broadcast(_message: Any):
        return None

    monkeypatch.setattr(
        api.state,
        'downloader',
        SimpleNamespace(usenet_settings={}),
    )
    monkeypatch.setattr(
        api.state, 'download_jobs', {'waiting': {'status': 'queued'}}
    )
    monkeypatch.setattr(api.state, 'download_tasks', set())
    monkeypatch.setattr(api.state, 'playlist_batch_store', None)
    monkeypatch.setattr(api.state, 'pending_downloads', store)
    monkeypatch.setattr(api.state.connections, 'broadcast', _broadcast)

    asyncio.run(api.stop_all_downloads_endpoint())

    assert store.rows() == []
    assert api.state.download_jobs == {}
    assert asyncio.run(download_service.restore_download_queue()) == 0


def test_stop_all_forgets_source_skip_requests():
    download_control.request_source_skip('stopped-song')

    download_control.stop_all()

    assert download_control.source_skip_requested('stopped-song') is False


def test_a_stopped_download_is_not_saved_as_failed(tmp_path, monkeypatch):
    store = PendingDownloads(tmp_path / 'queue.db')
    sent: list[tuple] = []

    def download(song, progress, **kwargs):
        raise download_control.DownloadCancelled()

    async def broadcast(users, message):
        return None

    monkeypatch.setattr(
        api.state, 'downloader', SimpleNamespace(download=download)
    )
    monkeypatch.setattr(api.state, 'download_jobs', {})
    monkeypatch.setattr(api.state, 'download_semaphore', None)
    monkeypatch.setattr(api.state, 'loop', None)
    monkeypatch.setattr(api.state, 'pending_downloads', store)
    monkeypatch.setattr(api.state.connections, 'broadcast_job', broadcast)
    monkeypatch.setattr(
        notifications, 'emit', lambda *args, **kwargs: sent.append(args)
    )

    with pytest.raises(download_control.DownloadCancelled):
        asyncio.run(
            download_service.run_download(
                {'song_id': 'stopped', 'name': 'Stopped'}, 'stopped'
            )
        )

    assert api.state.download_jobs == {}
    assert store.rows() == []
    assert store.failed_rows() == []
    assert sent == []


def test_skip_source_endpoint_requests_a_skip_for_a_running_song(monkeypatch):

    class Request:
        async def json(self):
            return {'song_id': 'song-1'}

    messages = []

    async def broadcast(users, message):
        messages.append((users, message))

    monkeypatch.setattr(api, '_queue_job_visible', lambda job, request: True)
    monkeypatch.setattr(
        api.state,
        'download_jobs',
        {
            'song-1': {
                'song': {'song_id': 'song-1', 'name': 'Song'},
                'status': 'downloading',
                'progress': 42,
                'provider': 'usenet',
                'user_ids': {1},
            },
        },
    )
    monkeypatch.setattr(api.state.connections, 'broadcast_job', broadcast)
    download_control.clear_source_skip('song-1')

    result = asyncio.run(api.skip_source_endpoint(Request()))

    assert result == {'skipped': True}
    assert download_control.source_skip_requested('song-1') is True
    assert messages[0][0] == {1}
    assert messages[0][1]['message'] == 'Skipping to next source'
    download_control.clear_source_skip('song-1')


def test_skip_source_endpoint_rejects_a_finished_song(monkeypatch):
    from fastapi import HTTPException

    class Request:
        async def json(self):
            return {'song_id': 'done-1'}

    monkeypatch.setattr(api, '_queue_job_visible', lambda job, request: True)
    monkeypatch.setattr(
        api.state,
        'download_jobs',
        {
            'done-1': {
                'song': {'song_id': 'done-1', 'name': 'Song'},
                'status': 'done',
                'user_ids': {1},
            },
        },
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(api.skip_source_endpoint(Request()))
    assert error.value.status_code == 409


def test_stop_endpoint_deletes_sab_jobs_even_without_visible_jobs(monkeypatch):
    from types import SimpleNamespace

    from downtify.usenet_provider import SabnzbdClient

    calls = []

    async def broadcast(message):
        calls.append(message)

    monkeypatch.setattr(
        api.state,
        'downloader',
        SimpleNamespace(
            usenet_settings={
                'enabled': True,
                'sabnzbd': {
                    'base_url': 'http://sab.example',
                    'api_key': 'test',
                },
            }
        ),
    )
    monkeypatch.setattr(api.state, 'download_jobs', {})
    monkeypatch.setattr(api.state, 'download_tasks', set())
    monkeypatch.setattr(api.state, 'playlist_batch_store', None)
    monkeypatch.setattr(api.state.connections, 'broadcast', broadcast)
    monkeypatch.setattr(
        SabnzbdClient,
        'cancel_category_queue',
        lambda self: {
            'removed': 3,
            'errors': [],
        },
    )

    result = asyncio.run(api.stop_all_downloads_endpoint())
    assert result['sabnzbd']['removed'] == 3
    assert calls == [{'type': 'queue_stopped'}]


def test_old_worker_cannot_repopulate_queue_after_stop(monkeypatch):
    from types import SimpleNamespace

    messages = []

    def download(song, progress, **kwargs):
        download_control.stop_all()
        api.state.download_jobs.clear()
        progress(50, 'old progress', 'usenet')
        return 'old.mp3'

    async def broadcast(users, message):
        messages.append(message)

    monkeypatch.setattr(
        api.state, 'downloader', SimpleNamespace(download=download)
    )
    monkeypatch.setattr(api.state, 'download_jobs', {})
    monkeypatch.setattr(api.state, 'download_semaphore', None)
    monkeypatch.setattr(api.state, 'loop', None)
    monkeypatch.setattr(api.state.connections, 'broadcast_job', broadcast)

    with pytest.raises(download_control.DownloadCancelled):
        asyncio.run(
            download_service.run_download(
                {'song_id': 'old', 'name': 'Old'}, 'old'
            )
        )

    assert api.state.download_jobs == {}
    assert len(messages) == 1  # Only the initial downloading event.
    assert messages[0]['progress'] == 0

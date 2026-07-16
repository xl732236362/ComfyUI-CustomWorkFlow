"""Local HTTP API for submitting and retrieving game asset jobs."""

from __future__ import annotations

import json
from pathlib import Path, PureWindowsPath
import re
import stat
from typing import Any
from uuid import UUID

from aiohttp import ContentTypeError, web

from game_asset_api.contracts import RequestError, parse_asset_request
from game_asset_api.jobs import Job, JobRunner, JobStatus


_MAX_PUBLIC_ERROR_LENGTH = 500
_PUBLIC_ERROR_FALLBACK = "generation failed due to an internal error"
_ABSOLUTE_PATH_MARKER = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|\\|/)")


def create_app(runner: JobRunner, client: Any | None = None) -> web.Application:
    """Create the local game asset API bound to *runner*."""
    app = web.Application()
    app["game_asset_api.runner"] = runner
    app["game_asset_api.client"] = client

    app.router.add_post("/v1/game-assets", _create_job)
    app.router.add_get("/v1/jobs/{job_id}", _get_job)
    app.router.add_get("/assets/{job_id}/{path:.*}", _get_asset)
    app.on_startup.append(_start_runner)
    app.on_cleanup.append(_stop_runner_and_client)
    return app


async def _create_job(request: web.Request) -> web.Response:
    try:
        data = await request.json()
    except (ContentTypeError, json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return web.json_response({"error": "request body must be valid JSON"}, status=400)

    try:
        asset_request = parse_asset_request(data)
    except (RequestError, ValueError) as error:
        return web.json_response({"error": str(error)}, status=400)

    job = _runner(request.app).enqueue(asset_request)
    return web.json_response({"job_id": job.id, "status": _status_value(job.status)}, status=202)


async def _get_job(request: web.Request) -> web.Response:
    job_id = request.match_info["job_id"]
    if not _is_uuid(job_id):
        return _not_found()

    job = _read_job(_runner(request.app), job_id)
    if job is None:
        return _not_found()

    payload: dict[str, object] = {"job_id": job.id, "status": _status_value(job.status)}
    if job.error is not None:
        payload["error"] = _public_error(job.error)
    if job.status is JobStatus.COMPLETED:
        _add_completed_outputs(payload, job)
    return web.json_response(payload)


async def _get_asset(request: web.Request) -> web.StreamResponse:
    job_id = request.match_info["job_id"]
    relative_path = _safe_relative_path(request.match_info["path"])
    if not _is_uuid(job_id) or relative_path is None:
        return _not_found()

    runner = _runner(request.app)
    if _read_job(runner, job_id) is None:
        return _not_found()

    job_root = Path(runner.jobs_root) / job_id
    if _is_reparse_point(job_root) or _contains_reparse_point(job_root, relative_path):
        return _not_found()
    jobs_root = Path(runner.jobs_root).resolve()
    job_root = job_root.resolve()
    try:
        job_root.relative_to(jobs_root)
    except ValueError:
        return _not_found()
    candidate = (job_root / relative_path).resolve()
    try:
        candidate.relative_to(job_root)
    except ValueError:
        return _not_found()
    if not candidate.is_file():
        return _not_found()
    return web.FileResponse(candidate)


async def _start_runner(app: web.Application) -> None:
    _runner(app).start()


async def _stop_runner_and_client(app: web.Application) -> None:
    client = app.get("game_asset_api.client")
    try:
        await _runner(app).stop()
    finally:
        if client is not None:
            await client.close()


def _runner(request_or_app: web.Request | web.Application) -> JobRunner:
    return request_or_app["game_asset_api.runner"]


def _read_job(runner: JobRunner, job_id: str) -> Job | None:
    try:
        return runner.store.read(job_id)
    except (OSError, ValueError):
        return None


def _public_error(error: str) -> str:
    normalized = " ".join(error.split())
    if _ABSOLUTE_PATH_MARKER.search(normalized):
        return _PUBLIC_ERROR_FALLBACK
    return normalized[:_MAX_PUBLIC_ERROR_LENGTH] or _PUBLIC_ERROR_FALLBACK


def _add_completed_outputs(payload: dict[str, object], job: Job) -> None:
    character = _public_asset_url(job.id, job.outputs.get("character"))
    spritesheet = _public_asset_url(job.id, job.outputs.get("spritesheet"))
    metadata = _public_asset_url(job.id, job.outputs.get("metadata"))
    if character is not None:
        payload["character_design"] = character
    if spritesheet is not None:
        payload["spritesheet"] = spritesheet
    if metadata is not None:
        payload["metadata"] = metadata
    frames = [
        public_url
        for _, output in sorted(
            (
                (key, value)
                for key, value in job.outputs.items()
                if key.startswith("frame_")
            ),
            key=_frame_sort_key,
        )
        if (public_url := _public_asset_url(job.id, output)) is not None
    ]
    payload["frames"] = frames


def _frame_sort_key(item: tuple[str, str]) -> tuple[int, int | str]:
    suffix = item[0].removeprefix("frame_")
    return (0, int(suffix)) if suffix.isdecimal() else (1, suffix)


def _public_asset_url(job_id: str, value: object) -> str | None:
    if not isinstance(value, str):
        return None
    prefix = f"/assets/{job_id}/"
    if not value.startswith(prefix):
        return None
    relative_path = _safe_relative_path(value.removeprefix(prefix))
    if relative_path is None:
        return None
    return f"{prefix}{relative_path.as_posix()}"


def _safe_relative_path(value: str) -> Path | None:
    if not value or "\\" in value:
        return None
    windows_path = PureWindowsPath(value)
    path = Path(value)
    if (
        path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
        or ".." in path.parts
        or ".." in windows_path.parts
    ):
        return None
    return path


def _contains_reparse_point(root: Path, relative_path: Path) -> bool:
    candidate = root
    for part in relative_path.parts:
        candidate /= part
        if _is_reparse_point(candidate):
            return True
    return False


def _is_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    if callable(is_junction) and is_junction():
        return True
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except OSError:
        return False
    reparse_point = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(reparse_point and attributes & reparse_point)


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except (TypeError, ValueError, AttributeError):
        return False
    return True


def _status_value(status: JobStatus | str) -> str:
    return status.value if isinstance(status, JobStatus) else str(status)


def _not_found() -> web.Response:
    return web.json_response({"error": "not found"}, status=404)

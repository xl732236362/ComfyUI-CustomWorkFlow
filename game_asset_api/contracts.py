"""Normalized request contracts for game asset generation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


CAMERAS = {"side", "front", "top_down", "three_quarter", "custom"}
SPRITE_SIZES = {64, 96, 128, 256}


class RequestError(ValueError):
    """Raised when a game asset request cannot be normalized."""


@dataclass(frozen=True, slots=True)
class AssetRequest:
    character_prompt: str
    action_prompt: str
    frame_count: int = 8
    camera: str | None = None
    camera_prompt: str | None = None
    seed: int | None = None
    sprite_size: int = 128


def parse_asset_request(data: Mapping[str, object]) -> AssetRequest:
    """Validate *data* and return the normalized asset generation request."""
    character_prompt = _trimmed_text(data.get("character_prompt"))
    action_prompt = _trimmed_text(data.get("action_prompt"))
    if not character_prompt or not action_prompt:
        raise RequestError("character_prompt and action_prompt are required")

    camera = _trimmed_text(data.get("camera"))
    if camera is not None and camera not in CAMERAS:
        raise RequestError("camera is invalid")

    camera_prompt = _trimmed_text(data.get("camera_prompt"))
    if camera == "custom" and not camera_prompt:
        raise RequestError("camera_prompt is required when camera is custom")

    frame_count = data.get("frame_count", 8)
    if (
        not isinstance(frame_count, int)
        or isinstance(frame_count, bool)
        or not 2 <= frame_count <= 16
    ):
        raise RequestError("frame_count must be between 2 and 16")

    sprite_size = data.get("sprite_size", 128)
    if (
        not isinstance(sprite_size, int)
        or isinstance(sprite_size, bool)
        or sprite_size not in SPRITE_SIZES
    ):
        raise RequestError("sprite_size must be one of 64, 96, 128, 256")

    seed = data.get("seed")
    return AssetRequest(
        character_prompt=character_prompt,
        action_prompt=action_prompt,
        frame_count=frame_count,
        camera=camera,
        camera_prompt=camera_prompt,
        seed=int(seed) if seed is not None else None,
        sprite_size=sprite_size,
    )


def _trimmed_text(value: object | None) -> str | None:
    return value.strip() if isinstance(value, str) else None

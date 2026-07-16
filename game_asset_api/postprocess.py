"""Frame selection and sprite-sheet composition helpers."""

from __future__ import annotations

from math import ceil, sqrt
from pathlib import Path

from PIL import Image


def wan_source_frame_count(frame_count: int) -> int:
    """Return the source frame count required by WAN for *frame_count* outputs."""
    return 4 * ceil((frame_count - 1) / 4) + 1


def frame_indices(source_count: int, target_count: int) -> list[int]:
    """Select *target_count* evenly distributed source frame indices."""
    return [
        round(index * (source_count - 1) / (target_count - 1))
        for index in range(target_count)
    ]


def write_sprite_sheet(
    frames: list[Image.Image], path: Path
) -> tuple[Path, int, int]:
    """Write equally sized frames into an RGBA sprite sheet in row-major order."""
    if not frames:
        raise ValueError("at least one frame is required")

    width, height = frames[0].size
    if any(frame.size != (width, height) for frame in frames):
        raise ValueError("all frames must have the same dimensions")

    columns = ceil(sqrt(len(frames)))
    rows = ceil(len(frames) / columns)
    sheet = Image.new("RGBA", (columns * width, rows * height))
    for index, frame in enumerate(frames):
        position = ((index % columns) * width, (index // columns) * height)
        sheet.paste(frame.convert("RGBA"), position)

    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, format="PNG")
    return path, columns, rows


def copy_selected_frames(
    source_paths: list[Path], selected_indices: list[int], destination: Path
) -> list[Path]:
    """Copy selected source frames to sequential RGBA PNG files."""
    if len(source_paths) < len(selected_indices):
        raise ValueError("not enough source paths for selected frames")

    for source_index in selected_indices:
        if source_index < 0 or source_index >= len(source_paths):
            raise ValueError("invalid source frame index")

    destination.mkdir(parents=True, exist_ok=True)
    copied_paths = []
    for output_index, source_index in enumerate(selected_indices):
        output_path = destination / f"{output_index:03d}.png"
        with Image.open(source_paths[source_index]) as frame:
            rgba_frame = frame.convert("RGBA")
            rgba_frame.save(output_path, format="PNG")
        copied_paths.append(output_path)
    return copied_paths

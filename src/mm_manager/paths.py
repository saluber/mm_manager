"""Validation for command input/output path collisions."""

from __future__ import annotations

import os
from pathlib import Path
from collections.abc import Iterable


def ensure_distinct_paths(source: str | Path, outputs: Iterable[str | Path | None]) -> None:
    """Reject output paths that could overwrite the source or one another."""
    source_path = Path(source)
    source_resolved = source_path.resolve()
    seen: list[tuple[Path, Path]] = []

    for output in outputs:
        if output is None:
            continue
        output_path = Path(output)
        output_resolved = output_path.resolve()
        if output_resolved == source_resolved or (
            source_path.exists() and output_path.exists()
            and os.path.samefile(source_path, output_path)
        ):
            raise ValueError(f"output path aliases input: {output_path}")
        for previous_path, previous_resolved in seen:
            if output_resolved == previous_resolved or (
                output_path.exists() and previous_path.exists()
                and os.path.samefile(output_path, previous_path)
            ):
                raise ValueError(f"output paths alias each other: {output_path}")
        seen.append((output_path, output_resolved))

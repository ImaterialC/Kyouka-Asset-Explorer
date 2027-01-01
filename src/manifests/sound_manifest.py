from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..config import ManifestType
from ..downloader import RobustDownloader
from ..files.sound_file import SoundFile
from .abstract_manifest import (
    AbstractManifest,
    canonical_media_storage_path,
    parse_manifest_row,
)


class SoundManifest(AbstractManifest[SoundFile]):
    def __init__(
        self,
        version: int,
        downloader: RobustDownloader | None = None,
        base_dir: Path | None = None,
    ):
        super().__init__(
            "soundmanifest",
            version,
            ManifestType.SOUND,
            downloader=downloader,
            base_dir=base_dir,
        )

    def _parse_lines(
        self,
        rows: Sequence[str],
        *,
        parse_errors: list[str] | None = None,
    ) -> list[SoundFile]:
        files: list[SoundFile] = []
        for row in rows:
            parsed = parse_manifest_row(row, manifest_name=self.name, errors_out=parse_errors)
            if parsed is None:
                continue
            path, _old_hash, new_hash, size = parsed
            files.append(
                SoundFile(
                    canonical_media_storage_path(path, "awb"),
                    new_hash,
                    size,
                    base_dir=self._base_dir,
                    raw_path=path,
                ),
            )
        return files

    def _read(self) -> list[SoundFile]:
        self.download(quiet=True)
        with self.path.open("r", encoding="utf-8", errors="replace") as f:
            rows = f.readlines()
        return self._parse_lines(rows)

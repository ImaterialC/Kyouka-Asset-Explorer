from __future__ import annotations

from collections.abc import Sequence
import logging
from pathlib import Path

from ..config import ManifestType
from ..downloader import RobustDownloader
from .manifest import AbstractManifest, Manifest


_LOGGER = logging.getLogger(__name__)


class AssetManifest(AbstractManifest[Manifest]):
    def __init__(
        self,
        version: int,
        downloader: RobustDownloader | None = None,
        base_dir: Path | None = None,
    ):
        AbstractManifest.__init__(
            self,
            "manifest_assetmanifest",
            version,
            ManifestType.ASSET,
            downloader=downloader,
            base_dir=base_dir,
        )

    def _parse_lines(
        self,
        rows: Sequence[str],
        *,
        parse_errors: list[str] | None = None,
    ) -> list[Manifest]:
        files: list[Manifest] = []
        for row_number, row in enumerate(rows, start=1):
            line = row.strip()
            if not line:
                continue
            parts = line.split(",")
            if len(parts) < 5:
                msg = (
                    f"Malformed {self.name} row {row_number}: "
                    f"expected at least 5 columns, got {len(parts)}."
                )
                _LOGGER.warning("Skipping %s", msg)
                if parse_errors is not None:
                    parse_errors.append(msg)
                continue
            path, hash_, _, _, raw_size, *_ = parts
            if not path.strip():
                msg = f"Malformed {self.name} row {row_number} with an empty manifest path."
                _LOGGER.warning("Skipping %s", msg)
                if parse_errors is not None:
                    parse_errors.append(msg)
                continue
            try:
                size = int(raw_size)
            except (TypeError, ValueError, OverflowError):
                msg = (
                    f"Malformed {self.name} row {row_number} for {path}: "
                    f"invalid size {raw_size!r}."
                )
                _LOGGER.warning("Skipping %s", msg)
                if parse_errors is not None:
                    parse_errors.append(msg)
                continue
            if size < 0:
                msg = (
                    f"Malformed {self.name} row {row_number} for {path}: "
                    f"negative size {size}."
                )
                _LOGGER.warning("Skipping %s", msg)
                if parse_errors is not None:
                    parse_errors.append(msg)
                continue
            manifest = Manifest(
                path,
                hash_,
                self.version,
                ManifestType.ASSET,
                size,
                downloader=self._downloader,
                base_dir=self._base_dir,
            )
            files.append(manifest)
        return files

    def _read(self) -> list[Manifest]:
        self.download(quiet=True)
        with self.path.open("r", encoding="utf-8", errors="replace") as f:
            rows = f.readlines()
        return self._parse_lines(rows)

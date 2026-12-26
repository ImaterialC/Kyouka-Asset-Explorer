from __future__ import annotations

from collections.abc import Sequence
import logging
from pathlib import Path, PurePosixPath

from ..abc.abstract_manifest_file import AbstractManifestFile
from ..asset_bundle import AssetBundle
from ..config import DownloadMode, ManifestType
from ..downloader import DownloadStatus, RobustDownloader, TransferTelemetryMailbox
from ..files import CdbFile
from .abstract_manifest import AbstractManifest, parse_manifest_row


_LOGGER = logging.getLogger(__name__)


class Manifest(
    AbstractManifest[AssetBundle | CdbFile],
    AbstractManifestFile,
):
    def __init__(
        self,
        path: Path | str,
        hash_: str,
        version: int,
        type_: ManifestType,
        size: int = 0,
        downloader: RobustDownloader | None = None,
        base_dir: Path | None = None,
    ) -> None:
        AbstractManifest.__init__(
            self,
            path,
            version,
            type_,
            size,
            downloader=downloader,
            base_dir=base_dir,
        )
        # Keep hash metadata from AbstractManifestFile without clobbering the
        # versioned manifest path managed by AbstractManifest.
        self._hash = hash_

    def download(
        self,
        downloader: RobustDownloader | None = None,
        *,
        mode: DownloadMode | None = None,
        quiet: bool = False,
        telemetry: TransferTelemetryMailbox | None = None,
        transfer_name: str | None = None,
    ) -> DownloadStatus:
        return AbstractManifest.download(
            self,
            downloader=downloader,
            mode=mode,
            quiet=quiet,
            telemetry=telemetry,
            transfer_name=transfer_name,
        )

    def _parse_lines(
        self,
        rows: Sequence[str],
        *,
        parse_errors: list[str] | None = None,
    ) -> list[AssetBundle | CdbFile]:
        files: list[AssetBundle | CdbFile] = []
        for row in rows:
            parsed = parse_manifest_row(row, manifest_name=self.name, errors_out=parse_errors)
            if parsed is None:
                continue
            path, content_md5, pool_token, size = parsed
            basename = PurePosixPath(path.replace("\\", "/")).name
            if basename.casefold().endswith((".cdb", ".sig")):
                try:
                    files.append(
                        CdbFile(
                            path,
                            pool_token,
                            size,
                            content_md5=content_md5,
                            base_dir=self._base_dir,
                            manifest_name=self.name,
                            truth_version=self.version,
                        )
                    )
                except ValueError as exc:
                    msg = f"Malformed Master Data CDB row in {self.name} (path={path}): {exc}"
                    _LOGGER.warning("Skipping %s", msg)
                    if parse_errors is not None:
                        parse_errors.append(msg)
                    continue
            else:
                files.append(
                    AssetBundle(
                        path,
                        pool_token,
                        size,
                        content_md5=content_md5,
                        base_dir=self._base_dir,
                        manifest_name=self.name,
                        truth_version=self.version,
                    )
                )
        return files

    def _read(self) -> list[AssetBundle | CdbFile]:
        self.download(downloader=self._downloader, mode=self._download_mode, quiet=True)
        with self.path.open("r", encoding="utf-8", errors="replace") as f:
            rows = f.readlines()
        return self._parse_lines(rows)

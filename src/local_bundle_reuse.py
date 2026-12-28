"""Per-download-run, verified local copies of missing raw bundles."""
from __future__ import annotations

import hashlib
import heapq
import os
import re
import stat
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from .bundle_renamer import checked_path, checked_root, rename_no_clobber, walk_bundles
from .config import staged_path

MAX_REUSE_SCAN_FILES = 100_000
MAX_REUSE_MD5_PROBES_PER_TARGET = 16


class LocalReuseCancelled(RuntimeError):
    """Translated to the downloader's cancellation type by the pipeline."""


@dataclass(frozen=True)
class LocalReuseHit:
    source_path: Path
    destination_path: Path
    size_bytes: int
    md5: str


def _legacy_names(name: str) -> Iterator[str]:
    lower = name.casefold()
    if lower.startswith("storydata_"):
        yield name[len("storydata_"):]
    elif lower.startswith("lipsyncothers_"):
        stripped = name[len("lipsyncothers_"):]
        yield stripped
        if stripped.casefold().startswith("lipsync_"):
            yield stripped[len("lipsync_"):]


class LocalBundleReuseIndex:
    def __init__(self, output_dir: Path, *, cancel_event: threading.Event | None = None):
        self._root = Path(output_dir).expanduser().absolute()
        self._cancel_event = cancel_event
        self._lock = threading.Lock()
        self._by_size: dict[int, list[Path]] | None = None
        self._cache: dict[tuple[Path, int, int], str] = {}
        self._cache_lock = threading.Lock()

    def _check(self) -> None:
        if self._cancel_event is not None and self._cancel_event.is_set():
            raise LocalReuseCancelled("Local bundle reuse cancelled")

    def _candidates(self, root: Path, dest: Path, size: int) -> Iterator[Path]:
        seen = {dest}
        for name in _legacy_names(dest.name):
            path = dest.with_name(name)
            if path not in seen and path.suffix.casefold() == ".unity3d":
                seen.add(path)
                yield path

        while not self._lock.acquire(timeout=0.1):
            self._check()
        try:
            if self._by_size is None:
                index: dict[int, list[Path]] = {}
                for path, _ in walk_bundles([root], MAX_REUSE_SCAN_FILES, self._check, strict=False):
                    self._check()
                    try:
                        info = path.lstat()
                    except OSError:
                        continue
                    if info.st_size > 0 and stat.S_ISREG(info.st_mode):
                        index.setdefault(info.st_size, []).append(path)
                self._by_size = index
            paths = self._by_size.get(size, ())
        finally:
            self._lock.release()

        def rank(path: Path) -> tuple[bool, bool, str]:
            self._check()
            return path.parent != dest.parent, path.name.casefold() != dest.name.casefold(), path.as_posix()

        yield from heapq.nsmallest(
            MAX_REUSE_MD5_PROBES_PER_TARGET, (p for p in paths if p not in seen), key=rank
        )

    def _stream_md5(self, path: Path, size: int, output: BinaryIO | None = None) -> str | None:
        """A vanished, unreadable or changing source is a miss. Write errors propagate."""
        digest = hashlib.md5(usedforsecurity=False)
        total = 0
        try:
            source = path.open("rb")
        except OSError:
            return None
        with source:
            while True:
                self._check()
                try:
                    chunk = source.read(1024 * 1024)
                except OSError:
                    return None
                if not chunk:
                    break
                total += len(chunk)
                if total > size:
                    return None
                if output is not None:
                    output.write(chunk)
                digest.update(chunk)
        return digest.hexdigest() if total == size else None

    def _probe(self, path: Path, size: int, mtime_ns: int) -> str | None:
        key = (path, size, mtime_ns)
        with self._cache_lock:
            cached = self._cache.get(key)
        if cached is not None:
            return cached
        digest = self._stream_md5(path, size)
        if digest:
            with self._cache_lock:
                if len(self._cache) < MAX_REUSE_SCAN_FILES:
                    self._cache[key] = digest
        return digest

    def _publish(self, root: Path, hit: LocalReuseHit) -> bool:
        self._check()
        dest = hit.destination_path
        relative = dest.relative_to(root).as_posix()
        checked_path(root, relative)
        try:
            source = checked_path(root, hit.source_path.relative_to(root).as_posix())
            if not source.is_file():
                return False
        except (OSError, ValueError):
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        with staged_path(dest) as temp:
            with temp.open("wb") as output:
                if self._stream_md5(source, hit.size_bytes, output) != hit.md5:
                    return False
                output.flush()
                os.fsync(output.fileno())
            self._check()
            checked_path(root, relative)
            try:
                rename_no_clobber(temp, dest)
            except FileExistsError:
                winner = checked_path(root, relative)
                if not winner.is_file() or self._stream_md5(winner, hit.size_bytes) != hit.md5:
                    raise OSError(f"Concurrent destination failed verification: {dest}") from None
        return True

    def try_reuse_into(
        self, dest_path: Path, *, expected_size: int, expected_md5: str
    ) -> LocalReuseHit | None:
        dest = Path(dest_path).absolute()
        if (type(expected_size) is not int or expected_size <= 0
                or not isinstance(expected_md5, str) or not re.fullmatch(r"[0-9a-fA-F]{32}", expected_md5)
                or dest.suffix.casefold() != ".unity3d" or dest.exists()):
            return None
        self._check()
        try:
            root = checked_root(self._root)
            dest = checked_path(root, dest.relative_to(self._root).as_posix())
        except (OSError, ValueError):
            return None

        md5 = expected_md5.lower()
        probes = 0
        for path in self._candidates(root, dest, expected_size):
            self._check()
            try:
                path = checked_path(root, path.relative_to(root).as_posix())
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_size != expected_size:
                    continue
            except (OSError, ValueError):
                continue
            probes += 1
            if self._probe(path, expected_size, info.st_mtime_ns) == md5:
                hit = LocalReuseHit(path, dest, expected_size, md5)
                if self._publish(root, hit):
                    return hit
            if probes >= MAX_REUSE_MD5_PROBES_PER_TARGET:
                break
        self._check()
        return None

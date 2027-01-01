from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from collections.abc import Iterator, Sequence

from .path_safety import build_sqlite_file_uri


class MDB:
    __slots__ = ("_mdb", "_lock", "_closed", "_path")

    def __init__(self, path: str | Path) -> None:
        # check_same_thread=False allows safe reads from GUI background workers
        # while _lock serializes query execution.
        self._closed = True
        self._mdb: sqlite3.Connection | None = None
        self._path: Path | None = None
        self._lock = threading.Lock()
        resolved_path = Path(path).expanduser().resolve()
        self._path = resolved_path
        self._mdb = sqlite3.connect(
            build_sqlite_file_uri(resolved_path, mode="ro", resolve=False),
            uri=True,
            check_same_thread=False,
        )
        try:
            self._mdb.execute("PRAGMA query_only = ON")
            self._mdb.execute("PRAGMA trusted_schema = OFF")
        except BaseException:
            self._mdb.close()
            self._mdb = None
            raise
        self._closed = False

    @property
    def path(self) -> Path:
        if self._path is None:
            raise RuntimeError("Master database path is unavailable.")
        return self._path

    def fetchall(
        self, query: str, parameters: Sequence[object] = ()
    ) -> list[tuple]:
        """Execute a read-only query with bound parameters under the connection lock."""
        with self._lock:
            if self._closed or self._mdb is None:
                raise RuntimeError("The master database connection is closed.")
            return self._mdb.execute(query, tuple(parameters)).fetchall()

    def iter_batches(
        self,
        query: str,
        parameters: Sequence[object] = (),
        *,
        batch_size: int = 500,
    ) -> Iterator[list[tuple]]:
        """Yield bounded row batches without materializing the full result set."""
        active_batch_size = max(1, int(batch_size))
        with self._lock:
            if self._closed or self._mdb is None:
                raise RuntimeError("The master database connection is closed.")
            cursor = self._mdb.execute(query, tuple(parameters))
        try:
            while True:
                with self._lock:
                    if self._closed or self._mdb is None:
                        raise RuntimeError("The master database connection is closed.")
                    rows = cursor.fetchmany(active_batch_size)
                if not rows:
                    break
                yield rows
        finally:
            with self._lock:
                try:
                    cursor.close()
                except sqlite3.Error:
                    pass

    def close(self) -> None:
        with self._lock:
            if self._closed or self._mdb is None:
                return
            self._closed = True
            try:
                self._mdb.close()
            except sqlite3.Error:
                pass

    def __del__(self) -> None:
        if not getattr(self, "_closed", True):
            self.close()

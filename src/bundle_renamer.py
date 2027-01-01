"""Offline, in-place bundle name normalization and batch undo."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Any
from uuid import uuid4

from .asset_inventory import INVENTORY_FILENAME, update_bundle_local_paths
from .config import process_file_lock, staged_path
from .path_safety import resolve_output_path, validate_output_path_component

BUNDLE_RENAME_JOURNAL_FILENAME = ".kyouka_bundle_rename_journal.json"
BUNDLE_RENAME_SCHEMA_VERSION = 1
VALID_RENAME_MODES = ("auto", "storydata", "lipsyncothers")
MAX_RENAME_SCAN_ENTRIES = 100_000
MAX_JOURNAL_BYTES = 16 * 1024 * 1024
_GAME_DIRS = {"princessconnectredive_data", "priconner_data"}
_CHUNK = 1024 * 1024


class BundleRenameCancelled(RuntimeError):
    """A cooperative cancellation between files or hash chunks."""


@dataclass(frozen=True)
class PlannedRename:
    source_rel: str
    destination_rel: str
    family: str
    status: str
    reason: str = ""


@dataclass(frozen=True)
class RenamePlan:
    root: Path
    mode: str
    items: tuple[PlannedRename, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RevertEntryPlan:
    source_rel: str
    destination_rel: str
    family: str
    expected_size: int
    expected_sha256: str
    status: str
    reason: str = ""


@dataclass(frozen=True)
class RevertPlan:
    root: Path
    batch_id: str
    journal_path: Path
    items: tuple[RevertEntryPlan, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RenameExecutionRow:
    source_rel: str
    destination_rel: str
    family: str
    status: str
    size_bytes: int | None = None
    sha256: str | None = None
    reason: str = ""


@dataclass(frozen=True)
class RenameReport:
    command: str
    dry_run: bool
    outcome: str
    root: Path
    mode: str
    batch_id: str | None
    journal_path: Path | None
    counts: dict[str, int]
    items: tuple[RenameExecutionRow, ...]
    warnings: tuple[str, ...]
    error: str | None = None

    def to_json_dict(self, application_version: str) -> dict[str, Any]:
        payload = asdict(self)
        payload.update(
            schema_version=BUNDLE_RENAME_SCHEMA_VERSION,
            application_version=application_version,
            root=str(self.root),
            journal_path=str(self.journal_path) if self.journal_path else None,
            items=list(payload["items"]),
            warnings=list(self.warnings),
        )
        return payload


def _check(event: Event | None) -> None:
    if event is not None and event.is_set():
        raise BundleRenameCancelled("Bundle rename cancelled")


def is_redirect(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _is_game(path: Path) -> bool:
    return path.name.casefold() in _GAME_DIRS or any(
        os.path.lexists(path / marker) for marker in ("UnityPlayer.dll", "GameAssembly.dll", *_GAME_DIRS)
    )


def checked_root(root: Path | str) -> Path:
    if not str(root).strip():
        raise ValueError("Select a nonempty bundle directory")
    path = Path(root).expanduser().absolute()
    if ".." in path.parts:
        raise ValueError("Parent traversal is not allowed in a bundle root")
    for parent in (*reversed(path.parents), path):
        if is_redirect(parent) or _is_game(parent):
            raise ValueError(f"Refusing linked or game directory: {parent}")
    if not path.is_dir():
        raise NotADirectoryError(path)
    return path.resolve(strict=True)


def checked_path(root: Path, relative: str) -> Path:
    """Check the original spelling before any helper resolves through a link."""
    path = root
    for part in relative.split("/"):
        validate_output_path_component(part)
        if len(part.encode("utf-16-le")) > 510 or (os.name != "nt" and len(os.fsencode(part)) > 255):
            raise ValueError(f"Overlong filename: {part}")
        if is_redirect(path) or _is_game(path):
            raise ValueError(f"Refusing linked or game directory: {path}")
        path /= part
    if is_redirect(path):
        raise ValueError(f"Refusing linked path: {path}")
    if os.name == "nt" and len(str(path).encode("utf-16-le")) >= 520:
        raise ValueError(f"Overlong Windows path: {path}")
    return resolve_output_path(root, relative)


def walk_bundles(
    starts: list[Path], limit: int, check: Callable[[], None], *, strict: bool
) -> Iterator[tuple[Path, set[str]]]:
    """Share a bounded walk. A partial search is acceptable only for reuse."""
    pending = list(starts)
    while pending:
        check()
        directory = pending.pop()
        try:
            if is_redirect(directory) or _is_game(directory):
                continue
            siblings: set[str] = set()
            files: list[Path] = []
            with os.scandir(directory) as entries:
                for entry in entries:
                    check()
                    if limit <= 0:
                        if strict:
                            raise ValueError("Bundle scan limit exceeded. Select a smaller folder.")
                        break
                    limit -= 1
                    name = entry.name.casefold()
                    if strict:
                        siblings.add(name)
                    path = Path(entry.path)
                    if entry.is_symlink() or (os.name == "nt" and is_redirect(path)):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(path)
                    elif name.endswith(".unity3d") and entry.is_file(follow_symlinks=False):
                        files.append(path)
            for path in files:
                yield path, siblings
            if not strict and not limit:
                return
        except OSError:
            if strict:
                raise


def _canonical(name: str, family: str) -> str:
    lower = name.casefold()
    if lower.startswith(family + "_"):
        return name
    if family == "lipsyncothers" and not lower.startswith("lipsync_"):
        return "lipsyncothers_lipsync_" + name
    return family + "_" + name


def _plan_one(root: Path, path: Path, family: str, siblings: set[str]) -> PlannedRename:
    source = path.relative_to(root).as_posix()
    name = _canonical(path.name, family)
    target = path.with_name(name).relative_to(root).as_posix()
    row = PlannedRename(source, target, family, "rename")
    if any(path.name.casefold().startswith(f + "_") for f in VALID_RENAME_MODES[1:] if f != family):
        return replace(row, status="skipped_unsafe", reason="Already prefixed for another family")
    try:
        checked_path(root, source)
        if name == path.name:
            return replace(row, status="already_canonical")
        if name.casefold() in siblings:
            return replace(row, status="collision", reason="Destination already exists")
        checked_path(root, target)
    except (OSError, ValueError) as exc:
        return replace(row, status="skipped_unsafe", reason=str(exc))
    return row


def plan_bundle_renames(
    root: Path | str, *, mode: str = "auto", cancel_event: Event | None = None
) -> RenamePlan:
    _check(cancel_event)
    root = checked_root(root)
    if mode not in VALID_RENAME_MODES:
        raise ValueError(f"Unknown bundle family: {mode}")
    warnings: list[str] = []
    rows: list[PlannedRename] = []
    starts = []
    families = VALID_RENAME_MODES[1:] if mode == "auto" else (mode,)
    for family in families:
        start = checked_path(root, f"a/{family}") if mode == "auto" else root
        if not start.is_dir():
            warnings.append(f"Missing folder: {start}")
            continue
        starts.append(start)
    for path, siblings in walk_bundles(
        starts, MAX_RENAME_SCAN_ENTRIES, lambda: _check(cancel_event), strict=True
    ):
        _check(cancel_event)
        family = path.relative_to(root).parts[1] if mode == "auto" else mode
        rows.append(_plan_one(root, path, family, siblings))
    targets = Counter(r.destination_rel.casefold() for r in rows if r.status == "rename")
    items = tuple(
        replace(row, status="collision", reason="Multiple sources have the same destination")
        if row.status == "rename" and targets[row.destination_rel.casefold()] > 1 else row
        for row in sorted(rows, key=lambda r: r.source_rel)
    )
    return RenamePlan(root, mode, items, tuple(warnings))


def rename_no_clobber(src: Path, dst: Path) -> None:
    """Never replace an occupied name, even if a competing writer wins."""
    if is_redirect(src) or not src.is_file():
        raise ValueError(f"Not a regular file: {src}")
    if os.name == "nt":
        os.rename(src, dst)
    else:
        os.link(src, dst)
        # If unlink fails, leave both names intact for inspection.
        os.unlink(src)


def _fingerprint(path: Path, event: Event | None) -> tuple[int, str]:
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Not a regular file: {path}")
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        while chunk := stream.read(_CHUNK):
            _check(event)
            size += len(chunk)
            digest.update(chunk)
    after = path.lstat()
    if (not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns
            or before.st_size != size or after.st_size != size):
        raise OSError(f"File changed during hashing: {path}")
    return size, digest.hexdigest()


def _journal(root: Path) -> Path:
    path = checked_path(root, BUNDLE_RENAME_JOURNAL_FILENAME)
    if path.exists() and not path.is_file():
        raise ValueError("Invalid bundle journal path")
    return path


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": BUNDLE_RENAME_SCHEMA_VERSION, "batches": []}
    with path.open("rb") as stream:
        data = stream.read(MAX_JOURNAL_BYTES + 1)
    if len(data) > MAX_JOURNAL_BYTES:
        raise ValueError("Bundle journal exceeds the size limit")
    doc = json.loads(data.decode("utf-8"))
    if (not isinstance(doc, dict) or doc.get("schema_version") != BUNDLE_RENAME_SCHEMA_VERSION
            or not isinstance(doc.get("batches"), list)):
        raise ValueError("Unsupported bundle journal")
    ids = set()
    for batch in doc["batches"]:
        if (not isinstance(batch, dict) or not isinstance(batch.get("batch_id"), str)
                or not batch["batch_id"] or batch["batch_id"] in ids
                or batch.get("mode") not in VALID_RENAME_MODES
                or not isinstance(batch.get("entries"), list)
                or len(batch["entries"]) > MAX_RENAME_SCAN_ENTRIES):
            raise ValueError("Invalid bundle journal batch")
        ids.add(batch["batch_id"])
        for entry in batch["entries"]:
            if (not isinstance(entry, dict) or type(entry.get("size_bytes")) is not int
                    or entry["size_bytes"] < 0 or not all(isinstance(entry.get(k), str)
                    for k in ("source_rel", "destination_rel", "family", "sha256"))
                    or not re.fullmatch("[0-9a-f]{64}", entry["sha256"])):
                raise ValueError("Invalid bundle journal entry")
    return doc


def _encode(value: Any) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


def _save(path: Path, doc: dict[str, Any]) -> None:
    _journal(path.parent)
    if not doc["batches"]:
        path.unlink(missing_ok=True)
        return
    data = _encode(doc)
    if len(data) > MAX_JOURNAL_BYTES:
        raise ValueError("Bundle journal exceeds the size limit")
    with staged_path(path) as temp:
        with temp.open("wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)


def _select(doc: dict[str, Any], batch_id: str | None) -> dict[str, Any]:
    for batch in reversed(doc["batches"]):
        if batch_id is None or batch["batch_id"] == batch_id:
            return batch
    raise ValueError(f"No bundle rename batch found: {batch_id or 'latest'}")


def _revert_rows(
    root: Path, batch: dict[str, Any], event: Event | None
) -> Iterator[RevertEntryPlan]:
    siblings: dict[Path, set[str]] = {}
    remaining = MAX_RENAME_SCAN_ENTRIES
    for entry in reversed(batch["entries"]):
        _check(event)
        src, dst, family = entry["source_rel"], entry["destination_rel"], entry["family"]
        row = RevertEntryPlan(src, dst, family, entry["size_bytes"], entry["sha256"], "revert")
        try:
            if (family not in VALID_RENAME_MODES[1:] or batch["mode"] not in ("auto", family)
                    or (batch["mode"] == "auto" and not src.startswith(f"a/{family}/"))
                    or not src.casefold().endswith(".unity3d") or src == dst
                    or src.rpartition("/")[0] != dst.rpartition("/")[0]
                    or _canonical(src.split("/")[-1], family) != dst.split("/")[-1]):
                raise ValueError("Invalid journal name mapping")
            if any(src.split("/")[-1].casefold().startswith(f + "_") for f in VALID_RENAME_MODES[1:]):
                raise ValueError("Original name is already prefixed")
            original = checked_path(root, src)
            current = checked_path(root, dst)
            if not current.is_file():
                yield replace(row, status="missing", reason="Renamed file is missing")
                continue
            if current.parent not in siblings:
                names: set[str] = set()
                with os.scandir(current.parent) as entries:
                    for item in entries:
                        _check(event)
                        if remaining <= 0:
                            raise ValueError("Revert scan limit exceeded")
                        remaining -= 1
                        names.add(item.name.casefold())
                siblings[current.parent] = names
            if original.name.casefold() in siblings[current.parent]:
                yield replace(row, status="collision", reason="Original name is occupied")
                continue
            if (current.stat().st_size != row.expected_size
                    or _fingerprint(current, event) != (row.expected_size, row.expected_sha256)):
                yield replace(row, status="modified_skip", reason="Size or SHA-256 changed")
                continue
        except (OSError, ValueError) as exc:
            yield replace(row, status="skipped_unsafe", reason=str(exc))
            continue
        yield row


def plan_bundle_revert(
    root: Path | str, *, batch_id: str | None = None, cancel_event: Event | None = None
) -> RevertPlan:
    _check(cancel_event)
    root = checked_root(root)
    journal = _journal(root)
    batch = _select(_load(journal), batch_id)
    items = tuple(_revert_rows(root, batch, cancel_event))
    return RevertPlan(root, batch["batch_id"], journal, items, ())


def _row(item: PlannedRename | RevertEntryPlan) -> RenameExecutionRow:
    return RenameExecutionRow(
        item.source_rel, item.destination_rel, item.family, item.status,
        item.expected_size if isinstance(item, RevertEntryPlan) else None,
        item.expected_sha256 if isinstance(item, RevertEntryPlan) else None,
        item.reason,
    )


def preview_report(plan: RenamePlan | RevertPlan) -> RenameReport:
    undo = isinstance(plan, RevertPlan)
    return RenameReport(
        "revert_bundle_names" if undo else "normalize_bundle_names", True, "ok", plan.root,
        "revert" if undo else plan.mode, plan.batch_id if undo else None,
        plan.root / BUNDLE_RENAME_JOURNAL_FILENAME,
        dict(Counter(item.status for item in plan.items)),
        tuple(_row(item) for item in plan.items), plan.warnings,
    )


def _execute(
    root: Path, mode: str, plan: RenamePlan | None, batch_id: str | None,
    inventory_root: Path | str | None, event: Event | None,
) -> RenameReport:
    undo = plan is None
    journal = _journal(root)
    lock = checked_path(root, journal.name + ".lock")
    rows: list[RenameExecutionRow] = []
    warnings = list(plan.warnings) if plan is not None else []
    moves: list[tuple[int, Path, Path, int, str]] = []
    completed: set[int] = set()
    outcome = "ok"
    error = None

    # Serialize the read/modify/write cycle. Previews never create the lock.
    with process_file_lock(lock):
        _check(event)
        journal = _journal(root)
        with staged_path(journal) as probe:
            probe.write_bytes(b"{}")
        corrupt = False
        try:
            doc = _load(journal)
        except (json.JSONDecodeError, UnicodeDecodeError):
            if undo:
                raise
            corrupt = True
            doc = {"schema_version": BUNDLE_RENAME_SCHEMA_VERSION, "batches": []}
        if plan is None:
            batch = _select(doc, batch_id)
            batch_id = batch["batch_id"]
            items = _revert_rows(root, batch, event)
        else:
            now = datetime.now(timezone.utc)  # noqa: UP017
            batch = {
                "batch_id": now.strftime("%Y%m%dT%H%M%SZ_") + uuid4().hex[:12],
                "created_at_utc": now.isoformat(), "mode": mode, "entries": [],
            }
            doc["batches"].append(batch)
            used = len(_encode(doc))
            items = iter(plan.items)
        try:
            for index, item in enumerate(items):
                _check(event)
                row = _row(item)
                if row.status not in ("rename", "revert"):
                    rows.append(row)
                    if row.status != "already_canonical":
                        outcome = "partial"
                    continue
                try:
                    src = checked_path(root, row.source_rel)
                    dst = checked_path(root, row.destination_rel)
                    if isinstance(item, RevertEntryPlan):
                        src, dst = dst, src
                        size, digest = item.expected_size, item.expected_sha256
                    else:
                        size, digest = _fingerprint(src, event)
                        entry = {
                            "source_rel": row.source_rel, "destination_rel": row.destination_rel,
                            "family": row.family, "size_bytes": size, "sha256": digest,
                        }
                        cost = len(_encode(entry)) + bool(batch["entries"])
                        if used + cost > MAX_JOURNAL_BYTES:
                            raise ValueError("No room in the undo journal for this move")
                    _check(event)
                    rename_no_clobber(src, dst)
                except (OSError, ValueError) as exc:
                    status = "collision" if isinstance(exc, FileExistsError) else "error"
                    rows.append(replace(row, status=status, reason=str(exc)))
                    outcome = "partial"
                    continue
                if undo:
                    completed.add(len(batch["entries"]) - 1 - index)
                else:
                    batch_id = batch["batch_id"]
                    batch["entries"].append(entry)
                    used += cost
                moves.append((len(rows), src, dst, size, digest))
                rows.append(replace(row, status="reverted" if undo else "renamed",
                                    size_bytes=size, sha256=digest))
        except (BundleRenameCancelled, KeyboardInterrupt):
            outcome = "cancelled"
        finally:
            if moves:
                if undo:
                    batch["entries"] = [
                        e for i, e in enumerate(batch["entries"]) if i not in completed
                    ]
                    if not batch["entries"]:
                        doc["batches"].remove(batch)
                corrupt_backup: Path | None = None
                try:
                    if corrupt:
                        backup = journal.with_name(f"{journal.name}.corrupt.{batch_id}.bak")
                        rename_no_clobber(journal, backup)
                        corrupt_backup = backup
                    _save(journal, doc)
                except (OSError, ValueError) as exc:
                    if corrupt_backup is not None:
                        try:
                            rename_no_clobber(corrupt_backup, journal)
                        except (OSError, ValueError) as restore_error:
                            warnings.append(f"Could not restore journal from {corrupt_backup}: {restore_error}")
                    stuck_moves = []
                    for move in reversed(moves):
                        row_index, src, dst, _, _ = move
                        try:
                            rename_no_clobber(dst, src)
                        except (OSError, ValueError) as rollback_error:
                            stuck_moves.append(move)
                            warnings.append(f"Could not roll back {dst} to {src}: {rollback_error}")
                        else:
                            rows[row_index] = replace(
                                rows[row_index], status="error", reason="Rolled back after journal save failure"
                            )
                    outcome = "partial" if stuck_moves else "error"
                    if not undo and not stuck_moves:
                        batch_id = None
                    error = (
                        f"Could not save undo journal: {exc}. Rolled back {len(moves) - len(stuck_moves)} "
                        f"of {len(moves)} moves; {len(stuck_moves)} unrecovered."
                    )
                    moves = list(reversed(stuck_moves))
                else:
                    if corrupt_backup is not None:
                        warnings.append(f"Corrupt journal preserved at {corrupt_backup}")
                if moves:
                    try:
                        directory = checked_root(inventory_root or root)
                        db = checked_path(directory, INVENTORY_FILENAME)
                        update_bundle_local_paths(db, [(src, dst, n, sha) for _, src, dst, n, sha in moves])
                    except (OSError, ValueError, sqlite3.Error) as exc:
                        warnings.append(f"Inventory path update failed: {exc}")

    return RenameReport(
        "revert_bundle_names" if undo else "normalize_bundle_names", False, outcome, root,
        mode, batch_id, journal, dict(Counter(r.status for r in rows)),
        tuple(rows), tuple(warnings), error,
    )


def apply_bundle_renames(
    root: Path | str, *, mode: str = "auto", plan: RenamePlan | None = None,
    inventory_root: Path | str | None = None, cancel_event: Event | None = None,
) -> RenameReport:
    current = plan_bundle_renames(root, mode=mode, cancel_event=cancel_event)
    if plan is not None and plan != current:
        raise ValueError("Rename preview changed. Preview the folder again.")
    return _execute(current.root, mode, current, None, inventory_root, cancel_event)


def revert_bundle_renames(
    root: Path | str, *, batch_id: str | None = None,
    inventory_root: Path | str | None = None, cancel_event: Event | None = None,
) -> RenameReport:
    _check(cancel_event)
    return _execute(checked_root(root), "revert", None, batch_id, inventory_root, cancel_event)

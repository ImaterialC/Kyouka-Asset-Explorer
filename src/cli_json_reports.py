"""Stdlib-only JSON contracts, sanitization, and conversion output tracking for CLI reports."""
from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from .path_safety import _normalize_resolved_path

LIST_BUNDLES_SCHEMA_VERSION = 1
SYNC_BUNDLES_SCHEMA_VERSION = 1

MAX_BUNDLE_LIST_BYTES = 2 * 1024 * 1024
MAX_BUNDLE_LIST_ENTRIES = 10_000
_MAX_CAPTURED_OUTPUTS = 4096

_MD5_RE = re.compile(r"^[0-9a-f]{32}$", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_POOL_PATH_RE = re.compile(r"/dl/pool/\S+", re.IGNORECASE)
_NON_ASCII_JP_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff\uff66-\uff9f]+")
_WHITESPACE_RE = re.compile(r"\s+")

_CANCEL_EXC_NAMES = frozenset(
    {
        "DownloadCancelledError",
        "VersionDetectionCancelled",
        "ExternalProcessCancelledError",
    }
)


def normalize_optional_md5(value: object) -> str | None:
    """Return a canonical lowercase 32-hex MD5 string, or None when absent/invalid."""
    text = str(value or "").strip().casefold()
    if text and _MD5_RE.fullmatch(text) is not None:
        return text
    return None


def normalize_optional_size(value: object) -> int | None:
    """Return a positive integer byte size, or None when unknown/non-positive."""
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if parsed > 0 else None


def safe_relative_posix(path: Path | str, root: Path | str) -> str | None:
    """Return a POSIX path relative to ``root`` iff ``path`` resolves strictly inside ``root``."""
    try:
        resolved_root = _normalize_resolved_path(Path(root).expanduser().resolve())
        resolved_path = _normalize_resolved_path(Path(path).expanduser().resolve())
        rel = resolved_path.relative_to(resolved_root)
    except (OSError, ValueError, RuntimeError):
        return None
    posix = rel.as_posix()
    if not posix or posix == "." or posix.startswith(("..", "/")):
        return None
    return posix


def sanitize_cli_error_message(
    message: str,
    *,
    redact_tokens: Sequence[str] = (),
    max_len: int = 500,
) -> str:
    """Redact URLs, CDN pool paths, explicit pool tokens, and bound error text length."""
    cleaned = str(message or "")
    cleaned = _URL_RE.sub("[redacted-url]", cleaned)
    cleaned = _POOL_PATH_RE.sub("[redacted-path]", cleaned)
    for token in redact_tokens:
        raw_token = str(token or "").strip()
        if len(raw_token) >= 6:
            cleaned = re.sub(re.escape(raw_token), "[redacted-token]", cleaned, flags=re.IGNORECASE)
    cleaned = _NON_ASCII_JP_RE.sub("[non-ascii]", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    if not cleaned:
        cleaned = "Unknown error."
    if len(cleaned) > max_len:
        cleaned = cleaned[: max(1, max_len - 3)].rstrip() + "..."
    return cleaned


@dataclass(frozen=True)
class CliJsonError:
    """Structured, sanitized error payload shared by list_bundles and sync_bundles."""

    stage: str
    cause_code: str
    retryable: bool | Literal["unknown"]
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "cause_code": self.cause_code,
            "retryable": self.retryable,
            "message": self.message,
        }


@dataclass(frozen=True)
class BundleInventoryEntry:
    """One literal manifest entry emitted by --list-bundles --json."""

    name: str
    raw_path: str
    manifest: str
    kind: str
    size_bytes: int | None
    content_md5: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "raw_path": self.raw_path,
            "manifest": self.manifest,
            "kind": self.kind,
            "size_bytes": self.size_bytes,
            "content_md5": self.content_md5,
        }


@dataclass(frozen=True)
class BundleInventoryResult:
    """Top-level result payload for --list-bundles --json."""

    status: str
    truth_version: str | None
    manifest_filter: str
    manifests_matched: tuple[str, ...]
    complete: bool
    entries: tuple[BundleInventoryEntry, ...] = ()
    warnings: tuple[str, ...] = ()
    error: CliJsonError | None = None

    def to_json_dict(self, *, application_version: str) -> dict[str, Any]:
        return {
            "schema_version": LIST_BUNDLES_SCHEMA_VERSION,
            "application_version": str(application_version),
            "command": "list_bundles",
            "status": self.status,
            "truth_version": self.truth_version,
            "manifest_filter": self.manifest_filter,
            "manifests_matched": list(self.manifests_matched),
            "complete": bool(self.complete),
            "count": len(self.entries),
            "entries": [entry.to_dict() for entry in self.entries],
            "warnings": list(self.warnings),
            "error": self.error.to_dict() if self.error is not None else None,
        }


@dataclass(frozen=True)
class IntegrityCheckReport:
    """Honest report of which integrity checks were actually performed and passed."""

    size_checked: bool
    md5_checked: bool
    passed: bool | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "size_checked": bool(self.size_checked),
            "md5_checked": bool(self.md5_checked),
            "passed": self.passed,
        }


@dataclass(frozen=True)
class BundleSyncItemResult:
    """Per-bundle download, integrity, and conversion result for --manifest ... --json."""

    name: str
    raw_path: str
    manifest: str
    kind: str
    size_bytes: int | None
    content_md5: str | None
    bundle_path: str | None
    download_status: str
    integrity_checks: IntegrityCheckReport
    conversion_status: str
    output_paths: tuple[str, ...] = ()
    error: CliJsonError | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "raw_path": self.raw_path,
            "manifest": self.manifest,
            "kind": self.kind,
            "size_bytes": self.size_bytes,
            "content_md5": self.content_md5,
            "bundle_path": self.bundle_path,
            "download_status": self.download_status,
            "integrity_checks": self.integrity_checks.to_dict(),
            "conversion_status": self.conversion_status,
            "output_paths": list(self.output_paths),
            "error": self.error.to_dict() if self.error is not None else None,
        }


@dataclass(frozen=True)
class BundleSyncReport:
    """Top-level result payload for --manifest ... --json."""

    status: str
    truth_version: str | None
    manifest_filter: str
    manifests_matched: tuple[str, ...]
    output_dir: str
    effective_settings: dict[str, Any]
    complete: bool
    results: tuple[BundleSyncItemResult, ...] = ()
    warnings: tuple[str, ...] = ()
    error: CliJsonError | None = None

    def to_json_dict(self, *, application_version: str) -> dict[str, Any]:
        matched = len(self.results)
        downloaded = sum(1 for item in self.results if item.download_status == "downloaded")
        reused = sum(1 for item in self.results if item.download_status == "reused_cache")
        skipped = sum(1 for item in self.results if item.download_status == "skipped")
        failed_downloads = sum(1 for item in self.results if item.download_status == "failed")
        converted = sum(1 for item in self.results if item.conversion_status == "written")
        failed_conversions = sum(1 for item in self.results if item.conversion_status == "failed")
        return {
            "schema_version": SYNC_BUNDLES_SCHEMA_VERSION,
            "application_version": str(application_version),
            "command": "sync_bundles",
            "status": self.status,
            "truth_version": self.truth_version,
            "manifest_filter": self.manifest_filter,
            "manifests_matched": list(self.manifests_matched),
            "output_dir": self.output_dir,
            "effective_settings": dict(self.effective_settings),
            "match_count": matched,
            "complete": bool(self.complete),
            "summary": {
                "matched": matched,
                "downloaded": downloaded,
                "reused": reused,
                "converted": converted,
                "skipped": skipped,
                "failed_downloads": failed_downloads,
                "failed_conversions": failed_conversions,
            },
            "results": [item.to_dict() for item in self.results],
            "warnings": list(self.warnings),
            "error": self.error.to_dict() if self.error is not None else None,
        }


def _mro_names(exc: BaseException) -> set[str]:
    return {cls.__name__ for cls in type(exc).__mro__}


def classify_exception(
    exc: BaseException,
    *,
    default_stage: str = "download",
    redact_tokens: Sequence[str] = (),
) -> CliJsonError:
    """Map an exception into a deterministic, sanitized CliJsonError without importing requests."""
    names = _mro_names(exc)
    raw_msg = str(exc).strip() or type(exc).__name__
    safe_msg = sanitize_cli_error_message(raw_msg, redact_tokens=redact_tokens)

    if isinstance(exc, KeyboardInterrupt) or bool(names & _CANCEL_EXC_NAMES):
        return CliJsonError(
            stage="cancelled",
            cause_code="cancelled",
            retryable=False,
            message=safe_msg,
        )
    if "IncompleteTransferError" in names:
        return CliJsonError(
            stage=default_stage, cause_code="transport_error", retryable=True, message=safe_msg,
        )
    if "DownloadIntegrityError" in names:
        return CliJsonError(
            stage="integrity",
            cause_code="integrity_mismatch",
            retryable=False,
            message=safe_msg,
        )
    if "DownloadSizeLimitExceeded" in names:
        return CliJsonError(
            stage=default_stage,
            cause_code="bad_request",
            retryable=False,
            message=safe_msg,
        )
    if "HTTPError" in names:
        response = getattr(exc, "response", None)
        status_code = getattr(response, "status_code", None)
        if isinstance(status_code, int) and 400 <= status_code < 500 and status_code not in {408, 425, 429}:
            return CliJsonError(
                stage=default_stage,
                cause_code="bad_request",
                retryable=False,
                message=safe_msg,
            )
        return CliJsonError(
            stage=default_stage,
            cause_code="transport_error",
            retryable=True,
            message=safe_msg,
        )
    if "RequestException" in names or "TimeoutError" in names or "ConnectionError" in names:
        return CliJsonError(
            stage=default_stage,
            cause_code="transport_error",
            retryable=True,
            message=safe_msg,
        )
    if isinstance(exc, OSError):
        return CliJsonError(
            stage="io",
            cause_code="output_io_error",
            retryable="unknown",
            message=safe_msg,
        )
    if default_stage == "request" and isinstance(exc, ValueError):
        return CliJsonError(
            stage="request",
            cause_code="bad_request",
            retryable=False,
            message=safe_msg,
        )
    if default_stage == "conversion":
        retryable: bool | Literal["unknown"] = not isinstance(exc, ValueError)
        return CliJsonError(
            stage="conversion",
            cause_code="conversion_error",
            retryable=retryable,
            message=safe_msg,
        )
    return CliJsonError(
        stage=default_stage,
        cause_code="unknown",
        retryable="unknown",
        message=safe_msg,
    )


def classify_conversion_error_messages(
    messages: Sequence[str],
    *,
    redact_tokens: Sequence[str] = (),
) -> CliJsonError:
    """Build a sanitized conversion CliJsonError from worker error strings."""
    joined = "; ".join(str(msg).strip() for msg in messages if str(msg).strip())
    safe_msg = sanitize_cli_error_message(
        joined or "Conversion failed.",
        redact_tokens=redact_tokens,
    )
    lowered = safe_msg.casefold()
    retryable: bool | Literal["unknown"] = not any(
        marker in lowered
        for marker in (
            "not installed",
            "was not found",
            "refusing to load non-unity",
            "unknown assetbundle content profile",
            "invalid regular expression",
        )
    )
    return CliJsonError(
        stage="conversion",
        cause_code="conversion_error",
        retryable=retryable,
        message=safe_msg,
    )


def load_bundle_name_list(path: str | Path) -> frozenset[str]:
    """Read a bounded UTF-8 newline-delimited file of exact literal bundle names."""
    target = Path(path).expanduser()
    if not target.exists():
        raise ValueError(f"Bundle list file was not found: {target}")
    if not target.is_file():
        raise ValueError(f"Bundle list path is not a regular file: {target}")
    try:
        file_size = target.stat().st_size
    except OSError as exc:
        raise ValueError(f"Unable to read bundle list file: {exc}") from exc
    if file_size > MAX_BUNDLE_LIST_BYTES:
        raise ValueError(
            f"Bundle list file exceeds the maximum allowed size of {MAX_BUNDLE_LIST_BYTES:,} bytes."
        )
    try:
        raw_text = target.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"Unable to decode UTF-8 bundle list file: {exc}") from exc

    names: list[str] = []
    seen: set[str] = set()
    for line in raw_text.splitlines():
        entry = line.strip()
        if not entry:
            continue
        if len(names) >= MAX_BUNDLE_LIST_ENTRIES and entry not in seen:
            raise ValueError(
                f"Bundle list file exceeds the maximum allowed limit of {MAX_BUNDLE_LIST_ENTRIES:,} entries."
            )
        if entry not in seen:
            seen.add(entry)
            names.append(entry)
    if not names:
        raise ValueError("Bundle list file contains no bundle names.")
    return frozenset(names)


@dataclass
class ConversionOutputCapture:
    """Bounded per-worker capture of newly written and existing-skipped derivative paths."""

    written: list[str] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)


_CONVERSION_OUTPUT_CAPTURE: ContextVar[ConversionOutputCapture | None] = ContextVar(
    "cli_conversion_output_capture",
    default=None,
)


@contextmanager
def capture_conversion_outputs() -> Iterator[ConversionOutputCapture]:
    """Capture derivative paths written or skipped-existing within the current worker call."""
    capture = ConversionOutputCapture()
    token = _CONVERSION_OUTPUT_CAPTURE.set(capture)
    try:
        yield capture
    finally:
        _CONVERSION_OUTPUT_CAPTURE.reset(token)


def record_written_output(path: Path) -> None:
    """Record a newly written derivative file when conversion output capture is active."""
    capture = _CONVERSION_OUTPUT_CAPTURE.get()
    if capture is None or len(capture.written) >= _MAX_CAPTURED_OUTPUTS:
        return
    try:
        capture.written.append(str(path.absolute()))
    except OSError:
        return


def record_existing_output(path: Path) -> None:
    """Record an existing derivative file skipped without overwrite when capture is active."""
    capture = _CONVERSION_OUTPUT_CAPTURE.get()
    if capture is None or len(capture.existing) >= _MAX_CAPTURED_OUTPUTS:
        return
    try:
        capture.existing.append(str(path.absolute()))
    except OSError:
        return

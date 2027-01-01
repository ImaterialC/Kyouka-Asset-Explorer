from __future__ import annotations

import errno
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path, PureWindowsPath
from typing import Any, TypeVar

from .bundle_content_index import BundleContentProfile

_SETTINGS_LOCK = threading.RLock()
_UNITYPY_CONFIG_LOCK = threading.Lock()
_UNITYPY_CONFIGURED = False
DEFAULT_FALLBACK_UNITY_VERSION = "6000.0.58f2"

# Check package availability without importing heavy UnityPy C-extensions at startup.
HAS_UNITYPY = importlib.util.find_spec("UnityPy") is not None


@contextmanager
def process_file_lock(
    lock_path: Path, *, timeout: float | None = 30.0, cancel_event: threading.Event | None = None,
) -> Iterator[None]:
    """Lock a persistent sidecar. Removing it could split writers across inodes."""
    deadline = None if timeout is None else time.monotonic() + timeout
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
        else:
            import fcntl

        first_attempt = True
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError(f"Cancelled waiting for lock: {lock_path}")
            if not first_attempt and deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for lock: {lock_path}")
            first_attempt = False
            try:
                if os.name == "nt":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK, errno.EWOULDBLOCK):
                    raise
                delay = 0.05
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError(f"Timed out waiting for lock: {lock_path}") from exc
                    delay = min(delay, remaining)
                time.sleep(delay)
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


_T = TypeVar("_T")


def _retry_sharing_violation(operation: Callable[[], _T]) -> _T:
    for delay in (0.02, 0.03, 0.04, 0.05, 0.05):
        try:
            return operation()
        except PermissionError:
            if os.name != "nt":
                raise
            time.sleep(delay)
    return operation()


def read_text_with_retry(path: Path) -> str:
    return _retry_sharing_violation(lambda: path.read_text(encoding="utf-8"))


def replace_file_with_retry(src: Path, dst: Path) -> None:
    _retry_sharing_violation(lambda: os.replace(src, dst))


def unlink_with_retry(path: Path) -> None:
    _retry_sharing_violation(lambda: path.unlink(missing_ok=True))


def _parse_strict_int(raw: object) -> int | None:
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if isinstance(raw, str) and re.fullmatch(r"[+-]?[0-9]+", raw.strip()):
        try:
            return int(raw)
        except ValueError:
            return None
    return None


@contextmanager
def staged_path(target: Path) -> Iterator[Path]:
    """Reserve a unique sibling and close its handle before Path operations."""
    fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    temporary = Path(name)
    try:
        os.close(fd)
        yield temporary
    finally:
        unlink_with_retry(temporary)


def configure_unitypy() -> bool:
    """Apply UnityPy fallback settings lazily on first actual Unity bundle use."""
    global HAS_UNITYPY, _UNITYPY_CONFIGURED
    if _UNITYPY_CONFIGURED:
        return HAS_UNITYPY
    with _UNITYPY_CONFIG_LOCK:
        if _UNITYPY_CONFIGURED:
            return HAS_UNITYPY
        try:
            import UnityPy.config  # type: ignore[import]

            UnityPy.config.FALLBACK_UNITY_VERSION = DEFAULT_FALLBACK_UNITY_VERSION
            warnings.filterwarnings("ignore", module="UnityPy")
            HAS_UNITYPY = True
        except ImportError:
            HAS_UNITYPY = False
        _UNITYPY_CONFIGURED = True
        return HAS_UNITYPY


FROZEN = bool(getattr(sys, "frozen", False))
RESOURCE_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = Path(sys.executable).resolve().parent / "KyoukaData" if FROZEN else RESOURCE_ROOT
_PATH_FIELDS = ("output_dir", "vgmstream_path", "usmtoolkit_path", "typetree_path")


def legacy_master_candidates() -> tuple[Path, ...]:
    return () if FROZEN else (Path.cwd() / "master.db",)


def _portable_paths(values: dict[str, Any], *, loading: bool) -> dict[str, Any]:
    if FROZEN:
        for key in _PATH_FIELDS:
            value = values.get(key)
            if not isinstance(value, str) or not value.strip():
                continue
            try:
                windows = PureWindowsPath(value.strip())
                if (windows.drive and not windows.root) or ".." in windows.parts or "\x00" in value:
                    raise ValueError("Unsafe portable path")
                path = Path(value.strip()).expanduser()
                relative = not path.is_absolute()
                if relative:
                    if windows.anchor:
                        raise ValueError("Ambiguous portable path")
                    path = APP_ROOT / path
                root = APP_ROOT.resolve()
                resolved = path.resolve()
                inside = resolved.is_relative_to(root)
                if relative and not inside:
                    raise ValueError("Portable path escapes application directory")
                values[key] = str(resolved.relative_to(root) if inside and not loading else resolved)
            except (OSError, RuntimeError, ValueError):
                values.pop(key, None)
    return values


SETTINGS_PATH = APP_ROOT / "kyouka_config.json"
LEGACY_SETTINGS_PATH = APP_ROOT / "pae_config.json"

MASTER_DB_SOURCE_OFFICIAL_CDB = "official_cdb"
MASTER_DB_SOURCE_ROBO_NINON = "robo_ninon"
MASTER_DB_SOURCE_CUSTOM = "custom"
VALID_MASTER_DB_SOURCES = frozenset({
    MASTER_DB_SOURCE_OFFICIAL_CDB,
    MASTER_DB_SOURCE_ROBO_NINON,
    MASTER_DB_SOURCE_CUSTOM,
})
MASTER_DB_FILENAME = "master.db"
MASTER_CDB_DERIVED_FILENAME = "master_cdb_derived.db"


def usmtoolkit_adx_test_exe_path(usmtoolkit_path: Path | str) -> Path:
    """Return the vgmstream/test.exe path legacy UsmToolkit invokes for ADX audio."""
    return Path(usmtoolkit_path).expanduser().parent / "vgmstream" / "test.exe"


def get_master_db_path(
    settings: object | None = None,
    app_root: Path | None = None,
) -> Path:
    """Resolve the isolated active Master DB path for the configured provider.

    ``official_cdb`` uses ``master_cdb_derived.db`` so switching providers never
    clobbers an existing Robo Ninon or Custom ``master.db``.
    """
    root = Path(app_root) if app_root is not None else APP_ROOT
    source = str(
        getattr(settings, "master_db_source", MASTER_DB_SOURCE_OFFICIAL_CDB)
        or MASTER_DB_SOURCE_OFFICIAL_CDB
    ).strip()
    if source == MASTER_DB_SOURCE_OFFICIAL_CDB:
        return root / MASTER_CDB_DERIVED_FILENAME
    return root / MASTER_DB_FILENAME

SUPPORTED_IMAGE_FORMATS = frozenset({".png", ".webp", ".jpg"})

# Used only for sound/movie manifest entries whose declared size is unknown.
# The defaults include substantial headroom over the largest files observed in
# the 2026-11-30 public JP manifest sample; users may raise them in the config.
DEFAULT_MAX_UNKNOWN_SIZE_SOUND_BYTES = 512 * 1024 * 1024
DEFAULT_MAX_UNKNOWN_SIZE_MOVIE_BYTES = 2 * 1024 * 1024 * 1024
MAX_UNKNOWN_SIZE_MEDIA_DOWNLOAD_BYTES = 16 * 1024 * 1024 * 1024


def normalize_image_format(value: object) -> str:
    """Return a canonical, allowlisted extension; never accept path components."""
    if value is None:
        normalized = ".png"
    elif isinstance(value, str):
        normalized = value.strip().casefold() or ".png"
    else:
        raise ValueError("Image format must be a string.")

    if not normalized.startswith("."):
        normalized = "." + normalized
    if normalized not in SUPPORTED_IMAGE_FORMATS:
        choices = ", ".join(sorted(SUPPORTED_IMAGE_FORMATS))
        raise ValueError(f"Image format must be one of: {choices}.")
    return normalized

# Download threads are I/O-bound. Unity parsing/conversion uses separate
# processes and is more memory intensive, so its process ceiling stays lower.
MAX_DOWNLOAD_WORKERS = 12
MAX_CONVERSION_WORKERS = 8


def available_cpu_count() -> int:
    """Return CPUs available to this process, respecting OS affinity where possible."""
    process_count = getattr(os, "process_cpu_count", None)
    if callable(process_count):
        try:
            value = process_count()
            if value:
                return max(1, int(value))
        except OSError:
            pass

    affinity = getattr(os, "sched_getaffinity", None)
    if callable(affinity):
        try:
            return max(1, len(affinity(0)))
        except OSError:
            pass

    # Python 3.12 (the project's CI runtime) does not expose process_cpu_count.
    # On Windows, use the process affinity mask so constrained desktop/worker
    # processes do not assume every logical CPU is available.
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            get_process = kernel32.GetCurrentProcess
            get_process.restype = ctypes.c_void_p
            get_mask = kernel32.GetProcessAffinityMask
            get_mask.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_size_t),
                ctypes.POINTER(ctypes.c_size_t),
            ]
            get_mask.restype = ctypes.c_int
            process_mask = ctypes.c_size_t()
            system_mask = ctypes.c_size_t()
            if get_mask(
                get_process(),
                ctypes.byref(process_mask),
                ctypes.byref(system_mask),
            ):
                return max(1, int(process_mask.value).bit_count())
        except (AttributeError, OSError, TypeError, ValueError):
            pass
    return max(1, int(os.cpu_count() or 1))


def default_conversion_workers() -> int:
    """Use multiple cores by default without consuming every core on small hosts."""
    cpu_count = available_cpu_count()
    responsive_count = cpu_count if cpu_count <= 2 else cpu_count - 1
    return max(1, min(MAX_CONVERSION_WORKERS, responsive_count))


def runtime_state_path(filename: str, *, migrate: bool = True) -> Path:
    """Return an application-root path, adopting a legacy CWD file when present.

    Older versions wrote small runtime state files into the launcher's current
    working directory. The first access copies such a file beside the application
    and leaves the original intact as a recovery copy. If the application folder
    cannot be written, the legacy path is returned so existing workflows remain
    usable rather than failing solely because of the migration.
    """
    requested = Path(filename)
    if requested.is_absolute() or len(requested.parts) != 1 or requested.name in {"", ".", ".."}:
        raise ValueError("Runtime state filenames must be simple file names.")

    canonical = APP_ROOT / requested.name
    if FROZEN:
        return canonical
    legacy = Path.cwd() / requested.name
    if canonical.exists() or legacy.resolve() == canonical.resolve():
        return canonical

    if not migrate:
        return legacy if legacy.is_file() else canonical

    if not legacy.is_file():
        return canonical
    try:
        with process_file_lock(canonical.with_name(f".{canonical.name}.lock")):
            if canonical.exists() or not legacy.is_file():
                return canonical
            with staged_path(canonical) as temporary:
                shutil.copyfile(legacy, temporary)
                if os.name == "nt":
                    os.rename(temporary, canonical)
                else:
                    os.link(temporary, canonical)  # staged_path removes the temporary name
        return canonical
    except OSError:
        return canonical if canonical.exists() else legacy


class ManifestType(Enum):
    ASSET = "dl/Resources/%s/Jpn/AssetBundles/Windows/manifest/%s"
    MOVIE = "dl/Resources/%s/Jpn/Movie/PC/High/manifest/%s"
    SOUND = "dl/Resources/%s/Jpn/Sound/manifest/%s"


class AssetType(Enum):
    ASSET = "dl/pool/AssetBundles"
    MOVIE = "dl/pool/Movie"
    SOUND = "dl/pool/Sound"


class BundleType(Enum):
    TEXTURE_2D = "Texture2D"
    Sprite = "Sprite"
    TEXT_ASSET = "TextAsset"


class BundleSource(Enum):
    WEB = 0
    LOCAL = 1  # not implemented


class PricoHost(Enum):
    JP = "prd-priconne-redive.akamaized.net"
    EN = "assets-priconne-redive-us.akamaized.net"  # not implemented


class DownloadMode(str, Enum):
    """Behavior when a target file already exists locally."""

    SKIP = "skip"  # Skip if exists & matches manifest size; redownload if corrupt/size mismatch
    SKIP_ANY = "skip_any"  # Skip any non-empty existing file (fastest)
    REDOWNLOAD = "redownload"  # Always redownload and overwrite existing files


@dataclass
class Config:
    image_format: str = ".png"
    bundle_source: BundleSource = BundleSource.WEB
    host: PricoHost = PricoHost.JP
    usmtoolkit_path: Path = APP_ROOT / "usmtoolkit" / "UsmToolkit.exe"
    vgmstream_path: Path = APP_ROOT / "usmtoolkit" / "vgmstream" / "vgmstream-cli.exe"
    disable_multiprocessing: bool = False


@dataclass
class RuntimeSettings:
    """User-configurable settings loaded at startup (saved to kyouka_config.json)."""

    # Existing file handling: "skip" | "skip_any" | "redownload"
    download_mode: str = DownloadMode.SKIP.value

    # Conversion controls (manual opt-in at startup instead of auto-converting)
    enable_convert: bool = False
    convert_images: bool = True
    convert_text: bool = True
    convert_storydata: bool = True
    convert_spine: bool = False

    # Optional object-aware AssetBundle selection. Unknown bundles can be scanned
    # once and indexed, or skipped in strict cached-only mode.
    asset_content_profile: str = BundleContentProfile.ALL.value
    skip_unindexed_content_bundles: bool = False
    convert_audio: bool = False
    convert_video: bool = False
    image_format: str = ".png"
    flatten_extracted_output: bool = False
    prefix_extracted_filenames: bool = False

    # Stability & performance settings
    max_workers: int = 4
    # CPU-heavy parsing and conversion are independent from network download workers.
    max_convert_workers: int = field(default_factory=default_conversion_workers)
    # Settings migration marker: older releases hard-coded a default of two processes.
    worker_policy_version: int = 1
    connect_timeout: int = 15
    read_timeout: int = 45
    max_retries: int = 4
    converter_timeout: int = 180

    # Hard ceilings used only when a sound/movie manifest row declares no
    # positive expected size. Values are editable in kyouka_config.json.
    max_unknown_size_sound_bytes: int = DEFAULT_MAX_UNKNOWN_SIZE_SOUND_BYTES
    max_unknown_size_movie_bytes: int = DEFAULT_MAX_UNKNOWN_SIZE_MOVIE_BYTES

    # Optional pinned TruthVersion (None = auto-detect latest)
    version: int | None = None

    # Output folder and optional external tool paths
    output_dir: str = "."
    vgmstream_path: str = ""
    usmtoolkit_path: str = ""
    typetree_path: str = ""

    # Official Direct CDN (0003.cdb) is the built-in default Master DB provider
    # via the read-only derived SQLite adapter; Robo Ninon and Custom HTTPS URL
    # remain selectable fallback providers.
    master_db_source: str = MASTER_DB_SOURCE_OFFICIAL_CDB
    master_db_custom_url: str = ""

    # Opt-in window and system-tray UX preferences (defaults preserve classic close/focus behavior)
    minimize_to_tray_on_close: bool = False
    bring_to_front_on_finish: bool = False

    @property
    def mode(self) -> DownloadMode:
        try:
            return DownloadMode(self.download_mode)
        except (ValueError, TypeError):
            return DownloadMode.SKIP

    @property
    def overwrite(self) -> bool:
        return self.mode == DownloadMode.REDOWNLOAD

    @property
    def should_extract_unity(self) -> bool:
        return self.enable_convert and (
            self.convert_images or self.convert_text or self.convert_storydata or self.convert_spine
        )

    @property
    def should_convert_audio(self) -> bool:
        return self.enable_convert and self.convert_audio

    @property
    def should_convert_video(self) -> bool:
        return self.enable_convert and self.convert_video

    def resolve_output_dir(self) -> Path:
        """Resolve relative output paths against the application directory, not CWD."""
        raw = self.output_dir.strip() if isinstance(self.output_dir, str) else "."
        target = Path(raw or ".").expanduser()
        if not target.is_absolute():
            target = APP_ROOT / target
        return target.resolve()

    def get_master_db_path(self, app_root: Path | None = None) -> Path:
        """Return the isolated Master DB path for this settings instance's provider."""
        return get_master_db_path(self, app_root=app_root)

    def resolve_vgmstream_path(self) -> Path | None:
        candidates: list[Path] = []
        if isinstance(self.vgmstream_path, str) and self.vgmstream_path.strip():
            candidates.append(Path(self.vgmstream_path.strip()).expanduser())
        candidates.append(Config.vgmstream_path)
        for exe_name in ("vgmstream-cli", "vgmstream-cli.exe"):
            found = shutil.which(exe_name)
            if found:
                candidates.append(Path(found))
        for path in candidates:
            if path.is_file():
                return path.resolve()
        return None

    def resolve_usmtoolkit_path(self) -> Path | None:
        candidates: list[Path] = []
        if isinstance(self.usmtoolkit_path, str) and self.usmtoolkit_path.strip():
            candidates.append(Path(self.usmtoolkit_path.strip()).expanduser())
        candidates.append(Config.usmtoolkit_path)
        for exe_name in ("UsmToolkit", "UsmToolkit.exe"):
            found = shutil.which(exe_name)
            if found:
                candidates.append(Path(found))
        for path in candidates:
            if path.is_file():
                return path.resolve()
        return None

    def resolve_usmtoolkit_adx_vgmstream_path(
        self, usmtoolkit_path: Path | None = None
    ) -> Path | None:
        """Return vgmstream/test.exe beside UsmToolkit when present for ADX .usm audio."""
        resolved = usmtoolkit_path if usmtoolkit_path is not None else self.resolve_usmtoolkit_path()
        if resolved is None:
            return None
        candidate = usmtoolkit_adx_test_exe_path(resolved)
        if candidate.is_file():
            return candidate.resolve()
        return None

    def save(self, path: Path | None = None) -> None:
        """Atomically save settings to the stable application config location."""
        target = Path(path) if path is not None else SETTINGS_PATH
        self.image_format = normalize_image_format(self.image_format)
        lock = target.with_name(f".{target.name}.lock")
        with _SETTINGS_LOCK, process_file_lock(lock), staged_path(target) as temporary:
            temporary.write_text(
                json.dumps(_portable_paths(asdict(self), loading=False), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            replace_file_with_retry(temporary, target)

    @classmethod
    def load(cls, path: Path | None = None) -> "RuntimeSettings":
        """Load settings from the app directory, with legacy/CWD migration fallback."""
        with _SETTINGS_LOCK:
            return cls._load_locked(path)

    @classmethod
    def _load_locked(cls, path: Path | None) -> "RuntimeSettings":
        target = Path(path) if path is not None else SETTINGS_PATH
        candidates = [target]
        if target == SETTINGS_PATH:
            candidates.append(LEGACY_SETTINGS_PATH)
        if path is None and not FROZEN:
            # Older direct launches may have written the config in the launcher's CWD.
            cwd = Path.cwd()
            if cwd != APP_ROOT:
                candidates.extend((cwd / "kyouka_config.json", cwd / "pae_config.json"))
        source = next((candidate for candidate in candidates if candidate.is_file()), None)
        if source is None:
            return cls()
        try:
            raw_data = json.loads(read_text_with_retry(source), parse_int=_parse_strict_int)
            if not isinstance(raw_data, dict):
                return cls()
            raw: dict[str, Any] = raw_data
            valid = cls.__dataclass_fields__.keys()
            filtered = {k: v for k, v in raw.items() if k in valid}
            defaults = cls()

            # Config JSON is untrusted input. Sanitize each field independently so
            # one malformed preference does not crash startup or reset other valid
            # preferences from the same file.
            string_fields = (
                "download_mode",
                "asset_content_profile",
                "image_format",
                "output_dir",
                "vgmstream_path",
                "usmtoolkit_path",
                "typetree_path",
                "master_db_source",
                "master_db_custom_url",
            )
            for name in string_fields:
                value = filtered.get(name, getattr(defaults, name))
                if not isinstance(value, str) or (name in _PATH_FIELDS and "\x00" in value):
                    filtered[name] = getattr(defaults, name)

            _portable_paths(filtered, loading=True)
            boolean_fields = (
                "enable_convert",
                "convert_images",
                "convert_text",
                "convert_storydata",
                "convert_spine",
                "skip_unindexed_content_bundles",
                "convert_audio",
                "convert_video",
                "flatten_extracted_output",
                "prefix_extracted_filenames",
                "minimize_to_tray_on_close",
                "bring_to_front_on_finish",
            )
            for name in boolean_fields:
                if not isinstance(filtered.get(name, getattr(defaults, name)), bool):
                    filtered[name] = getattr(defaults, name)

            integer_fields = (
                "max_workers",
                "max_convert_workers",
                "worker_policy_version",
                "connect_timeout",
                "read_timeout",
                "max_retries",
                "converter_timeout",
                "max_unknown_size_sound_bytes",
                "max_unknown_size_movie_bytes",
            )
            for name in integer_fields:
                parsed = _parse_strict_int(filtered.get(name))
                filtered[name] = getattr(defaults, name) if parsed is None else parsed

            version = _parse_strict_int(filtered.get("version"))
            filtered["version"] = version if version is not None and version > 0 else None

            if "worker_policy_version" not in raw:
                # Upgrade the previous hard-coded default of two processes, but keep
                # a user-selected value from older config files intact.
                try:
                    old_worker_value = int(filtered.get("max_convert_workers", 2))
                except (TypeError, ValueError, OverflowError):
                    old_worker_value = 2
                if old_worker_value == 2:
                    filtered["max_convert_workers"] = default_conversion_workers()
                filtered["worker_policy_version"] = 1
            if filtered.get("download_mode") not in {mode.value for mode in DownloadMode}:
                filtered["download_mode"] = defaults.download_mode
            settings = cls(**filtered)
            settings.max_workers = max(1, min(MAX_DOWNLOAD_WORKERS, int(settings.max_workers)))
            settings.max_convert_workers = max(
                1,
                min(MAX_CONVERSION_WORKERS, available_cpu_count(), int(settings.max_convert_workers)),
            )
            settings.connect_timeout = max(3, int(settings.connect_timeout))
            settings.read_timeout = max(5, int(settings.read_timeout))
            settings.max_retries = max(0, min(10, int(settings.max_retries)))
            if settings.asset_content_profile not in BundleContentProfile.choices():
                settings.asset_content_profile = BundleContentProfile.ALL.value
            if settings.master_db_source not in VALID_MASTER_DB_SOURCES:
                settings.master_db_source = MASTER_DB_SOURCE_OFFICIAL_CDB
            if not isinstance(settings.master_db_custom_url, str):
                settings.master_db_custom_url = ""
            settings.converter_timeout = max(10, int(settings.converter_timeout))
            for cap_name in (
                "max_unknown_size_sound_bytes",
                "max_unknown_size_movie_bytes",
            ):
                cap_value = int(getattr(settings, cap_name))
                if cap_value <= 0:
                    cap_value = int(getattr(defaults, cap_name))
                setattr(
                    settings,
                    cap_name,
                    min(MAX_UNKNOWN_SIZE_MEDIA_DOWNLOAD_BYTES, cap_value),
                )
            try:
                settings.image_format = normalize_image_format(settings.image_format)
            except ValueError:
                # An invalid legacy image-format field must not reset other
                # otherwise-valid preferences from the same config file.
                settings.image_format = ".png"
            return settings
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return cls()

    @classmethod
    def for_legacy_api(cls) -> "RuntimeSettings":
        """Defaults matching original Dataminer() API for backward compatibility (example.py)."""
        return cls(
            download_mode=DownloadMode.SKIP.value,
            enable_convert=True,
            convert_images=True,
            convert_text=True,
            convert_storydata=True,
            convert_spine=True,
            convert_audio=True,
            convert_video=True,
            image_format=Config.image_format,
            max_workers=1 if Config.disable_multiprocessing else 4,
        )

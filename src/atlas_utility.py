"""Offline atlas operations on JSON / Spine text and PNG derivatives only."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import struct
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from itertools import chain
from pathlib import Path
from threading import Event
from typing import Any

from .path_safety import resolve_output_path, validate_output_path_component

_MAX_METADATA = 16 * 1024 * 1024
_MAX_PAGES = 64
_MAX_REGIONS = 8192
_MAX_NAME = 512
_MAX_ENTRIES = 16384
_MAX_DEPTH = 16
_MAX_SIDE = 8192
_MAX_PIXELS = 32_000_000
_MAX_TOTAL = 256_000_000
_MANIFEST = "atlas_slice_manifest.json"
_ZERO = (0, 0, 0, 0)
_Key = tuple[str, int]
_Quad = tuple[int, int, int, int]
_Path = str | Path


class AtlasCancelled(RuntimeError):
    """The caller requested cancellation before the operation completed."""


def _check(cancel: Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise AtlasCancelled("Atlas operation cancelled")


@dataclass(frozen=True)
class AtlasPage:
    name: str
    path: Path
    width: int
    height: int
    pma: bool = False


@dataclass(frozen=True)
class AtlasRegion:
    name: str
    index: int
    page: str
    x: int
    y: int
    width: int
    height: int
    rotation: int = 0
    # NGUI sides are left, top, right, bottom. Spine stores bottom-origin offsets.
    border: _Quad = _ZERO
    padding: _Quad = _ZERO
    trim: _Quad | None = None  # offset x, offset y, original width, original height
    derived_uv: tuple[float, float, float, float] | None = None

    @property
    def key(self) -> _Key:
        return self.name, self.index

    @property
    def box(self) -> _Quad:
        w, h = self.width, self.height
        if self.rotation in (90, 270):
            w, h = h, w
        return self.x, self.y, self.x + w, self.y + h

    @property
    def canvas(self) -> _Quad:
        """Return upright paste x, y, canvas width, height."""
        if self.trim is not None:
            x, bottom, w, h = self.trim
            return x, h - bottom - self.height, w, h
        left, top, right, bottom = self.padding
        return left, top, left + self.width + right, top + self.height + bottom


@dataclass(frozen=True)
class Atlas:
    format: str
    pages: tuple[AtlasPage, ...]
    regions: tuple[AtlasRegion, ...]
    atlas: str | None = None
    source_bundle: str | None = None
    texture_name: str | None = None
    pixel_size: float | None = None
    derived_uv_origin: str | None = None


@dataclass
class AtlasResult:
    operation: str
    counts: dict[str, int]
    details: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)


def _relative(name: str) -> str:
    if not isinstance(name, str) or not name.strip() or len(name) > _MAX_NAME:
        raise ValueError("Expected a nonempty atlas name of at most 512 characters")
    parts = name.replace("\\", "/").split("/")
    if len(parts) > _MAX_DEPTH:
        raise ValueError(f"Too many path components: {name!r}")
    for part in parts:
        validate_output_path_component(part)
        if len(part.encode("utf-8")) > 255:
            raise ValueError(f"Path component too long: {part!r}")
    return "/".join(parts)


def _link(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _local(value: _Path) -> Path:
    if not str(value).strip():
        raise ValueError("An explicit path is required")
    path = Path(value).expanduser().absolute()
    if _link(path):
        raise ValueError(f"Linked input or output is not allowed: {path}")
    return path.resolve()


def _child(root: Path, name: str) -> Path:
    relative = _relative(name)
    if _link(root):
        raise ValueError(f"Linked atlas root: {root}")
    path = resolve_output_path(root, relative)
    if os.name == "nt":
        too_long = len(str(path).encode("utf-16-le")) >= 2 * 260
    else:
        too_long = len(os.fsencode(path)) >= 4096
    if too_long:
        raise ValueError(f"Path is too long: {path}")
    current = root
    for part in relative.split("/"):
        current /= part
        if _link(current):
            raise ValueError(f"Linked atlas path: {current}")
    return path


def _file(path: Path, suffixes: tuple[str, ...]) -> None:
    validate_output_path_component(path.name)
    if not path.name.lower().endswith(suffixes) or _link(path) or not path.is_file():
        raise ValueError(f"Expected a regular {' or '.join(suffixes)} file: {path}")


def _unique_paths(names) -> None:
    files, folders = set(), set()
    for name in names:
        key = _relative(name).casefold()
        parents = {p.as_posix() for p in Path(key).parents if p != Path(".")}
        if key in files or key in folders or parents & files:
            raise ValueError(f"Conflicting atlas path: {name!r}")
        folders.update(parents)
        files.add(key)


def _read(path: Path) -> str:
    with path.open("rb") as stream:
        data = stream.read(_MAX_METADATA + 1)
    if len(data) > _MAX_METADATA:
        raise ValueError(f"Metadata exceeds 16 MiB: {path}")
    return data.decode("utf-8-sig")


def _json(text: str) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON field: {key[:100]!r}")
            result[key] = value
        return result

    try:
        obj = json.loads(text, object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError("JSON nesting too deep") from exc
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object")  # noqa: TRY004
    return obj


def _area(w: int, h: int) -> int:
    if not (0 < w <= _MAX_SIDE and 0 < h <= _MAX_SIDE and w * h <= _MAX_PIXELS):
        raise ValueError(f"Invalid or oversized image dimensions: {w} x {h}")
    return w * h


def _header(stream) -> tuple[int, int]:
    header = stream.read(33)
    if len(header) != 33 or not header.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"):
        raise ValueError(f"Invalid PNG header: {stream.name}")
    w, h, depth, color = struct.unpack_from(">IIBB", header, 16)
    depths = (1, 2, 4, 8) if color in (0, 3) else (8,)
    if depth not in depths or color not in (0, 2, 3, 4, 6):
        raise ValueError(f"Unsupported PNG format or bit depth {depth}: {stream.name}")
    _area(w, h)
    # APNG declares acTL before the first IDAT, even for a single frame.
    while stream.tell() <= _MAX_METADATA:
        chunk = stream.read(8)
        if len(chunk) != 8:
            break
        length, kind = struct.unpack(">I4s", chunk)
        if kind == b"IDAT":
            return w, h
        if kind == b"acTL":
            raise ValueError(f"Animated PNG is unsupported: {stream.name}")
        stream.seek(length + 4, os.SEEK_CUR)
    raise ValueError(f"Missing PNG image data or oversized header: {stream.name}")


def _page(name, path, size=(None, None), pma=False) -> AtlasPage:
    _file(path, (".png",))
    with path.open("rb") as stream:
        w, h = _header(stream)
    for expected, actual in zip(size, (w, h)):
        if expected is not None and (type(expected) is not int or expected != actual):
            raise ValueError(f"Page {name!r} expects {size}, got {w} x {h}")
    return AtlasPage(name, path, w, h, pma)


def _ngui_page(meta: Path, data: dict, override: _Path | None) -> AtlasPage:
    if override is not None:
        path = _local(override)
    else:
        suffix = ".atlas.json" if meta.name.lower().endswith(".atlas.json") else ".json"
        stem = meta.name[:-len(suffix)]
        candidates = {_child(meta.parent, stem + ".png")}
        hint = data.get("texture_name")
        if hint:
            if "/" in _relative(hint):
                raise ValueError("Expected a sibling texture name")
            candidates.add(_child(meta.parent, hint if hint.lower().endswith(".png") else hint + ".png"))
        matches = [item for item in candidates if item.is_file()]
        if len(matches) != 1:
            raise ValueError(f"Found {len(matches)} PNG candidates for {meta.name}, specify a page PNG")
        path = matches[0]
    return _page(path.name, path, (data.get("texture_width"), data.get("texture_height")))


def _ngui(meta: Path, text: str, override: _Path | None, cancel: Event | None) -> Atlas:
    data = _json(text)
    wrapper = data.get("MonoBehaviour")
    nested = isinstance(wrapper, dict) and "mSprites" in wrapper
    if sum(("sprites" in data, "mSprites" in data, nested)) != 1:
        raise ValueError("Expected exactly one supported NGUI sprite list")
    kyouka = "sprites" in data
    if kyouka:
        if (type(data.get("schema_version")) is not int or data["schema_version"] != 1
                or data.get("source_type") != "NGUI.UIAtlas"
                or data.get("coordinate_origin") != "top_left_pixels"):
            raise ValueError("Unsupported Kyouka UIAtlas schema or coordinate origin")
        sprites = data["sprites"]
    else:
        if nested:
            data = wrapper
        sprites = data["mSprites"]
    if not isinstance(sprites, list) or not 1 <= len(sprites) <= _MAX_REGIONS:
        raise ValueError("Expected 1 to 8192 sprites")
    if kyouka and (type(data.get("sprite_count")) is not int or data["sprite_count"] != len(sprites)):
        raise ValueError("Kyouka sprite_count does not match sprites")
    for key in ("atlas", "source_bundle", "texture_name", "derived_uv_origin"):
        value = data.get(key)
        if value is not None and (not isinstance(value, str) or len(value) > _MAX_NAME):
            raise ValueError(f"Invalid NGUI {key}")
    pixel_size = data.get("pixel_size" if kyouka else "mPixelSize")
    if pixel_size is not None and type(pixel_size) not in (int, float):
        raise ValueError("Invalid NGUI pixel size")
    page = _ngui_page(meta, data, override)
    regions = []
    for row in sprites:
        _check(cancel)
        if not isinstance(row, dict):
            raise ValueError("Invalid NGUI sprite entry")  # noqa: TRY004
        name = row.get("name")
        _relative(name)
        coords = tuple(row.get(k) for k in ("x", "y", "width", "height"))
        sides = tuple(row.get(prefix + side, 0) for prefix in ("border", "padding")
                      for side in ("Left", "Top", "Right", "Bottom"))
        if any(type(n) is not int or n < 0 for n in coords + sides):
            raise ValueError(f"Invalid NGUI pixel fields for {name!r}")
        uv = row.get("derived_uv") if kyouka else None
        if uv is not None:
            if not isinstance(uv, dict) or any(type(uv.get(k)) not in (int, float) for k in "uvwh"):
                raise ValueError(f"Invalid derived_uv for {name!r}")
            uv = tuple(uv[k] for k in "uvwh")
        regions.append(AtlasRegion(name, -1, page.name, *coords,
                                   border=sides[:4], padding=sides[4:], derived_uv=uv))
    return Atlas(
        "kyouka" if kyouka else "xuat", (page,), tuple(regions), data.get("atlas"),
        data.get("source_bundle"), data.get("texture_name"), pixel_size, data.get("derived_uv_origin"),
    )


def _numbers(value: str, count: int) -> tuple[int, ...]:
    parts = value.split(",", count)
    if len(parts) != count or any(not re.fullmatch(r"-?[0-9]{1,10}", p.strip()) for p in parts):
        raise ValueError(f"Expected {count} Spine integers, got {value[:100]!r}")
    return tuple(map(int, parts))


def _spine_region(page: str, name: str, fields: dict[str, str]) -> AtlasRegion:
    if "bounds" in fields:
        if "xy" in fields or "size" in fields:
            raise ValueError(f"Conflicting geometry for {name!r}")
        x, y, w, h = _numbers(fields["bounds"], 4)
    elif "xy" in fields and "size" in fields:
        x, y = _numbers(fields["xy"], 2)
        w, h = _numbers(fields["size"], 2)
    else:
        raise ValueError(f"Missing Spine geometry for {name!r}")

    if "offsets" in fields:
        if "orig" in fields or "offset" in fields:
            raise ValueError(f"Conflicting trim for {name!r}")
        trim = _numbers(fields["offsets"], 4)
    else:
        offset = _numbers(fields.get("offset", "0,0"), 2)
        orig = _numbers(fields["orig"], 2) if "orig" in fields else (w, h)
        trim = offset + orig
    rotation = {"false": 0, "true": 90, "0": 0, "90": 90, "180": 180, "270": 270, "360": 0}
    angle = fields.get("rotate", "false").lower()
    index, = _numbers(fields.get("index", "-1"), 1)
    if angle not in rotation or index < -1:
        raise ValueError(f"Invalid rotation or index for {name!r}")
    return AtlasRegion(name, index, page, x, y, w, h, rotation[angle], trim=trim)


def _sections(text: str, cancel: Event | None):
    """Yield one page or region heading with its recognized properties."""
    page_start = True
    heading = None
    fields = {}
    for raw in chain(io.StringIO(text, newline=None), ("",)):
        _check(cancel)
        line = raw.strip()
        if line and ":" in line:
            if heading is None:
                raise ValueError("Spine property without a page or region")
            key, value = map(str.strip, line.split(":", 1))
            if key in {"size", "pma", "xy", "bounds", "offsets", "offset", "orig", "rotate", "index"}:
                if key in fields:
                    raise ValueError(f"Duplicate {key} for {heading!r}")
                fields[key] = value
            continue
        if heading is not None:
            yield page_start, heading, fields
            page_start = False
            heading, fields = None, {}
        if not line:
            page_start = True
        else:
            _relative(line)
            heading = line


def _spine(meta: Path, text: str, override: _Path | None, cancel: Event | None) -> Atlas:
    declarations = []
    regions = []
    for is_page, name, fields in _sections(text, cancel):
        if is_page:
            if len(declarations) >= _MAX_PAGES or not name.lower().endswith(".png"):
                raise ValueError(f"Expected at most 64 PNG pages, got {name!r}")
            page_name = _relative(name)
            pma = fields.get("pma", "false").lower()
            if pma not in ("true", "false") or fields.keys() - {"size", "pma"}:
                raise ValueError(f"Invalid page properties for {name!r}")
            size = _numbers(fields["size"], 2) if "size" in fields else (None, None)
            declarations.append((page_name, size, pma == "true"))
        else:
            if len(regions) >= _MAX_REGIONS:
                raise ValueError("More than 8192 regions")
            regions.append(_spine_region(page_name, name, fields))
    if not regions:
        raise ValueError("Spine atlas contains no regions")
    _unique_paths(name for name, _, _ in declarations)
    if override is not None:
        if len(declarations) != 1:
            raise ValueError("Page override requires a single-page atlas")
        paths = [_local(override)]
    else:
        paths = [_child(meta.parent, name) for name, _, _ in declarations]
    missing = [name for (name, _, _), path in zip(declarations, paths) if not path.is_file()]
    if missing:
        raise ValueError(f"Missing Spine pages: {', '.join(missing)}")
    pages = []
    for (name, size, pma), path in zip(declarations, paths):
        _check(cancel)
        pages.append(_page(name, path, size, pma))
    return Atlas("spine", tuple(pages), tuple(regions))


def load_atlas(metadata: _Path, *, page: _Path | None = None, cancel: Event | None = None) -> Atlas:
    """Read derivative metadata and PNG headers without importing Pillow."""
    _check(cancel)
    path = _local(metadata)
    _file(path, (".json", ".atlas", ".atlas.txt"))
    parse = _ngui if path.suffix.lower() == ".json" else _spine
    atlas = parse(path, _read(path), page, cancel)
    pages = {item.name: item for item in atlas.pages}
    if sum(p.width * p.height for p in pages.values()) > _MAX_TOTAL:
        raise ValueError("Page pixel budget exceeded")
    seen = {}
    total = 0
    for region in atlas.regions:
        _check(cancel)
        location = f"{region.page} at ({region.x}, {region.y})"
        if region.key in seen:
            raise ValueError(f"Duplicate {region.key!r}: {seen[region.key]} and {location}")
        seen[region.key] = location
        source = pages[region.page]
        x, y, right, bottom = region.box
        if x < 0 or y < 0 or right > source.width or bottom > source.height:
            raise ValueError(f"Out of bounds: {region.key!r} on {location}")
        total += _area(region.width, region.height)
        if total > _MAX_TOTAL:
            raise ValueError("Sprite pixel budget exceeded")
        left, top, w, h = region.canvas
        _area(w, h)
        if left < 0 or top < 0 or left + region.width > w or top + region.height > h:
            raise ValueError(f"Invalid trim for {region.key!r}")
    return atlas


def sprite_paths(atlas: Atlas) -> dict[_Key, str]:
    """Map the complete logical key set to stable, portable relative PNG paths."""
    paths = {}
    groups = {}
    for region in atlas.regions:
        suffix = f"__idx{region.index}" if region.index >= 0 else ""
        stem = _relative(region.name)
        if stem.lower().endswith(".png"):
            stem = stem[:-4]
        name = stem + suffix + ".png"
        paths[region.key] = name
        groups.setdefault(name.casefold(), []).append(region.key)
    for keys in groups.values():
        if len(keys) > 1:
            for key in keys:
                digest = hashlib.sha256(f"{key[0]}\0{key[1]}".encode()).hexdigest()[:12]
                paths[key] = f"{paths[key][:-4]}__{digest}.png"
    _unique_paths([_MANIFEST, *paths.values()])
    return paths


def _folder(root: Path, cancel: Event | None) -> dict[Path, Path]:
    if not root.is_dir():
        raise ValueError(f"Expected a sprite directory: {root}")
    files = {}
    seen = set()
    pending = [root]
    count = 0
    while pending:
        directory = pending.pop()
        if _link(directory):
            raise ValueError(f"Linked sprite directory: {directory}")
        with os.scandir(directory) as entries:
            for entry in entries:
                _check(cancel)
                count += 1
                if count > _MAX_ENTRIES:
                    raise ValueError("Sprite folder exceeds 16384 entries")
                path = Path(entry.path)
                name = path.relative_to(root).as_posix()
                if _link(path) or "\\" in name:
                    raise ValueError(f"Unsafe sprite folder entry: {name!r}")
                if entry.is_dir(follow_symlinks=False):
                    _relative(name)
                    pending.append(path)
                elif name.casefold() == _MANIFEST:
                    _file(path, (".json",))
                    if _json(_read(path)).get("mode") != "tight":
                        raise ValueError("Use a tight Slice folder, restored canvases are for inspection only")
                elif name.lower().endswith(".png"):
                    _file(path, (".png",))
                    if name.casefold() in seen:
                        raise ValueError(f"Ambiguous PNG name: {name!r}")
                    seen.add(name.casefold())
                    # Native relative paths account for Windows directory case folding.
                    files[Path(name)] = _child(root, name)
    return files


@contextmanager
def _outputs(value: _Path, names: list[str], cancel: Event | None):
    """Preflight names, create exclusively, and roll back only our own entries."""
    root = _local(value)
    if root.exists():
        raise FileExistsError(f"Output directory must be new: {root}")
    _unique_paths(names)
    folders = set()
    for name in names:
        _check(cancel)
        target = _child(root, name)
        folders.update(p for p in target.relative_to(root).parents if p != Path("."))
    if len(folders) + len(names) > _MAX_ENTRIES:
        raise ValueError("Too many output entries")
    created = []
    missing = []
    parent = root
    while not parent.exists():
        validate_output_path_component(parent.name)
        missing.append(parent)
        parent = parent.parent
    if not parent.is_dir():
        raise NotADirectoryError(parent)
    for ancestor in (parent, *parent.parents):
        if ((ancestor / "UnityPlayer.dll").is_file()
                or (ancestor / "GameAssembly.dll").is_file()
                or ancestor.name.casefold() in {"princessconnectredive_data", "priconner_data"}):
            raise ValueError(f"Refusing atlas output in a game installation: {ancestor}")

    @contextmanager
    def open_new(name):
        _check(cancel)
        path = _child(root, name)
        with path.open("xb") as stream:
            created.append((path, path.lstat()))
            yield stream

    try:
        for folder in reversed(missing):
            _check(cancel)
            folder.mkdir()
            created.append((folder, None))
        for relative in sorted(folders, key=lambda p: (len(p.parts), str(p))):
            _check(cancel)
            folder = _child(root, relative.as_posix())
            folder.mkdir()
            created.append((folder, None))
        yield open_new
        _check(cancel)
    except BaseException as exc:
        leftovers = []
        for path, original in reversed(created):
            try:
                if original is None:
                    path.rmdir()
                elif os.path.samestat(original, path.lstat()):
                    path.unlink()
                else:
                    raise OSError("Output was replaced during the operation")
            except FileNotFoundError:
                continue
            except OSError:
                if len(leftovers) < 5:
                    leftovers.append(str(path))
        if leftovers:
            message = f"Cleanup incomplete: {', '.join(leftovers)}. {str(exc)[:512]}"
            if isinstance(exc, AtlasCancelled):
                raise AtlasCancelled(message) from exc
            raise OSError(message) from exc
        raise


@contextmanager
def _png(path: Path, expected=None):
    """Check IHDR again on the open handle before decoding a single static PNG."""
    from PIL import Image

    _file(path, (".png",))
    with path.open("rb") as stream:
        size = _header(stream)
        if expected is not None and size != expected:
            raise ValueError(f"{path} has size {size}, expected {expected}")
        stream.seek(0)
        with closing(Image.open(stream, formats=["PNG"])) as source:
            if source.size != size or source.is_animated:
                raise ValueError(f"Expected a static PNG: {path}")
            image = source.convert("RGBA")
    try:
        yield image
    finally:
        image.close()


def _transpose(image, degrees: int):
    from PIL import Image

    return image.transpose({
        90: Image.Transpose.ROTATE_90,
        180: Image.Transpose.ROTATE_180,
        270: Image.Transpose.ROTATE_270,
    }[degrees])


@contextmanager
def _upright(image, region: AtlasRegion):
    crop = image.crop(region.box)
    try:
        if region.rotation:
            rotated = _transpose(crop, 360 - region.rotation)
            crop.close()
            crop = rotated
        yield crop
    finally:
        crop.close()


def _diff(left, right) -> tuple[int, _Quad | None]:
    """Use the channel union so hidden RGB and alpha both contribute once."""
    from PIL import ImageChops

    delta = ImageChops.difference(left, right)
    try:
        mask = delta.getchannel(0)
        try:
            for channel in (1, 2, 3):
                band = delta.getchannel(channel)
                try:
                    combined = ImageChops.lighter(mask, band)
                finally:
                    band.close()
                mask.close()
                mask = combined
            return mask.width * mask.height - mask.histogram()[0], mask.getbbox()
        finally:
            mask.close()
    finally:
        delta.close()


def _result(operation: str, counts: dict[str, int], *atlases: Atlas) -> AtlasResult:
    result = AtlasResult(operation, counts)
    for atlas in atlases:
        for page in atlas.pages:
            if page.pma:
                result.diagnostics.append(f"{page.name}: premultiplied alpha, preserve stored RGBA in edits")
    return result


def _row(region: AtlasRegion, status: str, **values) -> dict:
    return dict(name=region.name, index=region.index, page=region.page, status=status, **values)


def _pages(atlas: Atlas, cancel: Event | None) -> Iterator[tuple[AtlasPage, list[AtlasRegion]]]:
    grouped = {page.name: [] for page in atlas.pages}
    for region in atlas.regions:
        grouped[region.page].append(region)
    for page in atlas.pages:
        _check(cancel)
        yield page, grouped[page.name]


def slice_atlas(metadata: _Path, output: _Path, *, page: _Path | None = None,
                restore_canvas: bool = False, cancel: Event | None = None) -> AtlasResult:
    """Write upright sprite PNGs and a mapping into a fresh directory."""
    atlas = load_atlas(metadata, page=page, cancel=cancel)
    paths = sprite_paths(atlas)
    mode = "restored" if restore_canvas else "tight"
    if restore_canvas and sum(_area(*r.canvas[2:]) for r in atlas.regions) > _MAX_TOTAL:
        raise ValueError("Restored sprite pixel budget exceeded")
    manifest = {
        "mode": mode,
        "sprites": [{"name": name, "index": index, "path": path} for (name, index), path in paths.items()],
    }
    encoded = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode()
    if len(encoded) > _MAX_METADATA:
        raise ValueError("Slice manifest exceeds metadata budget")
    result = _result("slice", {"pages": len(atlas.pages), "sliced": len(paths)}, atlas)
    with _outputs(output, [*paths.values(), _MANIFEST], cancel) as open_new:
        for source, regions in _pages(atlas, cancel):
            with _png(source.path, (source.width, source.height)) as image:
                for region in regions:
                    _check(cancel)
                    name = paths[region.key]
                    with _upright(image, region) as sprite, open_new(name) as stream:
                        if restore_canvas:
                            from PIL import Image

                            x, y, w, h = region.canvas
                            canvas = Image.new("RGBA", (w, h))
                            try:
                                canvas.paste(sprite, (x, y))
                                canvas.save(stream, format="PNG")
                            finally:
                                canvas.close()
                        else:
                            w, h = sprite.size
                            sprite.save(stream, format="PNG")
                    result.details.append(_row(region, "sliced", path=name, mode=mode, size=(w, h)))
        with open_new(_MANIFEST) as stream:
            stream.write(encoded)
    return result


def _compare_pair(result: AtlasResult, before: AtlasRegion, after: AtlasRegion, left, right) -> None:
    def geometry(region):
        return {
            "page": region.page,
            "position": (region.x, region.y),
            "size": (region.width, region.height),
            "rotation": region.rotation,
            "trim": region.trim,
            "border": region.border,
            "padding": region.padding,
        }

    old, new = geometry(before), geometry(after)
    changes = {k: (v, new[k]) for k, v in old.items() if v != new[k]}
    pixels = bbox = None
    if "size" not in changes:
        with _upright(left, before) as a, _upright(right, after) as b:
            pixels, bbox = _diff(a, b)
    status = "modified" if changes or pixels else "unchanged"
    result.counts[status] += 1
    result.counts["geometry_changed"] += bool(changes)
    result.counts["pixels_changed"] += bool(pixels)
    result.details.append(_row(before, status, changes=changes, changed_pixels=pixels, bbox=bbox))


def _compare_atlases(base: Atlas, target: Atlas, cancel: Event | None) -> AtlasResult:
    result = _result("compare", {"added": 0, "removed": 0, "modified": 0, "unchanged": 0,
                                  "geometry_changed": 0, "pixels_changed": 0}, base, target)
    other = {r.key: r for r in target.regions}
    pages = {p.name: p for p in target.pages}
    # Group matches by page pair to avoid retaining decoded pages or reopening per sprite.
    visited = set()
    for source, regions in _pages(base, cancel):
        with _png(source.path, (source.width, source.height)) as left:
            groups = {}
            for r in regions:
                _check(cancel)
                match = other.pop(r.key, None)
                if match is None:
                    result.details.append(_row(r, "removed"))
                    result.counts["removed"] += 1
                else:
                    groups.setdefault(match.page, []).append((r, match))
            for name, group in groups.items():
                _check(cancel)
                page = pages[name]
                with _png(page.path, (page.width, page.height)) as right:
                    visited.add(name)
                    for before, after in group:
                        _check(cancel)
                        _compare_pair(result, before, after, left, right)
    for page in target.pages:
        if page.name not in visited:
            _check(cancel)
            with _png(page.path, (page.width, page.height)):
                visited.add(page.name)
    for r in other.values():
        _check(cancel)
        result.details.append(_row(r, "added"))
        result.counts["added"] += 1
    return result


def _compare_folder(atlas: Atlas, root: Path, cancel: Event | None, *, rebuild: bool = False):
    paths = sprite_paths(atlas)
    files = _folder(root, cancel)
    extras = sorted(name.as_posix() for name in files.keys() - {Path(p) for p in paths.values()})
    if rebuild and (extras or not files):
        if extras:
            raise ValueError(f"Unknown replacement PNG: {extras[0]!r}")
        raise ValueError("Supply at least one matching tight PNG")
    result = _result("compare", {"modified": 0, "unchanged": 0, "wrong_size": 0, "missing": 0,
                                  "extra": len(extras)}, atlas)
    changed = {}
    for source, regions in _pages(atlas, cancel):
        with _png(source.path, (source.width, source.height)) as image:
            for region in regions:
                _check(cancel)
                name = paths[region.key]
                path = files.get(Path(name))
                expected = region.width, region.height
                size = pixels = bbox = None
                if path is None:
                    status = "missing"
                else:
                    with path.open("rb") as stream:
                        size = _header(stream)
                    if size != expected:
                        if rebuild:
                            raise ValueError(f"{name} has size {size}, expected tight size {expected}")
                        status = "wrong_size"
                    else:
                        with _png(path, expected) as sprite, _upright(image, region) as original:
                            pixels, bbox = _diff(original, sprite)
                        status = "modified" if pixels else "unchanged"
                        if pixels:
                            changed[region.key] = path
                result.counts[status] += 1
                result.details.append(_row(region, status, path=name, size=size, expected=expected,
                                           changed_pixels=pixels, bbox=bbox))
    result.details.extend({"status": "extra", "path": name} for name in extras)
    return result, changed


def compare_atlas(metadata: _Path, target: _Path, *, page: _Path | None = None,
                  target_page: _Path | None = None, cancel: Event | None = None) -> AtlasResult:
    """Compare logical regions across atlases or check a partial tight folder."""
    atlas = load_atlas(metadata, page=page, cancel=cancel)
    path = _local(target)
    if path.is_dir():
        if target_page is not None:
            raise ValueError("A sprite folder cannot have a page override")
        result, _ = _compare_folder(atlas, path, cancel)
    else:
        result = _compare_atlases(atlas, load_atlas(path, page=target_page, cancel=cancel), cancel)
    _check(cancel)
    return result


def _check_overlaps(atlas: Atlas, changed: dict[_Key, Path], cancel: Event | None) -> None:
    for page, regions in _pages(atlas, cancel):
        if not any(r.key in changed for r in regions):
            continue
        boxes = sorted((r.x, r.box[2], r.y, r.box[3], r.key) for r in regions)
        for i, (_, right, top, bottom, key) in enumerate(boxes):
            _check(cancel)
            edited = key in changed
            for j in range(i + 1, len(boxes)):
                x, _, y, end, other = boxes[j]
                if x >= right:
                    break
                if y < bottom and top < end and (edited or other in changed):
                    raise ValueError(f"Overlapping regions on {page.name}: {key!r} and {other!r}")


def rebuild_atlas(metadata: _Path, sprites: _Path, output: _Path, *, page: _Path | None = None,
                  cancel: Event | None = None) -> AtlasResult:
    """Preflight every replacement, then patch changed rectangles on fresh page copies."""
    atlas = load_atlas(metadata, page=page, cancel=cancel)
    comparison, changed = _compare_folder(atlas, _local(sprites), cancel, rebuild=True)
    _check_overlaps(atlas, changed, cancel)
    counts = comparison.counts
    result = _result("rebuild", {"pages": len(atlas.pages), "replaced": len(changed),
                                  "supplied_unchanged": counts["unchanged"], "omitted": counts["missing"]}, atlas)
    statuses = {"modified": "replaced", "unchanged": "supplied_unchanged", "missing": "omitted"}
    result.details = comparison.details
    for row in result.details:
        row["status"] = statuses[row["status"]]
    with _outputs(output, [p.name for p in atlas.pages], cancel) as open_new:
        for source, regions in _pages(atlas, cancel):
            with _png(source.path, (source.width, source.height)) as image:
                for region in regions:
                    _check(cancel)
                    if region.key not in changed:
                        continue
                    with _png(changed[region.key], (region.width, region.height)) as sprite:
                        # No mask: replace even translucent pixels and RGB under zero alpha.
                        if region.rotation:
                            stored = _transpose(sprite, region.rotation)
                            try:
                                image.paste(stored, (region.x, region.y))
                            finally:
                                stored.close()
                        else:
                            image.paste(sprite, (region.x, region.y))
                with open_new(source.name) as stream:
                    image.save(stream, format="PNG")
    return result


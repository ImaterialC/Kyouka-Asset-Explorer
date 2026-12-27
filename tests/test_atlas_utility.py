"""Regression coverage for the offline atlas utility."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from src.atlas_utility import (
    AtlasCancelled,
    compare_atlas,
    load_atlas,
    rebuild_atlas,
    slice_atlas,
)


def _write_png(path: Path, size: tuple[int, int], color=(0, 0, 0, 0)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, color).save(path)


class AtlasUtilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.page = self.root / "atlas.png"
        self.meta = self.root / "atlas.atlas.json"
        image = Image.new("RGBA", (8, 6), (11, 22, 33, 255))
        image.putpixel((1, 1), (210, 30, 40, 255))
        image.putpixel((2, 1), (0, 255, 0, 128))
        image.putpixel((3, 1), (4, 5, 6, 0))
        image.save(self.page)
        self._write_meta([{"name": "hero", "x": 1, "y": 1, "width": 3, "height": 2,
                           "original_width": 5, "original_height": 4, "trim_x": 1, "trim_y": 1}])

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write_meta(self, sprites, **extra) -> None:
        data = {"schema_version": 1, "source_type": "NGUI.UIAtlas",
                "coordinate_origin": "top_left_pixels", "sprite_count": len(sprites),
                "texture_width": 8, "texture_height": 6, "sprites": sprites}
        data.update(extra)
        self.meta.write_text(json.dumps(data), encoding="utf-8")

    def test_kyouka_xuat_wrapped_and_nullable_page_dimensions(self) -> None:
        self.assertEqual(load_atlas(self.meta).format, "kyouka")
        self._write_meta([{"name": "hero", "x": 1, "y": 1, "width": 3, "height": 2}],
                         texture_width=None, texture_height=None)
        page = load_atlas(self.meta).pages[0]
        self.assertEqual((page.width, page.height), (8, 6))
        for wrapper in ({"mSprites": [{"name": "hero", "x": 1, "y": 1, "width": 3, "height": 2}]},
                        {"MonoBehaviour": {"mSprites": [{"name": "hero", "x": 1, "y": 1,
                                                            "width": 3, "height": 2}]}}):
            self.meta.write_text(json.dumps(wrapper), encoding="utf-8")
            self.assertEqual(load_atlas(self.meta).format, "xuat")

    def test_spine_legacy_compact_pages_rotation_and_override(self) -> None:
        other = self.root / "second.png"
        _write_png(self.root / "first.png", (8, 6))
        _write_png(other, (8, 6))
        self.meta = self.root / "spine.atlas"
        self.meta.write_text("""first.png
size: 8, 6
format: RGBA8888
filter: Linear,Linear
repeat: none
legacy
  rotate: 90
  xy: 1, 1
  size: 2, 3
  orig: 5, 4
  offset: 1, 1
  index: 4

second.png
size: 8, 6
format: RGBA8888
filter: Linear,Linear
repeat: none
compact
  bounds: 2, 2, 2, 2
  offsets: 0, 0, 2, 2
""", encoding="utf-8")
        atlas = load_atlas(self.meta)
        self.assertEqual(len(atlas.pages), 2)
        self.assertEqual(atlas.regions[0].rotation, 90)
        self.assertEqual(atlas.regions[0].key, ("legacy", 4))
        self.assertEqual(atlas.regions[1].page, "second.png")
        single = self.root / "single.atlas"
        single.write_text("override.png\nsize: 8, 6\none\n  xy: 0, 0\n  size: 1, 1\n",
                          encoding="utf-8")
        self.assertEqual(load_atlas(single, page=other).pages[0].path, other)

    def test_asymmetric_rotation_slice_and_rebuild_are_inverse(self) -> None:
        page = self.root / "rot.png"
        colors = {letter: (ord(letter), 0, 0, 255) for letter in "ABCDEF"}
        image = Image.new("RGBA", (2, 3))
        for y, row in enumerate(("CF", "BE", "AD")):
            for x, letter in enumerate(row):
                image.putpixel((x, y), colors[letter])
        image.save(page)
        metadata = self.root / "rot.atlas"
        metadata.write_text("rot.png\nsize: 2, 3\nrotated\n  rotate: 90\n  xy: 0, 0\n  size: 3, 2\n  orig: 3, 2\n  offset: 0, 0\n",
                            encoding="utf-8")
        sliced = self.root / "rot-slice"
        slice_atlas(metadata, sliced)
        with Image.open(sliced / "rotated.png") as result:
            self.assertEqual([[chr(result.getpixel((x, y))[0]) for x in range(3)] for y in range(2)],
                             [list("ABC"), list("DEF")])
        rebuilt = self.root / "rot-rebuild"
        rebuild_atlas(metadata, sliced, rebuilt)
        with Image.open(rebuilt / "rot.png") as result:
            self.assertEqual([[chr(result.getpixel((x, y))[0]) for x in range(2)] for y in range(3)],
                             [list("CF"), list("BE"), list("AD")])

    def test_partial_folder_counts_and_overlap_rejected_before_output(self) -> None:
        self._write_meta([
            {"name": "one", "x": 0, "y": 0, "width": 2, "height": 2},
            {"name": "two", "x": 3, "y": 0, "width": 2, "height": 2},
        ])
        partial = self.root / "partial"
        partial.mkdir()
        _write_png(partial / "one.png", (2, 2), (9, 8, 7, 255))
        result = rebuild_atlas(self.meta, partial, self.root / "partial-result")
        self.assertEqual(result.counts, {"pages": 1, "replaced": 1, "supplied_unchanged": 0, "omitted": 1})
        self._write_meta([
            {"name": "one", "x": 0, "y": 0, "width": 2, "height": 2},
            {"name": "two", "x": 1, "y": 0, "width": 2, "height": 2},
        ])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            rebuild_atlas(self.meta, partial, self.root / "overlap-result")
        self.assertFalse((self.root / "overlap-result").exists())

    def test_casefold_collision_paths_and_unsafe_or_unsupported_png(self) -> None:
        self._write_meta([
            {"name": "Icon", "x": 0, "y": 0, "width": 1, "height": 1},
            {"name": "icon", "x": 2, "y": 0, "width": 1, "height": 1},
        ])
        from src.atlas_utility import sprite_paths

        paths = sprite_paths(load_atlas(self.meta))
        self.assertEqual(len({p.casefold() for p in paths.values()}), 2)
        self._write_meta([{"name": "../escape", "x": 1, "y": 1, "width": 1, "height": 1}])
        with self.assertRaises(ValueError):
            load_atlas(self.meta)
        sixteen_bit = self.root / "sixteen.png"
        Image.new("I;16", (4, 4), 255).save(sixteen_bit)
        with self.assertRaises(ValueError):
            load_atlas(self.meta, page=sixteen_bit)

    def test_slice_round_trip_partial_rebuild_and_preserve_other_pixels(self) -> None:
        sliced = self.root / "slice"
        slice_atlas(self.meta, sliced)
        sprite = sliced / "hero.png"
        with Image.open(sprite) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.size, (3, 2))
        rebuilt = self.root / "rebuilt"
        partial = self.root / "partial"
        partial.mkdir()
        replacement = Image.new("RGBA", (3, 2), (0, 0, 0, 0))
        replacement.putpixel((0, 0), (1, 2, 3, 4))
        replacement.save(partial / "hero.png")
        result = rebuild_atlas(self.meta, partial, rebuilt)
        self.assertEqual(result.counts, {"pages": 1, "replaced": 1, "supplied_unchanged": 0, "omitted": 0})
        with Image.open(self.page) as original, Image.open(rebuilt / "atlas.png") as output:
            self.assertEqual(output.getpixel((1, 1)), (1, 2, 3, 4))
            for y in range(6):
                for x in range(8):
                    if not (1 <= x < 4 and 1 <= y < 3):
                        self.assertEqual(original.getpixel((x, y)), output.getpixel((x, y)))

    def test_compare_pixel_alpha_and_geometry_changes(self) -> None:
        folder = self.root / "edit"
        folder.mkdir()
        with Image.open(self.page) as source:
            source.crop((1, 1, 4, 3)).save(folder / "hero.png")
        self.assertEqual(compare_atlas(self.meta, folder).counts["unchanged"], 1)
        with Image.open(folder / "hero.png") as existing:
            edited = existing.copy()
        edited.putpixel((2, 0), (200, 201, 202, 0))
        edited.save(folder / "hero.png")
        comparison = compare_atlas(self.meta, folder)
        self.assertEqual(comparison.counts["modified"], 1)
        self.assertGreater(comparison.details[0]["changed_pixels"], 0)
        second = self.root / "target.png"
        _write_png(second, (8, 6))
        target_meta = self.root / "target.atlas.json"
        target_meta.write_text(self.meta.read_text(encoding="utf-8").replace('"x": 1', '"x": 2'), encoding="utf-8")
        self.assertEqual(compare_atlas(self.meta, target_meta).counts["geometry_changed"], 1)

    def test_validation_preflights_and_output_failures(self) -> None:
        existing = self.root / "existing"
        existing.mkdir()
        with self.assertRaises(FileExistsError):
            slice_atlas(self.meta, existing)
        bad = self.root / "bad"
        bad.mkdir()
        _write_png(bad / "hero.png", (2, 2))
        with self.assertRaises(ValueError):
            rebuild_atlas(self.meta, bad, self.root / "bad-output")
        self.assertFalse((self.root / "bad-output").exists())
        self._write_meta([{"name": "../escape", "x": 1, "y": 1, "width": 1, "height": 1}])
        with self.assertRaises(ValueError):
            load_atlas(self.meta)
        self._write_meta([{"name": "hero", "x": 1, "y": 1, "width": 3, "height": 2}])
        with self.assertRaises(AtlasCancelled):
            load_atlas(self.meta, cancel=type("Cancelled", (), {"is_set": lambda self: True})())

    def test_pillow_free_metadata_loading(self) -> None:
        import builtins

        real_import = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name == "PIL" or name.startswith("PIL."):
                raise AssertionError("Pillow was imported while loading metadata")
            return real_import(name, *args, **kwargs)

        # Pillow is already imported by the fixture, but load_atlas uses only PNG headers.
        with mock.patch("builtins.__import__", side_effect=guarded):
            self.assertEqual(load_atlas(self.meta).regions[0].name, "hero")


if __name__ == "__main__":
    unittest.main()

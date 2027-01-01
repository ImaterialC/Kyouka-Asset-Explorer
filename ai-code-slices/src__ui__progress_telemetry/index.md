# `src/ui/progress_telemetry.py` — 884L | 31.0 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:dbd19ff3a6e7
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `math`, `tkinter`, `typing`, `..progress_telemetry`
- **Classes (4):**
  - `GradientProgressBar(ttk.Frame)` L78-262 [1]
  - `ConnectionSignalCanvas(tk.Canvas)` L265-339 [1]
  - `ProgressBarFacade` L342-435 [1]
  - `ProgressTelemetryFooter` L438-703 [2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-437.py.txt`](01_L1-437.py.txt) | 1-437 | 14.8 | module: `_hex_to_rgb`..`stop` (26) |
| 2 | [`02_L438-884.py.txt`](02_L438-884.py.txt) | 438-884 | 16.2 | module: `__init__`..`build_progress_telemetry_footer` (15) |

## Symbols

### `module`
- `_hex_to_rgb` 27-29 [1]
- `_rgb_to_hex` 32-34 [1]
- `build_gradient_palette` 37-61 [1]
- `format_compact_bytes` 64-75 [1]
- `build_progress_telemetry_footer` 706-884 [2]
  - `add_subbar` 800-813 [2]

### `class GradientProgressBar` (78-262) [1]
- `__init__` 81-138 [1]
- prop `canvas` 140-142 [1]
- `_on_configure` 144-162 [1]
- `_flush_relayout` 164-175 [1]
- `_on_destroy` 177-186 [1]
- `_inner_bounds` 188-193 [1]
- `_relayout` 195-217 [1]
- `_apply_masks` 219-234 [1]
- `set_fraction` 236-250 [1]
- `step_indeterminate` 252-262 [1]

### `class ConnectionSignalCanvas` (265-339) [1]
- `__init__` 268-305 [1]
- `set_idle` 307-316 [1]
- `step` 318-339 [1]

### `class ProgressBarFacade` (342-435) [1]
- `__init__` 345-352 [1]
- `set_single_bar_observer` 354-357 [1]
- `reset` 359-371 [1]
- `_notify_observer` 373-380 [1]
- `configure` 382-413 [1]
- `cget` 417-420 [1]
- `__getitem__` 422-423 [1]
- `start` 425-429 [1]
- `stop` 431-435 [1]

### `class ProgressTelemetryFooter` (438-703) [2]
- `__init__` 441-492 [2]
- `compat_progress_facade` 494-495 [2]
- `set_subbars_visible` 497-511 [2]
- `set_indeterminate` 513-528 [2]
- `set_activity` 530-543 [2]
- `set_paused` 545-558 [2]
- `reset_for_run` 560-585 [2]
- `apply_snapshot` 587-641 [2]
- `_cancel_anim_timer` 643-649 [2]
- `_sync_animation_timer` 651-666 [2]
- `_on_anim_tick` 668-685 [2]
- `_on_container_unmap` 687-690 [2]
- `_on_container_map` 692-697 [2]
- `_on_container_destroy` 699-703 [2]

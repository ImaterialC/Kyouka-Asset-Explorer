# `src/ui/completion_dialog.py` — 701L | 26.8 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:1250b0625302
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `DownloadCompleteDialog` [1-2]

## Context
- **Imports:** `__future__`, `logging`, `random`, `tkinter`, `pathlib`, `typing`; 2 deferred
- **Classes:** `DownloadCompleteDialog` L109-701 [1-2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-416.py.txt`](01_L1-416.py.txt) | 1-416 | 15.1 | module: `compute_gif_budget`..`_build_contents` (7) |
| 2 | [`02_L417-701.py.txt`](02_L417-701.py.txt) | 417-701 | 11.7 | DownloadCompleteDialog: `_dpi_scale`..`close` (14) |

## Symbols

### `module`
- `compute_gif_budget` 21-39 [1]
- `format_total_download_size` 42-44 [1]
- `format_elapsed_duration` 47-62 [1]
- `resolve_completion_output_dir` 65-84 [1]
- `build_completion_header` 87-106 [1]

### `class DownloadCompleteDialog` (109-701) [1-2]
- `__init__` 124-186 [1]
- `_build_contents` 188-415 [1]
- `_dpi_scale` 417-421 [2]
- `_format_cdb_lines` 423-475 [2]
- `_show_static_banner` 477-490 [2]
- `_load_gif` 492-498 [2]
- `_try_gif` 500-575 [2]
- `_schedule_next_frame` 577-594 [2]
- `_step_animation` 596-615 [2]
- `_cleanup_animation` 617-630 [2]
- `_notify_closed_once` 632-638 [2]
- `_on_destroy` 640-647 [2]
- `_position_window` 649-672 [2]
- `_handle_open_output` 674-679 [2]
- `_handle_explore_again` 681-685 [2]
- `close` 687-701 [2]

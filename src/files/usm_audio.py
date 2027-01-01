"""Recover separate audio streams from CRI USM before installing an MP4."""

from __future__ import annotations

import logging
import shutil
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any, BinaryIO

from ..process_control import ExternalProcessCancelledError, run_external_process


def _extract_tracks(source: Path, directory: Path, cancel_event: Any, deadline: float) -> dict[int, Path]:
    """Copy interleaved @SFA data packets, excluding UTF headers and padding."""
    tracks: dict[int, Path] = {}
    writers: dict[int, BinaryIO] = {}
    first_times: dict[int, int] = {}

    def check_active() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise ExternalProcessCancelledError("USM audio extraction cancelled.")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"USM audio extraction timed out for {source.name}")

    with source.open("rb") as stream, ExitStack() as stack:
        if stream.read(4) != b"CRID":
            return {}
        stream.seek(0)
        size = source.stat().st_size
        while stream.tell() < size:
            check_active()
            start = stream.tell()
            header = stream.read(32)
            if not header.strip(b"\0"):
                break
            if len(header) != 32:
                raise ValueError(f"Truncated USM header at {start}")
            end = start + 8 + int.from_bytes(header[4:8], "big")
            if not stream.tell() <= end <= size:
                raise ValueError(f"Invalid USM packet length at {start}")
            kind = header[15] & 3
            if header[:4] == b"@SFA" and kind in (0, 1):
                channel = header[12]
                if channel not in tracks:
                    if len(tracks) >= 16:
                        raise ValueError("More than 16 USM audio streams")
                    tracks[channel] = directory / f"audio-{channel}.adx"
                if kind == 0:
                    offset = start + 8 + header[9]
                    limit = end - int.from_bytes(header[10:12], "big")
                    if not stream.tell() <= offset <= limit:
                        raise ValueError(f"Invalid USM audio payload at {start}")
                    stream.seek(offset)
                    if channel not in writers:
                        first_times[channel] = int.from_bytes(header[16:20], "big")
                        writers[channel] = stack.enter_context(tracks[channel].open("xb"))
                    while stream.tell() < limit:
                        check_active()
                        block = stream.read(min(limit - stream.tell(), 65536))
                        if not block:
                            raise ValueError(f"Truncated USM audio stream {channel}")
                        writers[channel].write(block)
            stream.seek(end)
    if len(tracks) >= 2 and any(first_times.values()):
        logging.getLogger(__name__).warning(
            "USM %s initial audio frame_time by channel: %s (no delay correction)", source.name, first_times
        )
    return tracks


def mix_usm_audio(
    source: Path, video: Path, toolkit: Path, *, deadline: float, cancel_event: Any,
    creationflags: int,
) -> Path:
    """Keep the staged video and replace its audio only for multitrack USMs."""
    tracks = _extract_tracks(source, video.parent, cancel_event, deadline)
    if len(tracks) < 2:
        return video

    ffmpeg = toolkit.with_name("ffmpeg.exe" if toolkit.suffix.lower() == ".exe" else "ffmpeg")
    if not ffmpeg.is_file():
        binary = shutil.which("ffmpeg")
        if not binary:
            raise RuntimeError(f"FFmpeg is required for multitrack USM audio. Expected {ffmpeg}")
        ffmpeg = Path(binary)

    output = video.with_suffix(".mixed.mp4")
    command = [str(ffmpeg.resolve()), "-nostdin", "-loglevel", "error", "-xerror", "-i", str(video)]
    filters = []
    for index, track in enumerate(tracks.values(), start=1):
        if not track.is_file():
            raise ValueError(f"Missing USM audio payload for {track.name}")
        with track.open("rb") as audio:
            if audio.read(2) != b"\x80\x00":
                raise ValueError(f"Expected ADX audio in {source.name} ({track.name})")
        command.extend(["-f", "adx", "-i", str(track)])
        filters.append(f"[{index}:a:0]aformat=sample_rates=48000:channel_layouts=stereo[a{index}]")

    # These stems share the movie timeline, including any leading silence.
    # Sum at unity gain so silent stems don't attenuate music-only endings.
    inputs = "".join(f"[a{i}]" for i in range(1, len(tracks) + 1))
    # The bundled FFmpeg 4.4 lacks alimiter's latency option. Flush and
    # compensate its 5 ms lookahead (240 samples at 48 kHz) explicitly.
    filters.append(
        f"{inputs}amix=inputs={len(tracks)}:duration=longest:normalize=0,"
        "apad=pad_len=240,alimiter=limit=0.95:level=0:attack=5,"
        "atrim=start_sample=240,asetpts=PTS-STARTPTS[mix]"
    )
    command.extend([
        "-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[mix]",
        "-c:v", "copy", "-c:a", "ac3", "-b:a", "640k", str(output),
    ])
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError(f"USM conversion timed out for {source.name}")
    result = run_external_process(
        command, timeout=remaining, cancel_event=cancel_event, creationflags=creationflags,
    )
    if result.returncode or not output.is_file() or not output.stat().st_size:
        detail = (result.stderr or "").strip()[-1500:]
        raise RuntimeError(f"FFmpeg audio mix failed for {source.name}: {detail}")
    return output

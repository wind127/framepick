"""Local FFmpeg pipeline. Each job owns its temporary files and runs one process at a time."""
from __future__ import annotations

import math
import os
from pathlib import Path
import re
import subprocess as sp
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from typing import Callable, Iterator

import imageio_ffmpeg
from PIL import Image

Progress = Callable[[float], None]
_FPS = 24
_SIZES = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (720, 720)}
_FLAGS = getattr(sp, "CREATE_NO_WINDOW", 0)
_VIDEO = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
          "-crf", "19", "-g", "48", "-threads:v", "3"]
_AUDIO = ["-c:a", "aac", "-b:a", "160k", "-ac", "2", "-ar", "48000"]
_SILENCE = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
_STRIP = ["-map_metadata", "-1", "-map_chapters", "-1", "-sn", "-dn"]


class MediaError(RuntimeError):
    """A user-facing error. Avoid exposing command lines, paths or media metadata."""


def _ffmpeg(level="error") -> list[str]:
    # Select the executable bundled with the pinned wheel, avoiding PATH and a GUI probe.
    directory = Path(imageio_ffmpeg.__file__).parent / "binaries"
    exe = next(directory.glob("ffmpeg-*.exe" if os.name == "nt" else "ffmpeg-*"), None)
    if exe is None or not exe.is_file():
        raise MediaError("缺少 FFmpeg，请重新安装 imageio-ffmpeg。")
    return [str(exe), "-nostdin", "-hide_banner", "-loglevel", level, "-nostats",
            "-filter_threads", "2", "-filter_complex_threads", "2", "-n"]


def _local(path: Path) -> Path:
    path = Path(path).absolute()
    if str(path).startswith(("\\\\", "//")) or (os.name == "nt" and ":" in str(path)[2:]):
        raise MediaError("只支持本地磁盘上的视频。")
    return path


def _source(src: Path, start=0.0) -> list[str]:
    path = _local(src)
    if not path.is_file():
        raise MediaError("找不到视频文件，请重新导入。")
    # No playlists, image sequences or network protocols. MOV external track
    # references are disabled by default. Demuxer selection uses file contents.
    return ["-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm,avi",
            "-max_streams", "128", "-threads", "2", "-max_pixels", "40000000",
            *(["-ss", f"{start:.6f}"] if start else []), "-i", str(path)]


def probe(src: Path) -> dict:
    """Inspect one local video without ffprobe or a full decode."""
    args = _ffmpeg("info") + _source(src) + [
        "-map", "0:V:0", "-c:v", "copy", "-frames:v", "1", "-f", "null", "-"]
    try:
        result = sp.run(args, stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.PIPE,
                        timeout=30, creationflags=_FLAGS)
    except sp.TimeoutExpired as exc:
        raise MediaError("读取视频信息超时，请检查文件是否完整。") from exc
    except OSError as exc:
        raise MediaError("无法启动本地视频处理程序。") from exc
    info = result.stderr.decode("utf-8", "replace").split("Stream mapping:")[0]
    duration = re.search(r"^  Duration: (\d+):(\d+):([\d.]+)", info, re.M)
    video = next((line for line in info.splitlines() if line.startswith("  Stream #0:")
                  and "Video: " in line and "(attached pic)" not in line), "")
    size = re.search(r"\b([1-9]\d*)x([1-9]\d*)\b", video)
    if result.returncode or not (duration and size):
        raise MediaError("无法读取视频，请使用完整的 MP4、MOV、WebM、MKV 或 AVI 文件。")
    h, m, s = map(float, duration.groups())
    seconds = 3600 * h + 60 * m + s
    if not math.isfinite(seconds) or seconds <= 0:
        raise MediaError("视频时长无效，请检查原文件。")
    width, height = map(int, size.groups())
    rotation = re.search(r"displaymatrix: rotation of ([-\d.]+)", info)
    if rotation and round(float(rotation[1]) / 90) % 2:
        width, height = height, width
    rate = re.search(r"\b([\d.]+) fps\b", video)
    return {"duration": seconds, "width": width, "height": height,
            "fps": float(rate[1]) if rate else 0.0,
            "audio": bool(re.search(r"^  Stream #0:[^\n]* Audio: ", info, re.M))}


@contextmanager
def _stream(args: list[str], message: str):
    """Close FFmpeg even when an iterator is abandoned or the caller cancels."""
    try:
        proc = sp.Popen(_ffmpeg() + args, stdin=sp.DEVNULL, stdout=sp.PIPE,
                        stderr=sp.DEVNULL, creationflags=_FLAGS)
    except OSError as exc:
        raise MediaError("无法启动本地视频处理程序。") from exc
    try:
        yield proc.stdout
        if proc.wait() != 0:
            raise MediaError(message)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.stdout.close()
        proc.wait()


@contextmanager
def _staging(dest: Path):
    dest = _local(dest)
    if dest.exists():
        raise MediaError("输出文件已存在，请使用新的文件名。")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".framepick-", dir=dest.parent) as folder:
            movie = Path(folder) / "result.mp4"
            yield movie
            if not movie.is_file() or movie.stat().st_size < 256:
                raise MediaError("视频没有生成，请检查素材和磁盘空间。")
            if os.name == "nt":
                movie.rename(dest)  # Windows refuses to replace an existing file.
            else:
                os.link(movie, dest)
    except OSError as exc:
        raise MediaError("无法保存视频，请检查文件名、写入权限和磁盘空间。") from exc


def _encode(args: list[str], seconds: float, progress: Progress) -> int:
    message = "视频转换失败，请检查素材是否完整及磁盘空间是否充足。"
    frames = 0
    with _stream(["-progress", "pipe:1"] + args, message) as output:
        last = 0.0
        for line in output:
            if line.startswith(b"frame="):
                value = line.partition(b"=")[2].strip()
                if value.isdigit():
                    frames = int(value)
            elif line.startswith(b"out_time_us="):
                value = line.partition(b"=")[2].strip()
                if value.isdigit():
                    fraction = min(int(value) / (seconds * 1_000_000), 0.99)
                    if fraction > last:
                        progress(fraction)
                        last = fraction
    return frames


def proxy(src: Path, dest: Path, progress: Progress, *, source_info: dict | None = None) -> int:
    """Make a seekable 24 fps MP4 and return the encoded video frame count."""
    progress(0.0)
    info = source_info if source_info is not None else probe(src)
    # Resolve anamorphic pixels using the display aspect ratio, then round to
    # even dimensions for 4:2:0. FFmpeg applies display rotation before scaling.
    height = "min(ih,1280/max(1,dar))"
    vf = (f"fps={_FPS},scale='max(2,round({height}*dar/2)*2)':"
          f"'max(2,round({height}/2)*2)':flags=bicubic,setsar=1")
    audio = ["-map", "0:a:0"] if info["audio"] else ["-map", "1:a:0"]
    # The reported input duration is rounded to centiseconds. Let the video
    # stream end the output via -shortest, with a one-frame margin on the cap.
    limit = info["duration"] + 1 / _FPS
    with _staging(dest) as movie:
        args = _source(src) + ([] if info["audio"] else _SILENCE)
        args += ["-map", "0:V:0"] + audio + _STRIP + [
            "-vf", vf, "-af", "aresample=48000:async=1:first_pts=0,apad", "-shortest",
            "-t", f"{limit:.6f}"] + _VIDEO + _AUDIO + [
            "-movflags", "+faststart", "-f", "mp4", str(movie)]
        frames = _encode(args, info["duration"], progress)
        if not frames:
            raise MediaError("未能生成预览画面，请检查视频素材。")
    progress(1.0)
    return frames


def samples(src: Path, step: float) -> Iterator[tuple[float, Image.Image]]:
    """Yield one RGB frame per requested time. Keep only one decoded PPM in memory."""
    if not math.isfinite(step) or step <= 0:
        raise MediaError("抽帧间隔必须大于零。")
    vf = (f"fps=fps=1/{step:.9f}:start_time=0:round=up:eof_action=pass,"
          "scale='max(1,round(384*min(1,dar)))':'max(1,round(384/max(1,dar)))':"
          "flags=bilinear,setsar=1")
    args = _source(src) + ["-map", "0:V:0", "-vf", vf, "-c:v", "ppm",
                           "-threads:v", "1", "-pix_fmt", "rgb24", "-f", "image2pipe", "-"]
    error = "视频画面读取失败，请尝试重新导入。"
    index = 0
    with _stream(args, error) as output:
        while header := output.readline(16):
            size = re.fullmatch(rb"(\d+) (\d+)\s*", output.readline(32))
            if header != b"P6\n" or not size or output.readline(16).strip() != b"255":
                raise MediaError(error)
            width, height = map(int, size.groups())
            if min(width, height) < 1 or max(width, height) != 384:
                raise MediaError(error)
            pixels = output.read(width * height * 3)
            if len(pixels) != width * height * 3:
                raise MediaError(error)
            yield index * step, Image.frombytes("RGB", (width, height), pixels)
            index += 1
    if not index:
        raise MediaError(error)


def render(cuts: list[tuple[Path, float, float]], dest: Path, ratio: str,
           mute: bool, progress: Progress) -> None:
    """Render each cut separately, concatenating only our own numbered intermediates."""
    if not cuts or ratio not in _SIZES:
        raise MediaError("请选择片段和有效画幅。")
    for _, start, length in cuts:
        if not (math.isfinite(start) and math.isfinite(length) and start >= 0 and length > 0):
            raise MediaError("片段时间无效，请检查开始时间和时长。")
    progress(0.0)
    w, h = _SIZES[ratio]
    vf = (f"fps={_FPS},scale={w}:{h}:force_original_aspect_ratio=decrease:"
          f"force_divisible_by=2:flags=bicubic,setsar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
    total = sum(length for _, _, length in cuts)
    elapsed = 0.0
    with _staging(dest) as movie:
        manifest = movie.with_name("cuts.txt")
        entries = []
        for i, (src, start, length) in enumerate(cuts):
            segment = movie.with_name(f"cut{i:05d}.mov")
            # Keep uncompressed audio until the final mux to avoid AAC priming
            # gaps at cuts. All video streams share encoding settings and size.
            args = _source(src, start) + ["-map", "0:V:0", "-map", "0:a:0"] + _STRIP
            args += ["-t", f"{length:.6f}", "-vf", vf, "-af", "volume=0" if mute else "anull"]
            # A common 48 kHz clock represents each 24 fps frame as exactly
            # 2,000 ticks, avoiding millisecond rounding when joining many cuts.
            args += _VIDEO + ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
                              "-movie_timescale", "48000", "-video_track_timescale", "48000",
                              str(segment)]
            _encode(args, length, lambda x: progress(0.95 * (elapsed + x * length) / total))
            entries.append(f"file {segment.name}\n")
            elapsed += length
            progress(0.95 * elapsed / total)
        manifest.write_text("".join(entries), encoding="ascii")
        # Input filenames here are generated constants. No paths supplied by
        # the user or extracted from uploaded files are allowed in this list.
        args = ["-protocol_whitelist", "file", "-f", "concat", "-safe", "1",
                "-threads", "2", "-i", str(manifest), "-map", "0:v:0", "-map", "0:a:0",
                "-c:v", "copy"] + _AUDIO + ["-movflags", "+faststart", "-f", "mp4", str(movie)]
        _encode(args, total, lambda x: progress(0.95 + 0.05 * x))
    progress(1.0)

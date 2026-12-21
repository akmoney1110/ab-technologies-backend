"""Private, deterministic background music for verified Academy video productions."""
import hashlib
import json
import math
from pathlib import Path

TRACK_NAME = "FTA-Quiet-Innovation.mp3"
MIX_VERSION = "quiet-innovation-v1"
MUSIC_GAIN = 0.12


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def factory_soundtrack(root, *, enabled=True):
    """Resolve a server-controlled track. Never accept an arbitrary request path."""
    if not isinstance(enabled, bool):
        raise ValueError("Academy background music setting must be a boolean.")
    if not enabled:
        descriptor = {"enabled": False, "mix_version": MIX_VERSION}
        descriptor["fingerprint"] = hashlib.sha256(
            json.dumps(descriptor, sort_keys=True).encode()
        ).hexdigest()
        return None, descriptor
    root = Path(root).resolve()
    folder = root / "soundtracks"
    track = folder / TRACK_NAME
    if folder.is_symlink() or track.is_symlink() or not track.is_file():
        raise ValueError("Academy soundtrack missing: soundtracks/" + TRACK_NAME)
    if track.stat().st_size <= 0 or track.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Invalid Academy soundtrack file size.")
    descriptor = {
        "enabled": True,
        "name": "Quiet Innovation",
        "filename": TRACK_NAME,
        "sha256": file_sha256(track),
        "mix_version": MIX_VERSION,
        "base_gain": MUSIC_GAIN,
        "automatic_ducking": True,
        "loops": True,
        "fade_in_seconds": 2.5,
        "fade_out_seconds": 3.5,
    }
    descriptor["fingerprint"] = hashlib.sha256(
        json.dumps(descriptor, sort_keys=True).encode()
    ).hexdigest()
    return track, descriptor


def mix_factory_background(video, track, output, descriptor, *, ffmpeg, probe):
    """Mix music into a reviewed branded video without re-encoding its picture."""
    video, track, output = map(Path, (video, track, output))
    if not descriptor.get("enabled") or file_sha256(track) != descriptor.get("sha256"):
        raise ValueError("Academy soundtrack changed before mixing.")
    if output.resolve() in {video.resolve(), track.resolve()}:
        raise ValueError("Background mix requires a separate output file.")
    info = probe(video)
    music = probe(track)
    duration = float(info["duration"])
    music_duration = float(music["duration"])
    if (
        not info["has_video"] or not info["has_audio"]
        or not music["has_audio"]
        or not math.isfinite(duration) or duration <= 0 or duration > 1830
        or not math.isfinite(music_duration) or music_duration < 1
    ):
        raise ValueError("Academy background mix received invalid media.")

    # Normalize the MUSIC only. The existing verified voice remains the primary
    # mix, at unity gain. Detect actual speech for gentle automatic ducking.
    fade_in = min(2.5, duration / 3)
    fade_out = min(3.5, duration / 3)
    d = f"{duration:.6f}"
    filtergraph = (
        f"[0:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"asetpts=N/SR/TB,apad,atrim=duration={d},asplit=2[voice][control];"
        f"[1:a:0]atrim=duration={d},asetpts=N/SR/TB,"
        "loudnorm=I=-18:TP=-3:LRA=7,"
        "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"volume={MUSIC_GAIN},afade=t=in:st=0:d={fade_in:.6f},"
        f"afade=t=out:st={duration-fade_out:.6f}:d={fade_out:.6f}[bed];"
        "[bed][control]sidechaincompress=threshold=0.055:ratio=2.0:"
        "attack=30:release=400:detection=rms[quietbed];"
        "[voice][quietbed]amix=inputs=2:duration=first:"
        "dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.97:level=false:latency=1,atrim=duration={d}[mixed]"
    )
    ffmpeg(
        "-i", video, "-stream_loop", "-1", "-i", track,
        "-filter_complex_threads", "1", "-filter_complex", filtergraph,
        "-map", "0:v:0", "-map", "[mixed]", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", d, "-movflags", "+faststart", output,
    )
    rendered = probe(output)
    if (
        not rendered["has_video"] or not rendered["has_audio"]
        or not math.isfinite(float(rendered["duration"]))
        or abs(float(rendered["duration"]) - duration) > 0.25
    ):
        raise ValueError("Academy soundtrack mix failed stream or duration verification.")
    if file_sha256(track) != descriptor["sha256"]:
        raise ValueError("Academy soundtrack changed during mixing.")
    return rendered

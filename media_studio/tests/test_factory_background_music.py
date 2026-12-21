import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from media_studio.services.academy_background_music import (
    TRACK_NAME, factory_soundtrack, mix_factory_background,
)


def ffmpeg(*arguments):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error",
                    "-nostdin", "-y", *map(str, arguments)],
                   check=True, capture_output=True, timeout=120)


def probe(path):
    result = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(path)]
    ))
    types = {stream["codec_type"] for stream in result["streams"]}
    return {"duration": float(result["format"]["duration"]),
            "has_video": "video" in types, "has_audio": "audio" in types}


def picture_hash(path):
    return subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(path),
        "-map", "0:v:0", "-c:v", "copy", "-f", "hash", "-hash", "sha256", "-"
    ]).strip()


class BackgroundMusicTests(unittest.TestCase):
    def test_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                factory_soundtrack(root)
            track, disabled = factory_soundtrack(root, enabled=False)
            self.assertIsNone(track)
            self.assertFalse(disabled["enabled"])
            (root / "soundtracks").mkdir()
            track = root / "soundtracks" / TRACK_NAME
            track.write_bytes(b"first")
            _, first = factory_soundtrack(root)
            track.write_bytes(b"second")
            _, second = factory_soundtrack(root)
            self.assertNotEqual(first["fingerprint"], second["fingerprint"])
            self.assertEqual(second["sha256"], hashlib.sha256(b"second").hexdigest())
            track.unlink()
            other = root / "other.mp3"
            other.write_bytes(b"other")
            track.symlink_to(other)
            with self.assertRaises(ValueError):
                factory_soundtrack(root)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "FFmpeg is not installed")
    def test_mix_picture_unchanged_and_music_loops(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "soundtracks").mkdir()
            track = root / "soundtracks" / TRACK_NAME
            source = root / "source.mp4"
            output = root / "mixed.mp4"
            ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                   "-t", 2, "-c:a", "libmp3lame", track)
            # Six-second video with speech-like signal for 2s, then silence.
            ffmpeg("-f", "lavfi", "-i", "color=c=navy:s=320x180:r=30",
                   "-f", "lavfi", "-i",
                   "aevalsrc=if(lt(t\\,2)\\,0.15*sin(2*PI*170*t)\\,0):s=48000",
                   "-t", 6, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", source)
            path, desc = factory_soundtrack(root)
            mix_factory_background(source, path, output, desc, ffmpeg=ffmpeg, probe=probe)
            self.assertEqual(picture_hash(source), picture_hash(output))
            self.assertAlmostEqual(probe(output)["duration"], 6, delta=.25)
            # Music remains audible in the pause after the 2s track loops.
            raw = subprocess.check_output([
                "ffmpeg", "-v", "error", "-ss", "3.0", "-i", str(output),
                "-t", "1", "-map", "0:a:0", "-f", "s16le", "-ac", "1", "-"
            ])
            import array
            samples = array.array("h")
            samples.frombytes(raw)
            self.assertTrue(samples)
            self.assertGreater(max(abs(s) for s in samples), 100)


if __name__ == "__main__":
    unittest.main()

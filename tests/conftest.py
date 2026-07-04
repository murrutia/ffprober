"""Fixtures : fichiers media générés à la volée avec ffmpeg (sources lavfi).

Les tests d'intégration sont sautés si ffmpeg/ffprobe ne sont pas installés.
"""

import os
import shutil
import subprocess

import pytest

FFMPEG = os.getenv("FFMPEG_PATH", "ffmpeg")
FFPROBE = os.getenv("FFPROBE_PATH", "ffprobe")

HAS_FFMPEG = shutil.which(FFMPEG) is not None and shutil.which(FFPROBE) is not None

requires_ffmpeg = pytest.mark.skipif(
    not HAS_FFMPEG, reason="ffmpeg/ffprobe introuvables dans le PATH"
)


def ffmpeg(*args: str) -> None:
    subprocess.run(
        [FFMPEG, "-v", "error", "-y", *args],
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="session")
def media_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("media")


@pytest.fixture(scope="session")
def video_mp4(media_dir):
    """MP4 : 2s de mire 320x240 à 25 fps + un bip, avec une date de création."""
    path = media_dir / "video.mp4"
    ffmpeg(
        "-f", "lavfi", "-i", "testsrc2=duration=2:size=320x240:rate=25",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-c:v", "mpeg4", "-c:a", "aac",
        "-metadata", "creation_time=2021-12-05T10:03:13Z",
        str(path),
    )
    return path


@pytest.fixture(scope="session")
def mkv_multi_audio(media_dir):
    """MKV avec une piste vidéo et deux pistes audio (fra, eng), sans bitrate déclaré."""
    path = media_dir / "multi.mkv"
    ffmpeg(
        "-f", "lavfi", "-i", "testsrc2=duration=2:size=320x240:rate=25",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=880:duration=2",
        "-map", "0:v", "-map", "1:a", "-map", "2:a",
        "-c:v", "mpeg4", "-c:a", "aac",
        "-metadata:s:a:0", "language=fra",
        "-metadata:s:a:1", "language=eng",
        str(path),
    )
    return path


@pytest.fixture(scope="session")
def mp3_with_cover(media_dir):
    """MP3 avec une image de pochette embarquée (attached_pic)."""
    tone = media_dir / "tone.mp3"
    cover = media_dir / "cover.png"
    path = media_dir / "with_cover.mp3"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(tone))
    ffmpeg("-f", "lavfi", "-i", "color=c=red:size=64x64:duration=0.1", "-frames:v", "1", str(cover))
    ffmpeg(
        "-i", str(tone), "-i", str(cover),
        "-map", "0:a", "-map", "1:v",
        "-c", "copy", "-id3v2_version", "3",
        "-metadata:s:v", "comment=Cover (front)",
        str(path),
    )
    return path


@pytest.fixture(scope="session")
def rotated_mp4(media_dir, video_mp4):
    """Copie du MP4 avec une rotation d'affichage de 90° (Display Matrix)."""
    path = media_dir / "rotated.mp4"
    ffmpeg("-display_rotation", "90", "-i", str(video_mp4), "-c", "copy", str(path))
    return path

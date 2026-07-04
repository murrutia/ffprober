"""Tests d'intégration : vrais fichiers générés par ffmpeg (voir conftest.py)."""

import json
from fractions import Fraction

import pytest

from ffprober import FFProbe, FFProbeError

from .conftest import requires_ffmpeg

pytestmark = requires_ffmpeg


class TestBasicVideo:
    def test_video_properties(self, video_mp4):
        ffp = FFProbe(video_mp4)
        v = ffp.video
        assert v is not None
        assert (v.width, v.height) == (320, 240)
        assert v.resolution == "320x240"
        assert v.frame_rate == Fraction(25)
        assert v.pix_fmt is not None
        assert v.rotation == 0

    def test_audio_properties(self, video_mp4):
        a = FFProbe(video_mp4).audio
        assert a is not None
        assert a.codec == "aac"
        assert a.sample_rate == 44100
        assert a.channels == 1

    def test_container(self, video_mp4):
        ffp = FFProbe(video_mp4)
        assert ffp.duration == pytest.approx(2.0, abs=0.5)
        assert ffp.size == video_mp4.stat().st_size
        assert ffp.bit_rate is not None and ffp.bit_rate > 0

    def test_creation_time_from_tags(self, video_mp4):
        ct = FFProbe(video_mp4).creation_time
        assert ct is not None
        assert (ct.year, ct.month, ct.day) == (2021, 12, 5)

    def test_summary_serializable(self, video_mp4):
        report = FFProbe(video_mp4).summary()
        json.dumps(report, default=str)
        assert report["videos"][0]["resolution"] == "320x240"
        assert len(report["audios"]) == 1


class TestMultiAudio:
    def test_all_audio_tracks_listed(self, mkv_multi_audio):
        ffp = FFProbe(mkv_multi_audio)
        assert len(ffp.audios) == 2
        assert [a.language for a in ffp.audios] == ["fra", "eng"]

    def test_estimated_bit_rate_from_packets(self, mkv_multi_audio):
        # ffmpeg n'écrit pas de bitrate par piste en MKV : on force l'estimation
        ffp = FFProbe(mkv_multi_audio)
        for stream in [ffp.video, *ffp.audios]:
            estimated = stream.estimated_bit_rate()
            assert estimated is not None and estimated > 0


class TestAttachedPic:
    def test_cover_is_not_a_video_track(self, mp3_with_cover):
        ffp = FFProbe(mp3_with_cover)
        assert ffp.video is None
        assert ffp.videos == []
        assert len(ffp.attached_pics) == 1
        assert ffp.audio is not None
        assert ffp.audio.codec == "mp3"


class TestRotation:
    def test_display_matrix_rotation(self, rotated_mp4):
        rotation = FFProbe(rotated_mp4).video.rotation
        # Selon la convention de signe de la version de ffmpeg : 90 ou 270
        assert rotation in (90, 270)


class TestErrors:
    def test_missing_file_raises(self, media_dir):
        with pytest.raises(FFProbeError):
            FFProbe(media_dir / "nexiste_pas.mp4")

    def test_non_media_file_raises(self, media_dir):
        bogus = media_dir / "bogus.txt"
        bogus.write_text("ceci n'est pas une vidéo")
        with pytest.raises(FFProbeError):
            FFProbe(bogus)
